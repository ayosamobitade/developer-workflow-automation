from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_attempt import (
    PaymentProviderTransactionAttempt,
)
from core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_attempt_service import (
    PaymentProviderTransactionAttemptService,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_attempt_factory import (
    PaymentProviderTransactionAttemptFactory,
)


pytestmark = pytest.mark.django_db


Attempt = PaymentProviderTransactionAttempt
Service = PaymentProviderTransactionAttemptService


def create_attempt(**attributes):
    return PaymentProviderTransactionAttemptFactory.create(**attributes)


def create_attempt_for_transaction(transaction, **attributes):
    existing_numbers = list(
        Attempt.objects.filter(transaction=transaction).values_list(
            "attempt_number",
            flat=True,
        )
    )
    attributes.setdefault(
        "attempt_number",
        max(existing_numbers, default=0) + 1,
    )
    return create_attempt(transaction=transaction, **attributes)


class TestAttemptCreation:
    def test_create_attempt_with_required_transaction(self):
        parent_attempt = create_attempt()
        transaction = parent_attempt.transaction

        attempt = Service.create_attempt(transaction=transaction)

        assert attempt.pk is not None
        assert attempt.transaction == transaction
        assert attempt.attempt_number == 2
        assert attempt.attempt_type == Attempt.AttemptType.INITIAL
        assert attempt.outcome == Attempt.Outcome.PENDING
        assert attempt.source == Attempt.Source.PLATFORM
        assert attempt.started_at is not None
        assert attempt.request_metadata == {}
        assert attempt.response_metadata == {}
        assert attempt.metadata == {}

    def test_create_attempt_uses_next_available_attempt_number(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction

        second_attempt = Service.create_attempt(transaction=transaction)
        third_attempt = Service.create_attempt(transaction=transaction)

        assert first_attempt.attempt_number == 1
        assert second_attempt.attempt_number == 2
        assert third_attempt.attempt_number == 3

    def test_create_attempt_accepts_explicit_attempt_number(self):
        existing_attempt = create_attempt()
        transaction = existing_attempt.transaction

        attempt = Service.create_attempt(
            transaction=transaction,
            attempt_number=5,
            attempt_type=Attempt.AttemptType.MANUAL,
            source=Attempt.Source.ADMIN,
            request_metadata={"channel": "admin"},
            response_metadata={"received": True},
            metadata={"reason": "manual retry"},
        )

        assert attempt.attempt_number == 5
        assert attempt.attempt_type == Attempt.AttemptType.MANUAL
        assert attempt.source == Attempt.Source.ADMIN
        assert attempt.request_metadata == {"channel": "admin"}
        assert attempt.response_metadata == {"received": True}
        assert attempt.metadata == {"reason": "manual retry"}

    def test_create_attempt_rejects_missing_transaction(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.create_attempt(transaction=None)

        assert "transaction" in exc_info.value.message_dict

    def test_create_attempt_rejects_duplicate_attempt_number(self):
        existing_attempt = create_attempt()

        with pytest.raises(ValidationError):
            Service.create_attempt(
                transaction=existing_attempt.transaction,
                attempt_number=existing_attempt.attempt_number,
            )

    def test_create_attempt_rejects_duplicate_idempotency_key_for_transaction(
        self,
    ):
        existing_attempt = create_attempt(idempotency_key="shared-key")

        with pytest.raises(ValidationError):
            Service.create_attempt(
                transaction=existing_attempt.transaction,
                idempotency_key="shared-key",
            )

    def test_create_attempt_rejects_duplicate_provider_reference_for_transaction(
        self,
    ):
        existing_attempt = create_attempt(
            provider_reference="provider-reference-001",
        )

        with pytest.raises(ValidationError):
            Service.create_attempt(
                transaction=existing_attempt.transaction,
                provider_reference="provider-reference-001",
            )

    def test_create_retry_attempt_assigns_retry_type_and_next_number(self):
        first_attempt = create_attempt()
        retry = Service.create_retry_attempt(
            first_attempt.transaction,
            source=Attempt.Source.SYSTEM,
            request_id="retry-request-001",
        )

        assert retry.attempt_number == first_attempt.attempt_number + 1
        assert retry.attempt_type == Attempt.AttemptType.RETRY
        assert retry.source == Attempt.Source.SYSTEM
        assert retry.request_id == "retry-request-001"

    def test_create_failover_attempt_assigns_failover_type(self):
        first_attempt = create_attempt()

        failover = Service.create_failover_attempt(
            first_attempt.transaction,
            provider_reference="failover-reference",
        )

        assert failover.attempt_number == first_attempt.attempt_number + 1
        assert failover.attempt_type == Attempt.AttemptType.FAILOVER
        assert failover.provider_reference == "failover-reference"

    def test_create_recovery_attempt_uses_system_source_by_default(self):
        first_attempt = create_attempt()

        recovery = Service.create_recovery_attempt(
            first_attempt.transaction,
            correlation_id="recovery-correlation",
        )

        assert recovery.attempt_number == first_attempt.attempt_number + 1
        assert recovery.attempt_type == Attempt.AttemptType.RECOVERY
        assert recovery.source == Attempt.Source.SYSTEM
        assert recovery.correlation_id == "recovery-correlation"


class TestAttemptUpdates:
    def test_update_attempt_accepts_model_instance(self):
        attempt = create_attempt()

        updated = Service.update_attempt(
            attempt,
            provider_reference=" updated-reference ",
            request_id=" updated-request ",
            metadata={"updated": True},
        )

        updated.refresh_from_db()

        assert updated.pk == attempt.pk
        assert updated.provider_reference == "updated-reference"
        assert updated.request_id == "updated-request"
        assert updated.metadata == {"updated": True}

    def test_update_attempt_accepts_primary_key(self):
        attempt = create_attempt()

        updated = Service.update_attempt(
            attempt.pk,
            correlation_id="correlation-updated",
        )

        assert updated.pk == attempt.pk
        assert updated.correlation_id == "correlation-updated"

    def test_update_attempt_accepts_matching_update_fields(self):
        attempt = create_attempt()

        updated = Service.update_attempt(
            attempt,
            update_fields={"request_id", "correlation_id"},
            request_id="request-updated",
            correlation_id="correlation-updated",
        )

        assert updated.request_id == "request-updated"
        assert updated.correlation_id == "correlation-updated"

    def test_update_attempt_rejects_mismatched_update_fields(self):
        attempt = create_attempt()

        with pytest.raises(ValidationError):
            Service.update_attempt(
                attempt,
                update_fields={"request_id"},
                request_id="request-updated",
                correlation_id="correlation-updated",
            )

    def test_update_attempt_rejects_protected_fields(self):
        attempt = create_attempt()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_attempt(
                attempt,
                transaction=attempt.transaction,
            )

        assert "fields" in exc_info.value.message_dict

    def test_update_attempt_rejects_unknown_attempt(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.update_attempt("")

        assert "attempt" in exc_info.value.message_dict


class TestAttemptLifecycle:
    def test_start_processing_transitions_pending_attempt(self):
        attempt = create_attempt()

        processing = Service.start_processing(
            attempt,
            provider_reference="processing-reference",
            request_id="processing-request",
            correlation_id="processing-correlation",
            request_metadata={"operation": "charge"},
        )

        processing.refresh_from_db()

        assert processing.outcome == Attempt.Outcome.PROCESSING
        assert processing.processing_started_at is not None
        assert processing.provider_reference == "processing-reference"
        assert processing.request_id == "processing-request"
        assert processing.correlation_id == "processing-correlation"
        assert processing.request_metadata == {"operation": "charge"}

    def test_start_processing_uses_supplied_timestamp(self):
        attempt = create_attempt()
        processing_started_at = timezone.now() + timedelta(seconds=1)

        processing = Service.start_processing(
            attempt,
            processing_started_at=processing_started_at,
        )

        assert processing.processing_started_at == processing_started_at

    def test_start_processing_rejects_non_pending_attempt(self):
        attempt = create_attempt(outcome=Attempt.Outcome.PROCESSING)

        with pytest.raises(ValidationError) as exc_info:
            Service.start_processing(attempt)

        assert "outcome" in exc_info.value.message_dict

    def test_mark_successful_sets_success_lifecycle_fields(self):
        attempt = create_attempt()
        completed_at = timezone.now() + timedelta(seconds=1)

        successful = Service.mark_successful(
            attempt,
            completed_at=completed_at,
            duration_ms=1250,
            provider_reference="successful-reference",
            provider_response_code="00",
            provider_response_message="Approved",
            response_metadata={"approved": True},
            metadata={"settled": True},
        )

        successful.refresh_from_db()

        assert successful.outcome == Attempt.Outcome.SUCCESS
        assert successful.completed_at == completed_at
        assert successful.failed_at is None
        assert successful.cancelled_at is None
        assert successful.expired_at is None
        assert successful.failure_code == ""
        assert successful.failure_message == ""
        assert successful.duration_ms == 1250
        assert successful.provider_reference == "successful-reference"
        assert successful.provider_response_code == "00"
        assert successful.provider_response_message == "Approved"
        assert successful.response_metadata == {"approved": True}
        assert successful.metadata == {"settled": True}

    def test_mark_failed_requires_failure_details(self):
        attempt = create_attempt()

        with pytest.raises(ValidationError) as exc_info:
            Service.mark_failed(attempt)

        assert "failure_message" in exc_info.value.message_dict

    def test_mark_failed_accepts_failure_code(self):
        attempt = create_attempt()
        failed_at = timezone.now() + timedelta(seconds=1)

        failed = Service.mark_failed(
            attempt,
            failure_code="INSUFFICIENT_FUNDS",
            failed_at=failed_at,
            duration_ms=850,
            provider_response_code="51",
            provider_response_message="Insufficient funds",
            response_metadata={"declined": True},
        )

        failed.refresh_from_db()

        assert failed.outcome == Attempt.Outcome.FAILURE
        assert failed.failed_at == failed_at
        assert failed.completed_at is None
        assert failed.failure_code == "INSUFFICIENT_FUNDS"
        assert failed.duration_ms == 850
        assert failed.provider_response_code == "51"
        assert failed.provider_response_message == "Insufficient funds"
        assert failed.response_metadata == {"declined": True}

    def test_mark_failed_accepts_failure_message_without_code(self):
        attempt = create_attempt()

        failed = Service.mark_failed(
            attempt,
            failure_message="The provider could not process the request.",
        )

        assert failed.outcome == Attempt.Outcome.FAILURE
        assert failed.failure_message == (
            "The provider could not process the request."
        )

    def test_mark_cancelled_sets_cancellation_timestamp(self):
        attempt = create_attempt()
        cancelled_at = timezone.now() + timedelta(seconds=1)

        cancelled = Service.mark_cancelled(
            attempt,
            cancelled_at=cancelled_at,
            duration_ms=300,
            metadata={"cancelled_by": "user"},
        )

        cancelled.refresh_from_db()

        assert cancelled.outcome == Attempt.Outcome.CANCELLED
        assert cancelled.cancelled_at == cancelled_at
        assert cancelled.completed_at is None
        assert cancelled.failed_at is None
        assert cancelled.expired_at is None
        assert cancelled.duration_ms == 300
        assert cancelled.metadata == {"cancelled_by": "user"}

    def test_mark_expired_sets_expiration_timestamp(self):
        attempt = create_attempt()
        expired_at = timezone.now() + timedelta(seconds=1)

        expired = Service.mark_expired(
            attempt,
            expired_at=expired_at,
            duration_ms=500,
            metadata={"expiration_reason": "timeout"},
        )

        expired.refresh_from_db()

        assert expired.outcome == Attempt.Outcome.EXPIRED
        assert expired.expired_at == expired_at
        assert expired.completed_at is None
        assert expired.failed_at is None
        assert expired.cancelled_at is None
        assert expired.duration_ms == 500
        assert expired.metadata == {"expiration_reason": "timeout"}

    def test_mark_unknown_clears_terminal_timestamps(self):
        attempt = create_attempt()

        unknown = Service.mark_unknown(
            attempt,
            metadata={"provider_result": "indeterminate"},
        )

        unknown.refresh_from_db()

        assert unknown.outcome == Attempt.Outcome.UNKNOWN
        assert unknown.completed_at is None
        assert unknown.failed_at is None
        assert unknown.cancelled_at is None
        assert unknown.expired_at is None
        assert unknown.metadata == {"provider_result": "indeterminate"}

    @pytest.mark.parametrize(
        "transition",
        [
            Service.mark_successful,
            Service.mark_failed,
            Service.mark_cancelled,
            Service.mark_expired,
            Service.mark_unknown,
        ],
    )
    def test_terminal_attempt_cannot_transition_again(self, transition):
        attempt = create_attempt(
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            if transition is Service.mark_failed:
                transition(attempt, failure_code="DECLINED")
            else:
                transition(attempt)

        assert "outcome" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "outcome,transition",
        [
            (Attempt.Outcome.FAILURE, Service.mark_successful),
            (Attempt.Outcome.CANCELLED, Service.mark_expired),
            (Attempt.Outcome.EXPIRED, Service.mark_cancelled),
        ],
    )
    def test_all_terminal_outcomes_are_immutable(self, outcome, transition):
        timestamp = timezone.now() + timedelta(seconds=1)
        timestamp_fields = {
            Attempt.Outcome.SUCCESS: {"completed_at": timestamp},
            Attempt.Outcome.FAILURE: {
                "failed_at": timestamp,
                "failure_code": "DECLINED",
            },
            Attempt.Outcome.CANCELLED: {"cancelled_at": timestamp},
            Attempt.Outcome.EXPIRED: {"expired_at": timestamp},
        }

        attempt = create_attempt(
            outcome=outcome,
            **timestamp_fields[outcome],
        )

        with pytest.raises(ValidationError):
            if transition is Service.mark_failed:
                transition(attempt, failure_code="DECLINED")
            else:
                transition(attempt)


class TestProviderResponseAndDuration:
    def test_record_provider_response_updates_response_and_identifiers(self):
        attempt = create_attempt()

        updated = Service.record_provider_response(
            attempt,
            response_code="00",
            response_message="Approved",
            response_metadata={"status": "approved"},
            provider_reference="provider-ref-002",
            request_id="provider-request-002",
            correlation_id="provider-correlation-002",
        )

        updated.refresh_from_db()

        assert updated.provider_response_code == "00"
        assert updated.provider_response_message == "Approved"
        assert updated.response_metadata == {"status": "approved"}
        assert updated.provider_reference == "provider-ref-002"
        assert updated.request_id == "provider-request-002"
        assert updated.correlation_id == "provider-correlation-002"

    def test_record_provider_response_preserves_optional_values_when_omitted(
        self,
    ):
        attempt = create_attempt(
            provider_reference="existing-reference",
            request_id="existing-request",
            correlation_id="existing-correlation",
            response_metadata={"existing": True},
        )

        updated = Service.record_provider_response(
            attempt,
            response_code="00",
            response_message="Received",
        )

        assert updated.provider_reference == "existing-reference"
        assert updated.request_id == "existing-request"
        assert updated.correlation_id == "existing-correlation"
        assert updated.response_metadata == {"existing": True}

    @pytest.mark.parametrize("duration_ms", [0, 1, 1000, 60000])
    def test_record_duration_accepts_non_negative_integers(self, duration_ms):
        attempt = create_attempt()

        updated = Service.record_duration(attempt, duration_ms)

        updated.refresh_from_db()

        assert updated.duration_ms == duration_ms

    @pytest.mark.parametrize(
        "duration_ms",
        [None, -1, -100, 1.5, "100", True, False],
    )
    def test_record_duration_rejects_invalid_values(self, duration_ms):
        attempt = create_attempt()

        with pytest.raises(ValidationError) as exc_info:
            Service.record_duration(attempt, duration_ms)

        assert "duration_ms" in exc_info.value.message_dict


class TestAttemptStatus:
    def test_assign_status_rejects_none(self):
        attempt = create_attempt()

        with pytest.raises(ValidationError) as exc_info:
            Service.assign_status(attempt, None)

        assert "status" in exc_info.value.message_dict

    def test_clear_status_removes_optional_status(self):
        attempt = create_attempt()

        updated = Service.clear_status(attempt)

        updated.refresh_from_db()

        assert updated.status is None


class TestAttemptDeletion:
    def test_delete_attempt_deletes_record_and_returns_true(self):
        attempt = create_attempt()
        attempt_id = attempt.pk

        result = Service.delete_attempt(attempt)

        assert result is True
        assert not Attempt.objects.filter(pk=attempt_id).exists()

    def test_delete_attempt_accepts_primary_key(self):
        attempt = create_attempt()
        attempt_id = attempt.pk

        result = Service.delete_attempt(attempt_id)

        assert result is True
        assert not Attempt.objects.filter(pk=attempt_id).exists()

    def test_delete_attempt_rejects_unknown_attempt(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.delete_attempt("")

        assert "attempt" in exc_info.value.message_dict

    def test_delete_attempts_for_transaction_deletes_only_matching_attempts(
        self,
    ):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        create_attempt_for_transaction(transaction)
        unrelated_attempt = create_attempt()

        deleted_count = Service.delete_attempts_for_transaction(transaction)

        assert deleted_count == 2
        assert not Attempt.objects.filter(transaction=transaction).exists()
        assert Attempt.objects.filter(pk=unrelated_attempt.pk).exists()

    def test_delete_attempts_for_transaction_rejects_none(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.delete_attempts_for_transaction(None)

        assert "transaction" in exc_info.value.message_dict


class TestAttemptRetrieval:
    def test_get_attempt_returns_matching_record(self):
        attempt = create_attempt()

        result = Service.get_attempt(attempt.pk)

        assert result == attempt

    def test_get_attempt_returns_none_for_unknown_id(self):
        assert Service.get_attempt("00000000-0000-0000-0000-000000000001") is None

    def test_get_attempt_or_raise_returns_matching_record(self):
        attempt = create_attempt()

        assert Service.get_attempt_or_raise(attempt.pk) == attempt

    def test_get_attempt_or_raise_raises_for_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_attempt_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

        assert "attempt" in exc_info.value.message_dict

    def test_get_attempt_by_transaction_and_number(self):
        attempt = create_attempt()

        result = Service.get_attempt_by_transaction_and_number(
            attempt.transaction,
            attempt.attempt_number,
        )

        assert result == attempt

    def test_get_attempt_by_idempotency_key(self):
        attempt = create_attempt(idempotency_key="lookup-idempotency-key")

        result = Service.get_attempt_by_idempotency_key(
            attempt.transaction,
            "lookup-idempotency-key",
        )

        assert result == attempt

    def test_get_attempt_by_provider_reference(self):
        attempt = create_attempt(provider_reference="lookup-provider-reference")

        result = Service.get_attempt_by_provider_reference(
            attempt.transaction,
            "lookup-provider-reference",
        )

        assert result == attempt

    def test_get_attempt_by_request_id(self):
        attempt = create_attempt(request_id="lookup-request-id")

        result = Service.get_attempt_by_request_id("lookup-request-id")

        assert result == attempt

    def test_get_attempts_by_correlation_id(self):
        attempt = create_attempt(correlation_id="lookup-correlation-id")

        results = Service.get_attempts_by_correlation_id(
            "lookup-correlation-id"
        )

        assert list(results) == [attempt]

    def test_get_attempt_queryset_returns_attempts(self):
        attempt = create_attempt()

        assert attempt in Service.get_attempt_queryset()

    def test_get_attempts_applies_selector_filters(self):
        first_attempt = create_attempt(
            outcome=Attempt.Outcome.PENDING,
            source=Attempt.Source.PLATFORM,
        )
        create_attempt(
            outcome=Attempt.Outcome.UNKNOWN,
            source=Attempt.Source.SYSTEM,
        )

        results = Service.get_attempts(
            outcome=Attempt.Outcome.PENDING,
            source=Attempt.Source.PLATFORM,
        )

        assert list(results) == [first_attempt]

    def test_get_attempts_accepts_custom_queryset(self):
        first_attempt = create_attempt()
        second_attempt = create_attempt()

        results = Service.get_attempts(
            queryset=Attempt.objects.filter(pk=first_attempt.pk),
        )

        assert list(results) == [first_attempt]
        assert second_attempt not in results

    def test_get_attempts_by_transaction(self):
        first_attempt = create_attempt()
        second_attempt = create_attempt_for_transaction(
            first_attempt.transaction
        )
        unrelated_attempt = create_attempt()

        results = Service.get_attempts_by_transaction(
            first_attempt.transaction
        )

        assert set(results) == {first_attempt, second_attempt}
        assert unrelated_attempt not in results

    def test_get_attempts_by_provider(self):
        attempt = create_attempt()

        results = Service.get_attempts_by_provider(
            attempt.transaction.provider
        )

        assert attempt in results

    def test_get_attempts_by_outcome(self):
        successful = create_attempt(
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )
        create_attempt()

        results = Service.get_attempts_by_outcome(Attempt.Outcome.SUCCESS)

        assert list(results) == [successful]

    def test_get_attempts_by_type(self):
        retry = create_attempt(attempt_type=Attempt.AttemptType.RETRY)
        create_attempt(attempt_type=Attempt.AttemptType.INITIAL)

        results = Service.get_attempts_by_type(Attempt.AttemptType.RETRY)

        assert list(results) == [retry]

    def test_get_attempts_by_source(self):
        system_attempt = create_attempt(source=Attempt.Source.SYSTEM)
        create_attempt(source=Attempt.Source.PLATFORM)

        results = Service.get_attempts_by_source(Attempt.Source.SYSTEM)

        assert list(results) == [system_attempt]

    def test_get_attempts_by_request_id(self):
        attempt = create_attempt(request_id="request-filter-value")
        create_attempt(request_id="another-request")

        results = Service.get_attempts_by_request_id("request-filter-value")

        assert list(results) == [attempt]

    def test_get_attempts_by_provider_reference(self):
        attempt = create_attempt(provider_reference="reference-filter-value")
        create_attempt(provider_reference="another-reference")

        results = Service.get_attempts_by_provider_reference(
            "reference-filter-value"
        )

        assert list(results) == [attempt]

    def test_get_attempts_by_idempotency_key(self):
        attempt = create_attempt(idempotency_key="idempotency-filter-value")
        create_attempt(idempotency_key="another-idempotency-key")

        results = Service.get_attempts_by_idempotency_key(
            "idempotency-filter-value"
        )

        assert list(results) == [attempt]


class TestAttemptSequenceAndAggregates:
    def test_get_next_attempt_number_returns_one_for_empty_transaction(self):
        attempt = create_attempt()
        transaction = attempt.transaction

        Service.delete_attempt(attempt)

        assert Service.get_next_attempt_number(transaction) == 1

    def test_get_next_attempt_number_returns_next_sequence(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        create_attempt_for_transaction(transaction)

        assert Service.get_next_attempt_number(transaction) == 3

    def test_get_next_attempt_number_returns_one_for_none(self):
        assert Service.get_next_attempt_number(None) == 1

    def test_get_latest_attempt_returns_highest_attempt_number(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        second_attempt = create_attempt_for_transaction(transaction)
        third_attempt = create_attempt_for_transaction(transaction)

        assert Service.get_latest_attempt(transaction) == third_attempt
        assert Service.get_latest_attempt(transaction) != first_attempt
        assert Service.get_latest_attempt(transaction) != second_attempt

    def test_get_first_attempt_returns_lowest_attempt_number(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        create_attempt_for_transaction(transaction)
        create_attempt_for_transaction(transaction)

        assert Service.get_first_attempt(transaction) == first_attempt

    def test_get_attempt_count_supports_transaction_filter(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        create_attempt_for_transaction(transaction)
        create_attempt()

        assert Service.get_attempt_count(transaction=transaction) == 2

    def test_get_attempt_count_supports_outcome_filter(self):
        transaction_attempt = create_attempt()
        transaction = transaction_attempt.transaction

        create_attempt_for_transaction(
            transaction,
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )
        create_attempt_for_transaction(
            transaction,
            outcome=Attempt.Outcome.FAILURE,
            failed_at=timezone.now() + timedelta(seconds=1),
            failure_code="DECLINED",
        )

        assert Service.get_attempt_count(
            transaction=transaction,
            outcome=Attempt.Outcome.SUCCESS,
        ) == 1

    def test_get_attempts_grouped_by_outcome(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction

        create_attempt_for_transaction(
            transaction,
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )
        create_attempt_for_transaction(transaction)

        grouped = Service.get_attempts_grouped_by_outcome(
            transaction=transaction,
        )
        counts = {
            item["outcome"]: item["count"]
            for item in grouped
        }

        assert counts[Attempt.Outcome.PENDING] == 2
        assert counts[Attempt.Outcome.SUCCESS] == 1

    def test_get_attempts_grouped_by_type(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction

        create_attempt_for_transaction(
            transaction,
            attempt_type=Attempt.AttemptType.RETRY,
        )
        create_attempt_for_transaction(
            transaction,
            attempt_type=Attempt.AttemptType.RETRY,
        )

        grouped = Service.get_attempts_grouped_by_type(
            transaction=transaction,
        )
        counts = {
            item["attempt_type"]: item["count"]
            for item in grouped
        }

        assert counts[Attempt.AttemptType.INITIAL] == 1
        assert counts[Attempt.AttemptType.RETRY] == 2


class TestAttemptOutcomeQueries:
    def test_get_successful_attempts(self):
        successful = create_attempt(
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )
        create_attempt()

        assert list(Service.get_successful_attempts()) == [successful]

    def test_get_failed_attempts(self):
        failed = create_attempt(
            outcome=Attempt.Outcome.FAILURE,
            failed_at=timezone.now() + timedelta(seconds=1),
            failure_code="DECLINED",
        )
        create_attempt()

        assert list(Service.get_failed_attempts()) == [failed]

    def test_get_pending_attempts(self):
        pending = create_attempt()
        create_attempt(
            outcome=Attempt.Outcome.UNKNOWN,
        )

        assert list(Service.get_pending_attempts()) == [pending]

    def test_get_processing_attempts(self):
        processing = create_attempt(
            outcome=Attempt.Outcome.PROCESSING,
            processing_started_at=timezone.now() + timedelta(seconds=1),
        )
        create_attempt()

        assert list(Service.get_processing_attempts()) == [processing]

    def test_get_terminal_attempts(self):
        successful = create_attempt(
            outcome=Attempt.Outcome.SUCCESS,
            completed_at=timezone.now() + timedelta(seconds=1),
        )
        failed = create_attempt(
            outcome=Attempt.Outcome.FAILURE,
            failed_at=timezone.now() + timedelta(seconds=1),
            failure_code="DECLINED",
        )
        create_attempt()

        assert set(Service.get_terminal_attempts()) == {successful, failed}

    def test_get_retry_attempts(self):
        retry = create_attempt(attempt_type=Attempt.AttemptType.RETRY)
        create_attempt()

        assert list(Service.get_retry_attempts()) == [retry]

    def test_get_failover_attempts(self):
        failover = create_attempt(attempt_type=Attempt.AttemptType.FAILOVER)
        create_attempt()

        assert list(Service.get_failover_attempts()) == [failover]

    def test_get_attempts_with_failure_details(self):
        failed = create_attempt(
            outcome=Attempt.Outcome.FAILURE,
            failed_at=timezone.now() + timedelta(seconds=1),
            failure_message="Provider unavailable",
        )
        create_attempt()

        assert list(Service.get_attempts_with_failure_details()) == [failed]


class TestAttemptTimeAndDurationQueries:
    def test_get_attempts_started_since(self):
        now = timezone.now()
        recent = create_attempt(started_at=now)
        create_attempt(started_at=now - timedelta(days=2))

        results = Service.get_attempts_started_since(
            now - timedelta(days=1)
        )

        assert recent in results
        assert results.count() == 1

    def test_get_attempts_completed_since(self):
        now = timezone.now()
        completed = create_attempt(
            outcome=Attempt.Outcome.SUCCESS,
            started_at=now - timedelta(minutes=1),
            completed_at=now,
        )
        create_attempt()

        results = Service.get_attempts_completed_since(
            now - timedelta(seconds=1)
        )

        assert list(results) == [completed]

    def test_get_attempts_failed_since(self):
        now = timezone.now()
        failed = create_attempt(
            outcome=Attempt.Outcome.FAILURE,
            started_at=now - timedelta(minutes=1),
            failed_at=now,
            failure_code="DECLINED",
        )
        create_attempt()

        results = Service.get_attempts_failed_since(
            now - timedelta(seconds=1)
        )

        assert list(results) == [failed]

    def test_get_attempts_with_duration(self):
        measured = create_attempt(duration_ms=1000)
        create_attempt()

        assert list(Service.get_attempts_with_duration()) == [measured]

    def test_get_attempts_without_duration(self):
        unmeasured = create_attempt()
        create_attempt(duration_ms=1000)

        assert unmeasured in Service.get_attempts_without_duration()
        assert Service.get_attempts_without_duration().count() == 1

    def test_get_long_running_attempts(self):
        long_running = create_attempt(duration_ms=5000)
        create_attempt(duration_ms=1000)
        create_attempt()

        results = Service.get_long_running_attempts(3000)

        assert list(results) == [long_running]


class TestAttemptHistoryAndReporting:
    def test_get_transaction_history_orders_by_attempt_number(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        third_attempt = create_attempt_for_transaction(
            transaction,
            attempt_number=3,
        )
        second_attempt = create_attempt_for_transaction(
            transaction,
            attempt_number=2,
        )

        results = Service.get_transaction_history(transaction)

        assert list(results) == [
            first_attempt,
            second_attempt,
            third_attempt,
        ]

    def test_get_attempts_for_amount_range(self):
        first_attempt = create_attempt(amount=Decimal("10.00"))
        transaction = first_attempt.transaction
        second_attempt = create_attempt_for_transaction(
            transaction,
            amount=Decimal("20.00"),
        )
        create_attempt(amount=Decimal("30.00"))

        results = Service.get_attempts_for_amount_range(
            Decimal("15.00"),
            Decimal("25.00"),
        )

        assert list(results) == [second_attempt]
        assert first_attempt not in results

    def test_get_attempts_for_amount_range_rejects_inverted_bounds(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_attempts_for_amount_range(
                Decimal("20.00"),
                Decimal("10.00"),
            )

        assert "amount" in exc_info.value.message_dict

    def test_get_attempts_for_metadata_value(self):
        matching = create_attempt(
            metadata={"checkout": {"channel": "web"}},
        )
        create_attempt(
            metadata={"checkout": {"channel": "mobile"}},
        )

        results = Service.get_attempts_for_metadata_value(
            "metadata",
            "checkout__channel",
            "web",
        )

        assert list(results) == [matching]

    def test_get_attempts_for_metadata_value_uses_allowed_field(self):
        matching = create_attempt(
            request_metadata={"request_type": "charge"},
        )
        create_attempt(
            request_metadata={"request_type": "refund"},
        )

        results = Service.get_attempts_for_metadata_value(
            "request_metadata",
            "request_type",
            "charge",
        )

        assert list(results) == [matching]

    def test_get_ordered_attempts_orders_ascending_by_requested_field(self):
        earlier = create_attempt(
            started_at=timezone.now() - timedelta(minutes=2),
        )
        later = create_attempt(
            started_at=timezone.now() - timedelta(minutes=1),
        )

        results = Service.get_ordered_attempts(order_by="started_at")

        assert list(results) == [earlier, later]

    def test_get_ordered_attempts_supports_descending_order(self):
        earlier = create_attempt(
            started_at=timezone.now() - timedelta(minutes=2),
        )
        later = create_attempt(
            started_at=timezone.now() - timedelta(minutes=1),
        )

        results = Service.get_ordered_attempts(
            order_by="started_at",
            descending=True,
        )

        assert list(results) == [later, earlier]

    def test_get_ordered_attempts_accepts_custom_queryset(self):
        first_attempt = create_attempt()
        second_attempt = create_attempt()

        results = Service.get_ordered_attempts(
            queryset=Attempt.objects.filter(pk=first_attempt.pk),
        )

        assert list(results) == [first_attempt]
        assert second_attempt not in results

    def test_get_attempts_with_related_data_returns_attempts(self):
        attempt = create_attempt()

        results = Service.get_attempts_with_related_data()

        assert attempt in results

    def test_get_dashboard_attempts_returns_attempts(self):
        attempt = create_attempt()

        results = Service.get_dashboard_attempts()

        assert attempt in results

    def test_get_recent_attempts_respects_limit(self):
        attempts = [
            create_attempt(
                started_at=timezone.now() + timedelta(seconds=index),
            )
            for index in range(3)
        ]

        results = Service.get_recent_attempts(limit=2)

        assert len(results) == 2
        assert set(results).issubset(set(attempts))

    def test_get_recent_attempts_can_filter_by_transaction(self):
        first_attempt = create_attempt()
        transaction = first_attempt.transaction
        second_attempt = create_attempt_for_transaction(transaction)
        unrelated_attempt = create_attempt()

        results = Service.get_recent_attempts(
            transaction=transaction,
            limit=10,
        )

        assert set(results) == {first_attempt, second_attempt}
        assert unrelated_attempt not in results

    def test_get_attempts_for_provider_reconciliation(self):
        attempt = create_attempt()
        provider = attempt.transaction.provider

        results = Service.get_attempts_for_provider_reconciliation(provider)

        assert attempt in results