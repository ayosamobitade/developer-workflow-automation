from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)
from core.finance.payment_providers.services.provider_webhooks import (
    payment_provider_webhook_event_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_event_factory import (
    PaymentProviderWebhookEventFactory,
)


pytestmark = pytest.mark.django_db


class TestCreateWebhookEvent:
    def test_creates_event_with_supplied_values(self):
        provider = PaymentProviderFactory()
        occurred_at = timezone.now() - timedelta(minutes=5)
        payload = {"data": {"transaction_id": "txn-123"}}
        metadata = {"environment": "test"}

        event = service.create_webhook_event(
            provider=provider,
            event_type="payment.succeeded",
            event_reference="evt-create-001",
            payload=payload,
            idempotency_key="idem-create-001",
            source="payment_gateway",
            occurred_at=occurred_at,
            metadata=metadata,
        )

        assert event.pk is not None
        assert event.provider_id == provider.pk
        assert event.event_type == "payment.succeeded"
        assert event.event_reference == "evt-create-001"
        assert event.payload == payload
        assert event.idempotency_key == "idem-create-001"
        assert event.source == "payment_gateway"
        assert event.occurred_at == occurred_at
        assert event.metadata == metadata
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING
        assert event.is_active is True
        assert event.payload_hash == event.calculate_payload_hash()

    def test_uses_defaults_when_optional_values_are_omitted(self):
        provider = PaymentProviderFactory()

        event = service.create_webhook_event(
            provider=provider,
            event_type="payment.created",
            event_reference="evt-create-defaults",
        )

        assert event.payload == {}
        assert event.metadata == {}
        assert event.idempotency_key == ""
        assert event.source == ""
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING
        assert event.is_active is True
        assert event.occurred_at is not None

    def test_uses_current_time_when_occurred_at_is_omitted(self):
        provider = PaymentProviderFactory()
        before_creation = timezone.now()

        event = service.create_webhook_event(
            provider=provider,
            event_type="payment.created",
            event_reference="evt-create-time",
        )

        after_creation = timezone.now()

        assert before_creation <= event.occurred_at <= after_creation

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("event_type", ""),
            ("event_type", "   "),
            ("event_reference", ""),
            ("event_reference", "   "),
        ],
    )
    def test_rejects_empty_or_whitespace_required_values(self, field, value):
        values = {
            "provider": PaymentProviderFactory(),
            "event_type": "payment.created",
            "event_reference": "evt-invalid-create",
        }
        values[field] = value

        with pytest.raises(ValidationError):
            service.create_webhook_event(**values)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("payload", ["not", "an", "object"]),
            ("payload", "not-an-object"),
            ("metadata", ["not", "an", "object"]),
            ("metadata", "not-an-object"),
        ],
    )
    def test_rejects_non_object_payload_and_metadata(self, field, value):
        values = {
            "provider": PaymentProviderFactory(),
            "event_type": "payment.created",
            "event_reference": "evt-invalid-json",
        }
        values[field] = value

        with pytest.raises(ValidationError):
            service.create_webhook_event(**values)

    def test_rejects_duplicate_event_reference_for_same_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderWebhookEventFactory(
            provider=provider,
            event_reference="evt-duplicate-reference",
        )

        with pytest.raises(ValidationError):
            service.create_webhook_event(
                provider=provider,
                event_type="payment.created",
                event_reference="evt-duplicate-reference",
            )

    def test_allows_same_event_reference_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_event = service.create_webhook_event(
            provider=first_provider,
            event_type="payment.created",
            event_reference="evt-provider-scoped",
        )
        second_event = service.create_webhook_event(
            provider=second_provider,
            event_type="payment.created",
            event_reference="evt-provider-scoped",
        )

        assert first_event.pk != second_event.pk
        assert first_event.provider_id != second_event.provider_id

    def test_idempotency_key_is_not_unique(self):
        provider = PaymentProviderFactory()

        first_event = service.create_webhook_event(
            provider=provider,
            event_type="payment.created",
            event_reference="evt-idem-first",
            idempotency_key="shared-idempotency-key",
        )
        second_event = service.create_webhook_event(
            provider=provider,
            event_type="payment.updated",
            event_reference="evt-idem-second",
            idempotency_key="shared-idempotency-key",
        )

        assert first_event.pk != second_event.pk
        assert first_event.idempotency_key == second_event.idempotency_key

    def test_calculates_payload_hash_for_created_event(self):
        event = service.create_webhook_event(
            provider=PaymentProviderFactory(),
            event_type="payment.created",
            event_reference="evt-payload-hash",
            payload={"b": 2, "a": 1},
        )

        assert event.payload_hash == event.calculate_payload_hash()
        assert len(event.payload_hash) == 64


