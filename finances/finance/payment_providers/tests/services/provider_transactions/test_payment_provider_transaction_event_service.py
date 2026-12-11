from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)
from core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_event_service import (
    create_payment_provider_transaction_event,
    delete_payment_provider_transaction_event,
    get_or_create_payment_provider_transaction_event,
    get_payment_provider_transaction_event,
    get_payment_provider_transaction_event_history,
    record_payment_provider_transaction_completion,
    record_payment_provider_transaction_event,
    record_payment_provider_transaction_failure,
    record_payment_provider_transaction_provider_event,
    record_payment_provider_transaction_status_change,
    record_payment_provider_transaction_webhook_event,
    update_payment_provider_transaction_event,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_transaction():
    return PaymentProviderTransactionFactory()


class TestCreatePaymentProviderTransactionEvent:
    def test_creates_event_with_required_fields(self, payment_transaction):
        event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        assert event.pk is not None
        assert event.transaction == payment_transaction
        assert event.event_type == PaymentProviderTransactionEvent.EventType.CREATED
        assert event.severity == PaymentProviderTransactionEvent.Severity.INFO
        assert event.source == PaymentProviderTransactionEvent.Source.PLATFORM
        assert event.metadata == {}
        assert PaymentProviderTransactionEvent.objects.filter(pk=event.pk).exists()

    def test_creates_event_with_all_optional_fields(self, payment_transaction):
        occurred_at = timezone.now() - timedelta(minutes=5)
        metadata = {"provider_reference": "provider-ref-123", "attempt": 1}

        event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
            name=" Provider response ",
            description=" Response received ",
            external_event_id=" external-event-123 ",
            correlation_id=" correlation-123 ",
            idempotency_key=" idempotency-123 ",
            occurred_at=occurred_at,
            metadata=metadata,
        )

        assert event.name == "Provider response"
        assert event.description == "Response received"
        assert event.external_event_id == "external-event-123"
        assert event.correlation_id == "correlation-123"
        assert event.idempotency_key == "idempotency-123"
        assert event.occurred_at == occurred_at
        assert event.metadata == metadata
        assert event.severity == PaymentProviderTransactionEvent.Severity.WARNING
        assert event.source == PaymentProviderTransactionEvent.Source.PROVIDER

    def test_normalizes_optional_identifiers(self, payment_transaction):
        event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            external_event_id="  external-123  ",
            correlation_id="  correlation-123  ",
            idempotency_key="  idempotency-123  ",
        )

        assert event.external_event_id == "external-123"
        assert event.correlation_id == "correlation-123"
        assert event.idempotency_key == "idempotency-123"

    def test_none_metadata_defaults_to_empty_dictionary(self, payment_transaction):
        event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            metadata=None,
        )

        assert event.metadata == {}

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_event(
                transaction=None,
                event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            )

        assert "transaction" in exc_info.value.message_dict

    def test_propagates_model_validation_errors(self, payment_transaction):
        with pytest.raises(ValidationError):
            create_payment_provider_transaction_event(
                transaction=payment_transaction,
                event_type="invalid-event-type",
            )

    def test_rejects_invalid_metadata(self, payment_transaction):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_transaction_event(
                transaction=payment_transaction,
                event_type=PaymentProviderTransactionEvent.EventType.CREATED,
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_persists_supplied_occurred_at(self, payment_transaction):
        occurred_at = timezone.now() - timedelta(days=1)

        event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            occurred_at=occurred_at,
        )

        event.refresh_from_db()
        assert event.occurred_at == occurred_at


