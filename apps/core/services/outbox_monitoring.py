from dataclasses import dataclass

from django.db.models import Count, Q
from django.utils import timezone

from apps.core.models import OutboxEvent


@dataclass(frozen=True)
class OutboxStatusSnapshot:
    pending: int
    failed: int
    processing: int
    delivered: int
    expired_processing: int
    total: int


def get_outbox_status(*, now=None) -> OutboxStatusSnapshot:
    now = now or timezone.now()
    status = OutboxEvent.Status
    counts = OutboxEvent.objects.aggregate(
        pending=Count(
            "pk",
            filter=Q(status=status.PENDING, last_error_code=""),
        ),
        failed=Count(
            "pk",
            filter=Q(status=status.PENDING) & ~Q(last_error_code=""),
        ),
        processing=Count("pk", filter=Q(status=status.PROCESSING)),
        delivered=Count("pk", filter=Q(status=status.DELIVERED)),
        expired_processing=Count(
            "pk",
            filter=Q(status=status.PROCESSING)
            & (Q(locked_until__lte=now) | Q(locked_until__isnull=True)),
        ),
        total=Count("pk"),
    )
    return OutboxStatusSnapshot(**counts)
