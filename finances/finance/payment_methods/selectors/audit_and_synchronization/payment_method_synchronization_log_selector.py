from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)


TERMINAL_EVENT_TYPES = (
    PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
    PaymentMethodSynchronizationLog.EventType.FAILED,
    PaymentMethodSynchronizationLog.EventType.PARTIALLY_SUCCEEDED,
    PaymentMethodSynchronizationLog.EventType.CANCELLED,
    PaymentMethodSynchronizationLog.EventType.DISABLED,
)

FAILURE_OUTCOMES = (
    PaymentMethodSynchronizationLog.Outcome.FAILURE,
    PaymentMethodSynchronizationLog.Outcome.PARTIAL,
)

ERROR_SEVERITIES = (
    PaymentMethodSynchronizationLog.Severity.ERROR,
    PaymentMethodSynchronizationLog.Severity.CRITICAL,
)


def get_payment_method_synchronization_log_queryset(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    provider_reference_id=None,
    event_type=None,
    event_types=None,
    outcome=None,
    outcomes=None,
    severity=None,
    severities=None,
    status=None,
    statuses=None,
    previous_status=None,
    direction=None,
    trigger=None,
    attempt_number=None,
    minimum_attempt_number=None,
    maximum_attempt_number=None,
    event_key=None,
    correlation_id=None,
    idempotency_key=None,
    provider_event_reference=None,
    actor_type=None,
    actor_reference=None,
    source=None,
    operation=None,
    error_code=None,
    has_error=None,
    has_request_summary=None,
    has_response_summary=None,
    is_terminal_event=None,
    occurred_after=None,
    occurred_before=None,
    started_after=None,
    started_before=None,
    completed_after=None,
    completed_before=None,
    created_after=None,
    created_before=None,
    duration_minimum=None,
    duration_maximum=None,
    search=None,
    select_related=True,
) -> QuerySet:
    """
    Return an optimized, filterable queryset of synchronization log entries.

    The synchronization and its principal related objects are selected by
    default to avoid repeated queries when consumers inspect the associated
    payment method, provider, or provider reference.

    Log entries are immutable historical records. This selector only
    retrieves and filters records; it does not provide mutation operations.
    """
    queryset = PaymentMethodSynchronizationLog.objects.all()

    if select_related:
        queryset = queryset.select_related(
            "synchronization",
            "synchronization__payment_method",
            "synchronization__provider",
            "synchronization__provider_reference",
        )

    if synchronization_id is not None:
        queryset = queryset.filter(
            synchronization_id=synchronization_id
        )

    if payment_method_id is not None:
        queryset = queryset.filter(
            synchronization__payment_method_id=payment_method_id
        )

    if provider_id is not None:
        queryset = queryset.filter(
            synchronization__provider_id=provider_id
        )

    if provider_reference_id is not None:
        queryset = queryset.filter(
            synchronization__provider_reference_id=provider_reference_id
        )

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    if event_types is not None:
        queryset = queryset.filter(event_type__in=event_types)

    if outcome is not None:
        queryset = queryset.filter(outcome=outcome)

    if outcomes is not None:
        queryset = queryset.filter(outcome__in=outcomes)

    if severity is not None:
        queryset = queryset.filter(severity=severity)

    if severities is not None:
        queryset = queryset.filter(severity__in=severities)

    if status is not None:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        queryset = queryset.filter(status__in=statuses)

    if previous_status is not None:
        queryset = queryset.filter(previous_status=previous_status)

    if direction is not None:
        queryset = queryset.filter(direction=direction)

    if trigger is not None:
        queryset = queryset.filter(trigger=trigger)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if minimum_attempt_number is not None:
        queryset = queryset.filter(
            attempt_number__gte=minimum_attempt_number
        )

    if maximum_attempt_number is not None:
        queryset = queryset.filter(
            attempt_number__lte=maximum_attempt_number
        )

    if event_key is not None:
        queryset = queryset.filter(event_key=event_key)

    if correlation_id is not None:
        queryset = queryset.filter(correlation_id=correlation_id)

    if idempotency_key is not None:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if provider_event_reference is not None:
        queryset = queryset.filter(
            provider_event_reference=provider_event_reference
        )

    if actor_type is not None:
        queryset = queryset.filter(actor_type=actor_type)

    if actor_reference is not None:
        queryset = queryset.filter(actor_reference=actor_reference)

    if source is not None:
        queryset = queryset.filter(source=source)

    if operation is not None:
        queryset = queryset.filter(operation=operation)

    if error_code is not None:
        queryset = queryset.filter(error_code=error_code)

    if has_error is True:
        queryset = queryset.filter(
            Q(error_code__gt="")
            | Q(error_message__gt="")
        )
    elif has_error is False:
        queryset = queryset.filter(
            error_code="",
            error_message="",
        )

    if has_request_summary is True:
        queryset = queryset.exclude(request_summary={})
    elif has_request_summary is False:
        queryset = queryset.filter(request_summary={})

    if has_response_summary is True:
        queryset = queryset.exclude(response_summary={})
    elif has_response_summary is False:
        queryset = queryset.filter(response_summary={})

    if is_terminal_event is True:
        queryset = queryset.filter(
            event_type__in=TERMINAL_EVENT_TYPES
        )
    elif is_terminal_event is False:
        queryset = queryset.exclude(
            event_type__in=TERMINAL_EVENT_TYPES
        )

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    if started_after is not None:
        queryset = queryset.filter(started_at__gte=started_after)

    if started_before is not None:
        queryset = queryset.filter(started_at__lte=started_before)

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if duration_minimum is not None:
        queryset = queryset.filter(
            duration_ms__gte=duration_minimum
        )

    if duration_maximum is not None:
        queryset = queryset.filter(
            duration_ms__lte=duration_maximum
        )

    if search:
        search_query = (
            Q(event_key__icontains=search)
            | Q(correlation_id__icontains=search)
            | Q(idempotency_key__icontains=search)
            | Q(provider_event_reference__icontains=search)
            | Q(actor_reference__icontains=search)
            | Q(source__icontains=search)
            | Q(operation__icontains=search)
            | Q(message__icontains=search)
            | Q(error_code__icontains=search)
            | Q(error_message__icontains=search)
        )
        queryset = queryset.filter(search_query)

    return queryset


