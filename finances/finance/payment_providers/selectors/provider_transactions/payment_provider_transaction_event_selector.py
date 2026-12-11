from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)


def get_payment_provider_transaction_event_queryset() -> QuerySet:
    """
    Return the base optimized queryset for transaction events.

    Related transaction, provider, account, transaction status, and event
    status records are loaded eagerly to reduce database queries.
    """
    return (
        PaymentProviderTransactionEvent.objects.select_related(
            "transaction",
            "transaction__provider",
            "transaction__provider_account",
            "transaction__status",
            "previous_status",
            "new_status",
        )
        .all()
        .order_by("occurred_at", "created_at")
    )


def get_payment_provider_transaction_event_by_id(
    event_id,
) -> PaymentProviderTransactionEvent | None:
    """Retrieve a transaction event by its primary key."""
    return get_payment_provider_transaction_event_queryset().filter(
        pk=event_id,
    ).first()


def get_payment_provider_transaction_event_by_external_id(
    transaction_id,
    source: str,
    external_event_id: str,
) -> PaymentProviderTransactionEvent | None:
    """Retrieve an event using its transaction, source, and external ID."""
    if not external_event_id:
        return None

    return get_payment_provider_transaction_event_queryset().filter(
        transaction_id=transaction_id,
        source=source,
        external_event_id=external_event_id,
    ).first()


def get_payment_provider_transaction_event_by_idempotency_key(
    transaction_id,
    idempotency_key: str,
) -> PaymentProviderTransactionEvent | None:
    """Retrieve an event by its transaction-specific idempotency key."""
    if not idempotency_key:
        return None

    return get_payment_provider_transaction_event_queryset().filter(
        transaction_id=transaction_id,
        idempotency_key=idempotency_key,
    ).first()


def get_payment_provider_transaction_events(
    *,
    transaction_id=None,
    transaction=None,
    provider_id=None,
    provider=None,
    event_type=None,
    event_types=None,
    severity=None,
    severities=None,
    source=None,
    sources=None,
    previous_status_id=None,
    new_status_id=None,
    status_id=None,
    external_event_id=None,
    correlation_id=None,
    idempotency_key=None,
    occurred_after=None,
    occurred_before=None,
    created_after=None,
    created_before=None,
    search=None,
    metadata_filters=None,
    is_error=None,
    is_critical=None,
    is_webhook_event=None,
    is_provider_generated=None,
    is_platform_generated=None,
    ordering=None,
) -> QuerySet:
    """
    Retrieve transaction events using optional filtering criteria.

    Supports transaction/provider relationships, event classifications,
    status references, external identifiers, date ranges, metadata lookups,
    derived event categories, and text search.
    """
    queryset = get_payment_provider_transaction_event_queryset()

    if transaction is not None:
        transaction_id = getattr(transaction, "pk", transaction)

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)

    if provider_id is not None:
        queryset = queryset.filter(transaction__provider_id=provider_id)

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    if event_types is not None:
        queryset = queryset.filter(event_type__in=event_types)

    if severity is not None:
        queryset = queryset.filter(severity=severity)

    if severities is not None:
        queryset = queryset.filter(severity__in=severities)

    if source is not None:
        queryset = queryset.filter(source=source)

    if sources is not None:
        queryset = queryset.filter(source__in=sources)

    if previous_status_id is not None:
        queryset = queryset.filter(previous_status_id=previous_status_id)

    if new_status_id is not None:
        queryset = queryset.filter(new_status_id=new_status_id)

    if status_id is not None:
        queryset = queryset.filter(
            Q(previous_status_id=status_id) | Q(new_status_id=status_id)
        )

    if external_event_id:
        queryset = queryset.filter(external_event_id=external_event_id)

    if correlation_id:
        queryset = queryset.filter(correlation_id=correlation_id)

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(**{f"metadata__{key}": value})

    if is_error is True:
        queryset = queryset.filter(
            severity__in=[
                PaymentProviderTransactionEvent.Severity.ERROR,
                PaymentProviderTransactionEvent.Severity.CRITICAL,
            ]
        )
    elif is_error is False:
        queryset = queryset.exclude(
            severity__in=[
                PaymentProviderTransactionEvent.Severity.ERROR,
                PaymentProviderTransactionEvent.Severity.CRITICAL,
            ]
        )

    if is_critical is not None:
        queryset = queryset.filter(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL
        ) if is_critical else queryset.exclude(
            severity=PaymentProviderTransactionEvent.Severity.CRITICAL
        )

    webhook_event_types = [
        PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED,
        PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED,
    ]

    if is_webhook_event is True:
        queryset = queryset.filter(event_type__in=webhook_event_types)
    elif is_webhook_event is False:
        queryset = queryset.exclude(event_type__in=webhook_event_types)

    if is_provider_generated is not None:
        queryset = queryset.filter(
            source=PaymentProviderTransactionEvent.Source.PROVIDER
        ) if is_provider_generated else queryset.exclude(
            source=PaymentProviderTransactionEvent.Source.PROVIDER
        )

    if is_platform_generated is not None:
        queryset = queryset.filter(
            source=PaymentProviderTransactionEvent.Source.PLATFORM
        ) if is_platform_generated else queryset.exclude(
            source=PaymentProviderTransactionEvent.Source.PLATFORM
        )

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(external_event_id__icontains=search)
            | Q(correlation_id__icontains=search)
            | Q(idempotency_key__icontains=search)
            | Q(transaction__reference__icontains=search)
        )

    if ordering:
        allowed_ordering_fields = {
            "occurred_at",
            "-occurred_at",
            "created_at",
            "-created_at",
            "event_type",
            "-event_type",
            "severity",
            "-severity",
            "source",
            "-source",
        }
        valid_ordering = [
            field
            for field in ordering
            if field in allowed_ordering_fields
        ]

        if valid_ordering:
            queryset = queryset.order_by(*valid_ordering)

    return queryset


