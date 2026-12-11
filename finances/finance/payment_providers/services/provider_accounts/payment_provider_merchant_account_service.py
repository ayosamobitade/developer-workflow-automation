from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_merchant_account_selector import (
    count_payment_provider_merchant_accounts,
    get_active_payment_provider_merchant_accounts,
    get_disconnected_payment_provider_merchant_accounts,
    get_inactive_payment_provider_merchant_accounts,
    get_merchant_accounts_under_review,
    get_payment_provider_merchant_account_by_external_id,
    get_payment_provider_merchant_account_by_id,
    get_payment_provider_merchant_account_by_id_or_none,
    get_payment_provider_merchant_account_by_reference,
    get_payment_provider_merchant_account_by_registration_number,
    get_payment_provider_merchant_account_count_by_parent,
    get_payment_provider_merchant_account_queryset,
    get_payment_provider_merchant_account_queryset_for_export,
    get_payment_provider_merchant_accounts,
    get_payment_provider_merchant_accounts_by_country,
    get_payment_provider_merchant_accounts_by_status,
    get_payment_provider_merchant_accounts_by_type,
    get_payment_provider_merchant_accounts_for_provider,
    get_payment_provider_merchant_accounts_for_provider_account,
    get_payment_provider_merchant_accounts_with_connection_errors,
    get_pending_payment_provider_merchant_accounts,
    get_recently_created_payment_provider_merchant_accounts,
    get_recently_verified_payment_provider_merchant_accounts,
    get_rejected_payment_provider_merchant_accounts,
    get_suspended_payment_provider_merchant_accounts,
    get_unverified_payment_provider_merchant_accounts,
    get_verified_payment_provider_merchant_accounts,
    payment_provider_merchant_account_exists,
    payment_provider_merchant_account_external_id_exists,
    payment_provider_merchant_account_reference_exists,
    search_payment_provider_merchant_accounts,
    filter_payment_provider_merchant_accounts,
    count_payment_provider_merchant_accounts_by_status,
    count_payment_provider_merchant_accounts_by_type,
)


MerchantAccount = PaymentProviderMerchantAccount


def _save_merchant_account(merchant_account):
    """
    Validate and persist a merchant account.

    Model.save() normalizes merchant data and maintains lifecycle timestamps.
    full_clean() is called explicitly because Django does not automatically
    invoke model validation when save() is called.
    """
    merchant_account.full_clean()
    merchant_account.save()
    return merchant_account


def _get_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    for_update=False,
):
    """
    Resolve a merchant-account instance or primary key.

    Optionally restrict the lookup to a specific parent provider account.
    """
    if isinstance(merchant_account_or_id, MerchantAccount):
        merchant_account_id = merchant_account_or_id.pk
    else:
        merchant_account_id = merchant_account_or_id

    queryset = MerchantAccount.objects.select_related(
        "payment_provider_account",
        "payment_provider_account__payment_provider",
        "created_by",
        "updated_by",
    )

    if for_update:
        queryset = queryset.select_for_update()

    if payment_provider_account is not None:
        return queryset.get(
            pk=merchant_account_id,
            payment_provider_account=payment_provider_account,
        )

    return queryset.get(pk=merchant_account_id)


def _validate_metadata(metadata):
    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Metadata must be a JSON object."}
        )


def _validate_registered_address(registered_address):
    if registered_address is not None and not isinstance(
        registered_address,
        dict,
    ):
        raise ValidationError(
            {
                "registered_address": (
                    "Registered address must be a JSON object."
                )
            }
        )


def _validate_status(status):
    valid_statuses = {
        value for value, _label in MerchantAccount.Status.choices
    }

    if status not in valid_statuses:
        raise ValidationError(
            {"status": "Select a valid merchant account status."}
        )


def _validate_merchant_type(merchant_type):
    valid_types = {
        value for value, _label in MerchantAccount.MerchantType.choices
    }

    if merchant_type not in valid_types:
        raise ValidationError(
            {"merchant_type": "Select a valid merchant type."}
        )