def get_payment_method_synchronization_log_by_id(
    log_id,
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """
    Retrieve a synchronization log by its primary key.

    Optional relationship filters allow the lookup to be scoped to a
    synchronization, payment method, or provider.
    """
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        select_related=select_related,
    )

    return queryset.filter(pk=log_id).first()


def get_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    provider_reference_id=None,
    event_type=None,
    event_types=None,
    outcome=None,
    outcomes=None,
    severity=None,
    severities=None,
    status=None,
    statuses=None,
    previous_status=None,
    direction=None,
    trigger=None,
    attempt_number=None,
    minimum_attempt_number=None,
    maximum_attempt_number=None,
    event_key=None,
    correlation_id=None,
    idempotency_key=None,
    provider_event_reference=None,
    actor_type=None,
    actor_reference=None,
    source=None,
    operation=None,
    error_code=None,
    has_error=None,
    has_request_summary=None,
    has_response_summary=None,
    is_terminal_event=None,
    occurred_after=None,
    occurred_before=None,
    started_after=None,
    started_before=None,
    completed_after=None,
    completed_before=None,
    created_after=None,
    created_before=None,
    duration_minimum=None,
    duration_maximum=None,
    search=None,
    select_related=True,
) -> QuerySet:
    """Return synchronization logs matching the supplied filters."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        provider_reference_id=provider_reference_id,
        event_type=event_type,
        event_types=event_types,
        outcome=outcome,
        outcomes=outcomes,
        severity=severity,
        severities=severities,
        status=status,
        statuses=statuses,
        previous_status=previous_status,
        direction=direction,
        trigger=trigger,
        attempt_number=attempt_number,
        minimum_attempt_number=minimum_attempt_number,
        maximum_attempt_number=maximum_attempt_number,
        event_key=event_key,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        provider_event_reference=provider_event_reference,
        actor_type=actor_type,
        actor_reference=actor_reference,
        source=source,
        operation=operation,
        error_code=error_code,
        has_error=has_error,
        has_request_summary=has_request_summary,
        has_response_summary=has_response_summary,
        is_terminal_event=is_terminal_event,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        started_after=started_after,
        started_before=started_before,
        completed_after=completed_after,
        completed_before=completed_before,
        created_after=created_after,
        created_before=created_before,
        duration_minimum=duration_minimum,
        duration_maximum=duration_maximum,
        search=search,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_for_synchronization(
    synchronization_id,
    *,
    event_type=None,
    outcome=None,
    severity=None,
    status=None,
    attempt_number=None,
    correlation_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return the historical log entries for a specific synchronization."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        event_type=event_type,
        outcome=outcome,
        severity=severity,
        status=status,
        attempt_number=attempt_number,
        correlation_id=correlation_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_for_payment_method(
    payment_method_id,
    *,
    provider_id=None,
    event_type=None,
    outcome=None,
    severity=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return synchronization history associated with a payment method."""
    return get_payment_method_synchronization_log_queryset(
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        event_type=event_type,
        outcome=outcome,
        severity=severity,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_for_provider(
    provider_id,
    *,
    payment_method_id=None,
    event_type=None,
    outcome=None,
    severity=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return synchronization history associated with a payment provider."""
    return get_payment_method_synchronization_log_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        event_type=event_type,
        outcome=outcome,
        severity=severity,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_successful_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries with a successful outcome."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        outcome=PaymentMethodSynchronizationLog.Outcome.SUCCESS,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_failed_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries with a failure outcome."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        outcome=PaymentMethodSynchronizationLog.Outcome.FAILURE,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_unsuccessful_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries representing failure or partial outcomes."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        outcomes=FAILURE_OUTCOMES,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_error_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    minimum_severity=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """
    Return log entries containing error information.

    When minimum_severity is omitted, entries with an error code or error
    message are returned regardless of their assigned severity.
    """
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        has_error=True,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )

    if minimum_severity is not None:
        severity_order = {
            value: index
            for index, value in enumerate(
                PaymentMethodSynchronizationLog.Severity.values
            )
        }
        minimum_index = severity_order.get(minimum_severity)

        if minimum_index is None:
            return PaymentMethodSynchronizationLog.objects.none()

        accepted_severities = tuple(
            severity
            for severity, index in severity_order.items()
            if index >= minimum_index
        )
        queryset = queryset.filter(severity__in=accepted_severities)

    return queryset


def get_critical_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return error and critical severity log entries."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        severities=ERROR_SEVERITIES,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_terminal_payment_method_synchronization_logs(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    event_type=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return events that represent terminal synchronization results."""
    if event_type is not None:
        if event_type not in TERMINAL_EVENT_TYPES:
            return PaymentMethodSynchronizationLog.objects.none()

        event_types = (event_type,)
    else:
        event_types = TERMINAL_EVENT_TYPES

    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        event_types=event_types,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_for_attempt(
    synchronization_id,
    attempt_number,
    *,
    event_type=None,
    outcome=None,
    select_related=True,
) -> QuerySet:
    """Return events associated with a specific synchronization attempt."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        attempt_number=attempt_number,
        event_type=event_type,
        outcome=outcome,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_correlation_id(
    correlation_id,
    *,
    synchronization_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Retrieve log entries sharing a correlation identifier."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        provider_id=provider_id,
        correlation_id=correlation_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_idempotency_key(
    idempotency_key,
    *,
    synchronization_id=None,
    provider_id=None,
    select_related=True,
) -> QuerySet:
    """Retrieve log entries associated with an idempotency key."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        provider_id=provider_id,
        idempotency_key=idempotency_key,
        select_related=select_related,
    )


def get_payment_method_synchronization_log_by_provider_event_reference(
    provider_event_reference,
    *,
    synchronization_id=None,
    provider_id=None,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """Retrieve the first log entry matching a provider event reference."""
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        provider_id=provider_id,
        provider_event_reference=provider_event_reference,
        select_related=select_related,
    )

    return queryset.first()


def get_latest_payment_method_synchronization_log(
    synchronization_id,
    *,
    event_type=None,
    outcome=None,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """Retrieve the most recent log entry for a synchronization."""
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        event_type=event_type,
        outcome=outcome,
        select_related=select_related,
    )

    return queryset.first()


def get_latest_payment_method_synchronization_log_for_attempt(
    synchronization_id,
    attempt_number,
    *,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """Retrieve the latest event recorded for a specific attempt."""
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        attempt_number=attempt_number,
        select_related=select_related,
    )

    return queryset.first()


def get_latest_payment_method_synchronization_failure(
    synchronization_id,
    *,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """Retrieve the most recent failure event for a synchronization."""
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        outcome=PaymentMethodSynchronizationLog.Outcome.FAILURE,
        select_related=select_related,
    )

    return queryset.first()


def get_latest_payment_method_synchronization_success(
    synchronization_id,
    *,
    select_related=True,
) -> PaymentMethodSynchronizationLog | None:
    """Retrieve the most recent successful event for a synchronization."""
    queryset = get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        outcome=PaymentMethodSynchronizationLog.Outcome.SUCCESS,
        select_related=select_related,
    )

    return queryset.first()


def get_payment_method_synchronization_logs_with_request_summaries(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries containing a non-empty request summary."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        has_request_summary=True,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_with_response_summaries(
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries containing a non-empty response summary."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        has_response_summary=True,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_event_key(
    event_key,
    *,
    synchronization_id=None,
    provider_id=None,
    select_related=True,
) -> QuerySet:
    """Retrieve log entries matching a stable event key."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        provider_id=provider_id,
        event_key=event_key,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_actor(
    actor_type,
    *,
    actor_reference=None,
    synchronization_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries generated by a particular actor category."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        provider_id=provider_id,
        actor_type=actor_type,
        actor_reference=actor_reference,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_event_type(
    event_type,
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries of a particular lifecycle event type."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        event_type=event_type,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_outcome(
    outcome,
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries with a particular recorded outcome."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        outcome=outcome,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )


def get_payment_method_synchronization_logs_by_severity(
    severity,
    *,
    synchronization_id=None,
    payment_method_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
    select_related=True,
) -> QuerySet:
    """Return log entries with a particular severity level."""
    return get_payment_method_synchronization_log_queryset(
        synchronization_id=synchronization_id,
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        severity=severity,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        select_related=select_related,
    )