def get_payment_provider_transaction_events_for_transaction(
    transaction,
    **filters,
) -> QuerySet:
    """Retrieve events belonging to a specific payment transaction."""
    transaction_id = getattr(transaction, "pk", transaction)

    return get_payment_provider_transaction_events(
        transaction_id=transaction_id,
        **filters,
    )


def get_payment_provider_transaction_events_for_provider(
    provider,
    **filters,
) -> QuerySet:
    """Retrieve transaction events associated with a payment provider."""
    provider_id = getattr(provider, "pk", provider)

    return get_payment_provider_transaction_events(
        provider_id=provider_id,
        **filters,
    )


def get_payment_provider_transaction_events_by_type(
    event_type: str,
    **filters,
) -> QuerySet:
    """Retrieve events matching a specific event type."""
    return get_payment_provider_transaction_events(
        event_type=event_type,
        **filters,
    )


def get_payment_provider_transaction_events_by_severity(
    severity: str,
    **filters,
) -> QuerySet:
    """Retrieve events matching a specific severity."""
    return get_payment_provider_transaction_events(
        severity=severity,
        **filters,
    )


def get_payment_provider_transaction_events_by_source(
    source: str,
    **filters,
) -> QuerySet:
    """Retrieve events generated by a specific source."""
    return get_payment_provider_transaction_events(
        source=source,
        **filters,
    )


def get_payment_provider_transaction_status_events(
    status_id,
    **filters,
) -> QuerySet:
    """Retrieve events referencing a status as either previous or new."""
    return get_payment_provider_transaction_events(
        status_id=status_id,
        **filters,
    )


def get_payment_provider_transaction_webhook_events(
    **filters,
) -> QuerySet:
    """Retrieve webhook-related transaction events."""
    return get_payment_provider_transaction_events(
        is_webhook_event=True,
        **filters,
    )


def get_payment_provider_transaction_error_events(
    **filters,
) -> QuerySet:
    """Retrieve error and critical transaction events."""
    return get_payment_provider_transaction_events(
        is_error=True,
        **filters,
    )


def get_payment_provider_transaction_critical_events(
    **filters,
) -> QuerySet:
    """Retrieve critical transaction events."""
    return get_payment_provider_transaction_events(
        is_critical=True,
        **filters,
    )


def get_payment_provider_transaction_success_events(
    **filters,
) -> QuerySet:
    """Retrieve completed, refunded, and reversed transaction events."""
    return get_payment_provider_transaction_events(
        event_types=[
            PaymentProviderTransactionEvent.EventType.COMPLETED,
            PaymentProviderTransactionEvent.EventType.REFUNDED,
            PaymentProviderTransactionEvent.EventType.REVERSED,
        ],
        **filters,
    )


def get_payment_provider_transaction_failure_events(
    **filters,
) -> QuerySet:
    """Retrieve failed transaction events."""
    return get_payment_provider_transaction_events(
        event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        **filters,
    )


