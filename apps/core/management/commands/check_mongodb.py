from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from config.mongodb import MongoDBConnectionError, check_mongodb_connection


class Command(BaseCommand):
    help = "Comprueba la conexión opcional con MongoDB mediante ping."

    def handle(self, *args, **options):
        if not settings.MONGODB_ENABLED:
            self.stdout.write(
                self.style.WARNING("MongoDB deshabilitado; se omite la conexión.")
            )
            return

        try:
            result = check_mongodb_connection()
        except MongoDBConnectionError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(
            self.style.SUCCESS(f"Conexión a MongoDB correcta: {result}")
        )
