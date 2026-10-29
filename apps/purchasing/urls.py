from django.urls import path

from apps.purchasing.views import (
    OrdenCompraCreateView,
    OrdenCompraDetailView,
    OrdenCompraEstadoView,
    OrdenCompraListView,
    OrdenCompraUpdateView,
    RecepcionCreateView,
    RecepcionDetailView,
    RecepcionListView,
    RecepcionesPendientesView,
)

app_name = "purchasing"

urlpatterns = [
    path("", OrdenCompraListView.as_view(), name="listar"),
    path("nueva/", OrdenCompraCreateView.as_view(), name="crear"),
    path("proveedor/<int:proveedor_id>/", OrdenCompraListView.as_view(), name="proveedor"),
    path("<int:pk>/", OrdenCompraDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", OrdenCompraUpdateView.as_view(), name="editar"),
    path("<int:pk>/estado/", OrdenCompraEstadoView.as_view(), name="estado"),
    path("recepciones/", RecepcionListView.as_view(), name="recepciones"),
    path("recepciones/pendientes/", RecepcionesPendientesView.as_view(), name="recepciones_pendientes"),
    path("<int:pk>/recepcion/nueva/", RecepcionCreateView.as_view(), name="recepcion_crear"),
    path("recepciones/<int:pk>/", RecepcionDetailView.as_view(), name="recepcion_detalle"),
]