class TestGetOrCreateWebhookEvent:
    def test_creates_event_when_reference_does_not_exist(self):
        provider = PaymentProviderFactory()

        event, created = service.get_or_create_webhook_event(
            provider=provider,
            event_type="payment.succeeded",
            event_reference="evt-get-or-create-new",
            payload={"amount": 5000},
        )

        assert created is True
        assert event.pk is not None
        assert event.provider_id == provider.pk
        assert event.event_reference == "evt-get-or-create-new"
        assert event.payload == {"amount": 5000}

    def test_returns_existing_event_without_modifying_it(self):
        provider = PaymentProviderFactory()
        existing_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            event_type="payment.succeeded",
            event_reference="evt-get-or-create-existing",
            payload={"amount": 1000},
        )
        original_payload_hash = existing_event.payload_hash

        event, created = service.get_or_create_webhook_event(
            provider=provider,
            event_type="payment.failed",
            event_reference="evt-get-or-create-existing",
            payload={"amount": 9999},
            idempotency_key="new-key",
            source="new-source",
            metadata={"new": True},
        )

        existing_event.refresh_from_db()

        assert created is False
        assert event.pk == existing_event.pk
        assert event.event_type == "payment.succeeded"
        assert event.payload == {"amount": 1000}
        assert event.payload_hash == original_payload_hash
        assert event.idempotency_key == existing_event.idempotency_key
        assert event.source == existing_event.source
        assert event.metadata == existing_event.metadata

    def test_reference_lookup_is_scoped_to_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()
        existing_event = PaymentProviderWebhookEventFactory(
            provider=first_provider,
            event_reference="evt-same-reference-different-provider",
        )

        event, created = service.get_or_create_webhook_event(
            provider=second_provider,
            event_type="payment.created",
            event_reference="evt-same-reference-different-provider",
        )

        assert created is True
        assert event.pk != existing_event.pk
        assert event.provider_id == second_provider.pk

    def test_existing_reference_is_returned_even_when_new_data_differs(self):
        provider = PaymentProviderFactory()
        existing_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            event_reference="evt-existing-data",
            event_type="payment.created",
        )

        event, created = service.get_or_create_webhook_event(
            provider=provider,
            event_reference="evt-existing-data",
            event_type="payment.refunded",
            payload={"refund": True},
        )

        assert created is False
        assert event.pk == existing_event.pk
        assert event.event_type == "payment.created"


