from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_attempt import (
    PaymentProviderTransactionAttempt,
)


def get_payment_provider_transaction_attempt_queryset() -> QuerySet:
    """
    Return the base queryset for transaction attempts with commonly used
    relationships selected to minimize database queries.
    """
    return (
        PaymentProviderTransactionAttempt.objects.select_related(
            "transaction",
            "transaction__provider",
            "transaction__provider_account",
            "transaction__status",
            "status",
        )
        .order_by("transaction_id", "attempt_number")
    )


def get_payment_provider_transaction_attempt_by_id(
    attempt_id,
) -> PaymentProviderTransactionAttempt | None:
    """Retrieve an attempt by its primary key."""
    if not attempt_id:
        return None

    return get_payment_provider_transaction_attempt_queryset().filter(
        pk=attempt_id
    ).first()


def get_payment_provider_transaction_attempt_by_transaction_and_number(
    transaction,
    attempt_number: int,
) -> PaymentProviderTransactionAttempt | None:
    """Retrieve an attempt using its parent transaction and sequence number."""
    if not transaction or attempt_number is None:
        return None

    return get_payment_provider_transaction_attempt_queryset().filter(
        transaction=transaction,
        attempt_number=attempt_number,
    ).first()


def get_payment_provider_transaction_attempt_by_idempotency_key(
    transaction,
    idempotency_key: str,
) -> PaymentProviderTransactionAttempt | None:
    """Retrieve an attempt by its transaction-scoped idempotency key."""
    if not transaction or not idempotency_key:
        return None

    return get_payment_provider_transaction_attempt_queryset().filter(
        transaction=transaction,
        idempotency_key=idempotency_key.strip(),
    ).first()


def get_payment_provider_transaction_attempt_by_provider_reference(
    transaction,
    provider_reference: str,
) -> PaymentProviderTransactionAttempt | None:
    """Retrieve an attempt by its transaction-scoped provider reference."""
    if not transaction or not provider_reference:
        return None

    return get_payment_provider_transaction_attempt_queryset().filter(
        transaction=transaction,
        provider_reference=provider_reference.strip(),
    ).first()


def get_payment_provider_transaction_attempt_by_request_id(
    request_id: str,
) -> PaymentProviderTransactionAttempt | None:
    """Retrieve an attempt by its provider request identifier."""
    if not request_id:
        return None

    return get_payment_provider_transaction_attempt_queryset().filter(
        request_id=request_id.strip()
    ).first()


def get_payment_provider_transaction_attempt_by_correlation_id(
    correlation_id: str,
) -> QuerySet:
    """Retrieve attempts associated with a correlation identifier."""
    if not correlation_id:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        correlation_id=correlation_id.strip()
    )


