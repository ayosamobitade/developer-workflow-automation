from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.selectors.bank_account_methods.bank_selector import (
    get_available_banks,
    get_bank_by_code,
    get_bank_by_id,
    get_bank_by_slug,
    get_bank_by_swift_code,
    get_bank_queryset,
)


class BankServiceError(Exception):
    """Base exception for bank service operations."""


class BankNotFoundError(BankServiceError):
    """Raised when a requested bank does not exist."""


class BankAlreadyExistsError(BankServiceError):
    """Raised when a bank conflicts with an existing bank record."""


class BankUnavailableError(BankServiceError):
    """Raised when a bank cannot be used for a requested operation."""


def _get_bank_or_raise(bank_id: Any) -> Bank:
    """Retrieve a bank by primary key or raise a service-level exception."""
    bank = get_bank_by_id(bank_id)
    if bank is None:
        raise BankNotFoundError("The requested bank does not exist.")
    return bank


def _translate_integrity_error(exc: IntegrityError) -> BankAlreadyExistsError:
    """Translate database uniqueness conflicts into a domain-level error."""
    return BankAlreadyExistsError(
        "A bank with the supplied country and code, or slug, already exists."
    )


def _validate_bank_data(data: dict[str, Any]) -> dict[str, Any]:
    """
    Validate that input data is a mapping of supported Bank model fields.

    Primary keys and automatically managed timestamps cannot be assigned
    through the service's create or update operations.
    """
    if not isinstance(data, dict):
        raise ValidationError("Bank data must be supplied as a dictionary.")

    protected_fields = {
        "id",
        "pk",
        "created_at",
        "updated_at",
    }

    invalid_fields = protected_fields.intersection(data)
    if invalid_fields:
        raise ValidationError(
            {
                field: "This field cannot be assigned through the bank service."
                for field in sorted(invalid_fields)
            }
        )

    model_fields = {
        field.name
        for field in Bank._meta.concrete_fields
        if field.name not in protected_fields
    }

    unknown_fields = set(data) - model_fields
    if unknown_fields:
        raise ValidationError(
            {
                field: "Unknown bank field."
                for field in sorted(unknown_fields)
            }
        )

    return data.copy()


@transaction.atomic
def create_bank(*, data: dict[str, Any]) -> Bank:
    """
    Create a bank after validating the supplied model fields.

    Model-level validation and slug generation are performed by Bank.save().
    """
    validated_data = _validate_bank_data(data)

    bank = Bank(**validated_data)

    try:
        bank.save()
    except IntegrityError as exc:
        raise _translate_integrity_error(exc) from exc

    return bank


@transaction.atomic
def update_bank(
    *,
    bank_id: Any,
    data: dict[str, Any],
) -> Bank:
    """
    Update an existing bank using the supplied model fields.

    Partial updates are supported. Bank.save() performs model validation
    and maintains the model's generated fields.
    """
    bank = _get_bank_or_raise(bank_id)
    validated_data = _validate_bank_data(data)

    for field, value in validated_data.items():
        setattr(bank, field, value)

    try:
        bank.save()
    except IntegrityError as exc:
        raise _translate_integrity_error(exc) from exc

    return bank


@transaction.atomic
def delete_bank(*, bank_id: Any) -> None:
    """Permanently delete a bank record."""
    bank = _get_bank_or_raise(bank_id)
    bank.delete()


@transaction.atomic
def activate_bank(*, bank_id: Any) -> Bank:
    """Activate a bank so it can be considered for payment methods."""
    bank = _get_bank_or_raise(bank_id)

    if not bank.is_active:
        bank.is_active = True
        bank.save(update_fields=["is_active", "updated_at"])

    return bank


@transaction.atomic
def deactivate_bank(*, bank_id: Any) -> Bank:
    """Deactivate a bank without deleting its directory record."""
    bank = _get_bank_or_raise(bank_id)

    if bank.is_active:
        bank.is_active = False
        bank.save(update_fields=["is_active", "updated_at"])

    return bank


@transaction.atomic
def verify_bank(*, bank_id: Any) -> Bank:
    """Mark a bank's directory information as verified."""
    bank = _get_bank_or_raise(bank_id)

    if not bank.is_verified:
        bank.is_verified = True
        bank.save(update_fields=["is_verified", "updated_at"])

    return bank


@transaction.atomic
def unverify_bank(*, bank_id: Any) -> Bank:
    """Revoke a bank's verified status."""
    bank = _get_bank_or_raise(bank_id)

    if bank.is_verified:
        bank.is_verified = False
        bank.save(update_fields=["is_verified", "updated_at"])

    return bank


@transaction.atomic
def set_bank_availability(
    *,
    bank_id: Any,
    is_active: bool,
    is_verified: bool,
) -> Bank:
    """
    Set the active and verified states of a bank.

    A bank is available only when both values are True.
    """
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": "A boolean value is required."}
        )

    if not isinstance(is_verified, bool):
        raise ValidationError(
            {"is_verified": "A boolean value is required."}
        )

    bank = _get_bank_or_raise(bank_id)

    if (
        bank.is_active != is_active
        or bank.is_verified != is_verified
    ):
        bank.is_active = is_active
        bank.is_verified = is_verified
        bank.save(update_fields=["is_active", "is_verified", "updated_at"])

    return bank


def get_bank(*, bank_id: Any) -> Bank:
    """Retrieve a bank by its primary key."""
    return _get_bank_or_raise(bank_id)


