import os
import uuid
from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.models import OutboxEvent
from apps.core.services.outbox import (
    dispatch_outbox,
    enqueue_audit_event,
    enqueue_workorder_event,
)
from config.mongodb import MongoDBConnectionError, get_client, get_database


_TEST_DATABASE = f"serviexpress_test_audit_{uuid.uuid4().hex}"


@skipUnless(
    os.getenv("SERVIEXPRESS_RUN_MONGODB_INTEGRATION") == "1",
    "Set SERVIEXPRESS_RUN_MONGODB_INTEGRATION=1 to use an isolated MongoDB test database.",
)
@override_settings(MONGODB_ENABLED=True, MONGODB_DATABASE=_TEST_DATABASE)
class MongoDBOutboxIntegrationTests(TestCase):
    def setUp(self):
        call_command("ensure_mongodb_indexes")

    def tearDown(self):
        get_client().drop_database(_TEST_DATABASE)

    def test_outbox_events_persist_in_their_validated_collections(self):
        audit_event, _ = enqueue_audit_event(
            action="inventory.stock_adjusted",
            target_type="part",
            target_id=41,
            actor_user_id=9,
            metadata={"movement_type": "ENTRADA", "delta": 3},
            dedupe_key=f"test:inventory:{uuid.uuid4()}",
        )
        workorder_event, _ = enqueue_workorder_event(
            action="workorder.state_changed",
            order_id=52,
            order_number="OS-TEST-52",
            actor_user_id=9,
            from_state="EN_REPARACION",
            to_state="TERMINADA",
            dedupe_key=f"test:workorder:{uuid.uuid4()}",
        )

        with patch(
            "apps.core.services.outbox.check_mongodb_connection",
            side_effect=MongoDBConnectionError("simulated outage"),
        ):
            with self.assertRaises(MongoDBConnectionError):
                dispatch_outbox(batch_size=10)
        audit_event.refresh_from_db()
        workorder_event.refresh_from_db()
        self.assertEqual(audit_event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(workorder_event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(audit_event.attempts, 0)
        self.assertEqual(workorder_event.attempts, 0)

        summary = dispatch_outbox(batch_size=10)

        self.assertEqual(summary.delivered, 2)
        audit_document = get_database()["audit_events"].find_one(
            {"_id": str(audit_event.event_id)}
        )
        workorder_document = get_database()["workorder_events"].find_one(
            {"_id": str(workorder_event.event_id)}
        )
        self.assertEqual(audit_document["event_type"], "inventory.stock_adjusted")
        self.assertEqual(audit_document["target"]["id"], 41)
        self.assertEqual(workorder_document["order_id"], 52)
        self.assertEqual(workorder_document["to_state"], "TERMINADA")
        self.assertEqual(
            audit_collection_count("audit_events", audit_event.event_id),
            1,
        )
        self.assertEqual(
            audit_collection_count("workorder_events", workorder_event.event_id),
            1,
        )
        audit_event.refresh_from_db()
        workorder_event.refresh_from_db()
        self.assertEqual(audit_event.status, OutboxEvent.Status.DELIVERED)
        self.assertEqual(workorder_event.status, OutboxEvent.Status.DELIVERED)
        self.assertIsNotNone(audit_event.last_attempt_at)
        self.assertIsNotNone(workorder_event.last_attempt_at)

        expired_lease = timezone.now() - timedelta(seconds=1)
        OutboxEvent.objects.filter(pk=audit_event.pk).update(
            status=OutboxEvent.Status.PROCESSING,
            delivered_at=None,
            locked_until=expired_lease,
        )

        retry_summary = dispatch_outbox(batch_size=10)

        self.assertEqual(retry_summary.delivered, 1)
        self.assertEqual(
            audit_collection_count("audit_events", audit_event.event_id),
            1,
        )
        audit_event.refresh_from_db()
        self.assertEqual(audit_event.status, OutboxEvent.Status.DELIVERED)


def audit_collection_count(collection_name, event_id):
    return get_database()[collection_name].count_documents({"_id": str(event_id)})