def filter_payment_provider_transaction_attempts(
    queryset: QuerySet | None = None,
    *,
    transaction=None,
    transaction_id=None,
    provider=None,
    provider_id=None,
    provider_account=None,
    provider_account_id=None,
    status=None,
    status_id=None,
    attempt_number=None,
    attempt_number_min=None,
    attempt_number_max=None,
    attempt_type=None,
    attempt_types=None,
    outcome=None,
    outcomes=None,
    source=None,
    sources=None,
    provider_reference=None,
    idempotency_key=None,
    request_id=None,
    correlation_id=None,
    currency=None,
    started_after=None,
    started_before=None,
    processing_started_after=None,
    processing_started_before=None,
    completed_after=None,
    completed_before=None,
    failed_after=None,
    failed_before=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    amount_min=None,
    amount_max=None,
    duration_min=None,
    duration_max=None,
    has_status=None,
    has_failure_details=None,
    is_successful=None,
    is_failed=None,
    is_pending=None,
    is_processing=None,
    is_terminal=None,
    is_retry=None,
    is_failover=None,
    search=None,
    metadata_filters=None,
) -> QuerySet:
    """
    Apply supported filters to a transaction-attempt queryset.

    Filters are optional and composable. The supplied queryset is preserved
    as the starting point when provided.
    """
    queryset = queryset if queryset is not None else (
        get_payment_provider_transaction_attempt_queryset()
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    if provider_id is not None:
        queryset = queryset.filter(transaction__provider_id=provider_id)

    if provider_account is not None:
        queryset = queryset.filter(
            transaction__provider_account=provider_account
        )

    if provider_account_id is not None:
        queryset = queryset.filter(
            transaction__provider_account_id=provider_account_id
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if status_id is not None:
        queryset = queryset.filter(status_id=status_id)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if attempt_number_min is not None:
        queryset = queryset.filter(
            attempt_number__gte=attempt_number_min
        )

    if attempt_number_max is not None:
        queryset = queryset.filter(
            attempt_number__lte=attempt_number_max
        )

    if attempt_type is not None:
        queryset = queryset.filter(attempt_type=attempt_type)

    if attempt_types:
        queryset = queryset.filter(attempt_type__in=attempt_types)

    if outcome is not None:
        queryset = queryset.filter(outcome=outcome)

    if outcomes:
        queryset = queryset.filter(outcome__in=outcomes)

    if source is not None:
        queryset = queryset.filter(source=source)

    if sources:
        queryset = queryset.filter(source__in=sources)

    if provider_reference is not None:
        queryset = queryset.filter(
            provider_reference=provider_reference.strip()
        )

    if idempotency_key is not None:
        queryset = queryset.filter(
            idempotency_key=idempotency_key.strip()
        )

    if request_id is not None:
        queryset = queryset.filter(request_id=request_id.strip())

    if correlation_id is not None:
        queryset = queryset.filter(correlation_id=correlation_id.strip())

    if currency is not None:
        queryset = queryset.filter(currency=currency.strip().upper())

    if started_after is not None:
        queryset = queryset.filter(started_at__gte=started_after)

    if started_before is not None:
        queryset = queryset.filter(started_at__lte=started_before)

    if processing_started_after is not None:
        queryset = queryset.filter(
            processing_started_at__gte=processing_started_after
        )

    if processing_started_before is not None:
        queryset = queryset.filter(
            processing_started_at__lte=processing_started_before
        )

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    if failed_after is not None:
        queryset = queryset.filter(failed_at__gte=failed_after)

    if failed_before is not None:
        queryset = queryset.filter(failed_at__lte=failed_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if amount_min is not None:
        queryset = queryset.filter(amount__gte=amount_min)

    if amount_max is not None:
        queryset = queryset.filter(amount__lte=amount_max)

    if duration_min is not None:
        queryset = queryset.filter(duration_ms__gte=duration_min)

    if duration_max is not None:
        queryset = queryset.filter(duration_ms__lte=duration_max)

    if has_status is not None:
        queryset = queryset.filter(
            Q(status__isnull=False) if has_status else Q(status__isnull=True)
        )

    if has_failure_details is True:
        queryset = queryset.filter(
            Q(failure_code__gt="") | Q(failure_message__gt="")
        )
    elif has_failure_details is False:
        queryset = queryset.filter(
            Q(failure_code="") & Q(failure_message="")
        )

    boolean_filters = {
        "is_successful": (
            PaymentProviderTransactionAttempt.Outcome.SUCCESS
        ),
        "is_failed": PaymentProviderTransactionAttempt.Outcome.FAILURE,
        "is_pending": PaymentProviderTransactionAttempt.Outcome.PENDING,
        "is_processing": PaymentProviderTransactionAttempt.Outcome.PROCESSING,
    }

    for filter_name, expected_outcome in boolean_filters.items():
        value = locals()[filter_name]

        if value is not None:
            queryset = queryset.filter(
                outcome=expected_outcome
            ) if value else queryset.exclude(outcome=expected_outcome)

    if is_terminal is True:
        queryset = queryset.filter(
            outcome__in=[
                PaymentProviderTransactionAttempt.Outcome.SUCCESS,
                PaymentProviderTransactionAttempt.Outcome.FAILURE,
                PaymentProviderTransactionAttempt.Outcome.CANCELLED,
                PaymentProviderTransactionAttempt.Outcome.EXPIRED,
            ]
        )
    elif is_terminal is False:
        queryset = queryset.exclude(
            outcome__in=[
                PaymentProviderTransactionAttempt.Outcome.SUCCESS,
                PaymentProviderTransactionAttempt.Outcome.FAILURE,
                PaymentProviderTransactionAttempt.Outcome.CANCELLED,
                PaymentProviderTransactionAttempt.Outcome.EXPIRED,
            ]
        )

    if is_retry is not None:
        queryset = queryset.filter(
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY
        ) if is_retry else queryset.exclude(
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY
        )

    if is_failover is not None:
        queryset = queryset.filter(
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.FAILOVER
        ) if is_failover else queryset.exclude(
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.FAILOVER
        )

    if search:
        search = search.strip()

        if search:
            queryset = queryset.filter(
                Q(provider_reference__icontains=search)
                | Q(idempotency_key__icontains=search)
                | Q(request_id__icontains=search)
                | Q(correlation_id__icontains=search)
                | Q(failure_code__icontains=search)
                | Q(failure_message__icontains=search)
                | Q(provider_response_code__icontains=search)
                | Q(provider_response_message__icontains=search)
                | Q(transaction__reference__icontains=search)
                | Q(transaction__external_transaction_id__icontains=search)
            )

    if metadata_filters:
        for field_name, value in metadata_filters.items():
            if field_name in {
                "metadata",
                "request_metadata",
                "response_metadata",
            } and isinstance(value, dict):
                for key, expected_value in value.items():
                    queryset = queryset.filter(
                        **{f"{field_name}__{key}": expected_value}
                    )

    return queryset.distinct()


def get_payment_provider_transaction_attempts_by_transaction(
    transaction,
) -> QuerySet:
    """Return all attempts belonging to a transaction."""
    if not transaction:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        transaction=transaction
    )


def get_payment_provider_transaction_attempts_by_provider(
    provider,
) -> QuerySet:
    """Return all attempts processed through a payment provider."""
    if not provider:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        transaction__provider=provider
    )


def get_payment_provider_transaction_attempts_by_status(
    status,
) -> QuerySet:
    """Return attempts assigned a particular transaction status."""
    if not status:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        status=status
    )


