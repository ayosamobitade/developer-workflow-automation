from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)


def get_payment_provider_status_queryset():
    """
    Return the base payment provider status queryset.

    The model has no foreign-key or many-to-many relationships, so no related
    object loading is required.
    """
    return PaymentProviderStatus.objects.all()


def get_all_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return all statuses, optionally including inactive statuses."""
    queryset = get_payment_provider_status_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_status_by_id(status_id):
    """Retrieve a status by its primary key."""
    return get_payment_provider_status_queryset().filter(
        pk=status_id,
    ).first()


def get_payment_provider_status_by_code(
    code,
    *,
    include_inactive=False,
):
    """Retrieve a status using its normalized, case-insensitive code."""
    if not code:
        return None

    queryset = get_payment_provider_status_queryset().filter(
        code__iexact=code.strip(),
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.first()


def get_payment_provider_status_by_name(
    name,
    *,
    include_inactive=False,
):
    """Retrieve a status by its case-insensitive name."""
    if not name:
        return None

    queryset = get_payment_provider_status_queryset().filter(
        name__iexact=name.strip(),
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.first()


def get_payment_provider_status_by_value(
    status_value,
    *,
    include_inactive=False,
):
    """Retrieve a status by its standardized status choice value."""
    if not status_value:
        return None

    queryset = get_payment_provider_status_queryset().filter(
        status=status_value,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.first()


def get_active_payment_provider_statuses():
    """Return active statuses ordered by display priority."""
    return get_payment_provider_status_queryset().filter(
        is_active=True,
    )


def get_inactive_payment_provider_statuses():
    """Return inactive statuses."""
    return get_payment_provider_status_queryset().filter(
        is_active=False,
    )


def get_system_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return platform-managed statuses."""
    queryset = get_payment_provider_status_queryset().filter(
        is_system=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_custom_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return statuses that are not platform-managed."""
    queryset = get_payment_provider_status_queryset().filter(
        is_system=False,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_available_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return statuses that represent operationally available providers."""
    queryset = get_payment_provider_status_queryset().filter(
        is_available=True,
        is_terminal=False,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_unavailable_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return statuses that do not represent operational availability."""
    queryset = get_payment_provider_status_queryset().filter(
        is_available=False,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_terminal_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return terminal provider lifecycle statuses."""
    queryset = get_payment_provider_status_queryset().filter(
        is_terminal=True,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_non_terminal_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return statuses that do not represent terminal lifecycle states."""
    queryset = get_payment_provider_status_queryset().filter(
        is_terminal=False,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def search_payment_provider_statuses(
    search_term,
    *,
    include_inactive=False,
    is_system=None,
    is_available=None,
    is_terminal=None,
):
    """
    Search statuses by code, name, description, and standardized value.

    Search is case-insensitive and matches partial values. Optional flags
    narrow the results without requiring callers to construct query filters.
    """
    queryset = get_payment_provider_status_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if is_available is not None:
        queryset = queryset.filter(is_available=is_available)

    if is_terminal is not None:
        queryset = queryset.filter(is_terminal=is_terminal)

    search_term = (search_term or "").strip()

    if search_term:
        queryset = queryset.filter(
            Q(code__icontains=search_term)
            | Q(name__icontains=search_term)
            | Q(description__icontains=search_term)
            | Q(status__icontains=search_term)
        )

    return queryset


def filter_payment_provider_statuses(
    *,
    code=None,
    name=None,
    status=None,
    search=None,
    is_active=None,
    is_system=None,
    is_available=None,
    is_terminal=None,
    display_order=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
):
    """
    Apply reusable filters to payment provider statuses.

    Supplied filters are combined, allowing callers to build status queries
    without duplicating queryset logic.
    """
    queryset = get_payment_provider_status_queryset()

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        queryset = queryset.filter(name__icontains=name.strip())

    if status is not None:
        queryset = queryset.filter(status=status)

    if search:
        search = search.strip()

        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(status__icontains=search)
            )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if is_available is not None:
        queryset = queryset.filter(is_available=is_available)

    if is_terminal is not None:
        queryset = queryset.filter(is_terminal=is_terminal)

    if display_order is not None:
        queryset = queryset.filter(display_order=display_order)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    return queryset


def get_payment_provider_statuses_by_choice(
    status_value,
    *,
    include_inactive=False,
):
    """Return statuses matching a standardized status choice value."""
    queryset = get_payment_provider_status_queryset().filter(
        status=status_value,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_statuses_by_choices(
    status_values,
    *,
    include_inactive=False,
):
    """Return statuses matching any of the supplied standardized values."""
    queryset = get_payment_provider_status_queryset().filter(
        status__in=status_values,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_status_count(
    *,
    include_inactive=False,
    is_system=None,
    is_available=None,
    is_terminal=None,
):
    """Return the number of statuses matching the supplied filters."""
    queryset = PaymentProviderStatus.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if is_available is not None:
        queryset = queryset.filter(is_available=is_available)

    if is_terminal is not None:
        queryset = queryset.filter(is_terminal=is_terminal)

    return queryset.count()


def payment_provider_status_exists(
    *,
    status_id=None,
    code=None,
    name=None,
    status=None,
):
    """Check whether a status exists by ID, code, name, or choice value."""
    queryset = PaymentProviderStatus.objects.all()

    if status_id is not None:
        queryset = queryset.filter(pk=status_id)

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        queryset = queryset.filter(name__iexact=name.strip())

    if status is not None:
        queryset = queryset.filter(status=status)

    if all(
        value is None
        for value in (status_id, code, name, status)
    ):
        return False

    return queryset.exists()


def get_payment_provider_status_codes(
    *,
    include_inactive=False,
):
    """Return status codes as a values queryset."""
    queryset = PaymentProviderStatus.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by().values_list("code", flat=True)


def get_payment_provider_status_names(
    *,
    include_inactive=False,
):
    """Return status names as a values queryset."""
    queryset = PaymentProviderStatus.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by().values_list("name", flat=True)


def get_payment_provider_status_values(
    *,
    include_inactive=False,
):
    """Return standardized status values as a values queryset."""
    queryset = PaymentProviderStatus.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by().values_list("status", flat=True)


def get_payment_provider_status_queryset_for_export(
    *,
    include_inactive=False,
):
    """Return statuses ordered for export and reporting."""
    queryset = get_payment_provider_status_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by("display_order", "name")