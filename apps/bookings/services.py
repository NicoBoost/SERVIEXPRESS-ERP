from datetime import timedelta
import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from apps.core.services.outbox import enqueue_audit_event
from apps.bookings.models import Feriado, Reserva


ESTADOS_QUE_RESERVAN_HORARIO = (
    Reserva.Estado.PENDIENTE,
    Reserva.Estado.CONFIRMADA,
    Reserva.Estado.EN_ATENCION,
)


def _validar_dia_habil(inicio):
    inicio_local = timezone.localtime(inicio)
    if inicio_local.weekday() >= 5:
        raise ValidationError({"inicio": "Las reservas solo están disponibles en días hábiles."})
    if Feriado.objects.filter(fecha=inicio_local.date(), activo=True).exists():
        raise ValidationError({"inicio": "No se pueden registrar reservas en un día feriado."})


def _validar_disponibilidad(
    *, inicio, duracion_minutos, mecanico_id, vehiculo_id, reserva_id=None
):
    if inicio <= timezone.now():
        raise ValidationError({"inicio": "La reserva debe comenzar en el futuro."})
    if duracion_minutos <= 0:
        raise ValidationError({"duracion_minutos": "La duración debe ser mayor que cero."})
    _validar_dia_habil(inicio)
    fin = inicio + timedelta(minutes=duracion_minutos)
    recursos = Q(vehiculo_id=vehiculo_id)
    if mecanico_id is not None:
        recursos |= Q(mecanico_id=mecanico_id)
    reservas = Reserva.objects.filter(
        estado__in=ESTADOS_QUE_RESERVAN_HORARIO,
        inicio__lt=fin,
        inicio__gt=inicio - timedelta(minutes=32767),
    ).filter(recursos)
    if reserva_id:
        reservas = reservas.exclude(pk=reserva_id)
    reservas = [
        reserva
        for reserva in reservas
        if reserva.inicio + timedelta(minutes=reserva.duracion_minutos) > inicio
    ]
    if reservas:
        raise ValidationError(
            {"inicio": "El vehículo o mecánico ya tiene una reserva en ese intervalo."}
        )


def _validar_reserva_oracle(
    *, reserva_id, inicio, duracion_minutos, mecanico_id, vehiculo_id
):
    if connection.vendor == "oracle":
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER2.VALIDAR_RESERVA",
                [reserva_id, vehiculo_id, mecanico_id, inicio, duracion_minutos],
            )


@transaction.atomic
def crear_reserva(*, datos, usuario, solicitud_id=None):
    es_cliente = usuario.groups.filter(name="Cliente Web").exists()
    if es_cliente:
        cliente = getattr(usuario, "perfil_cliente", None)
        if not cliente or datos["cliente"].pk != cliente.pk or datos.get("mecanico"):
            raise PermissionDenied
    elif not usuario.has_perm("bookings.add_reserva"):
        raise PermissionDenied
    solicitud_id = solicitud_id or uuid.uuid4()
    existente = Reserva.objects.filter(solicitud_id=solicitud_id).first()
    if existente:
        if es_cliente and existente.cliente_id != cliente.pk:
            raise PermissionDenied
        return existente, False
    from apps.customers.models import Vehiculo

    Vehiculo.objects.select_for_update().get(pk=datos["vehiculo"].pk)
    if datos.get("mecanico"):
        from apps.staff.models import Empleado

        Empleado.objects.select_for_update().get(pk=datos["mecanico"].pk)
    _validar_disponibilidad(
        inicio=datos["inicio"],
        duracion_minutos=datos["duracion_minutos"],
        mecanico_id=datos.get("mecanico").pk if datos.get("mecanico") else None,
        vehiculo_id=datos["vehiculo"].pk,
    )
    _validar_reserva_oracle(
        reserva_id=None,
        inicio=datos["inicio"],
        duracion_minutos=datos["duracion_minutos"],
        mecanico_id=datos.get("mecanico").pk if datos.get("mecanico") else None,
        vehiculo_id=datos["vehiculo"].pk,
    )
    reserva = Reserva(
        **datos,
        solicitud_id=solicitud_id,
        estado=Reserva.Estado.PENDIENTE,
    )
    reserva.full_clean()
    reserva.save()
    enqueue_audit_event(
        action="booking.created",
        target_type="reservation",
        target_id=reserva.pk,
        actor_user_id=usuario.pk,
        metadata={"status": reserva.estado},
        dedupe_key=f"booking:created:{reserva.pk}",
    )
    return reserva, True


