from datetime import date, datetime
from typing import Any

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)


def get_payment_provider_queryset(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """
    Return the base payment provider queryset.

    Related provider types are selected by default to avoid additional
    database queries when accessing provider classification data.
    """
    queryset = PaymentProvider.objects.all()

    if optimize:
        queryset = queryset.select_related("provider_type")

    return queryset


def get_payment_provider_by_id(
    provider_id: Any,
    *,
    optimize: bool = True,
) -> PaymentProvider | None:
    """Retrieve a payment provider by its primary key."""
    if not provider_id:
        return None

    try:
        return get_payment_provider_queryset(optimize=optimize).filter(
            pk=provider_id,
        ).first()
    except (TypeError, ValueError, AttributeError):
        return None


def get_payment_provider_by_code(
    code: str | None,
    *,
    optimize: bool = True,
) -> PaymentProvider | None:
    """Retrieve a payment provider by its unique code."""
    if not isinstance(code, str) or not code.strip():
        return None

    return get_payment_provider_queryset(optimize=optimize).filter(
        code__iexact=code.strip(),
    ).first()


def get_payment_providers(
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """
    Retrieve payment providers using optional exact-match filters.

    Results retain the model's configured ordering.
    """
    queryset = get_payment_provider_queryset(optimize=optimize)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if provider_type_id is not None:
        queryset = queryset.filter(provider_type_id=provider_type_id)

    if integration_mode:
        queryset = queryset.filter(integration_mode=integration_mode)

    return queryset


def get_active_payment_providers(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve active payment providers."""
    return get_payment_providers(
        is_active=True,
        optimize=optimize,
    )


def get_inactive_payment_providers(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve inactive payment providers."""
    return get_payment_providers(
        is_active=False,
        optimize=optimize,
    )


def get_enabled_payment_providers(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers enabled for actual payment processing."""
    return get_payment_providers(
        is_active=True,
        is_enabled=True,
        optimize=optimize,
    )


def get_disabled_payment_providers(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve active providers that are not enabled for processing."""
    return get_payment_providers(
        is_active=True,
        is_enabled=False,
        optimize=optimize,
    )


def get_system_payment_providers(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve platform-defined payment providers."""
    return get_payment_providers(
        is_system=True,
        is_active=is_active,
        optimize=optimize,
    )


def get_custom_payment_providers(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve non-system payment providers."""
    return get_payment_providers(
        is_system=False,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_providers_by_type(
    provider_type_id: Any,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers belonging to a provider type."""
    if not provider_type_id:
        return PaymentProvider.objects.none()

    return get_payment_providers(
        provider_type_id=provider_type_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_providers_by_integration_mode(
    integration_mode: str | None,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers using a particular integration mode."""
    if (
        not isinstance(integration_mode, str)
        or integration_mode not in PaymentProvider.IntegrationMode.values
    ):
        return PaymentProvider.objects.none()

    return get_payment_providers(
        integration_mode=integration_mode,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_providers_supporting_test_mode(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers that support test or sandbox processing."""
    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        is_test_mode_supported=True,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_supporting_live_mode(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers that support live payment processing."""
    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        is_live_mode_supported=True,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_supporting_both_modes(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers supporting both test and live processing."""
    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_by_processing_mode(
    *,
    test_mode: bool | None = None,
    live_mode: bool | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """
    Retrieve providers according to their supported processing modes.

    At least one mode filter must be provided. When both are provided,
    both conditions are applied.
    """
    if test_mode is None and live_mode is None:
        return PaymentProvider.objects.none()

    queryset = get_payment_provider_queryset(optimize=optimize)

    if test_mode is not None:
        queryset = queryset.filter(
            is_test_mode_supported=test_mode,
        )

    if live_mode is not None:
        queryset = queryset.filter(
            is_live_mode_supported=live_mode,
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def search_payment_providers(
    search_term: str | None,
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """
    Search providers by code, name, legal name, description, and contact data.

    Search terms are stripped before querying. An empty search term returns
    an empty queryset rather than every provider.
    """
    if not isinstance(search_term, str) or not search_term.strip():
        return PaymentProvider.objects.none()

    term = search_term.strip()

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        Q(code__icontains=term)
        | Q(name__icontains=term)
        | Q(legal_name__icontains=term)
        | Q(description__icontains=term)
        | Q(support_email__icontains=term)
        | Q(support_phone__icontains=term)
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if provider_type_id is not None:
        queryset = queryset.filter(provider_type_id=provider_type_id)

    if integration_mode:
        queryset = queryset.filter(integration_mode=integration_mode)

    return queryset.distinct()


def filter_payment_providers(
    *,
    code: str | None = None,
    name: str | None = None,
    legal_name: str | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    is_test_mode_supported: bool | None = None,
    is_live_mode_supported: bool | None = None,
    display_order_min: int | None = None,
    display_order_max: int | None = None,
    created_after: date | datetime | None = None,
    created_before: date | datetime | None = None,
    updated_after: date | datetime | None = None,
    updated_before: date | datetime | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """
    Filter payment providers using optional field and date-range criteria.

    Invalid or contradictory range values return an empty queryset.
    """
    queryset = get_payment_provider_queryset(optimize=optimize)

    if code is not None:
        if not isinstance(code, str) or not code.strip():
            return PaymentProvider.objects.none()

        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return PaymentProvider.objects.none()

        queryset = queryset.filter(name__icontains=name.strip())

    if legal_name is not None:
        if not isinstance(legal_name, str) or not legal_name.strip():
            return PaymentProvider.objects.none()

        queryset = queryset.filter(
            legal_name__icontains=legal_name.strip(),
        )

    if provider_type_id is not None:
        queryset = queryset.filter(provider_type_id=provider_type_id)

    if integration_mode is not None:
        if integration_mode not in PaymentProvider.IntegrationMode.values:
            return PaymentProvider.objects.none()

        queryset = queryset.filter(integration_mode=integration_mode)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if is_test_mode_supported is not None:
        queryset = queryset.filter(
            is_test_mode_supported=is_test_mode_supported,
        )

    if is_live_mode_supported is not None:
        queryset = queryset.filter(
            is_live_mode_supported=is_live_mode_supported,
        )

    if display_order_min is not None:
        if (
            not isinstance(display_order_min, int)
            or isinstance(display_order_min, bool)
            or display_order_min < 0
        ):
            return PaymentProvider.objects.none()

        queryset = queryset.filter(
            display_order__gte=display_order_min,
        )

    if display_order_max is not None:
        if (
            not isinstance(display_order_max, int)
            or isinstance(display_order_max, bool)
            or display_order_max < 0
        ):
            return PaymentProvider.objects.none()

        queryset = queryset.filter(
            display_order__lte=display_order_max,
        )

    if (
        display_order_min is not None
        and display_order_max is not None
        and display_order_min > display_order_max
    ):
        return PaymentProvider.objects.none()

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if (
        created_after is not None
        and created_before is not None
        and created_after > created_before
    ):
        return PaymentProvider.objects.none()

    if (
        updated_after is not None
        and updated_before is not None
        and updated_after > updated_before
    ):
        return PaymentProvider.objects.none()

    return queryset


def get_payment_providers_created_in_period(
    start: date | datetime,
    end: date | datetime,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers created within an inclusive date or datetime range."""
    if start is None or end is None or start > end:
        return PaymentProvider.objects.none()

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        created_at__gte=start,
        created_at__lte=end,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_modified_since(
    timestamp: datetime | None = None,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers modified since the supplied timestamp."""
    if timestamp is None:
        timestamp = timezone.now()

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        updated_at__gte=timestamp,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_by_display_order(
    minimum: int | None = None,
    maximum: int | None = None,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers within an inclusive display-order range."""
    if minimum is not None and (
        not isinstance(minimum, int)
        or isinstance(minimum, bool)
        or minimum < 0
    ):
        return PaymentProvider.objects.none()

    if maximum is not None and (
        not isinstance(maximum, int)
        or isinstance(maximum, bool)
        or maximum < 0
    ):
        return PaymentProvider.objects.none()

    if minimum is not None and maximum is not None and minimum > maximum:
        return PaymentProvider.objects.none()

    queryset = get_payment_provider_queryset(optimize=optimize)

    if minimum is not None:
        queryset = queryset.filter(display_order__gte=minimum)

    if maximum is not None:
        queryset = queryset.filter(display_order__lte=maximum)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_with_metadata(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers with non-empty metadata."""
    queryset = get_payment_provider_queryset(optimize=optimize).exclude(
        metadata={},
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_providers_without_metadata(
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers with empty metadata."""
    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        metadata={},
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_choices(
    *,
    is_active: bool = True,
) -> list[tuple[str, str]]:
    """
    Return provider identifier and display-name pairs for selection controls.
    """
    queryset = get_payment_provider_queryset().filter(
        is_active=is_active,
    )

    return list(
        queryset.values_list("id", "name")
    )


def get_payment_provider_codes(
    *,
    is_active: bool = True,
) -> list[str]:
    """Return provider codes for the requested active state."""
    return list(
        PaymentProvider.objects.filter(
            is_active=is_active,
        ).values_list("code", flat=True)
    )


def get_payment_provider_names(
    *,
    is_active: bool = True,
) -> list[str]:
    """Return provider names for the requested active state."""
    return list(
        PaymentProvider.objects.filter(
            is_active=is_active,
        ).values_list("name", flat=True)
    )


def get_payment_provider_ids(
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
) -> list[Any]:
    """Return provider primary keys matching the requested state filters."""
    queryset = PaymentProvider.objects.all()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return list(queryset.values_list("id", flat=True))


def get_payment_provider_count(
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
) -> int:
    """Return the number of providers matching the supplied filters."""
    queryset = get_payment_providers(
        is_active=is_active,
        is_enabled=is_enabled,
        is_system=is_system,
        provider_type_id=provider_type_id,
        integration_mode=integration_mode,
        optimize=False,
    )

    return queryset.count()


def get_payment_provider_statistics(
    *,
    include_inactive: bool = False,
) -> dict[str, int]:
    """
    Return aggregate payment provider counts.

    When inactive providers are excluded, all statistics are calculated
    from active providers only.
    """
    queryset = PaymentProvider.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    aggregates = queryset.aggregate(
        total=Count("id"),
        enabled=Count("id", filter=Q(is_enabled=True)),
        disabled=Count("id", filter=Q(is_enabled=False)),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
        system=Count("id", filter=Q(is_system=True)),
        custom=Count("id", filter=Q(is_system=False)),
        test_mode_supported=Count(
            "id",
            filter=Q(is_test_mode_supported=True),
        ),
        live_mode_supported=Count(
            "id",
            filter=Q(is_live_mode_supported=True),
        ),
    )

    return {
        key: value or 0
        for key, value in aggregates.items()
    }


def get_payment_provider_type_statistics(
    *,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return provider counts grouped by provider type.

    Each row contains provider_type_id and provider_count.
    """
    queryset = PaymentProvider.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.values(
            "provider_type_id",
            "provider_type__code",
            "provider_type__name",
        )
        .annotate(provider_count=Count("id"))
        .order_by("provider_type__display_order", "provider_type__name")
    )


def get_payment_provider_integration_mode_statistics(
    *,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return provider counts grouped by integration mode.

    Each row contains integration_mode and provider_count.
    """
    queryset = PaymentProvider.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.values("integration_mode")
        .annotate(provider_count=Count("id"))
        .order_by("integration_mode")
    )


def payment_provider_exists_by_id(provider_id: Any) -> bool:
    """Check whether a provider exists by primary key."""
    if not provider_id:
        return False

    try:
        return PaymentProvider.objects.filter(pk=provider_id).exists()
    except (TypeError, ValueError, AttributeError):
        return False


def payment_provider_exists_by_code(code: str | None) -> bool:
    """Check whether a provider exists by code."""
    if not isinstance(code, str) or not code.strip():
        return False

    return PaymentProvider.objects.filter(
        code__iexact=code.strip(),
    ).exists()


def payment_provider_exists_by_name(name: str | None) -> bool:
    """Check whether a provider exists by name."""
    if not isinstance(name, str) or not name.strip():
        return False

    return PaymentProvider.objects.filter(
        name__iexact=name.strip(),
    ).exists()


def payment_provider_exists_by_identifier(
    *,
    provider_id: Any = None,
    code: str | None = None,
) -> bool:
    """
    Check whether a provider exists using its primary key or unique code.

    When both identifiers are supplied, either matching record satisfies
    the existence check.
    """
    query = Q()

    if provider_id:
        query |= Q(pk=provider_id)

    if isinstance(code, str) and code.strip():
        query |= Q(code__iexact=code.strip())

    if not query:
        return False

    try:
        return PaymentProvider.objects.filter(query).exists()
    except (TypeError, ValueError, AttributeError):
        return False


def get_payment_provider_or_none(
    identifier: Any,
    *,
    lookup_field: str = "id",
    optimize: bool = True,
) -> PaymentProvider | None:
    """
    Retrieve a provider using a supported identifier field.

    Supported lookup fields are id, pk, and code. Invalid identifiers
    and unsupported lookup fields return None.
    """
    if identifier is None:
        return None

    if lookup_field in {"id", "pk"}:
        return get_payment_provider_by_id(
            identifier,
            optimize=optimize,
        )

    if lookup_field == "code":
        return get_payment_provider_by_code(
            identifier,
            optimize=optimize,
        )

    return None


def get_payment_providers_for_selection(
    *,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
) -> QuerySet[PaymentProvider]:
    """
    Retrieve active and enabled providers suitable for payment selection.

    Only providers supporting at least one processing mode are returned.
    """
    queryset = get_payment_provider_queryset().filter(
        is_active=True,
        is_enabled=True,
    ).filter(
        Q(is_test_mode_supported=True)
        | Q(is_live_mode_supported=True)
    )

    if provider_type_id is not None:
        queryset = queryset.filter(
            provider_type_id=provider_type_id,
        )

    if integration_mode is not None:
        if integration_mode not in PaymentProvider.IntegrationMode.values:
            return PaymentProvider.objects.none()

        queryset = queryset.filter(
            integration_mode=integration_mode,
        )

    return queryset


def get_payment_providers_for_assignment(
    *,
    provider_type_id: Any = None,
) -> QuerySet[PaymentProvider]:
    """
    Retrieve active and enabled providers available for assignment.

    The provider type relation is selected to support downstream
    classification checks without additional database queries.
    """
    return get_payment_providers_for_selection(
        provider_type_id=provider_type_id,
    )


def get_payment_providers_for_export(
    *,
    include_inactive: bool = False,
    provider_type_id: Any = None,
) -> QuerySet[PaymentProvider]:
    """Retrieve optimized provider records suitable for data export."""
    queryset = get_payment_provider_queryset()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if provider_type_id is not None:
        queryset = queryset.filter(
            provider_type_id=provider_type_id,
        )

    return queryset


def get_payment_providers_for_management(
    *,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers for administrative management."""
    queryset = get_payment_provider_queryset(optimize=optimize)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_providers_by_identifiers(
    identifiers: list[Any] | tuple[Any, ...] | set[Any],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers matching a collection of primary keys."""
    if isinstance(identifiers, (str, bytes)):
        return PaymentProvider.objects.none()

    try:
        identifiers = list(identifiers)
    except TypeError:
        return PaymentProvider.objects.none()

    if not identifiers:
        return PaymentProvider.objects.none()

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        pk__in=identifiers,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_providers_by_codes(
    codes: list[str] | tuple[str, ...] | set[str],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers matching a collection of codes."""
    if isinstance(codes, (str, bytes)):
        return PaymentProvider.objects.none()

    try:
        normalized_codes = [
            code.strip()
            for code in codes
            if isinstance(code, str) and code.strip()
        ]
    except TypeError:
        return PaymentProvider.objects.none()

    if not normalized_codes:
        return PaymentProvider.objects.none()

    query = Q()

    for code in normalized_codes:
        query |= Q(code__iexact=code)

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        query,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def get_payment_providers_by_names(
    names: list[str] | tuple[str, ...] | set[str],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProvider]:
    """Retrieve providers matching a collection of names."""
    if isinstance(names, (str, bytes)):
        return PaymentProvider.objects.none()

    try:
        normalized_names = [
            name.strip()
            for name in names
            if isinstance(name, str) and name.strip()
        ]
    except TypeError:
        return PaymentProvider.objects.none()

    if not normalized_names:
        return PaymentProvider.objects.none()

    query = Q()

    for name in normalized_names:
        query |= Q(name__iexact=name)

    queryset = get_payment_provider_queryset(optimize=optimize).filter(
        query,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()