from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_attempt import (
    PaymentProviderTransactionAttempt,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_attempt_selector import (
    filter_payment_provider_transaction_attempts,
    get_failed_payment_provider_transaction_attempts,
    get_failover_payment_provider_transaction_attempts,
    get_first_payment_provider_transaction_attempt,
    get_latest_payment_provider_transaction_attempt,
    get_long_running_payment_provider_transaction_attempts,
    get_next_payment_provider_transaction_attempt_number,
    get_payment_provider_transaction_attempt_by_correlation_id,
    get_payment_provider_transaction_attempt_by_id,
    get_payment_provider_transaction_attempt_by_idempotency_key,
    get_payment_provider_transaction_attempt_by_provider_reference,
    get_payment_provider_transaction_attempt_by_request_id,
    get_payment_provider_transaction_attempt_by_transaction_and_number,
    get_payment_provider_transaction_attempt_count,
    get_payment_provider_transaction_attempt_queryset,
    get_payment_provider_transaction_attempts_by_correlation_id,
    get_payment_provider_transaction_attempts_by_idempotency_key,
    get_payment_provider_transaction_attempts_by_outcome,
    get_payment_provider_transaction_attempts_by_provider,
    get_payment_provider_transaction_attempts_by_provider_reference,
    get_payment_provider_transaction_attempts_by_request_id,
    get_payment_provider_transaction_attempts_by_source,
    get_payment_provider_transaction_attempts_by_status,
    get_payment_provider_transaction_attempts_by_transaction,
    get_payment_provider_transaction_attempts_by_type,
    get_payment_provider_transaction_attempts_completed_since,
    get_payment_provider_transaction_attempts_failed_since,
    get_payment_provider_transaction_attempts_for_amount_range,
    get_payment_provider_transaction_attempts_for_dashboard,
    get_payment_provider_transaction_attempts_for_metadata_value,
    get_payment_provider_transaction_attempts_for_provider_reconciliation,
    get_payment_provider_transaction_attempts_for_transaction_history,
    get_payment_provider_transaction_attempts_grouped_by_outcome,
    get_payment_provider_transaction_attempts_grouped_by_type,
    get_payment_provider_transaction_attempts_ordered,
    get_payment_provider_transaction_attempts_started_since,
    get_payment_provider_transaction_attempts_with_duration,
    get_payment_provider_transaction_attempts_with_failure_details,
    get_payment_provider_transaction_attempts_with_related_data,
    get_payment_provider_transaction_attempts_with_status,
    get_payment_provider_transaction_attempts_without_duration,
    get_payment_provider_transaction_attempts_without_status,
    get_pending_payment_provider_transaction_attempts,
    get_payment_provider_transaction_attempts_by_period,
    get_processing_payment_provider_transaction_attempts,
    get_recent_payment_provider_transaction_attempts,
    get_retry_payment_provider_transaction_attempts,
    get_successful_payment_provider_transaction_attempts,
    get_terminal_payment_provider_transaction_attempts,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_attempt_factory import (
    PaymentProviderTransactionAttemptFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def transaction_attempt():
    return PaymentProviderTransactionAttemptFactory()


@pytest.fixture
def attempt_set():
    transaction = PaymentProviderTransactionAttemptFactory().transaction
    now = timezone.now()

    pending = PaymentProviderTransactionAttemptFactory(
        transaction=transaction,
        attempt_number=1,
        outcome=PaymentProviderTransactionAttempt.Outcome.PENDING,
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.INITIAL,
        source=PaymentProviderTransactionAttempt.Source.PLATFORM,
        started_at=now - timedelta(minutes=5),
        provider_reference="provider-pending-001",
        idempotency_key="idempotency-pending-001",
        request_id="request-pending-001",
        correlation_id="correlation-shared",
        amount=Decimal("100.000000"),
        currency=transaction.currency,
        duration_ms=None,
        metadata={"environment": "test", "sequence": 1},
        request_metadata={"request_type": "charge"},
        response_metadata={},
    )

    processing = PaymentProviderTransactionAttemptFactory(
        transaction=transaction,
        attempt_number=2,
        outcome=PaymentProviderTransactionAttempt.Outcome.PROCESSING,
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY,
        source=PaymentProviderTransactionAttempt.Source.SYSTEM,
        started_at=now - timedelta(minutes=4),
        processing_started_at=now - timedelta(minutes=3),
        provider_reference="provider-processing-002",
        idempotency_key="idempotency-processing-002",
        request_id="request-processing-002",
        correlation_id="correlation-shared",
        amount=Decimal("100.000000"),
        currency=transaction.currency,
        duration_ms=1500,
        metadata={"environment": "test", "sequence": 2},
        request_metadata={"request_type": "retry"},
        response_metadata={"provider": "processing"},
    )

    successful = PaymentProviderTransactionAttemptFactory(
        transaction=transaction,
        attempt_number=3,
        outcome=PaymentProviderTransactionAttempt.Outcome.SUCCESS,
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.FAILOVER,
        source=PaymentProviderTransactionAttempt.Source.PROVIDER,
        started_at=now - timedelta(minutes=2),
        processing_started_at=now - timedelta(minutes=1, seconds=50),
        completed_at=now - timedelta(minutes=1),
        provider_reference="provider-success-003",
        idempotency_key="idempotency-success-003",
        request_id="request-success-003",
        correlation_id="correlation-success",
        amount=Decimal("90.000000"),
        currency=transaction.currency,
        duration_ms=5000,
        metadata={"environment": "live", "sequence": 3},
        request_metadata={"request_type": "failover"},
        response_metadata={"provider": "success"},
    )

    failed = PaymentProviderTransactionAttemptFactory(
        transaction=transaction,
        attempt_number=4,
        outcome=PaymentProviderTransactionAttempt.Outcome.FAILURE,
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.MANUAL,
        source=PaymentProviderTransactionAttempt.Source.ADMIN,
        started_at=now - timedelta(minutes=1),
        processing_started_at=now - timedelta(seconds=50),
        failed_at=now - timedelta(seconds=10),
        failure_code="DECLINED",
        failure_message="Payment was declined.",
        provider_reference="provider-failure-004",
        idempotency_key="idempotency-failure-004",
        request_id="request-failure-004",
        correlation_id="correlation-failure",
        amount=Decimal("80.000000"),
        currency=transaction.currency,
        duration_ms=40000,
        metadata={"environment": "test", "sequence": 4},
        request_metadata={"request_type": "manual"},
        response_metadata={"provider": "failure"},
    )

    return {
        "transaction": transaction,
        "pending": pending,
        "processing": processing,
        "successful": successful,
        "failed": failed,
        "now": now,
    }


def test_base_queryset_returns_optimized_queryset(transaction_attempt):
    queryset = get_payment_provider_transaction_attempt_queryset()

    assert isinstance(queryset, QuerySet)
    assert transaction_attempt in queryset
    assert queryset.query.select_related is not False
    assert queryset.query.order_by == ("transaction_id", "attempt_number")


def test_get_attempt_by_id_returns_matching_attempt(transaction_attempt):
    result = get_payment_provider_transaction_attempt_by_id(
        transaction_attempt.pk
    )

    assert result == transaction_attempt


def test_get_attempt_by_id_returns_none_for_missing_or_empty_id():
    assert get_payment_provider_transaction_attempt_by_id(None) is None
    assert (
        get_payment_provider_transaction_attempt_by_id(
            "00000000-0000-0000-0000-000000000000"
        )
        is None
    )


def test_get_attempt_by_transaction_and_number_returns_matching_attempt(
    transaction_attempt,
):
    result = get_payment_provider_transaction_attempt_by_transaction_and_number(
        transaction_attempt.transaction,
        transaction_attempt.attempt_number,
    )

    assert result == transaction_attempt


def test_get_attempt_by_transaction_and_number_handles_missing_arguments():
    assert (
        get_payment_provider_transaction_attempt_by_transaction_and_number(
            None, 1
        )
        is None
    )
    assert (
        get_payment_provider_transaction_attempt_by_transaction_and_number(
            object(), None
        )
        is None
    )


def test_get_attempt_by_idempotency_key_is_transaction_scoped(
    transaction_attempt,
):
    result = get_payment_provider_transaction_attempt_by_idempotency_key(
        transaction_attempt.transaction,
        f" {transaction_attempt.idempotency_key} ",
    )

    assert result == transaction_attempt


def test_get_attempt_by_idempotency_key_handles_missing_arguments(
    transaction_attempt,
):
    assert (
        get_payment_provider_transaction_attempt_by_idempotency_key(
            None, transaction_attempt.idempotency_key
        )
        is None
    )
    assert (
        get_payment_provider_transaction_attempt_by_idempotency_key(
            transaction_attempt.transaction, ""
        )
        is None
    )


def test_get_attempt_by_provider_reference_is_transaction_scoped(
    transaction_attempt,
):
    result = get_payment_provider_transaction_attempt_by_provider_reference(
        transaction_attempt.transaction,
        f" {transaction_attempt.provider_reference} ",
    )

    assert result == transaction_attempt


def test_get_attempt_by_provider_reference_handles_missing_arguments(
    transaction_attempt,
):
    assert (
        get_payment_provider_transaction_attempt_by_provider_reference(
            None, transaction_attempt.provider_reference
        )
        is None
    )
    assert (
        get_payment_provider_transaction_attempt_by_provider_reference(
            transaction_attempt.transaction, ""
        )
        is None
    )


def test_get_attempt_by_request_id_returns_matching_attempt(transaction_attempt):
    result = get_payment_provider_transaction_attempt_by_request_id(
        f" {transaction_attempt.request_id} "
    )

    assert result == transaction_attempt


def test_get_attempt_by_request_id_handles_empty_value():
    assert get_payment_provider_transaction_attempt_by_request_id("") is None


def test_get_attempts_by_correlation_id_returns_matching_attempts(attempt_set):
    results = get_payment_provider_transaction_attempt_by_correlation_id(
        " correlation-shared "
    )

    assert set(results) == {
        attempt_set["pending"],
        attempt_set["processing"],
    }


def test_get_attempts_by_correlation_id_returns_empty_queryset_for_empty_value():
    results = get_payment_provider_transaction_attempt_by_correlation_id("")

    assert isinstance(results, QuerySet)
    assert not results.exists()


def test_filter_attempts_by_transaction_and_number(attempt_set):
    results = filter_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"],
        attempt_number=2,
    )

    assert list(results) == [attempt_set["processing"]]


def test_filter_attempts_by_provider_and_provider_account(attempt_set):
    transaction = attempt_set["transaction"]

    results = filter_payment_provider_transaction_attempts(
        provider=transaction.provider,
        provider_account=transaction.provider_account,
    )

    assert set(results) == {
        attempt_set["pending"],
        attempt_set["processing"],
        attempt_set["successful"],
        attempt_set["failed"],
    }


def test_filter_attempts_by_attempt_number_range(attempt_set):
    results = filter_payment_provider_transaction_attempts(
        attempt_number_min=2,
        attempt_number_max=3,
    )

    assert set(results) == {
        attempt_set["processing"],
        attempt_set["successful"],
    }


def test_filter_attempts_by_attempt_type_and_type_list(attempt_set):
    retry_results = filter_payment_provider_transaction_attempts(
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY
    )
    multiple_results = filter_payment_provider_transaction_attempts(
        attempt_types=[
            PaymentProviderTransactionAttempt.AttemptType.INITIAL,
            PaymentProviderTransactionAttempt.AttemptType.FAILOVER,
        ]
    )

    assert list(retry_results) == [attempt_set["processing"]]
    assert set(multiple_results) == {
        attempt_set["pending"],
        attempt_set["successful"],
    }


def test_filter_attempts_by_outcome_and_outcome_list(attempt_set):
    pending_results = filter_payment_provider_transaction_attempts(
        outcome=PaymentProviderTransactionAttempt.Outcome.PENDING
    )
    multiple_results = filter_payment_provider_transaction_attempts(
        outcomes=[
            PaymentProviderTransactionAttempt.Outcome.SUCCESS,
            PaymentProviderTransactionAttempt.Outcome.FAILURE,
        ]
    )

    assert list(pending_results) == [attempt_set["pending"]]
    assert set(multiple_results) == {
        attempt_set["successful"],
        attempt_set["failed"],
    }


def test_filter_attempts_by_source_and_source_list(attempt_set):
    admin_results = filter_payment_provider_transaction_attempts(
        source=PaymentProviderTransactionAttempt.Source.ADMIN
    )
    multiple_results = filter_payment_provider_transaction_attempts(
        sources=[
            PaymentProviderTransactionAttempt.Source.PLATFORM,
            PaymentProviderTransactionAttempt.Source.PROVIDER,
        ]
    )

    assert list(admin_results) == [attempt_set["failed"]]
    assert set(multiple_results) == {
        attempt_set["pending"],
        attempt_set["successful"],
    }


def test_filter_attempts_by_identifiers_and_currency(attempt_set):
    pending = attempt_set["pending"]

    results = filter_payment_provider_transaction_attempts(
        provider_reference=f" {pending.provider_reference} ",
        idempotency_key=pending.idempotency_key,
        request_id=pending.request_id,
        correlation_id=pending.correlation_id,
        currency=pending.currency.lower(),
    )

    assert list(results) == [pending]


def test_filter_attempts_by_start_time_range(attempt_set):
    start = attempt_set["now"] - timedelta(minutes=4, seconds=30)
    end = attempt_set["now"] - timedelta(minutes=3, seconds=30)

    results = filter_payment_provider_transaction_attempts(
        started_after=start,
        started_before=end,
    )

    assert list(results) == [attempt_set["processing"]]


def test_filter_attempts_by_processing_time_range(attempt_set):
    processing = attempt_set["processing"]

    results = filter_payment_provider_transaction_attempts(
        processing_started_after=processing.processing_started_at,
        processing_started_before=processing.processing_started_at,
    )

    assert list(results) == [processing]


def test_filter_attempts_by_completion_and_failure_time(attempt_set):
    successful = attempt_set["successful"]
    failed = attempt_set["failed"]

    completed_results = filter_payment_provider_transaction_attempts(
        completed_after=successful.completed_at,
        completed_before=successful.completed_at,
    )
    failed_results = filter_payment_provider_transaction_attempts(
        failed_after=failed.failed_at,
        failed_before=failed.failed_at,
    )

    assert list(completed_results) == [successful]
    assert list(failed_results) == [failed]


def test_filter_attempts_by_created_and_updated_time(attempt_set):
    pending = attempt_set["pending"]

    created_results = filter_payment_provider_transaction_attempts(
        created_after=pending.created_at,
        created_before=pending.created_at,
    )
    updated_results = filter_payment_provider_transaction_attempts(
        updated_after=pending.updated_at,
        updated_before=pending.updated_at,
    )

    assert pending in created_results
    assert pending in updated_results


def test_filter_attempts_by_amount_and_duration_ranges(attempt_set):
    results = filter_payment_provider_transaction_attempts(
        amount_min=Decimal("90.000000"),
        amount_max=Decimal("100.000000"),
        duration_min=1000,
        duration_max=5000,
    )

    assert set(results) == {
        attempt_set["processing"],
        attempt_set["successful"],
    }


def test_filter_attempts_by_status_presence(attempt_set):
    without_status = filter_payment_provider_transaction_attempts(
        has_status=False
    )
    with_status = filter_payment_provider_transaction_attempts(
        has_status=True
    )

    assert set(without_status) == set(
        PaymentProviderTransactionAttempt.objects.filter(status__isnull=True)
    )
    assert set(with_status) == set(
        PaymentProviderTransactionAttempt.objects.filter(status__isnull=False)
    )


def test_filter_attempts_by_failure_details(attempt_set):
    with_details = filter_payment_provider_transaction_attempts(
        has_failure_details=True
    )
    without_details = filter_payment_provider_transaction_attempts(
        has_failure_details=False
    )

    assert list(with_details) == [attempt_set["failed"]]
    assert attempt_set["pending"] in without_details


@pytest.mark.parametrize(
    ("filter_name", "expected_key"),
    [
        ("is_successful", "successful"),
        ("is_failed", "failed"),
        ("is_pending", "pending"),
        ("is_processing", "processing"),
    ],
)
def test_filter_attempts_by_outcome_boolean(attempt_set, filter_name, expected_key):
    results = filter_payment_provider_transaction_attempts(
        **{filter_name: True}
    )

    assert list(results) == [attempt_set[expected_key]]


@pytest.mark.parametrize(
    ("filter_name", "excluded_key"),
    [
        ("is_successful", "successful"),
        ("is_failed", "failed"),
        ("is_pending", "pending"),
        ("is_processing", "processing"),
    ],
)
def test_filter_attempts_by_false_outcome_boolean(
    attempt_set,
    filter_name,
    excluded_key,
):
    results = filter_payment_provider_transaction_attempts(
        **{filter_name: False}
    )

    assert attempt_set[excluded_key] not in results


def test_filter_attempts_by_terminal_state(attempt_set):
    terminal = filter_payment_provider_transaction_attempts(
        is_terminal=True
    )
    non_terminal = filter_payment_provider_transaction_attempts(
        is_terminal=False
    )

    assert set(terminal) == {
        attempt_set["successful"],
        attempt_set["failed"],
    }
    assert set(non_terminal) == {
        attempt_set["pending"],
        attempt_set["processing"],
    }


def test_filter_attempts_by_retry_and_failover(attempt_set):
    retries = filter_payment_provider_transaction_attempts(is_retry=True)
    non_retries = filter_payment_provider_transaction_attempts(is_retry=False)
    failovers = filter_payment_provider_transaction_attempts(
        is_failover=True
    )

    assert list(retries) == [attempt_set["processing"]]
    assert attempt_set["processing"] not in non_retries
    assert list(failovers) == [attempt_set["successful"]]


def test_filter_attempts_preserves_supplied_queryset(attempt_set):
    supplied_queryset = PaymentProviderTransactionAttempt.objects.filter(
        transaction=attempt_set["transaction"]
    )

    results = filter_payment_provider_transaction_attempts(
        queryset=supplied_queryset,
        outcome=PaymentProviderTransactionAttempt.Outcome.PENDING,
    )

    assert list(results) == [attempt_set["pending"]]


def test_filter_attempts_by_metadata(attempt_set):
    results = filter_payment_provider_transaction_attempts(
        metadata_filters={
            "metadata": {"sequence": 3},
            "response_metadata": {"provider": "success"},
        }
    )

    assert list(results) == [attempt_set["successful"]]


def test_filter_attempts_ignores_unsupported_metadata_field(attempt_set):
    results = filter_payment_provider_transaction_attempts(
        metadata_filters={"unsupported": {"key": "value"}}
    )

    assert set(results) == set(
        PaymentProviderTransactionAttempt.objects.all()
    )


def test_get_attempts_by_transaction(attempt_set):
    results = get_payment_provider_transaction_attempts_by_transaction(
        attempt_set["transaction"]
    )

    assert set(results) == {
        attempt_set["pending"],
        attempt_set["processing"],
        attempt_set["successful"],
        attempt_set["failed"],
    }


def test_get_attempts_by_transaction_handles_missing_transaction():
    assert not get_payment_provider_transaction_attempts_by_transaction(
        None
    ).exists()


def test_get_attempts_by_provider(attempt_set):
    results = get_payment_provider_transaction_attempts_by_provider(
        attempt_set["transaction"].provider
    )

    assert set(results) == {
        attempt_set["pending"],
        attempt_set["processing"],
        attempt_set["successful"],
        attempt_set["failed"],
    }


def test_get_attempts_by_provider_handles_missing_provider():
    assert not get_payment_provider_transaction_attempts_by_provider(
        None
    ).exists()


def test_get_attempts_by_status(transaction_attempt):
    assert not get_payment_provider_transaction_attempts_by_status(
        transaction_attempt.status
    ).exists()


def test_get_attempts_by_status_handles_missing_status():
    assert not get_payment_provider_transaction_attempts_by_status(
        None
    ).exists()


def test_get_attempts_by_outcome(attempt_set):
    results = get_payment_provider_transaction_attempts_by_outcome(
        PaymentProviderTransactionAttempt.Outcome.SUCCESS
    )

    assert list(results) == [attempt_set["successful"]]


def test_get_attempts_by_type(attempt_set):
    results = get_payment_provider_transaction_attempts_by_type(
        PaymentProviderTransactionAttempt.AttemptType.RETRY
    )

    assert list(results) == [attempt_set["processing"]]


def test_get_attempts_by_source(attempt_set):
    results = get_payment_provider_transaction_attempts_by_source(
        PaymentProviderTransactionAttempt.Source.ADMIN
    )

    assert list(results) == [attempt_set["failed"]]


def test_get_attempts_by_request_id(attempt_set):
    results = get_payment_provider_transaction_attempts_by_request_id(
        " request-processing-002 "
    )

    assert list(results) == [attempt_set["processing"]]


def test_get_attempts_by_provider_reference(attempt_set):
    results = get_payment_provider_transaction_attempts_by_provider_reference(
        " provider-success-003 "
    )

    assert list(results) == [attempt_set["successful"]]


def test_get_attempts_by_idempotency_key(attempt_set):
    results = get_payment_provider_transaction_attempts_by_idempotency_key(
        " idempotency-failure-004 "
    )

    assert list(results) == [attempt_set["failed"]]


def test_get_attempts_by_period_filters_supported_timestamp(attempt_set):
    pending = attempt_set["pending"]

    results = get_payment_provider_transaction_attempts_by_period(
        pending.started_at,
        pending.started_at,
        field="started_at",
    )

    assert list(results) == [pending]


@pytest.mark.parametrize(
    "invalid_field",
    ["transaction", "provider_reference", "unknown_field"],
)
def test_get_attempts_by_period_rejects_unsupported_timestamp_field(
    invalid_field,
):
    results = get_payment_provider_transaction_attempts_by_period(
        timezone.now(),
        field=invalid_field,
    )

    assert not results.exists()


def test_get_attempts_by_period_requires_start():
    assert not get_payment_provider_transaction_attempts_by_period(
        None
    ).exists()


def test_get_recent_attempts_respects_limit_and_filters(attempt_set):
    transaction = attempt_set["transaction"]

    results = get_recent_payment_provider_transaction_attempts(
        limit=2,
        transaction=transaction,
        provider=transaction.provider,
    )

    assert len(results) == 2
    assert results[0].started_at >= results[1].started_at


def test_get_recent_attempts_with_zero_limit_returns_empty_queryset(
    attempt_set,
):
    results = get_recent_payment_provider_transaction_attempts(
        limit=0,
        transaction=attempt_set["transaction"],
    )

    assert list(results) == []


def test_get_latest_and_first_attempt(attempt_set):
    transaction = attempt_set["transaction"]

    assert (
        get_latest_payment_provider_transaction_attempt(transaction)
        == attempt_set["failed"]
    )
    assert (
        get_first_payment_provider_transaction_attempt(transaction)
        == attempt_set["pending"]
    )


def test_get_latest_and_first_attempt_handle_missing_transaction():
    assert get_latest_payment_provider_transaction_attempt(None) is None
    assert get_first_payment_provider_transaction_attempt(None) is None


def test_get_next_attempt_number(attempt_set):
    assert (
        get_next_payment_provider_transaction_attempt_number(
            attempt_set["transaction"]
        )
        == 5
    )


def test_get_next_attempt_number_for_transaction_without_attempts():
    transaction = PaymentProviderTransactionAttemptFactory().transaction

    PaymentProviderTransactionAttempt.objects.filter(
        transaction=transaction
    ).delete()

    assert get_next_payment_provider_transaction_attempt_number(
        transaction
    ) == 1


def test_get_next_attempt_number_handles_missing_transaction():
    assert get_next_payment_provider_transaction_attempt_number(None) == 1


def test_get_attempt_count_supports_optional_filters(attempt_set):
    transaction = attempt_set["transaction"]

    assert (
        get_payment_provider_transaction_attempt_count(
            transaction=transaction
        )
        == 4
    )
    assert (
        get_payment_provider_transaction_attempt_count(
            provider=transaction.provider,
            outcome=PaymentProviderTransactionAttempt.Outcome.SUCCESS,
        )
        == 1
    )
    assert (
        get_payment_provider_transaction_attempt_count(
            transaction=transaction,
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY,
            source=PaymentProviderTransactionAttempt.Source.SYSTEM,
        )
        == 1
    )


def test_attempts_grouped_by_outcome(attempt_set):
    results = list(
        get_payment_provider_transaction_attempts_grouped_by_outcome(
            transaction=attempt_set["transaction"]
        )
    )

    counts = {item["outcome"]: item["total"] for item in results}

    assert counts == {
        PaymentProviderTransactionAttempt.Outcome.PENDING: 1,
        PaymentProviderTransactionAttempt.Outcome.PROCESSING: 1,
        PaymentProviderTransactionAttempt.Outcome.SUCCESS: 1,
        PaymentProviderTransactionAttempt.Outcome.FAILURE: 1,
    }


def test_attempts_grouped_by_type(attempt_set):
    results = list(
        get_payment_provider_transaction_attempts_grouped_by_type(
            transaction=attempt_set["transaction"]
        )
    )

    counts = {item["attempt_type"]: item["total"] for item in results}

    assert counts == {
        PaymentProviderTransactionAttempt.AttemptType.INITIAL: 1,
        PaymentProviderTransactionAttempt.AttemptType.RETRY: 1,
        PaymentProviderTransactionAttempt.AttemptType.FAILOVER: 1,
        PaymentProviderTransactionAttempt.AttemptType.MANUAL: 1,
    }


def test_successful_attempt_selector(attempt_set):
    results = get_successful_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"],
        provider=attempt_set["transaction"].provider,
    )

    assert list(results) == [attempt_set["successful"]]


def test_failed_attempt_selector(attempt_set):
    results = get_failed_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["failed"]]


