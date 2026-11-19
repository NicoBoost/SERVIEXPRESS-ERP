from unittest.mock import Mock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings
from pymongo.errors import ServerSelectionTimeoutError

from config.mongodb import (
    MongoDBConnectionError,
    MongoDBDisabledError,
    check_mongodb_connection,
    close_mongodb_connection,
    get_client,
    get_database,
)


class MongoDBConnectionTests(SimpleTestCase):
    def tearDown(self):
        close_mongodb_connection()

    @override_settings(MONGODB_ENABLED=False)
    @patch("config.mongodb.MongoClient")
    def test_disabled_mongodb_does_not_create_a_client(self, mongo_client):
        with self.assertRaises(MongoDBDisabledError):
            get_client()
        mongo_client.assert_not_called()

    @override_settings(
        MONGODB_ENABLED=True,
        MONGODB_URI="mongodb://127.0.0.1:27017/",
        MONGODB_DATABASE="serviexpress_test",
        MONGODB_SERVER_SELECTION_TIMEOUT_MS=100,
    )
    @patch("config.mongodb.MongoClient")
    def test_client_is_shared_and_closed_explicitly(self, mongo_client):
        client = mongo_client.return_value

        self.assertIs(get_client(), client)
        self.assertIs(get_client(), client)
        self.assertIs(get_database(), client["serviexpress_test"])
        mongo_client.assert_called_once_with(
            "mongodb://127.0.0.1:27017/",
            serverSelectionTimeoutMS=100,
        )

        close_mongodb_connection()
        client.close.assert_called_once_with()

    @override_settings(MONGODB_ENABLED=True)
    @patch("config.mongodb.get_database")
    def test_connection_check_runs_ping(self, get_database_mock):
        database = get_database_mock.return_value
        database.command.return_value = {"ok": 1.0}

        self.assertEqual(check_mongodb_connection(), {"ok": 1.0})
        database.command.assert_called_once_with("ping")

    @override_settings(MONGODB_ENABLED=True)
    @patch("config.mongodb.get_database")
    def test_connection_errors_are_reported_without_connection_details(
        self, get_database_mock
    ):
        get_database_mock.return_value.command.side_effect = (
            ServerSelectionTimeoutError("connection refused")
        )

        with self.assertRaises(MongoDBConnectionError) as raised:
            check_mongodb_connection()

        self.assertIsInstance(raised.exception.__cause__, ServerSelectionTimeoutError)
        self.assertNotIn("connection refused", str(raised.exception))

    @override_settings(MONGODB_ENABLED=False)
    @patch("apps.core.management.commands.check_mongodb.check_mongodb_connection")
    def test_management_check_skips_ping_when_disabled(self, connection_check):
        call_command("check_mongodb", stdout=Mock())
        connection_check.assert_not_called()

    @override_settings(MONGODB_ENABLED=True)
    @patch(
        "apps.core.management.commands.check_mongodb.check_mongodb_connection",
        side_effect=MongoDBConnectionError("No se pudo establecer conexión con MongoDB."),
    )
    def test_management_check_reports_connection_failure(self, connection_check):
        with self.assertRaises(CommandError):
            call_command("check_mongodb", stdout=Mock())
        connection_check.assert_called_once_with()
