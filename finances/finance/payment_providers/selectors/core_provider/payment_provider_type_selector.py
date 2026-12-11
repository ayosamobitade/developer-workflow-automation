from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)


def get_payment_provider_type_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider types.

    Centralizes queryset construction so all selector functions use a
    consistent starting point.
    """
    return PaymentProviderType.objects.all()


def get_all_payment_provider_types(
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return all payment provider types, ordered by display order and name.

    Inactive records are excluded by default.
    """
    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_type_by_id(
    type_id,
    include_inactive: bool = False,
):
    """Retrieve a payment provider type by its UUID primary key."""
    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.filter(pk=type_id).first()


def get_payment_provider_type_by_code(
    code: str,
    include_inactive: bool = False,
):
    """Retrieve a payment provider type by its normalized code."""
    if not code:
        return None

    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.filter(code__iexact=code.strip()).first()


def get_payment_provider_type_by_name(
    name: str,
    include_inactive: bool = False,
):
    """Retrieve a payment provider type by its name."""
    if not name:
        return None

    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.filter(name__iexact=name.strip()).first()


def get_payment_provider_type_by_value(
    type_value: str,
    include_inactive: bool = False,
):
    """Retrieve a payment provider type by its classification value."""
    if not type_value:
        return None

    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.filter(type=type_value).first()


def get_active_payment_provider_types() -> QuerySet:
    """Return active payment provider types."""
    return get_payment_provider_type_queryset().filter(is_active=True)


def get_inactive_payment_provider_types() -> QuerySet:
    """Return inactive payment provider types."""
    return get_payment_provider_type_queryset().filter(is_active=False)


def get_system_payment_provider_types(
    include_inactive: bool = False,
) -> QuerySet:
    """Return system-defined payment provider types."""
    queryset = get_payment_provider_type_queryset().filter(is_system=True)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_custom_payment_provider_types(
    include_inactive: bool = False,
) -> QuerySet:
    """Return payment provider types that are not system-defined."""
    queryset = get_payment_provider_type_queryset().filter(is_system=False)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def search_payment_provider_types(
    search_term: str,
    include_inactive: bool = False,
    is_system: bool | None = None,
) -> QuerySet:
    """
    Search payment provider types by code, name, and description.

    Optional filters can restrict the results to system-defined or
    custom records.
    """
    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if not search_term or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    return queryset.filter(
        Q(code__icontains=search_term)
        | Q(name__icontains=search_term)
        | Q(description__icontains=search_term)
    )


def filter_payment_provider_types(
    code: str | None = None,
    name: str | None = None,
    type: str | None = None,
    search: str | None = None,
    is_active: bool | None = None,
    is_system: bool | None = None,
    display_order: int | None = None,
    display_order_min: int | None = None,
    display_order_max: int | None = None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
) -> QuerySet:
    """
    Filter payment provider types using supported model fields.

    Unspecified filters are ignored. The default model ordering is
    preserved unless a caller explicitly changes it.
    """
    queryset = get_payment_provider_type_queryset()

    if code:
        queryset = queryset.filter(code__iexact=code.strip())

    if name:
        queryset = queryset.filter(name__icontains=name.strip())

    if type:
        queryset = queryset.filter(type=type)

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(code__icontains=search_term)
                | Q(name__icontains=search_term)
                | Q(description__icontains=search_term)
            )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if display_order is not None:
        queryset = queryset.filter(display_order=display_order)

    if display_order_min is not None:
        queryset = queryset.filter(display_order__gte=display_order_min)

    if display_order_max is not None:
        queryset = queryset.filter(display_order__lte=display_order_max)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    return queryset


