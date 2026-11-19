import hashlib
import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Value
from django.db.models.functions import Lower, Replace, Trim, Upper
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import RegistroCliente, RegistroIntegridad
from apps.accounts.rut import (
    canonical_rut,
    normalize_person_name,
    rut_without_separator,
)
from apps.core.services.outbox import enqueue_audit_event
from apps.customers.models import Cliente, Vehiculo

logger = logging.getLogger(__name__)
CONSENT_VERSION = "2026-10"
TOKEN_LIFETIME = timedelta(hours=24)
REGISTRATION_RATE_LIMIT = 5
REGISTRATION_RATE_WINDOW = 60 * 60


def email_delivery_configured():
    if settings.EMAIL_BACKEND in {
        "django.core.mail.backends.console.EmailBackend",
        "django.core.mail.backends.locmem.EmailBackend",
    }:
        return settings.DEBUG
    if settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend":
        return bool(settings.EMAIL_HOST.strip() and settings.DEFAULT_FROM_EMAIL.strip())
    return False


def rate_limited(request, action, *, limit=REGISTRATION_RATE_LIMIT):
    remote_addr = request.META.get("REMOTE_ADDR", "unknown")
    key = hashlib.sha256(f"{action}:{remote_addr}".encode()).hexdigest()
    cache_key = f"accounts:rate:{key}"
    if cache.add(cache_key, 1, timeout=REGISTRATION_RATE_WINDOW):
        return False
    try:
        count = cache.incr(cache_key)
    except ValueError:
        cache.add(cache_key, 1, timeout=REGISTRATION_RATE_WINDOW)
        return False
    return count > limit


def _lock_registration_records():
    RegistroIntegridad.objects.select_for_update().get(pk=1)


def clientes_coincidentes_registro(*, rut, email):
    canonical_stored_rut = Replace(
        Replace(
            Replace(Upper(Trim("documento")), Value("."), Value("")),
            Value(" "),
            Value(""),
        ),
        Value("-"),
        Value(""),
    )
    normalized_email = Lower(Trim("correo"))
    return list(
        Cliente.objects.annotate(
            rut_normalizado=canonical_stored_rut,
            correo_normalizado=normalized_email,
        )
        .filter(
            models_q_rut_or_email(
                rut_without_separator(rut),
                email.strip().casefold(),
            )
        )
        .order_by("pk")
    )


def models_q_rut_or_email(rut, email):
    from django.db.models import Q

    return Q(rut_normalizado=rut) | Q(correo_normalizado=email)


def _same_verified_identity(client, registration, user):
    return (
        rut_without_separator(client.documento) == rut_without_separator(registration.rut)
        and client.correo.strip().casefold() == user.email.strip().casefold()
        and normalize_person_name(client.nombre)
        == normalize_person_name(user.first_name)
        and normalize_person_name(client.apellido)
        == normalize_person_name(user.last_name)
        and (client.usuario_id is None or client.usuario_id == user.pk)
    )


