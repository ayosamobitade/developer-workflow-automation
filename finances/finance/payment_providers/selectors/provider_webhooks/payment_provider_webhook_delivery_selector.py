from django.db.models import Count, F, Prefetch, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_delivery import (
    PaymentProviderWebhookDelivery,
)


def get_delivery_queryset(*, optimize=True) -> QuerySet:
    """
    Return the base webhook delivery queryset.

    Related endpoint and event records are selected in the same query.
    Attempts are prefetched when optimization is enabled.
    """
    queryset = PaymentProviderWebhookDelivery.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "endpoint",
            "event",
        ).prefetch_related(
            "attempts",
        )

    return queryset


def get_delivery_by_id(delivery_id, *, optimize=True):
    """Return a delivery by its primary key, or None if it does not exist."""
    return get_delivery_queryset(optimize=optimize).filter(
        pk=delivery_id
    ).first()


def get_delivery_by_reference(delivery_reference, *, optimize=True):
    """Return a delivery by its unique delivery reference, or None."""
    if not delivery_reference:
        return None

    return get_delivery_queryset(optimize=optimize).filter(
        delivery_reference=delivery_reference
    ).first()


def get_deliveries(
    *,
    status=None,
    endpoint_id=None,
    event_id=None,
    is_active=None,
    event_type=None,
    event_reference=None,
    delivery_reference=None,
    created_after=None,
    created_before=None,
    scheduled_after=None,
    scheduled_before=None,
    optimize=True,
):
    """
    Return deliveries matching the supplied filters.

    All filters are optional and are combined with AND semantics.
    """
    queryset = get_delivery_queryset(optimize=optimize)

    if status is not None:
        queryset = queryset.filter(status=status)

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    if event_id is not None:
        queryset = queryset.filter(event_id=event_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    if event_reference is not None:
        queryset = queryset.filter(event_reference=event_reference)

    if delivery_reference is not None:
        queryset = queryset.filter(
            delivery_reference=delivery_reference
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if scheduled_after is not None:
        queryset = queryset.filter(scheduled_at__gte=scheduled_after)

    if scheduled_before is not None:
        queryset = queryset.filter(scheduled_at__lte=scheduled_before)

    return queryset


def get_deliveries_for_endpoint(endpoint_id, *, optimize=True):
    """Return all deliveries associated with a webhook endpoint."""
    return get_delivery_queryset(optimize=optimize).filter(
        endpoint_id=endpoint_id
    )


def get_deliveries_for_event(event_id, *, optimize=True):
    """Return all deliveries associated with a webhook event."""
    return get_delivery_queryset(optimize=optimize).filter(
        event_id=event_id
    )


def get_deliveries_by_status(status, *, optimize=True):
    """Return deliveries having the specified status."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=status
    )


def get_pending_deliveries(*, optimize=True):
    """Return active deliveries awaiting their first or next execution."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.PENDING,
        is_active=True,
    )


def get_processing_deliveries(*, optimize=True):
    """Return deliveries currently being processed."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.PROCESSING,
        is_active=True,
    )


def get_retrying_deliveries(*, optimize=True):
    """Return active deliveries waiting for a retry."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.RETRYING,
        is_active=True,
    )


def get_failed_deliveries(*, optimize=True):
    """Return deliveries whose most recent execution failed."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.FAILED
    )


def get_delivered_deliveries(*, optimize=True):
    """Return successfully delivered webhook records."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.DELIVERED
    )


def get_terminal_deliveries(*, optimize=True):
    """Return deliveries that will not be processed again."""
    return get_delivery_queryset(optimize=optimize).filter(
        status__in=(
            PaymentProviderWebhookDelivery.Status.DELIVERED,
            PaymentProviderWebhookDelivery.Status.CANCELLED,
            PaymentProviderWebhookDelivery.Status.EXHAUSTED,
        )
    )


def get_retryable_deliveries(*, optimize=True):
    """
    Return active deliveries eligible for another execution.

    A delivery is eligible when it is pending, failed, or retrying and has
    attempts remaining.
    """
    return (
        get_delivery_queryset(optimize=optimize)
        .filter(
            is_active=True,
            status__in=(
                PaymentProviderWebhookDelivery.Status.PENDING,
                PaymentProviderWebhookDelivery.Status.FAILED,
                PaymentProviderWebhookDelivery.Status.RETRYING,
            ),
            attempt_count__lt=F("maximum_attempts"),
        )
    )


