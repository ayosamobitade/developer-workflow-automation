from datetime import timedelta

import factory
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
    PaymentProviderWebhookAttempt,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_attempt_factory import (
    PaymentProviderWebhookAttemptFactory,
)


class PaymentProviderWebhookAttemptFactoryTests(TestCase):
    def test_factory_creates_valid_pending_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        self.assertIsInstance(attempt, PaymentProviderWebhookAttempt)
        self.assertIsNotNone(attempt.pk)
        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.PENDING)
        self.assertEqual(attempt.http_method, "POST")
        self.assertEqual(attempt.timeout_seconds, 30)
        self.assertEqual(attempt.attempt_number, 1)
        self.assertIsNone(attempt.completed_at)
        self.assertIsNone(attempt.response_status_code)

    def test_factory_creates_valid_succeeded_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(succeeded=True)

        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.SUCCEEDED)
        self.assertEqual(attempt.response_status_code, 200)
        self.assertIsNotNone(attempt.completed_at)
        self.assertTrue(attempt.succeeded)
        self.assertTrue(attempt.is_terminal)

    def test_factory_creates_valid_failed_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(failed=True)

        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.FAILED)
        self.assertIsNotNone(attempt.completed_at)
        self.assertTrue(attempt.failed)
        self.assertTrue(attempt.is_terminal)

    def test_factory_creates_valid_retryable_failed_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(
            retryable_failed=True
        )

        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.FAILED)
        self.assertTrue(attempt.is_retryable)
        self.assertIsNotNone(attempt.retry_scheduled_at)

    def test_factory_creates_valid_timed_out_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(timed_out=True)

        self.assertEqual(
            attempt.status,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
        )
        self.assertTrue(attempt.failed)
        self.assertTrue(attempt.is_terminal)

    def test_factory_creates_valid_aborted_attempt(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(aborted=True)

        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.ABORTED)
        self.assertTrue(attempt.is_terminal)


