from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import (
    AuthenticationForm,
    LoginView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View

from apps.accounts.forms import (
    DatosVehiculoForm,
    RegistroClienteForm,
    RevisarRegistroClienteForm,
    VehiculoClienteForm,
)
from apps.accounts.models import RegistroCliente
from apps.accounts.services import (
    agregar_vehiculo_cliente,
    actualizar_vehiculo_cliente,
    desactivar_vehiculo_cliente,
    email_delivery_configured,
    rate_limited,
    registrar_cliente,
    reenviar_verificacion,
    verificar_correo,
    vincular_registro_cliente,
)
from apps.bookings.models import Reserva
from apps.billing.models import Boleta
from apps.customers.models import Vehiculo
from apps.workorders.models import OrdenServicio


def _verification_base_url(request):
    return settings.PUBLIC_BASE_URL or request.build_absolute_uri("/").rstrip("/")


class ClienteAuthenticationForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        if username:
            self.cleaned_data["username"] = (
                username.strip().casefold() if "@" in username else username.strip()
            )
        return super().clean()


class ClienteLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = ClienteAuthenticationForm

    def get_default_redirect_url(self):
        if self.request.user.groups.filter(name="Cliente Web").exists():
            registration = getattr(self.request.user, "registro_cliente", None)
            if (
                registration
                and registration.estado == RegistroCliente.Estado.REVISION_PERSONAL
            ):
                return str(reverse_lazy("accounts:pendiente_revision"))
            return str(reverse_lazy("accounts:mi_cuenta"))
        return super().get_default_redirect_url()


class RegistroPublicoView(View):
    template_name = "accounts/register.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {"form": RegistroClienteForm()},
        )

    def post(self, request):
        if rate_limited(request, "register"):
            return render(
                request,
                "accounts/rate_limited.html",
                status=429,
            )
        form = RegistroClienteForm(request.POST)
        if form.is_valid():
            try:
                registro, sent = registrar_cliente(
                    nombre=form.cleaned_data["nombre"],
                    apellido=form.cleaned_data["apellido"],
                    rut=form.cleaned_data["rut"],
                    correo=form.cleaned_data["correo"],
                    telefono=form.cleaned_data["telefono"],
                    password=form.cleaned_data["password"],
                    consentimiento=form.cleaned_data["consentimiento"],
                    verification_base_url=_verification_base_url(request),
                )
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        for item in errors:
                            form.add_error(field if field in form.fields else None, item)
                else:
                    form.add_error(None, error)
            else:
                return render(
                    request,
                    "accounts/register_confirmation.html",
                    {
                        "verification_required": (
                            settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED
                        ),
                        "account_active": (
                            registro.usuario.is_active if registro else False
                        ),
                        "review_pending": (
                            registro is not None
                            and registro.estado
                            == RegistroCliente.Estado.REVISION_PERSONAL
                        ),
                        "email_configured": email_delivery_configured(),
                        "mail_sent": sent,
                        "request_accepted": registro is not None,
                    },
                )
        return render(request, self.template_name, {"form": form})


class ReenviarVerificacionView(View):
    template_name = "accounts/resend_verification.html"

    def get(self, request):
        return render(request, self.template_name, {"email_configured": email_delivery_configured()})

    def post(self, request):
        if rate_limited(request, "resend-verification", limit=3):
            return render(request, "accounts/rate_limited.html", status=429)
        email = request.POST.get("email", "")
        sent = reenviar_verificacion(
            email=email,
            verification_base_url=_verification_base_url(request),
        )
        return render(
            request,
            "accounts/resend_confirmation.html",
            {
                "email_configured": email_delivery_configured(),
                "mail_sent": sent,
            },
        )



class VerificarCorreoView(View):
    template_name = "accounts/verify_email.html"

    def get(self, request, token):
        return render(
            request,
            self.template_name,
            {"token": token},
        )

    def post(self, request, token):
        if rate_limited(request, "verify-email", limit=10):
            return render(
                request,
                "accounts/rate_limited.html",
                status=429,
            )

        try:
            status = verificar_correo(token=token)
        except ValidationError as error:
            return render(
                request,
                "accounts/verification_result.html",
                {"verified": False, "errors": error.messages},
                status=400,
            )

        return render(
            request,
            "accounts/verification_result.html",
            {
                "verified": True,
                "review_pending": (
                    status == RegistroCliente.Estado.REVISION_PERSONAL
                ),
            },
        )



class RegistrationPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.html"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST" and rate_limited(
            request,
            "password-reset",
            limit=5,
        ):
            return render(request, "accounts/rate_limited.html", status=429)
        if not email_delivery_configured():
            return render(request, "accounts/email_unavailable.html", status=503)
        return super().dispatch(request, *args, **kwargs)


class RegistrationPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class RegistrationPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class RegistrationPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


def _client_profile(user):
    if not user.groups.filter(name="Cliente Web").exists():
        raise PermissionDenied
    client = getattr(user, "perfil_cliente", None)
    if not client or not client.activo:
        raise PermissionDenied
    registration = getattr(user, "registro_cliente", None)
    if registration and registration.estado != RegistroCliente.Estado.COMPLETADO:
        raise PermissionDenied
    return client


