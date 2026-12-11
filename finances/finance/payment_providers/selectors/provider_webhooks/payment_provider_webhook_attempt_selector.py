from django.db.models import F, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
    PaymentProviderWebhookAttempt,
)


def get_attempt_queryset(*, optimize=True) -> QuerySet:
    """
    Return the base webhook attempt queryset.

    The parent delivery and its endpoint and event are selected in the same
    query when optimization is enabled.
    """
    queryset = PaymentProviderWebhookAttempt.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "delivery",
            "delivery__endpoint",
            "delivery__event",
        )

    return queryset


def get_attempt_by_id(attempt_id, *, optimize=True):
    """Return an attempt by its primary key, or None if it does not exist."""
    return get_attempt_queryset(optimize=optimize).filter(
        pk=attempt_id
    ).first()


def get_attempts(
    *,
    delivery_id=None,
    status=None,
    attempt_number=None,
    is_retryable=None,
    response_status_code=None,
    error_code=None,
    remote_request_id=None,
    http_method=None,
    started_after=None,
    started_before=None,
    completed_after=None,
    completed_before=None,
    retry_scheduled_after=None,
    retry_scheduled_before=None,
    created_after=None,
    created_before=None,
    optimize=True,
):
    """
    Return attempts matching the supplied filters.

    All filters are optional and are combined with AND semantics.
    """
    queryset = get_attempt_queryset(optimize=optimize)

    if delivery_id is not None:
        queryset = queryset.filter(delivery_id=delivery_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if is_retryable is not None:
        queryset = queryset.filter(is_retryable=is_retryable)

    if response_status_code is not None:
        queryset = queryset.filter(
            response_status_code=response_status_code
        )

    if error_code is not None:
        queryset = queryset.filter(error_code=error_code)

    if remote_request_id is not None:
        queryset = queryset.filter(remote_request_id=remote_request_id)

    if http_method is not None:
        queryset = queryset.filter(http_method=http_method.upper())

    if started_after is not None:
        queryset = queryset.filter(started_at__gte=started_after)

    if started_before is not None:
        queryset = queryset.filter(started_at__lte=started_before)

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    if retry_scheduled_after is not None:
        queryset = queryset.filter(
            retry_scheduled_at__gte=retry_scheduled_after
        )

    if retry_scheduled_before is not None:
        queryset = queryset.filter(
            retry_scheduled_at__lte=retry_scheduled_before
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    return queryset


def get_attempts_for_delivery(delivery_id, *, optimize=True):
    """Return all attempts belonging to a webhook delivery."""
    return get_attempt_queryset(optimize=optimize).filter(
        delivery_id=delivery_id
    ).order_by("attempt_number")


def get_attempt_by_number(
    delivery_id,
    attempt_number,
    *,
    optimize=True,
):
    """
    Return a specific attempt number for a delivery, or None if it does not
    exist.
    """
    return get_attempt_queryset(optimize=optimize).filter(
        delivery_id=delivery_id,
        attempt_number=attempt_number,
    ).first()


def get_latest_attempt_for_delivery(delivery_id, *, optimize=True):
    """Return the highest-numbered attempt for a delivery, or None."""
    return (
        get_attempt_queryset(optimize=optimize)
        .filter(delivery_id=delivery_id)
        .order_by("-attempt_number", "-created_at")
        .first()
    )


def get_first_attempt_for_delivery(delivery_id, *, optimize=True):
    """Return the lowest-numbered attempt for a delivery, or None."""
    return (
        get_attempt_queryset(optimize=optimize)
        .filter(delivery_id=delivery_id)
        .order_by("attempt_number", "created_at")
        .first()
    )


def get_attempts_by_status(status, *, optimize=True):
    """Return attempts having the specified status."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=status
    )


def get_pending_attempts(*, optimize=True):
    """Return attempts that have not yet started execution."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.PENDING
    )


def get_processing_attempts(*, optimize=True):
    """Return attempts currently being executed."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.PROCESSING
    )


def get_succeeded_attempts(*, optimize=True):
    """Return successfully completed attempts."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.SUCCEEDED
    )


def get_failed_attempts(*, optimize=True):
    """Return attempts that failed with an error."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.FAILED
    )


def get_timed_out_attempts(*, optimize=True):
    """Return attempts that exceeded their configured timeout."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.TIMED_OUT
    )


def get_aborted_attempts(*, optimize=True):
    """Return attempts that were aborted."""
    return get_attempt_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookAttempt.Status.ABORTED
    )


def get_terminal_attempts(*, optimize=True):
    """Return attempts that have reached a terminal status."""
    return get_attempt_queryset(optimize=optimize).filter(
        status__in=(
            PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            PaymentProviderWebhookAttempt.Status.FAILED,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            PaymentProviderWebhookAttempt.Status.ABORTED,
        )
    )


