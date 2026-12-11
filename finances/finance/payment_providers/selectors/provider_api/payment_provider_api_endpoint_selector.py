from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_api.payment_provider_api_endpoint import (
    PaymentProviderAPIEndpoint,
)


def get_payment_provider_api_endpoint_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider API endpoints.

    The owning provider is selected eagerly because endpoint listings and
    endpoint representations commonly require provider details.
    """
    return PaymentProviderAPIEndpoint.objects.select_related(
        "payment_provider",
    )


def get_payment_provider_api_endpoints(
    *,
    payment_provider_id: UUID | str | None = None,
    environment: str | None = None,
    http_method: str | None = None,
    is_active: bool | None = None,
    api_version: str | None = None,
    search: str | None = None,
    ordering: tuple[str, ...] | list[str] | None = None,
) -> QuerySet:
    """
    Retrieve payment provider API endpoints with optional filters.

    Supported filters:
    - payment_provider_id: Restrict results to one payment provider.
    - environment: Restrict results to TEST or LIVE endpoints.
    - http_method: Restrict results to a specific HTTP method.
    - is_active: Restrict results by activation status.
    - api_version: Restrict results to a specific API version.
    - search: Search endpoint code, name, description, URL, and API version.
    - ordering: Apply an explicit ordering to the resulting queryset.
    """
    queryset = get_payment_provider_api_endpoint_queryset()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id,
        )

    if environment:
        queryset = queryset.filter(
            environment=environment.strip().upper(),
        )

    if http_method:
        queryset = queryset.filter(
            http_method=http_method.strip().upper(),
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if api_version:
        queryset = queryset.filter(
            api_version__iexact=api_version.strip(),
        )

    if search:
        search = search.strip()

        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(endpoint_url__icontains=search)
                | Q(api_version__icontains=search)
                | Q(payment_provider__name__icontains=search)
                | Q(payment_provider__code__icontains=search)
            )

    if ordering:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_provider_api_endpoint_by_id(
    endpoint_id: UUID | str,
) -> PaymentProviderAPIEndpoint | None:
    """
    Retrieve a payment provider API endpoint by its primary key.
    """
    return (
        get_payment_provider_api_endpoint_queryset()
        .filter(id=endpoint_id)
        .first()
    )


def get_payment_provider_api_endpoint_by_code(
    *,
    payment_provider_id: UUID | str,
    environment: str,
    code: str,
) -> PaymentProviderAPIEndpoint | None:
    """
    Retrieve an endpoint by its provider, environment, and machine-readable
    code.
    """
    return (
        get_payment_provider_api_endpoint_queryset()
        .filter(
            payment_provider_id=payment_provider_id,
            environment=environment.strip().upper(),
            code=code.strip().lower(),
        )
        .first()
    )


def get_active_payment_provider_api_endpoints(
    *,
    payment_provider_id: UUID | str | None = None,
    environment: str | None = None,
    http_method: str | None = None,
) -> QuerySet:
    """
    Retrieve active endpoints, optionally scoped to a provider, environment,
    or HTTP method.
    """
    return get_payment_provider_api_endpoints(
        payment_provider_id=payment_provider_id,
        environment=environment,
        http_method=http_method,
        is_active=True,
    )


def get_payment_provider_api_endpoint_for_environment(
    *,
    payment_provider_id: UUID | str,
    environment: str,
    code: str,
) -> PaymentProviderAPIEndpoint | None:
    """
    Retrieve an active endpoint for a specific provider environment.

    Inactive endpoints are excluded because this selector is intended for
    operational endpoint resolution.
    """
    return (
        get_payment_provider_api_endpoint_queryset()
        .filter(
            payment_provider_id=payment_provider_id,
            environment=environment.strip().upper(),
            code=code.strip().lower(),
            is_active=True,
        )
        .first()
    )


def get_payment_provider_api_endpoint_count(
    *,
    payment_provider_id: UUID | str | None = None,
    environment: str | None = None,
    is_active: bool | None = None,
) -> int:
    """
    Return the number of endpoints matching the supplied filters.
    """
    queryset = PaymentProviderAPIEndpoint.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id,
        )

    if environment:
        queryset = queryset.filter(
            environment=environment.strip().upper(),
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.count()