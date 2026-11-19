from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.customers.models import Cliente, Vehiculo


CLIENTE_DOCUMENTO = "SEED-VEHICULO-001"
VEHICULO_PATENTE = "DEMO123"


class Command(BaseCommand):
    help = "Crea un cliente y vehículo de demostración en la base SQLite local."

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            help="Usuario al que asociar el vehículo; por defecto, el más antiguo.",
        )

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError(
                "seed_vehiculos solo puede ejecutarse con SQLite; no se modificó la base."
            )

        user_model = get_user_model()
        username = options["username"]
        if username:
            user = user_model.objects.filter(**{user_model.USERNAME_FIELD: username}).first()
            if user is None:
                raise CommandError(f"No existe el usuario «{username}».")
        else:
            user = user_model.objects.order_by("date_joined", "pk").first()

        with transaction.atomic():
            client = None
            if user is not None:
                client = Cliente.objects.filter(usuario=user).first()

            if client is None:
                client, created = Cliente.objects.get_or_create(
                    documento=CLIENTE_DOCUMENTO,
                    defaults={
                        "usuario": user,
                        "nombre": (
                            user.first_name.strip() or "Cliente"
                            if user is not None
                            else "Cliente"
                        ),
                        "apellido": (
                            user.last_name.strip() or "Demo"
                            if user is not None
                            else "Demo"
                        ),
                        "correo": user.email if user is not None else "",
                        "activo": True,
                    },
                )
                if user is not None and client.usuario_id not in (None, user.pk):
                    raise CommandError(
                        "El documento de demostración ya pertenece a otro usuario."
                    )
                if user is not None and client.usuario_id is None:
                    client.usuario = user
                    client.save(update_fields=("usuario", "actualizado_en"))
                if created:
                    self.stdout.write("Cliente de demostración creado.")

            if not client.activo:
                client.activo = True
                client.save(update_fields=("activo", "actualizado_en"))

            vehicle, created = Vehiculo.objects.get_or_create(
                patente=VEHICULO_PATENTE,
                defaults={
                    "cliente": client,
                    "marca": "Toyota",
                    "modelo": "Yaris",
                    "anio": 2020,
                    "activo": True,
                },
            )
            if vehicle.cliente_id != client.pk:
                raise CommandError(
                    f"La patente {VEHICULO_PATENTE} ya está asociada a otro cliente."
                )
            cambios = []
            if not vehicle.activo:
                vehicle.activo = True
                cambios.append("activo")
            if cambios:
                vehicle.save(update_fields=(*cambios, "actualizado_en"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Vehículo {'creado' if created else 'verificado'}: "
                f"{vehicle.marca} {vehicle.modelo} {vehicle.anio} "
                f"({vehicle.patente}), activo, cliente {client.nombre} "
                f"{client.apellido}."
            )
        )
        if user is None:
            self.stdout.write(
                self.style.WARNING(
                    "No había usuarios; el cliente quedó sin cuenta asociada. "
                    "Pasa --username para vincularlo a una cuenta."
                )
            )
