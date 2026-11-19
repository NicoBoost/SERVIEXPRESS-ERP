import uuid

from django.db import models
from django.utils import timezone


class RegistroActivo(models.Model):
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OutboxEvent(models.Model):
    class Type(models.TextChoices):
        AUDIT = "audit", "Auditoría"
        WORKORDER = "workorder", "Orden de trabajo"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        PROCESSING = "processing", "En proceso"
        DELIVERED = "delivered", "Entregado"

    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event_type = models.CharField(max_length=16, choices=Type.choices)
    action = models.CharField(max_length=100)
    aggregate_type = models.CharField(max_length=80)
    aggregate_id = models.CharField(max_length=100)
    occurred_at = models.DateTimeField(default=timezone.now)
    payload = models.JSONField(default=dict)
    dedupe_key = models.CharField(max_length=200, unique=True, null=True, blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    attempts = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    locked_until = models.DateTimeField(null=True, blank=True)
    claim_token = models.UUIDField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    last_error_code = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_outbox_event"
        ordering = ("created_at", "pk")
        indexes = [
            models.Index(
                fields=("status", "next_attempt_at", "created_at"),
                name="core_outbox_dispatch",
            ),
        ]