def get_retryable_attempts(*, optimize=True):
    """
    Return failed or timed-out attempts marked as eligible for retry.

    A retryable attempt must have a scheduled retry timestamp to be returned
    by this selector.
    """
    return get_attempt_queryset(optimize=optimize).filter(
        is_retryable=True,
        status__in=(
            PaymentProviderWebhookAttempt.Status.FAILED,
            PaymentProviderWebhookAttempt.Status.TIMED_OUT,
        ),
        retry_scheduled_at__isnull=False,
    )


def get_due_retry_attempts(*, at=None, delivery_id=None, optimize=True):
    """
    Return retryable failed or timed-out attempts whose retry time has arrived.
    """
    reference_time = at or timezone.now()

    queryset = get_retryable_attempts(optimize=optimize).filter(
        retry_scheduled_at__lte=reference_time
    )

    if delivery_id is not None:
        queryset = queryset.filter(delivery_id=delivery_id)

    return queryset.order_by("retry_scheduled_at", "created_at")


def get_scheduled_retry_attempts(
    *,
    delivery_id=None,
    optimize=True,
):
    """Return retryable attempts with a scheduled retry timestamp."""
    queryset = get_retryable_attempts(optimize=optimize)

    if delivery_id is not None:
        queryset = queryset.filter(delivery_id=delivery_id)

    return queryset.order_by("retry_scheduled_at", "created_at")


def get_attempts_with_errors(*, optimize=True):
    """Return attempts containing an error code or error message."""
    return get_attempt_queryset(optimize=optimize).filter(
        Q(error_code__gt="")
        | Q(error_message__gt="")
    )


def get_attempts_with_response(
    *,
    status_code=None,
    optimize=True,
):
    """Return attempts that recorded an HTTP response."""
    queryset = get_attempt_queryset(optimize=optimize).filter(
        response_status_code__isnull=False
    )

    if status_code is not None:
        queryset = queryset.filter(
            response_status_code=status_code
        )

    return queryset


def get_attempts_by_response_status_range(
    minimum_status_code,
    maximum_status_code,
    *,
    optimize=True,
):
    """
    Return attempts whose HTTP response status falls within an inclusive
    range.
    """
    if minimum_status_code > maximum_status_code:
        raise ValueError(
            "minimum_status_code cannot exceed maximum_status_code."
        )

    if not (
        100 <= minimum_status_code <= 599
        and 100 <= maximum_status_code <= 599
    ):
        raise ValueError(
            "HTTP response status codes must be between 100 and 599."
        )

    return get_attempt_queryset(optimize=optimize).filter(
        response_status_code__gte=minimum_status_code,
        response_status_code__lte=maximum_status_code,
    )


def get_successful_http_attempts(*, optimize=True):
    """Return attempts with a successful 2xx HTTP response."""
    return get_attempt_queryset(optimize=optimize).filter(
        response_status_code__gte=200,
        response_status_code__lt=300,
    )


def get_client_error_attempts(*, optimize=True):
    """Return attempts with a 4xx HTTP response."""
    return get_attempt_queryset(optimize=optimize).filter(
        response_status_code__gte=400,
        response_status_code__lt=500,
    )


def get_server_error_attempts(*, optimize=True):
    """Return attempts with a 5xx HTTP response."""
    return get_attempt_queryset(optimize=optimize).filter(
        response_status_code__gte=500,
        response_status_code__lt=600,
    )


def get_attempts_by_error_code(error_code, *, optimize=True):
    """Return attempts matching the specified error code."""
    if not error_code:
        return get_attempt_queryset(optimize=optimize).none()

    return get_attempt_queryset(optimize=optimize).filter(
        error_code=error_code
    )


def get_attempt_by_remote_request_id(
    remote_request_id,
    *,
    optimize=True,
):
    """Return an attempt matching a provider's remote request identifier."""
    if not remote_request_id:
        return None

    return get_attempt_queryset(optimize=optimize).filter(
        remote_request_id=remote_request_id
    ).first()


def get_attempts_for_remote_request(
    remote_request_id,
    *,
    optimize=True,
):
    """Return attempts matching a provider's remote request identifier."""
    if not remote_request_id:
        return get_attempt_queryset(optimize=optimize).none()

    return get_attempt_queryset(optimize=optimize).filter(
        remote_request_id=remote_request_id
    )


