from collections.abc import Iterable
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_rule_selector import (
    filter_payment_provider_fee_rules,
    get_active_payment_provider_fee_rules,
    get_payment_provider_fee_rule,
    get_payment_provider_fee_rule_by_code,
    get_payment_provider_fee_rule_by_name,
    get_payment_provider_fee_rule_by_provider_and_id,
    get_payment_provider_fee_rule_or_none,
    get_payment_provider_fee_rules_by_fee,
    get_payment_provider_fee_rules_by_provider,
    get_payment_provider_fee_rules_for_evaluation,
)


RULE_UPDATE_FIELDS = frozenset(
    {
        "fee",
        "name",
        "code",
        "description",
        "rule_type",
        "action_type",
        "calculation_type",
        "fixed_amount",
        "percentage",
        "minimum_fee",
        "maximum_fee",
        "minimum_transaction_amount",
        "maximum_transaction_amount",
        "currency",
        "country_code",
        "payment_method_code",
        "application_type",
        "conditions",
        "priority",
        "is_active",
        "effective_from",
        "effective_until",
        "metadata",
    }
)


def _validate_rule_data(data: dict[str, Any]) -> None:
    if not isinstance(data, dict):
        raise ValidationError(
            {"detail": "Fee rule data must be provided as a dictionary."}
        )

    unsupported_fields = set(data) - RULE_UPDATE_FIELDS
    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be assigned through the fee rule service."
                for field in sorted(unsupported_fields)
            }
        )


def _normalize_rule_data(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)

    for field in ("name", "code", "currency", "country_code", "payment_method_code"):
        value = normalized.get(field)
        if isinstance(value, str):
            normalized[field] = value.strip()

    if isinstance(normalized.get("code"), str):
        normalized["code"] = normalized["code"].lower()

    if isinstance(normalized.get("currency"), str):
        normalized["currency"] = normalized["currency"].upper()

    if isinstance(normalized.get("country_code"), str):
        normalized["country_code"] = normalized["country_code"].upper()

    if isinstance(normalized.get("payment_method_code"), str):
        normalized["payment_method_code"] = normalized[
            "payment_method_code"
        ].lower()

    return normalized


def _raise_integrity_error(error: IntegrityError) -> None:
    raise ValidationError(
        {
            "detail": (
                "The fee rule could not be saved because it conflicts with "
                "an existing record or database constraint."
            )
        }
    ) from error


@transaction.atomic
def create_payment_provider_fee_rule(
    *,
    fee,
    data: dict[str, Any] | None = None,
    **kwargs,
) -> PaymentProviderFeeRule:
    """
    Create and persist a payment provider fee rule.

    The fee is supplied separately to make ownership explicit. Remaining
    model fields may be supplied through data or keyword arguments.
    """
    attributes = dict(data or {})
    attributes.update(kwargs)
    attributes["fee"] = fee

    _validate_rule_data(attributes)
    attributes = _normalize_rule_data(attributes)

    rule = PaymentProviderFeeRule(**attributes)

    try:
        rule.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return rule


@transaction.atomic
def update_payment_provider_fee_rule(
    *,
    rule: PaymentProviderFeeRule,
    data: dict[str, Any] | None = None,
    **kwargs,
) -> PaymentProviderFeeRule:
    """
    Update an existing fee rule and run the model's full validation.

    Only explicitly supplied fields are changed. The primary key and
    timestamp fields cannot be assigned through this service.
    """
    if not isinstance(rule, PaymentProviderFeeRule):
        raise ValidationError(
            {"rule": "A valid payment provider fee rule instance is required."}
        )

    attributes = dict(data or {})
    attributes.update(kwargs)

    _validate_rule_data(attributes)
    attributes = _normalize_rule_data(attributes)

    for field, value in attributes.items():
        setattr(rule, field, value)

    try:
        rule.save()
    except IntegrityError as error:
        _raise_integrity_error(error)

    return rule


@transaction.atomic
def update_payment_provider_fee_rule_by_id(
    *,
    rule_id,
    data: dict[str, Any] | None = None,
    fee_id=None,
    provider_id=None,
    **kwargs,
) -> PaymentProviderFeeRule:
    """
    Retrieve and update a fee rule, optionally enforcing fee or provider
    ownership before applying changes.
    """
    rule = get_payment_provider_fee_rule_or_none(
        rule_id=rule_id,
        fee_id=fee_id,
        provider_id=provider_id,
    )

    if rule is None:
        raise ValidationError(
            {"rule": "The requested payment provider fee rule does not exist."}
        )

    return update_payment_provider_fee_rule(
        rule=rule,
        data=data,
        **kwargs,
    )


@transaction.atomic
def delete_payment_provider_fee_rule(
    *,
    rule: PaymentProviderFeeRule,
) -> tuple[int, dict[str, int]]:
    """Delete a persisted payment provider fee rule."""
    if not isinstance(rule, PaymentProviderFeeRule):
        raise ValidationError(
            {"rule": "A valid payment provider fee rule instance is required."}
        )

    if rule.pk is None:
        raise ValidationError(
            {"rule": "An unsaved payment provider fee rule cannot be deleted."}
        )

    return rule.delete()