def get_payment_provider_transaction_events_in_period(
    start,
    end,
    **filters,
) -> QuerySet:
    """Retrieve events occurring within an inclusive datetime range."""
    if start > end:
        return get_payment_provider_transaction_event_queryset().none()

    return get_payment_provider_transaction_events(
        occurred_after=start,
        occurred_before=end,
        **filters,
    )


def get_recent_payment_provider_transaction_events(
    *,
    limit: int = 100,
    **filters,
) -> QuerySet:
    """Retrieve the most recently occurring transaction events."""
    queryset = get_payment_provider_transaction_events(
        **filters,
    ).order_by("-occurred_at", "-created_at")

    if limit is None or limit <= 0:
        return queryset.none()

    return queryset[:limit]


def get_latest_payment_provider_transaction_event(
    transaction,
    *,
    event_type=None,
) -> PaymentProviderTransactionEvent | None:
    """Retrieve the latest event for a transaction, optionally by type."""
    transaction_id = getattr(transaction, "pk", transaction)

    queryset = get_payment_provider_transaction_events(
        transaction_id=transaction_id,
    ).order_by("-occurred_at", "-created_at")

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    return queryset.first()


def get_first_payment_provider_transaction_event(
    transaction,
    *,
    event_type=None,
) -> PaymentProviderTransactionEvent | None:
    """Retrieve the earliest event for a transaction, optionally by type."""
    transaction_id = getattr(transaction, "pk", transaction)

    queryset = get_payment_provider_transaction_events(
        transaction_id=transaction_id,
    ).order_by("occurred_at", "created_at")

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    return queryset.first()


def get_payment_provider_transaction_event_count(
    **filters,
) -> int:
    """Return the number of transaction events matching the supplied filters."""
    return get_payment_provider_transaction_events(
        **filters,
    ).count()


def get_payment_provider_transaction_event_counts_by_type(
    *,
    transaction_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
):
    """Return event counts grouped by event type."""
    from django.db.models import Count

    queryset = get_payment_provider_transaction_events(
        transaction_id=transaction_id,
        provider_id=provider_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )

    return (
        queryset.order_by()
        .values("event_type")
        .annotate(total=Count("id"))
        .order_by("event_type")
    )


def get_payment_provider_transaction_event_counts_by_severity(
    *,
    transaction_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
):
    """Return event counts grouped by severity."""
    from django.db.models import Count

    queryset = get_payment_provider_transaction_events(
        transaction_id=transaction_id,
        provider_id=provider_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )

    return (
        queryset.order_by()
        .values("severity")
        .annotate(total=Count("id"))
        .order_by("severity")
    )


def get_payment_provider_transaction_event_counts_by_source(
    *,
    transaction_id=None,
    provider_id=None,
    occurred_after=None,
    occurred_before=None,
):
    """Return event counts grouped by source."""
    from django.db.models import Count

    queryset = get_payment_provider_transaction_events(
        transaction_id=transaction_id,
        provider_id=provider_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )

    return (
        queryset.order_by()
        .values("source")
        .annotate(total=Count("id"))
        .order_by("source")
    )


def get_payment_provider_transaction_events_since(
    since=None,
    **filters,
) -> QuerySet:
    """Retrieve events occurring since a supplied time or the current time."""
    if since is None:
        since = timezone.now()

    return get_payment_provider_transaction_events(
        occurred_after=since,
        **filters,
    )


def get_payment_provider_transaction_events_for_correlation(
    correlation_id: str,
) -> QuerySet:
    """Retrieve all events sharing a correlation identifier."""
    if not correlation_id:
        return get_payment_provider_transaction_event_queryset().none()

    return get_payment_provider_transaction_events(
        correlation_id=correlation_id,
    )


def get_payment_provider_transaction_events_for_external_id(
    external_event_id: str,
    *,
    source=None,
    provider_id=None,
) -> QuerySet:
    """Retrieve events matching an external event identifier."""
    if not external_event_id:
        return get_payment_provider_transaction_event_queryset().none()

    return get_payment_provider_transaction_events(
        external_event_id=external_event_id,
        source=source,
        provider_id=provider_id,
    )


def get_payment_provider_transaction_events_for_idempotency_key(
    idempotency_key: str,
) -> QuerySet:
    """Retrieve events matching an idempotency key."""
    if not idempotency_key:
        return get_payment_provider_transaction_event_queryset().none()

    return get_payment_provider_transaction_events(
        idempotency_key=idempotency_key,
    )