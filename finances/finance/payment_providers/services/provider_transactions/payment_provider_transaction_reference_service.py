from typing import Any
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction as db_transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_reference_selector import (
    filter_payment_provider_transaction_references,
    get_payment_provider_transaction_reference_by_id,
    get_payment_provider_transaction_reference_by_id_for_update,
    get_payment_provider_transaction_reference_by_transaction_and_value,
    get_payment_provider_transaction_reference_by_transaction_and_value_for_update,
    get_payment_provider_transaction_references,
    get_payment_provider_transaction_references_by_transaction,
    get_payment_provider_transaction_references_for_update,
    get_payment_provider_transaction_references_by_value,
    get_primary_payment_provider_transaction_reference,
    search_payment_provider_transaction_references,
)


REFERENCE_UPDATE_FIELDS = {
    "reference_type",
    "value",
    "source",
    "description",
    "is_primary",
    "metadata",
}


def _get_transaction_for_update(
    transaction_id: UUID | str,
) -> PaymentProviderTransaction:
    """Retrieve and lock the parent transaction."""
    try:
        return PaymentProviderTransaction.objects.select_for_update().get(
            pk=transaction_id
        )
    except PaymentProviderTransaction.DoesNotExist as exc:
        raise ValidationError(
            {"transaction": _("The specified payment transaction does not exist.")}
        ) from exc


def _validate_reference_type(reference_type: str) -> None:
    """Ensure the supplied reference type is supported by the model."""
    valid_types = {
        choice[0]
        for choice in PaymentProviderTransactionReference.ReferenceType.choices
    }

    if reference_type not in valid_types:
        raise ValidationError(
            {
                "reference_type": _(
                    "The supplied transaction reference type is invalid."
                )
            }
        )


