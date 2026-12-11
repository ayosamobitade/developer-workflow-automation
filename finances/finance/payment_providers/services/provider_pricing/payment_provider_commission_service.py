from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)
from core.finance.payment_providers.selectors.provider_pricing import (
    payment_provider_commission_selector as commission_selectors,
)


def _raise_integrity_error(error: IntegrityError) -> None:
    raise ValidationError(
        {
            "code": (
                "A commission with this code already exists for this "
                "payment provider, or the requested change violates a "
                "database constraint."
            )
        }
    ) from error


def _get_commission_or_raise(
    commission_id: Any,
) -> PaymentProviderCommission:
    commission = commission_selectors.get_payment_provider_commission_by_id(
        commission_id,
    )

    if commission is None:
        raise ValidationError(
            {"commission_id": "Payment provider commission does not exist."}
        )

    return commission


def _validate_provider_id(provider_id: Any) -> None:
    if not provider_id:
        raise ValidationError(
            {"provider": "A payment provider is required."}
        )


@transaction.atomic
def create_payment_provider_commission(
    *,
    provider: Any = None,
    provider_id: Any = None,
    name: str,
    code: str,
    commission_type: str = PaymentProviderCommission.CommissionType.TRANSACTION,
    direction: str = PaymentProviderCommission.Direction.EARNED,
    calculation_type: str = PaymentProviderCommission.CalculationType.FIXED,
    application_type: str = PaymentProviderCommission.ApplicationType.ALL,
    fixed_amount: Decimal | int | str = Decimal("0"),
    percentage: Decimal | int | str = Decimal("0"),
    currency: str = "",
    description: str = "",
    minimum_commission: Decimal | int | str | None = None,
    maximum_commission: Decimal | int | str | None = None,
    minimum_transaction_amount: Decimal | int | str | None = None,
    maximum_transaction_amount: Decimal | int | str | None = None,
    country_code: str = "",
    payment_method_code: str = "",
    is_active: bool = True,
    effective_from: Any = None,
    effective_until: Any = None,
    metadata: dict | None = None,
    **extra_fields: Any,
) -> PaymentProviderCommission:
    """
    Create and validate a payment provider commission.

    The provider can be supplied as a model instance or through provider_id.
    Model validation is performed by the model's save method.
    """
    if extra_fields:
        raise ValidationError(
            {
                field: "Unsupported payment provider commission field."
                for field in extra_fields
            }
        )

    if provider is None and provider_id is None:
        raise ValidationError(
            {"provider": "A payment provider is required."}
        )

    if provider is not None and provider_id is not None:
        if provider.pk != provider_id:
            raise ValidationError(
                {"provider": "The provider and provider_id values do not match."}
            )

    commission = PaymentProviderCommission(
        provider=provider,
        provider_id=provider_id if provider is None else None,
        name=name,
        code=code,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        fixed_amount=fixed_amount,
        percentage=percentage,
        currency=currency,
        description=description,
        minimum_commission=minimum_commission,
        maximum_commission=maximum_commission,
        minimum_transaction_amount=minimum_transaction_amount,
        maximum_transaction_amount=maximum_transaction_amount,
        country_code=country_code,
        payment_method_code=payment_method_code,
        is_active=is_active,
        effective_from=effective_from,
        effective_until=effective_until,
        metadata={} if metadata is None else metadata,
    )

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def update_payment_provider_commission(
    commission_id: Any,
    **validated_data: Any,
) -> PaymentProviderCommission:
    """
    Update a commission and validate all resulting field values.

    Only concrete editable model fields are accepted. The primary key and
    automatically managed timestamps cannot be changed through this service.
    """
    commission = _get_commission_or_raise(commission_id)

    allowed_fields = {
        "provider",
        "provider_id",
        "name",
        "code",
        "description",
        "commission_type",
        "direction",
        "calculation_type",
        "application_type",
        "fixed_amount",
        "percentage",
        "currency",
        "minimum_commission",
        "maximum_commission",
        "minimum_transaction_amount",
        "maximum_transaction_amount",
        "country_code",
        "payment_method_code",
        "is_active",
        "effective_from",
        "effective_until",
        "metadata",
    }

    unsupported_fields = set(validated_data) - allowed_fields
    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be updated through this service."
                for field in sorted(unsupported_fields)
            }
        )

    if "provider" in validated_data and "provider_id" in validated_data:
        provider = validated_data["provider"]
        provider_id = validated_data["provider_id"]

        if provider is not None and provider.pk != provider_id:
            raise ValidationError(
                {"provider": "The provider and provider_id values do not match."}
            )

    for field, value in validated_data.items():
        setattr(commission, field, value)

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def update_payment_provider_commission_fields(
    commission_id: Any,
    *,
    fields: dict[str, Any],
) -> PaymentProviderCommission:
    """Update a commission using an explicit dictionary of field values."""
    if not isinstance(fields, dict):
        raise ValidationError(
            {"fields": "Commission update fields must be provided as a dictionary."}
        )

    if not fields:
        raise ValidationError(
            {"fields": "At least one field must be provided for an update."}
        )

    return update_payment_provider_commission(
        commission_id,
        **fields,
    )