class TestWebhookEventRetrieval:
    def test_get_webhook_event_returns_event_by_id(self):
        event = PaymentProviderWebhookEventFactory()

        result = service.get_webhook_event(event.pk)

        assert result.pk == event.pk

    def test_get_webhook_event_returns_none_for_unknown_id(self):
        result = service.get_webhook_event(uuid4())

        assert result is None

    def test_get_webhook_event_supports_unoptimized_lookup(self):
        event = PaymentProviderWebhookEventFactory()

        result = service.get_webhook_event(
            event.pk,
            optimize=False,
        )

        assert result.pk == event.pk

    def test_get_event_by_reference_returns_matching_event(self):
        event = PaymentProviderWebhookEventFactory(
            event_reference="evt-reference-lookup",
        )

        result = service.get_webhook_event_by_reference_value(
            "evt-reference-lookup",
        )

        assert result.pk == event.pk

    def test_get_event_by_reference_can_filter_by_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()
        PaymentProviderWebhookEventFactory(
            provider=first_provider,
            event_reference="evt-reference-provider-filter",
        )
        second_event = PaymentProviderWebhookEventFactory(
            provider=second_provider,
            event_reference="evt-reference-provider-filter",
        )

        result = service.get_webhook_event_by_reference_value(
            "evt-reference-provider-filter",
            provider_id=second_provider.pk,
        )

        assert result.pk == second_event.pk

    def test_get_event_by_reference_returns_none_when_not_found(self):
        result = service.get_webhook_event_by_reference_value(
            "evt-reference-does-not-exist",
        )

        assert result is None

    def test_get_event_by_idempotency_key_returns_matching_event(self):
        event = PaymentProviderWebhookEventFactory(
            idempotency_key="idem-lookup-001",
        )

        result = service.get_webhook_event_by_idempotency_key_value(
            "idem-lookup-001",
        )

        assert result.pk == event.pk

    def test_get_event_by_idempotency_key_can_filter_by_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()
        PaymentProviderWebhookEventFactory(
            provider=first_provider,
            idempotency_key="idem-provider-filter",
        )
        second_event = PaymentProviderWebhookEventFactory(
            provider=second_provider,
            idempotency_key="idem-provider-filter",
        )

        result = service.get_webhook_event_by_idempotency_key_value(
            "idem-provider-filter",
            provider_id=second_provider.pk,
        )

        assert result.pk == second_event.pk

    def test_get_event_by_idempotency_key_returns_none_when_not_found(self):
        result = service.get_webhook_event_by_idempotency_key_value(
            "idem-does-not-exist",
        )

        assert result is None

    def test_idempotency_key_lookup_returns_most_recent_matching_event(self):
        provider = PaymentProviderFactory()
        older_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            idempotency_key="idem-shared",
        )
        newer_event = PaymentProviderWebhookEventFactory(
            provider=provider,
            idempotency_key="idem-shared",
        )

        result = service.get_webhook_event_by_idempotency_key_value(
            "idem-shared",
            provider_id=provider.pk,
        )

        assert result.pk == newer_event.pk
        assert result.pk != older_event.pk


