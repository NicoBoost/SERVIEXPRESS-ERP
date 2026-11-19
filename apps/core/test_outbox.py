from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipIf
from unittest.mock import MagicMock, patch

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from pymongo.errors import ServerSelectionTimeoutError

from apps.core.models import OutboxEvent
from apps.core.services.outbox import (
    _claim_event,
    dispatch_outbox,
    enqueue_audit_event,
    enqueue_workorder_event,
)
from apps.core.services.outbox_monitoring import get_outbox_status
from config.mongodb import MongoDBConnectionError


class OutboxEnqueueTests(TestCase):
    def test_event_is_unique_by_dedupe_key(self):
        first, created = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=12,
            actor_user_id=7,
            metadata={"status": "PENDIENTE"},
            dedupe_key="booking:created:12",
        )
        second, created_again = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=12,
            actor_user_id=7,
            metadata={"status": "PENDIENTE"},
            dedupe_key="booking:created:12",
        )

        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(OutboxEvent.objects.count(), 1)

    def test_conflicting_dedupe_key_and_sensitive_payload_are_rejected(self):
        enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=12,
            actor_user_id=7,
            dedupe_key="booking:created:12",
        )
        with self.assertRaises(ValidationError):
            enqueue_audit_event(
                action="booking.cancelled",
                target_type="reservation",
                target_id=12,
                actor_user_id=7,
                dedupe_key="booking:created:12",
            )
        with self.assertRaises(ValidationError):
            enqueue_audit_event(
                action="account.registration_created",
                target_type="customer_registration",
                target_id=12,
                actor_user_id=7,
                metadata={"password": "do-not-store"},
            )
        self.assertEqual(OutboxEvent.objects.count(), 1)

    def test_outbox_event_rolls_back_with_the_business_transaction(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                enqueue_audit_event(
                    action="booking.created",
                    target_type="reservation",
                    target_id=12,
                    actor_user_id=7,
                    dedupe_key="booking:created:rollback",
                )
                raise RuntimeError("roll back")

        self.assertFalse(
            OutboxEvent.objects.filter(
                dedupe_key="booking:created:rollback"
            ).exists()
        )

    def test_workorder_event_contains_field_names_but_no_field_values(self):
        event, created = enqueue_workorder_event(
            action="workorder.updated",
            order_id=23,
            order_number="OS-123",
            actor_user_id=7,
            changed_fields=["observaciones", "diagnostico", "observaciones"],
        )

        self.assertTrue(created)
        self.assertEqual(
            event.payload["changed_fields"],
            ["diagnostico", "observaciones"],
        )
        self.assertNotIn("diagnostico", event.payload)
        self.assertNotIn("observaciones", event.payload)


class OutboxDispatchTests(TestCase):
    def create_event(self):
        return enqueue_audit_event(
            action="inventory.stock_adjusted",
            target_type="part",
            target_id=31,
            actor_user_id=7,
            metadata={"movement_type": "ENTRADA", "delta": 4},
            dedupe_key="inventory:movement:31",
        )[0]

    @override_settings(MONGODB_ENABLED=False)
    @patch("apps.core.services.outbox.check_mongodb_connection")
    @patch("apps.core.services.outbox.get_database")
    def test_disabled_dispatcher_leaves_events_pending(
        self, get_database, check_connection
    ):
        event = self.create_event()

        summary = dispatch_outbox()

        event.refresh_from_db()
        self.assertTrue(summary.disabled)
        self.assertEqual(event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(event.attempts, 0)
        get_database.assert_not_called()
        check_connection.assert_not_called()

    @override_settings(MONGODB_ENABLED=True)
    @patch("apps.core.services.outbox.check_mongodb_connection")
    @patch("apps.core.services.outbox.get_database")
    def test_dispatch_upserts_by_event_id_and_marks_delivery(
        self, get_database, check_connection
    ):
        event = self.create_event()
        collection = get_database.return_value["audit_events"]
        collection.update_one.return_value.acknowledged = True

        summary = dispatch_outbox()

        event.refresh_from_db()
        self.assertEqual(summary.claimed, 1)
        self.assertEqual(summary.delivered, 1)
        self.assertEqual(summary.failed, 0)
        self.assertEqual(event.status, OutboxEvent.Status.DELIVERED)
        self.assertEqual(event.attempts, 1)
        self.assertIsNotNone(event.last_attempt_at)
        self.assertIsNotNone(event.delivered_at)
        check_connection.assert_called_once_with()
        collection.update_one.assert_called_once()
        query, update = collection.update_one.call_args.args[:2]
        self.assertEqual(query, {"_id": str(event.event_id)})
        self.assertEqual(update["$setOnInsert"]["event_type"], event.action)
        self.assertNotIn("password", update["$setOnInsert"])

    @override_settings(MONGODB_ENABLED=True)
    @patch(
        "apps.core.services.outbox.check_mongodb_connection",
        side_effect=MongoDBConnectionError("offline"),
    )
    @patch("apps.core.services.outbox.get_database")
    def test_unavailable_mongodb_does_not_claim_outbox_event(
        self, get_database, check_connection
    ):
        event = self.create_event()

        with self.assertRaises(MongoDBConnectionError):
            dispatch_outbox()

        event.refresh_from_db()
        self.assertEqual(event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(event.attempts, 0)
        get_database.assert_not_called()
        check_connection.assert_called_once_with()

    @override_settings(MONGODB_ENABLED=True)
    @patch("apps.core.services.outbox.check_mongodb_connection")
    @patch("apps.core.services.outbox.get_database")
    def test_write_failure_records_retry_without_exception_text(
        self, get_database, check_connection
    ):
        event = self.create_event()
        collection = get_database.return_value["audit_events"]
        collection.update_one.side_effect = ServerSelectionTimeoutError(
            "contains connection details"
        )

        summary = dispatch_outbox()

        event.refresh_from_db()
        self.assertEqual(summary.failed, 1)
        self.assertEqual(event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(event.attempts, 1)
        self.assertIsNotNone(event.last_attempt_at)
        self.assertEqual(event.last_error_code, "ServerSelectionTimeoutError")
        self.assertNotIn("connection details", event.last_error_code)

    @override_settings(MONGODB_ENABLED=True)
    @patch("apps.core.services.outbox.check_mongodb_connection")
    @patch("apps.core.services.outbox.get_database")
    def test_failed_event_can_retry_and_deliver_after_reconnection(
        self, get_database, check_connection
    ):
        event = self.create_event()
        collection = get_database.return_value["audit_events"]
        collection.update_one.side_effect = ServerSelectionTimeoutError("offline")

        first_summary = dispatch_outbox()
        event.refresh_from_db()
        first_attempt_at = event.last_attempt_at
        self.assertEqual(first_summary.failed, 1)
        self.assertEqual(event.status, OutboxEvent.Status.PENDING)
        self.assertEqual(event.attempts, 1)
        self.assertIsNotNone(first_attempt_at)

        OutboxEvent.objects.filter(pk=event.pk).update(
            next_attempt_at=timezone.now() - timedelta(seconds=1)
        )
        collection.update_one.side_effect = None
        collection.update_one.return_value.acknowledged = True

        second_summary = dispatch_outbox()

        event.refresh_from_db()
        self.assertEqual(second_summary.delivered, 1)
        self.assertEqual(event.status, OutboxEvent.Status.DELIVERED)
        self.assertEqual(event.attempts, 2)
        self.assertGreaterEqual(event.last_attempt_at, first_attempt_at)
        self.assertIsNotNone(event.delivered_at)
        self.assertEqual(event.last_error_code, "")
        self.assertEqual(collection.update_one.call_count, 2)
        self.assertEqual(
            collection.update_one.call_args_list[0].args[0],
            collection.update_one.call_args_list[1].args[0],
        )

    @override_settings(MONGODB_ENABLED=True)
    @patch("apps.core.management.commands.ensure_mongodb_indexes.get_database")
    def test_index_command_creates_expected_indexes(self, get_database):
        audit_collection = MagicMock()
        workorder_collection = MagicMock()
        database = MagicMock()
        database.__getitem__.side_effect = {
            "audit_events": audit_collection,
            "workorder_events": workorder_collection,
        }.__getitem__
        get_database.return_value = database

        call_command("ensure_mongodb_indexes")

        self.assertEqual(audit_collection.create_index.call_count, 3)
        workorder_collection.create_index.assert_called_once()


class OutboxMonitoringTests(TestCase):
    def test_status_snapshot_separates_pending_failed_and_expired_processing(self):
        now = timezone.now()
        pending, _ = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=1,
            actor_user_id=1,
        )
        failed, _ = enqueue_audit_event(
            action="booking.cancelled",
            target_type="reservation",
            target_id=2,
            actor_user_id=1,
        )
        processing, _ = enqueue_audit_event(
            action="inventory.stock_adjusted",
            target_type="part",
            target_id=3,
            actor_user_id=1,
        )
        delivered, _ = enqueue_audit_event(
            action="purchase.received",
            target_type="purchase",
            target_id=4,
            actor_user_id=1,
        )
        OutboxEvent.objects.filter(pk=failed.pk).update(
            last_error_code="ServerSelectionTimeoutError"
        )
        OutboxEvent.objects.filter(pk=processing.pk).update(
            status=OutboxEvent.Status.PROCESSING,
            locked_until=now - timedelta(seconds=1),
        )
        OutboxEvent.objects.filter(pk=delivered.pk).update(
            status=OutboxEvent.Status.DELIVERED,
            delivered_at=now,
        )

        snapshot = get_outbox_status(now=now)

        self.assertEqual(snapshot.pending, 1)
        self.assertEqual(snapshot.failed, 1)
        self.assertEqual(snapshot.processing, 1)
        self.assertEqual(snapshot.expired_processing, 1)
        self.assertEqual(snapshot.delivered, 1)
        self.assertEqual(snapshot.total, 4)
        self.assertEqual(pending.status, OutboxEvent.Status.PENDING)

    @override_settings(MONGODB_ENABLED=False)
    def test_admin_monitor_is_view_only_and_does_not_render_payload(self):
        user = get_user_model().objects.create_user(
            username="outbox-reader",
            password="test-password",
            is_staff=True,
        )
        permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(OutboxEvent),
            codename="view_outboxevent",
        )
        user.user_permissions.add(permission)
        self.client.force_login(user)
        event, _ = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=17,
            actor_user_id=3,
            metadata={"internal_reference": "hidden-payload-marker"},
            dedupe_key="hidden-dedupe-key",
        )

        admin_model = site._registry[OutboxEvent]
        self.assertFalse(admin_model.has_add_permission(None))
        self.assertFalse(admin_model.has_change_permission(None))
        self.assertFalse(admin_model.has_delete_permission(None))

        changelist = self.client.get(reverse("admin:core_outboxevent_changelist"))
        detail = self.client.get(
            reverse("admin:core_outboxevent_change", args=[event.pk])
        )

        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, "Estado del Outbox")
        self.assertContains(changelist, "Pendientes: 1")
        self.assertNotContains(changelist, "hidden-payload-marker")
        self.assertNotContains(changelist, "hidden-dedupe-key")
        self.assertEqual(detail.status_code, 200)
        self.assertNotContains(detail, "hidden-payload-marker")
        self.assertNotContains(detail, "hidden-dedupe-key")
        self.assertNotContains(detail, 'name="_save"')

        self.client.post(
            reverse("admin:core_outboxevent_change", args=[event.pk]),
            {"action": "booking.cancelled"},
        )
        self.client.post(
            reverse("admin:core_outboxevent_delete", args=[event.pk]),
            {},
        )
        self.client.post(reverse("admin:core_outboxevent_add"), {})
        event.refresh_from_db()
        self.assertEqual(event.action, "booking.created")
        self.assertTrue(OutboxEvent.objects.filter(pk=event.pk).exists())