@transaction.atomic
def delete_payment_provider_commission(
    commission_id: Any,
) -> bool:
    """Delete a commission by its primary key."""
    commission = _get_commission_or_raise(commission_id)
    commission.delete()
    return True


@transaction.atomic
def delete_payment_provider_commissions(
    commission_ids: Iterable[Any],
    *,
    provider_id: Any = None,
) -> int:
    """
    Delete multiple commissions.

    When provider_id is supplied, records belonging to other providers are
    excluded. The return value is the number of commission records deleted.
    """
    if isinstance(commission_ids, (str, bytes)):
        raise ValidationError(
            {"commission_ids": "Commission identifiers must be a collection."}
        )

    try:
        identifiers = list(commission_ids)
    except TypeError as error:
        raise ValidationError(
            {"commission_ids": "Commission identifiers must be iterable."}
        ) from error

    if not identifiers:
        return 0

    queryset = commission_selectors.get_payment_provider_commissions_by_identifiers(
        identifiers,
        provider_id=provider_id,
        include_inactive=True,
        optimize=False,
    )

    deleted_count, _ = queryset.delete()
    return deleted_count


def retrieve_payment_provider_commission(
    commission_id: Any,
    *,
    optimize: bool = True,
) -> PaymentProviderCommission:
    """Retrieve a commission by primary key or raise ValidationError."""
    commission = commission_selectors.get_payment_provider_commission_by_id(
        commission_id,
        optimize=optimize,
    )

    if commission is None:
        raise ValidationError(
            {"commission_id": "Payment provider commission does not exist."}
        )

    return commission


def retrieve_payment_provider_commission_by_code(
    provider_id: Any,
    code: str,
    *,
    optimize: bool = True,
) -> PaymentProviderCommission:
    """Retrieve a provider commission by its provider-scoped code."""
    commission = commission_selectors.get_payment_provider_commission_by_code(
        provider_id,
        code,
        optimize=optimize,
    )

    if commission is None:
        raise ValidationError(
            {"code": "Payment provider commission does not exist."}
        )

    return commission


def retrieve_payment_provider_commission_or_none(
    identifier: Any,
    *,
    lookup_field: str = "id",
    provider_id: Any = None,
    optimize: bool = True,
) -> PaymentProviderCommission | None:
    """Retrieve a commission using a supported identifier, if it exists."""
    return commission_selectors.get_payment_provider_commission_or_none(
        identifier,
        lookup_field=lookup_field,
        provider_id=provider_id,
        optimize=optimize,
    )


def list_payment_provider_commissions(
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
):
    """List commissions using optional exact-match filters."""
    return commission_selectors.get_payment_provider_commissions(
        provider_id=provider_id,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        is_active=is_active,
        optimize=optimize,
    )


def list_active_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
):
    """List active commissions, optionally restricted to a provider."""
    return commission_selectors.get_active_payment_provider_commissions(
        provider_id=provider_id,
        optimize=optimize,
    )


def list_inactive_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
):
    """List inactive commissions, optionally restricted to a provider."""
    return commission_selectors.get_inactive_payment_provider_commissions(
        provider_id=provider_id,
        optimize=optimize,
    )