def get_bank_by_slug_or_raise(*, slug: str) -> Bank:
    """Retrieve a bank by slug or raise BankNotFoundError."""
    bank = get_bank_by_slug(slug)
    if bank is None:
        raise BankNotFoundError("No bank was found with the supplied slug.")
    return bank


def get_bank_by_code_or_raise(
    *,
    country_code: str,
    code: str,
) -> Bank:
    """Retrieve a bank by its country-specific code."""
    bank = get_bank_by_code(country_code, code)
    if bank is None:
        raise BankNotFoundError(
            "No bank was found with the supplied country and bank code."
        )
    return bank


def get_bank_by_swift_code_or_raise(*, swift_code: str) -> Bank:
    """Retrieve a bank by its SWIFT/BIC code."""
    bank = get_bank_by_swift_code(swift_code)
    if bank is None:
        raise BankNotFoundError(
            "No bank was found with the supplied SWIFT/BIC code."
        )
    return bank


def list_banks(**filters: Any):
    """Return banks matching the supported selector filters."""
    return get_bank_queryset(**filters)


def list_available_banks(*, country_code: str | None = None):
    """Return banks eligible for selection in new payment methods."""
    return get_available_banks(country_code=country_code)


def require_available_bank(*, bank_id: Any) -> Bank:
    """
    Retrieve a bank and ensure it is active and verified.

    Use this operation when associating a bank with a new payment method.
    """
    bank = _get_bank_or_raise(bank_id)

    if not bank.is_available:
        raise BankUnavailableError(
            "The selected bank is inactive or has not been verified."
        )

    return bank


@transaction.atomic
def update_bank_transfer_support(
    *,
    bank_id: Any,
    supports_local_transfers: bool | None = None,
    supports_international_transfers: bool | None = None,
) -> Bank:
    """Update the bank's supported domestic and international transfers."""
    updates = {}

    if supports_local_transfers is not None:
        if not isinstance(supports_local_transfers, bool):
            raise ValidationError(
                {
                    "supports_local_transfers": (
                        "A boolean value is required."
                    )
                }
            )
        updates["supports_local_transfers"] = supports_local_transfers

    if supports_international_transfers is not None:
        if not isinstance(supports_international_transfers, bool):
            raise ValidationError(
                {
                    "supports_international_transfers": (
                        "A boolean value is required."
                    )
                }
            )
        updates["supports_international_transfers"] = (
            supports_international_transfers
        )

    if not updates:
        raise ValidationError(
            "At least one transfer capability must be supplied."
        )

    bank = _get_bank_or_raise(bank_id)

    changed_fields = [
        field
        for field, value in updates.items()
        if getattr(bank, field) != value
    ]

    if changed_fields:
        for field in changed_fields:
            setattr(bank, field, updates[field])

        bank.save(update_fields=[*changed_fields, "updated_at"])

    return bank


@transaction.atomic
def update_bank_metadata(
    *,
    bank_id: Any,
    metadata: dict[str, Any],
    merge: bool = True,
) -> Bank:
    """
    Replace or merge a bank's metadata.

    By default, supplied keys are merged into the existing metadata.
    Set merge=False to replace the metadata dictionary completely.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Bank metadata must be a dictionary."}
        )

    if not isinstance(merge, bool):
        raise ValidationError(
            {"merge": "A boolean value is required."}
        )

    bank = _get_bank_or_raise(bank_id)

    if merge:
        updated_metadata = {
            **bank.metadata,
            **metadata,
        }
    else:
        updated_metadata = metadata.copy()

    if bank.metadata != updated_metadata:
        bank.metadata = updated_metadata
        bank.save(update_fields=["metadata", "updated_at"])

    return bank


@transaction.atomic
def update_bank_display_order(
    *,
    bank_id: Any,
    display_order: int,
) -> Bank:
    """Update a bank's position in directory display ordering."""
    if isinstance(display_order, bool) or not isinstance(display_order, int):
        raise ValidationError(
            {"display_order": "A non-negative integer is required."}
        )

    if display_order < 0:
        raise ValidationError(
            {"display_order": "Display order cannot be negative."}
        )

    bank = _get_bank_or_raise(bank_id)

    if bank.display_order != display_order:
        bank.display_order = display_order
        bank.save(update_fields=["display_order", "updated_at"])

    return bank


@transaction.atomic
def update_bank_transfer_identifiers(
    *,
    bank_id: Any,
    swift_code: str | None = None,
    routing_number: str | None = None,
) -> Bank:
    """Update the bank's optional SWIFT/BIC and routing identifiers."""
    updates = {}

    if swift_code is not None:
        if not isinstance(swift_code, str):
            raise ValidationError(
                {"swift_code": "A string value is required."}
            )
        updates["swift_code"] = swift_code.strip().upper()

    if routing_number is not None:
        if not isinstance(routing_number, str):
            raise ValidationError(
                {"routing_number": "A string value is required."}
            )
        updates["routing_number"] = routing_number.strip()

    if not updates:
        raise ValidationError(
            "At least one bank transfer identifier must be supplied."
        )

    bank = _get_bank_or_raise(bank_id)

    changed_fields = [
        field
        for field, value in updates.items()
        if getattr(bank, field) != value
    ]

    if changed_fields:
        for field in changed_fields:
            setattr(bank, field, updates[field])

        bank.save(update_fields=[*changed_fields, "updated_at"])

    return bank