def _issue_verification(registration, *, verification_base_url):
    raw_token = secrets.token_urlsafe(32)
    registration.token_digest = hashlib.sha256(raw_token.encode()).hexdigest()
    registration.token_expira_en = timezone.now() + TOKEN_LIFETIME
    registration.estado = RegistroCliente.Estado.PENDIENTE_CORREO
    registration.save(
        update_fields=("token_digest", "token_expira_en", "estado")
    )
    verification_url = verification_base_url.rstrip("/") + reverse(
        "accounts:verificar_correo",
        kwargs={"token": raw_token},
    )
    send_mail(
        subject="Verifica tu correo para SERVIEXPRESS",
        message=(
            "Para verificar tu correo y activar tu cuenta de cliente, abre este enlace "
            f"dentro de las próximas 24 horas:\n\n{verification_url}\n\n"
            "Si no solicitaste esta cuenta, ignora este mensaje."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[registration.usuario.email],
        fail_silently=False,
    )
    return True


def _activate_without_email_verification(registration):
    registration.usuario.is_active = True
    registration.usuario.save(update_fields=("is_active",))
    candidates = clientes_coincidentes_registro(
        rut=registration.rut,
        email=registration.usuario.email,
    )
    if candidates:
        registration.estado = RegistroCliente.Estado.REVISION_PERSONAL
        registration.save(update_fields=("estado",))
        return registration.estado

    client = Cliente(
        documento=registration.rut,
        nombre=registration.usuario.first_name,
        apellido=registration.usuario.last_name,
        correo=registration.usuario.email,
        telefono=registration.telefono,
    )
    client.full_clean()
    try:
        with transaction.atomic():
            client.save()
    except IntegrityError:
        registration.estado = RegistroCliente.Estado.REVISION_PERSONAL
        registration.save(update_fields=("estado",))
        return registration.estado

    client.usuario = registration.usuario
    client.save(update_fields=("usuario", "actualizado_en"))
    registration.cliente = client
    registration.estado = RegistroCliente.Estado.COMPLETADO
    registration.save(update_fields=("cliente", "estado"))
    return registration.estado


@transaction.atomic
def registrar_cliente(
    *,
    nombre,
    apellido,
    rut,
    correo,
    telefono,
    password,
    consentimiento,
    verification_base_url,
):
    if not consentimiento:
        raise ValidationError({"consentimiento": "Debes aceptar el uso de datos descrito."})
    User = get_user_model()
    email = correo.strip().casefold()
    rut = canonical_rut(rut)
    nombre = " ".join(nombre.split())
    apellido = " ".join(apellido.split())
    telefono = " ".join(telefono.split())
    if not email:
        raise ValidationError({"correo": "Ingresa un correo válido."})
    username_max_length = User._meta.get_field("username").max_length
    if len(email) > username_max_length:
        raise ValidationError(
            {
                "correo": (
                    "El correo es demasiado largo para usarlo como identificador de acceso."
                )
            }
        )

    _lock_registration_records()
    if User.objects.annotate(
        email_normalizado=Lower(Trim("email"))
    ).filter(email_normalizado=email).exists():
        return None, False
    if RegistroCliente.objects.filter(rut=rut).exists():
        return None, False
    username = email
    if User.objects.filter(username__iexact=username).exists():
        return None, False

    client_group, _ = Group.objects.get_or_create(name="Cliente Web")
    if client_group.permissions.exists():
        raise ValidationError(
            "El rol Cliente Web tiene permisos internos no permitidos; contacte al taller."
        )
    user = User.objects.create_user(
        username=username,
        email=email,
        first_name=nombre,
        last_name=apellido,
        password=password,
        is_active=False,
    )
    user.groups.add(client_group)
    registration = RegistroCliente.objects.create(
        usuario=user,
        rut=rut,
        telefono=telefono,
        consentimiento_en=timezone.now(),
        consentimiento_version=CONSENT_VERSION,
    )
    enqueue_audit_event(
        action="account.registration_created",
        target_type="customer_registration",
        target_id=registration.pk,
        actor_user_id=user.pk,
        metadata={
            "verification_required": settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED,
        },
        dedupe_key=f"account:registration:{registration.pk}",
    )
    if not settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED:
        _activate_without_email_verification(registration)
        return registration, False

    user.is_active = False
    user.save(update_fields=("is_active",))
    if email_delivery_configured():
        try:
            _issue_verification(
                registration,
                verification_base_url=verification_base_url,
            )
        except (SMTPException, OSError):
            logger.exception("Customer verification email delivery failed.")
            return registration, False
        return registration, True
    return registration, False


@transaction.atomic
def reenviar_verificacion(*, email, verification_base_url):
    _lock_registration_records()
    User = get_user_model()
    normalized = email.strip().casefold()
    user = User.objects.annotate(
        email_normalizado=Lower(Trim("email"))
    ).filter(email_normalizado=normalized, is_active=False).first()
    if not user or not email_delivery_configured():
        return False
    registration = RegistroCliente.objects.select_for_update().filter(
        usuario=user,
        estado=RegistroCliente.Estado.PENDIENTE_CORREO,
    ).first()
    if not registration:
        return False
    try:
        _issue_verification(
            registration,
            verification_base_url=verification_base_url,
        )
    except (SMTPException, OSError):
        logger.exception("Customer verification email resend failed.")
        return False
    return True


@transaction.atomic
def verificar_correo(*, token):
    _lock_registration_records()
    token_digest = hashlib.sha256(token.encode()).hexdigest()
    registration = (
        RegistroCliente.objects.select_for_update()
        .select_related("usuario")
        .filter(token_digest=token_digest)
        .first()
    )
    if (
        not registration
        or not registration.token_expira_en
        or registration.token_expira_en <= timezone.now()
        or registration.estado != RegistroCliente.Estado.PENDIENTE_CORREO
    ):
        raise ValidationError("El enlace de verificación no es válido o expiró.")

    registration.token_digest = ""
    registration.token_expira_en = None
    registration.correo_verificado_en = timezone.now()
    candidates = clientes_coincidentes_registro(
        rut=registration.rut,
        email=registration.usuario.email,
    )
    if len(candidates) == 1 and _same_verified_identity(
        candidates[0],
        registration,
        registration.usuario,
    ):
        client = candidates[0]
        client.usuario = registration.usuario
        client.save(update_fields=("usuario", "actualizado_en"))
        registration.cliente = client
        registration.estado = RegistroCliente.Estado.COMPLETADO
        registration.usuario.is_active = True
        registration.usuario.save(update_fields=("is_active",))
        registration.save(
            update_fields=(
                "token_digest",
                "token_expira_en",
                "correo_verificado_en",
                "cliente",
                "estado",
            )
        )
        enqueue_audit_event(
            action="account.email_verified",
            target_type="customer_registration",
            target_id=registration.pk,
            actor_user_id=registration.usuario_id,
            metadata={"status": registration.estado},
            dedupe_key=f"account:email-verified:{registration.pk}",
        )
        return RegistroCliente.Estado.COMPLETADO
    if not candidates:
        client = Cliente(
            documento=registration.rut,
            nombre=registration.usuario.first_name,
            apellido=registration.usuario.last_name,
            correo=registration.usuario.email,
            telefono=registration.telefono,
        )
        client.full_clean()
        try:
            with transaction.atomic():
                client.save()
        except IntegrityError:
            # A matching legacy profile may have been inserted with punctuation
            # during the same interval; leave the account inactive for review.
            registration.estado = RegistroCliente.Estado.REVISION_PERSONAL
            registration.save(
                update_fields=(
                    "token_digest",
                    "token_expira_en",
                    "correo_verificado_en",
                    "estado",
                )
            )
            enqueue_audit_event(
                action="account.email_verified",
                target_type="customer_registration",
                target_id=registration.pk,
                actor_user_id=registration.usuario_id,
                metadata={"status": registration.estado},
                dedupe_key=f"account:email-verified:{registration.pk}",
            )
            return registration.estado
        client.usuario = registration.usuario
        client.save(update_fields=("usuario", "actualizado_en"))
        registration.cliente = client
        registration.estado = RegistroCliente.Estado.COMPLETADO
        registration.usuario.is_active = True
        registration.usuario.save(update_fields=("is_active",))
    else:
        registration.estado = RegistroCliente.Estado.REVISION_PERSONAL
    registration.save(
        update_fields=(
            "token_digest",
            "token_expira_en",
            "correo_verificado_en",
            "cliente",
            "estado",
        )
    )
    enqueue_audit_event(
        action="account.email_verified",
        target_type="customer_registration",
        target_id=registration.pk,
        actor_user_id=registration.usuario_id,
        metadata={"status": registration.estado},
        dedupe_key=f"account:email-verified:{registration.pk}",
    )
    return registration.estado


@transaction.atomic
def vincular_registro_cliente(
    *, registro_id, cliente_id, usuario, identidad_verificada
):
    if not usuario.has_perm("accounts.review_registrocliente"):
        raise PermissionDenied
    _lock_registration_records()
    registration = RegistroCliente.objects.select_for_update().select_related(
        "usuario"
    ).get(pk=registro_id)
    if (
        registration.estado != RegistroCliente.Estado.REVISION_PERSONAL
        or (
            settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED
            and not registration.correo_verificado_en
        )
    ):
        raise ValidationError("El registro no está listo para revisión.")
    client = Cliente.objects.select_for_update().filter(
        pk=cliente_id,
        activo=True,
    ).first()
    if not client:
        raise ValidationError({"cliente": "Selecciona una ficha activa."})
    if client.usuario_id and client.usuario_id != registration.usuario_id:
        raise ValidationError({"cliente": "La ficha ya está vinculada a otra cuenta."})
    canonical_profile_rut = rut_without_separator(client.documento)
    if canonical_profile_rut != rut_without_separator(registration.rut):
        raise ValidationError(
            {"cliente": "El RUT no coincide. Revisa la identidad antes de vincular."}
        )
    if not identidad_verificada:
        raise ValidationError(
            {
                "identidad_verificada": (
                    "Confirma que el taller verificó la identidad antes de vincular."
                )
            }
        )
    client.usuario = registration.usuario
    client.save(update_fields=("usuario", "actualizado_en"))
    registration.cliente = client
    registration.estado = RegistroCliente.Estado.COMPLETADO
    registration.revisado_por = usuario
    registration.revisado_en = timezone.now()
    registration.usuario.is_active = True
    registration.usuario.save(update_fields=("is_active",))
    registration.save(
        update_fields=("cliente", "estado", "revisado_por", "revisado_en")
    )
    enqueue_audit_event(
        action="account.registration_linked",
        target_type="customer_registration",
        target_id=registration.pk,
        actor_user_id=usuario.pk,
        metadata={"status": registration.estado},
        dedupe_key=f"account:registration-linked:{registration.pk}",
    )
    return registration


@transaction.atomic
def agregar_vehiculo_cliente(*, cliente, datos):
    _lock_registration_records()
    patente = datos["patente"]
    existing = Vehiculo.objects.annotate(
        patente_normalizada=Replace(
            Replace(Upper(Trim("patente")), Value(" "), Value("")),
            Value("-"),
            Value(""),
        )
    ).filter(patente_normalizada=patente.replace("-", "").replace(" ", "")).first()
    if existing:
        raise ValidationError(
            {"patente": "No se puede registrar en línea. Contacta al taller para verificar este vehículo."}
        )
    vehicle = Vehiculo(
        cliente=cliente,
        patente=patente,
        marca=datos["marca"],
        modelo=datos["modelo"],
        anio=datos["anio"],
    )
    vehicle.full_clean()
    try:
        with transaction.atomic():
            vehicle.save()
    except IntegrityError as error:
        raise ValidationError(
            {"patente": "No se puede registrar en línea. Contacta al taller para verificar este vehículo."}
        ) from error
    return vehicle


@transaction.atomic
def actualizar_vehiculo_cliente(*, cliente, vehiculo_id, datos):
    _lock_registration_records()
    vehicle = Vehiculo.objects.select_for_update().filter(
        pk=vehiculo_id,
        cliente=cliente,
        activo=True,
    ).first()
    if not vehicle:
        raise PermissionDenied
    vehicle.marca = datos["marca"]
    vehicle.modelo = datos["modelo"]
    vehicle.anio = datos["anio"]
    vehicle.full_clean()
    vehicle.save(update_fields=("marca", "modelo", "anio", "actualizado_en"))
    return vehicle


@transaction.atomic
def desactivar_vehiculo_cliente(*, cliente, vehiculo_id):
    _lock_registration_records()
    vehicle = Vehiculo.objects.select_for_update().filter(
        pk=vehiculo_id,
        cliente=cliente,
        activo=True,
    ).first()
    if not vehicle:
        raise PermissionDenied
    vehicle.activo = False
    vehicle.save(update_fields=("activo", "actualizado_en"))
    return vehicle
