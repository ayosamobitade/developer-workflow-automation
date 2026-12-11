import hashlib
import json
import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_event_factory import (
    PaymentProviderWebhookEventFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderWebhookEventCreation:
    def test_factory_creates_valid_event(self):
        event = PaymentProviderWebhookEventFactory()

        assert isinstance(event, PaymentProviderWebhookEvent)
        assert event.pk is not None
        assert isinstance(event.pk, uuid.UUID)
        assert event.provider is not None
        assert event.event_type
        assert event.event_reference
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING
        assert event.is_active is True
        assert event.payload_hash
        assert event.created_at is not None
        assert event.updated_at is not None

    def test_default_values_are_applied(self):
        event = PaymentProviderWebhookEventFactory()

        assert event.provider_account is None
        assert event.idempotency_key
        assert event.processed_at is None
        assert event.failed_at is None
        assert event.cancelled_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""
        assert event.metadata["source"] == "factory"

    def test_event_can_be_created_without_optional_idempotency_key(self):
        event = PaymentProviderWebhookEventFactory(
            without_idempotency_key=True,
        )

        assert event.idempotency_key == ""
        assert event.pk is not None

    def test_event_can_be_created_with_empty_payload_and_metadata(self):
        event = PaymentProviderWebhookEventFactory(
            without_payload=True,
            without_metadata=True,
        )

        assert event.payload == {}
        assert event.metadata == {}
        assert event.payload_hash == event.calculate_payload_hash()

    def test_event_uses_supplied_provider(self):
        provider = PaymentProviderFactory()

        event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )

        assert event.provider == provider
        assert event.provider_id == provider.pk

    def test_event_reference_must_be_unique_per_provider(self):
        provider = PaymentProviderFactory()
        event_reference = "duplicate-event-reference"

        PaymentProviderWebhookEventFactory(
            provider=provider,
            event_reference=event_reference,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookEventFactory(
                    provider=provider,
                    event_reference=event_reference,
                )

    def test_same_event_reference_is_allowed_for_different_providers(self):
        event_reference = "shared-event-reference"
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_event = PaymentProviderWebhookEventFactory(
            provider=first_provider,
            event_reference=event_reference,
        )
        second_event = PaymentProviderWebhookEventFactory(
            provider=second_provider,
            event_reference=event_reference,
        )

        assert first_event.event_reference == second_event.event_reference
        assert first_event.provider_id != second_event.provider_id


class TestPaymentProviderWebhookEventRepresentation:
    def test_string_representation(self):
        event = PaymentProviderWebhookEventFactory(
            event_type="payment.succeeded",
            event_reference="evt_123",
        )

        assert str(event) == "payment.succeeded (evt_123)"

    def test_model_metadata(self):
        event = PaymentProviderWebhookEventFactory()

        assert event._meta.app_label == "payment_providers"
        assert event._meta.db_table == "payment_provider_webhook_events"
        assert event._meta.ordering == ("-occurred_at", "-created_at")
        assert (
            event._meta.verbose_name
            == "Payment Provider Webhook Event"
        )
        assert (
            event._meta.verbose_name_plural
            == "Payment Provider Webhook Events"
        )

    def test_uuid_primary_key_is_generated(self):
        event = PaymentProviderWebhookEventFactory()

        assert isinstance(event.pk, uuid.UUID)

    def test_provider_reverse_relationship(self):
        provider = PaymentProviderFactory()
        event = PaymentProviderWebhookEventFactory(provider=provider)

        assert provider.webhook_events.filter(pk=event.pk).exists()


class TestPaymentProviderWebhookEventPayloadHash:
    def test_payload_hash_is_generated_on_save(self):
        payload = {
            "event": "payment.succeeded",
            "data": {
                "reference": "txn_123",
                "amount": 10000,
            },
        }

        event = PaymentProviderWebhookEventFactory(payload=payload)

        serialized_payload = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        expected_hash = hashlib.sha256(
            serialized_payload.encode("utf-8")
        ).hexdigest()

        assert event.payload_hash == expected_hash

    def test_calculate_payload_hash_returns_sha256_hash(self):
        event = PaymentProviderWebhookEventFactory(
            payload={"amount": 5000, "currency": "NGN"},
        )

        expected_hash = hashlib.sha256(
            json.dumps(
                {"amount": 5000, "currency": "NGN"},
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

        assert event.calculate_payload_hash() == expected_hash

    def test_payload_hash_is_independent_of_dictionary_key_order(self):
        first_event = PaymentProviderWebhookEventFactory(
            payload={
                "amount": 5000,
                "currency": "NGN",
                "reference": "txn_123",
            },
        )
        second_event = PaymentProviderWebhookEventFactory(
            payload={
                "reference": "txn_123",
                "currency": "NGN",
                "amount": 5000,
            },
        )

        assert first_event.payload_hash == second_event.payload_hash

    def test_payload_hash_changes_when_payload_changes(self):
        event = PaymentProviderWebhookEventFactory(
            payload={"amount": 5000},
        )
        original_hash = event.payload_hash

        event.payload = {"amount": 10000}
        event.save()

        assert event.payload_hash != original_hash
        assert event.payload_hash == event.calculate_payload_hash()

    def test_payload_hash_supports_unicode_values(self):
        payload = {
            "description": "Paiement réussi",
            "currency": "NGN",
        }
        event = PaymentProviderWebhookEventFactory(payload=payload)

        expected_hash = hashlib.sha256(
            json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

        assert event.payload_hash == expected_hash


class TestPaymentProviderWebhookEventValidation:
    def test_empty_event_type_is_rejected(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_type="",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_type" in exc_info.value.message_dict

    def test_whitespace_event_type_is_rejected(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_type="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_type" in exc_info.value.message_dict

    def test_empty_event_reference_is_rejected(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_reference="",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_reference" in exc_info.value.message_dict

    def test_whitespace_event_reference_is_rejected(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_reference="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "payload",
        [
            [],
            ["payment.succeeded"],
            "invalid",
            123,
            True,
        ],
    )
    def test_non_dictionary_payload_is_rejected(self, payload):
        event = PaymentProviderWebhookEventFactory.build(
            payload=payload,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "payload" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            [],
            ["metadata"],
            "invalid",
            123,
            True,
        ],
    )
    def test_non_dictionary_metadata_is_rejected(self, metadata):
        event = PaymentProviderWebhookEventFactory.build(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_processed_event_requires_processed_timestamp(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.PROCESSED,
            processed_at=None,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "processed_at" in exc_info.value.message_dict

    def test_failed_event_requires_failed_timestamp(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.FAILED,
            failed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_cancelled_event_requires_cancelled_timestamp(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.CANCELLED,
            cancelled_at=None,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "cancelled_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_terminal_event_cannot_be_active(self, status):
        event = PaymentProviderWebhookEventFactory.build(
            status=status,
            processed_at=(
                timezone.now()
                if status == PaymentProviderWebhookEvent.Status.PROCESSED
                else None
            ),
            cancelled_at=(
                timezone.now()
                if status == PaymentProviderWebhookEvent.Status.CANCELLED
                else None
            ),
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_valid_pending_event_passes_validation(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        event.full_clean()

    def test_valid_processing_event_passes_validation(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            is_active=True,
        )

        event.full_clean()

    def test_valid_processed_event_passes_validation(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.PROCESSED,
            processed_at=timezone.now(),
            is_active=False,
        )

        event.full_clean()

    def test_valid_failed_event_passes_validation(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.FAILED,
            failed_at=timezone.now(),
            is_active=True,
        )

        event.full_clean()

    def test_valid_cancelled_event_passes_validation(self):
        event = PaymentProviderWebhookEventFactory.build(
            status=PaymentProviderWebhookEvent.Status.CANCELLED,
            cancelled_at=timezone.now(),
            is_active=False,
        )

        event.full_clean()


class TestPaymentProviderWebhookEventProperties:
    def test_pending_event_is_not_terminal(self):
        event = PaymentProviderWebhookEventFactory()

        assert event.is_terminal is False

    def test_processing_event_is_not_terminal(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        assert event.is_terminal is False

    def test_processed_event_is_terminal(self):
        event = PaymentProviderWebhookEventFactory(
            processed=True,
        )

        assert event.is_terminal is True

    def test_failed_event_is_not_terminal(self):
        event = PaymentProviderWebhookEventFactory(
            failed=True,
        )

        assert event.is_terminal is False

    def test_cancelled_event_is_terminal(self):
        event = PaymentProviderWebhookEventFactory(
            cancelled=True,
        )

        assert event.is_terminal is True

    def test_pending_active_event_can_be_processed(self):
        event = PaymentProviderWebhookEventFactory(
            pending=True,
        )

        assert event.can_be_processed is True

    def test_failed_active_event_can_be_processed(self):
        event = PaymentProviderWebhookEventFactory(
            failed=True,
        )

        assert event.can_be_processed is True

    def test_processing_event_cannot_be_processed_again(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        assert event.can_be_processed is False

    def test_processed_event_cannot_be_processed_again(self):
        event = PaymentProviderWebhookEventFactory(
            processed=True,
        )

        assert event.can_be_processed is False

    def test_cancelled_event_cannot_be_processed_again(self):
        event = PaymentProviderWebhookEventFactory(
            cancelled=True,
        )

        assert event.can_be_processed is False

    def test_inactive_pending_event_cannot_be_processed(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=False,
        )

        assert event.can_be_processed is False

    def test_unsaved_event_has_no_deliveries(self):
        event = PaymentProviderWebhookEventFactory.build()

        assert event.has_deliveries is False
        assert event.delivery_count == 0

    def test_saved_event_without_deliveries(self):
        event = PaymentProviderWebhookEventFactory()

        assert event.has_deliveries is False
        assert event.delivery_count == 0


class TestPaymentProviderWebhookEventStateTransitions:
    def test_mark_processing_updates_status(self):
        event = PaymentProviderWebhookEventFactory(
            failed=True,
        )

        event.mark_processing()

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.is_active is True
        assert event.failed_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""

    def test_mark_processing_can_skip_save(self):
        event = PaymentProviderWebhookEventFactory(
            failed=True,
        )
        original_status = event.status

        event.mark_processing(save=False)

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.failed_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""

        event.refresh_from_db()

        assert event.status == original_status

    def test_mark_processed_updates_status_and_timestamp(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )
        processed_at = timezone.now()

        event.mark_processed(processed_at=processed_at)

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert event.is_active is False
        assert event.processed_at == processed_at
        assert event.failed_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""

    def test_mark_processed_generates_timestamp_when_not_supplied(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.mark_processed()

        assert event.processed_at is not None
        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert event.is_active is False

    def test_mark_processed_can_skip_save(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.mark_processed(save=False)

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert event.processed_at is not None
        assert event.is_active is False

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.is_active is True

    def test_mark_failed_updates_failure_details(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )
        failed_at = timezone.now()

        event.mark_failed(
            error_code="DELIVERY_CREATION_FAILED",
            error_message="Unable to create endpoint deliveries.",
            failed_at=failed_at,
        )

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert event.is_active is True
        assert event.failed_at == failed_at
        assert event.last_error_code == "DELIVERY_CREATION_FAILED"
        assert (
            event.last_error_message
            == "Unable to create endpoint deliveries."
        )

    def test_mark_failed_generates_timestamp_when_not_supplied(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.mark_failed(
            error_code="PROCESSING_ERROR",
            error_message="Processing failed.",
        )

        assert event.failed_at is not None
        assert event.status == PaymentProviderWebhookEvent.Status.FAILED

    def test_mark_failed_normalizes_empty_error_values(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.mark_failed(
            error_code=None,
            error_message=None,
        )

        assert event.last_error_code == ""
        assert event.last_error_message == ""

    def test_mark_failed_can_skip_save(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.mark_failed(
            error_code="PROCESSING_ERROR",
            error_message="Failed.",
            save=False,
        )

        assert event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert event.failed_at is not None

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING

    def test_cancel_updates_status_and_timestamp(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )
        cancelled_at = timezone.now()

        event.cancel(cancelled_at=cancelled_at)

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert event.is_active is False
        assert event.cancelled_at == cancelled_at

    def test_cancel_generates_timestamp_when_not_supplied(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.cancel()

        assert event.cancelled_at is not None
        assert event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert event.is_active is False

    def test_cancel_can_skip_save(self):
        event = PaymentProviderWebhookEventFactory(
            processing=True,
        )

        event.cancel(save=False)

        assert event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert event.cancelled_at is not None
        assert event.is_active is False

        event.refresh_from_db()

        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.is_active is True


class TestPaymentProviderWebhookEventDatabaseConstraints:
    def test_database_rejects_empty_event_type(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_type="",
        )
        event.payload_hash = event.calculate_payload_hash()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookEvent.objects.bulk_create([event])

    def test_database_rejects_empty_event_reference(self):
        event = PaymentProviderWebhookEventFactory.build(
            event_reference="",
        )
        event.payload_hash = event.calculate_payload_hash()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookEvent.objects.bulk_create([event])

    def test_database_unique_constraint_is_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        event_reference = "provider-scoped-reference"

        PaymentProviderWebhookEventFactory(
            provider=provider,
            event_reference=event_reference,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderWebhookEvent.objects.create(
                    provider=provider,
                    event_type="payment.failed",
                    event_reference=event_reference,
                    payload={},
                    payload_hash="",
                )