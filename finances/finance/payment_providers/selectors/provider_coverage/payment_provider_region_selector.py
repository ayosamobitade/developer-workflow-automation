from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_region import (
    PaymentProviderRegion,
)


def get_payment_provider_region_queryset() -> QuerySet:
    """
    Return the base payment provider region queryset.

    Related provider data is selected eagerly because provider information is
    commonly needed when displaying or processing region coverage records.
    """
    return PaymentProviderRegion.objects.select_related("provider")


def get_payment_provider_region_by_id(region_id) -> PaymentProviderRegion | None:
    """Retrieve a payment provider region by its primary key."""
    if not region_id:
        return None

    return get_payment_provider_region_queryset().filter(pk=region_id).first()


def get_payment_provider_region_by_code(
    provider_id,
    region_code: str,
) -> PaymentProviderRegion | None:
    """Retrieve a provider's region using its provider-specific region code."""
    if not provider_id or not region_code:
        return None

    return get_payment_provider_region_queryset().filter(
        provider_id=provider_id,
        region_code__iexact=region_code.strip(),
    ).first()


def get_payment_provider_region_by_name(
    provider_id,
    region_name: str,
) -> PaymentProviderRegion | None:
    """Retrieve a provider's region by its name."""
    if not provider_id or not region_name:
        return None

    return get_payment_provider_region_queryset().filter(
        provider_id=provider_id,
        region_name__iexact=region_name.strip(),
    ).first()


def list_payment_provider_regions() -> QuerySet:
    """Return all payment provider region records."""
    return get_payment_provider_region_queryset()


def list_payment_provider_regions_by_provider(provider_id) -> QuerySet:
    """Return all region coverage records belonging to a provider."""
    if not provider_id:
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(
        provider_id=provider_id,
    )


def list_active_payment_provider_regions() -> QuerySet:
    """Return region coverage records marked active."""
    return get_payment_provider_region_queryset().filter(is_active=True)


def list_inactive_payment_provider_regions() -> QuerySet:
    """Return region coverage records marked inactive."""
    return get_payment_provider_region_queryset().filter(is_active=False)


def list_available_payment_provider_regions() -> QuerySet:
    """
    Return region coverage records currently available for payment use.

    Availability requires an active record, ACTIVE status, and an effective
    period that includes the current time.
    """
    now = timezone.now()

    return get_payment_provider_region_queryset().filter(
        is_active=True,
        status=PaymentProviderRegion.CoverageStatus.ACTIVE,
    ).filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )


def list_unavailable_payment_provider_regions() -> QuerySet:
    """Return region coverage records that are not currently available."""
    available_ids = list_available_payment_provider_regions().values("pk")

    return get_payment_provider_region_queryset().exclude(
        pk__in=available_ids,
    )


def list_payment_provider_regions_by_status(status: str) -> QuerySet:
    """Return region coverage records matching a coverage status."""
    if status not in PaymentProviderRegion.CoverageStatus.values:
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(status=status)


def list_payment_provider_regions_by_type(region_type: str) -> QuerySet:
    """Return region coverage records matching a region classification."""
    if region_type not in PaymentProviderRegion.RegionType.values:
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(
        region_type=region_type,
    )


def list_payment_provider_regions_supporting_collections() -> QuerySet:
    """Return regions where the provider supports payment collections."""
    return get_payment_provider_region_queryset().filter(
        supports_collections=True,
    )


def list_payment_provider_regions_supporting_payouts() -> QuerySet:
    """Return regions where the provider supports payouts."""
    return get_payment_provider_region_queryset().filter(
        supports_payouts=True,
    )


def list_payment_provider_regions_supporting_refunds() -> QuerySet:
    """Return regions where the provider supports refunds."""
    return get_payment_provider_region_queryset().filter(
        supports_refunds=True,
    )


def list_payment_provider_regions_supporting_cross_border() -> QuerySet:
    """Return regions where the provider supports cross-border transactions."""
    return get_payment_provider_region_queryset().filter(
        supports_cross_border=True,
    )


def list_payment_provider_regions_effective_now() -> QuerySet:
    """Return records whose effective period includes the current time."""
    now = timezone.now()

    return get_payment_provider_region_queryset().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )


def list_payment_provider_regions_not_yet_effective() -> QuerySet:
    """Return records with an effective start date in the future."""
    return get_payment_provider_region_queryset().filter(
        effective_from__gt=timezone.now(),
    )


def list_expired_payment_provider_regions() -> QuerySet:
    """Return records whose effective period has expired."""
    return get_payment_provider_region_queryset().filter(
        effective_until__lte=timezone.now(),
    )


