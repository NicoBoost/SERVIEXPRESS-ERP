from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
import uuid


class Boleta(models.Model):
    orden_servicio = models.OneToOneField(
        "workorders.OrdenServicio",
        on_delete=models.PROTECT,
        related_name="boleta",
    )
    folio = models.CharField(max_length=40, unique=True)
    tipo_documento = models.CharField(
        max_length=24,
        default="INTERNO",
        editable=False,
    )
    emitida_en = models.DateTimeField()
    total = models.DecimalField(max_digits=12, decimal_places=2)
    datos_documento = models.TextField(default="{}")
    archivo = models.CharField(max_length=500, blank=True, null=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "billing_boleta"
        permissions = [
            ("issue_boleta", "Puede emitir boletas internas"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="bill_total_no_neg"),
        ]

    def clean(self):
        if self.orden_servicio_id and self.orden_servicio.estado != "TERMINADA":
            raise ValidationError("Solo se puede emitir una boleta para una orden terminada.")

    def save(self, *args, **kwargs):
        if not self.folio:
            self.folio = f"INT-{uuid.uuid4().hex[:16].upper()}"
        self.tipo_documento = "INTERNO"
        super().save(*args, **kwargs)
