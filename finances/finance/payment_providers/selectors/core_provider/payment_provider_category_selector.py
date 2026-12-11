Pythonfrom django.db.models import Count, Q, QuerySet

from core.finance.payment_providers.models.core_provider.payment_provider_category import (
    PaymentProviderCategory,
)


def get_payment_provider_category_queryset(
    *,
    include_providers=False,
    include_provider_counts=False,
):
    """
    Return the base payment provider category queryset.

    Related providers and their provider types are loaded only when requested.
    Provider counts are annotated to avoid repeated relationship queries.
    """
    queryset = PaymentProviderCategory.objects.all()

    if include_providers:
        queryset = queryset.prefetch_related("providers")

    if include_provider_counts:
        queryset = queryset.annotate(
            annotated_provider_count=Count("providers", distinct=True),
            annotated_active_provider_count=Count(
                "providers",
                filter=Q(
                    providers__is_active=True,
                    providers__is_enabled=True,
                ),
                distinct=True,
            ),
        )

    return queryset


def get_all_payment_provider_categories(
    *,
    include_inactive=False,
    include_providers=False,
    include_provider_counts=False,
):
    """Return all categories, optionally including inactive categories."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
        include_provider_counts=include_provider_counts,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_category_by_id(
    category_id,
    *,
    include_providers=False,
):
    """Retrieve a category by its primary key."""
    return get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(pk=category_id).first()


def get_payment_provider_category_by_code(
    code,
    *,
    include_inactive=False,
    include_providers=False,
):
    """Retrieve a category using its normalized code."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(code__iexact=code.strip())

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.first()


def get_payment_provider_category_by_name(
    name,
    *,
    include_inactive=False,
    include_providers=False,
):
    """Retrieve a category by its case-insensitive name."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(name__iexact=name.strip())

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.first()


def get_active_payment_provider_categories(
    *,
    include_providers=False,
    include_provider_counts=False,
):
    """Return active categories ordered by display priority."""
    return get_payment_provider_category_queryset(
        include_providers=include_providers,
        include_provider_counts=include_provider_counts,
    ).filter(is_active=True)


def get_inactive_payment_provider_categories(
    *,
    include_providers=False,
):
    """Return inactive categories."""
    return get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(is_active=False)


def get_system_payment_provider_categories(
    *,
    include_inactive=False,
    include_providers=False,
):
    """Return platform-managed categories."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(is_system=True)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_custom_payment_provider_categories(
    *,
    include_inactive=False,
    include_providers=False,
):
    """Return categories that are not platform-managed."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
    ).filter(is_system=False)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def search_payment_provider_categories(
    search_term,
    *,
    include_inactive=False,
    include_providers=False,
    is_system=None,
):
    """
    Search categories by code, name, and description.

    Search is case-insensitive and matches partial values.
    """
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    search_term = (search_term or "").strip()

    if search_term:
        queryset = queryset.filter(
            Q(code__icontains=search_term)
            | Q(name__icontains=search_term)
            | Q(description__icontains=search_term)
        )

    return queryset


def get_payment_provider_categories_for_provider(
    provider,
    *,
    include_inactive=False,
):
    """Return categories assigned to a specific provider."""
    queryset = get_payment_provider_category_queryset().filter(
        providers=provider,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def get_payment_provider_categories_with_providers(
    *,
    include_inactive=False,
    include_provider_counts=False,
):
    """Return categories that have at least one assigned provider."""
    queryset = get_payment_provider_category_queryset(
        include_providers=True,
        include_provider_counts=include_provider_counts,
    ).filter(providers__isnull=False)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def get_payment_provider_categories_without_providers(
    *,
    include_inactive=False,
):
    """Return categories that have no assigned providers."""
    queryset = get_payment_provider_category_queryset().filter(
        providers__isnull=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_categories_with_active_providers(
    *,
    include_inactive=False,
    include_providers=False,
    include_provider_counts=False,
):
    """Return categories with at least one active and enabled provider."""
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
        include_provider_counts=include_provider_counts,
    ).filter(
        providers__is_active=True,
        providers__is_enabled=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def get_payment_provider_categories_without_active_providers(
    *,
    include_inactive=False,
):
    """Return categories without an active and enabled provider."""
    queryset = get_payment_provider_category_queryset().exclude(
        providers__is_active=True,
        providers__is_enabled=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def filter_payment_provider_categories(
    *,
    code=None,
    name=None,
    search=None,
    is_active=None,
    is_system=None,
    provider=None,
    has_providers=None,
    has_active_providers=None,
    include_providers=False,
    include_provider_counts=False,
):
    """
    Apply reusable filters to payment provider categories.

    Filters are combined, allowing callers to construct category queries
    without duplicating queryset logic.
    """
    queryset = get_payment_provider_category_queryset(
        include_providers=include_providers,
        include_provider_counts=include_provider_counts,
    )

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        queryset = queryset.filter(name__icontains=name.strip())

    if search:
        search = search.strip()
        queryset = queryset.filter(
            Q(code__icontains=search)
            | Q(name__icontains=search)
            | Q(description__icontains=search)
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if provider is not None:
        queryset = queryset.filter(providers=provider)

    if has_providers is True:
        queryset = queryset.filter(providers__isnull=False)
    elif has_providers is False:
        queryset = queryset.filter(providers__isnull=True)

    if has_active_providers is True:
        queryset = queryset.filter(
            providers__is_active=True,
            providers__is_enabled=True,
        )
    elif has_active_providers is False:
        queryset = queryset.exclude(
            providers__is_active=True,
            providers__is_enabled=True,
        )

    return queryset.distinct()


def get_payment_provider_category_count(
    *,
    include_inactive=False,
    is_system=None,
):
    """Return the number of categories matching the supplied filters."""
    queryset = PaymentProviderCategory.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    return queryset.count()


def get_payment_provider_category_provider_count(category):
    """Return the number of providers assigned to a category."""
    return category.providers.count()


def get_active_payment_provider_category_provider_count(category):
    """Return the number of active and enabled providers in a category."""
    return category.providers.filter(
        is_active=True,
        is_enabled=True,
    ).count()


def payment_provider_category_exists(
    *,
    category_id=None,
    code=None,
    name=None,
):
    """Check whether a category exists by ID, code, or name."""
    queryset = PaymentProviderCategory.objects.all()

    if category_id is not None:
        queryset = queryset.filter(pk=category_id)

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        queryset = queryset.filter(name__iexact=name.strip())

    if category_id is None and code is None and name is None:
        return False

    return queryset.exists()


def payment_provider_category_has_providers(category):
    """Check whether a category has any assigned providers."""
    return category.providers.exists()


def payment_provider_category_has_active_providers(category):
    """Check whether a category has active and enabled providers."""
    return category.providers.filter(
        is_active=True,
        is_enabled=True,
    ).exists()


def get_payment_provider_category_codes(*, include_inactive=False):
    """Return category codes as a distinct queryset."""
    queryset = PaymentProviderCategory.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by().values_list("code", flat=True)


def get_payment_provider_category_names(*, include_inactive=False):
    """Return category names as a distinct queryset."""
    queryset = PaymentProviderCategory.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by().values_list("name", flat=True)


def get_payment_provider_category_queryset_for_export(
    *,
    include_inactive=False,
):
    """Return categories with provider counts for export/reporting."""
    queryset = get_payment_provider_category_queryset(
        include_provider_counts=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by("display_order", "name")