@transaction.atomic
def delete_payment_provider_fee_rule_by_id(
    *,
    rule_id,
    fee_id=None,
    provider_id=None,
) -> tuple[int, dict[str, int]]:
    """Delete a fee rule after optionally verifying its ownership."""
    rule = get_payment_provider_fee_rule_or_none(
        rule_id=rule_id,
        fee_id=fee_id,
        provider_id=provider_id,
    )

    if rule is None:
        raise ValidationError(
            {"rule": "The requested payment provider fee rule does not exist."}
        )

    return delete_payment_provider_fee_rule(rule=rule)


def retrieve_payment_provider_fee_rule(
    *,
    rule_id,
    select_related: tuple[str, ...] = ("fee", "fee__provider"),
    prefetch_related: tuple[str, ...] = (),
) -> PaymentProviderFeeRule | None:
    """Retrieve a fee rule by its primary key."""
    return get_payment_provider_fee_rule(
        rule_id=rule_id,
        select_related=select_related,
        prefetch_related=prefetch_related,
    )


def retrieve_payment_provider_fee_rule_by_code(
    *,
    fee_id,
    code: str,
) -> PaymentProviderFeeRule | None:
    """Retrieve a fee rule by its code within a specific fee."""
    return get_payment_provider_fee_rule_by_code(
        fee_id=fee_id,
        code=code,
    )


def retrieve_payment_provider_fee_rule_by_name(
    *,
    fee_id,
    name: str,
) -> PaymentProviderFeeRule | None:
    """Retrieve a fee rule by its name within a specific fee."""
    return get_payment_provider_fee_rule_by_name(
        fee_id=fee_id,
        name=name,
    )


def retrieve_payment_provider_fee_rule_for_provider(
    *,
    provider_id,
    rule_id,
) -> PaymentProviderFeeRule | None:
    """Retrieve a rule only when it belongs to the specified provider."""
    return get_payment_provider_fee_rule_by_provider_and_id(
        provider_id=provider_id,
        rule_id=rule_id,
    )


def list_payment_provider_fee_rules(
    **filters,
):
    """
    Return fee rules matching the supplied selector filters.

    Supported filters are those exposed by filter_payment_provider_fee_rules.
    """
    return filter_payment_provider_fee_rules(**filters)


def list_payment_provider_fee_rules_by_fee(
    *,
    fee_id,
    rule_type: str | None = None,
    action_type: str | None = None,
    is_active: bool | None = None,
):
    """List rules belonging to a fee, ordered by priority and name."""
    return get_payment_provider_fee_rules_by_fee(
        fee_id=fee_id,
        rule_type=rule_type,
        action_type=action_type,
        is_active=is_active,
    )


def list_payment_provider_fee_rules_by_provider(
    *,
    provider_id,
    fee_id=None,
    is_active: bool | None = None,
):
    """List rules belonging to fees owned by a payment provider."""
    return get_payment_provider_fee_rules_by_provider(
        provider_id=provider_id,
        fee_id=fee_id,
        is_active=is_active,
    )


def list_active_payment_provider_fee_rules(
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
):
    """List active rules that are effective at the supplied time."""
    return get_active_payment_provider_fee_rules(
        fee_id=fee_id,
        provider_id=provider_id,
        rule_type=rule_type,
        action_type=action_type,
        application_type=application_type,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        at=at,
    )


def list_payment_provider_fee_rules_for_evaluation(
    *,
    fee_id,
    at=None,
    transaction_amount=None,
    currency: str | None = None,
    country_code: str | None = None,
    payment_method_code: str | None = None,
    application_type: str | None = None,
):
    """
    Retrieve active, effective rules matching the supplied transaction
    characteristics in evaluation order.
    """
    return get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee_id,
        at=at,
        transaction_amount=transaction_amount,
        currency=currency,
        country_code=country_code,
        payment_method_code=payment_method_code,
        application_type=application_type,
    )


