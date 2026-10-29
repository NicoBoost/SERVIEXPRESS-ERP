from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from apps.accounts.views import ClienteLoginView
from apps.core.views import home

admin.site.site_header = "SERVIEXPRESS | Administración"
admin.site.site_title = "SERVIEXPRESS ERP"
admin.site.index_title = "Gestión del taller"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("reservar/", include("apps.bookings.public_urls", namespace="public_booking")),
    path(
        "cuentas/iniciar-sesion/",
        ClienteLoginView.as_view(),
        name="login",
    ),
    path("cuentas/cerrar-sesion/", auth_views.LogoutView.as_view(), name="logout"),
    path("cuentas/", include("apps.accounts.urls", namespace="accounts")),
    path("clientes/", include("apps.customers.urls", namespace="customers")),
    path("personal/", include("apps.staff.urls", namespace="staff")),
    path("proveedores/", include("apps.suppliers.urls", namespace="suppliers")),
    path("inventario/", include("apps.inventory.urls", namespace="inventory")),
    path("reservas/", include("apps.bookings.urls", namespace="bookings")),
    path("ordenes-servicio/", include("apps.workorders.urls", namespace="workorders")),
    path("compras/", include("apps.purchasing.urls", namespace="purchasing")),
    path("boletas/", include("apps.billing.urls", namespace="billing")),
    path("reportes/", include("apps.reports.urls", namespace="reports")),
    path("", home, name="home"),
]