@transaction.atomic
def actualizar_reserva(*, reserva_id, datos, usuario):
    if not usuario.has_perm("bookings.manage_all_reservas"):
        raise PermissionDenied
    reserva = Reserva.objects.select_for_update().get(pk=reserva_id)
    if reserva.estado in {Reserva.Estado.CANCELADA, Reserva.Estado.COMPLETADA}:
        raise ValidationError("No se puede editar una reserva cancelada o completada.")
    from apps.customers.models import Vehiculo

    Vehiculo.objects.select_for_update().get(pk=datos["vehiculo"].pk)
    if datos.get("mecanico"):
        from apps.staff.models import Empleado

        Empleado.objects.select_for_update().get(pk=datos["mecanico"].pk)
    changed_fields = [
        field
        for field, value in datos.items()
        if getattr(reserva, field) != value
    ]
    _validar_disponibilidad(
        inicio=datos["inicio"],
        duracion_minutos=datos["duracion_minutos"],
        mecanico_id=datos.get("mecanico").pk if datos.get("mecanico") else None,
        vehiculo_id=datos["vehiculo"].pk,
        reserva_id=reserva.pk,
    )
    _validar_reserva_oracle(
        reserva_id=reserva.pk,
        inicio=datos["inicio"],
        duracion_minutos=datos["duracion_minutos"],
        mecanico_id=datos.get("mecanico").pk if datos.get("mecanico") else None,
        vehiculo_id=datos["vehiculo"].pk,
    )
    for field, value in datos.items():
        setattr(reserva, field, value)
    reserva.full_clean()
    reserva.save()
    if changed_fields:
        enqueue_audit_event(
            action="booking.updated",
            target_type="reservation",
            target_id=reserva.pk,
            actor_user_id=usuario.pk,
            metadata={"changed_fields": sorted(changed_fields)},
            dedupe_key=(
                f"booking:updated:{reserva.pk}:{reserva.actualizado_en.isoformat()}"
            ),
        )
    return reserva


@transaction.atomic
def cancelar_reserva(*, reserva_id, usuario):
    reserva = Reserva.objects.select_for_update().get(pk=reserva_id)
    if reserva.estado not in {Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA}:
        raise ValidationError("Solo se pueden cancelar reservas pendientes o confirmadas.")
    if not usuario.has_perm("bookings.manage_all_reservas"):
        cliente = getattr(usuario, "perfil_cliente", None)
        if not cliente or reserva.cliente_id != cliente.pk:
            raise ValidationError("No puedes cancelar esta reserva.")
    reserva.estado = Reserva.Estado.CANCELADA
    reserva.save(update_fields=("estado", "actualizado_en"))
    enqueue_audit_event(
        action="booking.cancelled",
        target_type="reservation",
        target_id=reserva.pk,
        actor_user_id=usuario.pk,
        metadata={"status": reserva.estado},
        dedupe_key=(
            f"booking:cancelled:{reserva.pk}:{reserva.actualizado_en.isoformat()}"
        ),
    )
    return reserva


@transaction.atomic
def confirmar_reserva(*, reserva_id, usuario):
    if not usuario.has_perm("bookings.manage_all_reservas"):
        raise PermissionDenied
    reserva = Reserva.objects.select_for_update().get(pk=reserva_id)
    if reserva.estado != Reserva.Estado.PENDIENTE:
        raise ValidationError("Solo se pueden confirmar reservas pendientes.")
    reserva.estado = Reserva.Estado.CONFIRMADA
    reserva.save(update_fields=("estado", "actualizado_en"))
    enqueue_audit_event(
        action="booking.confirmed",
        target_type="reservation",
        target_id=reserva.pk,
        actor_user_id=usuario.pk,
        metadata={"status": reserva.estado},
        dedupe_key=(
            f"booking:confirmed:{reserva.pk}:{reserva.actualizado_en.isoformat()}"
        ),
    )
    return reserva