def get_due_deliveries(*, at=None, endpoint_id=None, optimize=True):
    """
    Return active deliveries that are due for execution.

    Pending deliveries are due when scheduled_at is not later than the
    reference time. Retrying deliveries are due when next_attempt_at is
    not later than that time.
    """
    reference_time = at or timezone.now()

    queryset = get_retryable_deliveries(optimize=optimize).filter(
        Q(
            status=PaymentProviderWebhookDelivery.Status.PENDING,
            scheduled_at__lte=reference_time,
        )
        | Q(
            status__in=(
                PaymentProviderWebhookDelivery.Status.FAILED,
                PaymentProviderWebhookDelivery.Status.RETRYING,
            ),
            next_attempt_at__isnull=False,
            next_attempt_at__lte=reference_time,
        )
    )

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    return queryset.order_by("scheduled_at", "created_at")


def get_overdue_deliveries(*, at=None, optimize=True):
    """
    Return active pending or retrying deliveries whose scheduled execution
    time has passed.
    """
    reference_time = at or timezone.now()

    return (
        get_delivery_queryset(optimize=optimize)
        .filter(
            is_active=True,
            attempt_count__lt=F("maximum_attempts"),
        )
        .filter(
            Q(
                status=PaymentProviderWebhookDelivery.Status.PENDING,
                scheduled_at__lt=reference_time,
            )
            | Q(
                status=PaymentProviderWebhookDelivery.Status.RETRYING,
                next_attempt_at__isnull=False,
                next_attempt_at__lt=reference_time,
            )
        )
        .order_by("scheduled_at", "created_at")
    )


def get_exhausted_deliveries(*, optimize=True):
    """Return deliveries whose configured attempt limit has been reached."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.EXHAUSTED
    )


def get_cancelled_deliveries(*, optimize=True):
    """Return cancelled webhook deliveries."""
    return get_delivery_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookDelivery.Status.CANCELLED
    )


def get_deliveries_with_attempts(
    *,
    endpoint_id=None,
    status=None,
    optimize=True,
):
    """Return deliveries with their attempt records prefetched."""
    queryset = get_delivery_queryset(optimize=optimize).prefetch_related(
        "attempts"
    )

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset


def get_delivery_with_attempts(delivery_id):
    """Return one delivery with its attempts ordered by attempt number."""
    from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
        PaymentProviderWebhookAttempt,
    )

    attempts = PaymentProviderWebhookAttempt.objects.order_by(
        "attempt_number"
    )

    return (
        PaymentProviderWebhookDelivery.objects.select_related(
            "endpoint",
            "event",
        )
        .prefetch_related(
            Prefetch(
                "attempts",
                queryset=attempts,
            )
        )
        .filter(pk=delivery_id)
        .first()
    )


def get_deliveries_with_attempt_counts(*, optimize=True):
    """Return deliveries annotated with their number of recorded attempts."""
    return get_delivery_queryset(optimize=optimize).annotate(
        recorded_attempt_count=Count("attempts", distinct=True)
    )


def search_deliveries(search_term, *, optimize=True):
    """
    Search deliveries by reference, event identifiers, or error information.

    An empty search term returns an empty queryset.
    """
    if not isinstance(search_term, str) or not search_term.strip():
        return get_delivery_queryset(optimize=optimize).none()

    term = search_term.strip()

    return get_delivery_queryset(optimize=optimize).filter(
        Q(delivery_reference__icontains=term)
        | Q(event_type__icontains=term)
        | Q(event_reference__icontains=term)
        | Q(last_error_code__icontains=term)
        | Q(last_error_message__icontains=term)
    )


def get_deliveries_with_errors(*, optimize=True):
    """Return deliveries containing a recorded error code or message."""
    return get_delivery_queryset(optimize=optimize).filter(
        Q(last_error_code__gt="")
        | Q(last_error_message__gt="")
    )


def get_recent_deliveries(*, limit=100, endpoint_id=None, optimize=True):
    """Return the most recently created deliveries."""
    if limit is not None and limit < 0:
        raise ValueError("limit must be greater than or equal to zero.")

    queryset = get_delivery_queryset(optimize=optimize)

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    queryset = queryset.order_by("-created_at", "-pk")

    if limit is not None:
        queryset = queryset[:limit]

    return queryset