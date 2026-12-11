from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)


def get_payment_provider_fee_queryset(
    *,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFee]:
    """
    Return the base queryset for payment provider fees.

    Provider is selected by default because fee representations commonly
    require provider information. Additional relationships can be selected
    or prefetched by callers when their use case requires them.
    """
    queryset = PaymentProviderFee.objects.all()

    if select_related:
        queryset = queryset.select_related(*select_related)

    if prefetch_related:
        queryset = queryset.prefetch_related(*prefetch_related)

    return queryset


def filter_payment_provider_fees(
    *,
    provider_id=None,
    provider_ids=None,
    name: str | None = None,
    name_contains: str | None = None,
    fee_type: str | None = None,
    fee_types: tuple[str, ...] | list[str] | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    is_active: bool | None = None,
    effective_at=None,
    include_expired: bool = True,
    metadata_filters: dict | None = None,
) -> QuerySet[PaymentProviderFee]:
    """
    Filter payment provider fees using optional criteria.

    When effective_at is provided, fees outside their effective period are
    excluded. Missing effective boundaries are treated as open-ended.
    """
    queryset = get_payment_provider_fee_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_ids is not None:
        queryset = queryset.filter(provider_id__in=provider_ids)

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if name_contains:
        queryset = queryset.filter(name__icontains=name_contains.strip())

    if fee_type:
        queryset = queryset.filter(fee_type=fee_type)

    if fee_types is not None:
        queryset = queryset.filter(fee_type__in=fee_types)

    if calculation_type:
        queryset = queryset.filter(calculation_type=calculation_type)

    if application_type:
        queryset = queryset.filter(application_type=application_type)

    if currency:
        queryset = queryset.filter(currency__iexact=currency.strip())

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if effective_at is not None:
        queryset = queryset.filter(
            effective_from__isnull=True
        ) | queryset.filter(effective_from__lte=effective_at)

        queryset = queryset.filter(
            effective_until__isnull=True
        ) | queryset.filter(effective_until__gte=effective_at)

        if not include_expired:
            queryset = queryset.filter(is_active=True)

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(**{f"metadata__{key}": value})

    return queryset.order_by("provider_id", "fee_type", "name")


def get_payment_provider_fee(
    *,
    fee_id,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFee | None:
    """Return a payment provider fee by its primary key, if it exists."""
    queryset = get_payment_provider_fee_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )
    return queryset.filter(pk=fee_id).first()


def get_payment_provider_fee_by_id(
    fee_id,
    *,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFee | None:
    """Return a payment provider fee by its primary key."""
    return get_payment_provider_fee(
        fee_id=fee_id,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_provider_fee_by_name(
    *,
    provider_id,
    name: str,
    select_related: tuple[str, ...] = ("provider",),
) -> PaymentProviderFee | None:
    """Return a provider fee matching a provider and exact name."""
    if not name or not name.strip():
        return None

    return get_payment_provider_fee_queryset(
        select_related=select_related,
    ).filter(
        provider_id=provider_id,
        name__iexact=name.strip(),
    ).first()


def get_payment_provider_fee_by_provider_and_id(
    *,
    provider_id,
    fee_id,
    select_related: tuple[str, ...] = ("provider",),
) -> PaymentProviderFee | None:
    """Return a fee only when it belongs to the specified provider."""
    return get_payment_provider_fee_queryset(
        select_related=select_related,
    ).filter(
        provider_id=provider_id,
        pk=fee_id,
    ).first()


def get_payment_provider_fees_by_provider(
    *,
    provider_id,
    is_active: bool | None = None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFee]:
    """Return all fees belonging to a specific payment provider."""
    queryset = get_payment_provider_fee_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by("fee_type", "name")


def get_active_payment_provider_fees(
    *,
    provider_id=None,
    fee_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    at=None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFee]:
    """
    Return active fees that are effective at the supplied time.

    If no time is supplied, the current time is used.
    """
    effective_at = at or timezone.now()

    queryset = get_payment_provider_fee_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(
        is_active=True,
    ).filter(
        effective_from__isnull=True,
    ) | get_payment_provider_fee_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(
        is_active=True,
        effective_from__lte=effective_at,
    )

    queryset = queryset.filter(
        effective_until__isnull=True,
    ) | queryset.filter(
        effective_until__gte=effective_at,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if fee_type:
        queryset = queryset.filter(fee_type=fee_type)

    if application_type:
        queryset = queryset.filter(application_type=application_type)

    if currency:
        queryset = queryset.filter(currency__iexact=currency.strip())

    return queryset.order_by("provider_id", "fee_type", "name").distinct()


def get_payment_provider_fees_by_ids(
    *,
    fee_ids,
    provider_id=None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFee]:
    """Return fees matching a collection of primary keys."""
    queryset = get_payment_provider_fee_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(pk__in=fee_ids)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("provider_id", "fee_type", "name")


def get_payment_provider_fees_for_pricing_plan(
    *,
    pricing_plan_id,
    select_related: tuple[str, ...] = ("provider",),
) -> QuerySet[PaymentProviderFee]:
    """Return fees assigned to a specific pricing plan."""
    return get_payment_provider_fee_queryset(
        select_related=select_related,
    ).filter(
        pricing_plans__pk=pricing_plan_id,
    ).order_by(
        "fee_type",
        "name",
    )


def get_payment_provider_fees_by_pricing_plan(
    *,
    pricing_plan_id,
    provider_id=None,
    select_related: tuple[str, ...] = ("provider",),
) -> QuerySet[PaymentProviderFee]:
    """
    Return fees assigned to a pricing plan, optionally restricting them
    to a particular provider.
    """
    queryset = get_payment_provider_fees_for_pricing_plan(
        pricing_plan_id=pricing_plan_id,
        select_related=select_related,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.distinct()


def get_payment_provider_fee_or_none(
    *,
    fee_id,
    provider_id=None,
) -> PaymentProviderFee | None:
    """
    Return a fee by ID, optionally enforcing provider ownership.

    This is a convenience selector for callers that need a nullable result
    rather than handling DoesNotExist.
    """
    queryset = PaymentProviderFee.objects.select_related("provider").filter(
        pk=fee_id,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.first()


def payment_provider_fee_exists(
    *,
    provider_id,
    name: str | None = None,
    fee_id=None,
) -> bool:
    """Check whether a provider has a matching fee."""
    queryset = PaymentProviderFee.objects.filter(provider_id=provider_id)

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if fee_id is not None:
        queryset = queryset.exclude(pk=fee_id)

    return queryset.exists()


def get_payment_provider_fee_count(
    *,
    provider_id=None,
    is_active: bool | None = None,
    fee_type: str | None = None,
) -> int:
    """Return the number of fees matching the supplied criteria."""
    queryset = PaymentProviderFee.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if fee_type:
        queryset = queryset.filter(fee_type=fee_type)

    return queryset.count()