def list_payment_provider_regions_without_effective_period() -> QuerySet:
    """Return records without either effective-period boundary."""
    return get_payment_provider_region_queryset().filter(
        effective_from__isnull=True,
        effective_until__isnull=True,
    )


def list_payment_provider_regions_by_operation(
    operation: str,
) -> QuerySet:
    """Return regions supporting the requested payment operation."""
    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
    }

    field_name = operation_fields.get(operation)

    if not field_name:
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(
        **{field_name: True},
    )


def filter_payment_provider_regions(
    queryset: QuerySet | None = None,
    *,
    provider_id=None,
    region_code: str | None = None,
    region_name: str | None = None,
    region_type: str | None = None,
    status: str | None = None,
    is_active: bool | None = None,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
    effective_now: bool | None = None,
    search: str | None = None,
) -> QuerySet:
    """
    Apply optional filters to a payment provider region queryset.

    Invalid choice values produce an empty queryset rather than silently
    returning records outside the requested filter.
    """
    queryset = queryset if queryset is not None else get_payment_provider_region_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if region_code:
        queryset = queryset.filter(
            region_code__iexact=region_code.strip(),
        )

    if region_name:
        queryset = queryset.filter(
            region_name__icontains=region_name.strip(),
        )

    if region_type is not None:
        if region_type not in PaymentProviderRegion.RegionType.values:
            return queryset.none()

        queryset = queryset.filter(region_type=region_type)

    if status is not None:
        if status not in PaymentProviderRegion.CoverageStatus.values:
            return queryset.none()

        queryset = queryset.filter(status=status)

    boolean_filters = {
        "is_active": is_active,
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
    }

    for field_name, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field_name: value})

    if effective_now is not None:
        now = timezone.now()
        effective_filter = (
            Q(effective_from__isnull=True) | Q(effective_from__lte=now)
        ) & (
            Q(effective_until__isnull=True) | Q(effective_until__gt=now)
        )

        queryset = queryset.filter(effective_filter)

        if effective_now:
            queryset = queryset.filter(
                is_active=True,
                status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            )
        else:
            queryset = queryset.exclude(
                is_active=True,
                status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            ).union(
                queryset.exclude(effective_filter)
            )

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(region_code__icontains=search_term)
                | Q(region_name__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(provider__name__icontains=search_term)
            )

    return queryset.distinct()


def search_payment_provider_regions(search_term: str) -> QuerySet:
    """Search region records by code, name, description, or provider name."""
    if not search_term or not search_term.strip():
        return get_payment_provider_region_queryset().none()

    term = search_term.strip()

    return get_payment_provider_region_queryset().filter(
        Q(region_code__icontains=term)
        | Q(region_name__icontains=term)
        | Q(description__icontains=term)
        | Q(provider__name__icontains=term)
    ).distinct()


def list_payment_provider_regions_by_display_order(
    provider_id=None,
) -> QuerySet:
    """Return region records ordered for display."""
    queryset = get_payment_provider_region_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("display_order", "region_name")


def list_payment_provider_regions_by_country_code(
    country_code: str,
) -> QuerySet:
    """
    Return regions whose metadata includes the supplied country code.

    The metadata convention uses a `country_codes` JSON array.
    """
    if not country_code or not country_code.strip():
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(
        metadata__country_codes__contains=[country_code.strip().upper()],
    )


def list_payment_provider_regions_by_currency_code(
    currency_code: str,
) -> QuerySet:
    """
    Return regions whose metadata includes the supplied currency code.

    The metadata convention uses a `currency_codes` JSON array.
    """
    if not currency_code or not currency_code.strip():
        return get_payment_provider_region_queryset().none()

    return get_payment_provider_region_queryset().filter(
        metadata__currency_codes__contains=[currency_code.strip().upper()],
    )


def get_payment_provider_region_codes(provider_id=None) -> list[str]:
    """Return distinct region codes, optionally limited to one provider."""
    queryset = get_payment_provider_region_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return list(
        queryset.order_by()
        .values_list("region_code", flat=True)
        .distinct()
    )


def get_payment_provider_region_names(provider_id=None) -> list[str]:
    """Return distinct region names, optionally limited to one provider."""
    queryset = get_payment_provider_region_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return list(
        queryset.order_by()
        .values_list("region_name", flat=True)
        .distinct()
    )


def get_payment_provider_region_types() -> list[str]:
    """Return all configured region type values."""
    return list(PaymentProviderRegion.RegionType.values)


def get_payment_provider_region_statuses() -> list[str]:
    """Return all configured coverage status values."""
    return list(PaymentProviderRegion.CoverageStatus.values)