class TestListWebhookEvents:
    def test_returns_queryset(self):
        PaymentProviderWebhookEventFactory()

        results = service.list_webhook_events()

        assert hasattr(results, "filter")
        assert hasattr(results, "values_list")

    def test_returns_events_matching_provider_filter(self):
        provider = PaymentProviderFactory()
        matching_event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )
        PaymentProviderWebhookEventFactory()

        results = service.list_webhook_events(
            provider_id=provider.pk,
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_event_type(self):
        matching_event = PaymentProviderWebhookEventFactory(
            event_type="payment.succeeded",
        )
        PaymentProviderWebhookEventFactory(
            event_type="payment.failed",
        )

        results = service.list_webhook_events(
            event_type="payment.succeeded",
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_event_reference(self):
        matching_event = PaymentProviderWebhookEventFactory(
            event_reference="evt-list-reference",
        )
        PaymentProviderWebhookEventFactory()

        results = service.list_webhook_events(
            event_reference="evt-list-reference",
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_idempotency_key(self):
        matching_event = PaymentProviderWebhookEventFactory(
            idempotency_key="idem-list-filter",
        )
        PaymentProviderWebhookEventFactory(
            idempotency_key="another-idem-key",
        )

        results = service.list_webhook_events(
            idempotency_key="idem-list-filter",
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_single_status(self):
        matching_event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
        )

        results = service.list_webhook_events(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_multiple_statuses(self):
        pending_event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
        )
        failed_event = PaymentProviderWebhookEventFactory.failed()
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        results = service.list_webhook_events(
            statuses=[
                PaymentProviderWebhookEvent.Status.PENDING,
                PaymentProviderWebhookEvent.Status.FAILED,
            ],
        )

        assert set(results.values_list("pk", flat=True)) == {
            pending_event.pk,
            failed_event.pk,
        }

    def test_filters_by_source(self):
        matching_event = PaymentProviderWebhookEventFactory(
            source="payment_gateway",
        )
        PaymentProviderWebhookEventFactory(
            source="internal_process",
        )

        results = service.list_webhook_events(
            source="payment_gateway",
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_payload_hash(self):
        matching_event = PaymentProviderWebhookEventFactory(
            payload={"transaction": {"id": "payload-hash-match"}},
        )
        PaymentProviderWebhookEventFactory(
            payload={"transaction": {"id": "payload-hash-other"}},
        )

        results = service.list_webhook_events(
            payload_hash=matching_event.payload_hash,
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_active_state(self):
        active_event = PaymentProviderWebhookEventFactory(
            is_active=True,
        )
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            is_active=False,
        )

        results = service.list_webhook_events(is_active=True)

        assert active_event.pk in set(results.values_list("pk", flat=True))

    def test_filters_by_terminal_state(self):
        processed_event = PaymentProviderWebhookEventFactory.processed()
        cancelled_event = PaymentProviderWebhookEventFactory.cancelled()
        PaymentProviderWebhookEventFactory()

        results = service.list_webhook_events(is_terminal=True)

        result_ids = set(results.values_list("pk", flat=True))
        assert result_ids == {
            processed_event.pk,
            cancelled_event.pk,
        }

    def test_filters_by_processable_state(self):
        pending_event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )
        failed_event = PaymentProviderWebhookEventFactory.failed()
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=False,
        )
        PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            is_active=True,
        )

        results = service.list_webhook_events(can_be_processed=True)

        assert set(results.values_list("pk", flat=True)) == {
            pending_event.pk,
            failed_event.pk,
        }

    def test_filters_by_occurred_at_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)
        matching_event = PaymentProviderWebhookEventFactory(
            occurred_at=start + timedelta(hours=12),
        )
        PaymentProviderWebhookEventFactory(
            occurred_at=end + timedelta(days=1),
        )

        results = service.list_webhook_events(
            occurred_after=start,
            occurred_before=end,
        )

        assert set(results.values_list("pk", flat=True)) == {
            matching_event.pk
        }

    def test_filters_by_created_at_range(self):
        start = timezone.now() - timedelta(minutes=5)
        matching_event = PaymentProviderWebhookEventFactory()
        end = timezone.now() + timedelta(minutes=5)

        results = service.list_webhook_events(
            created_after=start,
            created_before=end,
        )

        assert matching_event.pk in set(results.values_list("pk", flat=True))

    def test_passes_optimize_argument_to_selector(self):
        event = PaymentProviderWebhookEventFactory()

        results = service.list_webhook_events(
            provider_id=event.provider_id,
            optimize=False,
        )

        assert event.pk in set(results.values_list("pk", flat=True))


