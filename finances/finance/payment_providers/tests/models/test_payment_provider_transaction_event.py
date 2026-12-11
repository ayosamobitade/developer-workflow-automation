from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_event_factory import (
    PaymentProviderTransactionEventFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_status_factory import (
    PaymentProviderTransactionStatusFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderTransactionEventFactory:
    def test_factory_creates_valid_event(self):
        event = PaymentProviderTransactionEventFactory()

        assert isinstance(event, PaymentProviderTransactionEvent)
        assert event.pk is not None
        assert event.transaction_id is not None
        assert event.event_type == PaymentProviderTransactionEvent.EventType.CREATED
        assert event.severity == PaymentProviderTransactionEvent.Severity.INFO
        assert event.source == PaymentProviderTransactionEvent.Source.PLATFORM

    def test_factory_generates_unique_external_event_ids(self):
        first = PaymentProviderTransactionEventFactory()
        second = PaymentProviderTransactionEventFactory(
            transaction=first.transaction,
        )

        assert first.external_event_id != second.external_event_id

    def test_factory_generates_unique_idempotency_keys(self):
        first = PaymentProviderTransactionEventFactory()
        second = PaymentProviderTransactionEventFactory(
            transaction=first.transaction,
        )

        assert first.idempotency_key != second.idempotency_key


class TestPaymentProviderTransactionEventFields:
    def test_primary_key_is_uuid(self):
        event = PaymentProviderTransactionEventFactory()

        assert event.id is not None
        assert str(event.id)

    def test_default_values(self):
        event = PaymentProviderTransactionEventFactory()

        assert event.severity == PaymentProviderTransactionEvent.Severity.INFO
        assert event.source == PaymentProviderTransactionEvent.Source.PLATFORM
        assert event.metadata == {}

    def test_optional_fields_can_be_blank(self):
        event = PaymentProviderTransactionEventFactory(
            name="",
            description="",
            previous_status=None,
            new_status=None,
            external_event_id="",
            correlation_id="",
            idempotency_key="",
        )

        assert event.name == ""
        assert event.description == ""
        assert event.previous_status is None
        assert event.new_status is None
        assert event.external_event_id == ""
        assert event.correlation_id == ""
        assert event.idempotency_key == ""

    def test_metadata_accepts_json_object(self):
        metadata = {
            "provider_code": "test-provider",
            "attempt": 2,
            "details": {"accepted": True},
        }

        event = PaymentProviderTransactionEventFactory(metadata=metadata)

        assert event.metadata == metadata

    def test_metadata_rejects_non_dictionary_value(self):
        event = PaymentProviderTransactionEventFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_occurred_at_defaults_to_current_time(self):
        before = timezone.now()
        event = PaymentProviderTransactionEventFactory()
        after = timezone.now()

        assert before <= event.occurred_at <= after

    def test_created_at_is_set_on_creation(self):
        event = PaymentProviderTransactionEventFactory()

        assert event.created_at is not None


class TestPaymentProviderTransactionEventRelationships:
    def test_event_belongs_to_transaction(self):
        event = PaymentProviderTransactionEventFactory()

        assert event.transaction.events.filter(pk=event.pk).exists()

    def test_previous_status_relationship(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
        )

        event = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            previous_status=status,
        )

        assert event.previous_status == status
        assert status.previous_transaction_events.filter(pk=event.pk).exists()

    def test_new_status_relationship(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
        )

        event = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            new_status=status,
        )

        assert event.new_status == status
        assert status.new_transaction_events.filter(pk=event.pk).exists()

    def test_deleting_transaction_deletes_its_events(self):
        event = PaymentProviderTransactionEventFactory()
        event_id = event.pk
        transaction_instance = event.transaction

        transaction_instance.delete()

        assert not PaymentProviderTransactionEvent.objects.filter(
            pk=event_id,
        ).exists()

    def test_deleting_previous_status_sets_reference_to_null(self):
        event = PaymentProviderTransactionEventFactory(
            with_previous_status=True,
        )
        status = event.previous_status

        status.delete()
        event.refresh_from_db()

        assert event.previous_status is None

    def test_deleting_new_status_sets_reference_to_null(self):
        event = PaymentProviderTransactionEventFactory(
            with_new_status=True,
        )
        status = event.new_status

        status.delete()
        event.refresh_from_db()

        assert event.new_status is None


