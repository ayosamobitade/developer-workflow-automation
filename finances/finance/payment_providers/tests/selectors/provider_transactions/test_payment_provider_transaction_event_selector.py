from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_event_selector import (
    get_first_payment_provider_transaction_event,
    get_latest_payment_provider_transaction_event,
    get_payment_provider_transaction_critical_events,
    get_payment_provider_transaction_error_events,
    get_payment_provider_transaction_event_by_external_id,
    get_payment_provider_transaction_event_by_id,
    get_payment_provider_transaction_event_by_idempotency_key,
    get_payment_provider_transaction_event_count,
    get_payment_provider_transaction_event_counts_by_severity,
    get_payment_provider_transaction_event_counts_by_source,
    get_payment_provider_transaction_event_counts_by_type,
    get_payment_provider_transaction_event_queryset,
    get_payment_provider_transaction_events,
    get_payment_provider_transaction_events_by_severity,
    get_payment_provider_transaction_events_by_source,
    get_payment_provider_transaction_events_by_type,
    get_payment_provider_transaction_events_for_correlation,
    get_payment_provider_transaction_events_for_external_id,
    get_payment_provider_transaction_events_for_idempotency_key,
    get_payment_provider_transaction_events_for_provider,
    get_payment_provider_transaction_events_for_transaction,
    get_payment_provider_transaction_events_in_period,
    get_payment_provider_transaction_events_since,
    get_payment_provider_transaction_failure_events,
    get_payment_provider_transaction_status_events,
    get_payment_provider_transaction_success_events,
    get_payment_provider_transaction_webhook_events,
    get_recent_payment_provider_transaction_events,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_event_factory import (
    PaymentProviderTransactionEventFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderTransactionEventQueryset:
    def test_returns_transaction_events_in_default_ordering(self):
        now = timezone.now()

        later_event = PaymentProviderTransactionEventFactory(
            occurred_at=now + timedelta(minutes=2),
        )
        earlier_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=2),
        )
        middle_event = PaymentProviderTransactionEventFactory(
            occurred_at=now,
        )

        events = list(get_payment_provider_transaction_event_queryset())

        assert events.index(earlier_event) < events.index(middle_event)
        assert events.index(middle_event) < events.index(later_event)

    def test_queryset_eager_loads_related_transaction_and_status_records(self):
        event = PaymentProviderTransactionEventFactory()

        queryset_event = get_payment_provider_transaction_event_queryset().get(
            pk=event.pk,
        )

        assert queryset_event.transaction.pk == event.transaction_id
        assert queryset_event.transaction.provider.pk == event.transaction.provider_id
        assert queryset_event.transaction.status.pk == event.transaction.status_id

    def test_queryset_returns_queryset(self):
        queryset = get_payment_provider_transaction_event_queryset()

        assert hasattr(queryset, "filter")
        assert hasattr(queryset, "select_related")


