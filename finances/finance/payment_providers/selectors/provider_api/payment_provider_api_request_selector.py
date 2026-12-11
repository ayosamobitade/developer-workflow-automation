from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_api.payment_provider_api_request import (
    PaymentProviderAPIRequest,
)


DEFAULT_REQUEST_ORDERING = ("-created_at",)

ALLOWED_REQUEST_ORDERING_FIELDS = {
    "reference",
    "external_reference",
    "idempotency_key",
    "environment",
    "http_method",
    "status",
    "attempt_number",
    "timeout_seconds",
    "started_at",
    "completed_at",
    "duration_ms",
    "retryable",
    "retry_count",
    "correlation_id",
    "created_at",
    "updated_at",
}


def get_payment_provider_api_request_queryset() -> QuerySet:
    """
    Return the optimized base queryset for payment provider API requests.

    Related providers and configured endpoints are loaded eagerly to avoid
    additional queries when accessing their fields.
    """
    return PaymentProviderAPIRequest.objects.select_related(
        "payment_provider",
        "api_endpoint",
    )


def get_payment_provider_api_requests(
    *,
    payment_provider_id=None,
    api_endpoint_id=None,
    status=None,
    environment=None,
    http_method=None,
    retryable=None,
    attempt_number=None,
    retry_count=None,
    external_reference=None,
    idempotency_key=None,
    correlation_id=None,
    reference=None,
    search=None,
    created_from=None,
    created_to=None,
    started_from=None,
    started_to=None,
    completed_from=None,
    completed_to=None,
    ordering=None,
) -> QuerySet:
    """
    Return filtered payment provider API requests.

    Filters are optional and can be combined. Search covers internal and
    external references, correlation identifiers, request URLs, and related
    provider and endpoint names.
    """
    queryset = get_payment_provider_api_request_queryset()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if api_endpoint_id is not None:
        queryset = queryset.filter(api_endpoint_id=api_endpoint_id)

    if status is not None:
        if isinstance(status, (list, tuple, set)):
            queryset = queryset.filter(status__in=status)
        else:
            queryset = queryset.filter(status=status)

    if environment is not None:
        if isinstance(environment, (list, tuple, set)):
            queryset = queryset.filter(environment__in=environment)
        else:
            queryset = queryset.filter(environment=environment)

    if http_method is not None:
        if isinstance(http_method, (list, tuple, set)):
            queryset = queryset.filter(http_method__in=http_method)
        else:
            queryset = queryset.filter(http_method=http_method)

    if retryable is not None:
        queryset = queryset.filter(retryable=retryable)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if retry_count is not None:
        queryset = queryset.filter(retry_count=retry_count)

    if external_reference:
        queryset = queryset.filter(
            external_reference__iexact=external_reference.strip()
        )

    if idempotency_key:
        queryset = queryset.filter(
            idempotency_key__iexact=idempotency_key.strip()
        )

    if correlation_id:
        queryset = queryset.filter(
            correlation_id__iexact=correlation_id.strip()
        )

    if reference:
        queryset = queryset.filter(
            reference__iexact=reference.strip()
        )

    if created_from is not None:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_to is not None:
        queryset = queryset.filter(created_at__lte=created_to)

    if started_from is not None:
        queryset = queryset.filter(started_at__gte=started_from)

    if started_to is not None:
        queryset = queryset.filter(started_at__lte=started_to)

    if completed_from is not None:
        queryset = queryset.filter(completed_at__gte=completed_from)

    if completed_to is not None:
        queryset = queryset.filter(completed_at__lte=completed_to)

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(reference__icontains=search_term)
                | Q(external_reference__icontains=search_term)
                | Q(idempotency_key__icontains=search_term)
                | Q(correlation_id__icontains=search_term)
                | Q(request_url__icontains=search_term)
                | Q(payment_provider__name__icontains=search_term)
                | Q(payment_provider__code__icontains=search_term)
                | Q(api_endpoint__name__icontains=search_term)
                | Q(api_endpoint__code__icontains=search_term)
            )

    if ordering:
        requested_ordering = (
            [ordering] if isinstance(ordering, str) else ordering
        )
        safe_ordering = []

        for field in requested_ordering:
            descending = field.startswith("-")
            field_name = field[1:] if descending else field

            if field_name in ALLOWED_REQUEST_ORDERING_FIELDS:
                safe_ordering.append(
                    f"-{field_name}" if descending else field_name
                )

        if safe_ordering:
            queryset = queryset.order_by(*safe_ordering)
        else:
            queryset = queryset.order_by(*DEFAULT_REQUEST_ORDERING)
    else:
        queryset = queryset.order_by(*DEFAULT_REQUEST_ORDERING)

    return queryset