def _normalize_reference_data(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize supported text fields without mutating the caller's dictionary."""
    normalized = dict(data)

    for field in ("value", "source", "description"):
        value = normalized.get(field)

        if isinstance(value, str):
            normalized[field] = value.strip()

    return normalized


def _demote_existing_primary_references(
    transaction_id: UUID | str,
    reference_type: str,
    *,
    exclude_reference_id: UUID | str | None = None,
) -> None:
    """
    Demote any existing primary reference of the same type.

    The parent transaction must already be locked by the caller.
    """
    queryset = get_payment_provider_transaction_references_for_update(
        transaction_id=transaction_id
    ).filter(
        reference_type=reference_type,
        is_primary=True,
    )

    if exclude_reference_id is not None:
        queryset = queryset.exclude(pk=exclude_reference_id)

    for reference in queryset:
        reference.is_primary = False
        reference.save()


def create_payment_provider_transaction_reference(
    *,
    transaction: PaymentProviderTransaction | None = None,
    transaction_id: UUID | str | None = None,
    reference_type: str = PaymentProviderTransactionReference.ReferenceType.PROVIDER,
    value: str,
    source: str = "",
    description: str = "",
    is_primary: bool = False,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionReference:
    """
    Create a transaction reference.

    When the new reference is primary, any existing primary reference with
    the same type for that transaction is demoted within the same transaction.
    """
    if transaction is None and transaction_id is None:
        raise ValidationError(
            {"transaction": _("A payment transaction is required.")}
        )

    if transaction is not None and transaction_id is not None:
        if str(transaction.pk) != str(transaction_id):
            raise ValidationError(
                {
                    "transaction": _(
                        "The transaction and transaction ID do not match."
                    )
                }
            )

    resolved_transaction_id = (
        transaction.pk if transaction is not None else transaction_id
    )

    _validate_reference_type(reference_type)

    data = _normalize_reference_data(
        {
            "value": value,
            "source": source,
            "description": description,
        }
    )

    with db_transaction.atomic():
        locked_transaction = _get_transaction_for_update(
            resolved_transaction_id
        )

        if is_primary:
            _demote_existing_primary_references(
                locked_transaction.pk,
                reference_type,
            )

        reference = PaymentProviderTransactionReference(
            transaction=locked_transaction,
            reference_type=reference_type,
            value=data["value"],
            source=data["source"],
            description=data["description"],
            is_primary=is_primary,
            metadata={} if metadata is None else metadata,
        )

        reference.full_clean()
        reference.save()

        return reference


def get_payment_provider_transaction_reference(
    reference_id: UUID | str,
) -> PaymentProviderTransactionReference:
    """Retrieve a transaction reference or raise a validation error."""
    reference = get_payment_provider_transaction_reference_by_id(reference_id)

    if reference is None:
        raise ValidationError(
            {"reference": _("The requested transaction reference was not found.")}
        )

    return reference


def list_payment_provider_transaction_references(
    *,
    transaction_id: UUID | str | None = None,
    reference_type: str | None = None,
    value: str | None = None,
    source: str | None = None,
    is_primary: bool | None = None,
    provider_id: UUID | str | None = None,
    provider_account_id: UUID | str | None = None,
    environment: str | None = None,
    status_id: UUID | str | None = None,
    created_after=None,
    created_before=None,
    search_term: str | None = None,
):
    """Return transaction references matching the supplied filters."""
    return filter_payment_provider_transaction_references(
        transaction_id=transaction_id,
        reference_type=reference_type,
        value=value,
        source=source,
        is_primary=is_primary,
        provider_id=provider_id,
        provider_account_id=provider_account_id,
        environment=environment,
        status_id=status_id,
        created_after=created_after,
        created_before=created_before,
        search_term=search_term,
    )


def search_payment_provider_transaction_reference_records(
    search_term: str,
):
    """Search transaction references and related transaction identifiers."""
    return search_payment_provider_transaction_references(search_term)


def update_payment_provider_transaction_reference(
    reference_id: UUID | str,
    *,
    updated_by=None,
    **changes: Any,
) -> PaymentProviderTransactionReference:
    """
    Update an existing transaction reference.

    Only reference-specific fields can be changed. The parent transaction
    cannot be reassigned through this operation.
    """
    unsupported_fields = set(changes) - REFERENCE_UPDATE_FIELDS

    if unsupported_fields:
        raise ValidationError(
            {
                field: _("This field cannot be updated through this service.")
                for field in sorted(unsupported_fields)
            }
        )

    if not changes:
        return get_payment_provider_transaction_reference(reference_id)

    normalized_changes = _normalize_reference_data(changes)

    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        locked_transaction = _get_transaction_for_update(
            reference.transaction_id
        )

        new_reference_type = normalized_changes.get(
            "reference_type",
            reference.reference_type,
        )
        new_is_primary = normalized_changes.get(
            "is_primary",
            reference.is_primary,
        )

        _validate_reference_type(new_reference_type)

        if new_is_primary:
            _demote_existing_primary_references(
                locked_transaction.pk,
                new_reference_type,
                exclude_reference_id=reference.pk,
            )

        for field, value in normalized_changes.items():
            setattr(reference, field, value)

        reference.full_clean()
        reference.save()

        return reference


def set_primary_payment_provider_transaction_reference(
    reference_id: UUID | str,
) -> PaymentProviderTransactionReference:
    """
    Make a reference primary for its type within its transaction.

    Any existing primary reference of the same type is demoted atomically.
    """
    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        locked_transaction = _get_transaction_for_update(
            reference.transaction_id
        )

        _demote_existing_primary_references(
            locked_transaction.pk,
            reference.reference_type,
            exclude_reference_id=reference.pk,
        )

        if not reference.is_primary:
            reference.is_primary = True
            reference.save()

        return reference


def unset_primary_payment_provider_transaction_reference(
    reference_id: UUID | str,
) -> PaymentProviderTransactionReference:
    """Remove primary status from a transaction reference."""
    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        _get_transaction_for_update(reference.transaction_id)

        if reference.is_primary:
            reference.is_primary = False
            reference.save()

        return reference


def delete_payment_provider_transaction_reference(
    reference_id: UUID | str,
) -> bool:
    """
    Delete a transaction reference.

    Returns True when a reference was deleted and raises ValidationError
    when the reference does not exist.
    """
    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        _get_transaction_for_update(reference.transaction_id)
        reference.delete()

        return True


def get_or_create_payment_provider_transaction_reference(
    *,
    transaction: PaymentProviderTransaction | None = None,
    transaction_id: UUID | str | None = None,
    reference_type: str = PaymentProviderTransactionReference.ReferenceType.PROVIDER,
    value: str,
    source: str = "",
    description: str = "",
    is_primary: bool = False,
    metadata: dict[str, Any] | None = None,
) -> tuple[PaymentProviderTransactionReference, bool]:
    """
    Retrieve an existing reference or create it.

    Existing records are identified by transaction, reference type, and
    normalized reference value, matching the model's unique constraint.
    """
    if transaction is None and transaction_id is None:
        raise ValidationError(
            {"transaction": _("A payment transaction is required.")}
        )

    if transaction is not None and transaction_id is not None:
        if str(transaction.pk) != str(transaction_id):
            raise ValidationError(
                {
                    "transaction": _(
                        "The transaction and transaction ID do not match."
                    )
                }
            )

    resolved_transaction_id = (
        transaction.pk if transaction is not None else transaction_id
    )

    _validate_reference_type(reference_type)

    normalized_data = _normalize_reference_data(
        {
            "value": value,
            "source": source,
            "description": description,
        }
    )

    with db_transaction.atomic():
        locked_transaction = _get_transaction_for_update(
            resolved_transaction_id
        )

        existing = get_payment_provider_transaction_reference_by_transaction_and_value_for_update(
            locked_transaction.pk,
            normalized_data["value"],
            reference_type,
        )

        if existing is not None:
            return existing, False

        if is_primary:
            _demote_existing_primary_references(
                locked_transaction.pk,
                reference_type,
            )

        reference = PaymentProviderTransactionReference(
            transaction=locked_transaction,
            reference_type=reference_type,
            value=normalized_data["value"],
            source=normalized_data["source"],
            description=normalized_data["description"],
            is_primary=is_primary,
            metadata={} if metadata is None else metadata,
        )

        reference.full_clean()
        reference.save()

        return reference, True


def get_primary_payment_provider_transaction_reference_record(
    transaction_id: UUID | str,
    reference_type: str,
) -> PaymentProviderTransactionReference:
    """Retrieve a primary reference or raise a validation error."""
    reference = get_primary_payment_provider_transaction_reference(
        transaction_id,
        reference_type,
    )

    if reference is None:
        raise ValidationError(
            {
                "reference": _(
                    "No primary reference exists for this transaction and type."
                )
            }
        )

    return reference


def replace_payment_provider_transaction_reference_metadata(
    reference_id: UUID | str,
    metadata: dict[str, Any],
) -> PaymentProviderTransactionReference:
    """Replace a reference's metadata object after validating its structure."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": _("Transaction reference metadata must be a JSON object.")}
        )

    return update_payment_provider_transaction_reference(
        reference_id,
        metadata=metadata,
    )


def merge_payment_provider_transaction_reference_metadata(
    reference_id: UUID | str,
    metadata: dict[str, Any],
) -> PaymentProviderTransactionReference:
    """Merge key-value pairs into an existing reference metadata object."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": _("Transaction reference metadata must be a JSON object.")}
        )

    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        _get_transaction_for_update(reference.transaction_id)

        merged_metadata = dict(reference.metadata)
        merged_metadata.update(metadata)

        reference.metadata = merged_metadata
        reference.full_clean()
        reference.save()

        return reference


