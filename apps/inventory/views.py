from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from apps.inventory.forms import AjusteStockForm
from apps.inventory.services import ajustar_stock
from apps.staff.models import Empleado


class AjustarStockView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "inventory.adjust_stock"
    template_name = "inventory/ajustar_stock.html"

    def get(self, request):
        return render(request, self.template_name, {"form": AjusteStockForm()})

    def post(self, request):
        form = AjusteStockForm(request.POST)
        if form.is_valid():
            empleado_id = Empleado.objects.filter(
                usuario_id=request.user.pk
            ).values_list("pk", flat=True).first()
            data = form.cleaned_data
            ajustar_stock(
                repuesto_id=data["repuesto"].pk,
                tipo=data["tipo"],
                delta=data["delta"],
                empleado_id=empleado_id,
                usuario_id=request.user.pk,
                referencia=data["referencia"],
                observacion=data["observacion"],
            )
            messages.success(request, "Movimiento de inventario registrado.")
            return redirect("inventory:ajustar_stock")
        return render(request, self.template_name, {"form": form})