class TestRecordPaymentProviderTransactionEvent:
    def test_records_new_event(self, payment_transaction):
        event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.INITIATED,
            name="Transaction initiated",
        )

        assert event.pk is not None
        assert event.transaction == payment_transaction
        assert event.event_type == PaymentProviderTransactionEvent.EventType.INITIATED

    def test_reuses_event_matching_idempotency_key(self, payment_transaction):
        existing = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="request-123",
        )

        result = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            idempotency_key=" request-123 ",
            name="A different payload",
        )

        assert result.pk == existing.pk
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 1

    def test_idempotency_key_match_takes_precedence_over_external_id(
        self,
        payment_transaction,
    ):
        existing = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="shared-key",
            external_event_id="first-external-id",
        )

        result = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            idempotency_key="shared-key",
            external_event_id="second-external-id",
        )

        assert result.pk == existing.pk
        assert result.external_event_id == "first-external-id"

    def test_reuses_event_matching_transaction_source_and_external_id(
        self,
        payment_transaction,
    ):
        existing = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            external_event_id="webhook-123",
        )

        result = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            external_event_id=" webhook-123 ",
        )

        assert result.pk == existing.pk
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 1

    def test_external_id_does_not_deduplicate_across_sources(
        self,
        payment_transaction,
    ):
        provider_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED,
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
            external_event_id="external-123",
        )

        platform_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            source=PaymentProviderTransactionEvent.Source.PLATFORM,
            external_event_id="external-123",
        )

        assert provider_event.pk != platform_event.pk
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 2

    def test_same_deduplication_key_is_scoped_to_transaction(
        self,
        payment_transaction,
    ):
        another_transaction = PaymentProviderTransactionFactory()

        first_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="transaction-scoped-key",
        )
        second_event = record_payment_provider_transaction_event(
            transaction=another_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="transaction-scoped-key",
        )

        assert first_event.pk != second_event.pk
        assert first_event.transaction_id != second_event.transaction_id

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            record_payment_provider_transaction_event(
                transaction=None,
                event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            )

        assert "transaction" in exc_info.value.message_dict

    def test_does_not_deduplicate_when_identifiers_are_blank(
        self,
        payment_transaction,
    ):
        first_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )
        second_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.INITIATED,
        )

        assert first_event.pk != second_event.pk
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 2

    def test_propagates_integrity_error_when_no_duplicate_can_be_found(
        self,
        payment_transaction,
    ):
        with (
            patch(
                "core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_event_service._get_existing_event",
                return_value=None,
            ),
            patch(
                "core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_event_service.create_payment_provider_transaction_event",
                side_effect=IntegrityError("database constraint failure"),
            ),
        ):
            with pytest.raises(IntegrityError):
                record_payment_provider_transaction_event(
                    transaction=payment_transaction,
                    event_type=PaymentProviderTransactionEvent.EventType.CREATED,
                    idempotency_key="concurrent-request",
                )