def _synchronize_lifecycle_state(merchant_account, status):
    """
    Synchronize operational availability with the requested lifecycle state.

    Verification is a prerequisite for activation. Other lifecycle states
    disable operational use.
    """
    _validate_status(status)

    if status == MerchantAccount.Status.ACTIVE:
        if merchant_account.status != MerchantAccount.Status.VERIFIED:
            raise ValidationError(
                {
                    "status": (
                        "Only a verified merchant account can be activated."
                    )
                }
            )

        merchant_account.is_active = True
    else:
        merchant_account.is_active = False

    merchant_account.status = status
    merchant_account.last_status_changed_at = timezone.now()


def _apply_optional_updates(merchant_account, values):
    """Apply explicitly supplied update values to a merchant account."""
    text_fields = {
        "name",
        "display_name",
        "reference",
        "external_merchant_id",
        "registration_number",
        "tax_identification_number",
        "registered_country",
        "contact_name",
        "contact_email",
        "contact_phone",
        "website_url",
        "connection_error",
    }

    for field_name, value in values.items():
        if value is None:
            continue

        if field_name == "merchant_type":
            _validate_merchant_type(value)

        elif field_name == "status":
            _validate_status(value)

        elif field_name == "metadata":
            _validate_metadata(value)

        elif field_name == "registered_address":
            _validate_registered_address(value)

        if field_name in text_fields and isinstance(value, str):
            value = value.strip()

        setattr(merchant_account, field_name, value)


@transaction.atomic
def create_payment_provider_merchant_account(
    *,
    payment_provider_account,
    name,
    reference,
    display_name="",
    external_merchant_id="",
    merchant_type=MerchantAccount.MerchantType.COMPANY,
    registration_number="",
    tax_identification_number="",
    registered_country="",
    registered_address=None,
    contact_name="",
    contact_email="",
    contact_phone="",
    website_url="",
    status=MerchantAccount.Status.PENDING,
    is_active=False,
    created_by=None,
    updated_by=None,
    connection_error="",
    metadata=None,
):
    """
    Register a merchant identity under a payment provider account.

    Merchant references and non-empty external merchant identifiers are
    unique within the parent provider account. A merchant cannot become
    operationally active until it has been verified and its parent provider
    integration is operationally active.
    """
    _validate_status(status)
    _validate_merchant_type(merchant_type)
    _validate_metadata(metadata)
    _validate_registered_address(registered_address)

    if status == MerchantAccount.Status.ACTIVE:
        raise ValidationError(
            {
                "status": (
                    "A merchant account must be verified before activation."
                )
            }
        )

    merchant_account = MerchantAccount(
        payment_provider_account=payment_provider_account,
        name=name,
        display_name=display_name,
        reference=reference,
        external_merchant_id=external_merchant_id or "",
        merchant_type=merchant_type,
        registration_number=registration_number,
        tax_identification_number=tax_identification_number,
        registered_country=registered_country,
        registered_address=(
            {} if registered_address is None else registered_address
        ),
        contact_name=contact_name,
        contact_email=contact_email,
        contact_phone=contact_phone,
        website_url=website_url,
        status=status,
        is_active=False,
        created_by=created_by,
        updated_by=updated_by,
        connection_error=connection_error or "",
        metadata={} if metadata is None else metadata,
    )

    if is_active:
        raise ValidationError(
            {
                "is_active": (
                    "A merchant account must be verified before activation."
                )
            }
        )

    return _save_merchant_account(merchant_account)


