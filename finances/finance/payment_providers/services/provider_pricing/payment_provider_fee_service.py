from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_selector import (
    filter_payment_provider_fees,
    get_active_payment_provider_fees,
    get_payment_provider_fee,
    get_payment_provider_fee_by_name,
    get_payment_provider_fee_by_provider_and_id,
    get_payment_provider_fee_or_none,
    get_payment_provider_fees_by_ids,
    get_payment_provider_fees_by_pricing_plan,
    get_payment_provider_fees_by_provider,
    payment_provider_fee_exists,
)


_FEE_QUANTUM = Decimal("0.0001")
_ZERO = Decimal("0")


def _to_decimal(value, *, field_name: str) -> Decimal:
    """Convert a numeric value to Decimal without introducing float errors."""
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(
            {field_name: _("A valid decimal value is required.")}
        ) from None

    if not result.is_finite():
        raise ValidationError(
            {field_name: _("The value must be a finite decimal number.")}
        )

    return result


def _validate_fee_provider_name(
    *,
    provider_id,
    name: str,
    fee_id=None,
) -> None:
    """Ensure a provider does not already have another fee with this name."""
    if not name or not name.strip():
        raise ValidationError({"name": _("Fee name cannot be empty.")})

    if payment_provider_fee_exists(
        provider_id=provider_id,
        name=name,
        fee_id=fee_id,
    ):
        raise ValidationError(
            {"name": _("A fee with this name already exists for this provider.")}
        )


def _validate_fee_instance(fee: PaymentProviderFee) -> PaymentProviderFee:
    """Run model validation and return the validated fee instance."""
    fee.full_clean()
    return fee


@transaction.atomic
def create_payment_provider_fee(
    *,
    provider,
    name: str,
    fixed_amount=Decimal("0"),
    percentage=Decimal("0"),
    calculation_type: str = PaymentProviderFee.CalculationType.FIXED,
    fee_type: str = PaymentProviderFee.FeeType.TRANSACTION,
    application_type: str = PaymentProviderFee.ApplicationType.ALL,
    currency: str = "",
    description: str = "",
    minimum_fee=None,
    maximum_fee=None,
    is_active: bool = True,
    effective_from=None,
    effective_until=None,
    metadata: dict | None = None,
) -> PaymentProviderFee:
    """
    Create a validated payment provider fee.

    All fee configuration is validated by the model before persistence.
    """
    _validate_fee_provider_name(
        provider_id=provider.pk,
        name=name,
    )

    fee = PaymentProviderFee(
        provider=provider,
        name=name,
        description=description,
        fee_type=fee_type,
        calculation_type=calculation_type,
        application_type=application_type,
        fixed_amount=fixed_amount,
        percentage=percentage,
        currency=currency,
        minimum_fee=minimum_fee,
        maximum_fee=maximum_fee,
        is_active=is_active,
        effective_from=effective_from,
        effective_until=effective_until,
        metadata={} if metadata is None else metadata,
    )

    _validate_fee_instance(fee)
    fee.save()

    return fee


@transaction.atomic
def update_payment_provider_fee(
    *,
    fee: PaymentProviderFee,
    **changes,
) -> PaymentProviderFee:
    """
    Update a payment provider fee using explicitly supplied field values.

    The provider can be changed, but the resulting provider/name combination
    must remain unique. Primary keys and timestamps cannot be modified.
    """
    if not isinstance(fee, PaymentProviderFee):
        raise ValidationError(
            {"fee": _("A valid payment provider fee instance is required.")}
        )

    allowed_fields = {
        "provider",
        "name",
        "description",
        "fee_type",
        "calculation_type",
        "application_type",
        "fixed_amount",
        "percentage",
        "currency",
        "minimum_fee",
        "maximum_fee",
        "is_active",
        "effective_from",
        "effective_until",
        "metadata",
    }

    unknown_fields = set(changes) - allowed_fields
    if unknown_fields:
        raise ValidationError(
            {
                field: _("This field cannot be updated through this service.")
                for field in sorted(unknown_fields)
            }
        )

    if not changes:
        return fee

    for field, value in changes.items():
        setattr(fee, field, value)

    _validate_fee_provider_name(
        provider_id=fee.provider_id,
        name=fee.name,
        fee_id=fee.pk,
    )

    _validate_fee_instance(fee)
    fee.save()

    return fee


@transaction.atomic
def activate_payment_provider_fee(
    *,
    fee: PaymentProviderFee,
) -> PaymentProviderFee:
    """Activate a payment provider fee after validating its configuration."""
    if not isinstance(fee, PaymentProviderFee):
        raise ValidationError(
            {"fee": _("A valid payment provider fee instance is required.")}
        )

    fee.is_active = True
    _validate_fee_instance(fee)
    fee.save(update_fields=None)

    return fee


@transaction.atomic
def deactivate_payment_provider_fee(
    *,
    fee: PaymentProviderFee,
) -> PaymentProviderFee:
    """Deactivate a payment provider fee."""
    if not isinstance(fee, PaymentProviderFee):
        raise ValidationError(
            {"fee": _("A valid payment provider fee instance is required.")}
        )

    fee.is_active = False
    fee.save(update_fields=None)

    return fee


@transaction.atomic
def delete_payment_provider_fee(
    *,
    fee: PaymentProviderFee,
) -> tuple[int, dict]:
    """Delete a payment provider fee and return Django's deletion result."""
    if not isinstance(fee, PaymentProviderFee):
        raise ValidationError(
            {"fee": _("A valid payment provider fee instance is required.")}
        )

    return fee.delete()


