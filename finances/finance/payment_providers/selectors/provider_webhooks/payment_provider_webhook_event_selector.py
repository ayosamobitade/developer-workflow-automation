from django.db.models import Exists, OuterRef, Prefetch, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)


def get_webhook_event_queryset(*, optimize=True):
    """
    Return the base queryset for payment provider webhook events.

    Related provider records are selected when optimization is enabled.
    Delivery records are not loaded automatically because an event may have
    a large number of deliveries.
    """
    queryset = PaymentProviderWebhookEvent.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "provider",
            "provider_account",
        )

    return queryset


def get_webhook_event_by_id(event_id, *, optimize=True):
    """Retrieve a webhook event by its primary key."""
    return get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        pk=event_id,
    ).first()


def get_webhook_event_by_id_or_raise(event_id, *, optimize=True):
    """Retrieve a webhook event by primary key or raise DoesNotExist."""
    return get_webhook_event_queryset(
        optimize=optimize,
    ).get(
        pk=event_id,
    )


def get_webhook_event_by_reference(
    event_reference,
    *,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve a webhook event by its provider-scoped event reference.

    Supplying provider_id is recommended because event references are unique
    only within a provider.
    """
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        event_reference=event_reference,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.first()


def get_webhook_event_by_reference_or_raise(
    event_reference,
    *,
    provider_id,
    optimize=True,
):
    """Retrieve an event by provider and reference or raise DoesNotExist."""
    return get_webhook_event_queryset(
        optimize=optimize,
    ).get(
        provider_id=provider_id,
        event_reference=event_reference,
    )


def get_webhook_event_by_idempotency_key(
    idempotency_key,
    *,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve an event by its idempotency key.

    Idempotency keys are not database-unique, so callers should scope the
    lookup to a provider whenever possible.
    """
    if not idempotency_key:
        return None

    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        idempotency_key=idempotency_key,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("-created_at").first()


def get_webhook_events(
    *,
    provider_id=None,
    provider_account_id=None,
    event_type=None,
    event_reference=None,
    idempotency_key=None,
    status=None,
    statuses=None,
    source=None,
    payload_hash=None,
    is_active=None,
    is_terminal=None,
    can_be_processed=None,
    has_deliveries=None,
    occurred_after=None,
    occurred_before=None,
    processed_after=None,
    processed_before=None,
    failed_after=None,
    failed_before=None,
    created_after=None,
    created_before=None,
    search=None,
    optimize=True,
):
    """
    Retrieve webhook events using optional filters.

    Date range boundaries are inclusive. When both boundaries are supplied,
    the lower boundary must not be later than the upper boundary.
    """
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(
            provider_account_id=provider_account_id,
        )

    if event_type:
        queryset = queryset.filter(event_type=event_type)

    if event_reference:
        queryset = queryset.filter(event_reference=event_reference)

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if status:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        queryset = queryset.filter(status__in=statuses)

    if source:
        queryset = queryset.filter(source=source)

    if payload_hash:
        queryset = queryset.filter(payload_hash=payload_hash)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_terminal is True:
        queryset = queryset.filter(
            status__in=(
                PaymentProviderWebhookEvent.Status.PROCESSED,
                PaymentProviderWebhookEvent.Status.CANCELLED,
            ),
        )
    elif is_terminal is False:
        queryset = queryset.exclude(
            status__in=(
                PaymentProviderWebhookEvent.Status.PROCESSED,
                PaymentProviderWebhookEvent.Status.CANCELLED,
            ),
        )

    if can_be_processed is True:
        queryset = queryset.filter(
            is_active=True,
            status__in=(
                PaymentProviderWebhookEvent.Status.PENDING,
                PaymentProviderWebhookEvent.Status.FAILED,
            ),
        )
    elif can_be_processed is False:
        queryset = queryset.exclude(
            is_active=True,
            status__in=(
                PaymentProviderWebhookEvent.Status.PENDING,
                PaymentProviderWebhookEvent.Status.FAILED,
            ),
        )

    if has_deliveries is not None:
        delivery_queryset = (
            PaymentProviderWebhookEvent.deliveries.rel.related_model.objects
            .filter(event_id=OuterRef("pk"))
        )
        delivery_exists = Exists(delivery_queryset)

        queryset = queryset.annotate(
            _has_deliveries=delivery_exists,
        ).filter(
            _has_deliveries=has_deliveries,
        )

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    if processed_after is not None:
        queryset = queryset.filter(processed_at__gte=processed_after)

    if processed_before is not None:
        queryset = queryset.filter(processed_at__lte=processed_before)

    if failed_after is not None:
        queryset = queryset.filter(failed_at__gte=failed_after)

    if failed_before is not None:
        queryset = queryset.filter(failed_at__lte=failed_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if search:
        queryset = queryset.filter(
            models.Q(event_type__icontains=search)
            | models.Q(event_reference__icontains=search)
            | models.Q(idempotency_key__icontains=search)
            | models.Q(source__icontains=search)
            | models.Q(last_error_code__icontains=search)
            | models.Q(last_error_message__icontains=search)
        )

    return queryset.order_by("-occurred_at", "-created_at")


def get_webhook_events_for_provider(
    provider_id,
    *,
    optimize=True,
):
    """Retrieve all webhook events belonging to a provider."""
    return get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        provider_id=provider_id,
    )


def get_webhook_events_for_provider_account(
    provider_account_id,
    *,
    optimize=True,
):
    """Retrieve all webhook events associated with a provider account."""
    return get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        provider_account_id=provider_account_id,
    )