class OutboxConcurrentClaimTests(TransactionTestCase):
    reset_sequences = True

    def test_second_dispatcher_cannot_take_a_live_lease(self):
        event, _ = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=30,
            actor_user_id=7,
        )
        now = timezone.now()
        lease_until = now + timedelta(seconds=60)

        first_claim = _claim_event(
            event.pk,
            now=now,
            lease_until=lease_until,
        )
        second_claim = _claim_event(
            event.pk,
            now=now,
            lease_until=lease_until,
        )

        self.assertIsNotNone(first_claim)
        self.assertIsNone(second_claim)
        event.refresh_from_db()
        self.assertEqual(event.attempts, 1)

    @skipIf(
        connection.vendor == "sqlite",
        "SQLite shared-memory locking is not a reliable multi-writer concurrency test; "
        "run the threaded test against the deployment relational backend.",
    )
    def test_two_dispatchers_cannot_claim_the_same_live_event(self):
        event, _ = enqueue_audit_event(
            action="booking.created",
            target_type="reservation",
            target_id=31,
            actor_user_id=7,
        )
        barrier = Barrier(2)

        def claim():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                now = timezone.now()
                return _claim_event(
                    event.pk,
                    now=now,
                    lease_until=now + timedelta(seconds=60),
                )
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: claim(), range(2)))

        self.assertEqual(sum(result is not None for result in results), 1)
        event.refresh_from_db()
        self.assertEqual(event.status, OutboxEvent.Status.PROCESSING)
        self.assertEqual(event.attempts, 1)
        self.assertIsNotNone(event.claim_token)