def test_pending_attempt_selector(attempt_set):
    results = get_pending_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["pending"]]


def test_processing_attempt_selector(attempt_set):
    results = get_processing_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["processing"]]


def test_terminal_attempt_selector(attempt_set):
    results = get_terminal_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert set(results) == {
        attempt_set["successful"],
        attempt_set["failed"],
    }


def test_retry_attempt_selector(attempt_set):
    results = get_retry_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["processing"]]


def test_failover_attempt_selector(attempt_set):
    results = get_failover_payment_provider_transaction_attempts(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["successful"]]


def test_attempts_with_failure_details(attempt_set):
    results = get_payment_provider_transaction_attempts_with_failure_details(
        transaction=attempt_set["transaction"]
    )

    assert list(results) == [attempt_set["failed"]]


def test_attempts_without_status(attempt_set):
    results = get_payment_provider_transaction_attempts_without_status()

    assert set(results) == set(
        PaymentProviderTransactionAttempt.objects.filter(status__isnull=True)
    )


def test_attempts_with_status():
    results = get_payment_provider_transaction_attempts_with_status()

    assert set(results) == set(
        PaymentProviderTransactionAttempt.objects.filter(status__isnull=False)
    )


def test_attempts_started_since_filters_start_timestamp(attempt_set):
    timestamp = attempt_set["processing"].started_at

    results = get_payment_provider_transaction_attempts_started_since(
        timestamp
    )

    assert attempt_set["processing"] in results
    assert attempt_set["pending"] not in results


