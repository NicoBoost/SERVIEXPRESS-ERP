from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.bookings.forms import ReservaForm
from apps.bookings.models import Reserva
from apps.bookings.services import (
    actualizar_reserva,
    cancelar_reserva,
    confirmar_reserva,
    crear_reserva,
)


def _reservas_visibles(user):
    reservas = Reserva.objects.select_related("cliente", "vehiculo", "mecanico")
    if user.groups.filter(name="Cliente Web").exists():
        cliente = getattr(user, "perfil_cliente", None)
        return reservas.filter(cliente=cliente) if cliente else reservas.none()
    if user.groups.filter(name="Mecánico").exists():
        empleado = getattr(user, "perfil_empleado", None)
        return reservas.filter(mecanico=empleado) if empleado else reservas.none()
    if user.has_perm("bookings.manage_all_reservas") or user.has_perm("bookings.view_reserva"):
        return reservas
    raise PermissionDenied


class ReservaListView(LoginRequiredMixin, ListView):
    model = Reserva
    template_name = "bookings/list.html"
    context_object_name = "reservas"
    paginate_by = 30

    def get_queryset(self):
        queryset = _reservas_visibles(self.request.user)
        estado = self.request.GET.get("estado")
        query = self.request.GET.get("q", "").strip()
        if estado in Reserva.Estado.values:
            queryset = queryset.filter(estado=estado)
        if query:
            queryset = queryset.filter(
                Q(vehiculo__patente__icontains=query)
                | Q(cliente__documento__icontains=query)
                | Q(cliente__nombre__icontains=query)
                | Q(cliente__apellido__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage"] = self.request.user.has_perm("bookings.manage_all_reservas")
        context["is_customer"] = self.request.user.groups.filter(name="Cliente Web").exists()
        context["estados"] = Reserva.Estado.choices
        return context


class ReservaCreateView(LoginRequiredMixin, View):
    template_name = "bookings/form.html"

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        allowed = (
            user.groups.filter(name="Cliente Web").exists()
            or user.has_perm("bookings.add_reserva")
        )
        if not allowed:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return render(
            request,
            self.template_name,
            {"form": ReservaForm(user=request.user), "title": "Solicitar reserva"},
        )

    def post(self, request):
        form = ReservaForm(request.POST, user=request.user)
        if form.is_valid():
            datos = {
                field: form.cleaned_data[field]
                for field in (
                    "cliente",
                    "vehiculo",
                    "mecanico",
                    "inicio",
                    "duracion_minutos",
                    "servicio_solicitado",
                    "observaciones",
                )
                if field in form.cleaned_data
            }
            try:
                reserva, created = crear_reserva(
                    datos=datos,
                    usuario=request.user,
                    solicitud_id=form.cleaned_data["solicitud_id"],
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(
                    request,
                    "Reserva creada." if created else "La solicitud ya estaba registrada.",
                )
                return redirect("bookings:detalle", pk=reserva.pk)
        return render(
            request,
            self.template_name,
            {"form": form, "title": "Solicitar reserva"},
        )


class ReservaUpdateView(LoginRequiredMixin, View):
    template_name = "bookings/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.reserva = get_object_or_404(
            _reservas_visibles(request.user), pk=kwargs["pk"]
        )
        if not request.user.has_perm("bookings.manage_all_reservas"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        form = ReservaForm(instance=self.reserva, user=request.user)
        return render(request, self.template_name, {"form": form, "title": "Editar reserva"})

    def post(self, request, pk):
        form = ReservaForm(request.POST, instance=self.reserva, user=request.user)
        if form.is_valid():
            fields = (
                "cliente",
                "vehiculo",
                "mecanico",
                "inicio",
                "duracion_minutos",
                "servicio_solicitado",
                "observaciones",
            )
            try:
                reserva = actualizar_reserva(
                    reserva_id=self.reserva.pk,
                    datos={field: form.cleaned_data[field] for field in fields},
                    usuario=request.user,
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Reserva actualizada.")
                return redirect("bookings:detalle", pk=reserva.pk)
        return render(request, self.template_name, {"form": form, "title": "Editar reserva"})


class ReservaDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        reserva = get_object_or_404(_reservas_visibles(request.user), pk=pk)
        return render(
            request,
            "bookings/detail.html",
            {
                "reserva": reserva,
                "is_customer": request.user.groups.filter(name="Cliente Web").exists(),
            },
        )


class ReservaCancelView(LoginRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(_reservas_visibles(request.user), pk=pk)
        try:
            cancelar_reserva(reserva_id=reserva.pk, usuario=request.user)
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        else:
            messages.success(request, "Reserva cancelada; el horario queda disponible.")
        return redirect("bookings:detalle", pk=reserva.pk)


class ReservaConfirmView(LoginRequiredMixin, View):
    def post(self, request, pk):
        if not request.user.has_perm("bookings.manage_all_reservas"):
            raise PermissionDenied
        reserva = get_object_or_404(Reserva, pk=pk)
        try:
            confirmar_reserva(reserva_id=reserva.pk, usuario=request.user)
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        else:
            messages.success(request, "Reserva confirmada.")
        return redirect("bookings:detalle", pk=reserva.pk)