@transaction.atomic
def update_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    name=None,
    display_name=None,
    reference=None,
    external_merchant_id=None,
    merchant_type=None,
    registration_number=None,
    tax_identification_number=None,
    registered_country=None,
    registered_address=None,
    contact_name=None,
    contact_email=None,
    contact_phone=None,
    website_url=None,
    connection_error=None,
    metadata=None,
    updated_by=None,
):
    """
    Update editable merchant identity, registration, contact, and metadata.

    Passing None leaves a field unchanged. Use an empty string to clear
    supported text fields and an empty dictionary to clear JSON objects.
    Lifecycle changes are handled by dedicated service operations.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    _apply_optional_updates(
        merchant_account,
        {
            "name": name,
            "display_name": display_name,
            "reference": reference,
            "external_merchant_id": external_merchant_id,
            "merchant_type": merchant_type,
            "registration_number": registration_number,
            "tax_identification_number": tax_identification_number,
            "registered_country": registered_country,
            "registered_address": registered_address,
            "contact_name": contact_name,
            "contact_email": contact_email,
            "contact_phone": contact_phone,
            "website_url": website_url,
            "connection_error": connection_error,
            "metadata": metadata,
        },
    )

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def change_payment_provider_merchant_account_status(
    merchant_account_or_id,
    *,
    status,
    payment_provider_account=None,
    updated_by=None,
    connection_error=None,
):
    """
    Change the lifecycle status of a merchant account.

    Operational availability is synchronized with the new lifecycle state.
    Activation is permitted only after verification.
    """
    _validate_status(status)

    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    _synchronize_lifecycle_state(merchant_account, status)

    if connection_error is not None:
        merchant_account.connection_error = connection_error

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def verify_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    verified_at=None,
    payment_provider_account=None,
    updated_by=None,
):
    """
    Mark a merchant account as verified.

    Verification does not activate the merchant. Operational activation
    must be performed explicitly after verification.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account.status = MerchantAccount.Status.VERIFIED
    merchant_account.verified_at = verified_at or timezone.now()
    merchant_account.is_active = False
    merchant_account.last_status_changed_at = timezone.now()

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def activate_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """
    Activate a verified merchant account for provider operations.

    Model validation ensures that the parent provider account and payment
    provider are operationally active where required.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    if merchant_account.status != MerchantAccount.Status.VERIFIED:
        raise ValidationError(
            {
                "status": (
                    "Only a verified merchant account can be activated."
                )
            }
        )

    merchant_account.status = MerchantAccount.Status.ACTIVE
    merchant_account.is_active = True
    merchant_account.last_status_changed_at = timezone.now()

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def deactivate_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """
    Deactivate a merchant account and move it to the inactive lifecycle state.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account.status = MerchantAccount.Status.INACTIVE
    merchant_account.is_active = False
    merchant_account.last_status_changed_at = timezone.now()

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def suspend_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
    connection_error=None,
):
    """Suspend a merchant account and disable operational use."""
    return change_payment_provider_merchant_account_status(
        merchant_account_or_id,
        status=MerchantAccount.Status.SUSPENDED,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def reject_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
    connection_error=None,
):
    """Reject a merchant account and disable operational use."""
    return change_payment_provider_merchant_account_status(
        merchant_account_or_id,
        status=MerchantAccount.Status.REJECTED,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def disconnect_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
    connection_error=None,
):
    """Disconnect a merchant account and disable operational use."""
    return change_payment_provider_merchant_account_status(
        merchant_account_or_id,
        status=MerchantAccount.Status.DISCONNECTED,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
        connection_error=connection_error,
    )


