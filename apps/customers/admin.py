from django.contrib import admin

from apps.customers.models import Cliente, Vehiculo


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("documento", "nombre", "apellido", "correo", "activo")
    search_fields = ("documento", "nombre", "apellido", "correo")
    list_filter = ("activo",)
    list_per_page = 30
    ordering = ("apellido", "nombre")
    list_select_related = ("usuario",)

    def get_exclude(self, request, obj=None):
        exclude = list(super().get_exclude(request, obj) or ())
        if not request.user.has_perm("auth.change_user"):
            exclude.append("usuario")
        return exclude


@admin.register(Vehiculo)
class VehiculoAdmin(admin.ModelAdmin):
    list_display = ("patente", "marca", "modelo", "anio", "cliente", "activo")
    search_fields = ("patente", "vin", "cliente__documento")
    list_filter = ("activo", "marca")
    list_per_page = 30
    ordering = ("patente",)
    list_select_related = ("cliente",)
