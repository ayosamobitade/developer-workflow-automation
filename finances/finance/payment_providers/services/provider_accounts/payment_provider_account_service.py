from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_account_selector import (
    get_active_payment_provider_accounts,
    get_default_payment_provider_account,
    get_default_payment_provider_account_for_organization,
    get_latest_payment_provider_account,
    get_payment_provider_account_by_external_id,
    get_payment_provider_account_by_id_or_raise,
    get_payment_provider_account_by_reference,
    get_payment_provider_account_count,
    get_payment_provider_account_for_organization,
    get_payment_provider_account_for_provider,
    get_payment_provider_account_queryset,
    get_payment_provider_accounts,
    get_payment_provider_accounts_connected_since,
    get_payment_provider_accounts_for_organization,
    get_payment_provider_accounts_for_provider,
    get_payment_provider_accounts_requiring_attention,
    get_payment_provider_accounts_with_connection_errors,
    get_payment_provider_accounts_with_recent_transactions,
)


Account = PaymentProviderAccount


def _save_account(account, *, update_fields=None):
    """
    Validate and persist a provider account.

    Model.save() normalizes values and maintains lifecycle timestamps.
    full_clean() is called explicitly because Django does not invoke model
    validation automatically when save() is called.
    """
    account.full_clean()

    if update_fields is None:
        account.save()
    else:
        fields = set(update_fields)
        fields.add("updated_at")
        account.save(update_fields=fields)

    return account


def _get_account(account_or_id, *, organization=None, for_update=False):
    """
    Resolve an account instance or primary key, optionally scoped to an
    organization.
    """
    if isinstance(account_or_id, Account):
        account_id = account_or_id.pk
    else:
        account_id = account_or_id

    queryset = Account.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    )

    if for_update:
        queryset = queryset.select_for_update()

    if organization is not None:
        return queryset.get(
            pk=account_id,
            organization=organization,
        )

    return queryset.get(pk=account_id)


def _validate_metadata(metadata):
    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError({"metadata": "Metadata must be a JSON object."})


def _validate_status(status):
    valid_statuses = {value for value, _label in Account.Status.choices}

    if status not in valid_statuses:
        raise ValidationError({"status": "Select a valid account status."})


def _validate_environment(environment):
    valid_environments = {
        value for value, _label in Account.Environment.choices
    }

    if environment not in valid_environments:
        raise ValidationError(
            {"environment": "Select a valid account environment."}
        )


def _clear_default_accounts(
    *,
    organization,
    payment_provider,
    environment,
    exclude_account_id=None,
):
    """
    Clear any existing default account for the same organization, provider,
    and environment.

    The caller must execute this operation inside a transaction.
    """
    accounts = Account.objects.select_for_update().filter(
        organization=organization,
        payment_provider=payment_provider,
        environment=environment,
        is_default=True,
    )

    if exclude_account_id is not None:
        accounts = accounts.exclude(pk=exclude_account_id)

    accounts.update(
        is_default=False,
        updated_at=timezone.now(),
    )


@transaction.atomic
def create_payment_provider_account(
    *,
    organization,
    payment_provider,
    account_name,
    account_reference,
    environment=Account.Environment.TEST,
    external_account_id="",
    status=Account.Status.PENDING,
    is_active=True,
    is_default=False,
    created_by=None,
    updated_by=None,
    connection_error="",
    last_connected_at=None,
    last_successful_transaction_at=None,
    metadata=None,
):
    """
    Create a provider account for an organization.

    Account references are unique within an organization and payment
    provider. Default accounts are unique per organization, provider, and
    environment.
    """
    _validate_status(status)
    _validate_environment(environment)
    _validate_metadata(metadata)

    account = Account(
        organization=organization,
        payment_provider=payment_provider,
        account_name=account_name,
        account_reference=account_reference,
        external_account_id=external_account_id or "",
        status=status,
        environment=environment,
        is_active=is_active,
        is_default=False,
        created_by=created_by,
        updated_by=updated_by,
        connection_error=connection_error or "",
        last_connected_at=last_connected_at,
        last_successful_transaction_at=last_successful_transaction_at,
        metadata={} if metadata is None else metadata,
    )

    if is_default:
        if status != Account.Status.ACTIVE or not is_active:
            raise ValidationError(
                {
                    "is_default": (
                        "A default account must have active status and "
                        "is_active=True."
                    )
                }
            )

        _clear_default_accounts(
            organization=organization,
            payment_provider=payment_provider,
            environment=environment,
        )
        account.is_default = True

    return _save_account(account)


