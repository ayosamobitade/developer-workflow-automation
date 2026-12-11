from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone

from core.finance.payment_providers.services.provider_webhooks.payment_provider_webhook_delivery_service import (
    PaymentProviderWebhookDeliveryService as Service,
)


class PaymentProviderWebhookDeliveryServiceTest(SimpleTestCase):
    def setUp(self):
        self.now = timezone.now()
        self.endpoint = SimpleNamespace(id="endpoint-id")
        self.event = SimpleNamespace(id="event-id")

    def make_delivery(
        self,
        *,
        status="PENDING",
        is_active=True,
        attempt_count=0,
        maximum_attempts=5,
        scheduled_at=None,
        next_attempt_at=None,
        metadata=None,
        **overrides,
    ):
        values = {
            "id": "delivery-id",
            "endpoint": self.endpoint,
            "event": self.event,
            "delivery_reference": "delivery-reference",
            "status": status,
            "is_active": is_active,
            "attempt_count": attempt_count,
            "maximum_attempts": maximum_attempts,
            "scheduled_at": scheduled_at or self.now - timedelta(minutes=1),
            "next_attempt_at": next_attempt_at,
            "started_at": None,
            "delivered_at": None,
            "failed_at": None,
            "cancelled_at": None,
            "response_status_code": None,
            "response_headers": {},
            "response_body": "",
            "response_received_at": None,
            "last_error_code": "",
            "last_error_message": "",
            "metadata": metadata or {},
            "payload": {},
            "payload_hash": "",
            "event_type": "",
            "event_reference": "",
            "http_method": "POST",
            "request_headers": {},
        }
        values.update(overrides)

        delivery = SimpleNamespace(**values)
        delivery.is_terminal = status in {
            "DELIVERED",
            "CANCELLED",
            "EXHAUSTED",
        }
        delivery.can_retry = (
            is_active
            and status in {"PENDING", "FAILED", "RETRYING"}
            and attempt_count < maximum_attempts
        )
        delivery.remaining_attempts = max(
            maximum_attempts - attempt_count,
            0,
        )
        return delivery

    def execute_with_delivery(self, delivery, method, *args, **kwargs):
        with (
            patch.object(Service, "_require_delivery", return_value=delivery),
            patch.object(Service, "_save_delivery", side_effect=lambda obj, **_: obj),
        ):
            return method(*args, **kwargs)

    def test_create_delivery_creates_pending_delivery_with_defaults(self):
        model_instance = MagicMock()

        with patch.object(Service, "MODEL") as model:
            model.return_value = model_instance

            result = Service.create_delivery(
                endpoint=self.endpoint,
                event=self.event,
                delivery_reference="delivery-001",
            )

        self.assertIs(result, model_instance)
        model.assert_called_once()
        model_instance.save.assert_called_once()

        kwargs = model.call_args.kwargs
        self.assertEqual(kwargs["endpoint"], self.endpoint)
        self.assertEqual(kwargs["event"], self.event)
        self.assertEqual(kwargs["delivery_reference"], "delivery-001")
        self.assertEqual(kwargs["status"], Service.MODEL.Status.PENDING)
        self.assertEqual(kwargs["payload"], {})
        self.assertEqual(kwargs["request_headers"], {})
        self.assertEqual(kwargs["maximum_attempts"], 5)
        self.assertEqual(kwargs["metadata"], {})
        self.assertTrue(kwargs["is_active"])

    def test_create_delivery_preserves_supplied_snapshots_and_options(self):
        model_instance = MagicMock()
        scheduled_at = self.now + timedelta(hours=1)
        payload = {"amount": 2500, "currency": "NGN"}
        headers = {"Content-Type": "application/json"}
        metadata = {"source": "test"}

        with patch.object(Service, "MODEL") as model:
            model.return_value = model_instance

            Service.create_delivery(
                endpoint=self.endpoint,
                event=self.event,
                delivery_reference="delivery-002",
                payload=payload,
                payload_hash="payload-hash",
                event_type="payment.success",
                event_reference="event-001",
                http_method="post",
                request_headers=headers,
                maximum_attempts=3,
                scheduled_at=scheduled_at,
                metadata=metadata,
            )

        kwargs = model.call_args.kwargs
        self.assertEqual(kwargs["payload"], payload)
        self.assertEqual(kwargs["payload_hash"], "payload-hash")
        self.assertEqual(kwargs["event_type"], "payment.success")
        self.assertEqual(kwargs["event_reference"], "event-001")
        self.assertEqual(kwargs["http_method"], "post")
        self.assertEqual(kwargs["request_headers"], headers)
        self.assertEqual(kwargs["maximum_attempts"], 3)
        self.assertEqual(kwargs["scheduled_at"], scheduled_at)
        self.assertEqual(kwargs["metadata"], metadata)

    def test_create_delivery_rejects_missing_reference(self):
        with self.assertRaises(ValidationError) as context:
            Service.create_delivery(
                endpoint=self.endpoint,
                event=self.event,
                delivery_reference="",
            )

        self.assertIn("delivery_reference", context.exception.message_dict)

    def test_create_delivery_rejects_invalid_json_object_fields(self):
        invalid_values = (
            ("payload", []),
            ("request_headers", "invalid"),
            ("metadata", ["invalid"]),
        )

        for field_name, value in invalid_values:
            with self.subTest(field=field_name):
                kwargs = {
                    "endpoint": self.endpoint,
                    "event": self.event,
                    "delivery_reference": f"delivery-{field_name}",
                    field_name: value,
                }

                with self.assertRaises(ValidationError) as context:
                    Service.create_delivery(**kwargs)

                self.assertIn(field_name, context.exception.message_dict)

    def test_create_delivery_rejects_maximum_attempts_below_one(self):
        with self.assertRaises(ValidationError) as context:
            Service.create_delivery(
                endpoint=self.endpoint,
                event=self.event,
                delivery_reference="delivery-invalid-attempts",
                maximum_attempts=0,
            )

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_start_delivery_moves_due_pending_delivery_to_processing(self):
        delivery = self.make_delivery()

        result = self.execute_with_delivery(
            delivery,
            Service.start_delivery,
            delivery.id,
            at=self.now,
        )

        self.assertIs(result, delivery)
        self.assertEqual(delivery.status, Service.MODEL.Status.PROCESSING)
        self.assertEqual(delivery.started_at, self.now)
        self.assertEqual(delivery.attempt_count, 1)
        self.assertIsNone(delivery.next_attempt_at)
        self.assertIsNone(delivery.failed_at)
        self.assertTrue(delivery.is_active)

    def test_start_delivery_rejects_pending_delivery_not_yet_due(self):
        delivery = self.make_delivery(
            scheduled_at=self.now + timedelta(minutes=5),
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("scheduled_at", context.exception.message_dict)

    def test_start_delivery_allows_early_execution_when_requested(self):
        delivery = self.make_delivery(
            scheduled_at=self.now + timedelta(hours=1),
        )

        result = self.execute_with_delivery(
            delivery,
            Service.start_delivery,
            delivery.id,
            at=self.now,
            allow_early_execution=True,
        )

        self.assertEqual(result.status, Service.MODEL.Status.PROCESSING)
        self.assertEqual(result.attempt_count, 1)

    def test_start_delivery_rejects_inactive_delivery(self):
        delivery = self.make_delivery(is_active=False)

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("is_active", context.exception.message_dict)

    def test_start_delivery_rejects_non_retryable_status(self):
        delivery = self.make_delivery(
            status="PROCESSING",
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_start_delivery_rejects_delivery_without_remaining_attempts(self):
        delivery = self.make_delivery(
            attempt_count=5,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("attempt_count", context.exception.message_dict)

    def test_start_retrying_delivery_requires_due_retry_timestamp(self):
        delivery = self.make_delivery(
            status="RETRYING",
            next_attempt_at=self.now + timedelta(minutes=5),
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("next_attempt_at", context.exception.message_dict)

    def test_start_failed_delivery_requires_retry_timestamp(self):
        delivery = self.make_delivery(status="FAILED")

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.start_delivery,
                delivery.id,
                at=self.now,
            )

        self.assertIn("next_attempt_at", context.exception.message_dict)

    def test_start_retrying_delivery_when_retry_is_due(self):
        delivery = self.make_delivery(
            status="RETRYING",
            next_attempt_at=self.now - timedelta(seconds=1),
            attempt_count=1,
        )

        result = self.execute_with_delivery(
            delivery,
            Service.start_delivery,
            delivery.id,
            at=self.now,
        )

        self.assertEqual(result.status, Service.MODEL.Status.PROCESSING)
        self.assertEqual(result.attempt_count, 2)
        self.assertIsNone(result.next_attempt_at)

    def test_mark_delivered_records_successful_response(self):
        delivery = self.make_delivery(status="PROCESSING", attempt_count=1)
        response_received_at = self.now - timedelta(seconds=1)

        result = self.execute_with_delivery(
            delivery,
            Service.mark_delivered,
            delivery.id,
            response_status_code=200,
            response_headers={"Content-Type": "application/json"},
            response_body='{"success": true}',
            response_received_at=response_received_at,
            at=self.now,
        )

        self.assertEqual(result.status, Service.MODEL.Status.DELIVERED)
        self.assertEqual(result.delivered_at, self.now)
        self.assertEqual(result.response_status_code, 200)
        self.assertEqual(
            result.response_headers,
            {"Content-Type": "application/json"},
        )
        self.assertEqual(result.response_body, '{"success": true}')
        self.assertEqual(result.response_received_at, response_received_at)
        self.assertIsNone(result.next_attempt_at)
        self.assertIsNone(result.failed_at)
        self.assertEqual(result.last_error_code, "")
        self.assertEqual(result.last_error_message, "")
        self.assertFalse(result.is_active)

    def test_mark_delivered_uses_completion_time_for_response_timestamp(self):
        delivery = self.make_delivery(status="PROCESSING", attempt_count=1)

        result = self.execute_with_delivery(
            delivery,
            Service.mark_delivered,
            delivery.id,
            at=self.now,
        )

        self.assertEqual(result.delivered_at, self.now)
        self.assertEqual(result.response_received_at, self.now)
        self.assertEqual(result.response_headers, {})
        self.assertEqual(result.response_body, "")

    def test_mark_delivered_rejects_non_processing_delivery(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.mark_delivered,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_mark_delivered_rejects_invalid_response_status_code(self):
        invalid_codes = (99, 600, "200", True, 200.5)

        for status_code in invalid_codes:
            with self.subTest(status_code=status_code):
                delivery = self.make_delivery(status="PROCESSING")

                with self.assertRaises(ValidationError) as context:
                    self.execute_with_delivery(
                        delivery,
                        Service.mark_delivered,
                        delivery.id,
                        response_status_code=status_code,
                    )

                self.assertIn(
                    "response_status_code",
                    context.exception.message_dict,
                )

    def test_mark_delivered_rejects_non_object_response_headers(self):
        delivery = self.make_delivery(status="PROCESSING")

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.mark_delivered,
                delivery.id,
                response_headers=["invalid"],
            )

        self.assertIn("response_headers", context.exception.message_dict)

    def test_mark_failed_without_retry_time_sets_failed_status(self):
        delivery = self.make_delivery(status="PROCESSING", attempt_count=1)

        result = self.execute_with_delivery(
            delivery,
            Service.mark_failed,
            delivery.id,
            error_code="HTTP_500",
            error_message="Provider server error",
            response_status_code=500,
            response_headers={"Retry-After": "30"},
            response_body="Internal Server Error",
            at=self.now,
        )

        self.assertEqual(result.status, Service.MODEL.Status.FAILED)
        self.assertEqual(result.failed_at, self.now)
        self.assertEqual(result.last_error_code, "HTTP_500")
        self.assertEqual(result.last_error_message, "Provider server error")
        self.assertEqual(result.response_status_code, 500)
        self.assertEqual(result.response_body, "Internal Server Error")
        self.assertIsNone(result.next_attempt_at)
        self.assertTrue(result.is_active)

    def test_mark_failed_with_future_retry_time_sets_retrying_status(self):
        delivery = self.make_delivery(status="PROCESSING", attempt_count=1)
        retry_at = self.now + timedelta(minutes=10)

        result = self.execute_with_delivery(
            delivery,
            Service.mark_failed,
            delivery.id,
            retry_at=retry_at,
            at=self.now,
        )

        self.assertEqual(result.status, Service.MODEL.Status.RETRYING)
        self.assertEqual(result.next_attempt_at, retry_at)
        self.assertTrue(result.is_active)

    def test_mark_failed_exhausts_delivery_when_attempt_limit_reached(self):
        delivery = self.make_delivery(
            status="PROCESSING",
            attempt_count=5,
            maximum_attempts=5,
        )

        result = self.execute_with_delivery(
            delivery,
            Service.mark_failed,
            delivery.id,
            retry_at=self.now + timedelta(minutes=5),
            error_code="MAX_ATTEMPTS",
            at=self.now,
        )

        self.assertEqual(result.status, Service.MODEL.Status.EXHAUSTED)
        self.assertIsNone(result.next_attempt_at)
        self.assertFalse(result.is_active)

    def test_mark_failed_rejects_retry_time_not_later_than_failure(self):
        delivery = self.make_delivery(status="PROCESSING", attempt_count=1)

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.mark_failed,
                delivery.id,
                retry_at=self.now,
                at=self.now,
            )

        self.assertIn("retry_at", context.exception.message_dict)

    def test_mark_failed_rejects_non_processing_delivery(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.mark_failed,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_schedule_retry_sets_retry_state_and_error_details(self):
        delivery = self.make_delivery()
        retry_at = self.now + timedelta(minutes=5)

        result = self.execute_with_delivery(
            delivery,
            Service.schedule_retry,
            delivery.id,
            retry_at=retry_at,
            error_code="TEMPORARY_ERROR",
            error_message="Temporary provider failure",
        )

        self.assertEqual(result.status, Service.MODEL.Status.RETRYING)
        self.assertEqual(result.next_attempt_at, retry_at)
        self.assertEqual(result.last_error_code, "TEMPORARY_ERROR")
        self.assertEqual(result.last_error_message, "Temporary provider failure")
        self.assertEqual(result.attempt_count, 0)

    def test_schedule_retry_requires_timestamp(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.schedule_retry,
                delivery.id,
                retry_at=None,
            )

        self.assertIn("retry_at", context.exception.message_dict)

    def test_schedule_retry_rejects_inactive_delivery(self):
        delivery = self.make_delivery(is_active=False)

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.schedule_retry,
                delivery.id,
                retry_at=self.now + timedelta(minutes=5),
            )

        self.assertIn("is_active", context.exception.message_dict)

    def test_schedule_retry_rejects_non_retryable_status(self):
        delivery = self.make_delivery(status="PROCESSING")

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.schedule_retry,
                delivery.id,
                retry_at=self.now + timedelta(minutes=5),
            )

        self.assertIn("status", context.exception.message_dict)

    def test_schedule_retry_rejects_exhausted_attempt_count(self):
        delivery = self.make_delivery(
            attempt_count=5,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.schedule_retry,
                delivery.id,
                retry_at=self.now + timedelta(minutes=5),
            )

        self.assertIn("attempt_count", context.exception.message_dict)

    def test_cancel_delivery_sets_terminal_state_and_reason(self):
        delivery = self.make_delivery()

        result = self.execute_with_delivery(
            delivery,
            Service.cancel_delivery,
            delivery.id,
            at=self.now,
            reason="Endpoint disabled by administrator",
        )

        self.assertEqual(result.status, Service.MODEL.Status.CANCELLED)
        self.assertEqual(result.cancelled_at, self.now)
        self.assertIsNone(result.next_attempt_at)
        self.assertEqual(
            result.last_error_message,
            "Endpoint disabled by administrator",
        )
        self.assertFalse(result.is_active)

    def test_cancel_delivery_preserves_existing_error_when_reason_is_empty(self):
        delivery = self.make_delivery(
            last_error_message="Previous failure",
        )

        result = self.execute_with_delivery(
            delivery,
            Service.cancel_delivery,
            delivery.id,
            reason="",
        )

        self.assertEqual(result.last_error_message, "Previous failure")

    def test_cancel_delivery_rejects_terminal_delivery(self):
        for status in ("DELIVERED", "CANCELLED", "EXHAUSTED"):
            with self.subTest(status=status):
                delivery = self.make_delivery(
                    status=status,
                    is_active=False,
                    attempt_count=5 if status == "EXHAUSTED" else 1,
                )

                with self.assertRaises(ValidationError) as context:
                    self.execute_with_delivery(
                        delivery,
                        Service.cancel_delivery,
                        delivery.id,
                    )

                self.assertIn("status", context.exception.message_dict)

    def test_exhaust_delivery_sets_terminal_state(self):
        delivery = self.make_delivery(
            attempt_count=5,
            maximum_attempts=5,
        )

        result = self.execute_with_delivery(
            delivery,
            Service.exhaust_delivery,
            delivery.id,
            at=self.now,
            error_code="ATTEMPTS_EXHAUSTED",
            error_message="All attempts failed",
        )

        self.assertEqual(result.status, Service.MODEL.Status.EXHAUSTED)
        self.assertEqual(result.failed_at, self.now)
        self.assertIsNone(result.next_attempt_at)
        self.assertFalse(result.is_active)
        self.assertEqual(result.last_error_code, "ATTEMPTS_EXHAUSTED")
        self.assertEqual(result.last_error_message, "All attempts failed")

    def test_exhaust_delivery_rejects_delivery_with_attempts_remaining(self):
        delivery = self.make_delivery(
            attempt_count=2,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.exhaust_delivery,
                delivery.id,
            )

        self.assertIn("attempt_count", context.exception.message_dict)

    def test_exhaust_delivery_rejects_terminal_delivery(self):
        delivery = self.make_delivery(
            status="CANCELLED",
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.exhaust_delivery,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_update_response_updates_only_supplied_fields(self):
        delivery = self.make_delivery()

        result = self.execute_with_delivery(
            delivery,
            Service.update_response,
            delivery.id,
            response_status_code=202,
            response_headers={"X-Request-ID": "request-001"},
            response_body="Accepted",
        )

        self.assertEqual(result.response_status_code, 202)
        self.assertEqual(
            result.response_headers,
            {"X-Request-ID": "request-001"},
        )
        self.assertEqual(result.response_body, "Accepted")
        self.assertEqual(result.status, Service.MODEL.Status.PENDING)

    def test_update_response_returns_delivery_without_saving_when_no_fields_given(self):
        delivery = self.make_delivery()

        with (
            patch.object(Service, "_require_delivery", return_value=delivery),
            patch.object(Service, "_save_delivery") as save_delivery,
        ):
            result = Service.update_response(delivery.id)

        self.assertIs(result, delivery)
        save_delivery.assert_not_called()

    def test_update_response_rejects_terminal_delivery(self):
        delivery = self.make_delivery(
            status="DELIVERED",
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_response,
                delivery.id,
                response_body="Modified",
            )

        self.assertIn("status", context.exception.message_dict)

    def test_update_response_rejects_invalid_status_code(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_response,
                delivery.id,
                response_status_code=700,
            )

        self.assertIn("response_status_code", context.exception.message_dict)

    def test_update_response_rejects_non_object_headers(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_response,
                delivery.id,
                response_headers="invalid",
            )

        self.assertIn("response_headers", context.exception.message_dict)

    def test_update_delivery_metadata_merges_existing_values(self):
        delivery = self.make_delivery(
            metadata={"source": "webhook", "version": 1},
        )

        result = self.execute_with_delivery(
            delivery,
            Service.update_delivery_metadata,
            delivery.id,
            metadata={"version": 2, "environment": "test"},
        )

        self.assertEqual(
            result.metadata,
            {
                "source": "webhook",
                "version": 2,
                "environment": "test",
            },
        )

    def test_update_delivery_metadata_replaces_existing_values(self):
        delivery = self.make_delivery(
            metadata={"source": "webhook", "version": 1},
        )

        result = self.execute_with_delivery(
            delivery,
            Service.update_delivery_metadata,
            delivery.id,
            metadata={"environment": "production"},
            merge=False,
        )

        self.assertEqual(result.metadata, {"environment": "production"})

    def test_update_delivery_metadata_does_not_mutate_original_metadata_object(self):
        original_metadata = {"source": "webhook"}
        delivery = self.make_delivery(metadata=original_metadata)

        self.execute_with_delivery(
            delivery,
            Service.update_delivery_metadata,
            delivery.id,
            metadata={"version": 2},
        )

        self.assertEqual(original_metadata, {"source": "webhook"})
        self.assertIsNot(delivery.metadata, original_metadata)

    def test_update_delivery_metadata_rejects_none(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_delivery_metadata,
                delivery.id,
                metadata=None,
            )

        self.assertIn("metadata", context.exception.message_dict)

    def test_update_delivery_metadata_rejects_non_object(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_delivery_metadata,
                delivery.id,
                metadata=["invalid"],
            )

        self.assertIn("metadata", context.exception.message_dict)

    def test_update_delivery_schedule_changes_pending_schedule(self):
        delivery = self.make_delivery()
        scheduled_at = self.now + timedelta(hours=2)

        result = self.execute_with_delivery(
            delivery,
            Service.update_delivery_schedule,
            delivery.id,
            scheduled_at=scheduled_at,
        )

        self.assertEqual(result.scheduled_at, scheduled_at)

    def test_update_delivery_schedule_requires_timestamp(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_delivery_schedule,
                delivery.id,
                scheduled_at=None,
            )

        self.assertIn("scheduled_at", context.exception.message_dict)

    def test_update_delivery_schedule_rejects_non_pending_delivery(self):
        delivery = self.make_delivery(status="PROCESSING")

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.update_delivery_schedule,
                delivery.id,
                scheduled_at=self.now,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_reactivate_failed_delivery_preserves_attempt_count(self):
        delivery = self.make_delivery(
            status="FAILED",
            attempt_count=2,
            failed_at=self.now - timedelta(minutes=5),
            started_at=self.now - timedelta(minutes=6),
            next_attempt_at=None,
        )
        scheduled_at = self.now + timedelta(minutes=1)

        result = self.execute_with_delivery(
            delivery,
            Service.reactivate_delivery,
            delivery.id,
            scheduled_at=scheduled_at,
        )

        self.assertEqual(result.status, Service.MODEL.Status.PENDING)
        self.assertTrue(result.is_active)
        self.assertEqual(result.attempt_count, 2)
        self.assertEqual(result.scheduled_at, scheduled_at)
        self.assertIsNone(result.next_attempt_at)
        self.assertIsNone(result.started_at)
        self.assertIsNone(result.delivered_at)
        self.assertIsNone(result.cancelled_at)
        self.assertIsNone(result.failed_at)

    def test_reactivate_cancelled_delivery_can_reset_attempt_count(self):
        delivery = self.make_delivery(
            status="CANCELLED",
            is_active=False,
            attempt_count=5,
            maximum_attempts=5,
            cancelled_at=self.now - timedelta(minutes=5),
        )

        result = self.execute_with_delivery(
            delivery,
            Service.reactivate_delivery,
            delivery.id,
            reset_attempt_count=True,
        )

        self.assertEqual(result.status, Service.MODEL.Status.PENDING)
        self.assertEqual(result.attempt_count, 0)
        self.assertTrue(result.is_active)

    def test_reactivate_delivery_rejects_exhausted_delivery(self):
        delivery = self.make_delivery(
            status="EXHAUSTED",
            is_active=False,
            attempt_count=5,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.reactivate_delivery,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_reactivate_delivery_rejects_delivered_delivery(self):
        delivery = self.make_delivery(
            status="DELIVERED",
            is_active=False,
            delivered_at=self.now,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.reactivate_delivery,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_reactivate_delivery_rejects_pending_delivery(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.reactivate_delivery,
                delivery.id,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_reactivate_delivery_rejects_attempt_limit_without_reset(self):
        delivery = self.make_delivery(
            status="FAILED",
            attempt_count=5,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.reactivate_delivery,
                delivery.id,
            )

        self.assertIn("attempt_count", context.exception.message_dict)

    def test_increase_maximum_attempts_updates_limit(self):
        delivery = self.make_delivery(
            attempt_count=2,
            maximum_attempts=5,
        )

        result = self.execute_with_delivery(
            delivery,
            Service.increase_maximum_attempts,
            delivery.id,
            maximum_attempts=8,
        )

        self.assertEqual(result.maximum_attempts, 8)

    def test_increase_maximum_attempts_rejects_zero(self):
        delivery = self.make_delivery()

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.increase_maximum_attempts,
                delivery.id,
                maximum_attempts=0,
            )

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_increase_maximum_attempts_rejects_limit_not_above_attempt_count(self):
        delivery = self.make_delivery(
            attempt_count=3,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.increase_maximum_attempts,
                delivery.id,
                maximum_attempts=3,
            )

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_increase_maximum_attempts_rejects_reduction(self):
        delivery = self.make_delivery(
            attempt_count=2,
            maximum_attempts=5,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.increase_maximum_attempts,
                delivery.id,
                maximum_attempts=4,
            )

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_increase_maximum_attempts_rejects_terminal_delivery(self):
        delivery = self.make_delivery(
            status="DELIVERED",
            is_active=False,
        )

        with self.assertRaises(ValidationError) as context:
            self.execute_with_delivery(
                delivery,
                Service.increase_maximum_attempts,
                delivery.id,
                maximum_attempts=8,
            )

        self.assertIn("status", context.exception.message_dict)

    def test_require_delivery_raises_does_not_exist_for_missing_delivery(self):
        with patch.object(Service, "_get_locked_delivery", return_value=None):
            with self.assertRaises(Service.MODEL.DoesNotExist):
                Service._require_delivery("missing-id")

    def test_get_locked_delivery_uses_select_for_update(self):
        queryset = MagicMock()
        queryset.filter.return_value.first.return_value = "delivery"

        manager = MagicMock()
        manager.select_for_update.return_value = queryset

        with patch.object(Service, "MODEL") as model:
            model.objects = manager
            result = Service._get_locked_delivery("delivery-id")

        self.assertEqual(result, "delivery")
        manager.select_for_update.assert_called_once_with()
        queryset.filter.assert_called_once_with(pk="delivery-id")

    def test_validate_response_status_code_accepts_valid_values(self):
        for status_code in (100, 200, 201, 204, 400, 404, 500, 599):
            with self.subTest(status_code=status_code):
                Service._validate_response_status_code(status_code)

    def test_validate_response_status_code_accepts_none(self):
        Service._validate_response_status_code(None)

    def test_validate_response_status_code_rejects_invalid_values(self):
        for status_code in (99, 600, "200", True, False, 200.5):
            with self.subTest(status_code=status_code):
                with self.assertRaises(ValidationError):
                    Service._validate_response_status_code(status_code)

    def test_validate_json_object_accepts_dictionary_and_none(self):
        Service._validate_json_object({}, "payload")
        Service._validate_json_object({"key": "value"}, "payload")
        Service._validate_json_object(None, "payload")

    def test_validate_json_object_rejects_non_dictionary(self):
        with self.assertRaises(ValidationError) as context:
            Service._validate_json_object([], "request_headers")

        self.assertIn("request_headers", context.exception.message_dict)

    def test_save_delivery_adds_updated_at_to_update_fields(self):
        delivery = MagicMock()

        with patch.object(Service.MODEL, "save", autospec=True) as model_save:
            Service._save_delivery(
                delivery,
                update_fields={"status", "attempt_count"},
            )

        model_save.assert_called_once()
        self.assertEqual(
            model_save.call_args.kwargs["update_fields"],
            {"status", "attempt_count", "updated_at"},
        )

    def test_save_delivery_preserves_none_update_fields(self):
        delivery = MagicMock()

        with patch.object(Service.MODEL, "save", autospec=True) as model_save:
            result = Service._save_delivery(delivery)

        self.assertIs(result, delivery)
        model_save.assert_called_once_with(delivery, update_fields=None)

    def test_read_methods_delegate_to_their_selectors(self):
        cases = (
            ("get_delivery", "get_delivery_by_id", ("delivery-id",), {"optimize": False}),
            (
                "get_delivery_by_reference",
                "get_delivery_by_reference",
                ("reference",),
                {"optimize": False},
            ),
            ("get_deliveries", "get_deliveries", (), {"status": "PENDING"}),
            (
                "get_deliveries_for_endpoint",
                "get_deliveries_for_endpoint",
                ("endpoint-id",),
                {"optimize": False},
            ),
            (
                "get_deliveries_for_event",
                "get_deliveries_for_event",
                ("event-id",),
                {"optimize": False},
            ),
            (
                "get_deliveries_by_status",
                "get_deliveries_by_status",
                ("FAILED",),
                {"optimize": False},
            ),
            ("get_pending_deliveries", "get_pending_deliveries", (), {"optimize": False}),
            (
                "get_processing_deliveries",
                "get_processing_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_retrying_deliveries",
                "get_retrying_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_failed_deliveries",
                "get_failed_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_delivered_deliveries",
                "get_delivered_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_terminal_deliveries",
                "get_terminal_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_retryable_deliveries",
                "get_retryable_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_due_deliveries",
                "get_due_deliveries",
                (),
                {
                    "at": self.now,
                    "endpoint_id": "endpoint-id",
                    "optimize": False,
                },
            ),
            (
                "get_overdue_deliveries",
                "get_overdue_deliveries",
                (),
                {"at": self.now, "optimize": False},
            ),
            (
                "get_exhausted_deliveries",
                "get_exhausted_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_cancelled_deliveries",
                "get_cancelled_deliveries",
                (),
                {"optimize": False},
            ),
            (
                "get_deliveries_with_attempts",
                "get_deliveries_with_attempts",
                (),
                {
                    "endpoint_id": "endpoint-id",
                    "status": "FAILED",
                    "optimize": False,
                },
            ),
            (
                "get_delivery_with_attempts",
                "get_delivery_with_attempts",
                ("delivery-id",),
                {},
            ),
            (
                "get_deliveries_with_attempt_counts",
                "get_deliveries_with_attempt_counts",
                (),
                {"optimize": False},
            ),
            (
                "search_deliveries",
                "search_deliveries",
                ("payment.success",),
                {"optimize": False},
            ),
            (
                "get_deliveries_with_errors",
                "get_deliveries_with_errors",
                (),
                {"optimize": False},
            ),
            (
                "get_recent_deliveries",
                "get_recent_deliveries",
                (),
                {
                    "limit": 10,
                    "endpoint_id": "endpoint-id",
                    "optimize": False,
                },
            ),
            (
                "get_delivery_queryset",
                "get_delivery_queryset",
                (),
                {"optimize": False},
            ),
        )

        module = (
            "core.finance.payment_providers.services.provider_webhooks."
            "payment_provider_webhook_delivery_service"
        )

        for service_method, selector_name, args, kwargs in cases:
            with self.subTest(method=service_method):
                expected = object()

                with patch(
                    f"{module}.{selector_name}",
                    return_value=expected,
                ) as selector:
                    result = getattr(Service, service_method)(
                        *args,
                        **kwargs,
                    )

                self.assertIs(result, expected)
                selector.assert_called_once_with(*args, **kwargs)

    def test_get_delivery_uses_optimized_lookup_by_default(self):
        expected = object()

        with patch(
            "core.finance.payment_providers.services.provider_webhooks."
            "payment_provider_webhook_delivery_service.get_delivery_by_id",
            return_value=expected,
        ) as selector:
            result = Service.get_delivery("delivery-id")

        self.assertIs(result, expected)
        selector.assert_called_once_with("delivery-id", optimize=True)

    def test_get_delivery_by_reference_uses_optimized_lookup_by_default(self):
        expected = object()

        with patch(
            "core.finance.payment_providers.services.provider_webhooks."
            "payment_provider_webhook_delivery_service.get_delivery_by_reference",
            return_value=expected,
        ) as selector:
            result = Service.get_delivery_by_reference("reference")

        self.assertIs(result, expected)
        selector.assert_called_once_with("reference", optimize=True)

    def test_get_due_deliveries_uses_default_arguments(self):
        expected = object()

        with patch(
            "core.finance.payment_providers.services.provider_webhooks."
            "payment_provider_webhook_delivery_service.get_due_deliveries",
            return_value=expected,
        ) as selector:
            result = Service.get_due_deliveries()

        self.assertIs(result, expected)
        selector.assert_called_once_with(
            at=None,
            endpoint_id=None,
            optimize=True,
        )

    def test_get_recent_deliveries_uses_default_arguments(self):
        expected = object()

        with patch(
            "core.finance.payment_providers.services.provider_webhooks."
            "payment_provider_webhook_delivery_service.get_recent_deliveries",
            return_value=expected,
        ) as selector:
            result = Service.get_recent_deliveries()

        self.assertIs(result, expected)
        selector.assert_called_once_with(
            limit=100,
            endpoint_id=None,
            optimize=True,
        )