def remove_payment_provider_transaction_reference_metadata_keys(
    reference_id: UUID | str,
    keys: list[str] | tuple[str, ...] | set[str],
) -> PaymentProviderTransactionReference:
    """Remove selected keys from a reference's metadata object."""
    if isinstance(keys, str) or not isinstance(keys, (list, tuple, set)):
        raise ValidationError(
            {"keys": _("Metadata keys must be supplied as a collection of strings.")}
        )

    if not all(isinstance(key, str) for key in keys):
        raise ValidationError(
            {"keys": _("Every metadata key must be a string.")}
        )

    with db_transaction.atomic():
        reference = get_payment_provider_transaction_reference_by_id_for_update(
            reference_id
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference": _(
                        "The requested transaction reference was not found."
                    )
                }
            )

        _get_transaction_for_update(reference.transaction_id)

        updated_metadata = dict(reference.metadata)

        for key in keys:
            updated_metadata.pop(key, None)

        reference.metadata = updated_metadata
        reference.full_clean()
        reference.save()

        return reference


def delete_payment_provider_transaction_references_for_transaction(
    transaction_id: UUID | str,
) -> int:
    """
    Delete all references belonging to a transaction.

    Returns the number of deleted reference records.
    """
    with db_transaction.atomic():
        _get_transaction_for_update(transaction_id)

        queryset = get_payment_provider_transaction_references_for_update(
            transaction_id
        )

        count = queryset.count()
        queryset.delete()

        return count


def get_payment_provider_transaction_reference_by_value(
    value: str,
    *,
    transaction_id: UUID | str | None = None,
    reference_type: str | None = None,
) -> PaymentProviderTransactionReference:
    """Retrieve a reference by value and optional transaction/type filters."""
    queryset = get_payment_provider_transaction_references().filter(
        value=value
    )

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    if reference_type:
        queryset = queryset.filter(reference_type=reference_type)

    reference = queryset.first()

    if reference is None:
        raise ValidationError(
            {"reference": _("No transaction reference matches the supplied value.")}
        )

    return reference