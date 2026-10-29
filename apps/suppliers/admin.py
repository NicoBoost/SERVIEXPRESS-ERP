from django.contrib import admin

from apps.suppliers.models import Proveedor


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ("documento", "razon_social", "nombre_contacto", "correo", "activo")
    search_fields = ("documento", "razon_social", "nombre_contacto")
    list_filter = ("activo",)
