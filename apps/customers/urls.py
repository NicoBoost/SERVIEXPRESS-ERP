from django.urls import include, path

from apps.core.maintainers import maintainer_patterns
from apps.customers.forms import ClienteForm, VehiculoForm
from apps.customers.models import Cliente, Vehiculo

app_name = "customers"

urlpatterns = [
    path(
        "clientes/",
        include(
            (maintainer_patterns(Cliente, ClienteForm, "customers:clientes"), "clientes"),
            namespace="clientes",
        ),
    ),
    path(
        "vehiculos/",
        include(
            (
                maintainer_patterns(Vehiculo, VehiculoForm, "customers:vehiculos"),
                "vehiculos",
            ),
            namespace="vehiculos",
        ),
    ),
]
