from datetime import date, datetime
from typing import Any

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)


def get_payment_provider_commission_queryset(
    *,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Return the base payment provider commission queryset.

    The related payment provider is selected by default to avoid additional
    database queries when accessing provider information.
    """
    queryset = PaymentProviderCommission.objects.all()

    if optimize:
        queryset = queryset.select_related("provider")

    return queryset


def get_payment_provider_commission_by_id(
    commission_id: Any,
    *,
    optimize: bool = True,
) -> PaymentProviderCommission | None:
    """Retrieve a payment provider commission by its primary key."""
    if not commission_id:
        return None

    try:
        return get_payment_provider_commission_queryset(
            optimize=optimize,
        ).filter(pk=commission_id).first()
    except (TypeError, ValueError, AttributeError):
        return None


def get_payment_provider_commission_by_code(
    provider_id: Any,
    code: str | None,
    *,
    optimize: bool = True,
) -> PaymentProviderCommission | None:
    """Retrieve a commission by its code within a specific provider."""
    if not provider_id or not isinstance(code, str) or not code.strip():
        return None

    return get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        provider_id=provider_id,
        code__iexact=code.strip(),
    ).first()


def get_payment_provider_commissions(
    *,
    provider_id: Any = None,
    commission_type: str | None = None,
    direction: str | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Retrieve payment provider commissions using optional exact-match filters.

    Results retain the model's configured ordering.
    """
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if commission_type is not None:
        if commission_type not in PaymentProviderCommission.CommissionType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(commission_type=commission_type)

    if direction is not None:
        if direction not in PaymentProviderCommission.Direction.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(direction=direction)

    if calculation_type is not None:
        if calculation_type not in PaymentProviderCommission.CalculationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(calculation_type=calculation_type)

    if application_type is not None:
        if application_type not in PaymentProviderCommission.ApplicationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(application_type=application_type)

    if currency is not None:
        if not isinstance(currency, str) or not currency.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(currency__iexact=currency.strip())

    if country_code is not None:
        if not isinstance(country_code, str) or not country_code.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if payment_method_code is not None:
        if not isinstance(payment_method_code, str) or not payment_method_code.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(
            payment_method_code__iexact=payment_method_code.strip(),
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_active_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve active payment provider commissions."""
    return get_payment_provider_commissions(
        provider_id=provider_id,
        is_active=True,
        optimize=optimize,
    )


def get_inactive_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve inactive payment provider commissions."""
    return get_payment_provider_commissions(
        provider_id=provider_id,
        is_active=False,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_provider(
    provider_id: Any,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions belonging to a specific payment provider."""
    if not provider_id:
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_type(
    commission_type: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions belonging to a particular commission category."""
    if (
        not isinstance(commission_type, str)
        or commission_type not in PaymentProviderCommission.CommissionType.values
    ):
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        commission_type=commission_type,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_direction(
    direction: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions by their financial direction."""
    if (
        not isinstance(direction, str)
        or direction not in PaymentProviderCommission.Direction.values
    ):
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        direction=direction,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_calculation_type(
    calculation_type: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions by their calculation method."""
    if (
        not isinstance(calculation_type, str)
        or calculation_type not in PaymentProviderCommission.CalculationType.values
    ):
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        calculation_type=calculation_type,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_application_type(
    application_type: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions by the transaction category they apply to."""
    if (
        not isinstance(application_type, str)
        or application_type not in PaymentProviderCommission.ApplicationType.values
    ):
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        application_type=application_type,
        is_active=is_active,
        optimize=optimize,
    )


def get_fixed_payment_provider_commissions(
    *,
    provider_id: Any = None,
    currency: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions calculated using a fixed amount."""
    return get_payment_provider_commissions(
        provider_id=provider_id,
        calculation_type=PaymentProviderCommission.CalculationType.FIXED,
        currency=currency,
        is_active=is_active,
        optimize=optimize,
    )


def get_percentage_payment_provider_commissions(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions calculated using a percentage."""
    return get_payment_provider_commissions(
        provider_id=provider_id,
        calculation_type=PaymentProviderCommission.CalculationType.PERCENTAGE,
        is_active=is_active,
        optimize=optimize,
    )


def get_combined_payment_provider_commissions(
    *,
    provider_id: Any = None,
    currency: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions calculated using fixed amounts and percentages."""
    return get_payment_provider_commissions(
        provider_id=provider_id,
        calculation_type=(
            PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
        ),
        currency=currency,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_currency(
    currency: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions denominated in a particular currency."""
    if not isinstance(currency, str) or not currency.strip():
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        currency=currency,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_country(
    country_code: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions restricted to a particular country."""
    if not isinstance(country_code, str) or not country_code.strip():
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        country_code=country_code,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_payment_method(
    payment_method_code: str | None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions restricted to a particular payment method."""
    if (
        not isinstance(payment_method_code, str)
        or not payment_method_code.strip()
    ):
        return PaymentProviderCommission.objects.none()

    return get_payment_provider_commissions(
        provider_id=provider_id,
        payment_method_code=payment_method_code,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_effective_at(
    timestamp: datetime | None = None,
    *,
    provider_id: Any = None,
    is_active: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Retrieve commissions effective at the supplied timestamp.

    A commission without an effective start or end date is treated as
    unbounded on that side of its effective period.
    """
    if timestamp is None:
        timestamp = timezone.now()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        is_active=is_active,
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=timestamp),
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gte=timestamp),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_current_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve active commissions effective at the current time."""
    return get_payment_provider_commissions_effective_at(
        provider_id=provider_id,
        is_active=True,
        optimize=optimize,
    )


def get_scheduled_payment_provider_commissions(
    *,
    timestamp: datetime | None = None,
    provider_id: Any = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve active commissions whose effective start is in the future."""
    if timestamp is None:
        timestamp = timezone.now()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        is_active=True,
        effective_from__gt=timestamp,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_commissions(
    *,
    timestamp: datetime | None = None,
    provider_id: Any = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions whose effective end is earlier than the timestamp."""
    if timestamp is None:
        timestamp = timezone.now()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        effective_until__lt=timestamp,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_commissions_with_metadata(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions with non-empty metadata."""
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).exclude(metadata={})

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commissions_without_metadata(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions with empty metadata."""
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(metadata={})

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def search_payment_provider_commissions(
    search_term: str | None,
    *,
    provider_id: Any = None,
    commission_type: str | None = None,
    direction: str | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Search commissions by identifying, descriptive, and provider fields.

    An empty search term returns an empty queryset rather than all records.
    """
    if not isinstance(search_term, str) or not search_term.strip():
        return PaymentProviderCommission.objects.none()

    term = search_term.strip()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        Q(name__icontains=term)
        | Q(code__icontains=term)
        | Q(description__icontains=term)
        | Q(provider__name__icontains=term)
        | Q(provider__code__icontains=term)
        | Q(payment_method_code__icontains=term)
        | Q(country_code__icontains=term)
        | Q(currency__icontains=term)
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if commission_type is not None:
        if commission_type not in PaymentProviderCommission.CommissionType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(commission_type=commission_type)

    if direction is not None:
        if direction not in PaymentProviderCommission.Direction.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(direction=direction)

    if calculation_type is not None:
        if calculation_type not in PaymentProviderCommission.CalculationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(calculation_type=calculation_type)

    if application_type is not None:
        if application_type not in PaymentProviderCommission.ApplicationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(application_type=application_type)

    if currency is not None:
        if not isinstance(currency, str) or not currency.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(currency__iexact=currency.strip())

    if country_code is not None:
        if not isinstance(country_code, str) or not country_code.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if payment_method_code is not None:
        if (
            not isinstance(payment_method_code, str)
            or not payment_method_code.strip()
        ):
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(
            payment_method_code__iexact=payment_method_code.strip(),
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.distinct()


def filter_payment_provider_commissions(
    *,
    provider_id: Any = None,
    code: str | None = None,
    name: str | None = None,
    commission_type: str | None = None,
    direction: str | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    is_active: bool | None = None,
    fixed_amount_min: Any = None,
    fixed_amount_max: Any = None,
    percentage_min: Any = None,
    percentage_max: Any = None,
    minimum_commission_min: Any = None,
    maximum_commission_max: Any = None,
    transaction_amount_min: Any = None,
    transaction_amount_max: Any = None,
    created_after: date | datetime | None = None,
    created_before: date | datetime | None = None,
    updated_after: date | datetime | None = None,
    updated_before: date | datetime | None = None,
    effective_from_after: datetime | None = None,
    effective_from_before: datetime | None = None,
    effective_until_after: datetime | None = None,
    effective_until_before: datetime | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Filter commissions using optional field and range criteria.

    Invalid choice values, blank exact-match strings, and contradictory
    numeric or date ranges return an empty queryset.
    """
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if code is not None:
        if not isinstance(code, str) or not code.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(code__iexact=code.strip())

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(name__icontains=name.strip())

    if commission_type is not None:
        if commission_type not in PaymentProviderCommission.CommissionType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(commission_type=commission_type)

    if direction is not None:
        if direction not in PaymentProviderCommission.Direction.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(direction=direction)

    if calculation_type is not None:
        if calculation_type not in PaymentProviderCommission.CalculationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(calculation_type=calculation_type)

    if application_type is not None:
        if application_type not in PaymentProviderCommission.ApplicationType.values:
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(application_type=application_type)

    if currency is not None:
        if not isinstance(currency, str) or not currency.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(currency__iexact=currency.strip())

    if country_code is not None:
        if not isinstance(country_code, str) or not country_code.strip():
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if payment_method_code is not None:
        if (
            not isinstance(payment_method_code, str)
            or not payment_method_code.strip()
        ):
            return PaymentProviderCommission.objects.none()

        queryset = queryset.filter(
            payment_method_code__iexact=payment_method_code.strip(),
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    numeric_ranges = (
        (fixed_amount_min, fixed_amount_max, "fixed_amount"),
        (percentage_min, percentage_max, "percentage"),
        (
            minimum_commission_min,
            maximum_commission_max,
            "minimum_commission",
        ),
        (
            transaction_amount_min,
            transaction_amount_max,
            "minimum_transaction_amount",
        ),
    )

    for minimum, maximum, field_name in numeric_ranges:
        if minimum is not None:
            try:
                if minimum < 0:
                    return PaymentProviderCommission.objects.none()
            except TypeError:
                return PaymentProviderCommission.objects.none()

            queryset = queryset.filter(**{f"{field_name}__gte": minimum})

        if maximum is not None:
            try:
                if maximum < 0:
                    return PaymentProviderCommission.objects.none()
            except TypeError:
                return PaymentProviderCommission.objects.none()

            maximum_field = (
                "maximum_commission"
                if field_name == "minimum_commission"
                else (
                    "maximum_transaction_amount"
                    if field_name == "minimum_transaction_amount"
                    else field_name
                )
            )
            queryset = queryset.filter(**{f"{maximum_field}__lte": maximum})

        if minimum is not None and maximum is not None:
            try:
                if minimum > maximum:
                    return PaymentProviderCommission.objects.none()
            except TypeError:
                return PaymentProviderCommission.objects.none()

    if percentage_max is not None and percentage_max > 100:
        return PaymentProviderCommission.objects.none()

    date_ranges = (
        (created_after, created_before, "created_at"),
        (updated_after, updated_before, "updated_at"),
        (effective_from_after, effective_from_before, "effective_from"),
        (effective_until_after, effective_until_before, "effective_until"),
    )

    for start, end, field_name in date_ranges:
        if start is not None:
            queryset = queryset.filter(**{f"{field_name}__gte": start})

        if end is not None:
            queryset = queryset.filter(**{f"{field_name}__lte": end})

        if start is not None and end is not None and start > end:
            return PaymentProviderCommission.objects.none()

    return queryset


def get_payment_provider_commissions_created_in_period(
    start: date | datetime,
    end: date | datetime,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions created within an inclusive date or datetime range."""
    if start is None or end is None or start > end:
        return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        created_at__gte=start,
        created_at__lte=end,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commissions_modified_since(
    timestamp: datetime | None = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions modified since the supplied timestamp."""
    if timestamp is None:
        timestamp = timezone.now()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        updated_at__gte=timestamp,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commissions_by_fixed_amount_range(
    minimum: Any = None,
    maximum: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions within an inclusive fixed-amount range."""
    if minimum is not None:
        try:
            if minimum < 0:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    if maximum is not None:
        try:
            if maximum < 0:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    if minimum is not None and maximum is not None:
        try:
            if minimum > maximum:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if minimum is not None:
        queryset = queryset.filter(fixed_amount__gte=minimum)

    if maximum is not None:
        queryset = queryset.filter(fixed_amount__lte=maximum)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commissions_by_percentage_range(
    minimum: Any = None,
    maximum: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions within an inclusive percentage range."""
    if minimum is not None:
        try:
            if minimum < 0:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    if maximum is not None:
        try:
            if maximum < 0 or maximum > 100:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    if minimum is not None and maximum is not None:
        try:
            if minimum > maximum:
                return PaymentProviderCommission.objects.none()
        except TypeError:
            return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if minimum is not None:
        queryset = queryset.filter(percentage__gte=minimum)

    if maximum is not None:
        queryset = queryset.filter(percentage__lte=maximum)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commissions_by_transaction_amount(
    amount: Any,
    *,
    provider_id: Any = None,
    is_active: bool | None = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Retrieve commissions whose configured transaction range includes amount.

    Null minimum and maximum values are treated as unbounded.
    """
    if amount is None:
        return PaymentProviderCommission.objects.none()

    try:
        if amount < 0:
            return PaymentProviderCommission.objects.none()
    except TypeError:
        return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        Q(minimum_transaction_amount__isnull=True)
        | Q(minimum_transaction_amount__lte=amount),
    ).filter(
        Q(maximum_transaction_amount__isnull=True)
        | Q(maximum_transaction_amount__gte=amount),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_commission_choices(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[tuple[Any, str]]:
    """Return commission identifier and display-name pairs."""
    queryset = PaymentProviderCommission.objects.filter(
        is_active=is_active,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return list(queryset.values_list("id", "name"))


def get_payment_provider_commission_codes(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[str]:
    """Return commission codes for the requested provider and active state."""
    queryset = PaymentProviderCommission.objects.filter(
        is_active=is_active,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return list(queryset.values_list("code", flat=True))


def get_payment_provider_commission_names(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[str]:
    """Return commission names for the requested provider and active state."""
    queryset = PaymentProviderCommission.objects.filter(
        is_active=is_active,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return list(queryset.values_list("name", flat=True))


def get_payment_provider_commission_ids(
    *,
    provider_id: Any = None,
    commission_type: str | None = None,
    is_active: bool | None = None,
) -> list[Any]:
    """Return commission primary keys matching the supplied filters."""
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if commission_type is not None:
        if commission_type not in PaymentProviderCommission.CommissionType.values:
            return []

        queryset = queryset.filter(commission_type=commission_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return list(queryset.values_list("id", flat=True))


def get_payment_provider_commission_count(
    *,
    provider_id: Any = None,
    commission_type: str | None = None,
    direction: str | None = None,
    calculation_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    is_active: bool | None = None,
) -> int:
    """Return the number of commissions matching the supplied filters."""
    queryset = get_payment_provider_commissions(
        provider_id=provider_id,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        currency=currency,
        is_active=is_active,
        optimize=False,
    )

    return queryset.count()


def get_payment_provider_commission_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> dict[str, int]:
    """
    Return aggregate payment provider commission counts.

    When inactive commissions are excluded, all statistics are calculated
    from active commissions only.
    """
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    aggregates = queryset.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
        transaction=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.TRANSACTION),
        ),
        referral=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.REFERRAL),
        ),
        partner=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.PARTNER),
        ),
        affiliate=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.AFFILIATE),
        ),
        settlement=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.SETTLEMENT),
        ),
        processing=Count(
            "id",
            filter=Q(commission_type=PaymentProviderCommission.CommissionType.PROCESSING),
        ),
        earned=Count(
            "id",
            filter=Q(direction=PaymentProviderCommission.Direction.EARNED),
        ),
        charged=Count(
            "id",
            filter=Q(direction=PaymentProviderCommission.Direction.CHARGED),
        ),
        shared=Count(
            "id",
            filter=Q(direction=PaymentProviderCommission.Direction.SHARED),
        ),
        fixed=Count(
            "id",
            filter=Q(calculation_type=PaymentProviderCommission.CalculationType.FIXED),
        ),
        percentage=Count(
            "id",
            filter=Q(
                calculation_type=PaymentProviderCommission.CalculationType.PERCENTAGE,
            ),
        ),
        fixed_and_percentage=Count(
            "id",
            filter=Q(
                calculation_type=(
                    PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
                ),
            ),
        ),
    )

    return {
        key: value or 0
        for key, value in aggregates.items()
    }


def get_payment_provider_commission_type_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return commission counts grouped by commission type.

    Each row contains commission_type and commission_count.
    """
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.values("commission_type")
        .annotate(commission_count=Count("id"))
        .order_by("commission_type")
    )


def get_payment_provider_commission_direction_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return commission counts grouped by direction.

    Each row contains direction and commission_count.
    """
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.values("direction")
        .annotate(commission_count=Count("id"))
        .order_by("direction")
    )


def get_payment_provider_commission_calculation_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return commission counts grouped by calculation type.

    Each row contains calculation_type and commission_count.
    """
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.values("calculation_type")
        .annotate(commission_count=Count("id"))
        .order_by("calculation_type")
    )


def get_payment_provider_commission_currency_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return commission counts grouped by currency.

    Each row contains currency and commission_count.
    """
    queryset = PaymentProviderCommission.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return (
        queryset.exclude(currency="")
        .values("currency")
        .annotate(commission_count=Count("id"))
        .order_by("currency")
    )


def payment_provider_commission_exists_by_id(
    commission_id: Any,
) -> bool:
    """Check whether a commission exists by primary key."""
    if not commission_id:
        return False

    try:
        return PaymentProviderCommission.objects.filter(
            pk=commission_id,
        ).exists()
    except (TypeError, ValueError, AttributeError):
        return False


def payment_provider_commission_exists_by_code(
    provider_id: Any,
    code: str | None,
) -> bool:
    """Check whether a commission code exists for a specific provider."""
    if not provider_id or not isinstance(code, str) or not code.strip():
        return False

    return PaymentProviderCommission.objects.filter(
        provider_id=provider_id,
        code__iexact=code.strip(),
    ).exists()


def payment_provider_commission_exists_by_name(
    provider_id: Any,
    name: str | None,
) -> bool:
    """Check whether a commission name exists for a specific provider."""
    if not provider_id or not isinstance(name, str) or not name.strip():
        return False

    return PaymentProviderCommission.objects.filter(
        provider_id=provider_id,
        name__iexact=name.strip(),
    ).exists()


def payment_provider_commission_exists_by_identifier(
    *,
    commission_id: Any = None,
    provider_id: Any = None,
    code: str | None = None,
) -> bool:
    """
    Check whether a commission exists by primary key or provider/code.

    When both identifier forms are supplied, either matching record satisfies
    the existence check.
    """
    query = Q()

    if commission_id:
        query |= Q(pk=commission_id)

    if provider_id and isinstance(code, str) and code.strip():
        query |= Q(
            provider_id=provider_id,
            code__iexact=code.strip(),
        )

    if not query:
        return False

    try:
        return PaymentProviderCommission.objects.filter(query).exists()
    except (TypeError, ValueError, AttributeError):
        return False


def get_payment_provider_commission_or_none(
    identifier: Any,
    *,
    lookup_field: str = "id",
    provider_id: Any = None,
    optimize: bool = True,
) -> PaymentProviderCommission | None:
    """
    Retrieve a commission using a supported identifier field.

    Supported lookup fields are id, pk, and code. Code lookup requires
    a provider identifier because commission codes are unique per provider.
    Invalid identifiers and unsupported lookup fields return None.
    """
    if identifier is None:
        return None

    if lookup_field in {"id", "pk"}:
        return get_payment_provider_commission_by_id(
            identifier,
            optimize=optimize,
        )

    if lookup_field == "code":
        return get_payment_provider_commission_by_code(
            provider_id,
            identifier,
            optimize=optimize,
        )

    return None


def get_payment_provider_commissions_for_application(
    *,
    provider_id: Any,
    transaction_amount: Any,
    currency: str,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    application_type: str | None = None,
    direction: str | None = None,
    timestamp: datetime | None = None,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """
    Retrieve active commissions applicable to a payment transaction.

    The transaction amount must fall within the configured bounds. Currency,
    country, payment method, application type, and direction are applied when
    supplied. Commissions with no country or payment method restriction are
    treated as generally applicable for those dimensions.

    The caller remains responsible for evaluating the actual commission
    calculation and resolving any business-specific precedence rules.
    """
    if not provider_id:
        return PaymentProviderCommission.objects.none()

    if transaction_amount is None or not isinstance(currency, str):
        return PaymentProviderCommission.objects.none()

    if not currency.strip():
        return PaymentProviderCommission.objects.none()

    try:
        if transaction_amount < 0:
            return PaymentProviderCommission.objects.none()
    except TypeError:
        return PaymentProviderCommission.objects.none()

    if application_type is not None:
        if application_type not in PaymentProviderCommission.ApplicationType.values:
            return PaymentProviderCommission.objects.none()

    if direction is not None:
        if direction not in PaymentProviderCommission.Direction.values:
            return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commissions_effective_at(
        timestamp=timestamp,
        provider_id=provider_id,
        is_active=True,
        optimize=optimize,
    ).filter(
        Q(currency__iexact=currency.strip())
        | Q(
            calculation_type=PaymentProviderCommission.CalculationType.PERCENTAGE,
            currency="",
        ),
    ).filter(
        Q(minimum_transaction_amount__isnull=True)
        | Q(minimum_transaction_amount__lte=transaction_amount),
    ).filter(
        Q(maximum_transaction_amount__isnull=True)
        | Q(maximum_transaction_amount__gte=transaction_amount),
    ).filter(
        Q(country_code="")
        | Q(country_code__iexact=(country_code or "").strip()),
    ).filter(
        Q(payment_method_code="")
        | Q(payment_method_code__iexact=(payment_method_code or "").strip()),
    )

    if application_type is not None:
        queryset = queryset.filter(
            Q(application_type=PaymentProviderCommission.ApplicationType.ALL)
            | Q(application_type=application_type),
        )

    if direction is not None:
        queryset = queryset.filter(direction=direction)

    return queryset


def get_payment_provider_commissions_for_management(
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions for administrative management."""
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_commissions_for_export(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commission records suitable for data export."""
    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_commissions_by_identifiers(
    identifiers: list[Any] | tuple[Any, ...] | set[Any],
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions matching a collection of primary keys."""
    if isinstance(identifiers, (str, bytes)):
        return PaymentProviderCommission.objects.none()

    try:
        identifiers = list(identifiers)
    except TypeError:
        return PaymentProviderCommission.objects.none()

    if not identifiers:
        return PaymentProviderCommission.objects.none()

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(pk__in=identifiers)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_commissions_by_codes(
    codes: list[str] | tuple[str, ...] | set[str],
    *,
    provider_id: Any,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions matching a collection of codes for one provider."""
    if not provider_id or isinstance(codes, (str, bytes)):
        return PaymentProviderCommission.objects.none()

    try:
        normalized_codes = [
            code.strip()
            for code in codes
            if isinstance(code, str) and code.strip()
        ]
    except TypeError:
        return PaymentProviderCommission.objects.none()

    if not normalized_codes:
        return PaymentProviderCommission.objects.none()

    query = Q()

    for code in normalized_codes:
        query |= Q(code__iexact=code)

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(
        provider_id=provider_id,
    ).filter(
        query,
    )

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()


def get_payment_provider_commissions_by_names(
    names: list[str] | tuple[str, ...] | set[str],
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
) -> QuerySet[PaymentProviderCommission]:
    """Retrieve commissions matching a collection of names."""
    if isinstance(names, (str, bytes)):
        return PaymentProviderCommission.objects.none()

    try:
        normalized_names = [
            name.strip()
            for name in names
            if isinstance(name, str) and name.strip()
        ]
    except TypeError:
        return PaymentProviderCommission.objects.none()

    if not normalized_names:
        return PaymentProviderCommission.objects.none()

    query = Q()

    for name in normalized_names:
        query |= Q(name__iexact=name)

    queryset = get_payment_provider_commission_queryset(
        optimize=optimize,
    ).filter(query)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.distinct()