class MiCuentaView(LoginRequiredMixin, View):
    def get(self, request):
        client = _client_profile(request.user)
        vehicles = Vehiculo.objects.filter(cliente=client).order_by("patente")
        reservations = Reserva.objects.filter(cliente=client).select_related(
            "vehiculo"
        ).order_by("-inicio")[:10]
        orders = OrdenServicio.objects.filter(cliente=client).select_related(
            "vehiculo"
        ).order_by("-fecha_apertura")[:10]
        documents = Boleta.objects.filter(
            orden_servicio__cliente=client
        ).select_related("orden_servicio").order_by("-emitida_en")[:10]
        return render(
            request,
            "accounts/dashboard.html",
            {
                "cliente": client,
                "vehiculos": vehicles,
                "reservas": reservations,
                "ordenes": orders,
                "boletas": documents,
            },
        )


class CuentaPendienteRevisionView(LoginRequiredMixin, View):
    template_name = "accounts/pending_review.html"

    def get(self, request):
        registration = getattr(request.user, "registro_cliente", None)
        if (
            not request.user.groups.filter(name="Cliente Web").exists()
            or not registration
            or registration.estado != RegistroCliente.Estado.REVISION_PERSONAL
        ):
            raise PermissionDenied
        return render(request, self.template_name)


class VehiculosCuentaView(LoginRequiredMixin, View):
    def get(self, request):
        client = _client_profile(request.user)
        return render(
            request,
            "accounts/vehicles.html",
            {
                "cliente": client,
                "vehiculos": Vehiculo.objects.filter(cliente=client).order_by(
                    "patente"
                ),
                "form": VehiculoClienteForm(),
            },
        )

    def post(self, request):
        client = _client_profile(request.user)
        form = VehiculoClienteForm(request.POST)
        if form.is_valid():
            try:
                agregar_vehiculo_cliente(
                    cliente=client,
                    datos=form.cleaned_data,
                )
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        for item in errors:
                            form.add_error(field if field in form.fields else None, item)
                else:
                    form.add_error(None, error)
            else:
                messages.success(request, "Vehículo agregado a tu ficha.")
                return redirect("accounts:vehiculos")
        return render(
            request,
            "accounts/vehicles.html",
            {
                "cliente": client,
                "vehiculos": Vehiculo.objects.filter(cliente=client).order_by(
                    "patente"
                ),
                "form": form,
            },
        )


class EditarVehiculoCuentaView(LoginRequiredMixin, View):
    def dispatch(self, request, *args, **kwargs):
        self.cliente = _client_profile(request.user)
        self.vehiculo = get_object_or_404(
            Vehiculo,
            pk=kwargs["pk"],
            cliente=self.cliente,
            activo=True,
        )
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        return render(
            request,
            "accounts/vehicle_edit.html",
            {"form": DatosVehiculoForm(instance=self.vehiculo), "vehiculo": self.vehiculo},
        )

    def post(self, request, pk):
        form = DatosVehiculoForm(request.POST, instance=self.vehiculo)
        if form.is_valid():
            try:
                actualizar_vehiculo_cliente(
                    cliente=self.cliente,
                    vehiculo_id=self.vehiculo.pk,
                    datos=form.cleaned_data,
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Datos del vehículo actualizados.")
                return redirect("accounts:vehiculos")
        return render(
            request,
            "accounts/vehicle_edit.html",
            {"form": form, "vehiculo": self.vehiculo},
        )


class DesactivarVehiculoCuentaView(LoginRequiredMixin, View):
    def post(self, request, pk):
        client = _client_profile(request.user)
        try:
            desactivar_vehiculo_cliente(cliente=client, vehiculo_id=pk)
        except PermissionDenied:
            raise
        messages.success(request, "Vehículo retirado de tu lista activa.")
        return redirect("accounts:vehiculos")


class RegistrosPendientesView(LoginRequiredMixin, View):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.has_perm("accounts.review_registrocliente"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        registrations = RegistroCliente.objects.filter(
            estado=RegistroCliente.Estado.REVISION_PERSONAL,
        )
        if settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED:
            registrations = registrations.filter(
                correo_verificado_en__isnull=False,
            )
        registrations = registrations.select_related("usuario").order_by("creado_en")
        return render(
            request,
            "accounts/review_list.html",
            {"registros": registrations},
        )


class RevisarRegistroView(LoginRequiredMixin, View):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.has_perm("accounts.review_registrocliente"):
            raise PermissionDenied
        self.registro = get_object_or_404(
            RegistroCliente.objects.select_related("usuario"),
            pk=kwargs["pk"],
            estado=RegistroCliente.Estado.REVISION_PERSONAL,
        )
        if (
            settings.ACCOUNT_EMAIL_VERIFICATION_REQUIRED
            and not self.registro.correo_verificado_en
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        form = RevisarRegistroClienteForm(registro=self.registro)
        return render(
            request,
            "accounts/review_detail.html",
            {"form": form, "registro": self.registro},
        )

    def post(self, request, pk):
        form = RevisarRegistroClienteForm(request.POST, registro=self.registro)
        if form.is_valid():
            try:
                vincular_registro_cliente(
                    registro_id=self.registro.pk,
                    cliente_id=form.cleaned_data["cliente"].pk,
                    usuario=request.user,
                    identidad_verificada=form.cleaned_data["identidad_verificada"],
                )
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        for item in errors:
                            form.add_error(field if field in form.fields else None, item)
                else:
                    form.add_error(None, error)
            else:
                messages.success(request, "Cuenta vinculada; el cliente ya puede iniciar sesión.")
                return redirect("accounts:registros_pendientes")
        return render(
            request,
            "accounts/review_detail.html",
            {"form": form, "registro": self.registro},
        )
