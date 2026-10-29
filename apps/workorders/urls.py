from django.urls import path

from apps.workorders.views import (
    OrdenServicioCreateView,
    OrdenServicioDetailView,
    OrdenServicioEstadoView,
    OrdenServicioListView,
    OrdenServicioUpdateView,
)

app_name = "workorders"

urlpatterns = [
    path("", OrdenServicioListView.as_view(), name="listar"),
    path("nueva/", OrdenServicioCreateView.as_view(), name="crear"),
    path("<int:pk>/", OrdenServicioDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", OrdenServicioUpdateView.as_view(), name="editar"),
    path("<int:pk>/estado/", OrdenServicioEstadoView.as_view(), name="estado"),
]