def get_long_running_attempts(
    *,
    minimum_duration_ms,
    at=None,
    optimize=True,
):
    """
    Return attempts whose recorded or currently elapsed duration meets the
    supplied threshold.

    Attempts without an explicit duration are evaluated using their start
    and completion timestamps.
    """
    if minimum_duration_ms < 0:
        raise ValueError("minimum_duration_ms must be non-negative.")

    reference_time = at or timezone.now()

    return get_attempt_queryset(optimize=optimize).filter(
        Q(duration_ms__gte=minimum_duration_ms)
        | Q(
            duration_ms__isnull=True,
            started_at__lte=reference_time
            - timezone.timedelta(
                milliseconds=minimum_duration_ms
            ),
            completed_at__isnull=True,
        )
        | Q(
            duration_ms__isnull=True,
            started_at__lte=reference_time
            - timezone.timedelta(
                milliseconds=minimum_duration_ms
            ),
            completed_at__gte=F("started_at")
            + timezone.timedelta(
                milliseconds=minimum_duration_ms
            ),
        )
    )


def search_attempts(search_term, *, optimize=True):
    """
    Search attempts by request identifiers, URLs, error information,
    delivery references, or HTTP method.

    An empty search term returns an empty queryset.
    """
    if not isinstance(search_term, str) or not search_term.strip():
        return get_attempt_queryset(optimize=optimize).none()

    term = search_term.strip()

    return get_attempt_queryset(optimize=optimize).filter(
        Q(remote_request_id__icontains=term)
        | Q(request_url__icontains=term)
        | Q(error_code__icontains=term)
        | Q(error_message__icontains=term)
        | Q(delivery__delivery_reference__icontains=term)
        | Q(http_method__icontains=term)
    )


def get_recent_attempts(
    *,
    limit=100,
    delivery_id=None,
    status=None,
    optimize=True,
):
    """Return the most recently created attempts."""
    if limit is not None and limit < 0:
        raise ValueError("limit must be greater than or equal to zero.")

    queryset = get_attempt_queryset(optimize=optimize)

    if delivery_id is not None:
        queryset = queryset.filter(delivery_id=delivery_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    queryset = queryset.order_by("-created_at", "-started_at", "-pk")

    if limit is not None:
        queryset = queryset[:limit]

    return queryset


def get_attempts_started_between(
    start,
    end,
    *,
    optimize=True,
):
    """Return attempts started within an inclusive datetime range."""
    if start > end:
        raise ValueError("start cannot be later than end.")

    return get_attempt_queryset(optimize=optimize).filter(
        started_at__gte=start,
        started_at__lte=end,
    )


def get_attempts_completed_between(
    start,
    end,
    *,
    optimize=True,
):
    """Return attempts completed within an inclusive datetime range."""
    if start > end:
        raise ValueError("start cannot be later than end.")

    return get_attempt_queryset(optimize=optimize).filter(
        completed_at__gte=start,
        completed_at__lte=end,
    )


def get_attempts_within_delivery_status(
    delivery_status,
    *,
    optimize=True,
):
    """Return attempts whose parent delivery has the specified status."""
    return get_attempt_queryset(optimize=optimize).filter(
        delivery__status=delivery_status
    )


def get_attempts_for_endpoint(endpoint_id, *, optimize=True):
    """Return attempts belonging to deliveries for a webhook endpoint."""
    return get_attempt_queryset(optimize=optimize).filter(
        delivery__endpoint_id=endpoint_id
    )


def get_attempts_for_event(event_id, *, optimize=True):
    """Return attempts belonging to deliveries for a webhook event."""
    return get_attempt_queryset(optimize=optimize).filter(
        delivery__event_id=event_id
    )


def get_attempts_for_active_deliveries(*, optimize=True):
    """Return attempts whose parent deliveries are currently active."""
    return get_attempt_queryset(optimize=optimize).filter(
        delivery__is_active=True
    )


def get_attempts_with_delivery(
    *,
    delivery_id=None,
    status=None,
    optimize=True,
):
    """Return attempts with their parent delivery and related records."""
    queryset = get_attempt_queryset(optimize=optimize)

    if delivery_id is not None:
        queryset = queryset.filter(delivery_id=delivery_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset


def get_delivery_attempt_summary(delivery_id, *, optimize=True):
    """
    Return attempts for a delivery in sequence order.

    The returned queryset can be used to inspect the complete execution
    history of the logical delivery.
    """
    return (
        get_attempt_queryset(optimize=optimize)
        .filter(delivery_id=delivery_id)
        .order_by("attempt_number")
    )


def get_attempts_with_retry_scheduled_between(
    start,
    end,
    *,
    optimize=True,
):
    """Return attempts scheduled for retry within an inclusive time range."""
    if start > end:
        raise ValueError("start cannot be later than end.")

    return get_retryable_attempts(optimize=optimize).filter(
        retry_scheduled_at__gte=start,
        retry_scheduled_at__lte=end,
    )