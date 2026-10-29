from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class OrdenCompra(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        ENVIADA = "ENVIADA", "Enviada"
        PARCIALMENTE_RECIBIDA = "PARCIAL", "Parcialmente recibida"
        RECIBIDA = "RECIBIDA", "Recibida"
        CANCELADA = "CANCELADA", "Cancelada"

    numero = models.CharField(max_length=24, unique=True, editable=False)
    proveedor = models.ForeignKey(
        "suppliers.Proveedor", on_delete=models.PROTECT, related_name="ordenes_compra"
    )
    emitida_en = models.DateTimeField(auto_now_add=True)
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ordenes_compra"
    )
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.BORRADOR,
        db_index=True,
    )
    observaciones = models.CharField(max_length=1000, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchasing_ordencompra"
        ordering = ("-emitida_en",)
        verbose_name = "orden de compra"
        verbose_name_plural = "órdenes de compra"
        permissions = [
            ("manage_all_ordencompra", "Puede gestionar todas las órdenes de compra"),
        ]
        indexes = [
            models.Index(fields=("proveedor", "emitida_en"), name="po_prov_emitida"),
        ]

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f"OC-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    @property
    def total(self):
        return sum(
            (detalle.subtotal for detalle in self.detalles.all()),
            Decimal("0.00"),
        )

    @property
    def editable(self):
        return self.estado == self.Estado.BORRADOR

    def clean(self):
        if self.proveedor_id and not self.proveedor.activo:
            raise ValidationError({"proveedor": "No se puede pedir a un proveedor inactivo."})
        if self.pk and self.estado == self.Estado.CANCELADA and self.recepciones.exists():
            raise ValidationError("No se puede cancelar una orden con recepciones.")


class DetalleOrdenCompra(models.Model):
    orden = models.ForeignKey(
        OrdenCompra, on_delete=models.PROTECT, related_name="detalles"
    )
    repuesto = models.ForeignKey(
        "inventory.Repuesto", on_delete=models.PROTECT, related_name="detalles_compra"
    )
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "purchasing_detalleordencompra"
        constraints = [
            models.UniqueConstraint(fields=("orden", "repuesto"), name="po_line_orden_rep_uniq"),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="po_line_cant_pos"),
            models.CheckConstraint(condition=Q(precio_unitario__gte=0), name="po_line_precio_nn"),
        ]

    @property
    def subtotal(self):
        return Decimal(self.cantidad) * self.precio_unitario

    def clean(self):
        if self.orden_id and not self.orden.editable:
            raise ValidationError("Las líneas solo se editan en órdenes en borrador.")


class RecepcionMercaderia(models.Model):
    class Estado(models.TextChoices):
        REGISTRADA = "REGISTRADA", "Registrada"
        VALIDADA = "VALIDADA", "Validada"
        ANULADA = "ANULADA", "Anulada"

    orden_compra = models.ForeignKey(
        OrdenCompra, on_delete=models.PROTECT, related_name="recepciones"
    )
    numero_documento = models.CharField(max_length=60, unique=True)
    solicitud_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    recibida_en = models.DateTimeField()
    recibida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recepciones"
    )
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.REGISTRADA)
    observaciones = models.CharField(max_length=1000, blank=True, null=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "purchasing_recepcion"
        ordering = ("-recibida_en",)
        permissions = [
            ("receive_goods", "Puede registrar recepciones de mercadería"),
        ]


class DetalleRecepcion(models.Model):
    recepcion = models.ForeignKey(
        RecepcionMercaderia, on_delete=models.PROTECT, related_name="detalles"
    )
    detalle_orden = models.ForeignKey(
        DetalleOrdenCompra, on_delete=models.PROTECT, related_name="recepciones"
    )
    cantidad_recibida = models.PositiveIntegerField()
    cantidad_danada = models.PositiveIntegerField(default=0)
    observaciones = models.CharField(max_length=500, blank=True, null=True)

    class Meta:
        db_table = "purchasing_detallerecepcion"
        constraints = [
            models.UniqueConstraint(
                fields=("recepcion", "detalle_orden"),
                name="po_rec_detalle_uniq",
            ),
            models.CheckConstraint(
                condition=Q(cantidad_recibida__gt=0),
                name="po_rec_cant_pos",
            ),
            models.CheckConstraint(
                condition=Q(cantidad_danada__lte=models.F("cantidad_recibida")),
                name="po_rec_danada_le_rec",
            ),
        ]

    @property
    def cantidad_aceptada(self):
        return self.cantidad_recibida - self.cantidad_danada

    def clean(self):
        if (
            self.recepcion_id
            and self.detalle_orden_id
            and self.recepcion.orden_compra_id != self.detalle_orden.orden_id
        ):
            raise ValidationError(
                "La línea recibida debe pertenecer a la orden de compra de la recepción."
            )
