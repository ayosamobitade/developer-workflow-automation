Pythonfrom datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_delivery import (
    PaymentProviderWebhookDelivery,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_delivery_factory import (
    PaymentProviderWebhookDeliveryFactory,
)


class PaymentProviderWebhookDeliveryModelTests(TestCase):
    def test_factory_creates_valid_delivery(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNotNone(delivery.pk)
        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.PENDING,
        )
        self.assertEqual(delivery.http_method, "POST")
        self.assertEqual(delivery.attempt_count, 0)
        self.assertEqual(delivery.maximum_attempts, 5)
        self.assertTrue(delivery.is_active)

    def test_delivery_has_uuid_primary_key(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNotNone(delivery.pk)
        self.assertEqual(delivery.pk.version, 4)

    def test_delivery_reference_must_be_unique(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(ValidationError):
            PaymentProviderWebhookDeliveryFactory(
                delivery_reference=delivery.delivery_reference
            )

    def test_string_representation_contains_reference_and_status(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertEqual(
            str(delivery),
            f"{delivery.delivery_reference} ({delivery.status})",
        )

    def test_default_json_fields_are_independent_dictionaries(self):
        first = PaymentProviderWebhookDeliveryFactory()
        second = PaymentProviderWebhookDeliveryFactory()

        self.assertEqual(first.payload, {})
        self.assertEqual(first.request_headers, {"Content-Type": "application/json"})
        self.assertEqual(first.response_headers, {})
        self.assertEqual(first.metadata, {})

        first.payload["changed"] = True
        first.request_headers["X-Test"] = "value"
        first.response_headers["X-Test"] = "value"
        first.metadata["changed"] = True

        self.assertEqual(second.payload, {})
        self.assertEqual(
            second.request_headers,
            {"Content-Type": "application/json"},
        )
        self.assertEqual(second.response_headers, {})
        self.assertEqual(second.metadata, {})

    def test_http_method_is_normalized_to_uppercase_on_save(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            http_method="patch"
        )

        delivery.save()

        self.assertEqual(delivery.http_method, "PATCH")

    def test_http_method_is_saved_in_uppercase(self):
        delivery = PaymentProviderWebhookDeliveryFactory()
        delivery.http_method = "delete"

        delivery.save()

        delivery.refresh_from_db()
        self.assertEqual(delivery.http_method, "DELETE")

    def test_pending_delivery_can_be_retried(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            attempt_count=0,
            maximum_attempts=5,
            is_active=True,
        )

        self.assertTrue(delivery.can_retry)

    def test_failed_delivery_can_be_retried(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            failed=True,
            attempt_count=1,
            maximum_attempts=5,
        )

        self.assertTrue(delivery.can_retry)

    def test_retrying_delivery_can_be_retried(self):
        delivery = PaymentProviderWebhookDeliveryFactory(retrying=True)

        self.assertTrue(delivery.can_retry)

    def test_inactive_delivery_cannot_be_retried(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            is_active=False,
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            attempt_count=0,
            maximum_attempts=5,
        )

        self.assertFalse(delivery.can_retry)

    def test_delivery_at_maximum_attempts_cannot_be_retried(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.FAILED,
            attempt_count=5,
            maximum_attempts=5,
            is_active=True,
        )

        self.assertFalse(delivery.can_retry)

    def test_terminal_statuses_cannot_be_retried(self):
        for trait in ("delivered", "cancelled", "exhausted"):
            with self.subTest(status=trait):
                delivery = PaymentProviderWebhookDeliveryFactory(**{trait: True})

                self.assertTrue(delivery.is_terminal)
                self.assertFalse(delivery.can_retry)

    def test_non_terminal_statuses_are_not_terminal(self):
        statuses = (
            PaymentProviderWebhookDelivery.Status.PENDING,
            PaymentProviderWebhookDelivery.Status.PROCESSING,
            PaymentProviderWebhookDelivery.Status.FAILED,
            PaymentProviderWebhookDelivery.Status.RETRYING,
        )

        for status in statuses:
            with self.subTest(status=status):
                delivery = PaymentProviderWebhookDeliveryFactory.build(
                    status=status
                )

                self.assertFalse(delivery.is_terminal)

    def test_remaining_attempts_is_calculated(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            attempt_count=2,
            maximum_attempts=5,
        )

        self.assertEqual(delivery.remaining_attempts, 3)

    def test_remaining_attempts_is_zero_when_maximum_is_reached(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            attempt_count=5,
            maximum_attempts=5,
        )

        self.assertEqual(delivery.remaining_attempts, 0)

    def test_remaining_attempts_never_returns_negative_value(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            attempt_count=7,
            maximum_attempts=5,
        )

        self.assertEqual(delivery.remaining_attempts, 0)

    def test_payload_must_be_a_dictionary(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            payload=["not", "an", "object"]
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("payload", context.exception.message_dict)

    def test_request_headers_must_be_a_dictionary(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            request_headers=["invalid"]
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("request_headers", context.exception.message_dict)

    def test_response_headers_must_be_a_dictionary(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            response_headers="invalid"
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("response_headers", context.exception.message_dict)

    def test_metadata_must_be_a_dictionary(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            metadata=["invalid"]
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_payload_can_be_none(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(payload=None)

        delivery.full_clean()

        self.assertIsNone(delivery.payload)

    def test_maximum_attempts_must_be_at_least_one(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            maximum_attempts=0
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_attempt_count_cannot_exceed_maximum_attempts(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            attempt_count=6,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("attempt_count", context.exception.message_dict)

    def test_http_method_must_be_uppercase_during_full_clean(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            http_method="post"
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("http_method", context.exception.message_dict)

    def test_delivered_status_requires_delivered_timestamp(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.DELIVERED,
            delivered_at=None,
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("delivered_at", context.exception.message_dict)

    def test_delivered_status_requires_inactive_delivery(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.DELIVERED,
            delivered_at=timezone.now(),
            is_active=True,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_cancelled_status_requires_cancellation_timestamp(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.CANCELLED,
            cancelled_at=None,
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("cancelled_at", context.exception.message_dict)

    def test_cancelled_status_requires_inactive_delivery(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.CANCELLED,
            cancelled_at=timezone.now(),
            is_active=True,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_exhausted_status_requires_maximum_attempts_to_be_reached(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.EXHAUSTED,
            attempt_count=2,
            maximum_attempts=5,
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_exhausted_status_requires_inactive_delivery(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.EXHAUSTED,
            attempt_count=5,
            maximum_attempts=5,
            is_active=True,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_processing_status_requires_started_timestamp(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.PROCESSING,
            started_at=None,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("started_at", context.exception.message_dict)

    def test_retrying_status_requires_next_attempt_timestamp(self):
        delivery = PaymentProviderWebhookDeliveryFactory.build(
            status=PaymentProviderWebhookDelivery.Status.RETRYING,
            next_attempt_at=None,
        )

        with self.assertRaises(ValidationError) as context:
            delivery.full_clean()

        self.assertIn("next_attempt_at", context.exception.message_dict)

    def test_valid_processing_delivery_can_be_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory(processing=True)

        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.PROCESSING,
        )
        self.assertIsNotNone(delivery.started_at)

    def test_valid_delivered_delivery_can_be_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory(delivered=True)

        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.DELIVERED,
        )
        self.assertIsNotNone(delivery.delivered_at)
        self.assertFalse(delivery.is_active)

    def test_valid_cancelled_delivery_can_be_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory(cancelled=True)

        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.CANCELLED,
        )
        self.assertIsNotNone(delivery.cancelled_at)
        self.assertFalse(delivery.is_active)

    def test_valid_exhausted_delivery_can_be_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory(exhausted=True)

        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.EXHAUSTED,
        )
        self.assertEqual(delivery.attempt_count, delivery.maximum_attempts)
        self.assertFalse(delivery.is_active)

    def test_valid_retrying_delivery_can_be_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory(retrying=True)

        self.assertEqual(
            delivery.status,
            PaymentProviderWebhookDelivery.Status.RETRYING,
        )
        self.assertIsNotNone(delivery.next_attempt_at)

    def test_failed_delivery_can_include_failure_details(self):
        delivery = PaymentProviderWebhookDeliveryFactory(failed=True)

        self.assertIsNotNone(delivery.failed_at)
        self.assertEqual(delivery.last_error_code, "DELIVERY_FAILED")
        self.assertTrue(delivery.last_error_message)

    def test_response_status_code_accepts_valid_http_status(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            response_status_code=202
        )

        self.assertEqual(delivery.response_status_code, 202)

    def test_response_status_code_can_be_null(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            response_status_code=None
        )

        self.assertIsNone(delivery.response_status_code)

    def test_database_rejects_response_status_code_below_100(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookDelivery.objects.filter(
                    pk=delivery.pk
                ).update(response_status_code=99)

    def test_database_rejects_response_status_code_above_599(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookDelivery.objects.filter(
                    pk=delivery.pk
                ).update(response_status_code=600)

    def test_database_rejects_zero_maximum_attempts(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookDelivery.objects.filter(
                    pk=delivery.pk
                ).update(maximum_attempts=0)

    def test_database_rejects_attempt_count_above_maximum(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookDelivery.objects.filter(
                    pk=delivery.pk
                ).update(attempt_count=6)

    def test_database_allows_attempt_count_equal_to_maximum(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            attempt_count=5,
            maximum_attempts=5,
        )

        delivery.refresh_from_db()

        self.assertEqual(delivery.attempt_count, 5)
        self.assertEqual(delivery.maximum_attempts, 5)

    def test_delivery_uses_expected_database_table(self):
        self.assertEqual(
            PaymentProviderWebhookDelivery._meta.db_table,
            "payment_provider_webhook_deliveries",
        )

    def test_delivery_default_ordering_is_newest_first(self):
        older = PaymentProviderWebhookDeliveryFactory()
        newer = PaymentProviderWebhookDeliveryFactory()

        deliveries = list(PaymentProviderWebhookDelivery.objects.all())

        self.assertEqual(deliveries[0], newer)
        self.assertEqual(deliveries[1], older)

    def test_endpoint_relationship_is_available(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNotNone(delivery.endpoint)
        self.assertIn(delivery, delivery.endpoint.deliveries.all())

    def test_event_relationship_is_available(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNotNone(delivery.event)
        self.assertIn(delivery, delivery.event.deliveries.all())

    def test_endpoint_relationship_is_protected_from_deletion(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(Exception) as context:
            delivery.endpoint.delete()

        self.assertIn(
            "ProtectedError",
            type(context.exception).__name__,
        )

    def test_event_relationship_is_protected_from_deletion(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        with self.assertRaises(Exception) as context:
            delivery.event.delete()

        self.assertIn(
            "ProtectedError",
            type(context.exception).__name__,
        )

    def test_scheduled_at_defaults_to_current_time(self):
        before = timezone.now()
        delivery = PaymentProviderWebhookDeliveryFactory()
        after = timezone.now()

        self.assertGreaterEqual(delivery.scheduled_at, before)
        self.assertLessEqual(delivery.scheduled_at, after)

    def test_created_at_and_updated_at_are_populated(self):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNotNone(delivery.created_at)
        self.assertIsNotNone(delivery.updated_at)

    def test_updated_at_changes_when_delivery_is_saved(self):
        delivery = PaymentProviderWebhookDeliveryFactory()
        original_updated_at = delivery.updated_at

        delivery.last_error_message = "Updated delivery information."
        delivery.save()

        delivery.refresh_from_db()

        self.assertGreaterEqual(
            delivery.updated_at,
            original_updated_at,
        )

    def test_optional_timestamps_can_be_set(self):
        timestamp = timezone.now()

        delivery = PaymentProviderWebhookDeliveryFactory(
            response_received_at=timestamp,
            started_at=timestamp,
            failed_at=timestamp,
        )

        self.assertEqual(delivery.response_received_at, timestamp)
        self.assertEqual(delivery.started_at, timestamp)
        self.assertEqual(delivery.failed_at, timestamp)

    def test_next_attempt_can_be_scheduled_in_the_future(self):
        next_attempt = timezone.now() + timedelta(minutes=10)

        delivery = PaymentProviderWebhookDeliveryFactory(
            retrying=True,
            next_attempt_at=next_attempt,
        )

        self.assertEqual(delivery.next_attempt_at, next_attempt)

    def test_delivery_can_store_response_details(self):
        received_at = timezone.now()
        delivery = PaymentProviderWebhookDeliveryFactory(
            delivered=True,
            response_status_code=200,
            response_headers={"Content-Type": "application/json"},
            response_body='{"accepted": true}',
            response_received_at=received_at,
        )

        self.assertEqual(delivery.response_status_code, 200)
        self.assertEqual(
            delivery.response_headers,
            {"Content-Type": "application/json"},
        )
        self.assertEqual(delivery.response_body, '{"accepted": true}')
        self.assertEqual(delivery.response_received_at, received_at)

    def test_delivery_can_store_payload_snapshot_and_hash(self):
        payload = {
            "id": "evt_123",
            "type": "payment.completed",
            "data": {"amount": 2500},
        }

        delivery = PaymentProviderWebhookDeliveryFactory(
            payload=payload,
            payload_hash="a" * 64,
        )

        self.assertEqual(delivery.payload, payload)
        self.assertEqual(delivery.payload_hash, "a" * 64)

    def test_delivery_can_store_metadata(self):
        metadata = {
            "source": "payment",
            "priority": "high",
            "version": 1,
        }

        delivery = PaymentProviderWebhookDeliveryFactory(
            metadata=metadata
        )

        self.assertEqual(delivery.metadata, metadata)

    def test_delivery_can_store_event_identifiers(self):
        delivery = PaymentProviderWebhookDeliveryFactory(
            event_type="payment.completed",
            event_reference="evt_external_123",
        )

        self.assertEqual(delivery.event_type, "payment.completed")
        self.assertEqual(delivery.event_reference, "evt_external_123")