class TestRecordPaymentProviderTransactionStatusChange:
    def test_records_status_change_with_previous_status(
        self,
        payment_transaction,
    ):
        event = record_payment_provider_transaction_status_change(
            transaction=payment_transaction,
            previous_status=payment_transaction.status,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.STATUS_CHANGED
        assert event.previous_status == payment_transaction.status
        assert event.new_status is None

    def test_records_status_change_with_new_status(
        self,
        payment_transaction,
    ):
        event = record_payment_provider_transaction_status_change(
            transaction=payment_transaction,
            new_status=payment_transaction.status,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.STATUS_CHANGED
        assert event.previous_status is None
        assert event.new_status == payment_transaction.status

    def test_rejects_status_change_without_statuses(self, payment_transaction):
        with pytest.raises(ValidationError) as exc_info:
            record_payment_provider_transaction_status_change(
                transaction=payment_transaction,
            )

        assert "event_type" in exc_info.value.message_dict

    def test_passes_event_options_to_recording_service(
        self,
        payment_transaction,
    ):
        occurred_at = timezone.now() - timedelta(minutes=10)
        metadata = {"source": "reconciliation"}

        event = record_payment_provider_transaction_status_change(
            transaction=payment_transaction,
            previous_status=payment_transaction.status,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            source=PaymentProviderTransactionEvent.Source.ADMIN,
            name="Manual status review",
            description="Status reviewed by an administrator",
            external_event_id="status-event-123",
            correlation_id="status-correlation-123",
            idempotency_key="status-idempotency-123",
            occurred_at=occurred_at,
            metadata=metadata,
        )

        assert event.severity == PaymentProviderTransactionEvent.Severity.WARNING
        assert event.source == PaymentProviderTransactionEvent.Source.ADMIN
        assert event.name == "Manual status review"
        assert event.external_event_id == "status-event-123"
        assert event.correlation_id == "status-correlation-123"
        assert event.idempotency_key == "status-idempotency-123"
        assert event.occurred_at == occurred_at
        assert event.metadata == metadata


class TestRecordPaymentProviderTransactionWebhookEvent:
    def test_records_webhook_received_by_default(self, payment_transaction):
        event = record_payment_provider_transaction_webhook_event(
            transaction=payment_transaction,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED
        assert event.source == PaymentProviderTransactionEvent.Source.WEBHOOK

    def test_records_webhook_processed_when_processed_is_true(
        self,
        payment_transaction,
    ):
        event = record_payment_provider_transaction_webhook_event(
            transaction=payment_transaction,
            processed=True,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED
        assert event.source == PaymentProviderTransactionEvent.Source.WEBHOOK

    def test_records_webhook_details(self, payment_transaction):
        metadata = {"delivery_attempt": 2}

        event = record_payment_provider_transaction_webhook_event(
            transaction=payment_transaction,
            processed=True,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            name="Webhook delivery",
            description="Provider webhook successfully processed",
            external_event_id="webhook-event-123",
            correlation_id="webhook-correlation-123",
            idempotency_key="webhook-idempotency-123",
            metadata=metadata,
        )

        assert event.severity == PaymentProviderTransactionEvent.Severity.WARNING
        assert event.name == "Webhook delivery"
        assert event.description == "Provider webhook successfully processed"
        assert event.external_event_id == "webhook-event-123"
        assert event.correlation_id == "webhook-correlation-123"
        assert event.idempotency_key == "webhook-idempotency-123"
        assert event.metadata == metadata

    def test_reuses_duplicate_webhook_event(self, payment_transaction):
        first_event = record_payment_provider_transaction_webhook_event(
            transaction=payment_transaction,
            external_event_id="webhook-duplicate-123",
        )

        second_event = record_payment_provider_transaction_webhook_event(
            transaction=payment_transaction,
            processed=True,
            external_event_id="webhook-duplicate-123",
        )

        assert second_event.pk == first_event.pk
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 1


class TestRecordPaymentProviderTransactionProviderEvent:
    def test_records_event_with_provider_source(self, payment_transaction):
        event = record_payment_provider_transaction_provider_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED,
        )

        assert event.source == PaymentProviderTransactionEvent.Source.PROVIDER
        assert event.event_type == PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED

    def test_records_provider_event_details(self, payment_transaction):
        event = record_payment_provider_transaction_provider_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_REQUEST_SENT,
            severity=PaymentProviderTransactionEvent.Severity.DEBUG,
            name="Provider request",
            description="Payment request sent to provider",
            external_event_id="provider-event-123",
            correlation_id="provider-correlation-123",
            idempotency_key="provider-idempotency-123",
            metadata={"request_type": "charge"},
        )

        assert event.source == PaymentProviderTransactionEvent.Source.PROVIDER
        assert event.severity == PaymentProviderTransactionEvent.Severity.DEBUG
        assert event.name == "Provider request"
        assert event.external_event_id == "provider-event-123"
        assert event.correlation_id == "provider-correlation-123"
        assert event.idempotency_key == "provider-idempotency-123"
        assert event.metadata == {"request_type": "charge"}

    def test_provider_event_is_idempotent(self, payment_transaction):
        first_event = record_payment_provider_transaction_provider_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED,
            idempotency_key="provider-request-123",
        )

        second_event = record_payment_provider_transaction_provider_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.PROVIDER_RESPONSE_RECEIVED,
            idempotency_key="provider-request-123",
        )

        assert second_event.pk == first_event.pk