def get_payment_provider_transaction_attempts_by_outcome(
    outcome: str,
) -> QuerySet:
    """Return attempts with a specific outcome."""
    if not outcome:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        outcome=outcome
    )


def get_payment_provider_transaction_attempts_by_type(
    attempt_type: str,
) -> QuerySet:
    """Return attempts of a specific processing type."""
    if not attempt_type:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        attempt_type=attempt_type
    )


def get_payment_provider_transaction_attempts_by_source(
    source: str,
) -> QuerySet:
    """Return attempts initiated by a particular source."""
    if not source:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        source=source
    )


def get_payment_provider_transaction_attempts_by_correlation_id(
    correlation_id: str,
) -> QuerySet:
    """Return attempts sharing a correlation identifier."""
    return get_payment_provider_transaction_attempt_by_correlation_id(
        correlation_id
    )


def get_payment_provider_transaction_attempts_by_request_id(
    request_id: str,
) -> QuerySet:
    """Return attempts sharing a provider request identifier."""
    if not request_id:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        request_id=request_id.strip()
    )


def get_payment_provider_transaction_attempts_by_provider_reference(
    provider_reference: str,
) -> QuerySet:
    """Return attempts sharing a provider reference."""
    if not provider_reference:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        provider_reference=provider_reference.strip()
    )


def get_payment_provider_transaction_attempts_by_idempotency_key(
    idempotency_key: str,
) -> QuerySet:
    """Return attempts sharing an idempotency key."""
    if not idempotency_key:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        idempotency_key=idempotency_key.strip()
    )


def get_payment_provider_transaction_attempts_by_period(
    start,
    end=None,
    *,
    field: str = "started_at",
) -> QuerySet:
    """Return attempts within a time period using a supported timestamp."""
    allowed_fields = {
        "started_at",
        "processing_started_at",
        "completed_at",
        "failed_at",
        "cancelled_at",
        "expired_at",
        "created_at",
        "updated_at",
    }

    if field not in allowed_fields or start is None:
        return get_payment_provider_transaction_attempt_queryset().none()

    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        **{f"{field}__gte": start}
    )

    if end is not None:
        queryset = queryset.filter(**{f"{field}__lte": end})

    return queryset