def test_attempts_started_since_defaults_to_current_time():
    results = get_payment_provider_transaction_attempts_started_since()

    assert all(
        attempt.started_at >= timezone.now()
        for attempt in results
    )


def test_attempts_completed_since_filters_completion_timestamp(attempt_set):
    successful = attempt_set["successful"]

    results = get_payment_provider_transaction_attempts_completed_since(
        successful.completed_at
    )

    assert list(results) == [successful]


def test_attempts_failed_since_filters_failure_timestamp(attempt_set):
    failed = attempt_set["failed"]

    results = get_payment_provider_transaction_attempts_failed_since(
        failed.failed_at
    )

    assert list(results) == [failed]


def test_attempts_with_and_without_duration(attempt_set):
    with_duration = get_payment_provider_transaction_attempts_with_duration()
    without_duration = get_payment_provider_transaction_attempts_without_duration()

    assert set(with_duration) == {
        attempt_set["processing"],
        attempt_set["successful"],
        attempt_set["failed"],
    }
    assert attempt_set["pending"] in without_duration


def test_long_running_attempts_filters_minimum_duration(attempt_set):
    results = get_long_running_payment_provider_transaction_attempts(40000)

    assert set(results) == {
        attempt_set["successful"],
        attempt_set["failed"],
    }