def get_payment_provider_region_count(provider_id=None) -> int:
    """Return the total number of region coverage records."""
    queryset = PaymentProviderRegion.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_region_count_by_status(
    provider_id=None,
) -> dict[str, int]:
    """Return region coverage counts grouped by status."""
    queryset = PaymentProviderRegion.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    counts = queryset.values("status").annotate(total=Count("pk"))

    return {
        item["status"]: item["total"]
        for item in counts
    }


def get_payment_provider_region_count_by_type(
    provider_id=None,
) -> dict[str, int]:
    """Return region coverage counts grouped by region type."""
    queryset = PaymentProviderRegion.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    counts = queryset.values("region_type").annotate(total=Count("pk"))

    return {
        item["region_type"]: item["total"]
        for item in counts
    }


def get_payment_provider_region_count_by_provider() -> QuerySet:
    """Return provider identifiers and region coverage counts."""
    return (
        PaymentProviderRegion.objects.values(
            "provider_id",
            "provider__name",
        )
        .annotate(total=Count("pk"))
        .order_by("provider__name")
    )


def get_payment_provider_region_operation_counts(
    provider_id=None,
) -> dict[str, int]:
    """Return counts of regions supporting each payment operation."""
    queryset = PaymentProviderRegion.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        "collections": queryset.filter(supports_collections=True).count(),
        "payouts": queryset.filter(supports_payouts=True).count(),
        "refunds": queryset.filter(supports_refunds=True).count(),
        "cross_border": queryset.filter(supports_cross_border=True).count(),
    }


def payment_provider_region_exists(
    provider_id,
    region_code: str,
) -> bool:
    """Check whether a provider already has a region with the supplied code."""
    if not provider_id or not region_code:
        return False

    return PaymentProviderRegion.objects.filter(
        provider_id=provider_id,
        region_code__iexact=region_code.strip(),
    ).exists()


def payment_provider_region_is_available(
    provider_id,
    region_code: str,
) -> bool:
    """Check whether a provider's region is currently available."""
    if not provider_id or not region_code:
        return False

    return list_available_payment_provider_regions().filter(
        provider_id=provider_id,
        region_code__iexact=region_code.strip(),
    ).exists()


def get_payment_provider_region_metadata(region_id) -> dict:
    """Return metadata for a region, or an empty dictionary if not found."""
    if not region_id:
        return {}

    metadata = PaymentProviderRegion.objects.filter(
        pk=region_id,
    ).values_list("metadata", flat=True).first()

    return metadata if isinstance(metadata, dict) else {}


def get_payment_provider_region_display_order(
    provider_id,
) -> QuerySet:
    """Return a provider's regions in their configured display order."""
    if not provider_id:
        return get_payment_provider_region_queryset().none()

    return (
        get_payment_provider_region_queryset()
        .filter(provider_id=provider_id)
        .order_by("display_order", "region_name")
    )


def get_payment_provider_region_effective_period(
    region_id,
) -> dict | None:
    """Return the effective-period boundaries for a region."""
    if not region_id:
        return None

    values = PaymentProviderRegion.objects.filter(
        pk=region_id,
    ).values(
        "effective_from",
        "effective_until",
    ).first()

    return values


def list_payment_provider_regions_with_effective_start(
    provider_id=None,
) -> QuerySet:
    """Return region records with an explicitly configured start date."""
    queryset = get_payment_provider_region_queryset().filter(
        effective_from__isnull=False,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def list_payment_provider_regions_with_expiration(
    provider_id=None,
) -> QuerySet:
    """Return region records with an explicitly configured expiration date."""
    queryset = get_payment_provider_region_queryset().filter(
        effective_until__isnull=False,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def list_payment_provider_regions_by_effective_expiration_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    """Return records expiring within the supplied datetime range."""
    if start is None or end is None or end < start:
        return get_payment_provider_region_queryset().none()

    queryset = get_payment_provider_region_queryset().filter(
        effective_until__gte=start,
        effective_until__lte=end,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def list_payment_provider_regions_by_created_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    """Return records created within the supplied datetime range."""
    if start is None or end is None or end < start:
        return get_payment_provider_region_queryset().none()

    queryset = get_payment_provider_region_queryset().filter(
        created_at__gte=start,
        created_at__lte=end,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def list_payment_provider_regions_by_updated_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    """Return records updated within the supplied datetime range."""
    if start is None or end is None or end < start:
        return get_payment_provider_region_queryset().none()

    queryset = get_payment_provider_region_queryset().filter(
        updated_at__gte=start,
        updated_at__lte=end,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset