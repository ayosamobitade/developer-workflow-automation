from django.db.models import Prefetch, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
    PaymentProviderPricingPlan,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_selector import (
    get_payment_provider_fee_queryset,
)


def get_payment_provider_pricing_plan_queryset(
    *,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Return the base queryset for payment provider pricing plans.

    The provider relationship is selected by default. Assigned fees are
    prefetched with their providers to avoid additional queries when pricing
    plan details and fee information are accessed together.
    """
    queryset = PaymentProviderPricingPlan.objects.all()

    if select_related:
        queryset = queryset.select_related(*select_related)

    fee_prefetch = Prefetch(
        "fees",
        queryset=get_payment_provider_fee_queryset(),
    )

    queryset = queryset.prefetch_related(fee_prefetch)

    if prefetch_related:
        queryset = queryset.prefetch_related(*prefetch_related)

    return queryset


def filter_payment_provider_pricing_plans(
    *,
    provider_id=None,
    provider_ids=None,
    name: str | None = None,
    name_contains: str | None = None,
    code: str | None = None,
    code_contains: str | None = None,
    plan_type: str | None = None,
    plan_types: tuple[str, ...] | list[str] | None = None,
    status: str | None = None,
    statuses: tuple[str, ...] | list[str] | None = None,
    is_default: bool | None = None,
    priority: int | None = None,
    min_priority: int | None = None,
    max_priority: int | None = None,
    effective_at=None,
    include_expired: bool = True,
    fee_id=None,
    metadata_filters: dict | None = None,
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Filter pricing plans using optional provider, identity, lifecycle,
    priority, effective-date, fee, and metadata criteria.

    When effective_at is supplied, plans outside their effective period
    are excluded. Missing effective boundaries are treated as open-ended.
    """
    queryset = get_payment_provider_pricing_plan_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_ids is not None:
        queryset = queryset.filter(provider_id__in=provider_ids)

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if name_contains:
        queryset = queryset.filter(name__icontains=name_contains.strip())

    if code:
        queryset = queryset.filter(code__iexact=code.strip().lower())

    if code_contains:
        queryset = queryset.filter(
            code__icontains=code_contains.strip().lower()
        )

    if plan_type:
        queryset = queryset.filter(plan_type=plan_type)

    if plan_types is not None:
        queryset = queryset.filter(plan_type__in=plan_types)

    if status:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        queryset = queryset.filter(status__in=statuses)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=effective_at),
            Q(effective_until__isnull=True)
            | Q(effective_until__gte=effective_at),
        )

        if not include_expired:
            queryset = queryset.filter(
                status=PaymentProviderPricingPlan.Status.ACTIVE,
            )

    if fee_id is not None:
        queryset = queryset.filter(fees__pk=fee_id)

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(**{f"metadata__{key}": value})

    return queryset.order_by("provider_id", "priority", "name").distinct()


