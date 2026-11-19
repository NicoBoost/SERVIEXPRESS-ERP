from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.purchasing.forms import (
    DetalleOrdenCompraFormSet,
    EstadoCompraForm,
    OrdenCompraForm,
    RecepcionForm,
)
from apps.purchasing.models import OrdenCompra, RecepcionMercaderia
from apps.purchasing.services import (
    cambiar_estado_compra,
    crear_orden_compra,
    registrar_recepcion,
)
from apps.suppliers.models import Proveedor


def _require_purchase_manager(user):
    if not user.has_perm("purchasing.manage_all_ordencompra"):
        raise PermissionDenied


class OrdenCompraListView(LoginRequiredMixin, ListView):
    template_name = "purchasing/list.html"
    context_object_name = "ordenes"
    paginate_by = 30

    def dispatch(self, request, *args, **kwargs):
        if not (
            request.user.has_perm("purchasing.manage_all_ordencompra")
            or request.user.has_perm("purchasing.view_ordencompra")
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = OrdenCompra.objects.select_related("proveedor", "responsable")
        proveedor_id = self.kwargs.get("proveedor_id")
        if proveedor_id:
            queryset = queryset.filter(proveedor_id=proveedor_id)
        estado = self.request.GET.get("estado")
        query = self.request.GET.get("q", "").strip()
        if estado in OrdenCompra.Estado.values:
            queryset = queryset.filter(estado=estado)
        if query:
            queryset = queryset.filter(
                Q(numero__icontains=query)
                | Q(proveedor__razon_social__icontains=query)
                | Q(proveedor__documento__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_manage"] = self.request.user.has_perm(
            "purchasing.manage_all_ordencompra"
        )
        context["estados"] = OrdenCompra.Estado.choices
        if self.kwargs.get("proveedor_id"):
            context["proveedor"] = get_object_or_404(
                Proveedor, pk=self.kwargs["proveedor_id"]
            )
        return context


class OrdenCompraCreateView(LoginRequiredMixin, View):
    template_name = "purchasing/form.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.has_perm("purchasing.add_ordencompra"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return self._render(
            request,
            OrdenCompraForm(),
            DetalleOrdenCompraFormSet(prefix="lineas"),
        )

    def post(self, request):
        form = OrdenCompraForm(request.POST)
        formset = DetalleOrdenCompraFormSet(request.POST, prefix="lineas")
        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    orden = crear_orden_compra(
                        proveedor=form.cleaned_data["proveedor"],
                        usuario=request.user,
                        observaciones=form.cleaned_data["observaciones"],
                    )
                    formset.instance = orden
                    _save_purchase_lines(formset)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, f"Orden {orden.numero} creada en borrador.")
                return redirect("purchasing:detalle", pk=orden.pk)
        return self._render(request, form, formset)

    def _render(self, request, form, formset):
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "lineas_formset": formset,
                "title": "Crear orden de compra",
            },
        )


def _save_purchase_lines(formset):
    instances = formset.save(commit=False)
    for deleted in formset.deleted_objects:
        deleted.delete()
    for detalle in instances:
        detalle.full_clean()
        detalle.save()


class OrdenCompraDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        if not (
            request.user.has_perm("purchasing.manage_all_ordencompra")
            or request.user.has_perm("purchasing.view_ordencompra")
        ):
            raise PermissionDenied
        orden = get_object_or_404(
            OrdenCompra.objects.select_related("proveedor", "responsable").prefetch_related("detalles__repuesto"),
            pk=pk,
        )
        orden.recepciones_detalle = orden.recepciones.prefetch_related(
            "detalles__detalle_orden__repuesto"
        ).order_by("-recibida_en")
        return render(
            request,
            "purchasing/detail.html",
            {
                "orden": orden,
                "can_manage": request.user.has_perm(
                    "purchasing.manage_all_ordencompra"
                ),
                "estado_form": EstadoCompraForm(orden=orden),
                "recepciones": orden.recepciones_detalle,
            },
        )


