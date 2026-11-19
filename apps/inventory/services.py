from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.services.outbox import enqueue_audit_event
from apps.inventory.models import MovimientoInventario, Repuesto


def validar_ajuste(tipo: str, delta: int) -> None:
    if tipo not in MovimientoInventario.Tipo.values:
        raise ValidationError(_("Tipo de movimiento no válido."))
    if delta == 0:
        raise ValidationError(_("El cambio de stock no puede ser cero."))
    if tipo == MovimientoInventario.Tipo.ENTRADA and delta < 0:
        raise ValidationError(_("Una entrada debe tener cantidad positiva."))
    if tipo == MovimientoInventario.Tipo.SALIDA and delta > 0:
        raise ValidationError(_("Una salida debe tener cantidad negativa."))


def ajustar_stock(
    *,
    repuesto_id: int,
    tipo: str,
    delta: int,
    empleado_id: int | None = None,
    usuario_id: int | None = None,
    referencia: str = "",
    observacion: str = "",
) -> None:
    validar_ajuste(tipo, delta)
    observacion = observacion.strip()
    referencia = referencia.strip()
    if not observacion:
        raise ValidationError(_("El motivo del movimiento es obligatorio."))
    with transaction.atomic():
        if connection.vendor == "oracle":
            with connection.cursor() as cursor:
                cursor.callproc(
                    "PKG_INVENTARIO.AJUSTAR_STOCK",
                    [
                        repuesto_id,
                        tipo,
                        delta,
                        empleado_id,
                        usuario_id,
                        referencia,
                        observacion,
                    ],
                )
            enqueue_audit_event(
                action="inventory.stock_adjusted",
                target_type="part",
                target_id=repuesto_id,
                actor_user_id=usuario_id,
                metadata={
                    "movement_type": tipo,
                    "delta": delta,
                    "employee_id": empleado_id,
                },
            )
            return
        actualizacion = Repuesto.objects.filter(pk=repuesto_id)
        if delta < 0:
            actualizacion = actualizacion.filter(stock_actual__gte=-delta)
        actualizadas = actualizacion.update(
            stock_actual=F("stock_actual") + delta,
            actualizado_en=timezone.now(),
        )
        if not actualizadas:
            if not Repuesto.objects.filter(pk=repuesto_id).exists():
                Repuesto.objects.get(pk=repuesto_id)
            raise ValidationError(_("Stock insuficiente para registrar la salida."))
        repuesto = Repuesto.objects.get(pk=repuesto_id)
        movimiento = MovimientoInventario.objects.create(
            repuesto=repuesto,
            registrado_por_id=empleado_id,
            registrado_por_usuario_id=usuario_id,
            tipo=tipo,
            delta=delta,
            referencia=referencia,
            observacion=observacion,
        )
        enqueue_audit_event(
            action="inventory.stock_adjusted",
            target_type="part",
            target_id=repuesto_id,
            actor_user_id=usuario_id,
            metadata={
                "movement_type": tipo,
                "delta": delta,
                "employee_id": empleado_id,
            },
            dedupe_key=f"inventory:movement:{movimiento.pk}",
        )


@transaction.atomic
def registrar_entrada_recepcion(*, detalle_id: int, usuario_id: int) -> None:
    from apps.purchasing.models import DetalleRecepcion

    detalle = (
        DetalleRecepcion.objects.select_for_update()
        .select_related("detalle_orden__repuesto", "recepcion")
        .get(pk=detalle_id)
    )
    if detalle.cantidad_aceptada <= 0:
        return
    if MovimientoInventario.objects.filter(recepcion_detalle=detalle).exists():
        return
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER3.REGISTRAR_ENTRADA_RECEPCION",
                [detalle.pk, usuario_id],
            )
        enqueue_audit_event(
            action="inventory.receipt_stocked",
            target_type="receipt_detail",
            target_id=detalle.pk,
            actor_user_id=usuario_id,
            metadata={"accepted_quantity": detalle.cantidad_aceptada},
            dedupe_key=f"inventory:receipt-detail:{detalle.pk}",
        )
        return
    actualizadas = Repuesto.objects.filter(
        pk=detalle.detalle_orden.repuesto_id
    ).update(
        stock_actual=F("stock_actual") + detalle.cantidad_aceptada,
        actualizado_en=timezone.now(),
    )
    if not actualizadas:
        Repuesto.objects.get(pk=detalle.detalle_orden.repuesto_id)
        raise ValidationError(_("El repuesto de la recepción no existe."))
    repuesto = Repuesto.objects.get(pk=detalle.detalle_orden.repuesto_id)
    MovimientoInventario.objects.create(
        repuesto=repuesto,
        registrado_por_usuario_id=usuario_id,
        recepcion_detalle=detalle,
        tipo=MovimientoInventario.Tipo.ENTRADA,
        delta=detalle.cantidad_aceptada,
        referencia=detalle.recepcion.numero_documento,
        observacion=(
            detalle.observaciones or detalle.recepcion.observaciones
        )[:500],
    )
    enqueue_audit_event(
        action="inventory.receipt_stocked",
        target_type="receipt_detail",
        target_id=detalle.pk,
        actor_user_id=usuario_id,
        metadata={"accepted_quantity": detalle.cantidad_aceptada},
        dedupe_key=f"inventory:receipt-detail:{detalle.pk}",
    )


@transaction.atomic
def consumir_repuesto_orden(*, detalle_id: int, usuario_id: int) -> None:
    from apps.workorders.models import RepuestoOrden

    detalle = (
        RepuestoOrden.objects.select_for_update()
        .select_related("orden", "repuesto")
        .get(pk=detalle_id)
    )
    if MovimientoInventario.objects.filter(repuesto_orden=detalle).exists():
        return
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER3.CONSUMIR_REPUESTO_ORDEN",
                [detalle.pk, usuario_id],
            )
        enqueue_audit_event(
            action="inventory.workorder_part_consumed",
            target_type="workorder_part_detail",
            target_id=detalle.pk,
            actor_user_id=usuario_id,
            metadata={"quantity": detalle.cantidad},
            dedupe_key=f"inventory:workorder-part:{detalle.pk}",
        )
        return
    actualizadas = Repuesto.objects.filter(
        pk=detalle.repuesto_id,
        stock_actual__gte=detalle.cantidad,
    ).update(
        stock_actual=F("stock_actual") - detalle.cantidad,
        actualizado_en=timezone.now(),
    )
    if not actualizadas:
        repuesto = Repuesto.objects.get(pk=detalle.repuesto_id)
        raise ValidationError(
            _("Stock insuficiente para consumir %(sku)s (disponible: %(stock)s).")
            % {"sku": repuesto.sku, "stock": repuesto.stock_actual}
        )
    MovimientoInventario.objects.create(
        repuesto_id=detalle.repuesto_id,
        registrado_por_usuario_id=usuario_id,
        repuesto_orden=detalle,
        tipo=MovimientoInventario.Tipo.SALIDA,
        delta=-detalle.cantidad,
        referencia=detalle.orden.numero,
        observacion=f"Consumo aplicado al finalizar la orden {detalle.orden.numero}.",
    )
    enqueue_audit_event(
        action="inventory.workorder_part_consumed",
        target_type="workorder_part_detail",
        target_id=detalle.pk,
        actor_user_id=usuario_id,
        metadata={"quantity": detalle.cantidad},
        dedupe_key=f"inventory:workorder-part:{detalle.pk}",
    )