def calculate_payment_provider_fee(
    *,
    fee: PaymentProviderFee,
    transaction_amount,
    at=None,
    transaction_currency: str | None = None,
) -> Decimal:
    """
    Calculate the fee for a transaction.

    The percentage component is calculated against the transaction amount.
    Minimum and maximum fee limits are applied to the calculated result.
    The result is rounded to the model's four-decimal monetary precision.

    A fixed component can only be applied when the transaction currency
    matches the fee currency.
    """
    if not isinstance(fee, PaymentProviderFee):
        raise ValidationError(
            {"fee": _("A valid payment provider fee instance is required.")}
        )

    amount = _to_decimal(
        transaction_amount,
        field_name="transaction_amount",
    )

    if amount <= _ZERO:
        raise ValidationError(
            {"transaction_amount": _("Transaction amount must be greater than zero.")}
        )

    if not fee.is_active:
        raise ValidationError(
            {"fee": _("An inactive payment provider fee cannot be applied.")}
        )

    effective_at = at or timezone.now()

    if fee.effective_from is not None and fee.effective_from > effective_at:
        raise ValidationError(
            {"fee": _("This payment provider fee is not yet effective.")}
        )

    if fee.effective_until is not None and fee.effective_until < effective_at:
        raise ValidationError(
            {"fee": _("This payment provider fee has expired.")}
        )

    calculation_type = fee.calculation_type
    fixed_component = _ZERO
    percentage_component = _ZERO

    if calculation_type in (
        PaymentProviderFee.CalculationType.FIXED,
        PaymentProviderFee.CalculationType.FIXED_AND_PERCENTAGE,
    ):
        if (
            transaction_currency is not None
            and transaction_currency.strip().upper() != fee.currency.upper()
        ):
            raise ValidationError(
                {
                    "transaction_currency": _(
                        "Transaction currency must match the fee currency."
                    )
                }
            )

        fixed_component = fee.fixed_amount

    if calculation_type in (
        PaymentProviderFee.CalculationType.PERCENTAGE,
        PaymentProviderFee.CalculationType.FIXED_AND_PERCENTAGE,
    ):
        percentage_component = (
            amount * fee.percentage / Decimal("100")
        )

    calculated_fee = fixed_component + percentage_component

    if fee.minimum_fee is not None:
        calculated_fee = max(calculated_fee, fee.minimum_fee)

    if fee.maximum_fee is not None:
        calculated_fee = min(calculated_fee, fee.maximum_fee)

    return calculated_fee.quantize(
        _FEE_QUANTUM,
        rounding=ROUND_HALF_UP,
    )


def get_payment_provider_fee_by_id(
    *,
    fee_id,
    select_related: tuple[str, ...] = ("provider",),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFee | None:
    """Retrieve a payment provider fee by its primary key."""
    return get_payment_provider_fee(
        fee_id=fee_id,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def get_payment_provider_fee_for_provider(
    *,
    provider_id,
    fee_id,
) -> PaymentProviderFee | None:
    """Retrieve a fee only when it belongs to the specified provider."""
    return get_payment_provider_fee_by_provider_and_id(
        provider_id=provider_id,
        fee_id=fee_id,
    )


def get_payment_provider_fee_by_provider_and_name(
    *,
    provider_id,
    name: str,
) -> PaymentProviderFee | None:
    """Retrieve a provider fee using its exact, case-insensitive name."""
    return get_payment_provider_fee_by_name(
        provider_id=provider_id,
        name=name,
    )


def get_payment_provider_fees(
    **filters,
):
    """Retrieve payment provider fees matching the supplied filter criteria."""
    return filter_payment_provider_fees(**filters)


def get_provider_payment_fees(
    *,
    provider_id,
    is_active: bool | None = None,
):
    """Retrieve all fees belonging to a provider."""
    return get_payment_provider_fees_by_provider(
        provider_id=provider_id,
        is_active=is_active,
    )


def get_active_provider_payment_fees(
    *,
    provider_id=None,
    fee_type: str | None = None,
    application_type: str | None = None,
    currency: str | None = None,
    at=None,
):
    """Retrieve active provider fees effective at the specified time."""
    return get_active_payment_provider_fees(
        provider_id=provider_id,
        fee_type=fee_type,
        application_type=application_type,
        currency=currency,
        at=at,
    )


def get_payment_provider_fees_by_primary_keys(
    *,
    fee_ids,
    provider_id=None,
):
    """Retrieve a collection of fees, optionally restricted to one provider."""
    return get_payment_provider_fees_by_ids(
        fee_ids=fee_ids,
        provider_id=provider_id,
    )


def get_payment_provider_fees_for_plan(
    *,
    pricing_plan_id,
    provider_id=None,
):
    """Retrieve fees assigned to a pricing plan."""
    return get_payment_provider_fees_by_pricing_plan(
        pricing_plan_id=pricing_plan_id,
        provider_id=provider_id,
    )


def get_payment_provider_fee_or_none_by_id(
    *,
    fee_id,
    provider_id=None,
) -> PaymentProviderFee | None:
    """Retrieve a fee by ID, optionally enforcing provider ownership."""
    return get_payment_provider_fee_or_none(
        fee_id=fee_id,
        provider_id=provider_id,
    )


def payment_provider_fee_name_exists(
    *,
    provider_id,
    name: str | None = None,
    exclude_fee_id=None,
) -> bool:
    """Check whether a provider already has a fee with the supplied name."""
    return payment_provider_fee_exists(
        provider_id=provider_id,
        name=name,
        fee_id=exclude_fee_id,
    )