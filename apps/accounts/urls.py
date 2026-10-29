from django.urls import path

from apps.accounts.views import (
    ClienteLoginView,
    CuentaPendienteRevisionView,
    DesactivarVehiculoCuentaView,
    EditarVehiculoCuentaView,
    MiCuentaView,
    RegistroPublicoView,
    RegistrosPendientesView,
    RegistrationPasswordResetCompleteView,
    RegistrationPasswordResetConfirmView,
    RegistrationPasswordResetDoneView,
    RegistrationPasswordResetView,
    ReenviarVerificacionView,
    RevisarRegistroView,
    VehiculosCuentaView,
    VerificarCorreoView,
)

app_name = "accounts"

urlpatterns = [
    path("registrarse/", RegistroPublicoView.as_view(), name="registrarse"),
    path("verificar-correo/<str:token>/", VerificarCorreoView.as_view(), name="verificar_correo"),
    path("reenviar-verificacion/", ReenviarVerificacionView.as_view(), name="reenviar_verificacion"),
    path("recuperar/", RegistrationPasswordResetView.as_view(), name="password_reset"),
    path("recuperar/enviado/", RegistrationPasswordResetDoneView.as_view(), name="password_reset_done"),
    path(
        "recuperar/confirmar/<uidb64>/<token>/",
        RegistrationPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path("recuperar/completado/", RegistrationPasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("mi-cuenta/", MiCuentaView.as_view(), name="mi_cuenta"),
    path(
        "mi-cuenta/revision-pendiente/",
        CuentaPendienteRevisionView.as_view(),
        name="pendiente_revision",
    ),
    path("mi-cuenta/vehiculos/", VehiculosCuentaView.as_view(), name="vehiculos"),
    path(
        "mi-cuenta/vehiculos/<int:pk>/editar/",
        EditarVehiculoCuentaView.as_view(),
        name="editar_vehiculo",
    ),
    path(
        "mi-cuenta/vehiculos/<int:pk>/retirar/",
        DesactivarVehiculoCuentaView.as_view(),
        name="retirar_vehiculo",
    ),
    path(
        "revision-registros/",
        RegistrosPendientesView.as_view(),
        name="registros_pendientes",
    ),
    path(
        "revision-registros/<int:pk>/",
        RevisarRegistroView.as_view(),
        name="revisar_registro",
    ),
]
