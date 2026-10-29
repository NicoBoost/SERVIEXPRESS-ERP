from django.urls import path

from apps.bookings.public_views import (
    DisponibilidadReservaView,
    PortalReservaView,
)

app_name = "public_booking"

urlpatterns = [
    path("", PortalReservaView.as_view(), name="portal"),
    path("disponibilidad/", DisponibilidadReservaView.as_view(), name="disponibilidad"),
]
