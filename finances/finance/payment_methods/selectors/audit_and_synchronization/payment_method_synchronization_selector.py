from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization import (
    PaymentMethodSynchronization,
)


def get_payment_method_synchronization_queryset(
    *,
    payment_method_id=None,
    provider_id=None,
    provider_reference_id=None,
    resource_type=None,
    direction=None,
    trigger=None,
    status=None,
    statuses=None,
    is_enabled=None,
    synchronization_key=None,
    provider_resource_reference=None,
    attempt_count=None,
    has_attempts_remaining=None,
    can_retry=None,
    is_due_for_retry=None,
    has_error=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    last_attempted_after=None,
    last_attempted_before=None,
    last_succeeded_after=None,
    last_succeeded_before=None,
    next_attempt_after=None,
    next_attempt_before=None,
    search=None,
    select_related=True,
    prefetch_related=False,
) -> QuerySet:
    """
    Return an optimized, filterable queryset of payment-method synchronizations.

    Related payment method, provider, and provider reference objects are
    selected by default to avoid repeated queries when accessing the
    synchronization's primary relationships.

    Synchronization logs are not prefetched by default because their history
    can grow substantially. Set prefetch_related=True when the caller
    explicitly needs the related log collection.
    """
    queryset = PaymentMethodSynchronization.objects.all()

    if select_related:
        queryset = queryset.select_related(
            "payment_method",
            "provider",
            "provider_reference",
        )

    if prefetch_related:
        queryset = queryset.prefetch_related("logs")

    if payment_method_id is not None:
        queryset = queryset.filter(payment_method_id=payment_method_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_reference_id is not None:
        queryset = queryset.filter(
            provider_reference_id=provider_reference_id
        )

    if resource_type is not None:
        queryset = queryset.filter(resource_type=resource_type)

    if direction is not None:
        queryset = queryset.filter(direction=direction)

    if trigger is not None:
        queryset = queryset.filter(trigger=trigger)

    if status is not None:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        queryset = queryset.filter(status__in=statuses)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if synchronization_key is not None:
        queryset = queryset.filter(
            synchronization_key=synchronization_key
        )

    if provider_resource_reference is not None:
        queryset = queryset.filter(
            provider_resource_reference=provider_resource_reference
        )

    if attempt_count is not None:
        queryset = queryset.filter(attempt_count=attempt_count)

    if has_attempts_remaining is True:
        queryset = queryset.filter(
            attempt_count__lt=models_f("maximum_attempts")
        )
    elif has_attempts_remaining is False:
        queryset = queryset.filter(
            attempt_count__gte=models_f("maximum_attempts")
        )

    if can_retry is True:
        queryset = queryset.filter(
            is_enabled=True,
            attempt_count__lt=models_f("maximum_attempts"),
        ).exclude(status__in=PaymentMethodSynchronization.NON_RETRYABLE_STATUSES)
    elif can_retry is False:
        queryset = queryset.filter(
            Q(is_enabled=False)
            | Q(attempt_count__gte=models_f("maximum_attempts"))
            | Q(status__in=PaymentMethodSynchronization.NON_RETRYABLE_STATUSES)
        )

    if is_due_for_retry is True:
        now = timezone.now()
        queryset = queryset.filter(
            is_enabled=True,
            attempt_count__lt=models_f("maximum_attempts"),
        ).exclude(
            status__in=PaymentMethodSynchronization.NON_RETRYABLE_STATUSES
        ).filter(
            Q(next_attempt_at__isnull=True)
            | Q(next_attempt_at__lte=now)
        )
    elif is_due_for_retry is False:
        now = timezone.now()
        queryset = queryset.filter(
            Q(is_enabled=False)
            | Q(attempt_count__gte=models_f("maximum_attempts"))
            | Q(status__in=PaymentMethodSynchronization.NON_RETRYABLE_STATUSES)
            | Q(next_attempt_at__gt=now)
        )

    if has_error is True:
        queryset = queryset.filter(
            Q(last_error_code__gt="")
            | Q(last_error_message__gt="")
        )
    elif has_error is False:
        queryset = queryset.filter(
            last_error_code="",
            last_error_message="",
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if last_attempted_after is not None:
        queryset = queryset.filter(
            last_attempted_at__gte=last_attempted_after
        )

    if last_attempted_before is not None:
        queryset = queryset.filter(
            last_attempted_at__lte=last_attempted_before
        )

    if last_succeeded_after is not None:
        queryset = queryset.filter(
            last_succeeded_at__gte=last_succeeded_after
        )

    if last_succeeded_before is not None:
        queryset = queryset.filter(
            last_succeeded_at__lte=last_succeeded_before
        )

    if next_attempt_after is not None:
        queryset = queryset.filter(
            next_attempt_at__gte=next_attempt_after
        )

    if next_attempt_before is not None:
        queryset = queryset.filter(
            next_attempt_at__lte=next_attempt_before
        )

    if search:
        search_query = (
            Q(synchronization_key__icontains=search)
            | Q(provider_resource_reference__icontains=search)
            | Q(last_error_code__icontains=search)
            | Q(last_error_message__icontains=search)
        )
        queryset = queryset.filter(search_query)

    return queryset


def get_payment_method_synchronization_by_id(
    synchronization_id,
    *,
    payment_method_id=None,
    provider_id=None,
) -> PaymentMethodSynchronization | None:
    """
    Retrieve a synchronization by its primary key.

    Optional relationship filters can be used to scope the lookup to a
    particular payment method or provider.
    """
    queryset = get_payment_method_synchronization_queryset(
        payment_method_id=payment_method_id,
        provider_id=provider_id,
    )

    return queryset.filter(pk=synchronization_id).first()


def get_payment_method_synchronizations(
    *,
    payment_method_id=None,
    provider_id=None,
    provider_reference_id=None,
    resource_type=None,
    direction=None,
    trigger=None,
    status=None,
    statuses=None,
    is_enabled=None,
    synchronization_key=None,
    provider_resource_reference=None,
    attempt_count=None,
    has_attempts_remaining=None,
    can_retry=None,
    is_due_for_retry=None,
    has_error=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    last_attempted_after=None,
    last_attempted_before=None,
    last_succeeded_after=None,
    last_succeeded_before=None,
    next_attempt_after=None,
    next_attempt_before=None,
    search=None,
    select_related=True,
    prefetch_related=False,
) -> QuerySet:
    """Return payment-method synchronizations matching the supplied filters."""
    return get_payment_method_synchronization_queryset(
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        provider_reference_id=provider_reference_id,
        resource_type=resource_type,
        direction=direction,
        trigger=trigger,
        status=status,
        statuses=statuses,
        is_enabled=is_enabled,
        synchronization_key=synchronization_key,
        provider_resource_reference=provider_resource_reference,
        attempt_count=attempt_count,
        has_attempts_remaining=has_attempts_remaining,
        can_retry=can_retry,
        is_due_for_retry=is_due_for_retry,
        has_error=has_error,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        last_attempted_after=last_attempted_after,
        last_attempted_before=last_attempted_before,
        last_succeeded_after=last_succeeded_after,
        last_succeeded_before=last_succeeded_before,
        next_attempt_after=next_attempt_after,
        next_attempt_before=next_attempt_before,
        search=search,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_method_synchronizations_for_payment_method(
    payment_method_id,
    *,
    provider_id=None,
    status=None,
    is_enabled=None,
    select_related=True,
    prefetch_related=False,
) -> QuerySet:
    """Return synchronizations belonging to a specific payment method."""
    return get_payment_method_synchronization_queryset(
        payment_method_id=payment_method_id,
        provider_id=provider_id,
        status=status,
        is_enabled=is_enabled,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_method_synchronizations_for_provider(
    provider_id,
    *,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    status=None,
    is_enabled=None,
    select_related=True,
    prefetch_related=False,
) -> QuerySet:
    """Return synchronizations belonging to a specific provider."""
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        resource_type=resource_type,
        direction=direction,
        status=status,
        is_enabled=is_enabled,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_pending_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    select_related=True,
) -> QuerySet:
    """Return enabled synchronizations waiting to be processed."""
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        resource_type=resource_type,
        direction=direction,
        status=PaymentMethodSynchronization.Status.PENDING,
        is_enabled=True,
        select_related=select_related,
    )


def get_running_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    select_related=True,
) -> QuerySet:
    """Return synchronizations that are currently in progress."""
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        status=PaymentMethodSynchronization.Status.IN_PROGRESS,
        select_related=select_related,
    )


