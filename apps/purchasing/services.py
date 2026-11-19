from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.services.outbox import enqueue_audit_event
from apps.purchasing.models import (
    DetalleOrdenCompra,
    DetalleRecepcion,
    OrdenCompra,
    RecepcionMercaderia,
)
from apps.inventory.services import registrar_entrada_recepcion


@transaction.atomic
def crear_orden_compra(*, proveedor, usuario, observaciones=""):
    if not usuario.has_perm("purchasing.add_ordencompra"):
        raise PermissionDenied
    if not proveedor.activo:
        raise ValidationError("No se puede crear una orden para un proveedor inactivo.")
    orden = OrdenCompra(
        proveedor=proveedor,
        responsable=usuario,
        observaciones=observaciones,
    )
    orden.save()
    enqueue_audit_event(
        action="purchasing.order_created",
        target_type="purchase_order",
        target_id=orden.pk,
        actor_user_id=usuario.pk,
        metadata={"status": orden.estado},
        dedupe_key=f"purchasing:order-created:{orden.pk}",
    )
    return orden


@transaction.atomic
def cambiar_estado_compra(*, orden_id, nuevo_estado, usuario):
    if not usuario.has_perm("purchasing.manage_all_ordencompra"):
        raise PermissionDenied
    orden = OrdenCompra.objects.select_for_update().get(pk=orden_id)
    if nuevo_estado == OrdenCompra.Estado.ENVIADA:
        if orden.estado != OrdenCompra.Estado.BORRADOR or not orden.detalles.exists():
            raise ValidationError("Solo se pueden enviar borradores con al menos una línea.")
    elif nuevo_estado == OrdenCompra.Estado.CANCELADA:
        if orden.estado not in {OrdenCompra.Estado.BORRADOR, OrdenCompra.Estado.ENVIADA}:
            raise ValidationError("No se puede cancelar una orden que ya tenga recepción.")
        if orden.recepciones.exists():
            raise ValidationError("La orden tiene recepciones y no puede cancelarse.")
    else:
        raise ValidationError("El estado solicitado solo puede cambiar mediante recepción.")

    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER2.VALIDAR_ESTADO_COMPRA",
                [orden.pk, nuevo_estado],
            )
    previous_state = orden.estado
    orden.estado = nuevo_estado
    orden.save(update_fields=("estado", "actualizado_en"))
    enqueue_audit_event(
        action="purchasing.order_state_changed",
        target_type="purchase_order",
        target_id=orden.pk,
        actor_user_id=usuario.pk,
        metadata={"from_state": previous_state, "to_state": nuevo_estado},
        dedupe_key=(
            f"purchasing:order-state:{orden.pk}:{orden.actualizado_en.isoformat()}"
        ),
    )
    return orden


@transaction.atomic
def registrar_recepcion(
    *,
    orden_id,
    usuario,
    solicitud_id,
    numero_documento,
    observaciones,
    lineas,
):
    if not (
        usuario.has_perm("purchasing.receive_goods")
        or usuario.has_perm("purchasing.manage_all_ordencompra")
    ):
        raise PermissionDenied
    existente = RecepcionMercaderia.objects.filter(
        solicitud_id=solicitud_id
    ).first()
    if existente:
        if (
            existente.orden_compra_id != orden_id
            or existente.recibida_por_id != usuario.pk
        ):
            raise PermissionDenied
        return existente, False

    orden = OrdenCompra.objects.select_for_update().get(pk=orden_id)
    if orden.estado not in {
        OrdenCompra.Estado.ENVIADA,
        OrdenCompra.Estado.PARCIALMENTE_RECIBIDA,
    }:
        raise ValidationError("Solo se reciben órdenes enviadas o parcialmente recibidas.")
    recibidos_ids = set()
    detalles = {}
    for linea in lineas:
        detalle_id = linea["detalle_orden_id"]
        if detalle_id in recibidos_ids:
            raise ValidationError("Una línea de compra no puede repetirse en la recepción.")
        recibidos_ids.add(detalle_id)
        try:
            detalle = DetalleOrdenCompra.objects.select_for_update().get(
                pk=detalle_id, orden=orden
            )
        except DetalleOrdenCompra.DoesNotExist as error:
            raise ValidationError("La línea recibida no pertenece a esta orden.") from error
        previo = (
            DetalleRecepcion.objects.filter(detalle_orden=detalle)
            .exclude(recepcion__estado=RecepcionMercaderia.Estado.ANULADA)
            .aggregate(total=Sum("cantidad_recibida"))["total"]
            or 0
        )
        recibida = linea["cantidad_recibida"]
        danada = linea["cantidad_danada"]
        if recibida <= 0 or danada < 0 or danada > recibida:
            raise ValidationError("Las cantidades recibidas o dañadas no son válidas.")
        if previo + recibida > detalle.cantidad:
            raise ValidationError(
                f"La recepción supera lo pendiente para {detalle.repuesto.sku}."
            )
        detalles[detalle_id] = detalle

    if not recibidos_ids:
        raise ValidationError("La recepción debe incluir al menos una línea.")
    if RecepcionMercaderia.objects.filter(
        numero_documento=numero_documento.strip()
    ).exists():
        raise ValidationError("Ese documento ya fue registrado.")
    try:
        with transaction.atomic():
            recepcion = RecepcionMercaderia.objects.create(
                orden_compra=orden,
                numero_documento=numero_documento.strip(),
                solicitud_id=solicitud_id,
                recibida_en=timezone.now(),
                recibida_por=usuario,
                observaciones=observaciones.strip(),
            )
    except IntegrityError as error:
        raise ValidationError(
            "El documento o la solicitud ya fue registrada."
        ) from error
    lineas_creadas = []
    for linea in lineas:
        detalle_recepcion = DetalleRecepcion.objects.create(
            recepcion=recepcion,
            detalle_orden=detalles[linea["detalle_orden_id"]],
            cantidad_recibida=linea["cantidad_recibida"],
            cantidad_danada=linea["cantidad_danada"],
            observaciones=linea["observaciones"].strip(),
        )
        lineas_creadas.append(detalle_recepcion)

    for detalle_recepcion in sorted(
        lineas_creadas,
        key=lambda item: item.detalle_orden.repuesto_id,
    ):
        registrar_entrada_recepcion(
            detalle_id=detalle_recepcion.pk,
            usuario_id=usuario.pk,
        )

    todo_recibido = True
    for detalle in orden.detalles.all():
        recibido = (
            DetalleRecepcion.objects.filter(detalle_orden=detalle)
            .exclude(recepcion__estado=RecepcionMercaderia.Estado.ANULADA)
            .aggregate(total=Sum("cantidad_recibida"))["total"]
            or 0
        )
        if recibido < detalle.cantidad:
            todo_recibido = False
            break
    orden.estado = (
        OrdenCompra.Estado.RECIBIDA
        if todo_recibido
        else OrdenCompra.Estado.PARCIALMENTE_RECIBIDA
    )
    orden.save(update_fields=("estado", "actualizado_en"))
    enqueue_audit_event(
        action="purchasing.receipt_registered",
        target_type="goods_receipt",
        target_id=recepcion.pk,
        actor_user_id=usuario.pk,
        metadata={
            "line_count": len(lineas_creadas),
            "purchase_order_id": orden.pk,
            "purchase_order_status": orden.estado,
        },
        dedupe_key=f"purchasing:receipt:{solicitud_id}",
        correlation_id=str(solicitud_id),
    )
    return recepcion, True
