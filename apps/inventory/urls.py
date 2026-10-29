from django.urls import include, path

from apps.core.maintainers import maintainer_patterns
from apps.inventory.forms import RepuestoForm
from apps.inventory.models import Repuesto
from apps.inventory.views import AjustarStockView

app_name = "inventory"

urlpatterns = [
    path(
        "repuestos/",
        include(
            (
                maintainer_patterns(Repuesto, RepuestoForm, "inventory:repuestos"),
                "repuestos",
            ),
            namespace="repuestos",
        ),
    ),
    path("stock/ajustar/", AjustarStockView.as_view(), name="ajustar_stock"),
]