class TestPaymentProviderTransactionEventNormalization:
    def test_save_strips_name(self):
        event = PaymentProviderTransactionEventFactory(name="  Payment created  ")

        assert event.name == "Payment created"

    def test_save_strips_description(self):
        event = PaymentProviderTransactionEventFactory(
            description="  Transaction was created.  ",
        )

        assert event.description == "Transaction was created."

    def test_save_strips_external_event_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="  provider-event-123  ",
        )

        assert event.external_event_id == "provider-event-123"

    def test_save_strips_correlation_id(self):
        event = PaymentProviderTransactionEventFactory(
            correlation_id="  correlation-123  ",
        )

        assert event.correlation_id == "correlation-123"

    def test_save_strips_idempotency_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="  idempotency-123  ",
        )

        assert event.idempotency_key == "idempotency-123"

    def test_clean_strips_text_fields(self):
        event = PaymentProviderTransactionEventFactory.build(
            name="  Event name  ",
            description="  Event description  ",
            external_event_id="  external-123  ",
            correlation_id="  correlation-123  ",
            idempotency_key="  idempotency-123  ",
        )

        event.clean()

        assert event.name == "Event name"
        assert event.description == "Event description"
        assert event.external_event_id == "external-123"
        assert event.correlation_id == "correlation-123"
        assert event.idempotency_key == "idempotency-123"


