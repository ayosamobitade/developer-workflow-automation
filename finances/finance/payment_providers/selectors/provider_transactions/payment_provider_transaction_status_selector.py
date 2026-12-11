from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)


def get_payment_provider_transaction_statuses() -> QuerySet:
    """
    Return all payment provider transaction statuses.

    The model's default ordering by display order and name is preserved.
    """
    return PaymentProviderTransactionStatus.objects.select_related(
        "provider",
    )


def get_payment_provider_transaction_status_by_id(
    status_id,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by its primary key."""
    return (
        get_payment_provider_transaction_statuses()
        .filter(pk=status_id)
        .first()
    )


def get_payment_provider_transaction_status_by_code(
    code: str,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by its unique code."""
    if not code:
        return None

    return (
        get_payment_provider_transaction_statuses()
        .filter(code__iexact=code.strip())
        .first()
    )


def get_payment_provider_transaction_status_by_name(
    name: str,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by its name."""
    if not name:
        return None

    return (
        get_payment_provider_transaction_statuses()
        .filter(name__iexact=name.strip())
        .first()
    )


def get_payment_provider_transaction_statuses_by_provider(
    provider,
    *,
    include_platform_wide: bool = False,
) -> QuerySet:
    """
    Return statuses belonging to a provider.

    When include_platform_wide is true, platform-wide statuses are included
    alongside statuses configured specifically for the provider.
    """
    queryset = get_payment_provider_transaction_statuses()

    if provider is None:
        return queryset.filter(provider__isnull=True)

    if include_platform_wide:
        return queryset.filter(
            Q(provider=provider) | Q(provider__isnull=True)
        )

    return queryset.filter(provider=provider)


def get_active_payment_provider_transaction_statuses(
    *,
    provider=None,
    category: str | None = None,
    include_platform_wide: bool = True,
) -> QuerySet:
    """
    Return active statuses, optionally scoped to a provider and category.

    Provider-wide results include platform-wide statuses by default.
    """
    queryset = get_payment_provider_transaction_statuses().filter(
        is_active=True,
    )

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    if category:
        queryset = queryset.filter(category=category)

    return queryset


def get_payment_provider_transaction_statuses_by_category(
    category: str,
    *,
    provider=None,
    active_only: bool = False,
    include_platform_wide: bool = True,
) -> QuerySet:
    """Return statuses matching a lifecycle category."""
    if not category:
        return PaymentProviderTransactionStatus.objects.none()

    queryset = get_payment_provider_transaction_statuses().filter(
        category=category,
    )

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    if active_only:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_initial_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """Return statuses eligible for initializing transactions."""
    queryset = get_payment_provider_transaction_statuses().filter(
        is_initial=True,
    )

    if active_only:
        queryset = queryset.filter(is_active=True)

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    return queryset


def get_terminal_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """Return terminal transaction statuses."""
    queryset = get_payment_provider_transaction_statuses().filter(
        is_terminal=True,
    )

    if active_only:
        queryset = queryset.filter(is_active=True)

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    return queryset


def get_successful_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """Return statuses explicitly marked as successful."""
    queryset = get_payment_provider_transaction_statuses().filter(
        is_success=True,
    )

    if active_only:
        queryset = queryset.filter(is_active=True)

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    return queryset


def get_failed_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """Return statuses explicitly marked as failures."""
    queryset = get_payment_provider_transaction_statuses().filter(
        is_failure=True,
    )

    if active_only:
        queryset = queryset.filter(is_active=True)

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)
    elif not include_platform_wide:
        queryset = queryset.filter(provider__isnull=True)

    return queryset


def filter_payment_provider_transaction_statuses(
    queryset: QuerySet | None = None,
    *,
    search: str | None = None,
    provider=None,
    category: str | None = None,
    is_active: bool | None = None,
    is_initial: bool | None = None,
    is_success: bool | None = None,
    is_failure: bool | None = None,
    is_terminal: bool | None = None,
    include_platform_wide: bool = True,
) -> QuerySet:
    """
    Apply reusable filters to transaction status querysets.

    Search matches status code, name, and description.
    """
    if queryset is None:
        queryset = get_payment_provider_transaction_statuses()

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(description__icontains=search)
            )

    if provider is not None:
        if include_platform_wide:
            queryset = queryset.filter(
                Q(provider=provider) | Q(provider__isnull=True)
            )
        else:
            queryset = queryset.filter(provider=provider)

    if category:
        queryset = queryset.filter(category=category)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_initial is not None:
        queryset = queryset.filter(is_initial=is_initial)

    if is_success is not None:
        queryset = queryset.filter(is_success=is_success)

    if is_failure is not None:
        queryset = queryset.filter(is_failure=is_failure)

    if is_terminal is not None:
        queryset = queryset.filter(is_terminal=is_terminal)

    return queryset


def get_payment_provider_transaction_statuses_for_update() -> QuerySet:
    """
    Return transaction statuses configured for row-level locking.

    The returned queryset can be further filtered before evaluation.
    """
    return PaymentProviderTransactionStatus.objects.select_for_update().select_related(
        "provider",
    )


def get_payment_provider_transaction_status_for_update(
    *,
    status_id=None,
    code: str | None = None,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve and lock a status by primary key or unique code."""
    queryset = get_payment_provider_transaction_statuses_for_update()

    if status_id is not None:
        return queryset.filter(pk=status_id).first()

    if code:
        return queryset.filter(code__iexact=code.strip()).first()

    return None