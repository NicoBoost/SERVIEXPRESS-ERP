from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from apps.staff.models import Empleado


User = get_user_model()
admin.site.unregister(User)


class ServiexpressUserAdmin(UserAdmin):
    fieldsets = tuple(
        (
            section,
            {
                **options,
                "fields": tuple(
                    field
                    for field in options["fields"]
                    if field not in {"is_superuser", "user_permissions"}
                ),
            },
        )
        for section, options in UserAdmin.fieldsets
    )
    add_fieldsets = tuple(
        (
            section,
            {
                **options,
                "fields": tuple(
                    field
                    for field in options["fields"]
                    if field not in {"is_superuser", "user_permissions"}
                ),
            },
        )
        for section, options in UserAdmin.add_fieldsets
    )


admin.site.register(User, ServiexpressUserAdmin)


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    list_display = (
        "documento",
        "nombre",
        "apellido",
        "cargo",
        "es_mecanico",
        "usuario",
        "activo",
    )
    search_fields = ("documento", "nombre", "apellido", "correo")
    list_filter = ("activo", "cargo", "es_mecanico")