def get_recent_payment_provider_transaction_attempts(
    *,
    limit: int = 10,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return the most recently started attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset()

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset.order_by("-started_at", "-created_at")[:max(0, limit)]


def get_latest_payment_provider_transaction_attempt(
    transaction,
) -> PaymentProviderTransactionAttempt | None:
    """Return the latest attempt for a transaction."""
    if not transaction:
        return None

    return (
        get_payment_provider_transaction_attempt_queryset()
        .filter(transaction=transaction)
        .order_by("-attempt_number")
        .first()
    )


def get_first_payment_provider_transaction_attempt(
    transaction,
) -> PaymentProviderTransactionAttempt | None:
    """Return the first attempt for a transaction."""
    if not transaction:
        return None

    return (
        get_payment_provider_transaction_attempt_queryset()
        .filter(transaction=transaction)
        .order_by("attempt_number")
        .first()
    )


def get_next_payment_provider_transaction_attempt_number(transaction) -> int:
    """Return the next sequential attempt number for a transaction."""
    if not transaction:
        return 1

    latest_number = (
        get_payment_provider_transaction_attempt_queryset()
        .filter(transaction=transaction)
        .order_by("-attempt_number")
        .values_list("attempt_number", flat=True)
        .first()
    )

    return (latest_number or 0) + 1


def get_payment_provider_transaction_attempt_count(
    *,
    transaction=None,
    provider=None,
    outcome=None,
    attempt_type=None,
    source=None,
) -> int:
    """Count attempts using optional transaction and classification filters."""
    queryset = get_payment_provider_transaction_attempt_queryset()

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    if outcome is not None:
        queryset = queryset.filter(outcome=outcome)

    if attempt_type is not None:
        queryset = queryset.filter(attempt_type=attempt_type)

    if source is not None:
        queryset = queryset.filter(source=source)

    return queryset.count()


def get_payment_provider_transaction_attempts_grouped_by_outcome(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return outcome counts grouped by attempt outcome."""
    queryset = PaymentProviderTransactionAttempt.objects.all()

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset.values("outcome").annotate(
        total=Count("id")
    ).order_by("outcome")


def get_payment_provider_transaction_attempts_grouped_by_type(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return attempt counts grouped by attempt type."""
    queryset = PaymentProviderTransactionAttempt.objects.all()

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset.values("attempt_type").annotate(
        total=Count("id")
    ).order_by("attempt_type")


def get_successful_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return successful attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        outcome=PaymentProviderTransactionAttempt.Outcome.SUCCESS
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_failed_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return failed attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        outcome=PaymentProviderTransactionAttempt.Outcome.FAILURE
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_pending_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return pending attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        outcome=PaymentProviderTransactionAttempt.Outcome.PENDING
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_processing_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return attempts currently being processed."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        outcome=PaymentProviderTransactionAttempt.Outcome.PROCESSING
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_terminal_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return attempts that have reached a terminal outcome."""
    terminal_outcomes = [
        PaymentProviderTransactionAttempt.Outcome.SUCCESS,
        PaymentProviderTransactionAttempt.Outcome.FAILURE,
        PaymentProviderTransactionAttempt.Outcome.CANCELLED,
        PaymentProviderTransactionAttempt.Outcome.EXPIRED,
    ]

    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        outcome__in=terminal_outcomes
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_retry_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return retry attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_failover_payment_provider_transaction_attempts(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return failover attempts."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.FAILOVER
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_payment_provider_transaction_attempts_with_failure_details(
    *,
    transaction=None,
    provider=None,
) -> QuerySet:
    """Return attempts containing a failure code or failure message."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        Q(failure_code__gt="") | Q(failure_message__gt="")
    )

    if transaction is not None:
        queryset = queryset.filter(transaction=transaction)

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    return queryset


def get_payment_provider_transaction_attempts_without_status() -> QuerySet:
    """Return attempts that have no assigned transaction status."""
    return get_payment_provider_transaction_attempt_queryset().filter(
        status__isnull=True
    )


def get_payment_provider_transaction_attempts_with_status() -> QuerySet:
    """Return attempts that have an assigned transaction status."""
    return get_payment_provider_transaction_attempt_queryset().filter(
        status__isnull=False
    )


def get_payment_provider_transaction_attempts_started_since(
    timestamp=None,
) -> QuerySet:
    """Return attempts started at or after the supplied timestamp."""
    timestamp = timestamp or timezone.now()

    return get_payment_provider_transaction_attempt_queryset().filter(
        started_at__gte=timestamp
    )


def get_payment_provider_transaction_attempts_completed_since(
    timestamp=None,
) -> QuerySet:
    """Return attempts completed at or after the supplied timestamp."""
    timestamp = timestamp or timezone.now()

    return get_payment_provider_transaction_attempt_queryset().filter(
        completed_at__gte=timestamp
    )


def get_payment_provider_transaction_attempts_failed_since(
    timestamp=None,
) -> QuerySet:
    """Return attempts failed at or after the supplied timestamp."""
    timestamp = timestamp or timezone.now()

    return get_payment_provider_transaction_attempt_queryset().filter(
        failed_at__gte=timestamp
    )


def get_payment_provider_transaction_attempts_with_duration() -> QuerySet:
    """Return attempts for which processing duration has been recorded."""
    return get_payment_provider_transaction_attempt_queryset().filter(
        duration_ms__isnull=False
    )


def get_payment_provider_transaction_attempts_without_duration() -> QuerySet:
    """Return attempts without a recorded processing duration."""
    return get_payment_provider_transaction_attempt_queryset().filter(
        duration_ms__isnull=True
    )


def get_long_running_payment_provider_transaction_attempts(
    minimum_duration_ms: int,
) -> QuerySet:
    """Return attempts whose recorded duration meets the supplied threshold."""
    if minimum_duration_ms is None or minimum_duration_ms < 0:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        duration_ms__gte=minimum_duration_ms
    )


