from django.db.models import F
from django.shortcuts import render

from apps.inventory.models import Repuesto


def home(request):
    repuestos_stock_bajo = []
    if request.user.has_perm("inventory.view_repuesto"):
        repuestos_stock_bajo = Repuesto.objects.filter(
            activo=True,
            stock_actual__lt=F("stock_minimo"),
        ).order_by("nombre", "sku")

    return render(
        request,
        "core/home.html",
        {
            "repuestos_stock_bajo": repuestos_stock_bajo,
            "role_names": (
                request.user.groups.values_list("name", flat=True)
                if request.user.is_authenticated
                else ()
            ),
        },
    )
