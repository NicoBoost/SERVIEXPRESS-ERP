from django.contrib import admin

from apps.bookings.models import (
    BloqueoAgenda,
    Feriado,
    HorarioAtencion,
    Reserva,
    ServicioAgendable,
    SolicitudReservaPublica,
)


@admin.register(ServicioAgendable)
class ServicioAgendableAdmin(admin.ModelAdmin):
    list_display = ("nombre", "duracion_minutos", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre", "descripcion")
    filter_horizontal = ("mecanicos",)


@admin.register(HorarioAtencion)
class HorarioAtencionAdmin(admin.ModelAdmin):
    list_display = ("dia_semana", "apertura", "cierre", "intervalo_minutos", "activo")
    list_filter = ("activo",)


@admin.register(BloqueoAgenda)
class BloqueoAgendaAdmin(admin.ModelAdmin):
    list_display = ("inicio", "termino", "motivo", "activo")
    list_filter = ("activo",)
    search_fields = ("motivo",)
    date_hierarchy = "inicio"


@admin.register(Feriado)
class FeriadoAdmin(admin.ModelAdmin):
    list_display = ("fecha", "descripcion", "activo")
    list_filter = ("activo",)
    search_fields = ("descripcion",)
    date_hierarchy = "fecha"


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = ("inicio", "cliente", "vehiculo", "mecanico", "estado")
    list_filter = ("estado",)
    search_fields = ("cliente__documento", "cliente__nombre", "vehiculo__patente")
    list_select_related = ("cliente", "vehiculo", "mecanico")
    date_hierarchy = "inicio"
    ordering = ("-inicio",)
    list_per_page = 30


@admin.register(SolicitudReservaPublica)
class SolicitudReservaPublicaAdmin(admin.ModelAdmin):
    list_display = ("inicio", "nombre", "apellido", "patente", "servicio", "estado")
    list_filter = ("estado", "servicio")
    search_fields = ("nombre", "apellido", "correo", "patente")
    readonly_fields = (
        "solicitud_id",
        "creada_en",
        "reserva",
        "servicio",
        "inicio",
        "duracion_minutos",
        "nombre",
        "apellido",
        "correo",
        "telefono",
        "patente",
        "marca",
        "modelo",
        "anio",
        "usuario",
        "estado",
    )
    list_select_related = ("servicio", "reserva")

    def has_add_permission(self, request):
        return False
