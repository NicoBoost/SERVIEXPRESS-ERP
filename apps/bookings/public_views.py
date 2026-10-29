from datetime import date

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.bookings.models import ServicioAgendable, SolicitudReservaPublica
from apps.bookings.public_forms import (
    RevisarSolicitudPublicaForm,
    SolicitudReservaPublicaForm,
)
from apps.bookings.public_services import (
    crear_reserva_registrada,
    crear_solicitud_invitado,
    coincidencias_cliente_solicitud,
    horarios_disponibles,
    patente_canonica,
    rechazar_solicitud_publica,
)
from apps.customers.models import Vehiculo


class PortalReservaView(View):
    template_name = "bookings/portal.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {
                "form": SolicitudReservaPublicaForm(user=request.user),
                "registered_client": (
                    request.user.is_authenticated
                    and request.user.groups.filter(name="Cliente Web").exists()
                    and getattr(request.user, "perfil_cliente", None) is not None
                ),
                "has_customer_role": (
                    request.user.is_authenticated
                    and request.user.groups.filter(name="Cliente Web").exists()
                ),
                "login_url": f"{reverse('login')}?next={reverse('public_booking:portal')}",
                "today": timezone.localdate(),
            },
        )

    def post(self, request):
        form = SolicitudReservaPublicaForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                if form.usuario_cliente:
                    reserva = crear_reserva_registrada(
                        usuario=request.user,
                        servicio_id=form.cleaned_data["servicio"].pk,
                        vehiculo_id=form.cleaned_data["vehiculo"].pk,
                        inicio=form.cleaned_data["inicio"],
                    )
                else:
                    solicitud, created = crear_solicitud_invitado(
                        datos=form.datos_invitado(),
                        solicitud_id=form.cleaned_data["solicitud_id"],
                    )
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        for item in errors:
                            form.add_error(field if field in form.fields else None, item)
                else:
                    form.add_error(None, error)
            else:
                if form.usuario_cliente:
                    messages.success(request, "Tu solicitud de reserva fue enviada al taller.")
                    return redirect("bookings:detalle", pk=reserva.pk)
                return render(
                    request,
                    "bookings/portal_confirmacion.html",
                    {"solicitud": solicitud, "was_already_sent": not created},
                )
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "registered_client": form.usuario_cliente,
                "has_customer_role": (
                    request.user.is_authenticated
                    and request.user.groups.filter(name="Cliente Web").exists()
                ),
                "login_url": f"{reverse('login')}?next={reverse('public_booking:portal')}",
                "today": timezone.localdate(),
            },
        )


class DisponibilidadReservaView(View):
    def post(self, request):
        try:
            fecha = date.fromisoformat(request.POST.get("fecha", ""))
            servicio = ServicioAgendable.objects.get(
                pk=request.POST.get("servicio"),
                activo=True,
            )
        except (ValueError, TypeError, ServicioAgendable.DoesNotExist):
            return JsonResponse({"error": "Selecciona un servicio y una fecha válidos."}, status=400)

        vehiculo = None
        patente = ""
        if request.user.is_authenticated and request.user.groups.filter(
            name="Cliente Web"
        ).exists():
            cliente = getattr(request.user, "perfil_cliente", None)
            vehicle_id = request.POST.get("vehiculo")
            if vehicle_id and cliente:
                vehiculo = Vehiculo.objects.filter(
                    pk=vehicle_id,
                    cliente=cliente,
                    activo=True,
                ).first()
                if not vehiculo:
                    return JsonResponse(
                        {"error": "El vehículo seleccionado no está disponible."},
                        status=400,
                    )
        else:
            patente = patente_canonica(request.POST.get("patente", ""))

        slots = horarios_disponibles(
            servicio=servicio,
            fecha=fecha,
            vehiculo=vehiculo,
            patente=patente or None,
        )
        return JsonResponse(
            {
                "slots": [
                    {
                        "value": slot.strftime("%Y-%m-%dT%H:%M"),
                        "label": slot.strftime("%H:%M"),
                    }
                    for slot in slots
                ]
            }
        )


class SolicitudesPublicasView(LoginRequiredMixin, View):
    template_name = "bookings/solicitudes_publicas.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        if not request.user.has_perm("bookings.review_solicitudreservapublica"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        solicitudes = SolicitudReservaPublica.objects.filter(
            estado=SolicitudReservaPublica.Estado.PENDIENTE_REVISION
        ).select_related("servicio")
        return render(request, self.template_name, {"solicitudes": solicitudes})


class RevisarSolicitudPublicaView(LoginRequiredMixin, View):
    template_name = "bookings/solicitud_revision.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        if not request.user.has_perm("bookings.review_solicitudreservapublica"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_solicitud(self, pk):
        return get_object_or_404(
            SolicitudReservaPublica.objects.select_related("servicio"),
            pk=pk,
        )

    def get(self, request, pk):
        solicitud = self.get_solicitud(pk)
        form = RevisarSolicitudPublicaForm(solicitud=solicitud)
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "solicitud": solicitud,
                "posibles_clientes": coincidencias_cliente_solicitud(solicitud),
            },
        )

    def post(self, request, pk):
        solicitud = self.get_solicitud(pk)
        if request.POST.get("accion") == "rechazar":
            try:
                rechazar_solicitud_publica(
                    solicitud_id=solicitud.pk,
                    usuario=request.user,
                )
            except ValidationError as error:
                messages.error(request, "; ".join(error.messages))
            else:
                messages.success(request, "Solicitud rechazada.")
                return redirect("bookings:solicitudes_publicas")

        form = RevisarSolicitudPublicaForm(
            request.POST,
            solicitud=solicitud,
        )
        if request.POST.get("accion") != "crear_reserva":
            form.add_error(None, "Selecciona una acción válida.")
        elif form.is_valid():
            try:
                reserva = form.revisar(usuario=request.user)
            except ValidationError as error:
                if hasattr(error, "error_dict"):
                    for field, errors in error.error_dict.items():
                        for item in errors:
                            form.add_error(field if field in form.fields else None, item)
                else:
                    form.add_error(None, error)
            else:
                messages.success(request, "Solicitud vinculada y reserva creada.")
                return redirect("bookings:detalle", pk=reserva.pk)
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "solicitud": solicitud,
                "posibles_clientes": coincidencias_cliente_solicitud(solicitud),
            },
        )