def get_payment_provider_pricing_plan(
    *,
    pricing_plan_id,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return a pricing plan by its primary key, if it exists."""
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )
    return queryset.filter(pk=pricing_plan_id).first()


def get_payment_provider_pricing_plan_by_id(
    pricing_plan_id,
    *,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return a pricing plan by its primary key."""
    return get_payment_provider_pricing_plan(
        pricing_plan_id=pricing_plan_id,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_provider_pricing_plan_by_code(
    *,
    provider_id,
    code: str,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return a provider pricing plan matching an exact code."""
    if not code or not code.strip():
        return None

    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    return queryset.filter(
        provider_id=provider_id,
        code__iexact=code.strip().lower(),
    ).first()


def get_payment_provider_pricing_plan_by_name(
    *,
    provider_id,
    name: str,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return a provider pricing plan matching an exact name."""
    if not name or not name.strip():
        return None

    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    return queryset.filter(
        provider_id=provider_id,
        name__iexact=name.strip(),
    ).first()


def get_payment_provider_pricing_plan_by_provider_and_id(
    *,
    provider_id,
    pricing_plan_id,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return a pricing plan only when it belongs to the specified provider."""
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    return queryset.filter(
        provider_id=provider_id,
        pk=pricing_plan_id,
    ).first()


def get_payment_provider_pricing_plans_by_provider(
    *,
    provider_id,
    status: str | None = None,
    plan_type: str | None = None,
    is_default: bool | None = None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """Return pricing plans belonging to a specific payment provider."""
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    if plan_type:
        queryset = queryset.filter(plan_type=plan_type)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    return queryset.order_by("priority", "name")


def get_active_payment_provider_pricing_plans(
    *,
    provider_id=None,
    plan_type: str | None = None,
    at=None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Return active pricing plans effective at the supplied time.

    If no time is supplied, the current time is used. Plans with missing
    effective boundaries are treated as open-ended.
    """
    effective_at = at or timezone.now()

    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        effective_from__lte=effective_at,
    ) | get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(
        status=PaymentProviderPricingPlan.Status.ACTIVE,
        effective_from__isnull=True,
    )

    queryset = queryset.filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gte=effective_at)
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if plan_type:
        queryset = queryset.filter(plan_type=plan_type)

    return queryset.order_by(
        "provider_id",
        "priority",
        "name",
    ).distinct()


def get_currently_effective_payment_provider_pricing_plans(
    *,
    provider_id=None,
    plan_type: str | None = None,
    at=None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Return plans that are currently effective according to their status
    and effective-date boundaries.
    """
    return get_active_payment_provider_pricing_plans(
        provider_id=provider_id,
        plan_type=plan_type,
        at=at,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_default_payment_provider_pricing_plan(
    *,
    provider_id,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderPricingPlan | None:
    """Return the active default pricing plan for a provider."""
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    return queryset.filter(
        provider_id=provider_id,
        is_default=True,
        status=PaymentProviderPricingPlan.Status.ACTIVE,
    ).first()


def get_payment_provider_pricing_plans_by_ids(
    *,
    pricing_plan_ids,
    provider_id=None,
    status: str | None = None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """Return pricing plans matching a collection of primary keys."""
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(pk__in=pricing_plan_ids)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.order_by("provider_id", "priority", "name")


def get_payment_provider_pricing_plans_by_fee(
    *,
    fee_id,
    provider_id=None,
    status: str | None = None,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Return pricing plans containing a specific provider fee.

    The optional provider filter can be used to enforce provider ownership
    at query time.
    """
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(fees__pk=fee_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.order_by(
        "provider_id",
        "priority",
        "name",
    ).distinct()


def get_payment_provider_pricing_plans_with_fee(
    *,
    provider_id,
    fee_type: str | None = None,
    fee_is_active: bool | None = None,
    status: str | None = None,
    select_related: tuple[str, ...] = ("provider",),
) -> QuerySet[PaymentProviderPricingPlan]:
    """
    Return pricing plans for a provider that contain at least one matching
    fee. Fee criteria are applied through the many-to-many relationship.
    """
    queryset = get_payment_provider_pricing_plan_queryset(
        select_related=select_related,
    ).filter(provider_id=provider_id)

    if fee_type:
        queryset = queryset.filter(fees__fee_type=fee_type)

    if fee_is_active is not None:
        queryset = queryset.filter(fees__is_active=fee_is_active)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.order_by(
        "priority",
        "name",
    ).distinct()


def get_payment_provider_pricing_plan_or_none(
    *,
    pricing_plan_id,
    provider_id=None,
) -> PaymentProviderPricingPlan | None:
    """
    Return a pricing plan by ID, optionally enforcing provider ownership.

    This selector returns None when no matching record exists.
    """
    queryset = PaymentProviderPricingPlan.objects.select_related(
        "provider",
    ).filter(pk=pricing_plan_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.first()


def payment_provider_pricing_plan_exists(
    *,
    provider_id,
    name: str | None = None,
    code: str | None = None,
    pricing_plan_id=None,
) -> bool:
    """Check whether a provider has a matching pricing plan."""
    queryset = PaymentProviderPricingPlan.objects.filter(
        provider_id=provider_id,
    )

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if code:
        queryset = queryset.filter(code__iexact=code.strip().lower())

    if pricing_plan_id is not None:
        queryset = queryset.exclude(pk=pricing_plan_id)

    return queryset.exists()


def get_payment_provider_pricing_plan_count(
    *,
    provider_id=None,
    status: str | None = None,
    plan_type: str | None = None,
    is_default: bool | None = None,
) -> int:
    """Return the number of pricing plans matching the supplied criteria."""
    queryset = PaymentProviderPricingPlan.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    if plan_type:
        queryset = queryset.filter(plan_type=plan_type)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    return queryset.count()