from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import RegistroActivo
from apps.core.text import normalizar_codigo


class Repuesto(RegistroActivo):
    sku = models.CharField(max_length=40, unique=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.CharField(max_length=500, blank=True)
    precio_referencia = models.DecimalField(max_digits=12, decimal_places=2)
    stock_actual = models.PositiveIntegerField(default=0, editable=False)
    stock_minimo = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "inventario_repuesto"
        ordering = ("sku",)
        verbose_name = "repuesto"
        verbose_name_plural = "repuestos"
        constraints = [
            models.CheckConstraint(
                condition=Q(precio_referencia__gte=0),
                name="inv_rep_precio_no_neg",
            ),
        ]

    def save(self, *args, **kwargs):
        self.sku = normalizar_codigo(self.sku)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.sku} — {self.nombre}"


class MovimientoInventario(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"
        AJUSTE = "AJUSTE", "Ajuste"

    repuesto = models.ForeignKey(
        Repuesto, on_delete=models.PROTECT, related_name="movimientos"
    )
    registrado_por = models.ForeignKey(
        "staff.Empleado",
        on_delete=models.PROTECT,
        related_name="movimientos_inventario",
        null=True,
        blank=True,
    )
    registrado_por_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimientos_inventario_registrados",
        null=True,
        blank=True,
    )
    recepcion_detalle = models.OneToOneField(
        "purchasing.DetalleRecepcion",
        on_delete=models.PROTECT,
        related_name="movimiento_inventario",
        null=True,
        blank=True,
    )
    repuesto_orden = models.OneToOneField(
        "workorders.RepuestoOrden",
        on_delete=models.PROTECT,
        related_name="movimiento_inventario",
        null=True,
        blank=True,
    )
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    delta = models.IntegerField()
    referencia = models.CharField(max_length=100, blank=True, null=True)
    observacion = models.CharField(max_length=500, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventario_movimiento"
        ordering = ("-creado_en", "-pk")
        verbose_name = "movimiento de inventario"
        verbose_name_plural = "movimientos de inventario"
        permissions = [
            ("adjust_stock", "Puede ajustar las existencias de repuestos"),
            ("view_operational_reports", "Puede consultar reportes operativos"),
            ("view_financial_reports", "Puede consultar reportes de facturación"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(delta=0),
                name="inv_mov_delta_no_cero",
            ),
            models.CheckConstraint(
                condition=(
                    Q(tipo="ENTRADA", delta__gt=0)
                    | Q(tipo="SALIDA", delta__lt=0)
                    | Q(tipo="AJUSTE", delta__gt=0)
                    | Q(tipo="AJUSTE", delta__lt=0)
                ),
                name="inv_mov_tipo_delta",
            ),
            models.CheckConstraint(
                condition=(
                    Q(recepcion_detalle__isnull=True)
                    | (
                        Q(tipo="ENTRADA", delta__gt=0)
                        & Q(repuesto_orden__isnull=True)
                    )
                ),
                name="inv_mov_recepcion_entrada",
            ),
            models.CheckConstraint(
                condition=(
                    Q(repuesto_orden__isnull=True)
                    | (
                        Q(tipo="SALIDA", delta__lt=0)
                        & Q(recepcion_detalle__isnull=True)
                    )
                ),
                name="inv_mov_orden_salida",
            ),
        ]

    def __str__(self):
        return f"{self.repuesto.sku}: {self.get_tipo_display()} {self.delta:+d}"