def get_payment_provider_transaction_attempts_for_transaction_history(
    transaction,
) -> QuerySet:
    """Return attempts in chronological sequence for transaction history."""
    if not transaction:
        return get_payment_provider_transaction_attempt_queryset().none()

    return (
        get_payment_provider_transaction_attempt_queryset()
        .filter(transaction=transaction)
        .order_by("attempt_number", "started_at")
    )


def get_payment_provider_transaction_attempts_for_provider_reconciliation(
    provider,
    *,
    start=None,
    end=None,
) -> QuerySet:
    """Return attempts for a provider within an optional reconciliation period."""
    if not provider:
        return get_payment_provider_transaction_attempt_queryset().none()

    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        transaction__provider=provider
    )

    if start is not None:
        queryset = queryset.filter(started_at__gte=start)

    if end is not None:
        queryset = queryset.filter(started_at__lte=end)

    return queryset.order_by("started_at", "transaction_id", "attempt_number")


def get_payment_provider_transaction_attempts_for_metadata_value(
    field_name: str,
    key: str,
    value,
) -> QuerySet:
    """Retrieve attempts whose selected JSON metadata field contains a value."""
    if field_name not in {
        "metadata",
        "request_metadata",
        "response_metadata",
    } or not key:
        return get_payment_provider_transaction_attempt_queryset().none()

    return get_payment_provider_transaction_attempt_queryset().filter(
        **{f"{field_name}__{key}": value}
    )


def get_payment_provider_transaction_attempts_for_amount_range(
    minimum=None,
    maximum=None,
) -> QuerySet:
    """Return attempts whose optional amount falls within the supplied range."""
    queryset = get_payment_provider_transaction_attempt_queryset().filter(
        amount__isnull=False
    )

    if minimum is not None:
        queryset = queryset.filter(amount__gte=minimum)

    if maximum is not None:
        queryset = queryset.filter(amount__lte=maximum)

    return queryset


def get_payment_provider_transaction_attempts_ordered(
    *,
    order_by: str = "started_at",
    descending: bool = False,
    queryset: QuerySet | None = None,
) -> QuerySet:
    """Return attempts ordered by an allowlisted model field."""
    allowed_fields = {
        "attempt_number",
        "attempt_type",
        "outcome",
        "source",
        "started_at",
        "processing_started_at",
        "completed_at",
        "failed_at",
        "cancelled_at",
        "expired_at",
        "duration_ms",
        "created_at",
        "updated_at",
        "amount",
    }

    if order_by not in allowed_fields:
        order_by = "started_at"

    if descending:
        order_by = f"-{order_by}"

    queryset = queryset if queryset is not None else (
        get_payment_provider_transaction_attempt_queryset()
    )

    return queryset.order_by(order_by)


def get_payment_provider_transaction_attempts_with_related_data() -> QuerySet:
    """Return attempts with transaction, provider, account, and status loaded."""
    return get_payment_provider_transaction_attempt_queryset()


def get_payment_provider_transaction_attempts_for_dashboard(
    *,
    provider=None,
    start=None,
    end=None,
    limit: int = 100,
) -> QuerySet:
    """Return a bounded, newest-first attempt queryset for dashboard displays."""
    queryset = get_payment_provider_transaction_attempt_queryset()

    if provider is not None:
        queryset = queryset.filter(transaction__provider=provider)

    if start is not None:
        queryset = queryset.filter(started_at__gte=start)

    if end is not None:
        queryset = queryset.filter(started_at__lte=end)

    return queryset.order_by("-started_at", "-created_at")[:max(0, limit)]