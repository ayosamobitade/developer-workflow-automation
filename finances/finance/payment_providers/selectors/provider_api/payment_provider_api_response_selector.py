from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)


DEFAULT_ORDERING = ("-received_at",)

ALLOWED_ORDERING_FIELDS = {
    "received_at",
    "-received_at",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "http_status_code",
    "-http_status_code",
    "status",
    "-status",
    "duration_ms",
    "-duration_ms",
    "content_length",
    "-content_length",
}

SEARCH_FIELDS = (
    "response_body",
    "content_type",
    "api_request__reference",
    "api_request__external_reference",
    "api_request__correlation_id",
)


def get_payment_provider_api_response_queryset():
    """
    Return the base response queryset with related request data loaded.

    The response has a one-to-one relationship with its API request.
    Loading the request and its commonly accessed relations avoids
    additional queries when inspecting response records.
    """
    return PaymentProviderAPIResponse.objects.select_related(
        "api_request",
        "api_request__payment_provider",
        "api_request__api_endpoint",
    )


def _normalize_ordering(ordering=None):
    """
    Return only supported ordering fields.

    Invalid or empty ordering values fall back to the model's default
    ordering.
    """
    if ordering is None:
        return DEFAULT_ORDERING

    if isinstance(ordering, str):
        ordering = (ordering,)

    normalized = tuple(
        field
        for field in ordering
        if isinstance(field, str) and field in ALLOWED_ORDERING_FIELDS
    )

    return normalized or DEFAULT_ORDERING


def _apply_date_range(queryset, field_name, start=None, end=None):
    """Apply inclusive lower and upper datetime boundaries."""
    if start is not None:
        queryset = queryset.filter(**{f"{field_name}__gte": start})

    if end is not None:
        queryset = queryset.filter(**{f"{field_name}__lte": end})

    return queryset


def _apply_min_max_range(
    queryset,
    field_name,
    minimum=None,
    maximum=None,
):
    """Apply optional minimum and maximum numeric boundaries."""
    if minimum is not None:
        queryset = queryset.filter(**{f"{field_name}__gte": minimum})

    if maximum is not None:
        queryset = queryset.filter(**{f"{field_name}__lte": maximum})

    return queryset


def _apply_search(queryset, search):
    """Search response content and related request identifiers."""
    if not search:
        return queryset

    search = str(search).strip()

    if not search:
        return queryset

    search_query = Q()

    for field_name in SEARCH_FIELDS:
        search_query |= Q(**{f"{field_name}__icontains": search})

    return queryset.filter(search_query)


def get_payment_provider_api_responses(
    *,
    api_request_id=None,
    payment_provider_id=None,
    api_endpoint_id=None,
    status=None,
    http_status_code=None,
    http_status_codes=None,
    is_successful=None,
    content_type=None,
    content_type_contains=None,
    min_duration_ms=None,
    max_duration_ms=None,
    min_content_length=None,
    max_content_length=None,
    received_from=None,
    received_to=None,
    created_from=None,
    created_to=None,
    updated_from=None,
    updated_to=None,
    request_reference=None,
    external_reference=None,
    correlation_id=None,
    environment=None,
    search=None,
    ordering=None,
):
    """
    Return filtered payment provider API responses.

    Supported filters cover response status, HTTP status, request
    relationships, response metadata, timing, content length, related
    request identifiers, environment, and date ranges.
    """
    queryset = get_payment_provider_api_response_queryset()

    if api_request_id is not None:
        queryset = queryset.filter(api_request_id=api_request_id)

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if api_endpoint_id is not None:
        queryset = queryset.filter(
            api_request__api_endpoint_id=api_endpoint_id
        )

    if status is not None:
        if isinstance(status, (list, tuple, set)):
            queryset = queryset.filter(status__in=status)
        else:
            queryset = queryset.filter(status=status)

    if http_status_code is not None:
        queryset = queryset.filter(
            http_status_code=http_status_code
        )

    if http_status_codes is not None:
        queryset = queryset.filter(
            http_status_code__in=http_status_codes
        )

    if is_successful is not None:
        queryset = queryset.filter(is_successful=is_successful)

    if content_type is not None:
        queryset = queryset.filter(content_type=content_type)

    if content_type_contains:
        queryset = queryset.filter(
            content_type__icontains=str(content_type_contains).strip()
        )

    queryset = _apply_min_max_range(
        queryset,
        "duration_ms",
        min_duration_ms,
        max_duration_ms,
    )

    queryset = _apply_min_max_range(
        queryset,
        "content_length",
        min_content_length,
        max_content_length,
    )

    queryset = _apply_date_range(
        queryset,
        "received_at",
        received_from,
        received_to,
    )

    queryset = _apply_date_range(
        queryset,
        "created_at",
        created_from,
        created_to,
    )

    queryset = _apply_date_range(
        queryset,
        "updated_at",
        updated_from,
        updated_to,
    )

    if request_reference:
        queryset = queryset.filter(
            api_request__reference=request_reference
        )

    if external_reference:
        queryset = queryset.filter(
            api_request__external_reference=external_reference
        )

    if correlation_id:
        queryset = queryset.filter(
            api_request__correlation_id=correlation_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    queryset = _apply_search(queryset, search)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_response_by_id(response_id):
    """Return a response by its primary key, or None."""
    if response_id is None:
        return None

    return get_payment_provider_api_response_queryset().filter(
        pk=response_id
    ).first()


def get_payment_provider_api_response_by_api_request_id(api_request_id):
    """Return the response associated with an API request, or None."""
    if api_request_id is None:
        return None

    return get_payment_provider_api_response_queryset().filter(
        api_request_id=api_request_id
    ).first()


def get_payment_provider_api_response_or_raise(response_id):
    """Return a response by primary key or raise DoesNotExist."""
    return get_payment_provider_api_response_queryset().get(
        pk=response_id
    )


def get_payment_provider_api_response_for_request_or_raise(api_request_id):
    """Return the response for a request or raise DoesNotExist."""
    return get_payment_provider_api_response_queryset().get(
        api_request_id=api_request_id
    )


def get_payment_provider_api_responses_for_request(
    api_request_id,
    *,
    ordering=None,
):
    """
    Return responses associated with a request.

    The one-to-one relationship means this queryset contains at most
    one response.
    """
    if api_request_id is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        api_request_id=api_request_id,
        ordering=ordering,
    )