@transaction.atomic
def update_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    account_name=None,
    account_reference=None,
    external_account_id=None,
    payment_provider=None,
    environment=None,
    status=None,
    is_active=None,
    is_default=None,
    connection_error=None,
    last_connected_at=None,
    last_successful_transaction_at=None,
    metadata=None,
    updated_by=None,
):
    """
    Update editable provider-account details.

    Passing None leaves an optional field unchanged. Use an empty string to
    clear supported text fields.
    """
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    previous_default_scope = (
        account.organization_id,
        account.payment_provider_id,
        account.environment,
    )

    if account_name is not None:
        account.account_name = account_name

    if account_reference is not None:
        account.account_reference = account_reference

    if external_account_id is not None:
        account.external_account_id = external_account_id

    if payment_provider is not None:
        account.payment_provider = payment_provider

    if environment is not None:
        _validate_environment(environment)
        account.environment = environment

    if status is not None:
        _validate_status(status)
        account.status = status

    if is_active is not None:
        account.is_active = is_active

    if connection_error is not None:
        account.connection_error = connection_error

    if last_connected_at is not None:
        account.last_connected_at = last_connected_at

    if last_successful_transaction_at is not None:
        account.last_successful_transaction_at = (
            last_successful_transaction_at
        )

    if metadata is not None:
        _validate_metadata(metadata)
        account.metadata = metadata

    if updated_by is not None:
        account.updated_by = updated_by

    if is_default is not None:
        account.is_default = is_default

    if account.is_default:
        if (
            account.status != Account.Status.ACTIVE
            or not account.is_active
        ):
            raise ValidationError(
                {
                    "is_default": (
                        "A default account must have active status and "
                        "is_active=True."
                    )
                }
            )

        current_default_scope = (
            account.organization_id,
            account.payment_provider_id,
            account.environment,
        )

        if current_default_scope != previous_default_scope or is_default:
            _clear_default_accounts(
                organization=account.organization,
                payment_provider=account.payment_provider,
                environment=account.environment,
                exclude_account_id=account.pk,
            )

    elif is_default is False:
        account.is_default = False

    return _save_account(account)


@transaction.atomic
def change_payment_provider_account_status(
    account_or_id,
    *,
    status,
    organization=None,
    is_active=None,
    updated_by=None,
    connection_error=None,
):
    """
    Change the lifecycle status of a provider account.

    Operational availability is synchronized with lifecycle status.
    """
    _validate_status(status)

    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    previous_status = account.status

    account.status = status

    if is_active is not None:
        account.is_active = is_active
    elif status == Account.Status.ACTIVE:
        account.is_active = True
    elif status in {
        Account.Status.SUSPENDED,
        Account.Status.INACTIVE,
        Account.Status.REJECTED,
        Account.Status.DISCONNECTED,
    }:
        account.is_active = False

    if status != Account.Status.ACTIVE:
        account.is_default = False

    if connection_error is not None:
        account.connection_error = connection_error

    if updated_by is not None:
        account.updated_by = updated_by

    if previous_status != status:
        account.last_status_changed_at = timezone.now()

    return _save_account(account)


@transaction.atomic
def activate_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """Activate a provider account for operational use."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.ACTIVE,
        organization=organization,
        is_active=True,
        updated_by=updated_by,
    )


@transaction.atomic
def deactivate_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """Deactivate a provider account without changing its lifecycle status."""
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.is_active = False
    account.is_default = False

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={
            "is_active",
            "is_default",
            "updated_by",
        },
    )


@transaction.atomic
def verify_payment_provider_account(
    account_or_id,
    *,
    verified_at=None,
    organization=None,
    updated_by=None,
):
    """Mark a provider account as verified."""
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.status = Account.Status.VERIFIED
    account.verified_at = verified_at or timezone.now()
    account.is_default = False
    account.last_status_changed_at = timezone.now()

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={
            "status",
            "verified_at",
            "is_default",
            "last_status_changed_at",
            "updated_by",
        },
    )


@transaction.atomic
def suspend_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
    connection_error=None,
):
    """Suspend a provider account and disable operational use."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.SUSPENDED,
        organization=organization,
        is_active=False,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def reject_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
    connection_error=None,
):
    """Reject a provider account and disable operational use."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.REJECTED,
        organization=organization,
        is_active=False,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def disconnect_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
    connection_error=None,
):
    """Disconnect a provider account and disable operational use."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.DISCONNECTED,
        organization=organization,
        is_active=False,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def mark_payment_provider_account_under_review(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """Move a provider account into the review lifecycle state."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.UNDER_REVIEW,
        organization=organization,
        is_active=False,
        updated_by=updated_by,
    )


@transaction.atomic
def mark_payment_provider_account_inactive(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """Move a provider account into the inactive lifecycle state."""
    return change_payment_provider_account_status(
        account_or_id,
        status=Account.Status.INACTIVE,
        organization=organization,
        is_active=False,
        updated_by=updated_by,
    )


@transaction.atomic
def set_default_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """
    Set an account as the default for its organization, provider, and
    environment.

    The account must already have active lifecycle status and be operationally
    active.
    """
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    if account.status != Account.Status.ACTIVE or not account.is_active:
        raise ValidationError(
            {
                "is_default": (
                    "Only an operationally active account can be the "
                    "default account."
                )
            }
        )

    _clear_default_accounts(
        organization=account.organization,
        payment_provider=account.payment_provider,
        environment=account.environment,
        exclude_account_id=account.pk,
    )

    account.is_default = True

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={"is_default", "updated_by"},
    )


@transaction.atomic
def unset_default_payment_provider_account(
    account_or_id,
    *,
    organization=None,
    updated_by=None,
):
    """Remove an account's default designation."""
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.is_default = False

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={"is_default", "updated_by"},
    )