def get_retryable_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    select_related=True,
) -> QuerySet:
    """
    Return enabled synchronizations that can accept another attempt.

    This includes synchronizations whose next attempt is scheduled for a
    future time. Use the due-for-retry selector when retrieving work that
    can be processed immediately.
    """
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        resource_type=resource_type,
        direction=direction,
        can_retry=True,
        select_related=select_related,
    )


def get_due_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    limit=None,
    select_related=True,
) -> QuerySet:
    """
    Return synchronizations eligible for retry at the current time.

    Results are ordered by the scheduled attempt time, followed by the
    most recently updated records. An optional limit can constrain the
    number of records returned to a worker.
    """
    queryset = get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        resource_type=resource_type,
        direction=direction,
        is_due_for_retry=True,
        select_related=select_related,
    ).order_by("next_attempt_at", "updated_at", "id")

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset


def get_failed_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    select_related=True,
) -> QuerySet:
    """Return synchronizations whose current status is failed."""
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        resource_type=resource_type,
        direction=direction,
        status=PaymentMethodSynchronization.Status.FAILED,
        select_related=select_related,
    )


def get_terminal_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    status=None,
    select_related=True,
) -> QuerySet:
    """Return synchronizations in a terminal lifecycle state."""
    terminal_statuses = PaymentMethodSynchronization.TERMINAL_STATUSES

    if status is not None:
        if status not in terminal_statuses:
            return PaymentMethodSynchronization.objects.none()
        terminal_statuses = (status,)

    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        statuses=terminal_statuses,
        select_related=select_related,
    )


