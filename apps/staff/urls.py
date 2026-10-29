from django.urls import include, path

from apps.core.maintainers import maintainer_patterns
from apps.staff.forms import EmpleadoForm
from apps.staff.models import Empleado

app_name = "staff"

urlpatterns = [
    path(
        "",
        include(
            (maintainer_patterns(Empleado, EmpleadoForm, "staff:empleados"), "empleados"),
            namespace="empleados",
        ),
    ),
]
