from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pymongo.errors import PyMongoError

from config.mongodb import MongoDBConnectionError, get_database


_ACTOR_SCHEMA = {
    "bsonType": "object",
    "required": ["user_id"],
    "properties": {
        "user_id": {"bsonType": ["int", "long", "null"]},
    },
    "additionalProperties": False,
}
_AUDIT_VALIDATOR = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": [
            "_id",
            "schema_version",
            "event_type",
            "occurred_at",
            "actor",
            "target",
            "metadata",
        ],
        "properties": {
            "_id": {"bsonType": "string"},
            "schema_version": {"bsonType": "int"},
            "event_type": {"bsonType": "string"},
            "occurred_at": {"bsonType": "date"},
            "actor": _ACTOR_SCHEMA,
            "target": {
                "bsonType": "object",
                "required": ["type", "id"],
                "properties": {
                    "type": {"bsonType": "string"},
                    "id": {"bsonType": ["int", "long", "string"]},
                },
                "additionalProperties": False,
            },
            "correlation_id": {"bsonType": "string"},
            "metadata": {"bsonType": "object"},
        },
        "additionalProperties": False,
    }
}
_WORKORDER_VALIDATOR = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": [
            "_id",
            "schema_version",
            "event_type",
            "occurred_at",
            "order_id",
            "order_number",
            "actor",
            "from_state",
            "to_state",
            "changed_fields",
        ],
        "properties": {
            "_id": {"bsonType": "string"},
            "schema_version": {"bsonType": "int"},
            "event_type": {"bsonType": "string"},
            "occurred_at": {"bsonType": "date"},
            "order_id": {"bsonType": ["int", "long"]},
            "order_number": {"bsonType": "string"},
            "actor": _ACTOR_SCHEMA,
            "from_state": {"bsonType": ["string", "null"]},
            "to_state": {"bsonType": ["string", "null"]},
            "changed_fields": {
                "bsonType": "array",
                "items": {"bsonType": "string"},
            },
        },
        "additionalProperties": False,
    }
}


class Command(BaseCommand):
    help = "Crea los índices documentados para las colecciones de auditoría."

    def handle(self, *args, **options):
        if not settings.MONGODB_ENABLED:
            self.stdout.write(
                self.style.WARNING("MongoDB deshabilitado; no se crean índices.")
            )
            return

        try:
            database = get_database()
            collections = {
                "audit_events": _AUDIT_VALIDATOR,
                "workorder_events": _WORKORDER_VALIDATOR,
            }
            existing_collections = set(database.list_collection_names())
            for name, validator in collections.items():
                if name in existing_collections:
                    database.command(
                        "collMod",
                        name,
                        validator=validator,
                        validationLevel="strict",
                        validationAction="error",
                    )
                else:
                    database.create_collection(
                        name,
                        validator=validator,
                        validationLevel="strict",
                        validationAction="error",
                    )

            database["audit_events"].create_index(
                [("target.type", 1), ("target.id", 1), ("occurred_at", -1)],
                name="audit_target_occurred",
            )
            database["audit_events"].create_index(
                [("actor.user_id", 1), ("occurred_at", -1)],
                name="audit_actor_occurred",
            )
            database["audit_events"].create_index(
                [("event_type", 1), ("occurred_at", -1)],
                name="audit_action_occurred",
            )
            database["workorder_events"].create_index(
                [("order_id", 1), ("occurred_at", -1)],
                name="workorder_occurred",
            )
        except MongoDBConnectionError as error:
            raise CommandError(str(error)) from error
        except PyMongoError as error:
            raise CommandError(
                "No se pudieron crear los índices de auditoría en MongoDB."
            ) from error

        self.stdout.write(self.style.SUCCESS("Índices de auditoría verificados."))
