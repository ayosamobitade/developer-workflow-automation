from __future__ import annotations

from typing import Any, Iterable

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)
from core.finance.payment_links.selectors.core.payment_link_configuration_selector import (
    get_active_payment_link_configuration_by_payment_link_id,
    get_payment_link_configuration_by_id,
    get_payment_link_configuration_by_payment_link_id,
    list_payment_link_configurations,
)


CONFIGURATION_UPDATE_FIELDS = frozenset(
    {
        "collect_customer_name",
        "require_customer_name",
        "collect_customer_email",
        "require_customer_email",
        "collect_customer_phone",
        "require_customer_phone",
        "collect_customer_address",
        "require_customer_address",
        "allow_guest_checkout",
        "allow_customer_to_change_amount",
        "allow_customer_to_change_quantity",
        "require_terms_acceptance",
        "terms_and_conditions_url",
        "terms_and_conditions_text",
        "redirect_after_success",
        "success_redirect_url",
        "redirect_after_failure",
        "failure_redirect_url",
        "redirect_after_cancellation",
        "cancellation_redirect_url",
        "success_message",
        "failure_message",
        "allow_payment_retry",
        "max_payment_attempts",
        "allow_multiple_payment_methods",
        "metadata",
        "is_active",
    }
)


def _validate_update_fields(
    update_data: dict[str, Any],
    *,
    allowed_fields: Iterable[str] = CONFIGURATION_UPDATE_FIELDS,
) -> None:
    """
    Reject fields that are not configurable through the service layer.
    """
    invalid_fields = set(update_data) - set(allowed_fields)

    if invalid_fields:
        raise ValidationError(
            {
                field: "This field cannot be changed through the configuration service."
                for field in sorted(invalid_fields)
            }
        )


def _validate_configuration(
    configuration: PaymentLinkConfiguration,
) -> None:
    """
    Run the model's complete validation before persisting changes.
    """
    configuration.full_clean()


@transaction.atomic
def create_payment_link_configuration(
    *,
    payment_link: Any,
    **configuration_data: Any,
) -> PaymentLinkConfiguration:
    """
    Create the operational configuration for a payment link.

    A payment link can have only one configuration. Model validation is
    performed before persistence, and the database uniqueness constraint
    remains the final protection against concurrent duplicate creation.
    """
    if payment_link is None or not getattr(payment_link, "pk", None):
        raise ValidationError(
            {"payment_link": "A saved payment link is required."}
        )

    _validate_update_fields(configuration_data)

    existing_configuration = get_payment_link_configuration_by_payment_link_id(
        payment_link.pk
    )

    if existing_configuration is not None:
        raise ValidationError(
            {
                "payment_link": (
                    "This payment link already has a configuration."
                )
            }
        )

    configuration = PaymentLinkConfiguration(
        payment_link=payment_link,
        **configuration_data,
    )

    _validate_configuration(configuration)

    try:
        configuration.save()
    except IntegrityError as exc:
        raise ValidationError(
            {
                "payment_link": (
                    "A configuration already exists for this payment link."
                )
            }
        ) from exc

    return configuration


@transaction.atomic
def update_payment_link_configuration(
    configuration_id: Any,
    *,
    **update_data: Any,
) -> PaymentLinkConfiguration:
    """
    Update an existing payment link configuration.

    Only explicitly configurable fields can be changed. The complete
    resulting instance is validated before it is saved.
    """
    configuration = get_payment_link_configuration_by_id(configuration_id)

    if configuration is None:
        raise ValidationError(
            {"configuration": "Payment link configuration was not found."}
        )

    if not update_data:
        return configuration

    _validate_update_fields(update_data)

    for field, value in update_data.items():
        setattr(configuration, field, value)

    _validate_configuration(configuration)

    configuration.save(
        update_fields=[*update_data.keys(), "updated_at"]
    )

    return configuration


@transaction.atomic
def update_payment_link_configuration_for_payment_link(
    payment_link_id: Any,
    **update_data: Any,
) -> PaymentLinkConfiguration:
    """
    Update the configuration associated with a payment link.
    """
    configuration = get_payment_link_configuration_by_payment_link_id(
        payment_link_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "payment_link": (
                    "No configuration exists for this payment link."
                )
            }
        )

    return update_payment_link_configuration(
        configuration.pk,
        **update_data,
    )