@transaction.atomic
def record_payment_provider_account_connection(
    account_or_id,
    *,
    connected_at=None,
    organization=None,
    updated_by=None,
    clear_connection_error=True,
):
    """
    Record a successful connection to the payment provider.

    This operation updates connection information without changing the
    account's lifecycle status.
    """
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.last_connected_at = connected_at or timezone.now()

    if clear_connection_error:
        account.connection_error = ""

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={
            "last_connected_at",
            "connection_error",
            "updated_by",
        },
    )


@transaction.atomic
def record_payment_provider_account_connection_error(
    account_or_id,
    *,
    connection_error,
    organization=None,
    updated_by=None,
):
    """Record the most recent connection error for an account."""
    if not isinstance(connection_error, str) or not connection_error.strip():
        raise ValidationError(
            {
                "connection_error": (
                    "A non-empty connection error must be provided."
                )
            }
        )

    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.connection_error = connection_error.strip()

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={"connection_error", "updated_by"},
    )


@transaction.atomic
def record_payment_provider_account_successful_transaction(
    account_or_id,
    *,
    transaction_at=None,
    organization=None,
    updated_by=None,
):
    """Record the timestamp of the most recent successful transaction."""
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account.last_successful_transaction_at = (
        transaction_at or timezone.now()
    )

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={
            "last_successful_transaction_at",
            "updated_by",
        },
    )


@transaction.atomic
def update_payment_provider_account_metadata(
    account_or_id,
    *,
    metadata,
    merge=True,
    organization=None,
    updated_by=None,
):
    """
    Update an account's non-sensitive metadata.

    By default, supplied keys are merged into existing metadata. Set merge
    to False to replace the metadata object.
    """
    _validate_metadata(metadata)

    if metadata is None:
        raise ValidationError(
            {"metadata": "Metadata must be a JSON object."}
        )

    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    if merge:
        account.metadata = {
            **(account.metadata or {}),
            **metadata,
        }
    else:
        account.metadata = metadata

    if updated_by is not None:
        account.updated_by = updated_by

    return _save_account(
        account,
        update_fields={"metadata", "updated_by"},
    )


def get_payment_provider_account_service_record(account_id):
    """Retrieve a provider account by its primary key or raise DoesNotExist."""
    return get_payment_provider_account_by_id_or_raise(account_id)


def get_payment_provider_account_service_record_for_organization(
    organization,
    account_id,
):
    """Retrieve an account belonging to an organization, or return None."""
    return get_payment_provider_account_for_organization(
        organization,
        account_id,
    )


def get_payment_provider_account_service_record_for_provider(
    payment_provider,
    account_id,
):
    """Retrieve an account belonging to a provider, or return None."""
    return get_payment_provider_account_for_provider(
        payment_provider,
        account_id,
    )


def get_payment_provider_account_service_record_by_reference(
    *,
    organization,
    payment_provider,
    account_reference,
):
    """Retrieve an account by its organization-scoped provider reference."""
    return get_payment_provider_account_by_reference(
        organization=organization,
        payment_provider=payment_provider,
        account_reference=account_reference,
    )


