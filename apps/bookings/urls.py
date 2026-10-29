from django.urls import path

from apps.bookings.views import (
    ReservaCancelView,
    ReservaCreateView,
    ReservaConfirmView,
    ReservaDetailView,
    ReservaListView,
    ReservaUpdateView,
)
from apps.bookings.public_views import (
    RevisarSolicitudPublicaView,
    SolicitudesPublicasView,
)

app_name = "bookings"

urlpatterns = [
    path(
        "solicitudes-publicas/",
        SolicitudesPublicasView.as_view(),
        name="solicitudes_publicas",
    ),
    path(
        "solicitudes-publicas/<int:pk>/",
        RevisarSolicitudPublicaView.as_view(),
        name="revisar_solicitud_publica",
    ),
    path("", ReservaListView.as_view(), name="listar"),
    path("nueva/", ReservaCreateView.as_view(), name="crear"),
    path("<int:pk>/", ReservaDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", ReservaUpdateView.as_view(), name="editar"),
    path("<int:pk>/cancelar/", ReservaCancelView.as_view(), name="cancelar"),
    path("<int:pk>/confirmar/", ReservaConfirmView.as_view(), name="confirmar"),
]