@transaction.atomic
def activate_payment_link_configuration(
    configuration_id: Any,
) -> PaymentLinkConfiguration:
    """
    Activate a payment link configuration after validating its settings.
    """
    configuration = get_payment_link_configuration_by_id(configuration_id)

    if configuration is None:
        raise ValidationError(
            {"configuration": "Payment link configuration was not found."}
        )

    configuration.is_active = True
    _validate_configuration(configuration)
    configuration.save(update_fields=["is_active", "updated_at"])

    return configuration


@transaction.atomic
def deactivate_payment_link_configuration(
    configuration_id: Any,
) -> PaymentLinkConfiguration:
    """
    Deactivate a payment link configuration without deleting its settings.
    """
    configuration = get_payment_link_configuration_by_id(configuration_id)

    if configuration is None:
        raise ValidationError(
            {"configuration": "Payment link configuration was not found."}
        )

    configuration.is_active = False
    configuration.save(update_fields=["is_active", "updated_at"])

    return configuration


@transaction.atomic
def set_payment_link_configuration_active_status(
    configuration_id: Any,
    *,
    is_active: bool,
) -> PaymentLinkConfiguration:
    """
    Set the active status of a payment link configuration.
    """
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": "Active status must be a boolean value."}
        )

    if is_active:
        return activate_payment_link_configuration(configuration_id)

    return deactivate_payment_link_configuration(configuration_id)


@transaction.atomic
def delete_payment_link_configuration(
    configuration_id: Any,
) -> bool:
    """
    Delete a payment link configuration.

    Returns False when the configuration does not exist.
    """
    configuration = get_payment_link_configuration_by_id(configuration_id)

    if configuration is None:
        return False

    configuration.delete()
    return True


def get_payment_link_configuration(
    configuration_id: Any,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve a configuration by its primary key.
    """
    return get_payment_link_configuration_by_id(configuration_id)


def get_configuration_for_payment_link(
    payment_link_id: Any,
    *,
    active_only: bool = False,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve the configuration associated with a payment link.

    When active_only is True, inactive configurations are not returned.
    """
    if active_only:
        return get_active_payment_link_configuration_by_payment_link_id(
            payment_link_id
        )

    return get_payment_link_configuration_by_payment_link_id(
        payment_link_id
    )


def list_configurations(
    *,
    is_active: bool | None = None,
    payment_link_id: Any | None = None,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    collect_customer_name: bool | None = None,
    collect_customer_email: bool | None = None,
    collect_customer_phone: bool | None = None,
    collect_customer_address: bool | None = None,
    allow_guest_checkout: bool | None = None,
    allow_payment_retry: bool | None = None,
    require_terms_acceptance: bool | None = None,
    has_redirect_configuration: bool | None = None,
):
    """
    List configurations using the supported selector filters.
    """
    return list_payment_link_configurations(
        is_active=is_active,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        collect_customer_name=collect_customer_name,
        collect_customer_email=collect_customer_email,
        collect_customer_phone=collect_customer_phone,
        collect_customer_address=collect_customer_address,
        allow_guest_checkout=allow_guest_checkout,
        allow_payment_retry=allow_payment_retry,
        require_terms_acceptance=require_terms_acceptance,
        has_redirect_configuration=has_redirect_configuration,
    )


def get_checkout_redirect_url(
    configuration_id: Any,
    outcome: str,
) -> str | None:
    """
    Resolve the configured redirect URL for a checkout outcome.
    """
    configuration = get_payment_link_configuration_by_id(configuration_id)

    if configuration is None:
        return None

    return configuration.get_redirect_url(outcome)


def configure_payment_link(
    *,
    payment_link: Any,
    configuration_data: dict[str, Any],
) -> PaymentLinkConfiguration:
    """
    Create or update a payment link's configuration.

    This operation is idempotent for an existing payment link configuration:
    supplied fields are applied to the existing configuration rather than
    creating a second record.
    """
    if payment_link is None or not getattr(payment_link, "pk", None):
        raise ValidationError(
            {"payment_link": "A saved payment link is required."}
        )

    if not isinstance(configuration_data, dict):
        raise ValidationError(
            {"configuration_data": "Configuration data must be a dictionary."}
        )

    _validate_update_fields(configuration_data)

    with transaction.atomic():
        configuration = get_payment_link_configuration_by_payment_link_id(
            payment_link.pk
        )

        if configuration is None:
            return create_payment_link_configuration(
                payment_link=payment_link,
                **configuration_data,
            )

        return update_payment_link_configuration(
            configuration.pk,
            **configuration_data,
        )