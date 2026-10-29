from django.urls import include, path

from apps.core.maintainers import maintainer_patterns
from apps.suppliers.forms import ProveedorForm
from apps.suppliers.models import Proveedor

app_name = "suppliers"

urlpatterns = [
    path(
        "",
        include(
            (
                maintainer_patterns(Proveedor, ProveedorForm, "suppliers:proveedores"),
                "proveedores",
            ),
            namespace="proveedores",
        ),
    ),
]
