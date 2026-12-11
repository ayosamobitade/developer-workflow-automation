from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_sub_account_selector import (
    get_payment_provider_sub_account_by_id,
)


SubAccount = PaymentProviderSubAccount


@transaction.atomic
def create_payment_provider_sub_account(
    *,
    payment_provider_account,
    name,
    reference,
    external_sub_account_id="",
    status=SubAccount.Status.PENDING,
    is_active=None,
    connection_error="",
    metadata=None,
    created_by=None,
):
    """
    Create and validate a payment provider sub-account.

    Sub-accounts are operationally inactive by default until their lifecycle
    explicitly reaches ACTIVE. An active sub-account must belong to an active
    parent provider account.
    """
    if is_active is None:
        is_active = status == SubAccount.Status.ACTIVE

    sub_account = SubAccount(
        payment_provider_account=payment_provider_account,
        name=name,
        reference=reference,
        external_sub_account_id=external_sub_account_id,
        status=status,
        is_active=is_active,
        connection_error=connection_error,
        metadata={} if metadata is None else metadata,
        created_by=created_by,
    )

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def update_payment_provider_sub_account(
    sub_account_id,
    *,
    name=None,
    reference=None,
    external_sub_account_id=None,
    connection_error=None,
    metadata=None,
    updated_by=None,
):
    """
    Update editable identity and operational information.

    Arguments set to None are treated as unchanged. Use an empty string to
    clear optional string fields such as external_sub_account_id or
    connection_error.
    """
    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    if name is not None:
        sub_account.name = name

    if reference is not None:
        sub_account.reference = reference

    if external_sub_account_id is not None:
        sub_account.external_sub_account_id = external_sub_account_id

    if connection_error is not None:
        sub_account.connection_error = connection_error

    if metadata is not None:
        sub_account.metadata = metadata

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def change_payment_provider_sub_account_status(
    sub_account_id,
    *,
    status,
    updated_by=None,
    is_active=None,
):
    """
    Change a sub-account's lifecycle status.

    ACTIVE status requires the sub-account to be operationally active.
    REJECTED status requires it to be operationally inactive.
    Other non-active statuses default to an inactive operational flag.
    """
    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    valid_statuses = {
        choice[0]
        for choice in SubAccount.Status.choices
    }

    if status not in valid_statuses:
        raise ValidationError({
            "status": "Invalid payment provider sub-account status.",
        })

    if is_active is None:
        is_active = status == SubAccount.Status.ACTIVE

    if status == SubAccount.Status.ACTIVE and not is_active:
        raise ValidationError({
            "is_active": "An active sub-account must have is_active=True.",
        })

    if status == SubAccount.Status.REJECTED and is_active:
        raise ValidationError({
            "is_active": "A rejected sub-account cannot be operationally active.",
        })

    sub_account.status = status
    sub_account.is_active = is_active
    sub_account.last_status_changed_at = timezone.now()

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def activate_payment_provider_sub_account(
    sub_account_id,
    *,
    updated_by=None,
):
    """
    Activate a sub-account after validating its parent provider account.
    """
    return change_payment_provider_sub_account_status(
        sub_account_id,
        status=SubAccount.Status.ACTIVE,
        is_active=True,
        updated_by=updated_by,
    )


@transaction.atomic
def deactivate_payment_provider_sub_account(
    sub_account_id,
    *,
    updated_by=None,
):
    """
    Mark a sub-account inactive without changing its lifecycle status.

    This operation does not imply rejection, suspension, or disconnection.
    """
    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    if sub_account.status == SubAccount.Status.ACTIVE:
        sub_account.status = SubAccount.Status.INACTIVE
        sub_account.last_status_changed_at = timezone.now()

    sub_account.is_active = False

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def suspend_payment_provider_sub_account(
    sub_account_id,
    *,
    updated_by=None,
):
    """Suspend a sub-account and disable its operational active flag."""
    return change_payment_provider_sub_account_status(
        sub_account_id,
        status=SubAccount.Status.SUSPENDED,
        is_active=False,
        updated_by=updated_by,
    )


