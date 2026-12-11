from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)


def get_payment_provider_fee_rule_queryset(
    *,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """
    Return the base queryset for payment provider fee rules.

    The related fee and provider are selected by default to avoid additional
    queries when rule representations access those objects.
    """
    queryset = PaymentProviderFeeRule.objects.all()

    if select_related:
        queryset = queryset.select_related(*select_related)

    if prefetch_related:
        queryset = queryset.prefetch_related(*prefetch_related)

    return queryset


def filter_payment_provider_fee_rules(
    *,
    fee_id=None,
    fee_ids=None,
    provider_id=None,
    provider_ids=None,
    name: str | None = None,
    name_contains: str | None = None,
    code: str | None = None,
    rule_type: str | None = None,
    rule_types: tuple[str, ...] | list[str] | None = None,
    action_type: str | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    priority: int | None = None,
    minimum_priority: int | None = None,
    maximum_priority: int | None = None,
    is_active: bool | None = None,
    effective_at=None,
    include_expired: bool = True,
    metadata_filters: dict | None = None,
    condition_filters: dict | None = None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """
    Filter fee rules using optional fee, provider, and transaction criteria.

    When effective_at is supplied, rules outside their effective period are
    excluded. Missing effective boundaries are treated as open-ended.
    """
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if fee_ids is not None:
        queryset = queryset.filter(fee_id__in=fee_ids)

    if provider_id is not None:
        queryset = queryset.filter(fee__provider_id=provider_id)

    if provider_ids is not None:
        queryset = queryset.filter(fee__provider_id__in=provider_ids)

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if name_contains:
        queryset = queryset.filter(name__icontains=name_contains.strip())

    if code:
        queryset = queryset.filter(code__iexact=code.strip())

    if rule_type:
        queryset = queryset.filter(rule_type=rule_type)

    if rule_types is not None:
        queryset = queryset.filter(rule_type__in=rule_types)

    if action_type:
        queryset = queryset.filter(action_type=action_type)

    if calculation_type:
        queryset = queryset.filter(calculation_type=calculation_type)

    if application_type:
        queryset = queryset.filter(application_type=application_type)

    if currency:
        queryset = queryset.filter(currency__iexact=currency.strip())

    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if payment_method_code:
        queryset = queryset.filter(
            payment_method_code__iexact=payment_method_code.strip()
        )

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if minimum_priority is not None:
        queryset = queryset.filter(priority__gte=minimum_priority)

    if maximum_priority is not None:
        queryset = queryset.filter(priority__lte=maximum_priority)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=effective_at)
        ).filter(
            Q(effective_until__isnull=True)
            | Q(effective_until__gte=effective_at)
        )

        if not include_expired:
            queryset = queryset.filter(is_active=True)

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(**{f"metadata__{key}": value})

    if condition_filters:
        for key, value in condition_filters.items():
            queryset = queryset.filter(**{f"conditions__{key}": value})

    return queryset.order_by("fee_id", "priority", "name").distinct()


def get_payment_provider_fee_rule(
    *,
    rule_id,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFeeRule | None:
    """Return a fee rule by its primary key, if it exists."""
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )
    return queryset.filter(pk=rule_id).first()


