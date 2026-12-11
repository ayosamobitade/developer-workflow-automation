from django.db.models import QuerySet

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)


def get_payment_method_provider_queryset(
    *,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Return the base payment method provider queryset.

    Related payment method types are prefetched only when requested,
    avoiding unnecessary queries for callers that do not need them.
    """
    queryset = PaymentMethodProvider.objects.all()

    if include_supported_payment_method_types:
        queryset = queryset.prefetch_related(
            "supported_payment_method_types"
        )

    return queryset


def get_payment_method_provider_by_id(
    provider_id,
    *,
    include_supported_payment_method_types: bool = False,
):
    """
    Retrieve a payment method provider by its primary key.

    Returns None when no matching provider exists.
    """
    return get_payment_method_provider_queryset(
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        )
    ).filter(pk=provider_id).first()


def get_payment_method_provider_by_code(
    code: str,
    *,
    include_supported_payment_method_types: bool = False,
):
    """
    Retrieve a payment method provider by its unique code.

    Returns None when no matching provider exists.
    """
    return get_payment_method_provider_queryset(
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        )
    ).filter(code=code).first()


def get_payment_method_provider_by_slug(
    slug: str,
    *,
    include_supported_payment_method_types: bool = False,
):
    """
    Retrieve a payment method provider by its unique slug.

    Returns None when no matching provider exists.
    """
    return get_payment_method_provider_queryset(
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        )
    ).filter(slug=slug).first()


def get_payment_method_providers(
    *,
    category: str = None,
    status: str = None,
    is_active: bool = None,
    is_verified: bool = None,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve payment method providers with optional field filters.

    Results follow the model's default ordering.
    """
    queryset = get_payment_method_provider_queryset(
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        )
    )

    if category is not None:
        queryset = queryset.filter(category=category)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    return queryset


def get_active_payment_method_providers(
    *,
    category: str = None,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve providers enabled through their is_active flag.

    This does not imply that the provider is verified or has ACTIVE
    status; use get_available_payment_method_providers for that.
    """
    queryset = get_payment_method_providers(
        is_active=True,
        category=category,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )

    return queryset


def get_verified_payment_method_providers(
    *,
    category: str = None,
    status: str = None,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve verified payment method providers.
    """
    return get_payment_method_providers(
        category=category,
        status=status,
        is_verified=True,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )


def get_available_payment_method_providers(
    *,
    category: str = None,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve providers that satisfy all availability requirements:
    active flag, ACTIVE status, and verified flag.
    """
    return get_payment_method_providers(
        category=category,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_active=True,
        is_verified=True,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )


def get_payment_method_providers_by_category(
    category: str,
    *,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve providers belonging to a specific category.
    """
    return get_payment_method_providers(
        category=category,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )


def get_payment_method_providers_by_status(
    status: str,
    *,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Retrieve providers having a specific status.
    """
    return get_payment_method_providers(
        status=status,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )


def get_payment_method_providers_supporting_payment_method_type(
    payment_method_type_id,
    *,
    available_only: bool = False,
) -> QuerySet:
    """
    Retrieve providers associated with a payment method type.

    When available_only is True, only providers satisfying all
    availability requirements are returned.
    """
    queryset = PaymentMethodProvider.objects.filter(
        supported_payment_method_types__pk=payment_method_type_id,
        supported_payment_method_types__is_active=True,
    )

    if available_only:
        queryset = queryset.filter(
            status=PaymentMethodProvider.Status.ACTIVE,
            is_active=True,
            is_verified=True,
        )

    return queryset.distinct()


def get_payment_method_providers_by_country(
    country_code: str,
    *,
    available_only: bool = False,
) -> QuerySet:
    """
    Retrieve providers configured to support a country.

    Providers with an empty supported_countries list are unrestricted
    and are included. Country matching is case-insensitive.

    JSON values are evaluated in Python to keep matching behavior
    consistent across database backends.
    """
    if not country_code:
        return PaymentMethodProvider.objects.none()

    queryset = PaymentMethodProvider.objects.all()

    if available_only:
        queryset = queryset.filter(
            status=PaymentMethodProvider.Status.ACTIVE,
            is_active=True,
            is_verified=True,
        )

    normalized_code = country_code.upper()

    matching_ids = [
        provider.pk
        for provider in queryset.only(
            "id",
            "supported_countries",
        ).iterator()
        if (
            not provider.supported_countries
            or normalized_code
            in {
                country.upper()
                for country in provider.supported_countries
                if isinstance(country, str)
            }
        )
    ]

    return queryset.filter(pk__in=matching_ids)


def get_payment_method_providers_by_currency(
    currency_code: str,
    *,
    available_only: bool = False,
) -> QuerySet:
    """
    Retrieve providers configured to support a currency.

    Providers with an empty supported_currencies list are unrestricted
    and are included. Currency matching is case-insensitive.

    JSON values are evaluated in Python to keep matching behavior
    consistent across database backends.
    """
    if not currency_code:
        return PaymentMethodProvider.objects.none()

    queryset = PaymentMethodProvider.objects.all()

    if available_only:
        queryset = queryset.filter(
            status=PaymentMethodProvider.Status.ACTIVE,
            is_active=True,
            is_verified=True,
        )

    normalized_code = currency_code.upper()

    matching_ids = [
        provider.pk
        for provider in queryset.only(
            "id",
            "supported_currencies",
        ).iterator()
        if (
            not provider.supported_currencies
            or normalized_code
            in {
                currency.upper()
                for currency in provider.supported_currencies
                if isinstance(currency, str)
            }
        )
    ]

    return queryset.filter(pk__in=matching_ids)


def search_payment_method_providers(
    search_term: str,
    *,
    category: str = None,
    status: str = None,
    is_active: bool = None,
    is_verified: bool = None,
    include_supported_payment_method_types: bool = False,
) -> QuerySet:
    """
    Search providers by name, display name, code, slug, or description.

    Optional filters can be combined with the search term.
    """
    queryset = get_payment_method_providers(
        category=category,
        status=status,
        is_active=is_active,
        is_verified=is_verified,
        include_supported_payment_method_types=(
            include_supported_payment_method_types
        ),
    )

    if not search_term:
        return queryset.none()

    from django.db.models import Q

    return queryset.filter(
        Q(name__icontains=search_term)
        | Q(display_name__icontains=search_term)
        | Q(code__icontains=search_term)
        | Q(slug__icontains=search_term)
        | Q(description__icontains=search_term)
    ).distinct()


def get_payment_method_provider_count(
    *,
    category: str = None,
    status: str = None,
    is_active: bool = None,
    is_verified: bool = None,
) -> int:
    """
    Return the number of providers matching the supplied filters.
    """
    return get_payment_method_providers(
        category=category,
        status=status,
        is_active=is_active,
        is_verified=is_verified,
    ).count()


def payment_method_provider_exists(
    *,
    provider_id=None,
    code: str = None,
    slug: str = None,
) -> bool:
    """
    Check whether a provider exists using its ID, code, or slug.

    At least one lookup value must be supplied. When multiple values
    are supplied, all supplied conditions must match the same record.
    """
    filters = {}

    if provider_id is not None:
        filters["pk"] = provider_id

    if code is not None:
        filters["code"] = code

    if slug is not None:
        filters["slug"] = slug

    if not filters:
        return False

    return PaymentMethodProvider.objects.filter(**filters).exists()