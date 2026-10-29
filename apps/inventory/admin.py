from django.contrib import admin

from apps.inventory.models import MovimientoInventario, Repuesto


@admin.register(Repuesto)
class RepuestoAdmin(admin.ModelAdmin):
    list_display = ("sku", "nombre", "stock_actual", "stock_minimo", "activo")
    search_fields = ("sku", "nombre")
    list_filter = ("activo",)
    readonly_fields = ("stock_actual",)
    list_per_page = 30
    ordering = ("nombre",)


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    list_display = ("repuesto", "tipo", "delta", "registrado_por", "creado_en")
    list_filter = ("tipo", "creado_en")
    search_fields = ("repuesto__sku", "referencia")
    list_select_related = ("repuesto", "registrado_por")
    date_hierarchy = "creado_en"
    list_per_page = 30
    readonly_fields = (
        "repuesto",
        "registrado_por",
        "tipo",
        "delta",
        "referencia",
        "observacion",
        "creado_en",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