def get_payment_provider_fee_rule_by_id(
    rule_id,
    *,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFeeRule | None:
    """Return a fee rule by its primary key."""
    return get_payment_provider_fee_rule(
        rule_id=rule_id,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_provider_fee_rule_by_code(
    *,
    fee_id,
    code: str,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
) -> PaymentProviderFeeRule | None:
    """Return a fee rule matching a fee and exact code."""
    if not code or not code.strip():
        return None

    return get_payment_provider_fee_rule_queryset(
        select_related=select_related,
    ).filter(
        fee_id=fee_id,
        code__iexact=code.strip(),
    ).first()


def get_payment_provider_fee_rule_by_name(
    *,
    fee_id,
    name: str,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
) -> PaymentProviderFeeRule | None:
    """Return a fee rule matching a fee and exact name."""
    if not name or not name.strip():
        return None

    return get_payment_provider_fee_rule_queryset(
        select_related=select_related,
    ).filter(
        fee_id=fee_id,
        name__iexact=name.strip(),
    ).first()


def get_payment_provider_fee_rule_by_provider_and_id(
    *,
    provider_id,
    rule_id,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
) -> PaymentProviderFeeRule | None:
    """Return a rule only when its associated fee belongs to the provider."""
    return get_payment_provider_fee_rule_queryset(
        select_related=select_related,
    ).filter(
        fee__provider_id=provider_id,
        pk=rule_id,
    ).first()


def get_payment_provider_fee_rules_by_fee(
    *,
    fee_id,
    rule_type: str | None = None,
    action_type: str | None = None,
    is_active: bool | None = None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """Return rules belonging to a specific payment provider fee."""
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(fee_id=fee_id)

    if rule_type:
        queryset = queryset.filter(rule_type=rule_type)

    if action_type:
        queryset = queryset.filter(action_type=action_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by("priority", "name")


def get_payment_provider_fee_rules_by_provider(
    *,
    provider_id,
    fee_id=None,
    is_active: bool | None = None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """Return fee rules belonging to fees owned by a specific provider."""
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(fee__provider_id=provider_id)

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by("fee_id", "priority", "name")


def get_active_payment_provider_fee_rules(
    *,
    fee_id=None,
    provider_id=None,
    rule_type: str | None = None,
    action_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    at=None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """
    Return active fee rules effective at the supplied time.

    If no time is supplied, the current time is used. Missing effective
    boundaries are treated as open-ended.
    """
    effective_at = at or timezone.now()

    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(
        is_active=True,
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=effective_at)
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gte=effective_at)
    )

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if provider_id is not None:
        queryset = queryset.filter(fee__provider_id=provider_id)

    if rule_type:
        queryset = queryset.filter(rule_type=rule_type)

    if action_type:
        queryset = queryset.filter(action_type=action_type)

    if application_type:
        queryset = queryset.filter(application_type=application_type)

    if currency:
        queryset = queryset.filter(currency__iexact=currency.strip())

    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if payment_method_code:
        queryset = queryset.filter(
            payment_method_code__iexact=payment_method_code.strip()
        )

    return queryset.order_by("fee_id", "priority", "name")


def get_payment_provider_fee_rules_by_ids(
    *,
    rule_ids,
    fee_id=None,
    provider_id=None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> QuerySet[PaymentProviderFeeRule]:
    """Return fee rules matching a collection of primary keys."""
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    ).filter(pk__in=rule_ids)

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if provider_id is not None:
        queryset = queryset.filter(fee__provider_id=provider_id)

    return queryset.order_by("fee_id", "priority", "name")


def get_payment_provider_fee_rules_for_evaluation(
    *,
    fee_id,
    at=None,
    transaction_amount=None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    application_type: str | None = None,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
) -> QuerySet[PaymentProviderFeeRule]:
    """
    Return active, effective rules for a fee that match supplied transaction
    characteristics.

    Optional transaction characteristics only restrict rules when supplied.
    Blank currency, country, and payment method values are treated as
    unrestricted. Application type ALL is also treated as unrestricted.
    """
    effective_at = at or timezone.now()

    queryset = get_payment_provider_fee_rule_queryset(
        select_related=select_related,
    ).filter(
        fee_id=fee_id,
        is_active=True,
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=effective_at)
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gte=effective_at)
    )

    if transaction_amount is not None:
        queryset = queryset.filter(
            Q(minimum_transaction_amount__isnull=True)
            | Q(minimum_transaction_amount__lte=transaction_amount)
        ).filter(
            Q(maximum_transaction_amount__isnull=True)
            | Q(maximum_transaction_amount__gte=transaction_amount)
        )

    if currency:
        queryset = queryset.filter(
            Q(currency="")
            | Q(currency__iexact=currency.strip())
        )

    if country_code:
        queryset = queryset.filter(
            Q(country_code="")
            | Q(country_code__iexact=country_code.strip())
        )

    if payment_method_code:
        queryset = queryset.filter(
            Q(payment_method_code="")
            | Q(payment_method_code__iexact=payment_method_code.strip())
        )

    if application_type:
        queryset = queryset.filter(
            Q(application_type="ALL")
            | Q(application_type=application_type)
        )

    return queryset.order_by("priority", "name")


def get_payment_provider_fee_rule_or_none(
    *,
    rule_id,
    fee_id=None,
    provider_id=None,
) -> PaymentProviderFeeRule | None:
    """
    Return a rule by ID, optionally enforcing fee and provider ownership.

    Returns None when no matching rule exists.
    """
    queryset = PaymentProviderFeeRule.objects.select_related(
        "fee",
        "fee__provider",
    ).filter(pk=rule_id)

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if provider_id is not None:
        queryset = queryset.filter(fee__provider_id=provider_id)

    return queryset.first()


def payment_provider_fee_rule_exists(
    *,
    fee_id,
    code: str | None = None,
    name: str | None = None,
    rule_id=None,
) -> bool:
    """Check whether a fee has a matching rule code or name."""
    queryset = PaymentProviderFeeRule.objects.filter(fee_id=fee_id)

    if code:
        queryset = queryset.filter(code__iexact=code.strip())

    if name:
        queryset = queryset.filter(name__iexact=name.strip())

    if rule_id is not None:
        queryset = queryset.exclude(pk=rule_id)

    return queryset.exists()


def get_payment_provider_fee_rule_count(
    *,
    fee_id=None,
    provider_id=None,
    rule_type: str | None = None,
    action_type: str | None = None,
    is_active: bool | None = None,
) -> int:
    """Return the number of fee rules matching the supplied criteria."""
    queryset = PaymentProviderFeeRule.objects.all()

    if fee_id is not None:
        queryset = queryset.filter(fee_id=fee_id)

    if provider_id is not None:
        queryset = queryset.filter(fee__provider_id=provider_id)

    if rule_type:
        queryset = queryset.filter(rule_type=rule_type)

    if action_type:
        queryset = queryset.filter(action_type=action_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.count()