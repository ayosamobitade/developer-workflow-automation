from __future__ import annotations

from typing import Any

from django.db.models import Q, QuerySet

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)


def get_payment_link_provider_queryset() -> QuerySet[PaymentLinkProvider]:
    """
    Return the base provider queryset.

    Provider records have no foreign-key relationships requiring eager loading.
    """
    return PaymentLinkProvider.objects.all()


def get_payment_link_provider_by_id(
    provider_id: Any,
) -> PaymentLinkProvider | None:
    """Return a provider by primary key, or None if it does not exist."""
    if provider_id is None:
        return None

    return get_payment_link_provider_queryset().filter(pk=provider_id).first()


def get_payment_link_provider_by_id_or_raise(
    provider_id: Any,
) -> PaymentLinkProvider:
    """Return a provider by primary key or raise DoesNotExist."""
    return get_payment_link_provider_queryset().get(pk=provider_id)


def get_payment_link_provider_by_code(
    code: str,
) -> PaymentLinkProvider | None:
    """Return a provider by its unique code, or None if it does not exist."""
    if not code:
        return None

    return get_payment_link_provider_queryset().filter(code=code).first()


def get_payment_link_providers(
    *,
    search: str | None = None,
    provider_type: str | None = None,
    status: str | None = None,
    environment: str | None = None,
    is_featured: bool | None = None,
    is_test_mode_supported: bool | None = None,
    is_live_mode_supported: bool | None = None,
    supports_sandbox: bool | None = None,
    supports_production: bool | None = None,
    currency: str | None = None,
    country: str | None = None,
    payment_method: str | None = None,
    capability: str | None = None,
    ordering: str | None = None,
) -> QuerySet[PaymentLinkProvider]:
    """
    Return providers matching the supplied filters.

    JSON-backed filters use exact JSON containment where supported by the
    configured database. Capability filtering checks for a true JSON value.
    """
    queryset = get_payment_link_provider_queryset()

    if provider_type:
        queryset = queryset.filter(provider_type=provider_type)

    if status:
        queryset = queryset.filter(status=status)

    if environment:
        queryset = queryset.filter(environment=environment)

    if is_featured is not None:
        queryset = queryset.filter(is_featured=is_featured)

    if is_test_mode_supported is not None:
        queryset = queryset.filter(
            is_test_mode_supported=is_test_mode_supported,
        )

    if is_live_mode_supported is not None:
        queryset = queryset.filter(
            is_live_mode_supported=is_live_mode_supported,
        )

    if supports_sandbox is True:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkProvider.Environment.SANDBOX,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_test_mode_supported=True,
        )
    elif supports_sandbox is False:
        queryset = queryset.exclude(
            environment__in=[
                PaymentLinkProvider.Environment.SANDBOX,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_test_mode_supported=True,
        )

    if supports_production is True:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkProvider.Environment.PRODUCTION,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_live_mode_supported=True,
        )
    elif supports_production is False:
        queryset = queryset.exclude(
            environment__in=[
                PaymentLinkProvider.Environment.PRODUCTION,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_live_mode_supported=True,
        )

    if currency:
        queryset = queryset.filter(
            supported_currencies__contains=[currency.upper()],
        )

    if country:
        queryset = queryset.filter(
            supported_countries__contains=[country.upper()],
        )

    if payment_method:
        queryset = queryset.filter(
            supported_payment_methods__contains=[payment_method],
        )

    if capability:
        queryset = queryset.filter(
            capabilities__contains={capability: True},
        )

    if search:
        search_term = search.strip()
        if search_term:
            queryset = queryset.filter(
                Q(code__icontains=search_term)
                | Q(name__icontains=search_term)
                | Q(display_name__icontains=search_term)
                | Q(description__icontains=search_term)
            )

    ordering_fields = {
        "priority",
        "-priority",
        "name",
        "-name",
        "code",
        "-code",
        "created_at",
        "-created_at",
        "updated_at",
        "-updated_at",
        "provider_type",
        "status",
    }

    if ordering in ordering_fields:
        queryset = queryset.order_by(ordering)
    else:
        queryset = queryset.order_by("priority", "name")

    return queryset


def get_active_payment_link_providers(
    *,
    provider_type: str | None = None,
    environment: str | None = None,
    currency: str | None = None,
    country: str | None = None,
    payment_method: str | None = None,
    capability: str | None = None,
) -> QuerySet[PaymentLinkProvider]:
    """Return active providers, optionally filtered by supported features."""
    return get_payment_link_providers(
        status=PaymentLinkProvider.Status.ACTIVE,
        provider_type=provider_type,
        environment=environment,
        currency=currency,
        country=country,
        payment_method=payment_method,
        capability=capability,
    )


def get_available_payment_link_providers(
    *,
    environment: str | None = None,
    currency: str | None = None,
    country: str | None = None,
    payment_method: str | None = None,
    capability: str | None = None,
) -> QuerySet[PaymentLinkProvider]:
    """
    Return active providers available for the requested transaction context.

    When environment is omitted, providers supporting either sandbox or
    production are included.
    """
    queryset = get_payment_link_providers(
        status=PaymentLinkProvider.Status.ACTIVE,
        currency=currency,
        country=country,
        payment_method=payment_method,
        capability=capability,
    )

    if environment == PaymentLinkProvider.Environment.SANDBOX:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkProvider.Environment.SANDBOX,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_test_mode_supported=True,
        )
    elif environment == PaymentLinkProvider.Environment.PRODUCTION:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkProvider.Environment.PRODUCTION,
                PaymentLinkProvider.Environment.BOTH,
            ],
            is_live_mode_supported=True,
        )
    elif environment == PaymentLinkProvider.Environment.BOTH:
        queryset = queryset.filter(
            environment=PaymentLinkProvider.Environment.BOTH,
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )
    elif environment is not None:
        return queryset.none()
    else:
        queryset = queryset.filter(
            Q(
                environment__in=[
                    PaymentLinkProvider.Environment.SANDBOX,
                    PaymentLinkProvider.Environment.BOTH,
                ],
                is_test_mode_supported=True,
            )
            | Q(
                environment__in=[
                    PaymentLinkProvider.Environment.PRODUCTION,
                    PaymentLinkProvider.Environment.BOTH,
                ],
                is_live_mode_supported=True,
            )
        )

    return queryset