class TestPaymentProviderTransactionEventValidation:
    def test_rejects_invalid_event_type(self):
        event = PaymentProviderTransactionEventFactory.build(
            event_type="invalid_event_type",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_type" in exc_info.value.message_dict

    def test_rejects_invalid_severity(self):
        event = PaymentProviderTransactionEventFactory.build(
            severity="invalid_severity",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "severity" in exc_info.value.message_dict

    def test_rejects_invalid_source(self):
        event = PaymentProviderTransactionEventFactory.build(
            source="invalid_source",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "source" in exc_info.value.message_dict

    def test_rejects_metadata_that_is_not_a_dictionary(self):
        event = PaymentProviderTransactionEventFactory.build(
            metadata="invalid",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_status_changed_requires_at_least_one_status(self):
        event = PaymentProviderTransactionEventFactory.build(
            event_type=PaymentProviderTransactionEvent.EventType.STATUS_CHANGED,
            previous_status=None,
            new_status=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_type" in exc_info.value.message_dict

    def test_status_changed_rejects_identical_previous_and_new_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.STATUS_CHANGED,
            previous_status=status,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_status_changed_accepts_different_statuses(self):
        transaction_instance = PaymentProviderTransactionFactory()
        previous_status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
        )
        new_status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.STATUS_CHANGED,
            previous_status=previous_status,
            new_status=new_status,
        )

        event.full_clean()

    def test_rejects_previous_status_from_another_provider(self):
        transaction_instance = PaymentProviderTransactionFactory()
        other_transaction = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=other_transaction.provider,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            previous_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "previous_status" in exc_info.value.message_dict

    def test_rejects_new_status_from_another_provider(self):
        transaction_instance = PaymentProviderTransactionFactory()
        other_transaction = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=other_transaction.provider,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_completed_event_rejects_non_success_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            is_success=False,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.COMPLETED,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_completed_event_accepts_success_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            category="success",
            is_success=True,
            is_terminal=True,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.COMPLETED,
            new_status=status,
        )

        event.full_clean()

    def test_failed_event_rejects_non_failure_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            is_failure=False,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_failed_event_accepts_failure_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            category="failure",
            is_failure=True,
            is_terminal=True,
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.FAILED,
            new_status=status,
        )

        event.full_clean()

    def test_cancelled_event_rejects_non_cancelled_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            category="pending",
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.CANCELLED,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict

    def test_expired_event_rejects_non_expired_status(self):
        transaction_instance = PaymentProviderTransactionFactory()
        status = PaymentProviderTransactionStatusFactory(
            provider=transaction_instance.provider,
            category="pending",
        )

        event = PaymentProviderTransactionEventFactory.build(
            transaction=transaction_instance,
            event_type=PaymentProviderTransactionEvent.EventType.EXPIRED,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "new_status" in exc_info.value.message_dict


class TestPaymentProviderTransactionEventConstraints:
    def test_external_event_id_must_be_unique_per_transaction_and_source(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="external-event-unique",
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        duplicate = PaymentProviderTransactionEventFactory.build(
            transaction=event.transaction,
            external_event_id=event.external_event_id,
            source=event.source,
        )

        with pytest.raises(ValidationError):
            duplicate.validate_constraints()

    def test_same_external_event_id_can_be_used_for_different_sources(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="shared-external-event",
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        other_event = PaymentProviderTransactionEventFactory(
            transaction=event.transaction,
            external_event_id=event.external_event_id,
            source=PaymentProviderTransactionEvent.Source.WEBHOOK,
        )

        assert other_event.pk is not None

    def test_same_external_event_id_can_be_used_for_different_transactions(self):
        first = PaymentProviderTransactionEventFactory(
            external_event_id="external-event-shared",
        )
        second = PaymentProviderTransactionEventFactory(
            external_event_id=first.external_event_id,
        )

        assert first.transaction_id != second.transaction_id

    def test_idempotency_key_must_be_unique_per_transaction(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="idempotency-key-unique",
        )

        duplicate = PaymentProviderTransactionEventFactory.build(
            transaction=event.transaction,
            idempotency_key=event.idempotency_key,
            external_event_id="different-external-event",
        )

        with pytest.raises(ValidationError):
            duplicate.validate_constraints()

    def test_same_idempotency_key_can_be_used_for_different_transactions(self):
        first = PaymentProviderTransactionEventFactory(
            idempotency_key="shared-idempotency-key",
        )
        second = PaymentProviderTransactionEventFactory(
            idempotency_key=first.idempotency_key,
        )

        assert first.transaction_id != second.transaction_id

    def test_blank_external_event_ids_are_not_subject_to_uniqueness(self):
        transaction_instance = PaymentProviderTransactionFactory()

        first = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            external_event_id="",
        )
        second = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            external_event_id="",
        )

        assert first.pk is not None
        assert second.pk is not None

    def test_blank_idempotency_keys_are_not_subject_to_uniqueness(self):
        transaction_instance = PaymentProviderTransactionFactory()

        first = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            idempotency_key="",
        )
        second = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            idempotency_key="",
        )

        assert first.pk is not None
        assert second.pk is not None

    def test_database_rejects_duplicate_external_event_id(self):
        event = PaymentProviderTransactionEventFactory(
            external_event_id="duplicate-db-event",
            source=PaymentProviderTransactionEvent.Source.PROVIDER,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionEvent.objects.create(
                    transaction=event.transaction,
                    event_type=PaymentProviderTransactionEvent.EventType.OTHER,
                    source=event.source,
                    external_event_id=event.external_event_id,
                    occurred_at=timezone.now(),
                    metadata={},
                )

    def test_database_rejects_duplicate_idempotency_key(self):
        event = PaymentProviderTransactionEventFactory(
            idempotency_key="duplicate-db-idempotency",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransactionEvent.objects.create(
                    transaction=event.transaction,
                    event_type=PaymentProviderTransactionEvent.EventType.OTHER,
                    idempotency_key=event.idempotency_key,
                    external_event_id="another-external-event",
                    occurred_at=timezone.now(),
                    metadata={},
                )


class TestPaymentProviderTransactionEventProperties:
    @pytest.mark.parametrize(
        "event_type,expected",
        [
            (PaymentProviderTransactionEvent.EventType.STATUS_CHANGED, True),
            (PaymentProviderTransactionEvent.EventType.CREATED, False),
            (PaymentProviderTransactionEvent.EventType.COMPLETED, False),
        ],
    )
    def test_is_status_change(self, event_type, expected):
        event = PaymentProviderTransactionEventFactory(event_type=event_type)

        assert event.is_status_change is expected

    @pytest.mark.parametrize(
        "event_type,expected",
        [
            (PaymentProviderTransactionEvent.EventType.COMPLETED, True),
            (PaymentProviderTransactionEvent.EventType.REFUNDED, True),
            (PaymentProviderTransactionEvent.EventType.REVERSED, True),
            (PaymentProviderTransactionEvent.EventType.CREATED, False),
            (PaymentProviderTransactionEvent.EventType.FAILED, False),
        ],
    )
    def test_is_success_event(self, event_type, expected):
        event = PaymentProviderTransactionEventFactory(event_type=event_type)

        assert event.is_success_event is expected

    @pytest.mark.parametrize(
        "event_type,expected",
        [
            (PaymentProviderTransactionEvent.EventType.FAILED, True),
            (PaymentProviderTransactionEvent.EventType.CREATED, False),
            (PaymentProviderTransactionEvent.EventType.COMPLETED, False),
        ],
    )
    def test_is_failure_event(self, event_type, expected):
        event = PaymentProviderTransactionEventFactory(event_type=event_type)

        assert event.is_failure_event is expected

    @pytest.mark.parametrize(
        "event_type,expected",
        [
            (PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED, True),
            (PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED, True),
            (PaymentProviderTransactionEvent.EventType.CREATED, False),
        ],
    )
    def test_is_webhook_event(self, event_type, expected):
        event = PaymentProviderTransactionEventFactory(event_type=event_type)

        assert event.is_webhook_event is expected

    @pytest.mark.parametrize(
        "severity,expected",
        [
            (PaymentProviderTransactionEvent.Severity.ERROR, True),
            (PaymentProviderTransactionEvent.Severity.CRITICAL, True),
            (PaymentProviderTransactionEvent.Severity.WARNING, False),
            (PaymentProviderTransactionEvent.Severity.INFO, False),
            (PaymentProviderTransactionEvent.Severity.DEBUG, False),
        ],
    )
    def test_is_error(self, severity, expected):
        event = PaymentProviderTransactionEventFactory(severity=severity)

        assert event.is_error is expected

    @pytest.mark.parametrize(
        "severity,expected",
        [
            (PaymentProviderTransactionEvent.Severity.CRITICAL, True),
            (PaymentProviderTransactionEvent.Severity.ERROR, False),
            (PaymentProviderTransactionEvent.Severity.INFO, False),
        ],
    )
    def test_is_critical(self, severity, expected):
        event = PaymentProviderTransactionEventFactory(severity=severity)

        assert event.is_critical is expected

    @pytest.mark.parametrize(
        "source,expected",
        [
            (PaymentProviderTransactionEvent.Source.PROVIDER, True),
            (PaymentProviderTransactionEvent.Source.PLATFORM, False),
            (PaymentProviderTransactionEvent.Source.WEBHOOK, False),
        ],
    )
    def test_is_provider_generated(self, source, expected):
        event = PaymentProviderTransactionEventFactory(source=source)

        assert event.is_provider_generated is expected

    @pytest.mark.parametrize(
        "source,expected",
        [
            (PaymentProviderTransactionEvent.Source.PLATFORM, True),
            (PaymentProviderTransactionEvent.Source.PROVIDER, False),
            (PaymentProviderTransactionEvent.Source.SYSTEM, False),
        ],
    )
    def test_is_platform_generated(self, source, expected):
        event = PaymentProviderTransactionEventFactory(source=source)

        assert event.is_platform_generated is expected


class TestPaymentProviderTransactionEventOrderingAndRepresentation:
    def test_string_representation_contains_transaction_reference_and_event_type(self):
        event = PaymentProviderTransactionEventFactory()

        result = str(event)

        assert event.transaction.reference in result
        assert event.event_type in result

    def test_events_are_ordered_by_occurred_at_then_created_at(self):
        transaction_instance = PaymentProviderTransactionFactory()
        earlier = timezone.now() - timedelta(minutes=10)
        later = timezone.now()

        later_event = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            occurred_at=later,
        )
        earlier_event = PaymentProviderTransactionEventFactory(
            transaction=transaction_instance,
            occurred_at=earlier,
        )

        events = list(
            PaymentProviderTransactionEvent.objects.filter(
                transaction=transaction_instance,
            )
        )

        assert events.index(earlier_event) < events.index(later_event)

    def test_model_meta_configuration(self):
        assert PaymentProviderTransactionEvent._meta.app_label == "payment_providers"
        assert (
            PaymentProviderTransactionEvent._meta.db_table
            == "payment_provider_transaction_events"
        )
        assert PaymentProviderTransactionEvent._meta.ordering == (
            "occurred_at",
            "created_at",
        )

    def test_declared_indexes_are_present(self):
        index_names = {
            index.name
            for index in PaymentProviderTransactionEvent._meta.indexes
        }

        assert "pp_tx_event_transaction_time_idx" in index_names
        assert "pp_tx_event_transaction_type_idx" in index_names
        assert "pp_tx_event_type_time_idx" in index_names
        assert "pp_tx_event_severity_time_idx" in index_names
        assert "pp_tx_event_source_time_idx" in index_names
        assert "pp_tx_event_correlation_idx" in index_names