@pytest.mark.parametrize("minimum_duration", [-1, None])
def test_long_running_attempts_rejects_invalid_threshold(minimum_duration):
    assert not get_long_running_payment_provider_transaction_attempts(
        minimum_duration
    ).exists()


def test_attempts_for_transaction_history_are_sequential(attempt_set):
    results = get_payment_provider_transaction_attempts_for_transaction_history(
        attempt_set["transaction"]
    )

    assert [attempt.attempt_number for attempt in results] == [1, 2, 3, 4]


def test_attempts_for_transaction_history_handles_missing_transaction():
    assert not get_payment_provider_transaction_attempts_for_transaction_history(
        None
    ).exists()


def test_attempts_for_provider_reconciliation_filters_provider_and_period(
    attempt_set,
):
    transaction = attempt_set["transaction"]
    start = attempt_set["processing"].started_at
    end = attempt_set["successful"].started_at

    results = get_payment_provider_transaction_attempts_for_provider_reconciliation(
        transaction.provider,
        start=start,
        end=end,
    )

    assert set(results) == {
        attempt_set["processing"],
        attempt_set["successful"],
    }


def test_attempts_for_provider_reconciliation_handles_missing_provider():
    assert not get_payment_provider_transaction_attempts_for_provider_reconciliation(
        None
    ).exists()