def get_featured_payment_link_providers(
    *,
    active_only: bool = True,
    provider_type: str | None = None,
) -> QuerySet[PaymentLinkProvider]:
    """Return featured providers, optionally restricted to active providers."""
    filters: dict[str, Any] = {
        "is_featured": True,
        "provider_type": provider_type,
    }

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_by_type(
    provider_type: str,
    *,
    active_only: bool = False,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers belonging to a provider category."""
    filters: dict[str, Any] = {"provider_type": provider_type}

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_by_status(
    status: str,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers matching a specific operational status."""
    return get_payment_link_providers(status=status)


def get_payment_link_providers_supporting_currency(
    currency: str,
    *,
    active_only: bool = True,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers supporting a currency code."""
    filters: dict[str, Any] = {"currency": currency}

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_supporting_country(
    country_code: str,
    *,
    active_only: bool = True,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers supporting a country code."""
    filters: dict[str, Any] = {"country": country_code}

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_supporting_payment_method(
    method_code: str,
    *,
    active_only: bool = True,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers supporting a specific payment method code."""
    filters: dict[str, Any] = {"payment_method": method_code}

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_supporting_capability(
    capability: str,
    *,
    active_only: bool = True,
) -> QuerySet[PaymentLinkProvider]:
    """Return providers with a named capability enabled."""
    filters: dict[str, Any] = {"capability": capability}

    if active_only:
        filters["status"] = PaymentLinkProvider.Status.ACTIVE

    return get_payment_link_providers(**filters)


def get_payment_link_providers_requiring_test_mode() -> QuerySet[PaymentLinkProvider]:
    """Return providers that support sandbox transactions."""
    return get_payment_link_providers(supports_sandbox=True)


def get_payment_link_providers_supporting_live_mode() -> QuerySet[PaymentLinkProvider]:
    """Return providers that support production transactions."""
    return get_payment_link_providers(supports_production=True)


def get_payment_link_provider_count(
    *,
    provider_type: str | None = None,
    status: str | None = None,
    is_featured: bool | None = None,
) -> int:
    """Count providers matching the supplied filters."""
    queryset = get_payment_link_provider_queryset()

    if provider_type:
        queryset = queryset.filter(provider_type=provider_type)

    if status:
        queryset = queryset.filter(status=status)

    if is_featured is not None:
        queryset = queryset.filter(is_featured=is_featured)

    return queryset.count()


def payment_link_provider_exists(
    *,
    code: str | None = None,
    provider_id: Any = None,
    exclude_id: Any = None,
) -> bool:
    """Check whether a provider exists by code or primary key."""
    queryset = get_payment_link_provider_queryset()

    if code:
        queryset = queryset.filter(code=code)

    if provider_id is not None:
        queryset = queryset.filter(pk=provider_id)

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    if not code and provider_id is None:
        return False

    return queryset.exists()


def get_payment_link_provider_choices(
    *,
    active_only: bool = True,
    provider_type: str | None = None,
) -> list[dict[str, Any]]:
    """
    Return safe provider presentation data for selection controls.

    Configuration schemas, metadata, and integration secrets are deliberately
    excluded from the returned values.
    """
    queryset = get_payment_link_provider_queryset()

    if active_only:
        queryset = queryset.filter(status=PaymentLinkProvider.Status.ACTIVE)

    if provider_type:
        queryset = queryset.filter(provider_type=provider_type)

    return list(
        queryset.order_by("priority", "name").values(
            "id",
            "code",
            "name",
            "display_name",
            "provider_type",
            "status",
            "environment",
            "is_featured",
            "is_test_mode_supported",
            "is_live_mode_supported",
            "priority",
        )
    )