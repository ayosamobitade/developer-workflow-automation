from datetime import timedelta

import pytest
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Prefetch
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_event_selector import (
    get_cancelled_webhook_events,
    get_failed_webhook_events,
    get_pending_webhook_events,
    get_processed_webhook_events,
    get_processable_webhook_events,
    get_processing_webhook_events,
    get_recent_webhook_events,
    get_terminal_webhook_events,
    get_webhook_event_by_id,
    get_webhook_event_by_id_or_raise,
    get_webhook_event_by_idempotency_key,
    get_webhook_event_by_reference,
    get_webhook_event_by_reference_or_raise,
    get_webhook_event_queryset,
    get_webhook_events,
    get_webhook_events_by_event_type,
    get_webhook_events_by_idempotency_key,
    get_webhook_events_by_payload_hash,
    get_webhook_events_by_source,
    get_webhook_events_by_status,
    get_webhook_events_created_between,
    get_webhook_events_due_for_processing,
    get_webhook_events_failed_between,
    get_webhook_events_for_provider,
    get_webhook_events_occurred_between,
    get_webhook_events_processed_between,
    get_webhook_events_with_deliveries,
    get_webhook_events_with_delivery_queryset,
    get_webhook_events_with_errors,
    get_webhook_events_without_deliveries,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_event_factory import (
    PaymentProviderWebhookEventFactory,
)


pytestmark = pytest.mark.django_db


class TestGetWebhookEventQueryset:
    def test_returns_all_webhook_events(self):
        events = PaymentProviderWebhookEventFactory.create_batch(3)

        queryset = get_webhook_event_queryset()

        assert queryset.count() == 3
        assert set(queryset) == set(events)

    def test_selects_related_provider_and_provider_account_when_optimized(self):
        queryset = get_webhook_event_queryset()

        assert "provider" in queryset.query.select_related
        assert "provider_account" in queryset.query.select_related

    def test_does_not_select_related_records_when_optimization_disabled(self):
        queryset = get_webhook_event_queryset(optimize=False)

        assert queryset.query.select_related is False

    def test_returns_a_queryset(self):
        from django.db.models import QuerySet

        assert isinstance(get_webhook_event_queryset(), QuerySet)


class TestGetWebhookEventById:
    def test_returns_event_matching_primary_key(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_event_by_id(event.pk)

        assert result == event

    def test_returns_none_when_event_does_not_exist(self):
        result = get_webhook_event_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_supports_unoptimized_lookup(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_event_by_id(
            event.pk,
            optimize=False,
        )

        assert result == event


class TestGetWebhookEventByIdOrRaise:
    def test_returns_event_matching_primary_key(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_event_by_id_or_raise(event.pk)

        assert result == event

    def test_raises_does_not_exist_for_unknown_primary_key(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            get_webhook_event_by_id_or_raise(
                "00000000-0000-0000-0000-000000000000",
            )


class TestGetWebhookEventByReference:
    def test_returns_event_matching_reference(self):
        event = PaymentProviderWebhookEventFactory(
            event_reference="provider-event-001",
        )

        result = get_webhook_event_by_reference(
            "provider-event-001",
        )

        assert result == event

    def test_scopes_reference_lookup_to_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_event = PaymentProviderWebhookEventFactory(
            provider=first_provider,
            event_reference="shared-reference",
        )
        PaymentProviderWebhookEventFactory(
            provider=second_provider,
            event_reference="shared-reference",
        )

        result = get_webhook_event_by_reference(
            "shared-reference",
            provider_id=first_provider.pk,
        )

        assert result == first_event

    def test_returns_none_for_unknown_reference(self):
        assert (
            get_webhook_event_by_reference("missing-reference")
            is None
        )

    def test_supports_unoptimized_lookup(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_event_by_reference(
            event.event_reference,
            provider_id=event.provider_id,
            optimize=False,
        )

        assert result == event


class TestGetWebhookEventByReferenceOrRaise:
    def test_returns_event_for_provider_and_reference(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_event_by_reference_or_raise(
            event.event_reference,
            provider_id=event.provider_id,
        )

        assert result == event

    def test_raises_when_reference_does_not_exist_for_provider(self):
        provider = PaymentProviderFactory()

        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            get_webhook_event_by_reference_or_raise(
                "missing-reference",
                provider_id=provider.pk,
            )

    def test_does_not_return_reference_from_another_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        event = PaymentProviderWebhookEventFactory(
            provider=first_provider,
            event_reference="provider-specific-reference",
        )

        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            get_webhook_event_by_reference_or_raise(
                event.event_reference,
                provider_id=second_provider.pk,
            )


class TestGetWebhookEventByIdempotencyKey:
    def test_returns_event_matching_idempotency_key(self):
        event = PaymentProviderWebhookEventFactory(
            idempotency_key="idempotency-001",
        )

        result = get_webhook_event_by_idempotency_key(
            "idempotency-001",
        )

        assert result == event

    def test_returns_none_for_empty_idempotency_key(self):
        assert get_webhook_event_by_idempotency_key("") is None
        assert get_webhook_event_by_idempotency_key(None) is None

    def test_scopes_lookup_to_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_event = PaymentProviderWebhookEventFactory(
            provider=first_provider,
            idempotency_key="shared-idempotency-key",
        )
        PaymentProviderWebhookEventFactory(
            provider=second_provider,
            idempotency_key="shared-idempotency-key",
        )

        result = get_webhook_event_by_idempotency_key(
            "shared-idempotency-key",
            provider_id=first_provider.pk,
        )

        assert result == first_event

    def test_returns_most_recent_matching_event(self):
        provider = PaymentProviderFactory()
        first_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            idempotency_key="reused-idempotency-key",
        )
        second_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            idempotency_key="reused-idempotency-key",
        )

        result = get_webhook_event_by_idempotency_key(
            "reused-idempotency-key",
            provider_id=provider.pk,
        )

        assert result == second_event
        assert result.created_at >= first_event.created_at


class TestGetWebhookEvents:
    def test_returns_all_events_without_filters(self):
        events = PaymentProviderWebhookEventFactory.create_batch(3)

        result = get_webhook_events()

        assert result.count() == 3
        assert set(result) == set(events)

    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events(provider_id=provider.pk)

        assert list(result) == [matching_event]

    def test_filters_by_event_type(self):
        matching_event = PaymentProviderWebhookEventFactory(
            event_type="payment.succeeded",
        )
        PaymentProviderWebhookEventFactory(
            event_type="payment.failed",
        )

        result = get_webhook_events(
            event_type="payment.succeeded",
        )

        assert list(result) == [matching_event]

    def test_filters_by_event_reference(self):
        matching_event = PaymentProviderWebhookEventFactory(
            event_reference="target-reference",
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events(
            event_reference="target-reference",
        )

        assert list(result) == [matching_event]

    def test_filters_by_idempotency_key(self):
        matching_event = PaymentProviderWebhookEventFactory(
            idempotency_key="target-idempotency-key",
        )
        PaymentProviderWebhookEventFactory(
            idempotency_key="another-idempotency-key",
        )

        result = get_webhook_events(
            idempotency_key="target-idempotency-key",
        )

        assert list(result) == [matching_event]

    def test_filters_by_status(self):
        matching_event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        assert list(result) == [matching_event]

    def test_filters_by_multiple_statuses(self):
        pending_event = PaymentProviderWebhookEventFactory(
            pending=True,
        )
        failed_event = PaymentProviderWebhookEventFactory(
            failed=True,
        )
        PaymentProviderWebhookEventFactory(
            processing=True,
        )

        result = get_webhook_events(
            statuses=(
                PaymentProviderWebhookEvent.Status.PENDING,
                PaymentProviderWebhookEvent.Status.FAILED,
            ),
        )

        assert set(result) == {pending_event, failed_event}

    def test_filters_by_source(self):
        matching_event = PaymentProviderWebhookEventFactory(
            source="payment_processor",
        )
        PaymentProviderWebhookEventFactory(
            source="reconciliation",
        )

        result = get_webhook_events(source="payment_processor")

        assert list(result) == [matching_event]

    def test_filters_by_payload_hash(self):
        matching_event = PaymentProviderWebhookEventFactory(
            payload={"transaction_id": "transaction-001"},
        )
        PaymentProviderWebhookEventFactory(
            payload={"transaction_id": "transaction-002"},
        )

        result = get_webhook_events(
            payload_hash=matching_event.payload_hash,
        )

        assert list(result) == [matching_event]

    def test_filters_by_active_state(self):
        active_event = PaymentProviderWebhookEventFactory(
            pending=True,
        )
        PaymentProviderWebhookEventFactory(
            processed=True,
        )

        result = get_webhook_events(is_active=True)

        assert list(result) == [active_event]

    @pytest.mark.parametrize(
        ("factory_trait", "expected_terminal"),
        [
            ("pending", False),
            ("processing", False),
            ("failed", False),
            ("processed", True),
            ("cancelled", True),
        ],
    )
    def test_filters_by_terminal_state(
        self,
        factory_trait,
        expected_terminal,
    ):
        event = PaymentProviderWebhookEventFactory(
            **{factory_trait: True},
        )

        result = get_webhook_events(
            is_terminal=expected_terminal,
        )

        assert list(result) == [event]

    @pytest.mark.parametrize(
        ("factory_trait", "expected_processable"),
        [
            ("pending", True),
            ("failed", True),
            ("processing", False),
            ("processed", False),
            ("cancelled", False),
        ],
    )
    def test_filters_by_processable_state(
        self,
        factory_trait,
        expected_processable,
    ):
        event = PaymentProviderWebhookEventFactory(
            **{factory_trait: True},
        )

        result = get_webhook_events(
            can_be_processed=expected_processable,
        )

        assert list(result) == [event]

    def test_filters_for_events_without_deliveries(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_events(has_deliveries=False)

        assert list(result) == [event]

    def test_filters_by_occurrence_time_range(self):
        now = timezone.now()
        matching_event = PaymentProviderWebhookEventFactory(
            occurred_at=now,
        )
        PaymentProviderWebhookEventFactory(
            occurred_at=now - timedelta(days=2),
        )
        PaymentProviderWebhookEventFactory(
            occurred_at=now + timedelta(days=2),
        )

        result = get_webhook_events(
            occurred_after=now - timedelta(hours=1),
            occurred_before=now + timedelta(hours=1),
        )

        assert list(result) == [matching_event]

    def test_filters_by_processed_time_range(self):
        now = timezone.now()
        matching_event = PaymentProviderWebhookEventFactory(
            processed=True,
            processed_at=now,
        )
        PaymentProviderWebhookEventFactory(
            processed=True,
            processed_at=now - timedelta(days=2),
        )

        result = get_webhook_events(
            processed_after=now - timedelta(hours=1),
            processed_before=now + timedelta(hours=1),
        )

        assert list(result) == [matching_event]

    def test_filters_by_failed_time_range(self):
        now = timezone.now()
        matching_event = PaymentProviderWebhookEventFactory(
            failed=True,
            failed_at=now,
        )
        PaymentProviderWebhookEventFactory(
            failed=True,
            failed_at=now - timedelta(days=2),
        )

        result = get_webhook_events(
            failed_after=now - timedelta(hours=1),
            failed_before=now + timedelta(hours=1),
        )

        assert list(result) == [matching_event]

    def test_filters_by_creation_time_range(self):
        now = timezone.now()
        matching_event = PaymentProviderWebhookEventFactory()
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events(
            created_after=now - timedelta(minutes=1),
            created_before=timezone.now() + timedelta(minutes=1),
        )

        assert matching_event in result
        assert result.count() == 2

    def test_orders_results_by_occurrence_and_creation_time_descending(self):
        now = timezone.now()
        older_event = PaymentProviderWebhookEventFactory(
            occurred_at=now - timedelta(hours=2),
        )
        newer_event = PaymentProviderWebhookEventFactory(
            occurred_at=now - timedelta(hours=1),
        )
        newest_event = PaymentProviderWebhookEventFactory(
            occurred_at=now,
        )

        result = list(get_webhook_events())

        assert result == [newest_event, newer_event, older_event]

    def test_supports_unoptimized_query(self):
        PaymentProviderWebhookEventFactory()

        queryset = get_webhook_events(optimize=False)

        assert queryset.query.select_related is False


class TestGetWebhookEventsForProvider:
    def test_returns_only_events_for_provider(self):
        provider = PaymentProviderFactory()
        first_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        second_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_for_provider(provider.pk)

        assert set(result) == {first_event, second_event}

    def test_returns_empty_queryset_for_provider_without_events(self):
        provider = PaymentProviderFactory()

        assert not get_webhook_events_for_provider(provider.pk).exists()


class TestGetWebhookEventsByStatus:
    def test_returns_events_with_requested_status(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_by_status(
            PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        assert list(result) == [event]

    def test_can_scope_status_lookup_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            status=PaymentProviderWebhookEvent.Status.FAILED,
            failed=True,
        )
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.FAILED,
            failed=True,
        )

        result = get_webhook_events_by_status(
            PaymentProviderWebhookEvent.Status.FAILED,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestStatusSpecificSelectors:
    def test_get_pending_webhook_events_returns_active_pending_events(self):
        event = PaymentProviderWebhookEventFactory(pending=True)
        PaymentProviderWebhookEventFactory(processing=True)
        PaymentProviderWebhookEventFactory(processed=True)

        assert list(get_pending_webhook_events()) == [event]

    def test_pending_events_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            pending=True,
        )
        PaymentProviderWebhookEventFactory(pending=True)

        result = get_pending_webhook_events(provider_id=provider.pk)

        assert list(result) == [matching_event]

    def test_get_processing_webhook_events_returns_active_processing_events(self):
        event = PaymentProviderWebhookEventFactory(processing=True)
        PaymentProviderWebhookEventFactory(pending=True)
        PaymentProviderWebhookEventFactory(processed=True)

        assert list(get_processing_webhook_events()) == [event]

    def test_get_failed_webhook_events_returns_failed_events(self):
        event = PaymentProviderWebhookEventFactory(failed=True)
        PaymentProviderWebhookEventFactory(pending=True)

        assert list(get_failed_webhook_events()) == [event]

    def test_failed_events_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            failed=True,
        )
        PaymentProviderWebhookEventFactory(failed=True)

        result = get_failed_webhook_events(provider_id=provider.pk)

        assert list(result) == [matching_event]

    def test_get_processable_webhook_events_returns_pending_and_failed(self):
        pending_event = PaymentProviderWebhookEventFactory(pending=True)
        failed_event = PaymentProviderWebhookEventFactory(failed=True)
        PaymentProviderWebhookEventFactory(processing=True)
        PaymentProviderWebhookEventFactory(processed=True)
        PaymentProviderWebhookEventFactory(cancelled=True)

        result = get_processable_webhook_events()

        assert set(result) == {pending_event, failed_event}

    def test_processable_events_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            pending=True,
        )
        PaymentProviderWebhookEventFactory(failed=True)

        result = get_processable_webhook_events(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_get_processed_webhook_events_returns_processed_events(self):
        event = PaymentProviderWebhookEventFactory(processed=True)
        PaymentProviderWebhookEventFactory(pending=True)

        assert list(get_processed_webhook_events()) == [event]

    def test_get_cancelled_webhook_events_returns_cancelled_events(self):
        event = PaymentProviderWebhookEventFactory(cancelled=True)
        PaymentProviderWebhookEventFactory(pending=True)

        assert list(get_cancelled_webhook_events()) == [event]

    def test_get_terminal_webhook_events_returns_processed_and_cancelled(self):
        processed_event = PaymentProviderWebhookEventFactory(processed=True)
        cancelled_event = PaymentProviderWebhookEventFactory(cancelled=True)
        PaymentProviderWebhookEventFactory(pending=True)
        PaymentProviderWebhookEventFactory(failed=True)

        result = get_terminal_webhook_events()

        assert set(result) == {processed_event, cancelled_event}


class TestGetWebhookEventsWithAndWithoutDeliveries:
    def test_returns_events_without_deliveries(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_events_without_deliveries()

        assert list(result) == [event]

    def test_can_scope_events_without_deliveries_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_without_deliveries(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_with_deliveries_selector_returns_empty_when_no_deliveries_exist(self):
        PaymentProviderWebhookEventFactory()

        assert not get_webhook_events_with_deliveries().exists()

    def test_with_deliveries_selector_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderWebhookEventFactory(provider=provider)
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_with_deliveries(
            provider_id=provider.pk,
        )

        assert not result.exists()

    def test_general_selector_can_filter_for_events_with_deliveries_false(self):
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_events(has_deliveries=False)

        assert list(result) == [event]


class TestGetWebhookEventsByEventType:
    def test_returns_events_matching_event_type(self):
        event = PaymentProviderWebhookEventFactory(
            event_type="payment.refunded",
        )
        PaymentProviderWebhookEventFactory(
            event_type="payment.succeeded",
        )

        result = get_webhook_events_by_event_type("payment.refunded")

        assert list(result) == [event]

    def test_can_scope_event_type_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            event_type="payment.refunded",
        )
        PaymentProviderWebhookEventFactory(
            event_type="payment.refunded",
        )

        result = get_webhook_events_by_event_type(
            "payment.refunded",
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetWebhookEventsByIdempotencyKey:
    def test_returns_events_matching_idempotency_key(self):
        first_event = PaymentProviderWebhookEventFactory(
            idempotency_key="reused-key",
        )
        second_event = PaymentProviderWebhookEventFactory(
            idempotency_key="reused-key",
        )
        PaymentProviderWebhookEventFactory(
            idempotency_key="different-key",
        )

        result = list(
            get_webhook_events_by_idempotency_key("reused-key"),
        )

        assert set(result) == {first_event, second_event}
        assert result == sorted(
            result,
            key=lambda event: event.created_at,
            reverse=True,
        )

    def test_returns_empty_queryset_for_empty_key(self):
        assert not get_webhook_events_by_idempotency_key("").exists()
        assert not get_webhook_events_by_idempotency_key(None).exists()

    def test_can_scope_idempotency_key_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            idempotency_key="provider-key",
        )
        PaymentProviderWebhookEventFactory(
            idempotency_key="provider-key",
        )

        result = get_webhook_events_by_idempotency_key(
            "provider-key",
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetWebhookEventsWithErrors:
    def test_returns_events_with_error_code_or_message(self):
        code_event = PaymentProviderWebhookEventFactory(
            failed=True,
            last_error_code="provider_timeout",
        )
        message_event = PaymentProviderWebhookEventFactory(
            failed=True,
            last_error_message="Provider did not respond.",
        )
        PaymentProviderWebhookEventFactory(failed=True)

        result = get_webhook_events_with_errors()

        assert set(result) == {code_event, message_event}

    def test_can_scope_error_events_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            failed=True,
            last_error_code="gateway_error",
        )
        PaymentProviderWebhookEventFactory(
            failed=True,
            last_error_code="gateway_error",
        )

        result = get_webhook_events_with_errors(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetRecentWebhookEvents:
    def test_returns_recent_events_in_descending_order(self):
        now = timezone.now()
        older_event = PaymentProviderWebhookEventFactory(
            occurred_at=now - timedelta(hours=2),
        )
        newer_event = PaymentProviderWebhookEventFactory(
            occurred_at=now - timedelta(hours=1),
        )
        newest_event = PaymentProviderWebhookEventFactory(
            occurred_at=now,
        )

        result = list(get_recent_webhook_events())

        assert result == [newest_event, newer_event, older_event]

    def test_applies_default_limit(self):
        PaymentProviderWebhookEventFactory.create_batch(55)

        assert get_recent_webhook_events().count() == 50

    def test_applies_custom_limit(self):
        PaymentProviderWebhookEventFactory.create_batch(5)

        assert get_recent_webhook_events(limit=2).count() == 2

    def test_none_limit_returns_all_events(self):
        PaymentProviderWebhookEventFactory.create_batch(5)

        assert get_recent_webhook_events(limit=None).count() == 5

    def test_zero_limit_returns_no_events(self):
        PaymentProviderWebhookEventFactory.create_batch(2)

        assert get_recent_webhook_events(limit=0).count() == 0

    def test_negative_limit_returns_no_events(self):
        PaymentProviderWebhookEventFactory.create_batch(2)

        assert get_recent_webhook_events(limit=-1).count() == 0

    def test_can_scope_recent_events_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_recent_webhook_events(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestDateRangeSelectors:
    def test_get_webhook_events_occurred_between_includes_boundaries(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=2)

        start_event = PaymentProviderWebhookEventFactory(
            occurred_at=start,
        )
        middle_event = PaymentProviderWebhookEventFactory(
            occurred_at=start + timedelta(days=1),
        )
        end_event = PaymentProviderWebhookEventFactory(
            occurred_at=end,
        )
        PaymentProviderWebhookEventFactory(
            occurred_at=start - timedelta(seconds=1),
        )

        result = get_webhook_events_occurred_between(start, end)

        assert set(result) == {start_event, middle_event, end_event}

    def test_occurred_between_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            occurred_at=timezone.now(),
        )
        PaymentProviderWebhookEventFactory(
            occurred_at=timezone.now(),
        )

        result = get_webhook_events_occurred_between(
            start,
            end,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_get_webhook_events_created_between_filters_creation_time(self):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)
        event = PaymentProviderWebhookEventFactory()

        result = get_webhook_events_created_between(start, end)

        assert list(result) == [event]

    def test_created_between_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_created_between(
            start,
            end,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_get_webhook_events_processed_between_filters_processed_time(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)
        matching_event = PaymentProviderWebhookEventFactory(
            processed=True,
            processed_at=timezone.now(),
        )
        PaymentProviderWebhookEventFactory(
            processed=True,
            processed_at=start - timedelta(seconds=1),
        )

        result = get_webhook_events_processed_between(start, end)

        assert list(result) == [matching_event]

    def test_processed_between_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            processed=True,
            processed_at=timezone.now(),
        )
        PaymentProviderWebhookEventFactory(
            processed=True,
            processed_at=timezone.now(),
        )

        result = get_webhook_events_processed_between(
            start,
            end,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_get_webhook_events_failed_between_filters_failure_time(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)
        matching_event = PaymentProviderWebhookEventFactory(
            failed=True,
            failed_at=timezone.now(),
        )
        PaymentProviderWebhookEventFactory(
            failed=True,
            failed_at=start - timedelta(seconds=1),
        )

        result = get_webhook_events_failed_between(start, end)

        assert list(result) == [matching_event]

    def test_failed_between_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            failed=True,
            failed_at=timezone.now(),
        )
        PaymentProviderWebhookEventFactory(
            failed=True,
            failed_at=timezone.now(),
        )

        result = get_webhook_events_failed_between(
            start,
            end,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetWebhookEventsBySource:
    def test_returns_events_from_source(self):
        event = PaymentProviderWebhookEventFactory(
            source="webhook_ingestion",
        )
        PaymentProviderWebhookEventFactory(
            source="scheduled_reconciliation",
        )

        result = get_webhook_events_by_source("webhook_ingestion")

        assert list(result) == [event]

    def test_can_scope_source_lookup_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            source="webhook_ingestion",
        )
        PaymentProviderWebhookEventFactory(
            source="webhook_ingestion",
        )

        result = get_webhook_events_by_source(
            "webhook_ingestion",
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetWebhookEventsByPayloadHash:
    def test_returns_events_matching_payload_hash(self):
        event = PaymentProviderWebhookEventFactory(
            payload={"reference": "payload-001"},
        )
        PaymentProviderWebhookEventFactory(
            payload={"reference": "payload-002"},
        )

        result = get_webhook_events_by_payload_hash(
            event.payload_hash,
        )

        assert list(result) == [event]

    def test_can_scope_payload_hash_lookup_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            payload={"reference": "shared-payload"},
        )
        PaymentProviderWebhookEventFactory(
            payload={"reference": "shared-payload"},
        )

        result = get_webhook_events_by_payload_hash(
            matching_event.payload_hash,
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]


class TestGetWebhookEventsWithDeliveryQueryset:
    def test_prefetches_deliveries(self):
        PaymentProviderWebhookEventFactory()

        queryset = get_webhook_events_with_delivery_queryset()

        prefetch_lookups = queryset._prefetch_related_lookups

        assert any(
            isinstance(lookup, Prefetch)
            and lookup.prefetch_through == "deliveries"
            for lookup in prefetch_lookups
        )

    def test_prefetches_delivery_endpoint(self):
        queryset = get_webhook_events_with_delivery_queryset()

        prefetch = next(
            lookup
            for lookup in queryset._prefetch_related_lookups
            if isinstance(lookup, Prefetch)
            and lookup.prefetch_through == "deliveries"
        )

        assert "endpoint" in prefetch.queryset.query.select_related

    def test_can_scope_prefetched_events_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        result = get_webhook_events_with_delivery_queryset(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_prefetched_deliveries_are_available_without_additional_queries(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.django.asserts.assertNumQueries(2):
            result = list(
                get_webhook_events_with_delivery_queryset(),
            )

        assert result == [event]
        assert list(event.deliveries.all()) == []


class TestGetWebhookEventsDueForProcessing:
    def test_returns_active_pending_and_failed_events_that_have_occurred(self):
        now = timezone.now()

        pending_event = PaymentProviderWebhookEventFactory(
            pending=True,
            occurred_at=now - timedelta(minutes=5),
        )
        failed_event = PaymentProviderWebhookEventFactory(
            failed=True,
            occurred_at=now - timedelta(minutes=10),
        )

        PaymentProviderWebhookEventFactory(
            processing=True,
            occurred_at=now - timedelta(minutes=5),
        )
        PaymentProviderWebhookEventFactory(
            pending=True,
            occurred_at=now + timedelta(minutes=5),
        )
        PaymentProviderWebhookEventFactory(
            processed=True,
            occurred_at=now - timedelta(minutes=5),
        )
        PaymentProviderWebhookEventFactory(
            cancelled=True,
            occurred_at=now - timedelta(minutes=5),
        )

        result = get_webhook_events_due_for_processing()

        assert set(result) == {pending_event, failed_event}

    def test_due_events_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            pending=True,
            occurred_at=timezone.now() - timedelta(minutes=1),
        )
        PaymentProviderWebhookEventFactory(
            pending=True,
            occurred_at=timezone.now() - timedelta(minutes=1),
        )

        result = get_webhook_events_due_for_processing(
            provider_id=provider.pk,
        )

        assert list(result) == [matching_event]

    def test_does_not_return_future_events(self):
        PaymentProviderWebhookEventFactory(
            pending=True,
            occurred_at=timezone.now() + timedelta(days=1),
        )

        assert not get_webhook_events_due_for_processing().exists()


class TestSelectorQueryOptimization:
    def test_base_queryset_uses_select_related_by_default(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.django.asserts.assertNumQueries(2):
            result = get_webhook_event_queryset().get(pk=event.pk)
            assert result.provider.pk == event.provider_id

    def test_unoptimized_queryset_does_not_join_provider(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.django.asserts.assertNumQueries(2):
            result = get_webhook_event_queryset(
                optimize=False,
            ).get(pk=event.pk)
            assert result.provider.pk == event.provider_id

    def test_delivery_existence_filter_uses_queryset_annotation(self):
        event = PaymentProviderWebhookEventFactory()

        queryset = get_webhook_events(
            has_deliveries=False,
        )

        assert "_has_deliveries" in queryset.query.annotations
        assert list(queryset) == [event]