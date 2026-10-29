from decimal import Decimal
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class OrdenServicio(models.Model):
    class Estado(models.TextChoices):
        ABIERTA = "ABIERTA", "Abierta"
        DIAGNOSTICADA = "DIAGNOSTICADA", "Diagnosticada"
        EN_REPARACION = "EN_REPARACION", "En reparación"
        PENDIENTE_REPUESTOS = "PENDIENTE_REPUESTOS", "Pendiente de repuestos"
        TERMINADA = "TERMINADA", "Terminada"
        ENTREGADA = "ENTREGADA", "Entregada"

    numero = models.CharField(max_length=24, unique=True, editable=False)
    cliente = models.ForeignKey(
        "customers.Cliente", on_delete=models.PROTECT, related_name="ordenes_servicio"
    )
    vehiculo = models.ForeignKey(
        "customers.Vehiculo", on_delete=models.PROTECT, related_name="ordenes_servicio"
    )
    reserva = models.OneToOneField(
        "bookings.Reserva",
        on_delete=models.PROTECT,
        related_name="orden_servicio",
        null=True,
        blank=True,
    )
    mecanico = models.ForeignKey(
        "staff.Empleado",
        on_delete=models.PROTECT,
        related_name="ordenes_servicio",
        null=True,
        blank=True,
    )
    abierta_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ordenes_servicio_abiertas",
    )
    estado = models.CharField(
        max_length=24,
        choices=Estado.choices,
        default=Estado.ABIERTA,
        db_index=True,
    )
    fecha_apertura = models.DateTimeField(auto_now_add=True)
    diagnostico = models.TextField(blank=True)
    trabajos_solicitados = models.TextField(blank=True)
    trabajos_realizados = models.TextField(blank=True)
    observaciones = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "workorders_ordenservicio"
        ordering = ("-fecha_apertura",)
        verbose_name = "orden de servicio"
        verbose_name_plural = "órdenes de servicio"
        permissions = [
            ("manage_all_ordenservicio", "Puede gestionar todas las órdenes de servicio"),
            (
                "update_assigned_ordenservicio",
                "Puede actualizar diagnóstico y avance de órdenes asignadas",
            ),
        ]
        indexes = [
            models.Index(fields=("cliente", "fecha_apertura"), name="wo_cli_apertura"),
            models.Index(fields=("mecanico", "estado"), name="wo_mec_estado"),
        ]

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f"OS-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    @property
    def total(self):
        mano_obra = sum(
            (detalle.subtotal for detalle in self.detalles_servicio.all()),
            Decimal("0.00"),
        )
        repuestos = sum(
            (detalle.subtotal for detalle in self.detalles_repuesto.all()),
            Decimal("0.00"),
        )
        return mano_obra + repuestos

    def clean(self):
        errors = {}
        if self.vehiculo_id and self.cliente_id:
            if self.vehiculo.cliente_id != self.cliente_id:
                errors["vehiculo"] = "El vehículo no pertenece al cliente seleccionado."
        if self.reserva_id:
            if self.reserva.vehiculo_id != self.vehiculo_id:
                errors["reserva"] = "La reserva no corresponde al vehículo."
            if self.reserva.cliente_id != self.cliente_id:
                errors["reserva"] = "La reserva no corresponde al cliente."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.numero} — {self.vehiculo.patente}"


class DetalleServicio(models.Model):
    orden = models.ForeignKey(
        OrdenServicio, on_delete=models.PROTECT, related_name="detalles_servicio"
    )
    descripcion = models.CharField(max_length=200)
    horas = models.DecimalField(max_digits=7, decimal_places=2)
    precio_hora = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "workorders_detalleservicio"
        constraints = [
            models.CheckConstraint(condition=Q(horas__gt=0), name="wo_srv_horas_pos"),
            models.CheckConstraint(condition=Q(precio_hora__gte=0), name="wo_srv_precio_nn"),
        ]

    @property
    def subtotal(self):
        return self.horas * self.precio_hora

    def clean(self):
        if self.orden_id and self.orden.estado in {
            OrdenServicio.Estado.TERMINADA,
            OrdenServicio.Estado.ENTREGADA,
        }:
            raise ValidationError("No se pueden editar detalles de una orden terminada.")


class RepuestoOrden(models.Model):
    orden = models.ForeignKey(
        OrdenServicio, on_delete=models.PROTECT, related_name="detalles_repuesto"
    )
    repuesto = models.ForeignKey(
        "inventory.Repuesto", on_delete=models.PROTECT, related_name="ordenes_servicio"
    )
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "workorders_repuestoorden"
        constraints = [
            models.UniqueConstraint(fields=("orden", "repuesto"), name="wo_orden_repuesto_uniq"),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="wo_rep_cantidad_pos"),
            models.CheckConstraint(condition=Q(precio_unitario__gte=0), name="wo_rep_precio_nn"),
        ]

    @property
    def subtotal(self):
        return Decimal(self.cantidad) * self.precio_unitario

    def clean(self):
        if self.orden_id and self.orden.estado in {
            OrdenServicio.Estado.TERMINADA,
            OrdenServicio.Estado.ENTREGADA,
        }:
            raise ValidationError("No se pueden editar detalles de una orden terminada.")