class TestRecordPaymentProviderTransactionFailure:
    def test_records_failure_event(self, payment_transaction):
        event = record_payment_provider_transaction_failure(
            transaction=payment_transaction,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.FAILED
        assert event.severity == PaymentProviderTransactionEvent.Severity.ERROR
        assert event.source == PaymentProviderTransactionEvent.Source.PLATFORM

    def test_records_failure_with_custom_options(self, payment_transaction):
        event = record_payment_provider_transaction_failure(
            transaction=payment_transaction,
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL,
            source=PaymentProviderTransactionEvent.Source.SYSTEM,
            name="Provider failure",
            description="The payment provider rejected the transaction",
            external_event_id="failure-123",
            correlation_id="failure-correlation-123",
            idempotency_key="failure-idempotency-123",
            metadata={"failure_code": "DECLINED"},
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.FAILED
        assert event.severity == PaymentProviderTransactionEvent.Severity.CRITICAL
        assert event.source == PaymentProviderTransactionEvent.Source.SYSTEM
        assert event.name == "Provider failure"
        assert event.external_event_id == "failure-123"
        assert event.correlation_id == "failure-correlation-123"
        assert event.idempotency_key == "failure-idempotency-123"
        assert event.metadata == {"failure_code": "DECLINED"}

    def test_failure_event_is_idempotent(self, payment_transaction):
        first_event = record_payment_provider_transaction_failure(
            transaction=payment_transaction,
            idempotency_key="failure-request-123",
        )

        second_event = record_payment_provider_transaction_failure(
            transaction=payment_transaction,
            idempotency_key="failure-request-123",
        )

        assert second_event.pk == first_event.pk


class TestRecordPaymentProviderTransactionCompletion:
    def test_records_completion_event(self, payment_transaction):
        event = record_payment_provider_transaction_completion(
            transaction=payment_transaction,
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.COMPLETED
        assert event.severity == PaymentProviderTransactionEvent.Severity.INFO
        assert event.source == PaymentProviderTransactionEvent.Source.PLATFORM

    def test_records_completion_with_custom_options(self, payment_transaction):
        event = record_payment_provider_transaction_completion(
            transaction=payment_transaction,
            severity=PaymentProviderTransactionEvent.Severity.WARNING,
            source=PaymentProviderTransactionEvent.Source.ADMIN,
            name="Payment completion confirmed",
            description="Completion confirmed during reconciliation",
            external_event_id="completion-123",
            correlation_id="completion-correlation-123",
            idempotency_key="completion-idempotency-123",
            metadata={"reconciled": True},
        )

        assert event.event_type == PaymentProviderTransactionEvent.EventType.COMPLETED
        assert event.severity == PaymentProviderTransactionEvent.Severity.WARNING
        assert event.source == PaymentProviderTransactionEvent.Source.ADMIN
        assert event.name == "Payment completion confirmed"
        assert event.external_event_id == "completion-123"
        assert event.correlation_id == "completion-correlation-123"
        assert event.idempotency_key == "completion-idempotency-123"
        assert event.metadata == {"reconciled": True}

    def test_completion_event_is_idempotent(self, payment_transaction):
        first_event = record_payment_provider_transaction_completion(
            transaction=payment_transaction,
            idempotency_key="completion-request-123",
        )

        second_event = record_payment_provider_transaction_completion(
            transaction=payment_transaction,
            idempotency_key="completion-request-123",
        )

        assert second_event.pk == first_event.pk


class TestGetOrCreatePaymentProviderTransactionEvent:
    def test_creates_event_when_no_matching_event_exists(self, payment_transaction):
        event, created = get_or_create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="get-or-create-123",
        )

        assert created is True
        assert event.pk is not None
        assert event.idempotency_key == "get-or-create-123"

    def test_returns_existing_event_and_false_when_key_matches(
        self,
        payment_transaction,
    ):
        existing = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="existing-event-123",
        )

        result, created = get_or_create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            idempotency_key=" existing-event-123 ",
        )

        assert result.pk == existing.pk
        assert created is False
        assert PaymentProviderTransactionEvent.objects.filter(
            transaction=payment_transaction,
        ).count() == 1

    def test_returns_existing_event_by_external_id(self, payment_transaction):
        existing = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            external_event_id="existing-webhook-123",
        )

        result, created = get_or_create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
            external_event_id="existing-webhook-123",
        )

        assert result.pk == existing.pk
        assert created is False

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_transaction_event(
                transaction=None,
                event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            )

        assert "transaction" in exc_info.value.message_dict

    def test_propagates_integrity_error_when_duplicate_is_not_found(
        self,
        payment_transaction,
    ):
        with (
            patch(
                "core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_event_service._get_existing_event",
                return_value=None,
            ),
            patch(
                "core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_event_service.create_payment_provider_transaction_event",
                side_effect=IntegrityError("database constraint failure"),
            ),
        ):
            with pytest.raises(IntegrityError):
                get_or_create_payment_provider_transaction_event(
                    transaction=payment_transaction,
                    event_type=PaymentProviderTransactionEvent.EventType.CREATED,
                    idempotency_key="concurrent-create-123",
                )