class TestGetPaymentProviderTransactionEventById:
    def test_returns_event_for_existing_id(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_event_by_id(event.pk)

        assert result == event

    def test_returns_none_for_unknown_id(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_event_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None
        assert result != event


class TestGetPaymentProviderTransactionEventByExternalId:
    def test_returns_matching_event(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="provider-event-123",
        )

        result = get_payment_provider_transaction_event_by_external_id(
            event.transaction_id,
            event.source,
            "provider-event-123",
        )

        assert result == event

    def test_returns_none_for_unknown_external_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="provider-event-123",
        )

        result = get_payment_provider_transaction_event_by_external_id(
            event.transaction_id,
            event.source,
            "unknown-event",
        )

        assert result is None

    def test_returns_none_for_empty_external_id(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_event_by_external_id(
            event.transaction_id,
            event.source,
            "",
        )

        assert result is None


class TestGetPaymentProviderTransactionEventByIdempotencyKey:
    def test_returns_matching_event(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="event-idempotency-123",
        )

        result = get_payment_provider_transaction_event_by_idempotency_key(
            event.transaction_id,
            "event-idempotency-123",
        )

        assert result == event

    def test_returns_none_for_unknown_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="event-idempotency-123",
        )

        result = get_payment_provider_transaction_event_by_idempotency_key(
            event.transaction_id,
            "unknown-key",
        )

        assert result is None

    def test_returns_none_for_empty_key(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_event_by_idempotency_key(
            event.transaction_id,
            "",
        )

        assert result is None


class TestGetPaymentProviderTransactionEvents:
    def test_returns_all_events_when_no_filters_are_supplied(self):
        events = PaymentProviderTransactionEventFactory.create_batch(3)

        result = get_payment_provider_transaction_events()

        assert set(result) >= set(events)

    def test_filters_by_transaction_instance(self):
        first_event = PaymentProviderTransactionEventFactory()
        second_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            transaction=first_event.transaction,
        )

        assert first_event in result
        assert second_event not in result

    def test_filters_by_transaction_id(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            transaction_id=event.transaction_id,
        )

        assert event in result
        assert other_event not in result

    def test_filters_by_provider_instance(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            provider=event.transaction.provider,
        )

        assert event in result
        if other_event.transaction.provider_id != event.transaction.provider_id:
            assert other_event not in result

    def test_filters_by_provider_id(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            provider_id=event.transaction.provider_id,
        )

        assert event in result
        if other_event.transaction.provider_id != event.transaction.provider_id:
            assert other_event not in result

    def test_filters_by_single_event_type(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        result = get_payment_provider_transaction_events(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )

        assert list(result) == [event]

    def test_filters_by_multiple_event_types(self):
        webhook_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )
        failed_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        result = get_payment_provider_transaction_events(
            event_types=[
                PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
                PaymentProviderTransactionEvent.EventType.FAILED,
            ],
        )

        assert set(result) == {webhook_event, failed_event}

    def test_filters_by_severity(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.INFO,
        )

        result = get_payment_provider_transaction_events(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )

        assert list(result) == [event]

    def test_filters_by_multiple_severities(self):
        warning_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        error_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.INFO,
        )

        result = get_payment_provider_transaction_events(
            severities=[
                PaymentProviderTransactionEvent.Severity.WARNING,
                PaymentProviderTransactionEvent.Severity.ERROR,
            ],
        )

        assert set(result) == {warning_event, error_event}

    def test_filters_by_source(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = get_payment_provider_transaction_events(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        assert list(result) == [event]

    def test_filters_by_multiple_sources(self):
        provider_event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        webhook_event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = get_payment_provider_transaction_events(
            sources=[
                PaymentProviderTransactionEvent.Source.PROVIDER,
                PaymentProviderTransactionEvent.Source.WEBHOOK,
            ],
        )

        assert set(result) == {provider_event, webhook_event}

    def test_filters_by_external_event_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="external-event-456",
        )
        PaymentProviderTransactionEventFactory(
            external_event_id="external-event-789",
        )

        result = get_payment_provider_transaction_events(
            external_event_id="external-event-456",
        )

        assert list(result) == [event]

    def test_filters_by_correlation_id(self):
        event = PaymentProviderTransactionEventFactory(
            correlation_id="correlation-456",
        )
        PaymentProviderTransactionEventFactory(
            correlation_id="correlation-789",
        )

        result = get_payment_provider_transaction_events(
            correlation_id="correlation-456",
        )

        assert list(result) == [event]

    def test_filters_by_idempotency_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="idempotency-456",
        )
        PaymentProviderTransactionEventFactory(
            idempotency_key="idempotency-789",
        )

        result = get_payment_provider_transaction_events(
            idempotency_key="idempotency-456",
        )

        assert list(result) == [event]

    def test_filters_by_occurred_after_inclusively(self):
        boundary = timezone.now()
        event = PaymentProviderTransactionEventFactory(
            occurred_at=boundary,
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=boundary - timedelta(seconds=1),
        )

        result = get_payment_provider_transaction_events(
            occurred_after=boundary,
        )

        assert event in result
        assert all(item.occurred_at >= boundary for item in result)

    def test_filters_by_occurred_before_inclusively(self):
        boundary = timezone.now()
        event = PaymentProviderTransactionEventFactory(
            occurred_at=boundary,
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=boundary + timedelta(seconds=1),
        )

        result = get_payment_provider_transaction_events(
            occurred_before=boundary,
        )

        assert event in result
        assert all(item.occurred_at <= boundary for item in result)

    def test_filters_by_created_after(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            created_after=event.created_at,
        )

        assert event in result

    def test_filters_by_created_before(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            created_before=event.created_at,
        )

        assert event in result

    def test_filters_by_metadata_values(self):
        event = PaymentProviderTransactionEventFactory(
            metadata={
                "gateway": "example-gateway",
                "attempt": 2,
            },
        )
        PaymentProviderTransactionEventFactory(
            metadata={
                "gateway": "another-gateway",
                "attempt": 1,
            },
        )

        result = get_payment_provider_transaction_events(
            metadata_filters={"gateway": "example-gateway"},
        )

        assert list(result) == [event]

    def test_filters_error_events(self):
        error_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        critical_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )

        result = get_payment_provider_transaction_events(is_error=True)

        assert set(result) == {error_event, critical_event}

    def test_excludes_error_events_when_is_error_is_false(self):
        warning_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )

        result = get_payment_provider_transaction_events(is_error=False)

        assert warning_event in result
        assert all(
            event.severity
            not in {
                PaymentProviderTransactionEvent.Severity.ERROR,
                PaymentProviderTransactionEvent.Severity.CRITICAL,
            }
            for event in result
        )

    def test_filters_critical_events(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )

        result = get_payment_provider_transaction_events(is_critical=True)

        assert list(result) == [event]

    def test_excludes_critical_events_when_is_critical_is_false(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )

        result = get_payment_provider_transaction_events(is_critical=False)

        assert event in result
        assert all(
            item.severity != PaymentProviderTransactionEvent.Severity.CRITICAL
            for item in result
        )

    def test_filters_webhook_events(self):
        received_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )
        processed_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        result = get_payment_provider_transaction_events(
            is_webhook_event=True,
        )

        assert set(result) == {received_event, processed_event}

    def test_excludes_webhook_events_when_filter_is_false(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )

        result = get_payment_provider_transaction_events(
            is_webhook_event=False,
        )

        assert event in result
        assert all(
            item.event_type
            not in {
                PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
                PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
            }
            for item in result
        )

    def test_filters_provider_generated_events(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = get_payment_provider_transaction_events(
            is_provider_generated=True,
        )

        assert list(result) == [event]

    def test_excludes_provider_generated_events_when_filter_is_false(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        result = get_payment_provider_transaction_events(
            is_provider_generated=False,
        )

        assert event in result
        assert all(
            item.source != PaymentProviderTransactionEvent.Source.PROVIDER
            for item in result
        )

    def test_filters_platform_generated_events(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        result = get_payment_provider_transaction_events(
            is_platform_generated=True,
        )

        assert list(result) == [event]

    def test_excludes_platform_generated_events_when_filter_is_false(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = get_payment_provider_transaction_events(
            is_platform_generated=False,
        )

        assert event in result
        assert all(
            item.source != PaymentProviderTransactionEvent.Source.PLATFORM
            for item in result
        )

    def test_searches_event_name_case_insensitively(self):
        event = PaymentProviderTransactionEventFactory(
            name="Provider Settlement Confirmed",
        )
        PaymentProviderTransactionEventFactory(
            name="Webhook Received",
        )

        result = get_payment_provider_transaction_events(
            search="settlement",
        )

        assert list(result) == [event]

    def test_searches_event_description(self):
        event = PaymentProviderTransactionEventFactory(
            description="The payment provider accepted the transaction.",
        )
        PaymentProviderTransactionEventFactory(
            description="A webhook was received.",
        )

        result = get_payment_provider_transaction_events(
            search="accepted the transaction",
        )

        assert list(result) == [event]

    def test_searches_external_event_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="gateway-settlement-identifier",
        )
        PaymentProviderTransactionEventFactory(
            external_event_id="other-identifier",
        )

        result = get_payment_provider_transaction_events(
            search="settlement-identifier",
        )

        assert list(result) == [event]

    def test_searches_correlation_id(self):
        event = PaymentProviderTransactionEventFactory(
            correlation_id="request-correlation-abc",
        )
        PaymentProviderTransactionEventFactory(
            correlation_id="request-correlation-xyz",
        )

        result = get_payment_provider_transaction_events(
            search="abc",
        )

        assert list(result) == [event]

    def test_searches_idempotency_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="unique-payment-request-key",
        )
        PaymentProviderTransactionEventFactory(
            idempotency_key="another-request-key",
        )

        result = get_payment_provider_transaction_events(
            search="unique-payment-request",
        )

        assert list(result) == [event]

    def test_searches_transaction_reference(self):
        event = PaymentProviderTransactionEventFactory()
        matching_reference = event.transaction.reference

        result = get_payment_provider_transaction_events(
            search=matching_reference,
        )

        assert event in result

    def test_applies_multiple_filters_together(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            correlation_id="combined-filter-correlation",
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
            severity=PaymentProviderTransactionEvent.Severity.INFO,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            correlation_id="combined-filter-correlation",
        )

        result = get_payment_provider_transaction_events(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            correlation_id="combined-filter-correlation",
        )

        assert list(result) == [event]

    def test_ignores_unsupported_ordering_fields(self):
        event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events(
            ordering=["unsupported_field"],
        )

        assert event in result

    def test_applies_supported_custom_ordering(self):
        now = timezone.now()
        older_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=2),
        )
        newer_event = PaymentProviderTransactionEventFactory(
            occurred_at=now + timedelta(minutes=2),
        )

        result = list(
            get_payment_provider_transaction_events(
                ordering=["-occurred_at"],
            )
        )

        assert result.index(newer_event) < result.index(older_event)

    def test_ignores_unsupported_ordering_when_mixed_with_supported_fields(self):
        now = timezone.now()
        older_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=2),
        )
        newer_event = PaymentProviderTransactionEventFactory(
            occurred_at=now + timedelta(minutes=2),
        )

        result = list(
            get_payment_provider_transaction_events(
                ordering=["unsupported_field", "-occurred_at"],
            )
        )

        assert result.index(newer_event) < result.index(older_event)