def list_payment_provider_commissions_for_management(
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """List commissions for administrative management."""
    return commission_selectors.get_payment_provider_commissions_for_management(
        provider_id=provider_id,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def list_payment_provider_commissions_for_export(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
    optimize: bool = True,
):
    """List commissions suitable for export."""
    return commission_selectors.get_payment_provider_commissions_for_export(
        provider_id=provider_id,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def search_payment_provider_commissions(
    search_term: str,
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
):
    """Search commissions by identifying, descriptive, and provider fields."""
    return commission_selectors.search_payment_provider_commissions(
        search_term,
        provider_id=provider_id,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        is_active=is_active,
        optimize=optimize,
    )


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
    created_after: Any = None,
    created_before: Any = None,
    updated_after: Any = None,
    updated_before: Any = None,
    effective_from_after: Any = None,
    effective_from_before: Any = None,
    effective_until_after: Any = None,
    effective_until_before: Any = None,
    optimize: bool = True,
):
    """Filter commissions using field, range, and date criteria."""
    return commission_selectors.filter_payment_provider_commissions(
        provider_id=provider_id,
        code=code,
        name=name,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        is_active=is_active,
        fixed_amount_min=fixed_amount_min,
        fixed_amount_max=fixed_amount_max,
        percentage_min=percentage_min,
        percentage_max=percentage_max,
        minimum_commission_min=minimum_commission_min,
        maximum_commission_max=maximum_commission_max,
        transaction_amount_min=transaction_amount_min,
        transaction_amount_max=transaction_amount_max,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        effective_from_after=effective_from_after,
        effective_from_before=effective_from_before,
        effective_until_after=effective_until_after,
        effective_until_before=effective_until_before,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_provider(
    provider_id: Any,
    *,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions belonging to a specific provider."""
    _validate_provider_id(provider_id)

    return commission_selectors.get_payment_provider_commissions_by_provider(
        provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_type(
    commission_type: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions belonging to a particular commission category."""
    return commission_selectors.get_payment_provider_commissions_by_type(
        commission_type,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_direction(
    direction: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions by their financial direction."""
    return commission_selectors.get_payment_provider_commissions_by_direction(
        direction,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_calculation_type(
    calculation_type: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions by their calculation method."""
    return commission_selectors.get_payment_provider_commissions_by_calculation_type(
        calculation_type,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_application_type(
    application_type: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions by their transaction application category."""
    return commission_selectors.get_payment_provider_commissions_by_application_type(
        application_type,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_fixed_payment_provider_commissions(
    *,
    provider_id: Any = None,
    currency: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions calculated using a fixed amount."""
    return commission_selectors.get_fixed_payment_provider_commissions(
        provider_id=provider_id,
        currency=currency,
        is_active=is_active,
        optimize=optimize,
    )


def list_percentage_payment_provider_commissions(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions calculated using a percentage."""
    return commission_selectors.get_percentage_payment_provider_commissions(
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_combined_payment_provider_commissions(
    *,
    provider_id: Any = None,
    currency: str | None = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions calculated using fixed amounts and percentages."""
    return commission_selectors.get_combined_payment_provider_commissions(
        provider_id=provider_id,
        currency=currency,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_currency(
    currency: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions denominated in a particular currency."""
    return commission_selectors.get_payment_provider_commissions_by_currency(
        currency,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_country(
    country_code: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions restricted to a particular country."""
    return commission_selectors.get_payment_provider_commissions_by_country(
        country_code,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_payment_method(
    payment_method_code: str,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions restricted to a particular payment method."""
    return commission_selectors.get_payment_provider_commissions_by_payment_method(
        payment_method_code,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_effective_payment_provider_commissions(
    timestamp: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool = True,
    optimize: bool = True,
):
    """List commissions effective at a particular timestamp."""
    return commission_selectors.get_payment_provider_commissions_effective_at(
        timestamp=timestamp,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def list_current_payment_provider_commissions(
    *,
    provider_id: Any = None,
    optimize: bool = True,
):
    """List active commissions effective at the current time."""
    return commission_selectors.get_current_payment_provider_commissions(
        provider_id=provider_id,
        optimize=optimize,
    )


def list_scheduled_payment_provider_commissions(
    *,
    timestamp: Any = None,
    provider_id: Any = None,
    optimize: bool = True,
):
    """List active commissions scheduled to become effective in the future."""
    return commission_selectors.get_scheduled_payment_provider_commissions(
        timestamp=timestamp,
        provider_id=provider_id,
        optimize=optimize,
    )


def list_expired_payment_provider_commissions(
    *,
    timestamp: Any = None,
    provider_id: Any = None,
    optimize: bool = True,
):
    """List commissions whose effective period has ended."""
    return commission_selectors.get_expired_payment_provider_commissions(
        timestamp=timestamp,
        provider_id=provider_id,
        optimize=optimize,
    )


def list_payment_provider_commissions_for_application(
    *,
    provider_id: Any,
    transaction_amount: Decimal | int | str,
    currency: str,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    application_type: str | None = None,
    direction: str | None = None,
    timestamp: Any = None,
    optimize: bool = True,
):
    """
    List commissions applicable to a payment transaction.

    This function identifies candidate commissions. It does not decide
    precedence when multiple commissions match.
    """
    return commission_selectors.get_payment_provider_commissions_for_application(
        provider_id=provider_id,
        transaction_amount=transaction_amount,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        application_type=application_type,
        direction=direction,
        timestamp=timestamp,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_identifiers(
    identifiers: Iterable[Any],
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """List commissions matching a collection of primary keys."""
    return commission_selectors.get_payment_provider_commissions_by_identifiers(
        identifiers,
        provider_id=provider_id,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_codes(
    codes: Iterable[str],
    *,
    provider_id: Any,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """List commissions matching provider-scoped commission codes."""
    return commission_selectors.get_payment_provider_commissions_by_codes(
        codes,
        provider_id=provider_id,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def list_payment_provider_commissions_by_names(
    names: Iterable[str],
    *,
    provider_id: Any = None,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """List commissions matching a collection of commission names."""
    return commission_selectors.get_payment_provider_commissions_by_names(
        names,
        provider_id=provider_id,
        include_inactive=include_inactive,
        optimize=optimize,
    )


@transaction.atomic
def activate_payment_provider_commission(
    commission_id: Any,
) -> PaymentProviderCommission:
    """Activate a commission after validating its configuration."""
    commission = _get_commission_or_raise(commission_id)

    if commission.is_active:
        return commission

    commission.is_active = True

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def deactivate_payment_provider_commission(
    commission_id: Any,
) -> PaymentProviderCommission:
    """Deactivate a commission without deleting its configuration."""
    commission = _get_commission_or_raise(commission_id)

    if not commission.is_active:
        return commission

    commission.is_active = False

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def schedule_payment_provider_commission(
    commission_id: Any,
    *,
    effective_from: Any,
    effective_until: Any = None,
    activate: bool = True,
) -> PaymentProviderCommission:
    """
    Set a commission's effective period.

    The model validates that the end date is not earlier than the start date.
    """
    if effective_from is None:
        raise ValidationError(
            {"effective_from": "An effective start date is required."}
        )

    commission = _get_commission_or_raise(commission_id)
    commission.effective_from = effective_from
    commission.effective_until = effective_until

    if activate:
        commission.is_active = True

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def end_payment_provider_commission(
    commission_id: Any,
    *,
    effective_until: Any = None,
    deactivate: bool = True,
) -> PaymentProviderCommission:
    """Set a commission's end date and optionally deactivate it."""
    commission = _get_commission_or_raise(commission_id)

    commission.effective_until = (
        effective_until if effective_until is not None else timezone.now()
    )

    if deactivate:
        commission.is_active = False

    try:
        commission.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return commission


@transaction.atomic
def bulk_create_payment_provider_commissions(
    commissions_data: Iterable[dict[str, Any]],
) -> list[PaymentProviderCommission]:
    """
    Create multiple commissions using model save validation.

    Individual save calls are intentional: bulk_create bypasses model
    validation and save overrides.
    """
    if isinstance(commissions_data, (str, bytes, dict)):
        raise ValidationError(
            {"commissions_data": "Commission data must be an iterable of dictionaries."}
        )

    try:
        records = list(commissions_data)
    except TypeError as error:
        raise ValidationError(
            {"commissions_data": "Commission data must be iterable."}
        ) from error

    created_commissions = []

    for index, commission_data in enumerate(records):
        if not isinstance(commission_data, dict):
            raise ValidationError(
                {
                    "commissions_data": (
                        f"Item at index {index} must be a dictionary."
                    )
                }
            )

        try:
            commission = create_payment_provider_commission(
                **commission_data,
            )
        except ValidationError as error:
            raise ValidationError(
                {
                    f"commissions_data[{index}]": error.message_dict
                    if hasattr(error, "message_dict")
                    else error.messages
                }
            ) from error

        created_commissions.append(commission)

    return created_commissions


@transaction.atomic
def bulk_update_payment_provider_commissions(
    updates: Iterable[dict[str, Any]],
    *,
    provider_id: Any = None,
) -> list[PaymentProviderCommission]:
    """
    Update multiple commissions atomically.

    Each item must contain commission_id and the fields to update. When
    provider_id is supplied, every commission must belong to that provider.
    """
    if isinstance(updates, (str, bytes, dict)):
        raise ValidationError(
            {"updates": "Commission updates must be an iterable of dictionaries."}
        )

    try:
        update_items = list(updates)
    except TypeError as error:
        raise ValidationError(
            {"updates": "Commission updates must be iterable."}
        ) from error

    updated_commissions = []

    for index, item in enumerate(update_items):
        if not isinstance(item, dict):
            raise ValidationError(
                {"updates": f"Item at index {index} must be a dictionary."}
            )

        data = item.copy()
        commission_id = data.pop("commission_id", None)

        if not commission_id:
            raise ValidationError(
                {
                    "updates": (
                        f"Item at index {index} must contain commission_id."
                    )
                }
            )

        commission = _get_commission_or_raise(commission_id)

        if (
            provider_id is not None
            and commission.provider_id != provider_id
        ):
            raise ValidationError(
                {
                    "updates": (
                        f"Commission at index {index} does not belong "
                        "to the specified provider."
                    )
                }
            )

        updated_commissions.append(
            update_payment_provider_commission(
                commission_id,
                **data,
            )
        )

    return updated_commissions


@transaction.atomic
def bulk_set_payment_provider_commission_active_status(
    commission_ids: Iterable[Any],
    *,
    is_active: bool,
    provider_id: Any = None,
) -> list[PaymentProviderCommission]:
    """Activate or deactivate a collection of commissions atomically."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": "The active status must be a boolean value."}
        )

    if isinstance(commission_ids, (str, bytes)):
        raise ValidationError(
            {"commission_ids": "Commission identifiers must be a collection."}
        )

    try:
        identifiers = list(commission_ids)
    except TypeError as error:
        raise ValidationError(
            {"commission_ids": "Commission identifiers must be iterable."}
        ) from error

    updated = []

    for commission_id in identifiers:
        commission = _get_commission_or_raise(commission_id)

        if (
            provider_id is not None
            and commission.provider_id != provider_id
        ):
            raise ValidationError(
                {
                    "commission_id": (
                        "Commission does not belong to the specified provider."
                    )
                }
            )

        if commission.is_active != is_active:
            commission.is_active = is_active

            try:
                commission.save()
            except IntegrityError as error:
                _raise_integrity_error(error)

        updated.append(commission)

    return updated


def calculate_payment_provider_commission_amount(
    commission: PaymentProviderCommission,
    transaction_amount: Decimal | int | str,
) -> Decimal:
    """
    Calculate the monetary value of a commission.

    Fixed and percentage components are combined according to the commission's
    calculation type. Minimum and maximum commission limits are applied after
    calculating the configured components.

    The caller is responsible for selecting an applicable commission and
    ensuring that the transaction currency matches the commission currency.
    """
    if not isinstance(commission, PaymentProviderCommission):
        raise ValidationError(
            {"commission": "A valid payment provider commission is required."}
        )

    try:
        amount = Decimal(str(transaction_amount))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValidationError(
            {"transaction_amount": "A valid transaction amount is required."}
        ) from error

    if not amount.is_finite() or amount < 0:
        raise ValidationError(
            {"transaction_amount": "Transaction amount must be non-negative."}
        )

    fixed_amount = commission.fixed_amount or Decimal("0")
    percentage = commission.percentage or Decimal("0")

    if commission.calculation_type == PaymentProviderCommission.CalculationType.FIXED:
        calculated = fixed_amount

    elif commission.calculation_type == PaymentProviderCommission.CalculationType.PERCENTAGE:
        calculated = amount * percentage / Decimal("100")

    elif (
        commission.calculation_type
        == PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
    ):
        calculated = fixed_amount + (
            amount * percentage / Decimal("100")
        )

    else:
        raise ValidationError(
            {"calculation_type": "Unsupported commission calculation type."}
        )

    if commission.minimum_commission is not None:
        calculated = max(calculated, commission.minimum_commission)

    if commission.maximum_commission is not None:
        calculated = min(calculated, commission.maximum_commission)

    return calculated


def payment_provider_commission_exists_by_id(
    commission_id: Any,
) -> bool:
    """Check whether a commission exists by primary key."""
    return commission_selectors.payment_provider_commission_exists_by_id(
        commission_id,
    )


def payment_provider_commission_exists_by_code(
    provider_id: Any,
    code: str,
) -> bool:
    """Check whether a commission code exists for a specific provider."""
    return commission_selectors.payment_provider_commission_exists_by_code(
        provider_id,
        code,
    )


def payment_provider_commission_exists_by_name(
    provider_id: Any,
    name: str,
) -> bool:
    """Check whether a commission name exists for a specific provider."""
    return commission_selectors.payment_provider_commission_exists_by_name(
        provider_id,
        name,
    )


def payment_provider_commission_exists_by_identifier(
    *,
    commission_id: Any = None,
    provider_id: Any = None,
    code: str | None = None,
) -> bool:
    """Check whether a commission exists by primary key or provider/code."""
    return commission_selectors.payment_provider_commission_exists_by_identifier(
        commission_id=commission_id,
        provider_id=provider_id,
        code=code,
    )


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
    return commission_selectors.get_payment_provider_commission_count(
        provider_id=provider_id,
        commission_type=commission_type,
        direction=direction,
        calculation_type=calculation_type,
        application_type=application_type,
        currency=currency,
        is_active=is_active,
    )


def get_payment_provider_commission_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
) -> dict[str, int]:
    """Return aggregate commission counts and category statistics."""
    return commission_selectors.get_payment_provider_commission_statistics(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_commission_type_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
):
    """Return commission counts grouped by commission type."""
    return commission_selectors.get_payment_provider_commission_type_statistics(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_commission_direction_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
):
    """Return commission counts grouped by financial direction."""
    return commission_selectors.get_payment_provider_commission_direction_statistics(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_commission_calculation_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
):
    """Return commission counts grouped by calculation type."""
    return commission_selectors.get_payment_provider_commission_calculation_statistics(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_commission_currency_statistics(
    *,
    provider_id: Any = None,
    include_inactive: bool = False,
):
    """Return commission counts grouped by currency."""
    return commission_selectors.get_payment_provider_commission_currency_statistics(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_commission_choices(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[tuple[Any, str]]:
    """Return commission identifier and display-name pairs."""
    return commission_selectors.get_payment_provider_commission_choices(
        provider_id=provider_id,
        is_active=is_active,
    )


def get_payment_provider_commission_codes(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[str]:
    """Return commission codes for the requested provider and active state."""
    return commission_selectors.get_payment_provider_commission_codes(
        provider_id=provider_id,
        is_active=is_active,
    )


def get_payment_provider_commission_names(
    *,
    provider_id: Any = None,
    is_active: bool = True,
) -> list[str]:
    """Return commission names for the requested provider and active state."""
    return commission_selectors.get_payment_provider_commission_names(
        provider_id=provider_id,
        is_active=is_active,
    )


def get_payment_provider_commission_ids(
    *,
    provider_id: Any = None,
    commission_type: str | None = None,
    is_active: bool | None = None,
) -> list[Any]:
    """Return commission primary keys matching the supplied filters."""
    return commission_selectors.get_payment_provider_commission_ids(
        provider_id=provider_id,
        commission_type=commission_type,
        is_active=is_active,
    )


def get_payment_provider_commission_queryset(
    *,
    optimize: bool = True,
):
    """Return the base commission queryset."""
    return commission_selectors.get_payment_provider_commission_queryset(
        optimize=optimize,
    )


def get_payment_provider_commissions_with_metadata(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions with non-empty metadata."""
    return commission_selectors.get_payment_provider_commissions_with_metadata(
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_without_metadata(
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions with empty metadata."""
    return commission_selectors.get_payment_provider_commissions_without_metadata(
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_created_in_period(
    start: Any,
    end: Any,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions created within an inclusive date or datetime range."""
    return commission_selectors.get_payment_provider_commissions_created_in_period(
        start,
        end,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_modified_since(
    timestamp: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions modified since the supplied timestamp."""
    return commission_selectors.get_payment_provider_commissions_modified_since(
        timestamp=timestamp,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_fixed_amount_range(
    minimum: Any = None,
    maximum: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions within an inclusive fixed-amount range."""
    return commission_selectors.get_payment_provider_commissions_by_fixed_amount_range(
        minimum,
        maximum,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_percentage_range(
    minimum: Any = None,
    maximum: Any = None,
    *,
    provider_id: Any = None,
    is_active: bool | None = None,
    optimize: bool = True,
):
    """List commissions within an inclusive percentage range."""
    return commission_selectors.get_payment_provider_commissions_by_percentage_range(
        minimum,
        maximum,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )


def get_payment_provider_commissions_by_transaction_amount(
    amount: Any,
    *,
    provider_id: Any = None,
    is_active: bool | None = True,
    optimize: bool = True,
):
    """List commissions whose transaction amount bounds include the amount."""
    return commission_selectors.get_payment_provider_commissions_by_transaction_amount(
        amount,
        provider_id=provider_id,
        is_active=is_active,
        optimize=optimize,
    )