def get_payment_method_synchronization_by_key(
    synchronization_key,
    *,
    provider_id=None,
    payment_method_id=None,
    select_related=True,
) -> PaymentMethodSynchronization | None:
    """Retrieve a synchronization by its configured synchronization key."""
    queryset = get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        select_related=select_related,
    )

    return queryset.filter(
        synchronization_key=synchronization_key
    ).first()


def get_payment_method_synchronization_by_provider_reference(
    provider_resource_reference,
    *,
    provider_id=None,
    resource_type=None,
    select_related=True,
) -> PaymentMethodSynchronization | None:
    """Retrieve a synchronization by its provider-side resource reference."""
    queryset = get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        resource_type=resource_type,
        select_related=select_related,
    )

    return queryset.filter(
        provider_resource_reference=provider_resource_reference
    ).first()


def get_payment_method_synchronization_logs_queryset(
    synchronization_id,
    *,
    event_type=None,
    outcome=None,
    severity=None,
    status=None,
    attempt_number=None,
    correlation_id=None,
    provider_event_reference=None,
    occurred_after=None,
    occurred_before=None,
):
    """
    Return the log queryset for a synchronization.

    Importing the log model locally avoids introducing a module-level
    dependency between the synchronization and synchronization-log selectors.
    """
    from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
        PaymentMethodSynchronizationLog,
    )

    queryset = PaymentMethodSynchronizationLog.objects.filter(
        synchronization_id=synchronization_id
    )

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    if outcome is not None:
        queryset = queryset.filter(outcome=outcome)

    if severity is not None:
        queryset = queryset.filter(severity=severity)

    if status is not None:
        queryset = queryset.filter(status=status)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if correlation_id is not None:
        queryset = queryset.filter(correlation_id=correlation_id)

    if provider_event_reference is not None:
        queryset = queryset.filter(
            provider_event_reference=provider_event_reference
        )

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    return queryset


def get_payment_method_synchronizations_with_errors(
    *,
    provider_id=None,
    payment_method_id=None,
    select_related=True,
) -> QuerySet:
    """Return synchronizations containing a recorded error code or message."""
    return get_payment_method_synchronization_queryset(
        provider_id=provider_id,
        payment_method_id=payment_method_id,
        has_error=True,
        select_related=select_related,
    )