class PaymentProviderWebhookAttemptModelTests(TestCase):
    def setUp(self):
        self.started_at = timezone.now()
        self.attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at
        )

    def test_default_values(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        self.assertEqual(attempt.status, PaymentProviderWebhookAttempt.Status.PENDING)
        self.assertEqual(attempt.http_method, "POST")
        self.assertEqual(attempt.timeout_seconds, 30)
        self.assertEqual(attempt.request_headers, {})
        self.assertEqual(attempt.response_headers, {})
        self.assertEqual(attempt.error_details, {})
        self.assertEqual(attempt.metadata, {})
        self.assertFalse(attempt.is_retryable)
        self.assertEqual(attempt.request_body, "")
        self.assertEqual(attempt.response_body, "")
        self.assertEqual(attempt.error_code, "")
        self.assertEqual(attempt.error_message, "")
        self.assertIsNone(attempt.completed_at)
        self.assertIsNone(attempt.duration_ms)
        self.assertIsNone(attempt.retry_scheduled_at)

    def test_uuid_primary_key_is_generated(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        self.assertIsNotNone(attempt.pk)
        self.assertEqual(attempt.pk.version, 4)

    def test_string_representation(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(
            attempt_number=3
        )

        self.assertEqual(
            str(attempt),
            (
                f"{attempt.delivery.delivery_reference} "
                f"attempt #3 ({attempt.status})"
            ),
        )

    def test_http_method_is_uppercased_on_save(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            http_method="patch"
        )

        attempt.save()

        self.assertEqual(attempt.http_method, "PATCH")

    def test_http_method_is_uppercased_for_mixed_case_input(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            http_method="pOsT"
        )

        attempt.save()

        self.assertEqual(attempt.http_method, "POST")

    def test_json_fields_accept_dictionaries(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            request_headers={"Content-Type": "application/json"},
            response_headers={"Content-Type": "application/json"},
            error_details={"provider": "example"},
            metadata={"source": "test"},
        )

        attempt.full_clean()

        self.assertEqual(
            attempt.request_headers,
            {"Content-Type": "application/json"},
        )
        self.assertEqual(
            attempt.response_headers,
            {"Content-Type": "application/json"},
        )

    def test_json_object_fields_reject_non_dictionaries(self):
        invalid_values = {
            "request_headers": ["Authorization"],
            "response_headers": "invalid",
            "error_details": ["error"],
            "metadata": "invalid",
        }

        for field_name, value in invalid_values.items():
            with self.subTest(field=field_name):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    **{field_name: value}
                )

                with self.assertRaises(ValidationError) as context:
                    attempt.full_clean()

                self.assertIn(field_name, context.exception.message_dict)

    def test_attempt_number_must_be_at_least_one(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            attempt_number=0
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("attempt_number", context.exception.message_dict)

    def test_timeout_must_be_at_least_one(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            timeout_seconds=0
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("timeout_seconds", context.exception.message_dict)

    def test_response_status_code_must_be_between_100_and_599(self):
        for status_code in (99, 600):
            with self.subTest(status_code=status_code):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    response_status_code=status_code
                )

                with self.assertRaises(ValidationError) as context:
                    attempt.full_clean()

                self.assertIn(
                    "response_status_code",
                    context.exception.message_dict,
                )

    def test_response_status_code_accepts_boundary_values(self):
        for status_code in (100, 599):
            with self.subTest(status_code=status_code):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    response_status_code=status_code
                )

                attempt.full_clean()

    def test_terminal_statuses_require_completion_timestamp(self):
        terminal_statuses = (
            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            PaymentProviderWebhookAttempt.Status.FAILED,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            PaymentProviderWebhookAttempt.Status.ABORTED,
        )

        for status in terminal_statuses:
            with self.subTest(status=status):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=status,
                    completed_at=None,
                    response_status_code=200,
                )

                with self.assertRaises(ValidationError) as context:
                    attempt.full_clean()

                self.assertIn("completed_at", context.exception.message_dict)

    def test_successful_attempt_requires_response_status_code(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            completed_at=self.started_at + timedelta(seconds=1),
            response_status_code=None,
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("response_status_code", context.exception.message_dict)

    def test_successful_attempt_requires_two_hundred_response(self):
        for status_code in (100, 199, 300, 404, 500):
            with self.subTest(status_code=status_code):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
                    completed_at=self.started_at + timedelta(seconds=1),
                    response_status_code=status_code,
                )

                with self.assertRaises(ValidationError) as context:
                    attempt.full_clean()

                self.assertIn(
                    "response_status_code",
                    context.exception.message_dict,
                )

    def test_successful_attempt_accepts_two_hundred_response_codes(self):
        for status_code in (200, 201, 204, 299):
            with self.subTest(status_code=status_code):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
                    completed_at=self.started_at + timedelta(seconds=1),
                    response_status_code=status_code,
                )

                attempt.full_clean()

    def test_processing_attempt_cannot_have_completion_timestamp(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.PROCESSING,
            completed_at=self.started_at + timedelta(seconds=1),
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("completed_at", context.exception.message_dict)

    def test_completion_cannot_precede_start(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at,
            completed_at=self.started_at - timedelta(seconds=1),
            status=PaymentProviderWebhookAttempt.Status.FAILED,
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("completed_at", context.exception.message_dict)

    def test_retry_schedule_requires_failed_or_timed_out_status(self):
        invalid_statuses = (
            PaymentProviderWebhookAttempt.Status.PENDING,
            PaymentProviderWebhookAttempt.Status.PROCESSING,
            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            PaymentProviderWebhookAttempt.Status.ABORTED,
        )

        for status in invalid_statuses:
            with self.subTest(status=status):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=status,
                    completed_at=(
                        self.started_at + timedelta(seconds=1)
                        if status
                        in {
                            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
                            PaymentProviderWebhookAttempt.Status.ABORTED,
                        }
                        else None
                    ),
                    response_status_code=(
                        200
                        if status
                        == PaymentProviderWebhookAttempt.Status.SUCCEEDED
                        else None
                    ),
                    is_retryable=True,
                    retry_scheduled_at=self.started_at + timedelta(minutes=1),
                )

                with self.assertRaises(ValidationError) as context:
                    attempt.full_clean()

                self.assertIn(
                    "retry_scheduled_at",
                    context.exception.message_dict,
                )

    def test_scheduled_retry_requires_retryable_flag(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.started_at + timedelta(seconds=1),
            is_retryable=False,
            retry_scheduled_at=self.started_at + timedelta(minutes=1),
        )

        with self.assertRaises(ValidationError) as context:
            attempt.full_clean()

        self.assertIn("is_retryable", context.exception.message_dict)

    def test_failed_attempt_can_have_retry_schedule(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.started_at + timedelta(seconds=1),
            is_retryable=True,
            retry_scheduled_at=self.started_at + timedelta(minutes=1),
        )

        attempt.full_clean()

    def test_timed_out_attempt_can_have_retry_schedule(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            completed_at=self.started_at + timedelta(seconds=30),
            is_retryable=True,
            retry_scheduled_at=self.started_at + timedelta(minutes=1),
        )

        attempt.full_clean()

    def test_is_terminal_for_each_status(self):
        terminal_statuses = {
            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            PaymentProviderWebhookAttempt.Status.FAILED,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            PaymentProviderWebhookAttempt.Status.ABORTED,
        }

        for status, _label in PaymentProviderWebhookAttempt.Status.choices:
            with self.subTest(status=status):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=status
                )

                self.assertEqual(
                    attempt.is_terminal,
                    status in terminal_statuses,
                )

    def test_succeeded_property(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED
        )

        self.assertTrue(attempt.succeeded)

        attempt.status = PaymentProviderWebhookAttempt.Status.FAILED

        self.assertFalse(attempt.succeeded)

    def test_failed_property_for_failed_and_timed_out_statuses(self):
        for status in (
            PaymentProviderWebhookAttempt.Status.FAILED,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
        ):
            with self.subTest(status=status):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=status
                )

                self.assertTrue(attempt.failed)

    def test_failed_property_is_false_for_other_statuses(self):
        for status in (
            PaymentProviderWebhookAttempt.Status.PENDING,
            PaymentProviderWebhookAttempt.Status.PROCESSING,
            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            PaymentProviderWebhookAttempt.Status.ABORTED,
        ):
            with self.subTest(status=status):
                attempt = PaymentProviderWebhookAttemptFactory.build(
                    status=status
                )

                self.assertFalse(attempt.failed)

    def test_elapsed_ms_prefers_explicit_duration(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at,
            completed_at=self.started_at + timedelta(seconds=10),
            duration_ms=1250,
        )

        self.assertEqual(attempt.elapsed_ms, 1250)

    def test_elapsed_ms_uses_completed_timestamp(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at,
            completed_at=self.started_at + timedelta(seconds=2, milliseconds=500),
            duration_ms=None,
        )

        self.assertEqual(attempt.elapsed_ms, 2500)

    def test_elapsed_ms_uses_current_time_for_in_progress_attempt(self):
        start = timezone.now() - timedelta(seconds=2)

        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=start,
            completed_at=None,
            duration_ms=None,
        )

        self.assertGreaterEqual(attempt.elapsed_ms, 2000)

    def test_elapsed_ms_is_clamped_to_zero_for_negative_elapsed_time(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at,
            completed_at=self.started_at - timedelta(seconds=1),
            duration_ms=None,
        )

        self.assertEqual(attempt.elapsed_ms, 0)

    def test_elapsed_ms_returns_none_without_start_timestamp(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=None,
            completed_at=None,
            duration_ms=None,
        )

        self.assertIsNone(attempt.elapsed_ms)

    def test_elapsed_ms_returns_zero_for_zero_duration(self):
        attempt = PaymentProviderWebhookAttemptFactory.build(
            started_at=self.started_at,
            completed_at=self.started_at,
            duration_ms=None,
        )

        self.assertEqual(attempt.elapsed_ms, 0)

    def test_reverse_delivery_relation(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        self.assertIn(attempt, attempt.delivery.attempts.all())

    def test_attempt_numbers_are_unique_within_delivery(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(
            attempt_number=1
        )

        duplicate = PaymentProviderWebhookAttemptFactory.build(
            delivery=attempt.delivery,
            attempt_number=1,
        )

        with self.assertRaises(ValidationError):
            duplicate.save()

    def test_same_attempt_number_is_allowed_for_different_deliveries(self):
        first = PaymentProviderWebhookAttemptFactory.create(
            attempt_number=1
        )
        second = PaymentProviderWebhookAttemptFactory.create(
            attempt_number=1
        )

        self.assertNotEqual(first.delivery_id, second.delivery_id)
        self.assertEqual(first.attempt_number, second.attempt_number)

    def test_ordering_is_by_delivery_then_attempt_number(self):
        delivery = PaymentProviderWebhookAttemptFactory.create().delivery

        third = PaymentProviderWebhookAttemptFactory.create(
            delivery=delivery,
            attempt_number=3,
        )
        first = PaymentProviderWebhookAttemptFactory.create(
            delivery=delivery,
            attempt_number=1,
        )
        second = PaymentProviderWebhookAttemptFactory.create(
            delivery=delivery,
            attempt_number=2,
        )

        ordered_attempts = list(
            PaymentProviderWebhookAttempt.objects.filter(
                delivery=delivery
            )
        )

        self.assertEqual(
            ordered_attempts,
            [first, second, third],
        )

    def test_database_unique_constraint_rejects_duplicate_attempt_number(self):
        attempt = PaymentProviderWebhookAttemptFactory.create(
            attempt_number=1
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookAttempt.objects.bulk_create(
                    [
                        PaymentProviderWebhookAttempt(
                            delivery=attempt.delivery,
                            attempt_number=1,
                            status=PaymentProviderWebhookAttempt.Status.PENDING,
                            started_at=timezone.now(),
                        )
                    ]
                )

    def test_database_check_constraint_rejects_zero_attempt_number(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookAttempt.objects.filter(
                    pk=attempt.pk
                ).update(attempt_number=0)

    def test_database_check_constraint_rejects_zero_timeout(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookAttempt.objects.filter(
                    pk=attempt.pk
                ).update(timeout_seconds=0)

    def test_database_check_constraint_rejects_invalid_response_status(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookAttempt.objects.filter(
                    pk=attempt.pk
                ).update(response_status_code=600)

    def test_database_check_constraint_accepts_null_response_status(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        PaymentProviderWebhookAttempt.objects.filter(
            pk=attempt.pk
        ).update(response_status_code=None)

        attempt.refresh_from_db()

        self.assertIsNone(attempt.response_status_code)

    def test_timestamps_are_populated_on_creation(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()

        self.assertIsNotNone(attempt.created_at)
        self.assertIsNotNone(attempt.updated_at)
        self.assertIsNotNone(attempt.started_at)

    def test_updated_at_changes_when_saved(self):
        attempt = PaymentProviderWebhookAttemptFactory.create()
        original_updated_at = attempt.updated_at

        attempt.error_message = "Updated diagnostic message."
        attempt.save()
        attempt.refresh_from_db()

        self.assertGreaterEqual(attempt.updated_at, original_updated_at)