@transaction.atomic
def activate_payment_provider_fee_rule(
    *,
    rule: PaymentProviderFeeRule,
) -> PaymentProviderFeeRule:
    """Activate a fee rule after validating its current configuration."""
    return update_payment_provider_fee_rule(
        rule=rule,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_provider_fee_rule(
    *,
    rule: PaymentProviderFeeRule,
) -> PaymentProviderFeeRule:
    """Deactivate a fee rule without deleting its configuration."""
    return update_payment_provider_fee_rule(
        rule=rule,
        is_active=False,
    )


@transaction.atomic
def activate_payment_provider_fee_rule_by_id(
    *,
    rule_id,
    fee_id=None,
    provider_id=None,
) -> PaymentProviderFeeRule:
    """Activate a fee rule after checking its ownership."""
    return update_payment_provider_fee_rule_by_id(
        rule_id=rule_id,
        fee_id=fee_id,
        provider_id=provider_id,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_provider_fee_rule_by_id(
    *,
    rule_id,
    fee_id=None,
    provider_id=None,
) -> PaymentProviderFeeRule:
    """Deactivate a fee rule after checking its ownership."""
    return update_payment_provider_fee_rule_by_id(
        rule_id=rule_id,
        fee_id=fee_id,
        provider_id=provider_id,
        is_active=False,
    )


@transaction.atomic
def schedule_payment_provider_fee_rule(
    *,
    rule: PaymentProviderFeeRule,
    effective_from,
    effective_until=None,
) -> PaymentProviderFeeRule:
    """
    Set the effective period for a fee rule.

    The model validates that the end of the period is not earlier than
    its start.
    """
    return update_payment_provider_fee_rule(
        rule=rule,
        effective_from=effective_from,
        effective_until=effective_until,
    )


@transaction.atomic
def clear_payment_provider_fee_rule_schedule(
    *,
    rule: PaymentProviderFeeRule,
) -> PaymentProviderFeeRule:
    """Remove both effective-date boundaries from a fee rule."""
    return update_payment_provider_fee_rule(
        rule=rule,
        effective_from=None,
        effective_until=None,
    )


def payment_provider_fee_rule_code_exists(
    *,
    fee_id,
    code: str,
    rule_id=None,
) -> bool:
    """Check whether a code is already used by another rule for the fee."""
    from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_rule_selector import (
        payment_provider_fee_rule_exists,
    )

    return payment_provider_fee_rule_exists(
        fee_id=fee_id,
        code=code,
        rule_id=rule_id,
    )


def payment_provider_fee_rule_name_exists(
    *,
    fee_id,
    name: str,
    rule_id=None,
) -> bool:
    """Check whether a name is already used by another rule for the fee."""
    from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_rule_selector import (
        payment_provider_fee_rule_exists,
    )

    return payment_provider_fee_rule_exists(
        fee_id=fee_id,
        name=name,
        rule_id=rule_id,
    )


def count_payment_provider_fee_rules(
    *,
    fee_id=None,
    provider_id=None,
    rule_type: str | None = None,
    action_type: str | None = None,
    is_active: bool | None = None,
) -> int:
    """Count fee rules matching the supplied criteria."""
    from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_rule_selector import (
        get_payment_provider_fee_rule_count,
    )

    return get_payment_provider_fee_rule_count(
        fee_id=fee_id,
        provider_id=provider_id,
        rule_type=rule_type,
        action_type=action_type,
        is_active=is_active,
    )


@transaction.atomic
def bulk_create_payment_provider_fee_rules(
    *,
    fee,
    rules: Iterable[dict[str, Any]],
) -> list[PaymentProviderFeeRule]:
    """
    Create multiple fee rules for one fee.

    Each item is validated and saved through the model's save method so
    model validation and normalization are applied consistently.
    """
    if isinstance(rules, (str, bytes, dict)):
        raise ValidationError(
            {"rules": "Rules must be an iterable of rule dictionaries."}
        )

    created_rules = []

    for index, rule_data in enumerate(rules):
        if not isinstance(rule_data, dict):
            raise ValidationError(
                {
                    "rules": (
                        f"Rule at position {index} must be provided "
                        "as a dictionary."
                    )
                }
            )

        created_rules.append(
            create_payment_provider_fee_rule(
                fee=fee,
                data=rule_data,
            )
        )

    return created_rules


@transaction.atomic
def bulk_deactivate_payment_provider_fee_rules(
    *,
    fee_id,
    rule_ids: Iterable,
) -> int:
    """
    Deactivate selected rules belonging to a fee.

    Rules are saved individually to preserve model validation and updated_at
    behavior. Returns the number of rules deactivated.
    """
    if isinstance(rule_ids, (str, bytes)):
        raise ValidationError(
            {"rule_ids": "Rule IDs must be provided as an iterable."}
        )

    rules = list(
        PaymentProviderFeeRule.objects.filter(
            fee_id=fee_id,
            pk__in=rule_ids,
            is_active=True,
        )
    )

    for rule in rules:
        deactivate_payment_provider_fee_rule(rule=rule)

    return len(rules)


@transaction.atomic
def bulk_activate_payment_provider_fee_rules(
    *,
    fee_id,
    rule_ids: Iterable,
) -> int:
    """
    Activate selected rules belonging to a fee.

    Each rule is validated before it is saved. Returns the number activated.
    """
    if isinstance(rule_ids, (str, bytes)):
        raise ValidationError(
            {"rule_ids": "Rule IDs must be provided as an iterable."}
        )

    rules = list(
        PaymentProviderFeeRule.objects.filter(
            fee_id=fee_id,
            pk__in=rule_ids,
            is_active=False,
        )
    )

    for rule in rules:
        activate_payment_provider_fee_rule(rule=rule)

    return len(rules)