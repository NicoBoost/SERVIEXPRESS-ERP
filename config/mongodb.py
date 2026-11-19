import atexit
import threading
from typing import Any

from django.conf import settings
from pymongo import MongoClient
from pymongo.errors import PyMongoError


class MongoDBError(RuntimeError):
    pass


class MongoDBDisabledError(MongoDBError):
    pass


class MongoDBConnectionError(MongoDBError):
    pass


_client: MongoClient | None = None
_client_lock = threading.Lock()


def get_client() -> MongoClient:
    if not settings.MONGODB_ENABLED:
        raise MongoDBDisabledError("MongoDB está deshabilitado.")

    global _client
    with _client_lock:
        if _client is None:
            try:
                _client = MongoClient(
                    settings.MONGODB_URI,
                    serverSelectionTimeoutMS=(
                        settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS
                    ),
                )
            except PyMongoError as error:
                raise MongoDBConnectionError(
                    "No se pudo crear el cliente de MongoDB."
                ) from error
        return _client


def get_database():
    return get_client()[settings.MONGODB_DATABASE]


def check_mongodb_connection() -> dict[str, Any]:
    try:
        return get_database().command("ping")
    except PyMongoError as error:
        raise MongoDBConnectionError(
            "No se pudo establecer conexión con MongoDB."
        ) from error


def close_mongodb_connection() -> None:
    global _client
    with _client_lock:
        client = _client
        _client = None
    if client is not None:
        client.close()


atexit.register(close_mongodb_connection)
