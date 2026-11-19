from datetime import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.bookings.models import HorarioAtencion, ServicioAgendable
from apps.staff.models import Empleado


MECANICO_DOCUMENTO = "SEED-AGENDA-001"
SERVICIOS = (
    ("Cambio de aceite", 45, "Servicio de demostración para reservas."),
    ("Diagnóstico por escáner", 30, "Servicio de demostración para reservas."),
    ("Cambio de pastillas de freno", 90, "Servicio de demostración para reservas."),
)
APERTURA = time(9, 0)
CIERRE = time(17, 0)
INTERVALO_MINUTOS = 30


class Command(BaseCommand):
    help = "Crea datos de demostración para la agenda local SQLite."

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError(
                "seed_agenda solo puede ejecutarse con SQLite; no se modificó la base."
            )

        with transaction.atomic():
            mecanico, creado = Empleado.objects.get_or_create(
                documento=MECANICO_DOCUMENTO,
                defaults={
                    "nombre": "Mecánico",
                    "apellido": "Demo Agenda",
                    "correo": "mecanico.demo@example.test",
                    "cargo": "Mecánico de demostración",
                    "activo": True,
                    "es_mecanico": True,
                },
            )
            cambios = []
            if not mecanico.activo:
                mecanico.activo = True
                cambios.append("activo")
            if not mecanico.es_mecanico:
                mecanico.es_mecanico = True
                cambios.append("es_mecanico")
            if cambios:
                mecanico.save(update_fields=cambios)
            self.stdout.write(
                f"Mecánico de demostración: {'creado' if creado else 'verificado'}."
            )

            for nombre, duracion, descripcion in SERVICIOS:
                servicio, creado = ServicioAgendable.objects.get_or_create(
                    nombre=nombre,
                    defaults={
                        "duracion_minutos": duracion,
                        "descripcion": descripcion,
                        "activo": True,
                    },
                )
                if (
                    not servicio.activo
                    or servicio.duracion_minutos != duracion
                ):
                    raise CommandError(
                        f"El servicio existente «{nombre}» está inactivo o tiene "
                        "una duración distinta; no se modificó."
                    )
                servicio.mecanicos.add(mecanico)
                self.stdout.write(
                    f"Servicio «{nombre}» ({duracion} min): "
                    f"{'creado' if creado else 'verificado'} y asignado."
                )

            for dia_semana in range(5):
                horario, creado = HorarioAtencion.objects.get_or_create(
                    dia_semana=dia_semana,
                    defaults={
                        "apertura": APERTURA,
                        "cierre": CIERRE,
                        "intervalo_minutos": INTERVALO_MINUTOS,
                        "activo": True,
                    },
                )
                if (
                    not horario.activo
                    or horario.apertura != APERTURA
                    or horario.cierre != CIERRE
                    or horario.intervalo_minutos != INTERVALO_MINUTOS
                ):
                    raise CommandError(
                        f"Ya existe un horario distinto para el día "
                        f"{horario.get_dia_semana_display()}; no se modificó."
                    )
                self.stdout.write(
                    f"Horario de {horario.get_dia_semana_display()} "
                    f"{APERTURA:%H:%M}–{CIERRE:%H:%M}, cada "
                    f"{INTERVALO_MINUTOS} min: "
                    f"{'creado' if creado else 'verificado'}."
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Agenda de demostración lista. Los horarios son semanales y "
                "recurrentes; no se crearon citas ni precios."
            )
        )