@pytest.mark.parametrize(
    ("field_name", "key", "value", "expected_key"),
    [
        ("metadata", "sequence", 3, "successful"),
        ("request_metadata", "request_type", "retry", "processing"),
        ("response_metadata", "provider", "failure", "failed"),
    ],
)
def test_attempts_for_metadata_value(
    attempt_set,
    field_name,
    key,
    value,
    expected_key,
):
    results = get_payment_provider_transaction_attempts_for_metadata_value(
        field_name,
        key,
        value,
    )

    assert list(results) == [attempt_set[expected_key]]


@pytest.mark.parametrize(
    ("field_name", "key"),
    [
        ("unsupported", "key"),
        ("metadata", ""),
    ],
)
def test_attempts_for_metadata_value_rejects_unsupported_field_or_empty_key(
    field_name,
    key,
):
    results = get_payment_provider_transaction_attempts_for_metadata_value(
        field_name,
        key,
        "value",
    )

    assert not results.exists()


def test_attempts_for_amount_range(attempt_set):
    results = get_payment_provider_transaction_attempts_for_amount_range(
        minimum=Decimal("90.000000"),
        maximum=Decimal("100.000000"),
    )

    assert set(results) == {
        attempt_set["pending"],
        attempt_set["processing"],
        attempt_set["successful"],
    }


