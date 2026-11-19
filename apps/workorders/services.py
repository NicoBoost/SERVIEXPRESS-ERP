import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from apps.bookings.models import Reserva
from apps.core.services.outbox import enqueue_workorder_event
from apps.inventory.services import consumir_repuesto_orden
from apps.workorders.models import OrdenServicio


@transaction.atomic
def abrir_orden(*, datos, usuario):
    if not usuario.has_perm("workorders.add_ordenservicio"):
        raise PermissionDenied
    datos = dict(datos)
    reserva = datos.pop("reserva", None)
    vehiculo = datos["vehiculo"]
    datos.pop("vehiculo")
    if reserva:
        reserva = Reserva.objects.select_for_update().get(pk=reserva.pk)
        if reserva.estado not in {Reserva.Estado.CONFIRMADA, Reserva.Estado.PENDIENTE}:
            raise ValidationError("La reserva no está disponible para abrir una orden.")
        if OrdenServicio.objects.filter(reserva=reserva).exists():
            raise ValidationError("Esta reserva ya tiene una orden de servicio.")
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER2.VALIDAR_APERTURA_ORDEN",
                [reserva.pk if reserva else None],
            )
    orden = OrdenServicio(
        **datos,
        cliente=vehiculo.cliente,
        vehiculo=vehiculo,
        reserva=reserva,
        abierta_por=usuario,
        numero=f"OS-{uuid.uuid4().hex[:12].upper()}",
    )
    orden.full_clean()
    orden.save()
    enqueue_workorder_event(
        action="workorder.opened",
        order_id=orden.pk,
        order_number=orden.numero,
        actor_user_id=usuario.pk,
        to_state=orden.estado,
        dedupe_key=f"workorder:opened:{orden.pk}",
    )
    if reserva:
        reserva.estado = Reserva.Estado.EN_ATENCION
        reserva.save(update_fields=("estado", "actualizado_en"))
    return orden


@transaction.atomic
def actualizar_orden(*, orden_id, datos, usuario):
    orden = OrdenServicio.objects.select_for_update().get(pk=orden_id)
    is_manager = usuario.has_perm("workorders.manage_all_ordenservicio")
    employee = getattr(usuario, "perfil_empleado", None)
    is_assigned_mechanic = (
        usuario.has_perm("workorders.update_assigned_ordenservicio")
        and employee is not None
        and orden.mecanico_id == employee.pk
    )
    if not (is_manager or is_assigned_mechanic):
        raise PermissionDenied
    if is_assigned_mechanic and not is_manager:
        allowed_fields = {"diagnostico", "trabajos_realizados", "observaciones"}
        if set(datos) - allowed_fields:
            raise PermissionDenied
    if orden.estado in {OrdenServicio.Estado.TERMINADA, OrdenServicio.Estado.ENTREGADA}:
        raise ValidationError("No se puede editar una orden terminada o entregada.")
    datos = dict(datos)
    vehiculo = datos.pop("vehiculo", orden.vehiculo)
    reserva = datos.pop("reserva", orden.reserva)
    if vehiculo.pk != orden.vehiculo_id or (
        reserva.pk if reserva else None
    ) != orden.reserva_id:
        raise ValidationError("El vehículo y la reserva no se pueden cambiar en una orden abierta.")
    changed_fields = [
        field
        for field, value in datos.items()
        if getattr(orden, field) != value
    ]
    for field, value in datos.items():
        setattr(orden, field, value)
    orden.full_clean()
    orden.save()
    if changed_fields:
        enqueue_workorder_event(
            action="workorder.updated",
            order_id=orden.pk,
            order_number=orden.numero,
            actor_user_id=usuario.pk,
            changed_fields=changed_fields,
            dedupe_key=(
                f"workorder:updated:{orden.pk}:{orden.actualizado_en.isoformat()}"
            ),
        )
    return orden


@transaction.atomic
def cambiar_estado_orden(*, orden_id, estado, usuario):
    orden = OrdenServicio.objects.select_for_update().get(pk=orden_id)
    employee = getattr(usuario, "perfil_empleado", None)
    is_assigned_mechanic = (
        usuario.has_perm("workorders.update_assigned_ordenservicio")
        and employee is not None
        and orden.mecanico_id == employee.pk
    )
    if not (
        usuario.has_perm("workorders.manage_all_ordenservicio")
        or is_assigned_mechanic
    ):
        raise PermissionDenied
    transiciones = {
        OrdenServicio.Estado.ABIERTA: {
            OrdenServicio.Estado.DIAGNOSTICADA,
        },
        OrdenServicio.Estado.DIAGNOSTICADA: {
            OrdenServicio.Estado.EN_REPARACION,
            OrdenServicio.Estado.PENDIENTE_REPUESTOS,
        },
        OrdenServicio.Estado.EN_REPARACION: {
            OrdenServicio.Estado.PENDIENTE_REPUESTOS,
            OrdenServicio.Estado.TERMINADA,
        },
        OrdenServicio.Estado.PENDIENTE_REPUESTOS: {
            OrdenServicio.Estado.EN_REPARACION,
        },
        OrdenServicio.Estado.TERMINADA: set(),
        OrdenServicio.Estado.ENTREGADA: set(),
    }
    if estado not in transiciones[orden.estado]:
        raise ValidationError("Transición de estado de orden no permitida.")
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER2.VALIDAR_ESTADO_ORDEN",
                [orden.pk, estado],
            )
    if estado == OrdenServicio.Estado.TERMINADA:
        for detalle in orden.detalles_repuesto.order_by("repuesto_id", "pk"):
            consumir_repuesto_orden(
                detalle_id=detalle.pk,
                usuario_id=usuario.pk,
            )
    previous_state = orden.estado
    orden.estado = estado
    orden.save(update_fields=("estado", "actualizado_en"))
    enqueue_workorder_event(
        action="workorder.state_changed",
        order_id=orden.pk,
        order_number=orden.numero,
        actor_user_id=usuario.pk,
        from_state=previous_state,
        to_state=estado,
        dedupe_key=(
            f"workorder:state:{orden.pk}:{orden.actualizado_en.isoformat()}"
        ),
    )
    if estado == OrdenServicio.Estado.TERMINADA and orden.reserva_id:
        reserva = Reserva.objects.select_for_update().get(pk=orden.reserva_id)
        reserva.estado = Reserva.Estado.COMPLETADA
        reserva.save(update_fields=("estado", "actualizado_en"))
    return orden
