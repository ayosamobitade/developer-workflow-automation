from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_payment_method import (
    PaymentProviderPaymentMethod,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_payment_method_selector import (
    filter_payment_provider_payment_methods,
    get_active_payment_provider_payment_methods,
    get_available_payment_provider_payment_methods,
    get_effective_payment_provider_payment_methods,
    get_expired_payment_provider_payment_methods,
    get_future_payment_provider_payment_methods,
    get_payment_provider_payment_method_by_id,
    get_payment_provider_payment_method_by_provider_and_code,
    get_payment_provider_payment_method_count,
    get_payment_provider_payment_method_count_by_provider,
    get_payment_provider_payment_method_count_by_status,
    get_payment_provider_payment_method_count_by_type,
    get_payment_provider_payment_method_display_list,
    get_payment_provider_payment_method_display_order,
    get_payment_provider_payment_method_metadata,
    get_payment_provider_payment_method_operation_counts,
    get_payment_provider_payment_method_queryset,
    get_payment_provider_payment_method_requirement_counts,
    get_payment_provider_payment_method_types,
    get_payment_provider_payment_method_codes,
    get_payment_provider_payment_methods,
    get_payment_provider_payment_methods_by_provider,
    get_payment_provider_payment_methods_by_settlement_delay,
    get_payment_provider_payment_methods_by_status,
    get_payment_provider_payment_methods_by_type,
    get_payment_provider_payment_methods_requiring_authorization,
    get_payment_provider_payment_methods_requiring_customer_action,
    get_payment_provider_payment_methods_requiring_redirect,
    get_payment_provider_payment_methods_supporting_operation,
    get_payment_provider_payment_methods_with_complete_transaction_limits,
    get_payment_provider_payment_methods_with_transaction_limits,
    is_payment_provider_payment_method_available,
    payment_provider_payment_method_exists,
    search_payment_provider_payment_methods,
)


PAYMENT_METHOD_UPDATE_FIELDS = frozenset(
    {
        "method_code",
        "method_name",
        "method_type",
        "description",
        "status",
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "supports_recurring",
        "requires_customer_action",
        "requires_redirect",
        "requires_authorization",
        "minimum_transaction_amount",
        "maximum_transaction_amount",
        "settlement_delay_days",
        "effective_from",
        "effective_until",
        "display_order",
        "metadata",
    }
)

PAYMENT_METHOD_BOOLEAN_FIELDS = frozenset(
    {
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "supports_recurring",
        "requires_customer_action",
        "requires_redirect",
        "requires_authorization",
    }
)

PAYMENT_METHOD_OPERATIONS = frozenset(
    {
        "collections",
        "payouts",
        "refunds",
        "cross_border",
        "recurring",
    }
)


def _get_payment_method(
    payment_method_or_id,
    *,
    for_update: bool = False,
    include_inactive: bool = True,
) -> PaymentProviderPaymentMethod:
    """
    Resolve a payment method instance or primary key.

    When requested, acquire a row-level lock so concurrent service operations
    cannot modify the same payment method configuration simultaneously.
    """
    if isinstance(payment_method_or_id, PaymentProviderPaymentMethod):
        payment_method_id = payment_method_or_id.pk
    else:
        payment_method_id = payment_method_or_id

    if not payment_method_id:
        raise ValidationError(
            {"payment_method": "A payment method instance or ID is required."}
        )

    queryset = PaymentProviderPaymentMethod.objects.select_related("provider")

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if for_update:
        queryset = queryset.select_for_update()

    payment_method = queryset.filter(pk=payment_method_id).first()

    if payment_method is None:
        raise ValidationError(
            {"payment_method": "The requested payment method does not exist."}
        )

    return payment_method


def _validate_update_data(update_data: dict[str, Any]) -> None:
    """Validate update field names and reject attempts to change relationships."""
    if not isinstance(update_data, dict):
        raise ValidationError(
            {"update_data": "Payment method update data must be a dictionary."}
        )

    invalid_fields = set(update_data) - PAYMENT_METHOD_UPDATE_FIELDS

    if invalid_fields:
        raise ValidationError(
            {
                "update_data": (
                    "Unsupported payment method fields: "
                    + ", ".join(sorted(invalid_fields))
                )
            }
        )


def _validate_metadata(metadata: dict[str, Any]) -> None:
    """Ensure metadata is a dictionary before assigning it to the model."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Payment method metadata must be a dictionary."}
        )


def _save_payment_method(
    payment_method: PaymentProviderPaymentMethod,
) -> PaymentProviderPaymentMethod:
    """
    Validate and persist a payment method.

    The model's save method also invokes full_clean. Explicit validation here
    ensures service callers receive validation errors before persistence.
    """
    payment_method.full_clean()
    payment_method.save()
    return payment_method


def _validate_operation(operation: str) -> None:
    """Validate a supported payment operation."""
    if operation not in PAYMENT_METHOD_OPERATIONS:
        raise ValidationError(
            {
                "operation": (
                    "Operation must be one of: "
                    + ", ".join(sorted(PAYMENT_METHOD_OPERATIONS))
                )
            }
        )


@transaction.atomic
def create_payment_provider_payment_method(
    *,
    provider=None,
    provider_id=None,
    method_code: str,
    method_name: str,
    method_type: str = PaymentProviderPaymentMethod.PaymentMethodType.OTHER,
    description: str = "",
    status: str = PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
    is_active: bool = False,
    supports_collections: bool = True,
    supports_payouts: bool = False,
    supports_refunds: bool = True,
    supports_cross_border: bool = False,
    supports_recurring: bool = False,
    requires_customer_action: bool = False,
    requires_redirect: bool = False,
    requires_authorization: bool = False,
    minimum_transaction_amount: Decimal | None = None,
    maximum_transaction_amount: Decimal | None = None,
    settlement_delay_days: int = 0,
    effective_from=None,
    effective_until=None,
    display_order: int = 0,
    metadata: dict | None = None,
) -> PaymentProviderPaymentMethod:
    """
    Create a payment method configuration for a payment provider.

    Accepts either a provider model instance or its primary key. The provider
    relationship is validated by the model before the record is persisted.
    """
    if provider is None and provider_id is None:
        raise ValidationError(
            {"provider": "A payment provider or provider ID is required."}
        )

    if provider is not None and provider_id is not None:
        provider_instance_id = getattr(provider, "pk", None)
        if provider_instance_id != provider_id:
            raise ValidationError(
                {"provider": "Supply either provider or provider_id, not both."}
            )

    if metadata is None:
        metadata = {}

    _validate_metadata(metadata)

    payment_method = PaymentProviderPaymentMethod(
        provider=provider if provider is not None else None,
        provider_id=provider_id if provider is None else None,
        method_code=method_code,
        method_name=method_name,
        method_type=method_type,
        description=description,
        status=status,
        is_active=is_active,
        supports_collections=supports_collections,
        supports_payouts=supports_payouts,
        supports_refunds=supports_refunds,
        supports_cross_border=supports_cross_border,
        supports_recurring=supports_recurring,
        requires_customer_action=requires_customer_action,
        requires_redirect=requires_redirect,
        requires_authorization=requires_authorization,
        minimum_transaction_amount=minimum_transaction_amount,
        maximum_transaction_amount=maximum_transaction_amount,
        settlement_delay_days=settlement_delay_days,
        effective_from=effective_from,
        effective_until=effective_until,
        display_order=display_order,
        metadata=metadata,
    )

    return _save_payment_method(payment_method)


@transaction.atomic
def update_payment_provider_payment_method(
    payment_method_or_id,
    *,
    update_data: dict[str, Any] | None = None,
    **kwargs,
) -> PaymentProviderPaymentMethod:
    """
    Update an existing payment method configuration.

    Only explicitly supported configuration fields can be changed. Provider
    reassignment and primary-key modification are intentionally excluded.
    """
    changes = {}

    if update_data is not None:
        if not isinstance(update_data, dict):
            raise ValidationError(
                {"update_data": "Update data must be a dictionary."}
            )
        changes.update(update_data)

    changes.update(kwargs)
    _validate_update_data(changes)

    if not changes:
        return _get_payment_method(payment_method_or_id)

    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    if "metadata" in changes:
        _validate_metadata(changes["metadata"])

    for field, value in changes.items():
        setattr(payment_method, field, value)

    return _save_payment_method(payment_method)


@transaction.atomic
def activate_payment_provider_payment_method(
    payment_method_or_id,
) -> PaymentProviderPaymentMethod:
    """
    Activate a payment method after validating its provider and configuration.

    Activation requires an active, enabled provider, ACTIVE status, a currently
    effective configuration period, and at least one supported primary
    transaction operation.
    """
    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    payment_method.status = (
        PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE
    )
    payment_method.is_active = True

    return _save_payment_method(payment_method)


@transaction.atomic
def deactivate_payment_provider_payment_method(
    payment_method_or_id,
    *,
    status: str = PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
) -> PaymentProviderPaymentMethod:
    """
    Deactivate a payment method and assign a non-active status.

    ACTIVE is rejected because an active status without activation would
    produce an ambiguous configuration state.
    """
    allowed_statuses = {
        PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
        PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
        PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED,
        PaymentProviderPaymentMethod.PaymentMethodStatus.RESTRICTED,
    }

    if status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    "A deactivated payment method must have INACTIVE, PENDING, "
                    "SUSPENDED, or RESTRICTED status."
                )
            }
        )

    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    payment_method.is_active = False
    payment_method.status = status

    return _save_payment_method(payment_method)


@transaction.atomic
def set_payment_provider_payment_method_status(
    payment_method_or_id,
    *,
    status: str,
) -> PaymentProviderPaymentMethod:
    """
    Change a payment method's status.

    Setting ACTIVE also attempts activation and therefore runs all model
    activation validations. Other statuses deactivate the payment method.
    """
    valid_statuses = set(
        PaymentProviderPaymentMethod.PaymentMethodStatus.values
    )

    if status not in valid_statuses:
        raise ValidationError(
            {"status": "Select a valid payment method status."}
        )

    if status == PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE:
        return activate_payment_provider_payment_method(payment_method_or_id)

    return deactivate_payment_provider_payment_method(
        payment_method_or_id,
        status=status,
    )


@transaction.atomic
def delete_payment_provider_payment_method(
    payment_method_or_id,
) -> None:
    """
    Delete a payment method configuration.

    Database relationship protection is preserved; a protected deletion raises
    the corresponding Django database exception.
    """
    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )
    payment_method.delete()


@transaction.atomic
def update_payment_provider_payment_method_metadata(
    payment_method_or_id,
    *,
    metadata: dict,
    merge: bool = False,
) -> PaymentProviderPaymentMethod:
    """
    Replace or merge a payment method's metadata.

    Merge mode preserves existing top-level keys and overwrites keys supplied
    in the new metadata dictionary.
    """
    _validate_metadata(metadata)

    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    if merge:
        updated_metadata = {
            **payment_method.metadata,
            **metadata,
        }
    else:
        updated_metadata = metadata.copy()

    payment_method.metadata = updated_metadata

    return _save_payment_method(payment_method)


@transaction.atomic
def update_payment_provider_payment_method_transaction_limits(
    payment_method_or_id,
    *,
    minimum_transaction_amount: Decimal | None = None,
    maximum_transaction_amount: Decimal | None = None,
) -> PaymentProviderPaymentMethod:
    """
    Update minimum and maximum transaction amounts.

    Pass None to remove a configured limit. The model validates non-negative
    minimums, positive maximums, and the relationship between both limits.
    """
    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    payment_method.minimum_transaction_amount = minimum_transaction_amount
    payment_method.maximum_transaction_amount = maximum_transaction_amount

    return _save_payment_method(payment_method)


@transaction.atomic
def update_payment_provider_payment_method_effective_period(
    payment_method_or_id,
    *,
    effective_from=None,
    effective_until=None,
) -> PaymentProviderPaymentMethod:
    """
    Update the effective period of a payment method.

    The model rejects periods whose end is not later than their start and
    prevents an active method from being moved outside its valid period.
    """
    payment_method = _get_payment_method(
        payment_method_or_id,
        for_update=True,
    )

    payment_method.effective_from = effective_from
    payment_method.effective_until = effective_until

    return _save_payment_method(payment_method)


@transaction.atomic
def update_payment_provider_payment_method_operations(
    payment_method_or_id,
    *,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
    supports_recurring: bool | None = None,
) -> PaymentProviderPaymentMethod:
    """Update the transaction operations supported by a payment method."""
    changes = {
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
        "supports_recurring": supports_recurring,
    }

    changes = {
        field: value
        for field, value in changes.items()
        if value is not None
    }

    return update_payment_provider_payment_method(
        payment_method_or_id,
        update_data=changes,
    )


@transaction.atomic
def update_payment_provider_payment_method_requirements(
    payment_method_or_id,
    *,
    requires_customer_action: bool | None = None,
    requires_redirect: bool | None = None,
    requires_authorization: bool | None = None,
) -> PaymentProviderPaymentMethod:
    """Update customer action, redirect, and authorization requirements."""
    changes = {
        "requires_customer_action": requires_customer_action,
        "requires_redirect": requires_redirect,
        "requires_authorization": requires_authorization,
    }

    changes = {
        field: value
        for field, value in changes.items()
        if value is not None
    }

    return update_payment_provider_payment_method(
        payment_method_or_id,
        update_data=changes,
    )


@transaction.atomic
def set_payment_provider_payment_method_display_order(
    payment_method_or_id,
    *,
    display_order: int,
) -> PaymentProviderPaymentMethod:
    """Set the presentation order for a payment method."""
    if not isinstance(display_order, int) or isinstance(display_order, bool):
        raise ValidationError(
            {"display_order": "Display order must be a non-negative integer."}
        )

    if display_order < 0:
        raise ValidationError(
            {"display_order": "Display order cannot be negative."}
        )

    return update_payment_provider_payment_method(
        payment_method_or_id,
        display_order=display_order,
    )


def get_payment_provider_payment_method(
    payment_method_id,
    *,
    include_inactive: bool = True,
):
    """Retrieve a payment method by its primary key."""
    return get_payment_provider_payment_method_by_id(
        payment_method_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_payment_method_by_code(
    provider_id,
    method_code: str,
    *,
    include_inactive: bool = True,
):
    """Retrieve a provider payment method using its provider-specific code."""
    return get_payment_provider_payment_method_by_provider_and_code(
        provider_id,
        method_code,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods(
    *,
    provider_id=None,
    include_inactive: bool = False,
    status=None,
    method_type=None,
    supports_collections=None,
    supports_payouts=None,
    supports_refunds=None,
    supports_cross_border=None,
    supports_recurring=None,
    requires_customer_action=None,
    requires_redirect=None,
    requires_authorization=None,
    search=None,
):
    """List payment methods using the supported selector filters."""
    return get_payment_provider_payment_methods(
        provider_id=provider_id,
        include_inactive=include_inactive,
        status=status,
        method_type=method_type,
        supports_collections=supports_collections,
        supports_payouts=supports_payouts,
        supports_refunds=supports_refunds,
        supports_cross_border=supports_cross_border,
        supports_recurring=supports_recurring,
        requires_customer_action=requires_customer_action,
        requires_redirect=requires_redirect,
        requires_authorization=requires_authorization,
        search=search,
    )


def list_payment_provider_payment_methods_by_provider(
    provider_id,
    *,
    include_inactive: bool = False,
):
    """List payment methods configured for a specific provider."""
    return get_payment_provider_payment_methods_by_provider(
        provider_id,
        include_inactive=include_inactive,
    )


def list_active_payment_provider_payment_methods(
    *,
    provider_id=None,
    method_type=None,
):
    """List active payment methods, optionally scoped by provider or type."""
    return get_active_payment_provider_payment_methods(
        provider_id=provider_id,
        method_type=method_type,
    )


def list_available_payment_provider_payment_methods(
    *,
    provider_id=None,
    method_type=None,
    operation=None,
):
    """List payment methods currently eligible for transaction processing."""
    if operation is not None:
        _validate_operation(operation)

    return get_available_payment_provider_payment_methods(
        provider_id=provider_id,
        method_type=method_type,
        operation=operation,
    )


def list_payment_provider_payment_methods_by_status(
    status,
    *,
    provider_id=None,
):
    """List payment methods with a particular status."""
    return get_payment_provider_payment_methods_by_status(
        status,
        provider_id=provider_id,
    )


def list_payment_provider_payment_methods_by_type(
    method_type,
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """List payment methods belonging to a particular type."""
    return get_payment_provider_payment_methods_by_type(
        method_type,
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods_supporting_operation(
    operation: str,
    *,
    provider_id=None,
    available_only: bool = False,
):
    """List methods supporting a specified transaction operation."""
    _validate_operation(operation)

    return get_payment_provider_payment_methods_supporting_operation(
        operation,
        provider_id=provider_id,
        available_only=available_only,
    )


def list_payment_provider_payment_methods_requiring_customer_action(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """List methods requiring an additional customer action."""
    return get_payment_provider_payment_methods_requiring_customer_action(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods_requiring_redirect(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """List methods requiring a customer redirect."""
    return get_payment_provider_payment_methods_requiring_redirect(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods_requiring_authorization(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """List methods requiring a separate authorization step."""
    return get_payment_provider_payment_methods_requiring_authorization(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_effective_payment_provider_payment_methods(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """List methods whose configured effective period includes the current time."""
    return get_effective_payment_provider_payment_methods(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_expired_payment_provider_payment_methods(
    *,
    provider_id=None,
):
    """List methods whose effective periods have expired."""
    return get_expired_payment_provider_payment_methods(
        provider_id=provider_id,
    )


def list_future_payment_provider_payment_methods(
    *,
    provider_id=None,
):
    """List methods whose effective periods have not started."""
    return get_future_payment_provider_payment_methods(
        provider_id=provider_id,
    )


def search_payment_provider_payment_methods(
    search_term: str,
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Search payment method codes, names, descriptions, and provider names."""
    return search_payment_provider_payment_methods_selector(
        search_term,
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def search_payment_provider_payment_methods_selector(
    search_term: str,
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Delegate payment method search to the selector layer."""
    return search_payment_provider_payment_methods(
        search_term,
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def filter_payment_provider_payment_method_queryset(
    queryset=None,
    **filters,
):
    """Apply composable selector filters to a payment method queryset."""
    return filter_payment_provider_payment_methods(
        queryset,
        **filters,
    )


def get_payment_provider_payment_method_base_queryset(
    *,
    include_inactive: bool = False,
):
    """Return the optimized base payment method queryset."""
    return get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )


def get_payment_provider_payment_method_codes(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return distinct configured payment method codes."""
    return get_payment_provider_payment_method_codes(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def get_payment_provider_payment_method_types(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return distinct configured payment method types."""
    return get_payment_provider_payment_method_types(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def count_payment_provider_payment_methods(
    *,
    provider_id=None,
    include_inactive: bool = True,
) -> int:
    """Count payment methods matching the requested provider scope."""
    return get_payment_provider_payment_method_count(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def count_payment_provider_payment_methods_by_status(
    *,
    provider_id=None,
):
    """Return payment method counts grouped by status."""
    return get_payment_provider_payment_method_count_by_status(
        provider_id=provider_id,
    )


def count_payment_provider_payment_methods_by_type(
    *,
    provider_id=None,
):
    """Return payment method counts grouped by type."""
    return get_payment_provider_payment_method_count_by_type(
        provider_id=provider_id,
    )


def count_payment_provider_payment_methods_by_provider():
    """Return payment method counts grouped by provider."""
    return get_payment_provider_payment_method_count_by_provider()


def get_payment_provider_payment_method_operation_counts(
    *,
    provider_id=None,
):
    """Return aggregate counts for supported transaction operations."""
    return get_payment_provider_payment_method_operation_counts(
        provider_id=provider_id,
    )


def get_payment_provider_payment_method_requirement_counts(
    *,
    provider_id=None,
):
    """Return aggregate counts for payment processing requirements."""
    return get_payment_provider_payment_method_requirement_counts(
        provider_id=provider_id,
    )


def payment_provider_payment_method_exists(
    *,
    provider_id,
    method_code: str,
    include_inactive: bool = True,
) -> bool:
    """Check whether a provider has a payment method with the supplied code."""
    return payment_provider_payment_method_exists_selector(
        provider_id=provider_id,
        method_code=method_code,
        include_inactive=include_inactive,
    )


def payment_provider_payment_method_exists_selector(
    *,
    provider_id,
    method_code: str,
    include_inactive: bool = True,
) -> bool:
    """Delegate payment method existence checks to the selector layer."""
    return payment_provider_payment_method_exists(
        provider_id=provider_id,
        method_code=method_code,
        include_inactive=include_inactive,
    )


def is_payment_provider_payment_method_available(
    *,
    provider_id,
    method_code: str,
    operation=None,
) -> bool:
    """Check whether a provider payment method is available for processing."""
    if operation is not None:
        _validate_operation(operation)

    return is_payment_provider_payment_method_available_selector(
        provider_id=provider_id,
        method_code=method_code,
        operation=operation,
    )


def is_payment_provider_payment_method_available_selector(
    *,
    provider_id,
    method_code: str,
    operation=None,
) -> bool:
    """Delegate payment method availability checks to the selector layer."""
    return is_payment_provider_payment_method_available(
        provider_id=provider_id,
        method_code=method_code,
        operation=operation,
    )


def list_payment_provider_payment_methods_with_transaction_limits(
    *,
    provider_id=None,
    include_inactive: bool = True,
):
    """List methods having at least one configured transaction limit."""
    return get_payment_provider_payment_methods_with_transaction_limits(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods_with_complete_transaction_limits(
    *,
    provider_id=None,
    include_inactive: bool = True,
):
    """List methods having both minimum and maximum transaction limits."""
    return get_payment_provider_payment_methods_with_complete_transaction_limits(
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_methods_by_settlement_delay(
    *,
    minimum_days=None,
    maximum_days=None,
    provider_id=None,
    include_inactive: bool = True,
):
    """List methods filtered by their expected settlement delay."""
    if minimum_days is not None and minimum_days < 0:
        raise ValidationError(
            {"minimum_days": "Minimum settlement delay cannot be negative."}
        )

    if maximum_days is not None and maximum_days < 0:
        raise ValidationError(
            {"maximum_days": "Maximum settlement delay cannot be negative."}
        )

    if (
        minimum_days is not None
        and maximum_days is not None
        and maximum_days < minimum_days
    ):
        raise ValidationError(
            {
                "maximum_days": (
                    "Maximum settlement delay must be greater than or equal "
                    "to the minimum settlement delay."
                )
            }
        )

    return get_payment_provider_payment_methods_by_settlement_delay(
        minimum_days=minimum_days,
        maximum_days=maximum_days,
        provider_id=provider_id,
        include_inactive=include_inactive,
    )


def list_payment_provider_payment_method_display_list(
    *,
    provider_id=None,
    active_only: bool = True,
    available_only: bool = False,
):
    """Return payment methods ordered for presentation."""
    return get_payment_provider_payment_method_display_list(
        provider_id=provider_id,
        active_only=active_only,
        available_only=available_only,
    )


def list_payment_provider_payment_method_display_order(provider_id):
    """Return all configured methods for a provider in display order."""
    return get_payment_provider_payment_method_display_order(provider_id)


def get_payment_provider_payment_method_metadata(payment_method_id):
    """Retrieve payment method metadata without loading the complete model."""
    return get_payment_provider_payment_method_metadata_selector(
        payment_method_id,
    )


def get_payment_provider_payment_method_metadata_selector(payment_method_id):
    """Delegate metadata retrieval to the selector layer."""
    return get_payment_provider_payment_method_metadata(payment_method_id)