class TestPaymentProviderTransactionEventConvenienceSelectors:
    def test_get_events_for_transaction_accepts_model_instance(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events_for_transaction(
            event.transaction,
        )

        assert event in result
        assert other_event not in result

    def test_get_events_for_transaction_accepts_primary_key(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events_for_transaction(
            event.transaction_id,
        )

        assert event in result
        assert other_event not in result

    def test_get_events_for_transaction_passes_additional_filters(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )
        PaymentProviderTransactionEventFactory(
            transaction=event.transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        result = get_payment_provider_transaction_events_for_transaction(
            event.transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert list(result) == [event]

    def test_get_events_for_provider_accepts_model_instance(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events_for_provider(
            event.transaction.provider,
        )

        assert event in result
        if other_event.transaction.provider_id != event.transaction.provider_id:
            assert other_event not in result

    def test_get_events_for_provider_accepts_primary_key(self):
        event = PaymentProviderTransactionEventFactory()
        other_event = PaymentProviderTransactionEventFactory()

        result = get_payment_provider_transaction_events_for_provider(
            event.transaction.provider_id,
        )

        assert event in result
        if other_event.transaction.provider_id != event.transaction.provider_id:
            assert other_event not in result

    def test_get_events_by_type(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.RETRY_ATTEMPTED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        result = get_payment_provider_transaction_events_by_type(
            PaymentProviderTransactionEvent.EventType.RETRY_ATTEMPTED,
        )

        assert list(result) == [event]

    def test_get_events_by_severity(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.INFO,
        )

        result = get_payment_provider_transaction_events_by_severity(
            PaymentProviderTransactionEvent.Severity.CRITICAL,
        )

        assert list(result) == [event]

    def test_get_events_by_source(self):
        event = PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.CUSTOMER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = get_payment_provider_transaction_events_by_source(
            PaymentProviderTransactionEvent.Source.CUSTOMER,
        )

        assert list(result) == [event]

    def test_get_events_referencing_status(self):
        event = PaymentProviderTransactionEventFactory()
        status = event.transaction.status

        event.previous_status = status
        event.save(update_fields=None)

        result = get_payment_provider_transaction_status_events(status.pk)

        assert event in result

    def test_get_webhook_events(self):
        received_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        )
        processed_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        result = get_payment_provider_transaction_webhook_events()

        assert set(result) == {received_event, processed_event}

    def test_get_error_events(self):
        error_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        critical_event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )

        result = get_payment_provider_transaction_error_events()

        assert set(result) == {error_event, critical_event}

    def test_get_critical_events(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )

        result = get_payment_provider_transaction_critical_events()

        assert list(result) == [event]

    def test_get_success_events(self):
        completed_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.COMPLETED,
        )
        refunded_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.REFUNDED,
        )
        reversed_event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.REVERSED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        result = get_payment_provider_transaction_success_events()

        assert set(result) == {
            completed_event,
            refunded_event,
            reversed_event,
        }

    def test_get_failure_events(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.COMPLETED,
        )

        result = get_payment_provider_transaction_failure_events()

        assert list(result) == [event]

    def test_get_events_in_period_includes_both_boundaries(self):
        start = timezone.now()
        end = start + timedelta(hours=1)

        start_event = PaymentProviderTransactionEventFactory(
            occurred_at=start,
        )
        middle_event = PaymentProviderTransactionEventFactory(
            occurred_at=start + timedelta(minutes=30),
        )
        end_event = PaymentProviderTransactionEventFactory(
            occurred_at=end,
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=start - timedelta(seconds=1),
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=end + timedelta(seconds=1),
        )

        result = get_payment_provider_transaction_events_in_period(
            start,
            end,
        )

        assert set(result) == {start_event, middle_event, end_event}

    def test_get_events_in_period_returns_empty_queryset_for_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(minutes=1)
        PaymentProviderTransactionEventFactory(
            occurred_at=start,
        )

        result = get_payment_provider_transaction_events_in_period(
            start,
            end,
        )

        assert result.count() == 0

    def test_get_recent_events_returns_most_recent_first(self):
        now = timezone.now()
        oldest_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=3),
        )
        newest_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=1),
        )
        middle_event = PaymentProviderTransactionEventFactory(
            occurred_at=now - timedelta(minutes=2),
        )

        result = list(get_recent_payment_provider_transaction_events())

        assert result.index(newest_event) < result.index(middle_event)
        assert result.index(middle_event) < result.index(oldest_event)

    def test_get_recent_events_respects_limit(self):
        events = [
            PaymentProviderTransactionEventFactory(
                occurred_at=timezone.now() + timedelta(minutes=index),
            )
            for index in range(3)
        ]

        result = get_recent_payment_provider_transaction_events(limit=2)

        assert len(result) == 2
        assert set(result).issubset(set(events))

    @pytest.mark.parametrize("limit", [0, -1])
    def test_get_recent_events_returns_empty_queryset_for_non_positive_limit(
        self,
        limit,
    ):
        PaymentProviderTransactionEventFactory()

        result = get_recent_payment_provider_transaction_events(limit=limit)

        assert result.count() == 0

    def test_get_recent_events_returns_empty_queryset_for_none_limit(self):
        PaymentProviderTransactionEventFactory()

        result = get_recent_payment_provider_transaction_events(limit=None)

        assert result.count() == 0

    def test_get_latest_event_for_transaction(self):
        transaction = PaymentProviderTransactionEventFactory().transaction
        older_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            occurred_at=timezone.now() - timedelta(minutes=2),
        )
        latest_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            occurred_at=timezone.now(),
        )

        result = get_latest_payment_provider_transaction_event(transaction)

        assert result == latest_event
        assert result != older_event

    def test_get_latest_event_can_filter_by_event_type(self):
        transaction = PaymentProviderTransactionEventFactory().transaction
        PaymentProviderTransactionEventFactory(
            transaction=transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            occurred_at=timezone.now(),
        )
        matching_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            occurred_at=timezone.now() + timedelta(minutes=1),
        )

        result = get_latest_payment_provider_transaction_event(
            transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert result == matching_event

    def test_get_latest_event_returns_none_when_no_events_match(self):
        transaction = PaymentProviderTransactionEventFactory().transaction

        result = get_latest_payment_provider_transaction_event(
            transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert result is None

    def test_get_first_event_for_transaction(self):
        transaction = PaymentProviderTransactionEventFactory().transaction
        earliest_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            occurred_at=timezone.now() - timedelta(minutes=2),
        )
        later_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            occurred_at=timezone.now(),
        )

        result = get_first_payment_provider_transaction_event(transaction)

        assert result == earliest_event
        assert result != later_event

    def test_get_first_event_can_filter_by_event_type(self):
        transaction = PaymentProviderTransactionEventFactory().transaction
        PaymentProviderTransactionEventFactory(
            transaction=transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            occurred_at=timezone.now(),
        )
        matching_event = PaymentProviderTransactionEventFactory(
            transaction=transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            occurred_at=timezone.now() + timedelta(minutes=1),
        )

        result = get_first_payment_provider_transaction_event(
            transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert result == matching_event

    def test_get_first_event_returns_none_when_no_events_match(self):
        transaction = PaymentProviderTransactionEventFactory().transaction

        result = get_first_payment_provider_transaction_event(
            transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert result is None


class TestPaymentProviderTransactionEventAggregations:
    def test_counts_events_matching_filters(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        result = get_payment_provider_transaction_event_count(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        assert result == 1
        assert event.event_type == PaymentProviderTransactionEvent.EventType.CREATED

    def test_counts_events_by_type(self):
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        result = list(
            get_payment_provider_transaction_event_counts_by_type()
        )

        counts = {
            item["event_type"]: item["total"]
            for item in result
        }

        assert counts[PaymentProviderTransactionEvent.EventType.CREATED] == 2
        assert counts[PaymentProviderTransactionEvent.EventType.FAILED] == 1

    def test_counts_events_by_severity(self):
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )

        result = list(
            get_payment_provider_transaction_event_counts_by_severity()
        )

        counts = {
            item["severity"]: item["total"]
            for item in result
        }

        assert counts[PaymentProviderTransactionEvent.Severity.WARNING] == 2
        assert counts[PaymentProviderTransactionEvent.Severity.ERROR] == 1

    def test_counts_events_by_source(self):
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
        )

        result = list(
            get_payment_provider_transaction_event_counts_by_source()
        )

        counts = {
            item["source"]: item["total"]
            for item in result
        }

        assert counts[PaymentProviderTransactionEvent.Source.PROVIDER] == 2
        assert counts[PaymentProviderTransactionEvent.Source.PLATFORM] == 1

    def test_type_counts_can_be_scoped_to_transaction(self):
        event = PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        PaymentProviderTransactionEventFactory(
            transaction=event.transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )
        PaymentProviderTransactionEventFactory(
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        result = list(
            get_payment_provider_transaction_event_counts_by_type(
                transaction_id=event.transaction_id,
            )
        )

        counts = {
            item["event_type"]: item["total"]
            for item in result
        }

        assert counts == {
            PaymentProviderTransactionEvent.EventType.CREATED: 1,
            PaymentProviderTransactionEvent.EventType.FAILED: 1,
        }

    def test_severity_counts_can_be_scoped_to_provider(self):
        event = PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        PaymentProviderTransactionEventFactory(
            transaction=event.transaction,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
        )
        PaymentProviderTransactionEventFactory(
            severity=PaymentProviderTransactionEvent.Severity.INFO,
        )

        result = list(
            get_payment_provider_transaction_event_counts_by_severity(
                provider_id=event.transaction.provider_id,
            )
        )

        counts = {
            item["severity"]: item["total"]
            for item in result
        }

        assert counts[PaymentProviderTransactionEvent.Severity.ERROR] == 1
        assert counts[PaymentProviderTransactionEvent.Severity.WARNING] == 1


class TestPaymentProviderTransactionEventTimeAndIdentifierSelectors:
    def test_get_events_since_uses_supplied_timestamp(self):
        since = timezone.now()
        recent_event = PaymentProviderTransactionEventFactory(
            occurred_at=since + timedelta(seconds=1),
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=since - timedelta(seconds=1),
        )

        result = get_payment_provider_transaction_events_since(since)

        assert list(result) == [recent_event]

    def test_get_events_since_defaults_to_current_time(self):
        future_event = PaymentProviderTransactionEventFactory(
            occurred_at=timezone.now() + timedelta(minutes=1),
        )
        PaymentProviderTransactionEventFactory(
            occurred_at=timezone.now() - timedelta(minutes=1),
        )

        result = get_payment_provider_transaction_events_since()

        assert future_event in result
        assert all(
            event.occurred_at >= timezone.now()
            for event in result
        )

    def test_get_events_for_correlation(self):
        event = PaymentProviderTransactionEventFactory(
            correlation_id="shared-correlation-id",
        )
        matching_event = PaymentProviderTransactionEventFactory(
            correlation_id="shared-correlation-id",
        )
        PaymentProviderTransactionEventFactory(
            correlation_id="different-correlation-id",
        )

        result = get_payment_provider_transaction_events_for_correlation(
            "shared-correlation-id",
        )

        assert set(result) == {event, matching_event}

    def test_get_events_for_empty_correlation_returns_empty_queryset(self):
        PaymentProviderTransactionEventFactory(
            correlation_id="existing-correlation-id",
        )

        result = get_payment_provider_transaction_events_for_correlation("")

        assert result.count() == 0

    def test_get_events_for_external_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
        )
        matching_event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
        )
        PaymentProviderTransactionEventFactory(
            external_event_id="different-external-id",
        )

        result = get_payment_provider_transaction_events_for_external_id(
            "shared-external-id",
        )

        assert set(result) == {event, matching_event}

    def test_get_events_for_external_id_can_filter_by_source(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )
        PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
        )

        result = get_payment_provider_transaction_events_for_external_id(
            "shared-external-id",
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        assert list(result) == [event]

    def test_get_events_for_external_id_can_filter_by_provider(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
        )
        other_event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-id",
        )

        result = get_payment_provider_transaction_events_for_external_id(
            "shared-external-id",
            provider_id=event.transaction.provider_id,
        )

        assert event in result
        if other_event.transaction.provider_id != event.transaction.provider_id:
            assert other_event not in result

    def test_get_events_for_empty_external_id_returns_empty_queryset(self):
        PaymentProviderTransactionEventFactory(
            external_event_id="existing-external-id",
        )

        result = get_payment_provider_transaction_events_for_external_id("")

        assert result.count() == 0

    def test_get_events_for_idempotency_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="shared-idempotency-key",
        )
        matching_event = PaymentProviderTransactionEventFactory(
            idempotency_key="shared-idempotency-key",
        )
        PaymentProviderTransactionEventFactory(
            idempotency_key="different-idempotency-key",
        )

        result = get_payment_provider_transaction_events_for_idempotency_key(
            "shared-idempotency-key",
        )

        assert set(result) == {event, matching_event}

    def test_get_events_for_empty_idempotency_key_returns_empty_queryset(self):
        PaymentProviderTransactionEventFactory(
            idempotency_key="existing-idempotency-key",
        )

        result = get_payment_provider_transaction_events_for_idempotency_key("")

        assert result.count() == 0