def test_attempts_for_amount_range_excludes_null_amounts():
    transaction = PaymentProviderTransactionAttemptFactory().transaction

    attempt = PaymentProviderTransactionAttemptFactory(
        transaction=transaction,
        amount=None,
    )

    results = get_payment_provider_transaction_attempts_for_amount_range()

    assert attempt not in results


def test_attempts_ordered_by_allowlisted_field(attempt_set):
    results = get_payment_provider_transaction_attempts_ordered(
        order_by="attempt_number",
        descending=True,
        queryset=PaymentProviderTransactionAttempt.objects.filter(
            transaction=attempt_set["transaction"]
        ),
    )

    assert [attempt.attempt_number for attempt in results] == [4, 3, 2, 1]


def test_attempts_ordering_uses_default_for_unsupported_field(attempt_set):
    results = get_payment_provider_transaction_attempts_ordered(
        order_by="unsupported_field",
        queryset=PaymentProviderTransactionAttempt.objects.filter(
            transaction=attempt_set["transaction"]
        ),
    )

    assert [attempt.started_at for attempt in results] == sorted(
        attempt.started_at
        for attempt in results
    )


def test_attempts_with_related_data_returns_optimized_queryset(
    transaction_attempt,
):
    results = get_payment_provider_transaction_attempts_with_related_data()

    assert transaction_attempt in results
    assert results.query.select_related is not False


def test_attempts_for_dashboard_apply_provider_date_range_and_limit(
    attempt_set,
):
    transaction = attempt_set["transaction"]
    start = attempt_set["processing"].started_at
    end = attempt_set["successful"].started_at

    results = get_payment_provider_transaction_attempts_for_dashboard(
        provider=transaction.provider,
        start=start,
        end=end,
        limit=1,
    )

    assert len(results) == 1
    assert results[0] == attempt_set["successful"]


def test_attempts_for_dashboard_with_zero_limit_returns_empty_queryset(
    attempt_set,
):
    results = get_payment_provider_transaction_attempts_for_dashboard(
        provider=attempt_set["transaction"].provider,
        limit=0,
    )

    assert list(results) == []