@transaction.atomic
def mark_payment_provider_merchant_account_under_review(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """Move a merchant account into the provider review lifecycle state."""
    return change_payment_provider_merchant_account_status(
        merchant_account_or_id,
        status=MerchantAccount.Status.UNDER_REVIEW,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
    )


@transaction.atomic
def mark_payment_provider_merchant_account_pending(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """Move a merchant account back to the pending lifecycle state."""
    return change_payment_provider_merchant_account_status(
        merchant_account_or_id,
        status=MerchantAccount.Status.PENDING,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
    )


@transaction.atomic
def mark_payment_provider_merchant_account_inactive(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """Move a merchant account into the inactive lifecycle state."""
    return deactivate_payment_provider_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        updated_by=updated_by,
    )


@transaction.atomic
def record_payment_provider_merchant_account_connection_error(
    merchant_account_or_id,
    *,
    connection_error,
    payment_provider_account=None,
    updated_by=None,
):
    """Record the most recent connection error for a merchant account."""
    if (
        not isinstance(connection_error, str)
        or not connection_error.strip()
    ):
        raise ValidationError(
            {
                "connection_error": (
                    "A non-empty connection error must be provided."
                )
            }
        )

    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account.connection_error = connection_error.strip()

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def clear_payment_provider_merchant_account_connection_error(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """Clear the most recently recorded merchant connection error."""
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account.connection_error = ""

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def record_payment_provider_merchant_account_connection(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
    updated_by=None,
):
    """
    Record a successful merchant connection.

    The merchant lifecycle state is not changed by this operation.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account.connection_error = ""

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


@transaction.atomic
def update_payment_provider_merchant_account_metadata(
    merchant_account_or_id,
    *,
    metadata,
    merge=True,
    payment_provider_account=None,
    updated_by=None,
):
    """
    Update non-sensitive merchant metadata.

    By default, supplied keys are merged into existing metadata. Set merge
    to False to replace the metadata object.
    """
    _validate_metadata(metadata)

    if metadata is None:
        raise ValidationError(
            {"metadata": "Metadata must be a JSON object."}
        )

    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    if merge:
        merchant_account.metadata = {
            **(merchant_account.metadata or {}),
            **metadata,
        }
    else:
        merchant_account.metadata = metadata

    if updated_by is not None:
        merchant_account.updated_by = updated_by

    return _save_merchant_account(merchant_account)


def get_payment_provider_merchant_account_service_record(
    merchant_account_id,
):
    """Retrieve a merchant account by primary key or raise DoesNotExist."""
    return get_payment_provider_merchant_account_by_id(merchant_account_id)


def get_payment_provider_merchant_account_service_record_or_none(
    merchant_account_id,
):
    """Retrieve a merchant account by primary key or return None."""
    return get_payment_provider_merchant_account_by_id_or_none(
        merchant_account_id,
    )


def get_payment_provider_merchant_account_service_record_by_reference(
    *,
    payment_provider_account,
    reference,
):
    """Retrieve a merchant account by its parent-scoped reference."""
    return get_payment_provider_merchant_account_by_reference(
        payment_provider_account=payment_provider_account,
        reference=reference,
    )


def get_payment_provider_merchant_account_service_record_by_external_id(
    *,
    payment_provider_account=None,
    external_merchant_id,
):
    """Retrieve a merchant account by its provider-assigned identifier."""
    return get_payment_provider_merchant_account_by_external_id(
        payment_provider_account=payment_provider_account,
        external_merchant_id=external_merchant_id,
    )


def get_payment_provider_merchant_account_service_record_by_registration_number(
    *,
    registration_number,
    payment_provider_account=None,
    registered_country=None,
):
    """Retrieve a merchant account by its business registration number."""
    return get_payment_provider_merchant_account_by_registration_number(
        registration_number=registration_number,
        payment_provider_account=payment_provider_account,
        registered_country=registered_country,
    )


def list_payment_provider_merchant_accounts(**filters):
    """List merchant accounts matching the supplied selector filters."""
    return get_payment_provider_merchant_accounts(**filters)


def list_payment_provider_merchant_accounts_for_provider_account(
    payment_provider_account,
    *,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
):
    """List merchant accounts belonging to a provider account."""
    return get_payment_provider_merchant_accounts_for_provider_account(
        payment_provider_account,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
    )


def list_payment_provider_merchant_accounts_for_provider(
    payment_provider,
    *,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
):
    """List merchant accounts managed by a payment provider."""
    return get_payment_provider_merchant_accounts_for_provider(
        payment_provider,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
    )


def list_active_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    registered_country=None,
):
    """List merchant accounts enabled for provider operations."""
    return get_active_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        registered_country=registered_country,
    )


def list_inactive_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
):
    """List merchant accounts that are not operationally active."""
    return get_inactive_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=status,
    )


def list_pending_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts awaiting initial processing."""
    return get_pending_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_payment_provider_merchant_accounts_under_review(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts currently under provider review."""
    return get_merchant_accounts_under_review(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_verified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    registered_country=None,
):
    """List merchant accounts that have completed provider verification."""
    return get_verified_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        registered_country=registered_country,
    )


def list_unverified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts without a verification timestamp."""
    return get_unverified_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_suspended_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List suspended merchant accounts."""
    return get_suspended_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_rejected_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List rejected merchant accounts."""
    return get_rejected_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_disconnected_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts disconnected from provider operations."""
    return get_disconnected_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_payment_provider_merchant_accounts_with_connection_errors(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts with recorded connection errors."""
    return get_payment_provider_merchant_accounts_with_connection_errors(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def search_payment_provider_merchant_account_service_records(
    search_term,
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
):
    """Search merchant accounts across identity, registration, and contact fields."""
    return search_payment_provider_merchant_accounts(
        search_term,
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
    )


def filter_payment_provider_merchant_account_service_records(
    queryset=None,
    **filters,
):
    """Apply composable selector filters to a merchant-account queryset."""
    return filter_payment_provider_merchant_accounts(
        queryset,
        **filters,
    )


def list_payment_provider_merchant_accounts_by_status(
    status,
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts matching a lifecycle status."""
    return get_payment_provider_merchant_accounts_by_status(
        status,
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_payment_provider_merchant_accounts_by_type(
    merchant_type,
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts matching a merchant type."""
    return get_payment_provider_merchant_accounts_by_type(
        merchant_type,
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_payment_provider_merchant_accounts_by_country(
    registered_country,
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """List merchant accounts registered in a country."""
    return get_payment_provider_merchant_accounts_by_country(
        registered_country,
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def list_recently_created_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
):
    """List the most recently created merchant accounts."""
    return get_recently_created_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        limit=limit,
    )


def list_recently_verified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
):
    """List merchant accounts ordered by their verification timestamp."""
    return get_recently_verified_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        limit=limit,
    )


def get_payment_provider_merchant_account_service_queryset():
    """Return the optimized base queryset for merchant accounts."""
    return get_payment_provider_merchant_account_queryset()


def get_payment_provider_merchant_account_service_queryset_for_export(
    *,
    payment_provider_account=None,
    payment_provider=None,
    statuses=None,
    registered_country=None,
):
    """Return an optimized lazy queryset for merchant-account exports."""
    return get_payment_provider_merchant_account_queryset_for_export(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        statuses=statuses,
        registered_country=registered_country,
    )


def get_payment_provider_merchant_account_service_count(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
):
    """Count merchant accounts matching the supplied filters."""
    return count_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
    )


def get_payment_provider_merchant_account_service_count_by_parent(
    payment_provider_account,
):
    """Count merchant accounts belonging to a parent provider account."""
    return get_payment_provider_merchant_account_count_by_parent(
        payment_provider_account,
    )


def get_payment_provider_merchant_account_service_counts_by_status(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """Return merchant-account counts grouped by lifecycle status."""
    return count_payment_provider_merchant_accounts_by_status(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def get_payment_provider_merchant_account_service_counts_by_type(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """Return merchant-account counts grouped by merchant type."""
    return count_payment_provider_merchant_accounts_by_type(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
    )


def payment_provider_merchant_account_service_record_exists(
    *,
    payment_provider_account=None,
    reference=None,
    external_merchant_id=None,
    exclude_id=None,
):
    """Check whether a merchant account exists for the supplied identity."""
    return payment_provider_merchant_account_exists(
        payment_provider_account=payment_provider_account,
        reference=reference,
        external_merchant_id=external_merchant_id,
        exclude_id=exclude_id,
    )


def payment_provider_merchant_account_reference_exists_for_account(
    *,
    payment_provider_account,
    reference,
    exclude_id=None,
):
    """Check reference uniqueness within a parent provider account."""
    return payment_provider_merchant_account_reference_exists(
        payment_provider_account=payment_provider_account,
        reference=reference,
        exclude_id=exclude_id,
    )


def payment_provider_merchant_account_external_id_exists_for_account(
    *,
    payment_provider_account,
    external_merchant_id,
    exclude_id=None,
):
    """Check external merchant identifier uniqueness within a parent account."""
    return payment_provider_merchant_account_external_id_exists(
        payment_provider_account=payment_provider_account,
        external_merchant_id=external_merchant_id,
        exclude_id=exclude_id,
    )


@transaction.atomic
def delete_payment_provider_merchant_account(
    merchant_account_or_id,
    *,
    payment_provider_account=None,
):
    """
    Delete a merchant account.

    Related records protected by database constraints may prevent deletion.
    Such protection errors are intentionally allowed to propagate.
    """
    merchant_account = _get_merchant_account(
        merchant_account_or_id,
        payment_provider_account=payment_provider_account,
        for_update=True,
    )

    merchant_account_id = merchant_account.pk
    merchant_account.delete()

    return merchant_account_id