class TestUpdateWebhookEvent:
    def test_updates_mutable_event_fields(self):
        event = PaymentProviderWebhookEventFactory(
            event_type="payment.created",
            event_reference="evt-update-original",
            payload={"amount": 100},
            source="old-source",
            metadata={"version": 1},
        )
        occurred_at = timezone.now() - timedelta(hours=1)

        updated_event = service.update_webhook_event(
            event.pk,
            event_type="payment.updated",
            event_reference="evt-update-new",
            idempotency_key="idem-updated",
            payload={"amount": 250},
            source="new-source",
            occurred_at=occurred_at,
            metadata={"version": 2},
        )

        event.refresh_from_db()

        assert updated_event.pk == event.pk
        assert event.event_type == "payment.updated"
        assert event.event_reference == "evt-update-new"
        assert event.idempotency_key == "idem-updated"
        assert event.payload == {"amount": 250}
        assert event.source == "new-source"
        assert event.occurred_at == occurred_at
        assert event.metadata == {"version": 2}
        assert event.payload_hash == event.calculate_payload_hash()

    def test_updates_provider_account_when_explicitly_requested(self):
        event = PaymentProviderWebhookEventFactory()

        updated_event = service.update_webhook_event(
            event.pk,
            provider_account=None,
            update_provider_account=True,
        )

        assert updated_event.provider_account_id is None

    def test_does_not_change_provider_account_without_update_flag(self):
        event = PaymentProviderWebhookEventFactory()

        updated_event = service.update_webhook_event(
            event.pk,
            provider_account=None,
        )

        assert updated_event.provider_account_id == event.provider_account_id

    def test_preserves_fields_not_included_in_update(self):
        event = PaymentProviderWebhookEventFactory(
            event_type="payment.created",
            event_reference="evt-update-preserve",
            idempotency_key="idem-preserve",
            payload={"original": True},
            source="original-source",
            metadata={"original": True},
        )

        updated_event = service.update_webhook_event(
            event.pk,
            source="updated-source",
        )

        assert updated_event.event_type == "payment.created"
        assert updated_event.event_reference == "evt-update-preserve"
        assert updated_event.idempotency_key == "idem-preserve"
        assert updated_event.payload == {"original": True}
        assert updated_event.source == "updated-source"
        assert updated_event.metadata == {"original": True}

    def test_recalculates_payload_hash_when_payload_changes(self):
        event = PaymentProviderWebhookEventFactory(
            payload={"amount": 100},
        )
        original_hash = event.payload_hash

        updated_event = service.update_webhook_event(
            event.pk,
            payload={"amount": 200},
        )

        assert updated_event.payload_hash != original_hash
        assert updated_event.payload_hash == updated_event.calculate_payload_hash()

    def test_allows_empty_payload_and_metadata_objects(self):
        event = PaymentProviderWebhookEventFactory(
            payload={"existing": True},
            metadata={"existing": True},
        )

        updated_event = service.update_webhook_event(
            event.pk,
            payload={},
            metadata={},
        )

        assert updated_event.payload == {}
        assert updated_event.metadata == {}

    def test_rejects_invalid_payload(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                payload=["invalid"],
            )

    def test_rejects_invalid_metadata(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                metadata="invalid",
            )

    def test_rejects_empty_event_type(self):
        event = PaymentProviderWebhookEventFactory()

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                event_type=" ",
            )

    def test_rejects_duplicate_reference_for_same_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderWebhookEventFactory(
            provider=provider,
            event_reference="evt-update-duplicate",
        )
        event = PaymentProviderWebhookEventFactory(
            provider=provider,
        )

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                event_reference="evt-update-duplicate",
            )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_updates_to_terminal_events(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        else:
            event = PaymentProviderWebhookEventFactory.cancelled()

        original_source = event.source

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                source="changed",
            )

        event.refresh_from_db()
        assert event.source == original_source

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.update_webhook_event(
                uuid4(),
                source="updated",
            )

    def test_invalid_update_does_not_persist_partial_changes(self):
        event = PaymentProviderWebhookEventFactory(
            event_type="payment.created",
            source="original-source",
        )

        with pytest.raises(ValidationError):
            service.update_webhook_event(
                event.pk,
                event_type="payment.updated",
                payload=["invalid"],
            )

        event.refresh_from_db()

        assert event.event_type == "payment.created"
        assert event.source == "original-source"


