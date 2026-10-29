from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.billing.models import Boleta
from apps.workorders.forms import (
    DetalleServicioFormSet,
    OrdenServicioForm,
    RepuestoOrdenFormSet,
)
from apps.workorders.models import OrdenServicio
from apps.workorders.services import (
    abrir_orden,
    actualizar_orden,
    cambiar_estado_orden,
)


def _ordenes_visibles(user):
    queryset = OrdenServicio.objects.select_related(
        "cliente", "vehiculo", "mecanico", "reserva"
    )
    if user.groups.filter(name="Cliente Web").exists():
        cliente = getattr(user, "perfil_cliente", None)
        return queryset.filter(cliente=cliente) if cliente else queryset.none()
    if user.groups.filter(name="Mecánico").exists():
        empleado = getattr(user, "perfil_empleado", None)
        return queryset.filter(mecanico=empleado) if empleado else queryset.none()
    if user.has_perm("workorders.manage_all_ordenservicio") or user.has_perm(
        "workorders.view_ordenservicio"
    ):
        return queryset
    raise PermissionDenied


def _require_order_manager(user):
    if not user.has_perm("workorders.manage_all_ordenservicio"):
        raise PermissionDenied


class OrdenServicioListView(LoginRequiredMixin, ListView):
    template_name = "workorders/list.html"
    context_object_name = "ordenes"
    paginate_by = 30

    def get_queryset(self):
        queryset = _ordenes_visibles(self.request.user)
        estado = self.request.GET.get("estado")
        query = self.request.GET.get("q", "").strip()
        if estado in OrdenServicio.Estado.values:
            queryset = queryset.filter(estado=estado)
        if query:
            queryset = queryset.filter(
                Q(numero__icontains=query)
                | Q(vehiculo__patente__icontains=query)
                | Q(cliente__documento__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage"] = self.request.user.has_perm(
            "workorders.manage_all_ordenservicio"
        )
        context["estados"] = OrdenServicio.Estado.choices
        return context


class OrdenServicioCreateView(LoginRequiredMixin, View):
    template_name = "workorders/form.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.has_perm("workorders.add_ordenservicio"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        form = OrdenServicioForm(user=request.user)
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "labor_formset": DetalleServicioFormSet(prefix="labor"),
                "parts_formset": RepuestoOrdenFormSet(prefix="parts"),
                "title": "Abrir orden de servicio",
                "can_edit_details": True,
            },
        )

    def post(self, request):
        form = OrdenServicioForm(request.POST, user=request.user)
        labor_formset = DetalleServicioFormSet(request.POST, prefix="labor")
        parts_formset = RepuestoOrdenFormSet(request.POST, prefix="parts")
        if form.is_valid() and labor_formset.is_valid() and parts_formset.is_valid():
            try:
                with transaction.atomic():
                    orden = abrir_orden(
                        datos=form.cleaned_data,
                        usuario=request.user,
                    )
                    labor_formset.instance = orden
                    parts_formset.instance = orden
                    _save_workorder_formsets(labor_formset, parts_formset)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f"Orden {orden.numero} abierta.")
                return redirect("workorders:detalle", pk=orden.pk)
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "labor_formset": labor_formset,
                "parts_formset": parts_formset,
                "title": "Abrir orden de servicio",
                "can_edit_details": True,
            },
        )


def _save_workorder_formsets(labor_formset, parts_formset):
    for formset in (labor_formset, parts_formset):
        instances = formset.save(commit=False)
        for deleted in formset.deleted_objects:
            deleted.delete()
        for instance in instances:
            if instance.pk is None and hasattr(instance, "repuesto"):
                instance.precio_unitario = instance.repuesto.precio_referencia
            instance.full_clean()
            instance.save()


class OrdenServicioDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        orden = get_object_or_404(_ordenes_visibles(request.user), pk=pk)
        boleta = Boleta.objects.filter(orden_servicio=orden).first()
        return render(
            request,
            "workorders/detail.html",
            {
                "orden": orden,
                "is_customer": request.user.groups.filter(name="Cliente Web").exists(),
                "can_manage": request.user.has_perm(
                    "workorders.manage_all_ordenservicio"
                ),
                "can_update_assigned": request.user.has_perm(
                    "workorders.update_assigned_ordenservicio"
                )
                and orden.mecanico_id
                == getattr(getattr(request.user, "perfil_empleado", None), "pk", None),
                "estados": OrdenServicio.Estado.choices,
                "boleta": boleta,
                "can_issue_boleta": request.user.has_perm("billing.issue_boleta"),
            },
        )


class OrdenServicioUpdateView(LoginRequiredMixin, View):
    template_name = "workorders/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.orden = get_object_or_404(_ordenes_visibles(request.user), pk=kwargs["pk"])
        if self.orden.estado in {
            OrdenServicio.Estado.TERMINADA,
            OrdenServicio.Estado.ENTREGADA,
        }:
            raise PermissionDenied("Las órdenes terminadas no se pueden editar.")
        is_manager = request.user.has_perm("workorders.manage_all_ordenservicio")
        is_assigned_mechanic = (
            request.user.has_perm("workorders.update_assigned_ordenservicio")
            and self.orden.mecanico_id
            == getattr(getattr(request.user, "perfil_empleado", None), "pk", None)
        )
        if not (is_manager or is_assigned_mechanic):
            raise PermissionDenied
        self.can_edit_details = is_manager
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        return self._render(
            request,
            OrdenServicioForm(instance=self.orden, user=request.user),
            labor_formset=DetalleServicioFormSet(
                instance=self.orden, prefix="labor"
            )
            if self.can_edit_details
            else None,
            parts_formset=RepuestoOrdenFormSet(
                instance=self.orden, prefix="parts"
            )
            if self.can_edit_details
            else None,
        )

    def post(self, request, pk):
        form = OrdenServicioForm(
            request.POST, instance=self.orden, user=request.user
        )
        labor_formset = (
            DetalleServicioFormSet(
                request.POST, instance=self.orden, prefix="labor"
            )
            if self.can_edit_details
            else None
        )
        parts_formset = (
            RepuestoOrdenFormSet(
                request.POST, instance=self.orden, prefix="parts"
            )
            if self.can_edit_details
            else None
        )
        valid = form.is_valid()
        if labor_formset:
            valid = labor_formset.is_valid() and valid
            valid = parts_formset.is_valid() and valid
        if valid:
            try:
                with transaction.atomic():
                    datos = form.cleaned_data
                    if not self.can_edit_details:
                        datos = {
                            key: datos[key]
                            for key in ("diagnostico", "trabajos_realizados", "observaciones")
                        }
                    orden = actualizar_orden(
                        orden_id=self.orden.pk,
                        datos=datos,
                        usuario=request.user,
                    )
                    if labor_formset and parts_formset:
                        _save_workorder_formsets(labor_formset, parts_formset)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Orden de servicio actualizada.")
                return redirect("workorders:detalle", pk=orden.pk)
        return self._render(request, form, labor_formset, parts_formset)

    def _render(self, request, form, labor_formset=None, parts_formset=None):
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "labor_formset": labor_formset,
                "parts_formset": parts_formset,
                "title": f"Editar {self.orden.numero}",
                "can_edit_details": self.can_edit_details,
            },
        )


class OrdenServicioEstadoView(LoginRequiredMixin, View):
    def post(self, request, pk):
        orden = get_object_or_404(_ordenes_visibles(request.user), pk=pk)
        if not (
            request.user.has_perm("workorders.manage_all_ordenservicio")
            or (
                request.user.has_perm("workorders.update_assigned_ordenservicio")
                and orden.mecanico_id
                == getattr(getattr(request.user, "perfil_empleado", None), "pk", None)
            )
        ):
            raise PermissionDenied
        try:
            cambiar_estado_orden(
                orden_id=orden.pk,
                estado=request.POST.get("estado", ""),
                usuario=request.user,
            )
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
        else:
            messages.success(request, "Estado de la orden actualizado.")
        return redirect("workorders:detalle", pk=orden.pk)
