from datetime import timedelta

from django.db.models import QuerySet
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
    PaymentProviderWebhookAttempt,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_attempt_factory import (
    PaymentProviderWebhookAttemptFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_delivery_factory import (
    PaymentProviderWebhookDeliveryFactory,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_attempt_selector import (
    get_aborted_attempts,
    get_attempt_by_id,
    get_attempt_by_number,
    get_attempt_by_remote_request_id,
    get_attempt_queryset,
    get_attempts,
    get_attempts_by_error_code,
    get_attempts_by_response_status_range,
    get_attempts_by_status,
    get_attempts_completed_between,
    get_attempts_for_active_deliveries,
    get_attempts_for_delivery,
    get_attempts_for_endpoint,
    get_attempts_for_event,
    get_attempts_for_remote_request,
    get_attempts_started_between,
    get_attempts_with_delivery,
    get_attempts_with_errors,
    get_attempts_with_response,
    get_attempts_with_retry_scheduled_between,
    get_attempts_within_delivery_status,
    get_client_error_attempts,
    get_delivery_attempt_summary,
    get_due_retry_attempts,
    get_failed_attempts,
    get_first_attempt_for_delivery,
    get_latest_attempt_for_delivery,
    get_long_running_attempts,
    get_pending_attempts,
    get_processing_attempts,
    get_recent_attempts,
    get_retryable_attempts,
    get_scheduled_retry_attempts,
    get_server_error_attempts,
    get_succeeded_attempts,
    get_successful_http_attempts,
    get_terminal_attempts,
    get_timed_out_attempts,
    search_attempts,
)


class PaymentProviderWebhookAttemptSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now()

        cls.pending_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-pending",
        )
        cls.processing_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-processing",
        )
        cls.succeeded_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-succeeded",
        )
        cls.failed_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-failed",
        )
        cls.timed_out_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-timed-out",
        )
        cls.aborted_delivery = PaymentProviderWebhookDeliveryFactory(
            delivery_reference="attempt-test-delivery-aborted",
        )

        cls.pending_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.pending_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            started_at=cls.now - timedelta(minutes=1),
            completed_at=None,
            duration_ms=None,
            response_status_code=None,
            error_code="",
            error_message="",
            is_retryable=False,
            retry_scheduled_at=None,
            request_url="https://provider.example.com/webhooks/pending",
            http_method="POST",
            remote_request_id="remote-pending-001",
        )

        cls.processing_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.processing_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.PROCESSING,
            started_at=cls.now - timedelta(minutes=2),
            completed_at=None,
            duration_ms=None,
            response_status_code=None,
            error_code="",
            error_message="",
            is_retryable=False,
            retry_scheduled_at=None,
            request_url="https://provider.example.com/webhooks/processing",
            http_method="PUT",
            remote_request_id="remote-processing-001",
        )

        cls.succeeded_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.succeeded_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            started_at=cls.now - timedelta(minutes=5),
            completed_at=cls.now - timedelta(minutes=4),
            duration_ms=1000,
            response_status_code=200,
            error_code="",
            error_message="",
            is_retryable=False,
            retry_scheduled_at=None,
            request_url="https://provider.example.com/webhooks/succeeded",
            http_method="POST",
            remote_request_id="remote-succeeded-001",
        )

        cls.failed_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.failed_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            started_at=cls.now - timedelta(minutes=10),
            completed_at=cls.now - timedelta(minutes=9),
            duration_ms=1000,
            response_status_code=500,
            error_code="NETWORK_ERROR",
            error_message="Provider connection failed",
            error_details={"reason": "connection_reset"},
            is_retryable=True,
            retry_scheduled_at=cls.now - timedelta(minutes=2),
            request_url="https://provider.example.com/webhooks/failed",
            http_method="POST",
            remote_request_id="remote-failed-001",
        )

        cls.timed_out_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.timed_out_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            started_at=cls.now - timedelta(minutes=20),
            completed_at=cls.now - timedelta(minutes=19),
            duration_ms=1000,
            response_status_code=None,
            error_code="REQUEST_TIMEOUT",
            error_message="Provider request timed out",
            error_details={"timeout_seconds": 30},
            is_retryable=True,
            retry_scheduled_at=cls.now + timedelta(minutes=5),
            request_url="https://provider.example.com/webhooks/timed-out",
            http_method="PATCH",
            remote_request_id="remote-timed-out-001",
        )

        cls.aborted_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=cls.aborted_delivery,
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.ABORTED,
            started_at=cls.now - timedelta(minutes=3),
            completed_at=cls.now - timedelta(minutes=2),
            duration_ms=1000,
            response_status_code=None,
            error_code="REQUEST_ABORTED",
            error_message="Request was aborted",
            is_retryable=False,
            retry_scheduled_at=None,
            request_url="https://provider.example.com/webhooks/aborted",
            http_method="DELETE",
            remote_request_id="remote-aborted-001",
        )

    def test_get_attempt_queryset_returns_queryset(self):
        queryset = get_attempt_queryset()

        self.assertIsInstance(queryset, QuerySet)
        self.assertEqual(queryset.model, PaymentProviderWebhookAttempt)

    def test_get_attempt_queryset_selects_related_records_when_optimized(self):
        queryset = get_attempt_queryset(optimize=True)
        related = queryset.query.select_related

        self.assertIn("delivery", related)
        self.assertIn("delivery", related)
        self.assertIn("endpoint", related["delivery"])
        self.assertIn("event", related["delivery"])

    def test_get_attempt_queryset_can_disable_optimization(self):
        optimized = get_attempt_queryset(optimize=True)
        unoptimized = get_attempt_queryset(optimize=False)

        self.assertTrue(optimized.query.select_related)
        self.assertFalse(unoptimized.query.select_related)

    def test_get_attempt_by_id_returns_matching_attempt(self):
        attempt = get_attempt_by_id(self.pending_attempt.pk)

        self.assertEqual(attempt, self.pending_attempt)

    def test_get_attempt_by_id_returns_none_for_unknown_id(self):
        attempt = get_attempt_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertIsNone(attempt)

    def test_get_attempts_applies_all_supported_filters(self):
        attempt = self.failed_attempt

        queryset = get_attempts(
            delivery_id=attempt.delivery_id,
            status=attempt.status,
            attempt_number=attempt.attempt_number,
            is_retryable=True,
            response_status_code=attempt.response_status_code,
            error_code=attempt.error_code,
            remote_request_id=attempt.remote_request_id,
            http_method="post",
            started_after=attempt.started_at - timedelta(seconds=1),
            started_before=attempt.started_at + timedelta(seconds=1),
            completed_after=attempt.completed_at - timedelta(seconds=1),
            completed_before=attempt.completed_at + timedelta(seconds=1),
            retry_scheduled_after=attempt.retry_scheduled_at
            - timedelta(seconds=1),
            retry_scheduled_before=attempt.retry_scheduled_at
            + timedelta(seconds=1),
            created_after=attempt.created_at - timedelta(seconds=1),
            created_before=attempt.created_at + timedelta(seconds=1),
        )

        self.assertQuerySetEqual(
            queryset,
            [attempt],
            transform=lambda item: item,
        )

    def test_get_attempts_combines_filters_with_and_semantics(self):
        queryset = get_attempts(
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            is_retryable=True,
        )

        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_supports_individual_optional_filters(self):
        attempt = self.failed_attempt

        self.assertIn(
            attempt,
            get_attempts(delivery_id=attempt.delivery_id),
        )
        self.assertIn(
            attempt,
            get_attempts(status=attempt.status),
        )
        self.assertIn(
            attempt,
            get_attempts(attempt_number=attempt.attempt_number),
        )
        self.assertIn(
            attempt,
            get_attempts(is_retryable=True),
        )
        self.assertIn(
            attempt,
            get_attempts(response_status_code=500),
        )
        self.assertIn(
            attempt,
            get_attempts(error_code="NETWORK_ERROR"),
        )
        self.assertIn(
            attempt,
            get_attempts(remote_request_id="remote-failed-001"),
        )
        self.assertIn(
            attempt,
            get_attempts(http_method="post"),
        )
        self.assertIn(
            attempt,
            get_attempts(started_after=attempt.started_at),
        )
        self.assertIn(
            attempt,
            get_attempts(started_before=attempt.started_at),
        )
        self.assertIn(
            attempt,
            get_attempts(completed_after=attempt.completed_at),
        )
        self.assertIn(
            attempt,
            get_attempts(completed_before=attempt.completed_at),
        )
        self.assertIn(
            attempt,
            get_attempts(retry_scheduled_after=attempt.retry_scheduled_at),
        )
        self.assertIn(
            attempt,
            get_attempts(retry_scheduled_before=attempt.retry_scheduled_at),
        )
        self.assertIn(
            attempt,
            get_attempts(created_after=attempt.created_at),
        )
        self.assertIn(
            attempt,
            get_attempts(created_before=attempt.created_at),
        )

    def test_get_attempts_normalizes_http_method_filter_to_uppercase(self):
        queryset = get_attempts(http_method="post")

        self.assertIn(self.succeeded_attempt, queryset)

    def test_get_attempts_for_delivery_returns_attempts_in_sequence_order(self):
        second_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )
        first_attempt = self.pending_attempt

        queryset = get_attempts_for_delivery(self.pending_delivery.pk)

        self.assertEqual(
            list(queryset),
            [first_attempt, second_attempt],
        )

    def test_get_attempts_for_delivery_returns_empty_queryset_for_unknown_delivery(
        self,
    ):
        queryset = get_attempts_for_delivery(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertFalse(queryset.exists())

    def test_get_attempt_by_number_returns_matching_attempt(self):
        attempt = get_attempt_by_number(
            self.pending_delivery.pk,
            1,
        )

        self.assertEqual(attempt, self.pending_attempt)

    def test_get_attempt_by_number_returns_none_for_unknown_number(self):
        attempt = get_attempt_by_number(
            self.pending_delivery.pk,
            99,
        )

        self.assertIsNone(attempt)

    def test_get_latest_attempt_for_delivery_returns_highest_attempt_number(
        self,
    ):
        second_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )
        third_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=3,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )

        latest = get_latest_attempt_for_delivery(self.pending_delivery.pk)

        self.assertEqual(latest, third_attempt)
        self.assertNotEqual(latest, second_attempt)

    def test_get_latest_attempt_for_delivery_returns_none_without_attempts(
        self,
    ):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNone(
            get_latest_attempt_for_delivery(delivery.pk)
        )

    def test_get_first_attempt_for_delivery_returns_lowest_attempt_number(
        self,
    ):
        PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )

        first = get_first_attempt_for_delivery(self.pending_delivery.pk)

        self.assertEqual(first, self.pending_attempt)

    def test_get_first_attempt_for_delivery_returns_none_without_attempts(
        self,
    ):
        delivery = PaymentProviderWebhookDeliveryFactory()

        self.assertIsNone(
            get_first_attempt_for_delivery(delivery.pk)
        )

    def test_get_attempts_by_status_filters_exact_status(self):
        queryset = get_attempts_by_status(
            PaymentProviderWebhookAttempt.Status.PENDING
        )

        self.assertIn(self.pending_attempt, queryset)
        self.assertNotIn(self.succeeded_attempt, queryset)

    def test_get_pending_attempts_returns_pending_records(self):
        queryset = get_pending_attempts()

        self.assertIn(self.pending_attempt, queryset)
        self.assertNotIn(self.processing_attempt, queryset)

    def test_get_processing_attempts_returns_processing_records(self):
        queryset = get_processing_attempts()

        self.assertIn(self.processing_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_succeeded_attempts_returns_succeeded_records(self):
        queryset = get_succeeded_attempts()

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_failed_attempts_returns_failed_records(self):
        queryset = get_failed_attempts()

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_timed_out_attempts_returns_timed_out_records(self):
        queryset = get_timed_out_attempts()

        self.assertIn(self.timed_out_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_aborted_attempts_returns_aborted_records(self):
        queryset = get_aborted_attempts()

        self.assertIn(self.aborted_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_terminal_attempts_returns_all_terminal_statuses(self):
        queryset = get_terminal_attempts()

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertIn(self.failed_attempt, queryset)
        self.assertIn(self.timed_out_attempt, queryset)
        self.assertIn(self.aborted_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)
        self.assertNotIn(self.processing_attempt, queryset)

    def test_get_retryable_attempts_returns_scheduled_retryable_failures(self):
        queryset = get_retryable_attempts()

        self.assertIn(self.failed_attempt, queryset)
        self.assertIn(self.timed_out_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)
        self.assertNotIn(self.processing_attempt, queryset)
        self.assertNotIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.aborted_attempt, queryset)

    def test_get_due_retry_attempts_returns_retries_due_by_reference_time(
        self,
    ):
        queryset = get_due_retry_attempts(at=self.now)

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_due_retry_attempts_can_filter_by_delivery(self):
        queryset = get_due_retry_attempts(
            at=self.now,
            delivery_id=self.failed_delivery.pk,
        )

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_due_retry_attempts_orders_by_retry_time_then_creation(self):
        earlier = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now - timedelta(minutes=3),
            is_retryable=True,
            retry_scheduled_at=self.now - timedelta(minutes=4),
        )
        later = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now - timedelta(minutes=2),
            is_retryable=True,
            retry_scheduled_at=self.now - timedelta(minutes=1),
        )

        queryset = get_due_retry_attempts(at=self.now)

        self.assertLess(
            list(queryset).index(earlier),
            list(queryset).index(later),
        )

    def test_get_scheduled_retry_attempts_returns_all_scheduled_retries(self):
        queryset = get_scheduled_retry_attempts()

        self.assertIn(self.failed_attempt, queryset)
        self.assertIn(self.timed_out_attempt, queryset)

    def test_get_scheduled_retry_attempts_can_filter_by_delivery(self):
        queryset = get_scheduled_retry_attempts(
            delivery_id=self.failed_delivery.pk
        )

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_scheduled_retry_attempts_orders_by_retry_time(self):
        queryset = get_scheduled_retry_attempts()

        self.assertEqual(
            list(queryset),
            sorted(
                queryset,
                key=lambda attempt: (
                    attempt.retry_scheduled_at,
                    attempt.created_at,
                ),
            ),
        )

    def test_get_attempts_with_errors_returns_attempts_with_error_data(self):
        queryset = get_attempts_with_errors()

        self.assertIn(self.failed_attempt, queryset)
        self.assertIn(self.timed_out_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_with_response_returns_attempts_with_response_codes(
        self,
    ):
        queryset = get_attempts_with_response()

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_with_response_can_filter_by_status_code(self):
        queryset = get_attempts_with_response(status_code=200)

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_attempts_by_response_status_range_returns_inclusive_range(
        self,
    ):
        queryset = get_attempts_by_response_status_range(400, 599)

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.succeeded_attempt, queryset)

    def test_get_attempts_by_response_status_range_includes_boundary_codes(
        self,
    ):
        lower_boundary = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now,
            response_status_code=400,
        )
        upper_boundary = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now,
            response_status_code=599,
        )

        queryset = get_attempts_by_response_status_range(400, 599)

        self.assertIn(lower_boundary, queryset)
        self.assertIn(upper_boundary, queryset)

    def test_get_attempts_by_response_status_range_rejects_reversed_range(
        self,
    ):
        with self.assertRaisesMessage(
            ValueError,
            "minimum_status_code cannot exceed maximum_status_code.",
        ):
            get_attempts_by_response_status_range(500, 400)

    def test_get_attempts_by_response_status_range_rejects_invalid_minimum(
        self,
    ):
        with self.assertRaisesMessage(
            ValueError,
            "HTTP response status codes must be between 100 and 599.",
        ):
            get_attempts_by_response_status_range(99, 500)

    def test_get_attempts_by_response_status_range_rejects_invalid_maximum(
        self,
    ):
        with self.assertRaisesMessage(
            ValueError,
            "HTTP response status codes must be between 100 and 599.",
        ):
            get_attempts_by_response_status_range(100, 600)

    def test_get_successful_http_attempts_returns_2xx_responses(self):
        queryset = get_successful_http_attempts()

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_client_error_attempts_returns_4xx_responses(self):
        client_error = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now,
            response_status_code=404,
        )

        queryset = get_client_error_attempts()

        self.assertIn(client_error, queryset)
        self.assertNotIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_server_error_attempts_returns_5xx_responses(self):
        queryset = get_server_error_attempts()

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.succeeded_attempt, queryset)

    def test_get_attempts_by_error_code_returns_exact_matches(self):
        queryset = get_attempts_by_error_code("NETWORK_ERROR")

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_attempts_by_error_code_returns_empty_for_empty_code(self):
        self.assertFalse(get_attempts_by_error_code("").exists())
        self.assertFalse(get_attempts_by_error_code(None).exists())

    def test_get_attempt_by_remote_request_id_returns_matching_attempt(self):
        attempt = get_attempt_by_remote_request_id("remote-failed-001")

        self.assertEqual(attempt, self.failed_attempt)

    def test_get_attempt_by_remote_request_id_returns_none_for_empty_id(self):
        self.assertIsNone(get_attempt_by_remote_request_id(""))
        self.assertIsNone(get_attempt_by_remote_request_id(None))

    def test_get_attempt_by_remote_request_id_returns_none_for_unknown_id(
        self,
    ):
        self.assertIsNone(
            get_attempt_by_remote_request_id("unknown-remote-request")
        )

    def test_get_attempts_for_remote_request_returns_all_matching_attempts(
        self,
    ):
        duplicate_remote_id_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now,
            is_retryable=False,
            retry_scheduled_at=None,
            remote_request_id="shared-remote-request",
        )
        original_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=self.now,
            is_retryable=False,
            retry_scheduled_at=None,
            remote_request_id="shared-remote-request",
        )

        queryset = get_attempts_for_remote_request(
            "shared-remote-request"
        )

        self.assertEqual(queryset.count(), 2)
        self.assertIn(duplicate_remote_id_attempt, queryset)
        self.assertIn(original_attempt, queryset)

    def test_get_attempts_for_remote_request_returns_empty_for_empty_id(self):
        self.assertFalse(get_attempts_for_remote_request("").exists())
        self.assertFalse(get_attempts_for_remote_request(None).exists())

    def test_get_long_running_attempts_rejects_negative_threshold(self):
        with self.assertRaisesMessage(
            ValueError,
            "minimum_duration_ms must be non-negative.",
        ):
            get_long_running_attempts(minimum_duration_ms=-1)

    def test_get_long_running_attempts_includes_explicit_long_duration(self):
        long_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            started_at=self.now - timedelta(minutes=10),
            completed_at=self.now - timedelta(minutes=9),
            duration_ms=5000,
        )

        queryset = get_long_running_attempts(
            minimum_duration_ms=4000,
            at=self.now,
        )

        self.assertIn(long_attempt, queryset)

    def test_get_long_running_attempts_excludes_short_explicit_duration(self):
        short_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            started_at=self.now - timedelta(minutes=10),
            completed_at=self.now - timedelta(minutes=9),
            duration_ms=1000,
        )

        queryset = get_long_running_attempts(
            minimum_duration_ms=4000,
            at=self.now,
        )

        self.assertNotIn(short_attempt, queryset)

    def test_get_long_running_attempts_includes_old_incomplete_attempt(self):
        long_running_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.PROCESSING,
            started_at=self.now - timedelta(seconds=10),
            completed_at=None,
            duration_ms=None,
        )

        queryset = get_long_running_attempts(
            minimum_duration_ms=5000,
            at=self.now,
        )

        self.assertIn(long_running_attempt, queryset)

    def test_get_long_running_attempts_includes_old_completed_attempt_without_duration(
        self,
    ):
        long_completed_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=PaymentProviderWebhookDeliveryFactory(),
            attempt_number=1,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            started_at=self.now - timedelta(seconds=10),
            completed_at=self.now - timedelta(seconds=4),
            duration_ms=None,
        )

        queryset = get_long_running_attempts(
            minimum_duration_ms=5000,
            at=self.now,
        )

        self.assertIn(long_completed_attempt, queryset)

    def test_search_attempts_matches_remote_request_id(self):
        queryset = search_attempts("remote-failed-001")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_matches_request_url(self):
        queryset = search_attempts("webhooks/processing")

        self.assertIn(self.processing_attempt, queryset)

    def test_search_attempts_matches_error_code(self):
        queryset = search_attempts("NETWORK_ERROR")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_matches_error_message(self):
        queryset = search_attempts("connection failed")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_matches_delivery_reference(self):
        queryset = search_attempts("attempt-test-delivery-failed")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_matches_http_method(self):
        queryset = search_attempts("PATCH")

        self.assertIn(self.timed_out_attempt, queryset)

    def test_search_attempts_is_case_insensitive(self):
        queryset = search_attempts("REMOTE-FAILED-001")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_trims_search_term(self):
        queryset = search_attempts("  remote-failed-001  ")

        self.assertIn(self.failed_attempt, queryset)

    def test_search_attempts_returns_empty_queryset_for_invalid_term(self):
        self.assertFalse(search_attempts("").exists())
        self.assertFalse(search_attempts("   ").exists())
        self.assertFalse(search_attempts(None).exists())
        self.assertFalse(search_attempts(123).exists())

    def test_get_recent_attempts_returns_most_recent_first(self):
        queryset = get_recent_attempts()

        expected = PaymentProviderWebhookAttempt.objects.order_by(
            "-created_at",
            "-started_at",
            "-pk",
        )

        self.assertEqual(list(queryset), list(expected))

    def test_get_recent_attempts_respects_limit(self):
        queryset = get_recent_attempts(limit=2)

        self.assertEqual(queryset.count(), 2)

    def test_get_recent_attempts_supports_no_limit(self):
        queryset = get_recent_attempts(limit=None)

        self.assertEqual(
            queryset.count(),
            PaymentProviderWebhookAttempt.objects.count(),
        )

    def test_get_recent_attempts_can_filter_by_delivery(self):
        queryset = get_recent_attempts(
            delivery_id=self.failed_delivery.pk,
        )

        self.assertTrue(
            all(
                attempt.delivery_id == self.failed_delivery.pk
                for attempt in queryset
            )
        )

    def test_get_recent_attempts_can_filter_by_status(self):
        queryset = get_recent_attempts(
            status=PaymentProviderWebhookAttempt.Status.FAILED,
        )

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_recent_attempts_combines_delivery_and_status_filters(self):
        queryset = get_recent_attempts(
            delivery_id=self.failed_delivery.pk,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
        )

        self.assertEqual(list(queryset), [self.failed_attempt])

    def test_get_recent_attempts_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "limit must be greater than or equal to zero.",
        ):
            get_recent_attempts(limit=-1)

    def test_get_recent_attempts_accepts_zero_limit(self):
        self.assertEqual(get_recent_attempts(limit=0).count(), 0)

    def test_get_attempts_started_between_returns_inclusive_range(self):
        start = self.failed_attempt.started_at
        end = self.failed_attempt.started_at

        queryset = get_attempts_started_between(start, end)

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_started_between_rejects_reversed_range(self):
        with self.assertRaisesMessage(
            ValueError,
            "start cannot be later than end.",
        ):
            get_attempts_started_between(
                self.now,
                self.now - timedelta(minutes=1),
            )

    def test_get_attempts_completed_between_returns_inclusive_range(self):
        start = self.failed_attempt.completed_at
        end = self.failed_attempt.completed_at

        queryset = get_attempts_completed_between(start, end)

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_completed_between_rejects_reversed_range(self):
        with self.assertRaisesMessage(
            ValueError,
            "start cannot be later than end.",
        ):
            get_attempts_completed_between(
                self.now,
                self.now - timedelta(minutes=1),
            )

    def test_get_attempts_within_delivery_status_filters_parent_status(self):
        self.failed_delivery.status = "FAILED"
        self.failed_delivery.is_active = True
        self.failed_delivery.attempt_count = 1
        self.failed_delivery.maximum_attempts = 5
        self.failed_delivery.last_error_code = "NETWORK_ERROR"
        self.failed_delivery.last_error_message = "Connection failed"
        self.failed_delivery.save()

        queryset = get_attempts_within_delivery_status("FAILED")

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_for_endpoint_returns_matching_endpoint_attempts(
        self,
    ):
        queryset = get_attempts_for_endpoint(
            self.failed_delivery.endpoint_id
        )

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_for_event_returns_matching_event_attempts(self):
        queryset = get_attempts_for_event(
            self.failed_delivery.event_id
        )

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.pending_attempt, queryset)

    def test_get_attempts_for_active_deliveries_returns_active_parent_attempts(
        self,
    ):
        queryset = get_attempts_for_active_deliveries()

        self.assertIn(self.pending_attempt, queryset)
        self.assertIn(self.processing_attempt, queryset)
        self.assertIn(self.failed_attempt, queryset)

    def test_get_attempts_with_delivery_returns_all_matching_attempts(self):
        queryset = get_attempts_with_delivery()

        self.assertIn(self.pending_attempt, queryset)
        self.assertIn(self.failed_attempt, queryset)

    def test_get_attempts_with_delivery_can_filter_by_delivery(self):
        queryset = get_attempts_with_delivery(
            delivery_id=self.failed_delivery.pk,
        )

        self.assertEqual(list(queryset), [self.failed_attempt])

    def test_get_attempts_with_delivery_can_filter_by_status(self):
        queryset = get_attempts_with_delivery(
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
        )

        self.assertIn(self.succeeded_attempt, queryset)
        self.assertNotIn(self.failed_attempt, queryset)

    def test_get_attempts_with_delivery_combines_filters(self):
        queryset = get_attempts_with_delivery(
            delivery_id=self.failed_delivery.pk,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
        )

        self.assertEqual(list(queryset), [self.failed_attempt])

    def test_get_delivery_attempt_summary_returns_sequence_order(self):
        second_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )
        third_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=3,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            completed_at=None,
        )

        queryset = get_delivery_attempt_summary(self.pending_delivery.pk)

        self.assertEqual(
            list(queryset),
            [self.pending_attempt, second_attempt, third_attempt],
        )

    def test_get_delivery_attempt_summary_returns_empty_for_unknown_delivery(
        self,
    ):
        queryset = get_delivery_attempt_summary(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertFalse(queryset.exists())

    def test_get_attempts_with_retry_scheduled_between_returns_inclusive_range(
        self,
    ):
        start = self.failed_attempt.retry_scheduled_at
        end = self.failed_attempt.retry_scheduled_at

        queryset = get_attempts_with_retry_scheduled_between(start, end)

        self.assertIn(self.failed_attempt, queryset)
        self.assertNotIn(self.timed_out_attempt, queryset)

    def test_get_attempts_with_retry_scheduled_between_rejects_reversed_range(
        self,
    ):
        with self.assertRaisesMessage(
            ValueError,
            "start cannot be later than end.",
        ):
            get_attempts_with_retry_scheduled_between(
                self.now,
                self.now - timedelta(minutes=1),
            )