def get_payment_provider_api_responses_for_provider(
    payment_provider_id,
    **filters,
):
    """Return responses associated with a payment provider."""
    if payment_provider_id is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        payment_provider_id=payment_provider_id,
        **filters,
    )


def get_payment_provider_api_responses_for_endpoint(
    api_endpoint_id,
    **filters,
):
    """Return responses associated with a provider API endpoint."""
    if api_endpoint_id is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        api_endpoint_id=api_endpoint_id,
        **filters,
    )


def get_payment_provider_api_responses_by_status(
    status,
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses matching one or more processing statuses."""
    if status is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        status=status,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_received_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses whose processing status is RECEIVED."""
    return get_payment_provider_api_responses(
        status=PaymentProviderAPIResponse.Status.RECEIVED,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_empty_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses classified as EMPTY."""
    return get_payment_provider_api_responses(
        status=PaymentProviderAPIResponse.Status.EMPTY,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_invalid_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses classified as INVALID."""
    return get_payment_provider_api_responses(
        status=PaymentProviderAPIResponse.Status.INVALID,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_successful_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses explicitly classified as successful."""
    return get_payment_provider_api_responses(
        is_successful=True,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_unsuccessful_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses explicitly classified as unsuccessful."""
    return get_payment_provider_api_responses(
        is_successful=False,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_unclassified_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """
    Return responses without an HTTP status or success classification.

    Model validation requires is_successful to be null when the HTTP
    status code is unavailable.
    """
    queryset = get_payment_provider_api_response_queryset().filter(
        http_status_code__isnull=True,
        is_successful__isnull=True,
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_by_http_status(
    http_status_code,
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses matching an exact HTTP status code."""
    if http_status_code is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        http_status_code=http_status_code,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_payment_provider_api_responses_by_http_status_range(
    minimum_status,
    maximum_status,
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses whose HTTP status falls within an inclusive range."""
    queryset = get_payment_provider_api_response_queryset().filter(
        http_status_code__gte=minimum_status,
        http_status_code__lte=maximum_status,
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_successful_http_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses with successful HTTP status codes (200–299)."""
    return get_payment_provider_api_responses_by_http_status_range(
        200,
        299,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_client_error_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses with HTTP client error status codes (400–499)."""
    return get_payment_provider_api_responses_by_http_status_range(
        400,
        499,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_server_error_payment_provider_api_responses(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses with HTTP server error status codes (500–599)."""
    return get_payment_provider_api_responses_by_http_status_range(
        500,
        599,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_payment_provider_api_responses_with_http_status(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses with an available HTTP status code."""
    queryset = get_payment_provider_api_response_queryset().filter(
        http_status_code__isnull=False
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_without_http_status(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses without an available HTTP status code."""
    queryset = get_payment_provider_api_response_queryset().filter(
        http_status_code__isnull=True
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_with_payload(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses containing a parsed JSON payload."""
    queryset = get_payment_provider_api_response_queryset().filter(
        response_payload__isnull=False
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_without_payload(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses without a parsed JSON payload."""
    queryset = get_payment_provider_api_response_queryset().filter(
        response_payload__isnull=True
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_by_content_type(
    content_type,
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses matching an exact content type."""
    if content_type is None:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        content_type=content_type,
        payment_provider_id=payment_provider_id,
        environment=environment,
        ordering=ordering,
    )


def get_payment_provider_api_responses_with_content_type(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses with a non-empty content type."""
    queryset = get_payment_provider_api_response_queryset().exclude(
        content_type=""
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_without_content_type(
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses without a declared content type."""
    queryset = get_payment_provider_api_response_queryset().filter(
        content_type=""
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_api_responses_for_environment(
    environment,
    *,
    payment_provider_id=None,
    ordering=None,
):
    """Return responses for a request environment."""
    if not environment:
        return get_payment_provider_api_response_queryset().none()

    return get_payment_provider_api_responses(
        environment=environment,
        payment_provider_id=payment_provider_id,
        ordering=ordering,
    )


def get_recent_payment_provider_api_responses(
    *,
    hours=24,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """Return responses received within the preceding number of hours."""
    if hours is None or hours <= 0:
        return get_payment_provider_api_response_queryset().none()

    cutoff = timezone.now() - timezone.timedelta(hours=hours)

    queryset = get_payment_provider_api_response_queryset().filter(
        received_at__gte=cutoff
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_latest_payment_provider_api_response(
    *,
    payment_provider_id=None,
    environment=None,
):
    """Return the most recently received response, or None."""
    queryset = get_payment_provider_api_response_queryset()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by("-received_at", "-created_at").first()


def get_oldest_payment_provider_api_response(
    *,
    payment_provider_id=None,
    environment=None,
):
    """Return the earliest received response, or None."""
    queryset = get_payment_provider_api_response_queryset()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by("received_at", "created_at").first()


def get_payment_provider_api_response_count(
    *,
    api_request_id=None,
    payment_provider_id=None,
    api_endpoint_id=None,
    status=None,
    http_status_code=None,
    is_successful=None,
    environment=None,
):
    """Return the number of responses matching the supplied filters."""
    queryset = PaymentProviderAPIResponse.objects.all()

    if api_request_id is not None:
        queryset = queryset.filter(api_request_id=api_request_id)

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if api_endpoint_id is not None:
        queryset = queryset.filter(
            api_request__api_endpoint_id=api_endpoint_id
        )

    if status is not None:
        if isinstance(status, (list, tuple, set)):
            queryset = queryset.filter(status__in=status)
        else:
            queryset = queryset.filter(status=status)

    if http_status_code is not None:
        queryset = queryset.filter(
            http_status_code=http_status_code
        )

    if is_successful is not None:
        queryset = queryset.filter(is_successful=is_successful)

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.count()


def get_payment_provider_api_response_count_by_status(
    *,
    payment_provider_id=None,
    environment=None,
):
    """Return response counts grouped by each defined response status."""
    queryset = PaymentProviderAPIResponse.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return {
        status: queryset.filter(status=status).count()
        for status, _label in PaymentProviderAPIResponse.Status.choices
    }


def get_successful_payment_provider_api_response_count(
    *,
    payment_provider_id=None,
    environment=None,
):
    """Return the count of explicitly successful responses."""
    return get_payment_provider_api_response_count(
        payment_provider_id=payment_provider_id,
        is_successful=True,
        environment=environment,
    )


def get_unsuccessful_payment_provider_api_response_count(
    *,
    payment_provider_id=None,
    environment=None,
):
    """Return the count of explicitly unsuccessful responses."""
    return get_payment_provider_api_response_count(
        payment_provider_id=payment_provider_id,
        is_successful=False,
        environment=environment,
    )


def get_payment_provider_api_responses_for_request_references(
    references,
    *,
    payment_provider_id=None,
    environment=None,
    ordering=None,
):
    """
    Return responses associated with a collection of request references.

    Empty collections return an empty queryset.
    """
    if not references:
        return get_payment_provider_api_response_queryset().none()

    queryset = get_payment_provider_api_response_queryset().filter(
        api_request__reference__in=references
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            api_request__payment_provider_id=payment_provider_id
        )

    if environment:
        queryset = queryset.filter(
            api_request__environment=str(environment).strip().upper()
        )

    return queryset.order_by(*_normalize_ordering(ordering))