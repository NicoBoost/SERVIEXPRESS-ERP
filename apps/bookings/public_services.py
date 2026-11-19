import re
import uuid
from datetime import datetime, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Value
from django.db.models.functions import Lower, Replace, Trim, Upper
from django.utils import timezone

from apps.core.services.outbox import enqueue_audit_event
from apps.bookings.models import (
    BloqueoAgenda,
    Feriado,
    HorarioAtencion,
    Reserva,
    ServicioAgendable,
    SolicitudReservaPublica,
)
from apps.customers.models import Cliente, Vehiculo
from apps.staff.models import Empleado


ESTADOS_RESERVA_ACTIVOS = (
    Reserva.Estado.PENDIENTE,
    Reserva.Estado.CONFIRMADA,
    Reserva.Estado.EN_ATENCION,
)


def patente_canonica(value):
    return re.sub(r"[\s-]+", "", value or "").upper()


def _dia_horario(fecha):
    return HorarioAtencion.objects.filter(
        dia_semana=fecha.weekday(),
        activo=True,
    ).first()


def _mecanicos_servicio(servicio, *, bloquear=False):
    ids = list(
        servicio.mecanicos.filter(activo=True, es_mecanico=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    mecanicos = Empleado.objects.filter(pk__in=ids, activo=True, es_mecanico=True)
    if bloquear:
        mecanicos = mecanicos.select_for_update()
    return list(mecanicos.order_by("pk"))


def _reservas_superpuestas(inicio, termino):
    limite = inicio - timedelta(minutes=65535)
    return list(
        Reserva.objects.filter(
            estado__in=ESTADOS_RESERVA_ACTIVOS,
            inicio__lt=termino,
            inicio__gt=limite,
        ).select_related("mecanico", "vehiculo")
    )


def _solicitudes_superpuestas(inicio, termino, *, excluir_id=None):
    limite = inicio - timedelta(minutes=65535)
    solicitudes = SolicitudReservaPublica.objects.filter(
        estado=SolicitudReservaPublica.Estado.PENDIENTE_REVISION,
        inicio__lt=termino,
        inicio__gt=limite,
    ).select_related("mecanico")
    if excluir_id:
        solicitudes = solicitudes.exclude(pk=excluir_id)
    return list(solicitudes)


def _franja_disponible(
    *,
    servicio,
    inicio,
    mecanicos,
    vehiculo=None,
    patente=None,
    excluir_solicitud_id=None,
):
    if timezone.is_naive(inicio):
        raise ValidationError({"inicio": "La fecha y hora seleccionadas no son válidas."})
    ahora = timezone.now()
    fin = inicio + timedelta(minutes=servicio.duracion_minutos)
    inicio_local = timezone.localtime(inicio)
    horario = _dia_horario(inicio_local.date())
    if inicio <= ahora:
        return []
    if not horario or inicio_local.date().weekday() >= 5:
        return []
    if Feriado.objects.filter(fecha=inicio_local.date(), activo=True).exists():
        return []
    abre = timezone.make_aware(
        datetime.combine(inicio_local.date(), horario.apertura),
        timezone.get_current_timezone(),
    )
    cierra = timezone.make_aware(
        datetime.combine(inicio_local.date(), horario.cierre),
        timezone.get_current_timezone(),
    )
    if inicio < abre or fin > cierra:
        return []
    elapsed = inicio_local.hour * 60 + inicio_local.minute - (
        horario.apertura.hour * 60 + horario.apertura.minute
    )
    if inicio_local.second or inicio_local.microsecond or elapsed % horario.intervalo_minutos:
        return []
    if BloqueoAgenda.objects.filter(
        activo=True,
        inicio__lt=fin,
        termino__gt=inicio,
    ).exists():
        return []

    reservas = _reservas_superpuestas(inicio, fin)
    for reserva in reservas:
        if reserva.inicio + timedelta(minutes=reserva.duracion_minutos) <= inicio:
            continue
        if reserva.mecanico_id is None:
            return []
        if vehiculo and reserva.vehiculo_id == vehiculo.pk:
            return []
        if patente and patente_canonica(reserva.vehiculo.patente) == patente_canonica(patente):
            return []

    solicitudes = _solicitudes_superpuestas(
        inicio,
        fin,
        excluir_id=excluir_solicitud_id,
    )
    solicitudes = [
        solicitud
        for solicitud in solicitudes
        if solicitud.inicio + timedelta(minutes=solicitud.duracion_minutos) > inicio
    ]
    if patente:
        canonical_plate = patente_canonica(patente)
        if any(
            patente_canonica(solicitud.patente) == canonical_plate
            for solicitud in solicitudes
        ):
            return []

    mecanicos_ocupados = set()
    for reserva in reservas:
        if reserva.inicio + timedelta(minutes=reserva.duracion_minutos) > inicio:
            mecanicos_ocupados.add(reserva.mecanico_id)
    for solicitud in solicitudes:
        if solicitud.inicio + timedelta(minutes=solicitud.duracion_minutos) > inicio:
            if solicitud.mecanico_id is None:
                return []
            mecanicos_ocupados.add(solicitud.mecanico_id)
    disponibles = [
        mecanico
        for mecanico in mecanicos
        if mecanico.pk not in mecanicos_ocupados
    ]
    return disponibles


def horarios_disponibles(*, servicio, fecha, vehiculo=None, patente=None):
    servicio = ServicioAgendable.objects.filter(pk=servicio.pk, activo=True).first()
    if not servicio:
        return []
    horario = _dia_horario(fecha)
    if not horario or fecha.weekday() >= 5:
        return []
    mecanicos = _mecanicos_servicio(servicio)
    if not mecanicos:
        return []
    comienzo = datetime.combine(fecha, horario.apertura)
    cierre = datetime.combine(fecha, horario.cierre)
    zona = timezone.get_current_timezone()
    slots = []
    cursor = comienzo
    while cursor + timedelta(minutes=servicio.duracion_minutos) <= cierre:
        inicio = timezone.make_aware(cursor, zona)
        if _franja_disponible(
            servicio=servicio,
            inicio=inicio,
            mecanicos=mecanicos,
            vehiculo=vehiculo,
            patente=patente,
        ):
            slots.append(inicio)
        cursor += timedelta(minutes=horario.intervalo_minutos)
    return slots


def _seleccionar_mecanico(
    *, servicio, inicio, vehiculo=None, patente=None, excluir_solicitud_id=None
):
    mecanicos = _mecanicos_servicio(servicio, bloquear=True)
    libres = _franja_disponible(
        servicio=servicio,
        inicio=inicio,
        mecanicos=mecanicos,
        vehiculo=vehiculo,
        patente=patente,
        excluir_solicitud_id=excluir_solicitud_id,
    )
    if not libres:
        raise ValidationError(
            {"inicio": "Ese horario ya no está disponible. Selecciona otra hora."}
        )
    mecanico = libres[0]
    if connection.vendor == "oracle" and vehiculo:
        with connection.cursor() as cursor:
            cursor.callproc(
                "PKG_SERVIEXPRESS_ITER2.VALIDAR_RESERVA",
                [
                    None,
                    vehiculo.pk,
                    mecanico.pk,
                    inicio,
                    servicio.duracion_minutos,
                ],
            )
    return mecanico


@transaction.atomic
def crear_reserva_registrada(*, usuario, servicio_id, vehiculo_id, inicio):
    if not usuario.is_authenticated or not usuario.groups.filter(
        name="Cliente Web"
    ).exists():
        raise PermissionDenied
    cliente = getattr(usuario, "perfil_cliente", None)
    if not cliente:
        raise ValidationError("Tu cuenta no tiene un perfil de cliente asociado.")
    servicio = ServicioAgendable.objects.filter(pk=servicio_id, activo=True).first()
    vehiculo = Vehiculo.objects.select_for_update().filter(
        pk=vehiculo_id,
        cliente=cliente,
        activo=True,
    ).first()
    if not servicio or not vehiculo:
        raise ValidationError("El servicio o vehículo seleccionado ya no está disponible.")
    mecanico = _seleccionar_mecanico(
        servicio=servicio,
        inicio=inicio,
        vehiculo=vehiculo,
        patente=vehiculo.patente,
    )
    reserva = Reserva(
        cliente=cliente,
        vehiculo=vehiculo,
        mecanico=mecanico,
        inicio=inicio,
        duracion_minutos=servicio.duracion_minutos,
        servicio_solicitado=servicio.nombre,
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
    return reserva


@transaction.atomic
def crear_solicitud_invitado(*, datos, solicitud_id=None):
    solicitud_id = solicitud_id or uuid.uuid4()
    existente = SolicitudReservaPublica.objects.filter(
        solicitud_id=solicitud_id
    ).first()
    if existente:
        return existente, False
    servicio = ServicioAgendable.objects.filter(
        pk=datos["servicio"].pk,
        activo=True,
    ).first()
    if not servicio:
        raise ValidationError("El servicio seleccionado ya no está disponible.")
    patente = patente_canonica(datos["patente"])
    mecanico = _seleccionar_mecanico(
        servicio=servicio,
        inicio=datos["inicio"],
        patente=patente,
    )
    if not mecanico:
        raise ValidationError(
            {"inicio": "Ese horario ya no está disponible. Selecciona otra hora."}
        )
    try:
        with transaction.atomic():
            solicitud = SolicitudReservaPublica.objects.create(
                solicitud_id=solicitud_id,
                servicio=servicio,
                inicio=datos["inicio"],
                duracion_minutos=servicio.duracion_minutos,
                nombre=datos["nombre"].strip(),
                apellido=datos["apellido"].strip(),
                correo=datos["correo"].strip().lower(),
                telefono=datos["telefono"].strip(),
                patente=patente,
                marca=datos["marca"].strip(),
                modelo=datos["modelo"].strip(),
                anio=datos["anio"],
                mecanico=mecanico,
            )
    except IntegrityError:
        existente = SolicitudReservaPublica.objects.filter(
            solicitud_id=solicitud_id
        ).first()
        if existente:
            return existente, False
        raise
    enqueue_audit_event(
        action="booking.public_request_created",
        target_type="public_reservation_request",
        target_id=str(solicitud.solicitud_id),
        actor_user_id=None,
        metadata={
            "service_id": servicio.pk,
            "status": solicitud.estado,
        },
        dedupe_key=f"booking:public-request-created:{solicitud.solicitud_id}",
        correlation_id=str(solicitud.solicitud_id),
    )
    return solicitud, True


def _vehiculos_con_patente_canonica(patente):
    canonica = patente_canonica(patente)
    return list(
        Vehiculo.objects.annotate(
            patente_normalizada=Replace(
                Replace(Upper(Trim("patente")), Value(" "), Value("")),
                Value("-"),
                Value(""),
            )
        )
        .filter(patente_normalizada=canonica)
        .select_related("cliente")
        .order_by("pk")
    )


def coincidencias_cliente_solicitud(solicitud):
    def normalize_text(value):
        return re.sub(r"\s+", " ", value or "").strip().casefold()

    phone = re.sub(r"\D", "", solicitud.telefono)
    email = solicitud.correo.strip().casefold()
    candidates = Cliente.objects.annotate(
        correo_normalizado=Lower(Trim("correo"))
    ).filter(correo_normalizado=email).order_by("pk")
    return [
        cliente
        for cliente in candidates
        if re.sub(r"\D", "", cliente.telefono) == phone
        and normalize_text(cliente.nombre) == normalize_text(solicitud.nombre)
        and normalize_text(cliente.apellido) == normalize_text(solicitud.apellido)
    ]


@transaction.atomic
def revisar_solicitud_publica(
    *,
    solicitud_id,
    usuario,
    cliente_id,
    crear_cliente=False,
    documento="",
    inicio=None,
):
    if not usuario.has_perm("bookings.review_solicitudreservapublica"):
        raise PermissionDenied
    solicitud = SolicitudReservaPublica.objects.select_for_update().select_related(
        "servicio"
    ).get(pk=solicitud_id)
    if solicitud.estado != SolicitudReservaPublica.Estado.PENDIENTE_REVISION:
        raise ValidationError("La solicitud ya fue revisada.")
    inicio = inicio or solicitud.inicio
    cliente = None
    if crear_cliente:
        if not documento.strip():
            raise ValidationError({"documento": "El documento del cliente es obligatorio."})
        if coincidencias_cliente_solicitud(solicitud):
            raise ValidationError(
                {
                    "cliente": (
                        "Hay una ficha con los mismos datos normalizados. "
                        "Revísala y selecciónala en lugar de crear un duplicado."
                    )
                }
            )
        documento_normalizado = documento.strip().upper()
        cliente = Cliente.objects.filter(documento=documento_normalizado).first()
        if cliente:
            raise ValidationError(
                {"documento": "Ya existe un cliente con ese documento; selecciónalo en la lista."}
            )
        cliente = Cliente(
            documento=documento_normalizado,
            nombre=solicitud.nombre,
            apellido=solicitud.apellido,
            correo=solicitud.correo,
            telefono=solicitud.telefono,
        )
        cliente.full_clean()
        try:
            with transaction.atomic():
                cliente.save()
        except IntegrityError as error:
            raise ValidationError(
                {"documento": "Ese documento ya fue registrado; selecciona el cliente existente."}
            ) from error
    else:
        cliente = Cliente.objects.filter(pk=cliente_id, activo=True).first()
        if not cliente:
            raise ValidationError({"cliente": "Selecciona un cliente existente."})

    coincidencias = _vehiculos_con_patente_canonica(solicitud.patente)
    if len(coincidencias) > 1:
        raise ValidationError(
            "Hay más de un vehículo con esa patente normalizada; requiere revisión manual."
        )
    if coincidencias:
        vehiculo = coincidencias[0]
        if vehiculo.cliente_id != cliente.pk:
            raise ValidationError(
                "La patente ya está asociada a otro cliente. Revisa la identidad antes de continuar."
            )
    else:
        vehiculo = Vehiculo(
            cliente=cliente,
            patente=solicitud.patente,
            marca=solicitud.marca,
            modelo=solicitud.modelo,
            anio=solicitud.anio,
        )
        vehiculo.full_clean()
        try:
            with transaction.atomic():
                vehiculo.save()
        except IntegrityError as error:
            raise ValidationError(
                "La patente ya se registró; revisa la ficha del vehículo antes de continuar."
            ) from error

    Vehiculo.objects.select_for_update().get(pk=vehiculo.pk)
    mecanico = _seleccionar_mecanico(
        servicio=solicitud.servicio,
        inicio=inicio,
        vehiculo=vehiculo,
        patente=solicitud.patente,
        excluir_solicitud_id=solicitud.pk,
    )
    reserva = Reserva(
        cliente=cliente,
        vehiculo=vehiculo,
        mecanico=mecanico,
        inicio=inicio,
        duracion_minutos=solicitud.duracion_minutos,
        servicio_solicitado=solicitud.servicio.nombre,
        estado=Reserva.Estado.PENDIENTE,
    )
    reserva.full_clean()
    reserva.save()
    solicitud.reserva = reserva
    solicitud.estado = SolicitudReservaPublica.Estado.RESERVA_CREADA
    solicitud.save(update_fields=("reserva", "estado"))
    enqueue_audit_event(
        action="booking.public_request_reviewed",
        target_type="public_reservation_request",
        target_id=str(solicitud.solicitud_id),
        actor_user_id=usuario.pk,
        metadata={
            "status": solicitud.estado,
            "reservation_id": reserva.pk,
        },
        dedupe_key=f"booking:public-request-reviewed:{solicitud.solicitud_id}",
        correlation_id=str(solicitud.solicitud_id),
    )
    return reserva


@transaction.atomic
def rechazar_solicitud_publica(*, solicitud_id, usuario):
    if not usuario.has_perm("bookings.review_solicitudreservapublica"):
        raise PermissionDenied
    solicitud = SolicitudReservaPublica.objects.select_for_update().get(pk=solicitud_id)
    if solicitud.estado != SolicitudReservaPublica.Estado.PENDIENTE_REVISION:
        raise ValidationError("La solicitud ya fue revisada.")
    solicitud.estado = SolicitudReservaPublica.Estado.RECHAZADA
    solicitud.save(update_fields=("estado",))
    enqueue_audit_event(
        action="booking.public_request_rejected",
        target_type="public_reservation_request",
        target_id=str(solicitud.solicitud_id),
        actor_user_id=usuario.pk,
        metadata={"status": solicitud.estado},
        dedupe_key=f"booking:public-request-reviewed:{solicitud.solicitud_id}",
        correlation_id=str(solicitud.solicitud_id),
    )
    return solicitud