def get_payment_provider_api_request_by_id(
    request_id,
) -> PaymentProviderAPIRequest | None:
    """Return a payment provider API request by its primary key."""
    if not request_id:
        return None

    return get_payment_provider_api_request_queryset().filter(
        pk=request_id
    ).first()


def get_payment_provider_api_request_by_reference(
    reference: str,
) -> PaymentProviderAPIRequest | None:
    """Return a payment provider API request by its unique reference."""
    if not reference:
        return None

    return get_payment_provider_api_request_queryset().filter(
        reference__iexact=reference.strip()
    ).first()


def get_payment_provider_api_request_by_idempotency_key(
    payment_provider_id,
    idempotency_key: str,
    environment: str = None,
) -> PaymentProviderAPIRequest | None:
    """
    Find a request by provider-scoped idempotency key.

    An optional environment further narrows the lookup.
    """
    if not payment_provider_id or not idempotency_key:
        return None

    queryset = get_payment_provider_api_request_queryset().filter(
        payment_provider_id=payment_provider_id,
        idempotency_key__iexact=idempotency_key.strip(),
    )

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by("-created_at").first()


def get_payment_provider_api_requests_for_provider(
    payment_provider_id,
    **filters,
) -> QuerySet:
    """Return requests belonging to a specific payment provider."""
    return get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        **filters,
    )


def get_payment_provider_api_requests_for_endpoint(
    api_endpoint_id,
    **filters,
) -> QuerySet:
    """Return requests made through a specific configured endpoint."""
    return get_payment_provider_api_requests(
        api_endpoint_id=api_endpoint_id,
        **filters,
    )


def get_payment_provider_api_requests_by_status(
    status,
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """Return requests matching one or more execution statuses."""
    return get_payment_provider_api_requests(
        status=status,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_pending_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """Return requests awaiting execution."""
    return get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        environment=environment,
        status=PaymentProviderAPIRequest.Status.PENDING,
        ordering=ordering,
    )


def get_processing_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """Return requests currently being processed."""
    return get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        environment=environment,
        status=PaymentProviderAPIRequest.Status.PROCESSING,
        ordering=ordering,
    )


def get_failed_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    retryable=None,
    ordering=None,
) -> QuerySet:
    """Return requests that failed execution."""
    return get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        environment=environment,
        status=PaymentProviderAPIRequest.Status.FAILED,
        retryable=retryable,
        ordering=ordering,
    )


def get_retryable_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """
    Return failed or timed-out requests that are explicitly marked retryable.

    Successful, pending, processing, and cancelled requests are excluded.
    """
    return get_payment_provider_api_request_queryset().filter(
        Q(status=PaymentProviderAPIRequest.Status.FAILED)
        | Q(status=PaymentProviderAPIRequest.Status.TIMEOUT),
        retryable=True,
    ).filter(
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        )
    ).filter(
        **(
            {"environment": environment}
            if environment is not None
            else {}
        )
    ).order_by(
        *(ordering if isinstance(ordering, (list, tuple)) else [ordering])
    ) if ordering else get_payment_provider_api_request_queryset().filter(
        Q(status=PaymentProviderAPIRequest.Status.FAILED)
        | Q(status=PaymentProviderAPIRequest.Status.TIMEOUT),
        retryable=True,
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        ),
        **(
            {"environment": environment}
            if environment is not None
            else {}
        ),
    ).order_by(*DEFAULT_REQUEST_ORDERING)