def get_webhook_events_by_status(
    status,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve webhook events matching a specific processing status."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=status,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_pending_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve active events waiting to be processed."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=PaymentProviderWebhookEvent.Status.PENDING,
        is_active=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_processing_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events currently undergoing processing."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=PaymentProviderWebhookEvent.Status.PROCESSING,
        is_active=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_failed_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve failed events eligible for processing or investigation."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=PaymentProviderWebhookEvent.Status.FAILED,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_processable_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve active pending or failed events eligible for processing."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        is_active=True,
        status__in=(
            PaymentProviderWebhookEvent.Status.PENDING,
            PaymentProviderWebhookEvent.Status.FAILED,
        ),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_processed_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve successfully processed webhook events."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=PaymentProviderWebhookEvent.Status.PROCESSED,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_cancelled_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve cancelled webhook events."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status=PaymentProviderWebhookEvent.Status.CANCELLED,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_terminal_webhook_events(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve processed and cancelled webhook events."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        status__in=(
            PaymentProviderWebhookEvent.Status.PROCESSED,
            PaymentProviderWebhookEvent.Status.CANCELLED,
        ),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_with_deliveries(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve webhook events that have at least one delivery."""
    delivery_queryset = (
        PaymentProviderWebhookEvent.deliveries.rel.related_model.objects
        .filter(event_id=OuterRef("pk"))
    )

    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).annotate(
        _has_deliveries=Exists(delivery_queryset),
    ).filter(
        _has_deliveries=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_without_deliveries(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve webhook events that do not yet have any deliveries."""
    delivery_queryset = (
        PaymentProviderWebhookEvent.deliveries.rel.related_model.objects
        .filter(event_id=OuterRef("pk"))
    )

    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).annotate(
        _has_deliveries=Exists(delivery_queryset),
    ).filter(
        _has_deliveries=False,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_by_event_type(
    event_type,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events matching a canonical event type."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        event_type=event_type,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_by_idempotency_key(
    idempotency_key,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events matching an idempotency key."""
    if not idempotency_key:
        return get_webhook_event_queryset(
            optimize=optimize,
        ).none()

    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        idempotency_key=idempotency_key,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("-created_at")


def get_webhook_events_with_errors(
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events containing recorded processing errors."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).exclude(
        last_error_code="",
        last_error_message="",
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_recent_webhook_events(
    *,
    limit=50,
    provider_id=None,
    optimize=True,
):
    """Retrieve the most recently occurred webhook events."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if limit is not None:
        queryset = queryset[:max(limit, 0)]

    return queryset.order_by("-occurred_at", "-created_at")


def get_webhook_events_occurred_between(
    start_datetime,
    end_datetime,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events whose occurrence timestamps fall within a range."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        occurred_at__gte=start_datetime,
        occurred_at__lte=end_datetime,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_created_between(
    start_datetime,
    end_datetime,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events created within a datetime range."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        created_at__gte=start_datetime,
        created_at__lte=end_datetime,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_processed_between(
    start_datetime,
    end_datetime,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events processed within a datetime range."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        processed_at__gte=start_datetime,
        processed_at__lte=end_datetime,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_failed_between(
    start_datetime,
    end_datetime,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events that failed within a datetime range."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        failed_at__gte=start_datetime,
        failed_at__lte=end_datetime,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_by_source(
    source,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events generated by a specific internal source."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        source=source,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_by_payload_hash(
    payload_hash,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve events matching a canonical payload hash."""
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    ).filter(
        payload_hash=payload_hash,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_with_delivery_queryset(
    *,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve events with their deliveries prefetched.

    Use this queryset when callers need to inspect delivery records for
    multiple events, avoiding an N+1 query pattern.
    """
    queryset = get_webhook_event_queryset(
        optimize=optimize,
    )

    delivery_model = (
        PaymentProviderWebhookEvent.deliveries.rel.related_model
    )

    delivery_queryset = delivery_model.objects.select_related(
        "endpoint",
    ).order_by("-created_at")

    queryset = queryset.prefetch_related(
        Prefetch(
            "deliveries",
            queryset=delivery_queryset,
        ),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_events_due_for_processing(
    *,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve active events eligible for processing.

    The model does not define a separate scheduled processing timestamp;
    eligibility is therefore based on its active flag and processing status.
    """
    queryset = get_processable_webhook_events(
        provider_id=provider_id,
        optimize=optimize,
    )

    return queryset.filter(
        occurred_at__lte=timezone.now(),
    )