def get_payment_provider_account_service_record_by_external_id(
    *,
    payment_provider,
    external_account_id,
):
    """Retrieve an account by its provider-assigned external identifier."""
    return get_payment_provider_account_by_external_id(
        payment_provider=payment_provider,
        external_account_id=external_account_id,
    )


def list_payment_provider_accounts(**filters):
    """Return provider accounts matching the supplied selector filters."""
    return get_payment_provider_accounts(**filters)


def list_payment_provider_accounts_for_organization(
    organization,
    *,
    status=None,
    environment=None,
    is_active=None,
    is_default=None,
):
    """List provider accounts owned by an organization."""
    return get_payment_provider_accounts_for_organization(
        organization,
        status=status,
        environment=environment,
        is_active=is_active,
        is_default=is_default,
    )


def list_payment_provider_accounts_for_provider(
    payment_provider,
    *,
    organization=None,
    status=None,
    environment=None,
    is_active=None,
    is_default=None,
):
    """List accounts associated with a payment provider."""
    return get_payment_provider_accounts_for_provider(
        payment_provider,
        organization=organization,
        status=status,
        environment=environment,
        is_active=is_active,
        is_default=is_default,
    )


def list_active_payment_provider_accounts(
    *,
    organization=None,
    organization_id=None,
    payment_provider=None,
    payment_provider_id=None,
    environment=None,
):
    """List operationally active provider accounts."""
    return get_active_payment_provider_accounts(
        organization=organization,
        organization_id=organization_id,
        payment_provider=payment_provider,
        payment_provider_id=payment_provider_id,
        environment=environment,
    )


def list_payment_provider_accounts_requiring_attention(
    *,
    organization=None,
    payment_provider=None,
):
    """List accounts that are pending review or are not operational."""
    return get_payment_provider_accounts_requiring_attention(
        organization=organization,
        payment_provider=payment_provider,
    )


def list_payment_provider_accounts_with_connection_errors(
    *,
    organization=None,
    payment_provider=None,
):
    """List accounts with recorded connection errors."""
    return get_payment_provider_accounts_with_connection_errors(
        organization=organization,
        payment_provider=payment_provider,
    )


def list_payment_provider_accounts_connected_since(
    timestamp,
    *,
    organization=None,
    payment_provider=None,
):
    """List accounts connected on or after the supplied timestamp."""
    return get_payment_provider_accounts_connected_since(
        timestamp,
        organization=organization,
        payment_provider=payment_provider,
    )


def list_payment_provider_accounts_with_recent_transactions(
    timestamp=None,
    *,
    organization=None,
    payment_provider=None,
):
    """List accounts with successful transactions after a timestamp."""
    return get_payment_provider_accounts_with_recent_transactions(
        timestamp,
        organization=organization,
        payment_provider=payment_provider,
    )


def get_default_payment_provider_account_service_record(
    organization,
    payment_provider,
    *,
    environment=Account.Environment.TEST,
):
    """Retrieve the active default account for an organization and provider."""
    return get_default_payment_provider_account(
        organization,
        payment_provider,
        environment=environment,
    )


def get_default_payment_provider_account_for_organization_service_record(
    organization,
    *,
    environment=Account.Environment.TEST,
):
    """Retrieve the default account for an organization and environment."""
    return get_default_payment_provider_account_for_organization(
        organization,
        environment=environment,
    )


def get_latest_payment_provider_account_service_record(
    *,
    organization=None,
    payment_provider=None,
    environment=None,
    status=None,
):
    """Retrieve the most recently created matching provider account."""
    return get_latest_payment_provider_account(
        organization=organization,
        payment_provider=payment_provider,
        environment=environment,
        status=status,
    )


def get_payment_provider_account_service_queryset():
    """Return the optimized base queryset for provider accounts."""
    return get_payment_provider_account_queryset()


def get_payment_provider_account_service_count(
    *,
    organization=None,
    payment_provider=None,
    status=None,
    environment=None,
    is_active=None,
):
    """Count provider accounts matching the supplied filters."""
    return get_payment_provider_account_count(
        organization=organization,
        payment_provider=payment_provider,
        status=status,
        environment=environment,
        is_active=is_active,
    )


@transaction.atomic
def delete_payment_provider_account(
    account_or_id,
    *,
    organization=None,
):
    """
    Delete a provider account.

    Related records using PROTECT may prevent deletion. Such database
    protection errors are intentionally allowed to propagate to the caller.
    """
    account = _get_account(
        account_or_id,
        organization=organization,
        for_update=True,
    )

    account_id = account.pk
    account.delete()

    return account_id