def get_terminal_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    status=None,
    ordering=None,
) -> QuerySet:
    """Return completed requests, optionally narrowed by terminal status."""
    terminal_statuses = [
        PaymentProviderAPIRequest.Status.SUCCEEDED,
        PaymentProviderAPIRequest.Status.FAILED,
        PaymentProviderAPIRequest.Status.TIMEOUT,
        PaymentProviderAPIRequest.Status.CANCELLED,
    ]

    if status is not None:
        statuses = (
            list(status)
            if isinstance(status, (list, tuple, set))
            else [status]
        )
        terminal_statuses = [
            value for value in statuses if value in terminal_statuses
        ]

    return get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        environment=environment,
        status=terminal_statuses,
        ordering=ordering,
    )


def get_incomplete_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """Return requests that have not reached a terminal status."""
    return get_payment_provider_api_request_queryset().filter(
        status__in=[
            PaymentProviderAPIRequest.Status.PENDING,
            PaymentProviderAPIRequest.Status.PROCESSING,
        ],
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        ),
        **(
            {"environment": environment}
            if environment is not None
            else {}
        ),
    ).order_by(
        *(ordering if isinstance(ordering, (list, tuple)) else [ordering])
    ) if ordering else get_payment_provider_api_request_queryset().filter(
        status__in=[
            PaymentProviderAPIRequest.Status.PENDING,
            PaymentProviderAPIRequest.Status.PROCESSING,
        ],
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        ),
        **(
            {"environment": environment}
            if environment is not None
            else {}
        ),
    ).order_by(*DEFAULT_REQUEST_ORDERING)


def get_payment_provider_api_request_count(
    payment_provider_id=None,
    api_endpoint_id=None,
    status=None,
    environment=None,
    retryable=None,
) -> int:
    """Return the number of requests matching the supplied filters."""
    queryset = get_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        api_endpoint_id=api_endpoint_id,
        status=status,
        environment=environment,
        retryable=retryable,
    )
    return queryset.count()


def get_payment_provider_api_request_count_by_status(
    payment_provider_id=None,
    environment=None,
) -> dict:
    """Return request counts grouped by execution status."""
    from django.db.models import Count

    queryset = PaymentProviderAPIRequest.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if environment is not None:
        queryset = queryset.filter(environment=environment)

    return {
        row["status"]: row["total"]
        for row in queryset.values("status").annotate(total=Count("id"))
    }


def get_retryable_payment_provider_api_request_count(
    payment_provider_id=None,
    environment=None,
) -> int:
    """Return the number of requests eligible for retry."""
    return get_retryable_payment_provider_api_requests(
        payment_provider_id=payment_provider_id,
        environment=environment,
    ).count()


def get_uncompleted_payment_provider_api_requests(
    payment_provider_id=None,
    environment=None,
    ordering=None,
) -> QuerySet:
    """
    Return requests without a completion timestamp.

    This includes pending and processing requests, as well as any records
    whose execution has not yet been finalized.
    """
    return get_payment_provider_api_request_queryset().filter(
        completed_at__isnull=True,
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        ),
        **(
            {"environment": environment}
            if environment is not None
            else {}
        ),
    ).order_by(
        *(ordering if isinstance(ordering, (list, tuple)) else [ordering])
    ) if ordering else get_payment_provider_api_request_queryset().filter(
        completed_at__isnull=True,
        **(
            {"payment_provider_id": payment_provider_id}
            if payment_provider_id is not None
            else {}
        ),
        **(
            {"environment": environment}
            if environment is not None
            else {}
        ),
    ).order_by(*DEFAULT_REQUEST_ORDERING)