class OrdenCompraUpdateView(LoginRequiredMixin, View):
    template_name = "purchasing/form.html"

    def dispatch(self, request, *args, **kwargs):
        _require_purchase_manager(request.user)
        self.orden = get_object_or_404(OrdenCompra, pk=kwargs["pk"])
        if not self.orden.editable:
            raise PermissionDenied("Solo se editan órdenes en borrador.")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        return self._render(
            request,
            OrdenCompraForm(instance=self.orden),
            DetalleOrdenCompraFormSet(instance=self.orden, prefix="lineas"),
        )

    def post(self, request, pk):
        form = OrdenCompraForm(request.POST, instance=self.orden)
        formset = DetalleOrdenCompraFormSet(
            request.POST, instance=self.orden, prefix="lineas"
        )
        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    orden = OrdenCompra.objects.select_for_update().get(pk=self.orden.pk)
                    if not orden.editable:
                        raise ValidationError("La orden dejó de estar en borrador.")
                    form.save()
                    formset.instance = orden
                    _save_purchase_lines(formset)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Orden de compra actualizada.")
                return redirect("purchasing:detalle", pk=self.orden.pk)
        return self._render(request, form, formset)

    def _render(self, request, form, formset):
        return render(
            request,
            self.template_name,
            {"form": form, "lineas_formset": formset, "title": self.orden.numero},
        )


class OrdenCompraEstadoView(LoginRequiredMixin, View):
    def post(self, request, pk):
        _require_purchase_manager(request.user)
        orden = get_object_or_404(OrdenCompra, pk=pk)
        form = EstadoCompraForm(request.POST, orden=orden)
        if form.is_valid():
            try:
                cambiar_estado_compra(
                    orden_id=orden.pk,
                    nuevo_estado=form.cleaned_data["estado"],
                    usuario=request.user,
                )
            except ValidationError as error:
                messages.error(request, "; ".join(error.messages))
            else:
                messages.success(request, "Estado de la orden de compra actualizado.")
        else:
            messages.error(request, "Estado solicitado no válido.")
        return redirect("purchasing:detalle", pk=orden.pk)


def _require_receiver(user):
    if not (
        user.has_perm("purchasing.receive_goods")
        or user.has_perm("purchasing.manage_all_ordencompra")
    ):
        raise PermissionDenied


class RecepcionesPendientesView(LoginRequiredMixin, ListView):
    template_name = "purchasing/recepciones_pendientes.html"
    context_object_name = "ordenes"
    paginate_by = 30

    def dispatch(self, request, *args, **kwargs):
        _require_receiver(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return (
            OrdenCompra.objects.filter(
                estado__in=(
                    OrdenCompra.Estado.ENVIADA,
                    OrdenCompra.Estado.PARCIALMENTE_RECIBIDA,
                )
            )
            .select_related("proveedor")
            .prefetch_related("detalles__repuesto")
        )


class RecepcionCreateView(LoginRequiredMixin, View):
    template_name = "purchasing/recepcion_form.html"

    def dispatch(self, request, *args, **kwargs):
        _require_receiver(request.user)
        self.orden = get_object_or_404(
            OrdenCompra.objects.select_related("proveedor").prefetch_related(
                "detalles__repuesto",
                "detalles__recepciones__recepcion",
            ),
            pk=kwargs["pk"],
            estado__in=(
                OrdenCompra.Estado.ENVIADA,
                OrdenCompra.Estado.PARCIALMENTE_RECIBIDA,
            ),
        )
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        form = RecepcionForm(orden=self.orden)
        return render(
            request,
            self.template_name,
            {"form": form, "orden": self.orden},
        )

    def post(self, request, pk):
        form = RecepcionForm(request.POST, orden=self.orden)
        if form.is_valid():
            try:
                recepcion, creada = registrar_recepcion(
                    orden_id=self.orden.pk,
                    usuario=request.user,
                    solicitud_id=form.cleaned_data["solicitud_id"],
                    numero_documento=form.cleaned_data["numero_documento"],
                    observaciones=form.cleaned_data["observaciones"],
                    lineas=form.lineas_limpias(),
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(
                    request,
                    "Recepción registrada." if creada else "La recepción ya estaba registrada.",
                )
                return redirect("purchasing:recepcion_detalle", pk=recepcion.pk)
        return render(
            request,
            self.template_name,
            {"form": form, "orden": self.orden},
        )


class RecepcionListView(LoginRequiredMixin, ListView):
    template_name = "purchasing/recepciones_list.html"
    context_object_name = "recepciones"
    paginate_by = 30

    def dispatch(self, request, *args, **kwargs):
        _require_receiver(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return RecepcionMercaderia.objects.select_related(
            "orden_compra__proveedor", "recibida_por"
        )


class RecepcionDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        _require_receiver(request.user)
        recepcion = get_object_or_404(
            RecepcionMercaderia.objects.select_related(
                "orden_compra__proveedor", "recibida_por"
            ).prefetch_related("detalles__detalle_orden__repuesto"),
            pk=pk,
        )
        return render(
            request,
            "purchasing/recepcion_detalle.html",
            {"recepcion": recepcion},
        )