class TestMarkWebhookEventProcessing:
    def test_moves_pending_event_to_processing(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        updated_event = service.mark_webhook_event_processing(event.pk)

        event.refresh_from_db()

        assert updated_event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert event.is_active is True
        assert event.failed_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""

    def test_moves_active_failed_event_to_processing(self):
        event = PaymentProviderWebhookEventFactory.failed(
            last_error_code="temporary_error",
            last_error_message="Temporary provider failure.",
        )

        updated_event = service.mark_webhook_event_processing(event.pk)

        assert updated_event.status == PaymentProviderWebhookEvent.Status.PROCESSING
        assert updated_event.failed_at is None
        assert updated_event.last_error_code == ""
        assert updated_event.last_error_message == ""

    def test_rejects_inactive_pending_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=False,
        )

        with pytest.raises(ValidationError):
            service.mark_webhook_event_processing(event.pk)

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PROCESSING,
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_event_in_disallowed_status(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        elif status == PaymentProviderWebhookEvent.Status.CANCELLED:
            event = PaymentProviderWebhookEventFactory.cancelled()
        else:
            event = PaymentProviderWebhookEventFactory(
                status=status,
                is_active=True,
            )

        with pytest.raises(ValidationError):
            service.mark_webhook_event_processing(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.mark_webhook_event_processing(uuid4())


class TestMarkWebhookEventProcessed:
    def test_marks_processing_event_as_processed(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            is_active=True,
        )
        processed_at = timezone.now() - timedelta(minutes=2)

        updated_event = service.mark_webhook_event_processed(
            event.pk,
            processed_at=processed_at,
        )

        event.refresh_from_db()

        assert updated_event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert event.processed_at == processed_at
        assert event.failed_at is None
        assert event.is_active is False
        assert event.last_error_code == ""
        assert event.last_error_message == ""

    def test_uses_current_time_when_processed_at_is_omitted(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        before_processing = timezone.now()

        updated_event = service.mark_webhook_event_processed(event.pk)

        after_processing = timezone.now()

        assert before_processing <= updated_event.processed_at <= after_processing

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PENDING,
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.FAILED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_event_not_in_processing_status(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        elif status == PaymentProviderWebhookEvent.Status.CANCELLED:
            event = PaymentProviderWebhookEventFactory.cancelled()
        elif status == PaymentProviderWebhookEvent.Status.FAILED:
            event = PaymentProviderWebhookEventFactory.failed()
        else:
            event = PaymentProviderWebhookEventFactory(status=status)

        with pytest.raises(ValidationError):
            service.mark_webhook_event_processed(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.mark_webhook_event_processed(uuid4())


class TestMarkWebhookEventFailed:
    def test_marks_processing_event_as_failed(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        failed_at = timezone.now() - timedelta(minutes=3)

        updated_event = service.mark_webhook_event_failed(
            event.pk,
            error_code="provider_timeout",
            error_message="The provider did not respond.",
            failed_at=failed_at,
        )

        event.refresh_from_db()

        assert updated_event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert event.failed_at == failed_at
        assert event.last_error_code == "provider_timeout"
        assert event.last_error_message == "The provider did not respond."
        assert event.is_active is True

    def test_allows_failure_without_error_details(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        updated_event = service.mark_webhook_event_failed(event.pk)

        assert updated_event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert updated_event.failed_at is not None
        assert updated_event.last_error_code == ""
        assert updated_event.last_error_message == ""

    def test_uses_current_time_when_failed_at_is_omitted(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )
        before_failure = timezone.now()

        updated_event = service.mark_webhook_event_failed(event.pk)

        after_failure = timezone.now()

        assert before_failure <= updated_event.failed_at <= after_failure

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PENDING,
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.FAILED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_event_not_in_processing_status(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        elif status == PaymentProviderWebhookEvent.Status.CANCELLED:
            event = PaymentProviderWebhookEventFactory.cancelled()
        elif status == PaymentProviderWebhookEvent.Status.FAILED:
            event = PaymentProviderWebhookEventFactory.failed()
        else:
            event = PaymentProviderWebhookEventFactory(status=status)

        with pytest.raises(ValidationError):
            service.mark_webhook_event_failed(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.mark_webhook_event_failed(uuid4())


class TestCancelWebhookEvent:
    def test_cancels_pending_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )
        cancelled_at = timezone.now() - timedelta(minutes=1)

        updated_event = service.cancel_webhook_event(
            event.pk,
            cancelled_at=cancelled_at,
        )

        event.refresh_from_db()

        assert updated_event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert event.cancelled_at == cancelled_at
        assert event.is_active is False

    def test_cancels_processing_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
        )

        updated_event = service.cancel_webhook_event(event.pk)

        assert updated_event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert updated_event.cancelled_at is not None
        assert updated_event.is_active is False

    def test_cancels_failed_event(self):
        event = PaymentProviderWebhookEventFactory.failed()

        updated_event = service.cancel_webhook_event(event.pk)

        assert updated_event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert updated_event.is_active is False

    def test_rejects_cancelling_processed_event(self):
        event = PaymentProviderWebhookEventFactory.processed()

        with pytest.raises(ValidationError):
            service.cancel_webhook_event(event.pk)

    def test_rejects_cancelling_cancelled_event_again(self):
        event = PaymentProviderWebhookEventFactory.cancelled()

        with pytest.raises(ValidationError):
            service.cancel_webhook_event(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.cancel_webhook_event(uuid4())


class TestRetryFailedWebhookEvent:
    def test_moves_failed_event_back_to_pending(self):
        event = PaymentProviderWebhookEventFactory.failed(
            last_error_code="temporary_failure",
            last_error_message="The provider is temporarily unavailable.",
        )

        updated_event = service.retry_failed_webhook_event(event.pk)

        event.refresh_from_db()

        assert updated_event.status == PaymentProviderWebhookEvent.Status.PENDING
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING
        assert event.failed_at is None
        assert event.last_error_code == ""
        assert event.last_error_message == ""
        assert event.is_active is True

    def test_preserves_other_event_data_when_retrying(self):
        event = PaymentProviderWebhookEventFactory.failed(
            event_type="payment.succeeded",
            event_reference="evt-retry-preserve",
            payload={"amount": 1500},
            metadata={"source": "gateway"},
            idempotency_key="idem-retry-preserve",
        )

        updated_event = service.retry_failed_webhook_event(event.pk)

        assert updated_event.event_type == "payment.succeeded"
        assert updated_event.event_reference == "evt-retry-preserve"
        assert updated_event.payload == {"amount": 1500}
        assert updated_event.metadata == {"source": "gateway"}
        assert updated_event.idempotency_key == "idem-retry-preserve"

    def test_rejects_retry_for_inactive_failed_event(self):
        event = PaymentProviderWebhookEventFactory.failed(
            is_active=False,
        )

        with pytest.raises(ValidationError):
            service.retry_failed_webhook_event(event.pk)

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PENDING,
            PaymentProviderWebhookEvent.Status.PROCESSING,
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_retry_when_event_is_not_failed(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        elif status == PaymentProviderWebhookEvent.Status.CANCELLED:
            event = PaymentProviderWebhookEventFactory.cancelled()
        else:
            event = PaymentProviderWebhookEventFactory(status=status)

        with pytest.raises(ValidationError):
            service.retry_failed_webhook_event(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.retry_failed_webhook_event(uuid4())


class TestDeactivateWebhookEvent:
    def test_deactivates_pending_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        updated_event = service.deactivate_webhook_event(event.pk)

        event.refresh_from_db()

        assert updated_event.is_active is False
        assert event.is_active is False
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING

    def test_deactivates_processing_event_without_changing_status(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            is_active=True,
        )

        updated_event = service.deactivate_webhook_event(event.pk)

        assert updated_event.is_active is False
        assert updated_event.status == PaymentProviderWebhookEvent.Status.PROCESSING

    def test_deactivates_failed_event_without_changing_failure_details(self):
        event = PaymentProviderWebhookEventFactory.failed(
            last_error_code="provider_error",
            last_error_message="Provider rejected the request.",
        )
        original_failed_at = event.failed_at

        updated_event = service.deactivate_webhook_event(event.pk)

        assert updated_event.is_active is False
        assert updated_event.status == PaymentProviderWebhookEvent.Status.FAILED
        assert updated_event.failed_at == original_failed_at
        assert updated_event.last_error_code == "provider_error"
        assert updated_event.last_error_message == "Provider rejected the request."

    def test_rejects_deactivating_processed_event(self):
        event = PaymentProviderWebhookEventFactory.processed()

        with pytest.raises(ValidationError):
            service.deactivate_webhook_event(event.pk)

    def test_rejects_deactivating_cancelled_event(self):
        event = PaymentProviderWebhookEventFactory.cancelled()

        with pytest.raises(ValidationError):
            service.deactivate_webhook_event(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.deactivate_webhook_event(uuid4())


class TestReactivateWebhookEvent:
    def test_reactivates_inactive_pending_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=False,
        )

        updated_event = service.reactivate_webhook_event(event.pk)

        event.refresh_from_db()

        assert updated_event.is_active is True
        assert event.is_active is True
        assert event.status == PaymentProviderWebhookEvent.Status.PENDING

    def test_reactivates_inactive_failed_event(self):
        event = PaymentProviderWebhookEventFactory.failed(
            is_active=False,
        )

        updated_event = service.reactivate_webhook_event(event.pk)

        assert updated_event.is_active is True
        assert updated_event.status == PaymentProviderWebhookEvent.Status.FAILED

    def test_preserves_other_event_data(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=False,
            payload={"amount": 750},
            metadata={"origin": "gateway"},
        )

        updated_event = service.reactivate_webhook_event(event.pk)

        assert updated_event.payload == {"amount": 750}
        assert updated_event.metadata == {"origin": "gateway"}

    def test_allows_reactivating_already_active_pending_event(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        updated_event = service.reactivate_webhook_event(event.pk)

        assert updated_event.is_active is True
        assert updated_event.status == PaymentProviderWebhookEvent.Status.PENDING

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderWebhookEvent.Status.PROCESSING,
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ],
    )
    def test_rejects_reactivation_for_disallowed_status(self, status):
        if status == PaymentProviderWebhookEvent.Status.PROCESSED:
            event = PaymentProviderWebhookEventFactory.processed()
        elif status == PaymentProviderWebhookEvent.Status.CANCELLED:
            event = PaymentProviderWebhookEventFactory.cancelled()
        else:
            event = PaymentProviderWebhookEventFactory(
                status=status,
                is_active=False,
            )

        with pytest.raises(ValidationError):
            service.reactivate_webhook_event(event.pk)

    def test_raises_does_not_exist_for_unknown_event(self):
        with pytest.raises(PaymentProviderWebhookEvent.DoesNotExist):
            service.reactivate_webhook_event(uuid4())


class TestWebhookEventLifecycleIntegration:
    def test_event_can_complete_successful_processing_lifecycle(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        processing_event = service.mark_webhook_event_processing(event.pk)
        processed_event = service.mark_webhook_event_processed(
            processing_event.pk,
        )

        assert processed_event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert processed_event.processed_at is not None
        assert processed_event.is_active is False

    def test_failed_event_can_be_retried_and_processed(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        processing_event = service.mark_webhook_event_processing(event.pk)
        failed_event = service.mark_webhook_event_failed(
            processing_event.pk,
            error_code="temporary_error",
            error_message="Temporary processing failure.",
        )
        pending_event = service.retry_failed_webhook_event(failed_event.pk)
        processing_retry = service.mark_webhook_event_processing(
            pending_event.pk,
        )
        processed_event = service.mark_webhook_event_processed(
            processing_retry.pk,
        )

        assert processed_event.status == PaymentProviderWebhookEvent.Status.PROCESSED
        assert processed_event.is_active is False
        assert processed_event.processed_at is not None
        assert processed_event.failed_at is None
        assert processed_event.last_error_code == ""
        assert processed_event.last_error_message == ""

    def test_event_can_be_deactivated_and_reactivated_before_processing(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        deactivated_event = service.deactivate_webhook_event(event.pk)

        assert deactivated_event.is_active is False

        with pytest.raises(ValidationError):
            service.mark_webhook_event_processing(event.pk)

        reactivated_event = service.reactivate_webhook_event(event.pk)
        processing_event = service.mark_webhook_event_processing(
            reactivated_event.pk,
        )

        assert processing_event.is_active is True
        assert processing_event.status == PaymentProviderWebhookEvent.Status.PROCESSING

    def test_event_can_be_cancelled_before_processing(self):
        event = PaymentProviderWebhookEventFactory(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            is_active=True,
        )

        cancelled_event = service.cancel_webhook_event(event.pk)

        assert cancelled_event.status == PaymentProviderWebhookEvent.Status.CANCELLED
        assert cancelled_event.is_active is False

        with pytest.raises(ValidationError):
            service.mark_webhook_event_processing(event.pk)