@transaction.atomic
def reject_payment_provider_sub_account(
    sub_account_id,
    *,
    updated_by=None,
):
    """Reject a sub-account and ensure it is operationally inactive."""
    return change_payment_provider_sub_account_status(
        sub_account_id,
        status=SubAccount.Status.REJECTED,
        is_active=False,
        updated_by=updated_by,
    )


@transaction.atomic
def disconnect_payment_provider_sub_account(
    sub_account_id,
    *,
    updated_by=None,
):
    """Mark a sub-account as disconnected and operationally inactive."""
    return change_payment_provider_sub_account_status(
        sub_account_id,
        status=SubAccount.Status.DISCONNECTED,
        is_active=False,
        updated_by=updated_by,
    )


@transaction.atomic
def record_payment_provider_sub_account_connection_error(
    sub_account_id,
    *,
    connection_error,
    updated_by=None,
):
    """
    Record the latest connection error for a sub-account.

    Recording an error does not automatically change its lifecycle status.
    """
    if not isinstance(connection_error, str) or not connection_error.strip():
        raise ValidationError({
            "connection_error": "A non-empty connection error is required.",
        })

    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    sub_account.connection_error = connection_error.strip()

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def clear_payment_provider_sub_account_connection_error(
    sub_account_id,
    *,
    updated_by=None,
):
    """Clear the recorded connection error without changing lifecycle state."""
    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    sub_account.connection_error = ""

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def update_payment_provider_sub_account_metadata(
    sub_account_id,
    *,
    metadata,
    updated_by=None,
):
    """Replace a sub-account's metadata with a validated JSON object."""
    if not isinstance(metadata, dict):
        raise ValidationError({
            "metadata": "Metadata must be a JSON object.",
        })

    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    sub_account.metadata = metadata

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def merge_payment_provider_sub_account_metadata(
    sub_account_id,
    *,
    metadata,
    updated_by=None,
):
    """
    Merge supplied metadata keys into the existing metadata object.

    Existing keys not present in the supplied mapping are preserved.
    """
    if not isinstance(metadata, dict):
        raise ValidationError({
            "metadata": "Metadata must be a JSON object.",
        })

    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    current_metadata = (
        dict(sub_account.metadata)
        if isinstance(sub_account.metadata, dict)
        else {}
    )
    current_metadata.update(metadata)

    sub_account.metadata = current_metadata

    if updated_by is not None:
        sub_account.updated_by = updated_by

    sub_account.full_clean()
    sub_account.save()

    return sub_account


@transaction.atomic
def delete_payment_provider_sub_account(sub_account_id):
    """
    Delete a sub-account.

    Database protection rules and related-object constraints are allowed
    to prevent deletion when the record is still referenced.
    """
    sub_account = get_payment_provider_sub_account_by_id(
        sub_account_id,
        with_relations=False,
    )

    sub_account.delete()


@transaction.atomic
def get_or_create_payment_provider_sub_account(
    *,
    payment_provider_account,
    reference,
    defaults=None,
):
    """
    Retrieve a sub-account by its parent-scoped reference or create it.

    The parent account and reference together form the sub-account's
    organization-defined identity.
    """
    defaults = defaults or {}

    if not isinstance(defaults, dict):
        raise ValidationError({
            "defaults": "Defaults must be a dictionary.",
        })

    sub_account = (
        SubAccount.objects.select_for_update()
        .filter(
            payment_provider_account=payment_provider_account,
            reference=reference,
        )
        .first()
    )

    if sub_account is not None:
        return sub_account, False

    creation_data = dict(defaults)
    creation_data.pop("payment_provider_account", None)
    creation_data.pop("reference", None)

    sub_account = create_payment_provider_sub_account(
        payment_provider_account=payment_provider_account,
        reference=reference,
        **creation_data,
    )

    return sub_account, True