class TestRetrievePaymentProviderTransactionEvent:
    def test_gets_event_by_id(self, payment_transaction):
        created = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        event = get_payment_provider_transaction_event(created.pk)

        assert event.pk == created.pk
        assert event.transaction_id == payment_transaction.pk

    def test_raises_does_not_exist_for_unknown_id(self):
        unknown_id = "00000000-0000-0000-0000-000000000001"

        with pytest.raises(PaymentProviderTransactionEvent.DoesNotExist):
            get_payment_provider_transaction_event(unknown_id)

    def test_history_returns_events_for_transaction_in_model_order(
        self,
        payment_transaction,
    ):
        earlier = timezone.now() - timedelta(hours=2)
        later = timezone.now() - timedelta(hours=1)

        later_event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.INITIATED,
            occurred_at=later,
        )
        earlier_event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            occurred_at=earlier,
        )

        history = list(
            get_payment_provider_transaction_event_history(payment_transaction)
        )

        assert [event.pk for event in history] == [
            earlier_event.pk,
            later_event.pk,
        ]

    def test_history_accepts_selector_filters(self, payment_transaction):
        matching_event = create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            severity=PaymentProviderTransactionEvent.Severity.ERROR,
        )
        create_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
        )

        history = get_payment_provider_transaction_event_history(
            payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        )

        assert list(history) == [matching_event]

    def test_history_rejects_missing_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            get_payment_provider_transaction_event_history(None)

        assert "transaction" in exc_info.value.message_dict


class TestImmutablePaymentProviderTransactionEvent:
    def test_delete_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_transaction_event(
                "00000000-0000-0000-0000-000000000001"
            )

        assert "event" in exc_info.value.message_dict
        assert "immutable" in str(exc_info.value).lower()

    def test_update_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_transaction_event(
                "00000000-0000-0000-0000-000000000001",
                name="Corrected event name",
            )

        assert "event" in exc_info.value.message_dict
        assert "immutable" in str(exc_info.value).lower()

    def test_update_rejects_even_without_changes(self):
        with pytest.raises(ValidationError):
            update_payment_provider_transaction_event(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_delete_rejects_even_when_event_does_not_exist(self):
        with pytest.raises(ValidationError):
            delete_payment_provider_transaction_event(
                "00000000-0000-0000-0000-000000000001"
            )


class TestServiceTransactionIsolation:
    def test_recording_does_not_reuse_event_from_another_transaction(
        self,
        payment_transaction,
    ):
        another_transaction = PaymentProviderTransactionFactory()

        first_event = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="shared-idempotency-key",
        )
        second_event = record_payment_provider_transaction_event(
            transaction=another_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            idempotency_key="shared-idempotency-key",
        )

        assert first_event.pk != second_event.pk
        assert first_event.transaction_id == payment_transaction.pk
        assert second_event.transaction_id == another_transaction.pk

    def test_recording_preserves_existing_event_without_mutating_it(
        self,
        payment_transaction,
    ):
        original_metadata = {"attempt": 1}
        existing = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.CREATED,
            name="Original event",
            metadata=original_metadata,
            idempotency_key="immutable-existing-event",
        )

        returned = record_payment_provider_transaction_event(
            transaction=payment_transaction,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            name="Replacement event",
            metadata={"attempt": 2},
            idempotency_key="immutable-existing-event",
        )

        existing.refresh_from_db()

        assert returned.pk == existing.pk
        assert existing.event_type == PaymentProviderTransactionEvent.EventType.CREATED
        assert existing.name == "Original event"
        assert existing.metadata == original_metadata