from datetime import timedelta

from django.db.models import QuerySet
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_delivery import (
    PaymentProviderWebhookDelivery,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_delivery_factory import (
    PaymentProviderWebhookDeliveryFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_attempt_factory import (
    PaymentProviderWebhookAttemptFactory,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_delivery_selector import (
    get_cancelled_deliveries,
    get_delivered_deliveries,
    get_deliveries,
    get_deliveries_by_status,
    get_deliveries_for_endpoint,
    get_deliveries_for_event,
    get_deliveries_with_attempt_counts,
    get_deliveries_with_attempts,
    get_deliveries_with_errors,
    get_delivery_by_id,
    get_delivery_by_reference,
    get_delivery_queryset,
    get_delivery_with_attempts,
    get_due_deliveries,
    get_exhausted_deliveries,
    get_failed_deliveries,
    get_overdue_deliveries,
    get_pending_deliveries,
    get_processing_deliveries,
    get_recent_deliveries,
    get_retryable_deliveries,
    get_retrying_deliveries,
    get_terminal_deliveries,
    search_deliveries,
)


class PaymentProviderWebhookDeliverySelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now()

        cls.pending_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            is_active=True,
            scheduled_at=cls.now - timedelta(minutes=10),
            attempt_count=0,
            maximum_attempts=5,
            delivery_reference="delivery-pending",
            event_type="payment.created",
            event_reference="event-pending",
        )
        cls.processing_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.PROCESSING,
            is_active=True,
            started_at=cls.now - timedelta(minutes=2),
            attempt_count=1,
            maximum_attempts=5,
            delivery_reference="delivery-processing",
            event_type="payment.processing",
            event_reference="event-processing",
        )
        cls.retrying_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.RETRYING,
            is_active=True,
            next_attempt_at=cls.now - timedelta(minutes=5),
            attempt_count=1,
            maximum_attempts=5,
            delivery_reference="delivery-retrying",
            event_type="payment.retrying",
            event_reference="event-retrying",
        )
        cls.failed_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.FAILED,
            is_active=True,
            next_attempt_at=cls.now + timedelta(minutes=10),
            attempt_count=1,
            maximum_attempts=5,
            last_error_code="NETWORK_ERROR",
            last_error_message="Connection failed",
            delivery_reference="delivery-failed",
            event_type="payment.failed",
            event_reference="event-failed",
        )
        cls.delivered_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.DELIVERED,
            is_active=False,
            delivered_at=cls.now - timedelta(minutes=1),
            attempt_count=1,
            maximum_attempts=5,
            delivery_reference="delivery-delivered",
            event_type="payment.delivered",
            event_reference="event-delivered",
        )
        cls.cancelled_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.CANCELLED,
            is_active=False,
            cancelled_at=cls.now - timedelta(minutes=1),
            attempt_count=0,
            maximum_attempts=5,
            delivery_reference="delivery-cancelled",
            event_type="payment.cancelled",
            event_reference="event-cancelled",
        )
        cls.exhausted_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.EXHAUSTED,
            is_active=False,
            attempt_count=5,
            maximum_attempts=5,
            delivery_reference="delivery-exhausted",
            event_type="payment.exhausted",
            event_reference="event-exhausted",
        )

    def test_get_delivery_queryset_returns_queryset(self):
        queryset = get_delivery_queryset()

        self.assertIsInstance(queryset, QuerySet)
        self.assertEqual(
            queryset.model,
            PaymentProviderWebhookDelivery,
        )

    def test_get_delivery_queryset_can_disable_optimization(self):
        optimized = get_delivery_queryset(optimize=True)
        unoptimized = get_delivery_queryset(optimize=False)

        self.assertIn("endpoint", optimized.query.select_related)
        self.assertIn("event", optimized.query.select_related)
        self.assertFalse(unoptimized.query.select_related)
        self.assertEqual(
            len(unoptimized._prefetch_related_lookups),
            0,
        )

    def test_get_delivery_queryset_optimizes_related_records(self):
        queryset = get_delivery_queryset()

        self.assertIn("endpoint", queryset.query.select_related)
        self.assertIn("event", queryset.query.select_related)
        self.assertIn("attempts", queryset._prefetch_related_lookups)

    def test_get_delivery_by_id_returns_matching_delivery(self):
        delivery = get_delivery_by_id(self.pending_delivery.pk)

        self.assertEqual(delivery, self.pending_delivery)

    def test_get_delivery_by_id_returns_none_for_unknown_id(self):
        delivery = get_delivery_by_id("00000000-0000-0000-0000-000000000001")

        self.assertIsNone(delivery)

    def test_get_delivery_by_reference_returns_matching_delivery(self):
        delivery = get_delivery_by_reference(
            self.pending_delivery.delivery_reference
        )

        self.assertEqual(delivery, self.pending_delivery)

    def test_get_delivery_by_reference_returns_none_for_empty_reference(self):
        self.assertIsNone(get_delivery_by_reference(""))
        self.assertIsNone(get_delivery_by_reference(None))

    def test_get_delivery_by_reference_returns_none_for_unknown_reference(self):
        self.assertIsNone(
            get_delivery_by_reference("unknown-delivery-reference")
        )

    def test_get_deliveries_applies_all_supported_filters(self):
        delivery = self.pending_delivery

        queryset = get_deliveries(
            status=delivery.status,
            endpoint_id=delivery.endpoint_id,
            event_id=delivery.event_id,
            is_active=True,
            event_type=delivery.event_type,
            event_reference=delivery.event_reference,
            delivery_reference=delivery.delivery_reference,
            created_after=delivery.created_at - timedelta(seconds=1),
            created_before=delivery.created_at + timedelta(seconds=1),
            scheduled_after=delivery.scheduled_at - timedelta(seconds=1),
            scheduled_before=delivery.scheduled_at + timedelta(seconds=1),
        )

        self.assertQuerySetEqual(
            queryset,
            [delivery],
            transform=lambda item: item,
        )

    def test_get_deliveries_combines_filters_with_and_semantics(self):
        queryset = get_deliveries(
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            is_active=False,
        )

        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_deliveries_supports_individual_optional_filters(self):
        self.assertIn(
            self.pending_delivery,
            get_deliveries(status=self.pending_delivery.status),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(endpoint_id=self.pending_delivery.endpoint_id),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(event_id=self.pending_delivery.event_id),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(is_active=True),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(event_type=self.pending_delivery.event_type),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(
                event_reference=self.pending_delivery.event_reference
            ),
        )
        self.assertIn(
            self.pending_delivery,
            get_deliveries(
                delivery_reference=self.pending_delivery.delivery_reference
            ),
        )

    def test_get_deliveries_for_endpoint_filters_by_endpoint(self):
        queryset = get_deliveries_for_endpoint(
            self.pending_delivery.endpoint_id
        )

        self.assertIn(self.pending_delivery, queryset)
        self.assertNotIn(
            self.delivered_delivery,
            queryset,
        ) if (
            self.pending_delivery.endpoint_id
            != self.delivered_delivery.endpoint_id
        ) else None

    def test_get_deliveries_for_event_filters_by_event(self):
        queryset = get_deliveries_for_event(
            self.pending_delivery.event_id
        )

        self.assertIn(self.pending_delivery, queryset)
        self.assertNotIn(
            self.delivered_delivery,
            queryset,
        ) if (
            self.pending_delivery.event_id
            != self.delivered_delivery.event_id
        ) else None

    def test_get_deliveries_by_status_filters_exact_status(self):
        queryset = get_deliveries_by_status(
            PaymentProviderWebhookDelivery.Status.PENDING
        )

        self.assertIn(self.pending_delivery, queryset)
        self.assertNotIn(self.delivered_delivery, queryset)

    def test_get_pending_deliveries_returns_active_pending_records(self):
        queryset = get_pending_deliveries()

        self.assertIn(self.pending_delivery, queryset)
        self.assertNotIn(self.delivered_delivery, queryset)

    def test_get_processing_deliveries_returns_active_processing_records(self):
        queryset = get_processing_deliveries()

        self.assertIn(self.processing_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_retrying_deliveries_returns_active_retrying_records(self):
        queryset = get_retrying_deliveries()

        self.assertIn(self.retrying_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_failed_deliveries_returns_failed_records(self):
        queryset = get_failed_deliveries()

        self.assertIn(self.failed_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_delivered_deliveries_returns_delivered_records(self):
        queryset = get_delivered_deliveries()

        self.assertIn(self.delivered_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_terminal_deliveries_returns_terminal_statuses(self):
        queryset = get_terminal_deliveries()

        self.assertIn(self.delivered_delivery, queryset)
        self.assertIn(self.cancelled_delivery, queryset)
        self.assertIn(self.exhausted_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)
        self.assertNotIn(self.failed_delivery, queryset)

    def test_get_retryable_deliveries_returns_active_eligible_records(self):
        queryset = get_retryable_deliveries()

        self.assertIn(self.pending_delivery, queryset)
        self.assertIn(self.failed_delivery, queryset)
        self.assertIn(self.retrying_delivery, queryset)
        self.assertNotIn(self.delivered_delivery, queryset)
        self.assertNotIn(self.cancelled_delivery, queryset)
        self.assertNotIn(self.exhausted_delivery, queryset)

    def test_get_due_deliveries_includes_due_pending_deliveries(self):
        queryset = get_due_deliveries(at=self.now)

        self.assertIn(self.pending_delivery, queryset)

    def test_get_due_deliveries_includes_due_retrying_deliveries(self):
        queryset = get_due_deliveries(at=self.now)

        self.assertIn(self.retrying_delivery, queryset)

    def test_get_due_deliveries_excludes_future_retrying_deliveries(self):
        future_delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.RETRYING,
            is_active=True,
            next_attempt_at=self.now + timedelta(hours=1),
            attempt_count=1,
            maximum_attempts=5,
        )

        queryset = get_due_deliveries(at=self.now)

        self.assertNotIn(future_delivery, queryset)

    def test_get_due_deliveries_can_filter_by_endpoint(self):
        queryset = get_due_deliveries(
            at=self.now,
            endpoint_id=self.pending_delivery.endpoint_id,
        )

        self.assertTrue(
            all(
                item.endpoint_id == self.pending_delivery.endpoint_id
                for item in queryset
            )
        )

    def test_get_overdue_deliveries_returns_past_due_pending_records(self):
        queryset = get_overdue_deliveries(at=self.now)

        self.assertIn(self.pending_delivery, queryset)

    def test_get_overdue_deliveries_returns_past_due_retrying_records(self):
        queryset = get_overdue_deliveries(at=self.now)

        self.assertIn(self.retrying_delivery, queryset)

    def test_get_overdue_deliveries_excludes_records_due_exactly_at_reference_time(
        self,
    ):
        delivery = PaymentProviderWebhookDeliveryFactory(
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            is_active=True,
            scheduled_at=self.now,
            attempt_count=0,
            maximum_attempts=5,
        )

        queryset = get_overdue_deliveries(at=self.now)

        self.assertNotIn(delivery, queryset)

    def test_get_exhausted_deliveries_returns_exhausted_records(self):
        queryset = get_exhausted_deliveries()

        self.assertIn(self.exhausted_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_cancelled_deliveries_returns_cancelled_records(self):
        queryset = get_cancelled_deliveries()

        self.assertIn(self.cancelled_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_deliveries_with_attempts_prefetches_attempts(self):
        queryset = get_deliveries_with_attempts()

        self.assertIn("attempts", queryset._prefetch_related_lookups)

    def test_get_deliveries_with_attempts_supports_endpoint_filter(self):
        queryset = get_deliveries_with_attempts(
            endpoint_id=self.pending_delivery.endpoint_id
        )

        self.assertTrue(
            all(
                item.endpoint_id == self.pending_delivery.endpoint_id
                for item in queryset
            )
        )

    def test_get_deliveries_with_attempts_supports_status_filter(self):
        queryset = get_deliveries_with_attempts(
            status=PaymentProviderWebhookDelivery.Status.PENDING
        )

        self.assertIn(self.pending_delivery, queryset)
        self.assertNotIn(self.delivered_delivery, queryset)

    def test_get_delivery_with_attempts_returns_delivery_with_ordered_attempts(
        self,
    ):
        second_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
        )
        first_attempt = PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=1,
        )

        delivery = get_delivery_with_attempts(self.pending_delivery.pk)

        self.assertEqual(delivery, self.pending_delivery)
        self.assertEqual(
            list(delivery.attempts.all()),
            [first_attempt, second_attempt],
        )

    def test_get_delivery_with_attempts_returns_none_for_unknown_id(self):
        delivery = get_delivery_with_attempts(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertIsNone(delivery)

    def test_get_deliveries_with_attempt_counts_annotates_attempt_count(self):
        PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=1,
        )
        PaymentProviderWebhookAttemptFactory(
            delivery=self.pending_delivery,
            attempt_number=2,
        )

        delivery = get_deliveries_with_attempt_counts().get(
            pk=self.pending_delivery.pk
        )

        self.assertEqual(delivery.recorded_attempt_count, 2)

    def test_get_deliveries_with_attempt_counts_returns_zero_without_attempts(
        self,
    ):
        delivery = get_deliveries_with_attempt_counts().get(
            pk=self.delivered_delivery.pk
        )

        self.assertEqual(delivery.recorded_attempt_count, 0)

    def test_search_deliveries_matches_delivery_reference(self):
        queryset = search_deliveries("delivery-pending")

        self.assertIn(self.pending_delivery, queryset)

    def test_search_deliveries_matches_event_type(self):
        queryset = search_deliveries("payment.processing")

        self.assertIn(self.processing_delivery, queryset)

    def test_search_deliveries_matches_event_reference(self):
        queryset = search_deliveries("event-retrying")

        self.assertIn(self.retrying_delivery, queryset)

    def test_search_deliveries_matches_error_code(self):
        queryset = search_deliveries("NETWORK_ERROR")

        self.assertIn(self.failed_delivery, queryset)

    def test_search_deliveries_matches_error_message(self):
        queryset = search_deliveries("Connection failed")

        self.assertIn(self.failed_delivery, queryset)

    def test_search_deliveries_is_case_insensitive(self):
        queryset = search_deliveries("DELIVERY-PENDING")

        self.assertIn(self.pending_delivery, queryset)

    def test_search_deliveries_trims_search_term(self):
        queryset = search_deliveries("  delivery-pending  ")

        self.assertIn(self.pending_delivery, queryset)

    def test_search_deliveries_returns_empty_queryset_for_blank_term(self):
        self.assertFalse(search_deliveries("").exists())
        self.assertFalse(search_deliveries("   ").exists())
        self.assertFalse(search_deliveries(None).exists())
        self.assertFalse(search_deliveries(123).exists())

    def test_get_deliveries_with_errors_returns_records_with_error_data(self):
        queryset = get_deliveries_with_errors()

        self.assertIn(self.failed_delivery, queryset)
        self.assertNotIn(self.pending_delivery, queryset)

    def test_get_recent_deliveries_returns_most_recent_first(self):
        queryset = get_recent_deliveries()

        self.assertEqual(
            list(queryset[:7]),
            list(
                PaymentProviderWebhookDelivery.objects.order_by(
                    "-created_at",
                    "-pk",
                )[:7]
            ),
        )

    def test_get_recent_deliveries_respects_limit(self):
        queryset = get_recent_deliveries(limit=2)

        self.assertEqual(queryset.count(), 2)

    def test_get_recent_deliveries_supports_no_limit(self):
        queryset = get_recent_deliveries(limit=None)

        self.assertEqual(
            queryset.count(),
            PaymentProviderWebhookDelivery.objects.count(),
        )

    def test_get_recent_deliveries_can_filter_by_endpoint(self):
        queryset = get_recent_deliveries(
            endpoint_id=self.pending_delivery.endpoint_id
        )

        self.assertTrue(
            all(
                item.endpoint_id == self.pending_delivery.endpoint_id
                for item in queryset
            )
        )

    def test_get_recent_deliveries_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "limit must be greater than or equal to zero.",
        ):
            get_recent_deliveries(limit=-1)

    def test_get_recent_deliveries_accepts_zero_limit(self):
        self.assertEqual(
            get_recent_deliveries(limit=0).count(),
            0,
        )