from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core.services.outbox import dispatch_outbox
from config.mongodb import MongoDBConnectionError


class Command(BaseCommand):
    help = "Publica eventos pendientes del Outbox en MongoDB."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=100)
        parser.add_argument("--lease-seconds", type=int, default=60)

    def handle(self, *args, **options):
        if not settings.MONGODB_ENABLED:
            self.stdout.write(
                self.style.WARNING("MongoDB deshabilitado; los eventos siguen pendientes.")
            )
            return

        try:
            summary = dispatch_outbox(
                batch_size=options["batch_size"],
                lease_seconds=options["lease_seconds"],
            )
        except MongoDBConnectionError as error:
            raise CommandError(str(error)) from error
        except ValueError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(
            "Outbox: "
            f"{summary.claimed} reclamados, "
            f"{summary.delivered} entregados, "
            f"{summary.failed} con error."
        )
        if summary.failed:
            raise CommandError(
                "Algunos eventos quedaron pendientes de reintento; "
                "revise los registros de la tarea."
            )
