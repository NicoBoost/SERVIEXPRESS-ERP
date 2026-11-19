import json
import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from bson.errors import BSONError
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from pymongo.errors import ConnectionFailure, PyMongoError

from apps.core.models import OutboxEvent
from config.mongodb import check_mongodb_connection, get_database


logger = logging.getLogger(__name__)

_COLLECTIONS = {
    OutboxEvent.Type.AUDIT: "audit_events",
    OutboxEvent.Type.WORKORDER: "workorder_events",
}
_FORBIDDEN_KEYS = {
    "password",
    "secret",
    "credential",
    "email",
    "correo",
    "telefono",
    "address",
    "direccion",
    "name",
    "nombre",
    "apellido",
    "rut",
    "patente",
    "vin",
    "diagnostico",
    "observaciones",
}
_FORBIDDEN_KEY_FRAGMENTS = ("password", "token", "secret", "credential", "authorization")
_RESERVED_KEYS = {"_id", "event_type", "occurred_at", "schema_version"}
_MAX_BACKOFF_SECONDS = 3600


@dataclass(frozen=True)
class DispatchSummary:
    claimed: int = 0
    delivered: int = 0
    failed: int = 0
    disabled: bool = False


def _validate_payload(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        raise ValidationError("El payload del evento debe ser un objeto.")

    def visit(value):
        if isinstance(value, dict):
            for key, child in value.items():
                normalized_key = "".join(
                    character for character in str(key).lower() if character.isalnum()
                )
                if normalized_key in _FORBIDDEN_KEYS or any(
                    fragment in normalized_key
                    for fragment in _FORBIDDEN_KEY_FRAGMENTS
                ):
                    raise ValidationError(
                        "El payload contiene un campo no permitido para auditoría."
                    )
                if key in _RESERVED_KEYS:
                    raise ValidationError("El payload contiene un campo reservado.")
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(payload)
    try:
        json.dumps(payload, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValidationError("El payload del evento no es JSON serializable.") from error


def _enqueue(
    *,
    event_type: str,
    action: str,
    aggregate_type: str,
    aggregate_id: int | str,
    payload: dict[str, Any],
    dedupe_key: str | None,
    correlation_id: str | None,
) -> tuple[OutboxEvent, bool]:
    if event_type not in _COLLECTIONS:
        raise ValidationError("Tipo de evento no permitido.")
    _validate_payload(payload)

    if correlation_id is not None:
        try:
            correlation_id = str(uuid.UUID(str(correlation_id)))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValidationError("El identificador de correlación no es válido.") from error

    defaults = {
        "event_type": event_type,
        "action": action,
        "aggregate_type": aggregate_type,
        "aggregate_id": str(aggregate_id),
        "payload": {
            "schema_version": 1,
            **payload,
            **(
                {"correlation_id": correlation_id}
                if correlation_id is not None
                else {}
            ),
        },
    }

    if dedupe_key is None:
        return OutboxEvent.objects.create(**defaults), True
    if not dedupe_key.strip():
        raise ValidationError("La clave de deduplicación no puede estar vacía.")

    event, created = OutboxEvent.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults=defaults,
    )
    if not created and any(
        getattr(event, field) != value
        for field, value in defaults.items()
    ):
        raise ValidationError(
            "La clave de deduplicación ya pertenece a otro evento."
        )
    return event, created


def enqueue_audit_event(
    *,
    action: str,
    target_type: str,
    target_id: int | str,
    actor_user_id: int | None,
    metadata: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
    correlation_id: str | None = None,
) -> tuple[OutboxEvent, bool]:
    return _enqueue(
        event_type=OutboxEvent.Type.AUDIT,
        action=action,
        aggregate_type=target_type,
        aggregate_id=target_id,
        payload={
            "actor": {"user_id": actor_user_id},
            "target": {"type": target_type, "id": target_id},
            "metadata": metadata or {},
        },
        dedupe_key=dedupe_key,
        correlation_id=correlation_id,
    )


def enqueue_workorder_event(
    *,
    action: str,
    order_id: int,
    order_number: str,
    actor_user_id: int | None,
    from_state: str | None = None,
    to_state: str | None = None,
    changed_fields: list[str] | None = None,
    dedupe_key: str | None = None,
) -> tuple[OutboxEvent, bool]:
    return _enqueue(
        event_type=OutboxEvent.Type.WORKORDER,
        action=action,
        aggregate_type="workorder",
        aggregate_id=order_id,
        payload={
            "order_id": order_id,
            "order_number": order_number,
            "actor": {"user_id": actor_user_id},
            "from_state": from_state,
            "to_state": to_state,
            "changed_fields": sorted(set(changed_fields or [])),
        },
        dedupe_key=dedupe_key,
        correlation_id=None,
    )


def _eligible_events(now):
    return OutboxEvent.objects.filter(
        Q(
            status=OutboxEvent.Status.PENDING,
            next_attempt_at__lte=now,
        )
        | (
            Q(status=OutboxEvent.Status.PROCESSING)
            & (Q(locked_until__lte=now) | Q(locked_until__isnull=True))
        )
    )


def _claim_event(event_id: int, *, now, lease_until) -> OutboxEvent | None:
    claim_token = uuid.uuid4()
    with transaction.atomic():
        claimed = (
            _eligible_events(now)
            .filter(pk=event_id)
            .update(
                status=OutboxEvent.Status.PROCESSING,
                attempts=F("attempts") + 1,
                last_attempt_at=now,
                locked_until=lease_until,
                claim_token=claim_token,
            )
        )
        if not claimed:
            return None
        return OutboxEvent.objects.get(pk=event_id, claim_token=claim_token)


def _mark_delivered(event: OutboxEvent, *, now) -> None:
    OutboxEvent.objects.filter(
        pk=event.pk,
        status=OutboxEvent.Status.PROCESSING,
        claim_token=event.claim_token,
    ).update(
        status=OutboxEvent.Status.DELIVERED,
        delivered_at=now,
        locked_until=None,
        claim_token=None,
        last_error_code="",
    )


def _schedule_retry(event: OutboxEvent, error: Exception, *, now) -> None:
    backoff_seconds = min(
        5 * (2 ** min(max(event.attempts - 1, 0), 10)),
        _MAX_BACKOFF_SECONDS,
    )
    error_code = type(error).__name__[:100]
    OutboxEvent.objects.filter(
        pk=event.pk,
        status=OutboxEvent.Status.PROCESSING,
        claim_token=event.claim_token,
    ).update(
        status=OutboxEvent.Status.PENDING,
        next_attempt_at=now + timedelta(seconds=backoff_seconds),
        locked_until=None,
        claim_token=None,
        last_error_code=error_code,
    )
    logger.warning(
        "MongoDB outbox delivery failed for event %s (%s).",
        event.event_id,
        error_code,
    )


def _mongo_document(event: OutboxEvent) -> dict[str, Any]:
    return {
        "_id": str(event.event_id),
        "event_type": event.action,
        "occurred_at": event.occurred_at,
        **event.payload,
    }


def dispatch_outbox(*, batch_size: int = 100, lease_seconds: int = 60) -> DispatchSummary:
    if batch_size <= 0 or lease_seconds <= 0:
        raise ValueError("batch_size y lease_seconds deben ser positivos.")
    if not settings.MONGODB_ENABLED:
        return DispatchSummary(disabled=True)

    now = timezone.now()
    candidate_ids = list(
        _eligible_events(now)
        .order_by("created_at", "pk")
        .values_list("pk", flat=True)[:batch_size]
    )
    if not candidate_ids:
        return DispatchSummary()

    check_mongodb_connection()
    database = get_database()
    claimed_count = 0
    delivered_count = 0
    failed_count = 0

    for event_id in candidate_ids:
        claim_time = timezone.now()
        event = _claim_event(
            event_id,
            now=claim_time,
            lease_until=claim_time + timedelta(seconds=lease_seconds),
        )
        if event is None:
            continue
        claimed_count += 1
        document = _mongo_document(event)
        try:
            result = database[_COLLECTIONS[event.event_type]].update_one(
                {"_id": document["_id"]},
                {"$setOnInsert": document},
                upsert=True,
            )
            if not result.acknowledged:
                raise PyMongoError("MongoDB did not acknowledge the event write.")
        except (BSONError, PyMongoError) as error:
            _schedule_retry(event, error, now=timezone.now())
            failed_count += 1
            if isinstance(error, ConnectionFailure):
                break
        else:
            _mark_delivered(event, now=timezone.now())
            delivered_count += 1

    return DispatchSummary(
        claimed=claimed_count,
        delivered=delivered_count,
        failed=failed_count,
    )