def get_payment_provider_types_by_choice(
    type_value: str,
    include_inactive: bool = False,
) -> QuerySet:
    """Return payment provider types matching a classification value."""
    if not type_value:
        return get_payment_provider_type_queryset().none()

    queryset = get_payment_provider_type_queryset().filter(type=type_value)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_types_by_choices(
    type_values,
    include_inactive: bool = False,
) -> QuerySet:
    """Return payment provider types matching any supplied classification."""
    if not type_values:
        return get_payment_provider_type_queryset().none()

    queryset = get_payment_provider_type_queryset().filter(
        type__in=type_values
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_type_count(
    include_inactive: bool = False,
    is_system: bool | None = None,
) -> int:
    """Return the number of payment provider types matching the filters."""
    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    return queryset.count()


def get_payment_provider_type_statistics(
    include_inactive: bool = False,
) -> dict:
    """
    Return aggregate counts for payment provider types.

    Counts are grouped by active state and system/custom classification.
    """
    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    aggregate = queryset.aggregate(
        total=Count("id"),
    )

    return {
        "total": aggregate["total"],
        "active": queryset.filter(is_active=True).count(),
        "inactive": queryset.filter(is_active=False).count(),
        "system": queryset.filter(is_system=True).count(),
        "custom": queryset.filter(is_system=False).count(),
    }


def payment_provider_type_exists(
    type_id=None,
    code: str | None = None,
    name: str | None = None,
    type: str | None = None,
) -> bool:
    """Check whether a payment provider type exists by supplied identifiers."""
    queryset = get_payment_provider_type_queryset()

    if type_id is not None:
        queryset = queryset.filter(pk=type_id)

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        queryset = queryset.filter(name__iexact=name.strip())

    if type is not None:
        queryset = queryset.filter(type=type)

    if all(
        value is None
        for value in (type_id, code, name, type)
    ):
        return False

    return queryset.exists()


def get_payment_provider_type_codes(
    include_inactive: bool = False,
) -> list[str]:
    """Return the codes of payment provider types."""
    return list(
        get_all_payment_provider_types(include_inactive=include_inactive)
        .order_by("code")
        .values_list("code", flat=True)
    )


def get_payment_provider_type_names(
    include_inactive: bool = False,
) -> list[str]:
    """Return the names of payment provider types."""
    return list(
        get_all_payment_provider_types(include_inactive=include_inactive)
        .order_by("name")
        .values_list("name", flat=True)
    )


def get_payment_provider_type_values(
    include_inactive: bool = False,
) -> list[str]:
    """Return the classification values of payment provider types."""
    return list(
        get_all_payment_provider_types(include_inactive=include_inactive)
        .order_by("type")
        .values_list("type", flat=True)
    )


def get_payment_provider_type_queryset_for_export(
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return payment provider types ordered for export operations.

    Only fields belonging to the supplied model are selected.
    """
    return (
        get_all_payment_provider_types(include_inactive=include_inactive)
        .order_by("display_order", "name")
    )


def get_payment_provider_types_created_between(
    start_date,
    end_date,
    include_inactive: bool = False,
) -> QuerySet:
    """Return provider types created within an inclusive datetime range."""
    queryset = get_payment_provider_type_queryset().filter(
        created_at__range=(start_date, end_date)
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_types_updated_since(
    timestamp=None,
    include_inactive: bool = False,
) -> QuerySet:
    """Return provider types updated at or after the supplied timestamp."""
    timestamp = timestamp or timezone.now()
    queryset = get_payment_provider_type_queryset().filter(
        updated_at__gte=timestamp
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_types_ordered_for_display(
    include_inactive: bool = False,
) -> QuerySet:
    """Return provider types in their configured display order."""
    return get_all_payment_provider_types(
        include_inactive=include_inactive
    ).order_by("display_order", "name")


def get_payment_provider_types_by_display_order_range(
    minimum: int,
    maximum: int,
    include_inactive: bool = False,
) -> QuerySet:
    """Return provider types whose display order falls within a range."""
    queryset = get_payment_provider_type_queryset().filter(
        display_order__gte=minimum,
        display_order__lte=maximum,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by("display_order", "name")


def get_payment_provider_type_by_code_or_name(
    identifier: str,
    include_inactive: bool = False,
):
    """
    Retrieve a provider type by code or name.

    Code is checked first. If no code matches, the name is checked.
    """
    if not identifier:
        return None

    queryset = get_payment_provider_type_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    identifier = identifier.strip()

    provider_type = queryset.filter(code__iexact=identifier).first()

    if provider_type is not None:
        return provider_type

    return queryset.filter(name__iexact=identifier).first()


def get_payment_provider_type_choices(
    include_inactive: bool = False,
) -> list[tuple[str, str]]:
    """Return classification value and display label pairs."""
    queryset = get_all_payment_provider_types(
        include_inactive=include_inactive
    )

    return list(
        queryset.order_by("display_order", "name").values_list(
            "type",
            "name",
        )
    )


def get_payment_provider_type_ids(
    include_inactive: bool = False,
) -> list:
    """Return the UUID identifiers of matching provider types."""
    return list(
        get_all_payment_provider_types(include_inactive=include_inactive)
        .values_list("id", flat=True)
    )