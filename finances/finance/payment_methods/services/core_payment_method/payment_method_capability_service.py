from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_methods.models.core_payment_method.payment_method_capability import (
    PaymentMethodCapability,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_capability_selector import (
    get_payment_method_capability_by_id,
)


@transaction.atomic
def create_payment_method_capability(
    *,
    payment_method_type,
    name: str,
    code: str,
    description: str = "",
    is_supported: bool = True,
    is_required: bool = False,
    configuration: dict | None = None,
    display_order: int = 0,
) -> PaymentMethodCapability:
    """
    Create and persist a payment method capability.

    Model validation is performed by the model's save implementation.
    Database uniqueness constraints provide the final protection against
    duplicate capability names and codes within the same payment method type.
    """
    capability = PaymentMethodCapability(
        payment_method_type=payment_method_type,
        name=name,
        code=code,
        description=description,
        is_supported=is_supported,
        is_required=is_required,
        configuration=(
            configuration if configuration is not None else {}
        ),
        display_order=display_order,
    )
    capability.save()

    return capability


@transaction.atomic
def update_payment_method_capability(
    capability_id: UUID | str,
    *,
    name: str | None = None,
    code: str | None = None,
    description: str | None = None,
    is_supported: bool | None = None,
    is_required: bool | None = None,
    configuration: dict | None = None,
    display_order: int | None = None,
    payment_method_type=None,
) -> PaymentMethodCapability:
    """
    Update an existing payment method capability.

    Only explicitly supplied values are changed. Passing None for an optional
    argument leaves its existing value unchanged.
    """
    capability = get_payment_method_capability_by_id(capability_id)

    if capability is None:
        raise PaymentMethodCapability.DoesNotExist(
            f"Payment method capability '{capability_id}' does not exist."
        )

    update_fields = []

    if name is not None:
        capability.name = name
        update_fields.append("name")

    if code is not None:
        capability.code = code
        update_fields.append("code")

    if description is not None:
        capability.description = description
        update_fields.append("description")

    if is_supported is not None:
        capability.is_supported = is_supported
        update_fields.append("is_supported")

    if is_required is not None:
        capability.is_required = is_required
        update_fields.append("is_required")

    if configuration is not None:
        capability.configuration = configuration
        update_fields.append("configuration")

    if display_order is not None:
        capability.display_order = display_order
        update_fields.append("display_order")

    if payment_method_type is not None:
        capability.payment_method_type = payment_method_type
        update_fields.append("payment_method_type")

    if not update_fields:
        return capability

    capability.save()

    return capability


@transaction.atomic
def set_payment_method_capability_support(
    capability_id: UUID | str,
    *,
    is_supported: bool,
) -> PaymentMethodCapability:
    """
    Set whether a payment method capability is supported.

    This operation changes only the support status and preserves the
    capability's other configuration.
    """
    capability = get_payment_method_capability_by_id(capability_id)

    if capability is None:
        raise PaymentMethodCapability.DoesNotExist(
            f"Payment method capability '{capability_id}' does not exist."
        )

    if capability.is_supported == is_supported:
        return capability

    capability.is_supported = is_supported
    capability.save()

    return capability


@transaction.atomic
def enable_payment_method_capability(
    capability_id: UUID | str,
) -> PaymentMethodCapability:
    """Mark an existing payment method capability as supported."""
    return set_payment_method_capability_support(
        capability_id,
        is_supported=True,
    )


@transaction.atomic
def disable_payment_method_capability(
    capability_id: UUID | str,
) -> PaymentMethodCapability:
    """Mark an existing payment method capability as unsupported."""
    return set_payment_method_capability_support(
        capability_id,
        is_supported=False,
    )


@transaction.atomic
def set_payment_method_capability_required(
    capability_id: UUID | str,
    *,
    is_required: bool,
) -> PaymentMethodCapability:
    """
    Set whether a capability is required for its payment method type.

    Required status is independent of support status. A capability can be
    required while currently unsupported, allowing the configuration to
    represent an unmet payment method requirement.
    """
    capability = get_payment_method_capability_by_id(capability_id)

    if capability is None:
        raise PaymentMethodCapability.DoesNotExist(
            f"Payment method capability '{capability_id}' does not exist."
        )

    if capability.is_required == is_required:
        return capability

    capability.is_required = is_required
    capability.save()

    return capability


@transaction.atomic
def update_payment_method_capability_configuration(
    capability_id: UUID | str,
    *,
    configuration: dict,
) -> PaymentMethodCapability:
    """
    Replace the configuration of an existing payment method capability.

    The supplied configuration must be a dictionary, matching the model's
    JSON-object configuration contract.
    """
    if not isinstance(configuration, dict):
        raise ValidationError(
            {
                "configuration": (
                    "Capability configuration must be a JSON object."
                )
            }
        )

    capability = get_payment_method_capability_by_id(capability_id)

    if capability is None:
        raise PaymentMethodCapability.DoesNotExist(
            f"Payment method capability '{capability_id}' does not exist."
        )

    capability.configuration = configuration
    capability.save()

    return capability


@transaction.atomic
def delete_payment_method_capability(
    capability_id: UUID | str,
) -> None:
    """
    Delete an existing payment method capability.

    Raises PaymentMethodCapability.DoesNotExist when the requested capability
    cannot be found.
    """
    capability = get_payment_method_capability_by_id(capability_id)

    if capability is None:
        raise PaymentMethodCapability.DoesNotExist(
            f"Payment method capability '{capability_id}' does not exist."
        )

    capability.delete()