from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.virtual_account_payment_method_selector import (
    VirtualAccountPaymentMethodSelector,
)


class VirtualAccountPaymentMethodService:
    """
    Provides business operations for virtual account payment methods.

    The central PaymentMethod remains the source of truth for ownership,
    provider association, classification, verification, and lifecycle status.
    This service manages only the supplementary virtual account allocation.

    Account numbers and provider references are sensitive financial
    identifiers. Callers must enforce authorization before exposing them.
    Authentication credentials, passwords, PINs, OTPs, session tokens,
    and other security secrets must never be stored in account metadata.
    """

    model = VirtualAccountPaymentMethod
    selector = VirtualAccountPaymentMethodSelector

    UPDATABLE_FIELDS = frozenset(
        {
            "account_type",
            "account_number",
            "account_name",
            "bank_name",
            "bank_code",
            "provider_reference",
            "provider_name",
            "country_code",
            "currency",
            "is_reusable",
            "expires_at",
            "instructions",
            "metadata",
        }
    )

    SECRET_METADATA_KEY_PARTS = (
        "password",
        "passwd",
        "passphrase",
        "pin",
        "otp",
        "token",
        "secret",
        "credential",
        "authorization",
        "authentication",
        "session",
        "api_key",
        "apikey",
        "private_key",
        "access_key",
        "refresh_key",
    )

    @classmethod
    def get_by_id(cls, account_id):
        """Retrieve a virtual account by its primary key."""
        return cls.selector.get_by_id(account_id)

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id):
        """Retrieve the virtual account associated with a payment method."""
        return cls.selector.get_by_payment_method_id(payment_method_id)

    @classmethod
    def get_by_payment_method(cls, payment_method):
        """Retrieve the virtual account associated with a payment method instance."""
        return cls.selector.get_by_payment_method(payment_method)

    @classmethod
    def get_all(cls):
        """Return all virtual account records."""
        return cls.selector.get_all()

    @classmethod
    def get_usable_accounts(cls):
        """Return active, available, unexpired virtual accounts."""
        return cls.selector.get_usable()

    @classmethod
    def get_collection(cls, **filters):
        """Return a virtual account collection using supported selector filters."""
        return cls.selector.get_collection(**filters)

    @classmethod
    def create(
        cls,
        *,
        payment_method=None,
        payment_method_id=None,
        **data,
    ):
        """
        Create a virtual account allocation.

        Accepts either a central PaymentMethod instance or its primary key.
        A payment method can have only one virtual account allocation.
        """
        if payment_method is not None and payment_method_id is not None:
            raise ValidationError(
                {
                    "payment_method": (
                        "Provide either payment_method or payment_method_id, "
                        "not both."
                    )
                }
            )

        if payment_method is not None:
            payment_method_id = getattr(payment_method, "pk", None)

            if not payment_method_id:
                raise ValidationError(
                    {
                        "payment_method": (
                            "A saved payment method instance is required."
                        )
                    }
                )

        if not payment_method_id:
            raise ValidationError(
                {
                    "payment_method": (
                        "A payment method is required to create a "
                        "virtual account."
                    )
                }
            )

        cls._validate_metadata(data.get("metadata", {}))

        if "payment_method" in data or "payment_method_id" in data:
            raise ValidationError(
                {
                    "payment_method": (
                        "The payment method must be supplied through the "
                        "dedicated service argument."
                    )
                }
            )

        try:
            with transaction.atomic():
                if cls.selector.exists_for_payment_method(payment_method_id):
                    raise ValidationError(
                        {
                            "payment_method": (
                                "A virtual account already exists for "
                                "this payment method."
                            )
                        }
                    )

                account = cls.model(
                    payment_method_id=payment_method_id,
                    **data,
                )
                account.full_clean()
                account.save()

                return account

        except IntegrityError as exc:
            raise cls._build_integrity_validation_error(exc) from exc

    @classmethod
    def update(cls, account_id, *, data=None, **changes):
        """
        Update permitted virtual account details.

        Payment method ownership and lifecycle fields cannot be changed
        through this general-purpose update operation. Use the dedicated
        lifecycle methods for status and availability transitions.
        """
        updates = cls._combine_update_data(data, changes)

        if not updates:
            raise ValidationError(
                {"__all__": "At least one update field must be supplied."}
            )

        cls._validate_update_fields(updates)

        if "metadata" in updates:
            cls._validate_metadata(updates["metadata"])

        try:
            with transaction.atomic():
                account = cls._get_locked_account(account_id)

                if account is None:
                    return None

                for field, value in updates.items():
                    setattr(account, field, value)

                account.full_clean()
                account.save()

                return account

        except IntegrityError as exc:
            raise cls._build_integrity_validation_error(exc) from exc

    @classmethod
    def update_metadata(
        cls,
        account_id,
        metadata,
        *,
        merge=True,
    ):
        """
        Replace or merge non-sensitive account metadata.

        Metadata must be a dictionary and must not contain credential-like
        keys at any nesting level.
        """
        cls._validate_metadata(metadata)

        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if merge:
                updated_metadata = {
                    **account.metadata,
                    **metadata,
                }
            else:
                updated_metadata = metadata.copy()

            cls._validate_metadata(updated_metadata)

            account.metadata = updated_metadata
            account.full_clean()
            account.save()

            return account

    @classmethod
    def update_instructions(cls, account_id, instructions):
        """Update customer-facing payment instructions."""
        if instructions is None:
            instructions = ""

        if not isinstance(instructions, str):
            raise ValidationError(
                {"instructions": "Instructions must be a string."}
            )

        return cls.update(
            account_id,
            instructions=instructions,
        )

    @classmethod
    def set_reusable(cls, account_id, is_reusable):
        """Enable or disable reuse of a virtual account."""
        if not isinstance(is_reusable, bool):
            raise ValidationError(
                {"is_reusable": "A boolean value is required."}
            )

        return cls.update(
            account_id,
            is_reusable=is_reusable,
        )

    @classmethod
    def activate(cls, account_id):
        """
        Activate a pending or inactive virtual account.

        Activation does not change the lifecycle status of the associated
        central PaymentMethod.
        """
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status in {
                cls.model.AccountStatus.EXPIRED,
                cls.model.AccountStatus.CLOSED,
            }:
                raise ValidationError(
                    {
                        "status": (
                            "Expired or closed virtual accounts cannot "
                            "be activated."
                        )
                    }
                )

            if account.expires_at and account.expires_at <= timezone.now():
                raise ValidationError(
                    {
                        "expires_at": (
                            "An expired virtual account cannot be activated."
                        )
                    }
                )

            account.status = cls.model.AccountStatus.ACTIVE
            account.is_available = True
            account.full_clean()
            account.save()

            return account

    @classmethod
    def deactivate(cls, account_id):
        """Deactivate a virtual account and make it unavailable."""
        return cls._transition_status(
            account_id,
            status=cls.model.AccountStatus.INACTIVE,
            is_available=False,
        )

    @classmethod
    def mark_pending(cls, account_id):
        """Return a non-terminal virtual account to pending status."""
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status in {
                cls.model.AccountStatus.EXPIRED,
                cls.model.AccountStatus.CLOSED,
            }:
                raise ValidationError(
                    {
                        "status": (
                            "Expired or closed virtual accounts cannot "
                            "be returned to pending status."
                        )
                    }
                )

            account.status = cls.model.AccountStatus.PENDING
            account.is_available = True
            account.full_clean()
            account.save()

            return account

    @classmethod
    def expire(cls, account_id):
        """Mark a virtual account as expired and unavailable."""
        return cls._transition_status(
            account_id,
            status=cls.model.AccountStatus.EXPIRED,
            is_available=False,
        )

    @classmethod
    def close(cls, account_id):
        """Permanently close a virtual account and make it unavailable."""
        return cls._transition_status(
            account_id,
            status=cls.model.AccountStatus.CLOSED,
            is_available=False,
        )

    @classmethod
    def mark_available(cls, account_id):
        """
        Make an eligible active virtual account available.

        Pending, inactive, expired, and closed accounts cannot be made
        available through this operation.
        """
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status != cls.model.AccountStatus.ACTIVE:
                raise ValidationError(
                    {
                        "status": (
                            "Only active virtual accounts can be made "
                            "available."
                        )
                    }
                )

            if account.expires_at and account.expires_at <= timezone.now():
                raise ValidationError(
                    {
                        "expires_at": (
                            "An expired virtual account cannot be made "
                            "available."
                        )
                    }
                )

            account.is_available = True
            account.full_clean()
            account.save()

            return account

    @classmethod
    def mark_unavailable(cls, account_id):
        """
        Make a virtual account unavailable.

        An active account cannot remain active while unavailable under
        the model's validation rules, so it is transitioned to inactive.
        """
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status == cls.model.AccountStatus.ACTIVE:
                account.status = cls.model.AccountStatus.INACTIVE

            account.is_available = False
            account.full_clean()
            account.save()

            return account

    @classmethod
    def extend_expiration(
        cls,
        account_id,
        expires_at=None,
        *,
        days=None,
    ):
        """
        Set or extend a virtual account's expiration date.

        Supply either an explicit future datetime or a positive number
        of days from the current time. Expiration can be removed by using
        the general update operation with expires_at=None.
        """
        if expires_at is not None and days is not None:
            raise ValidationError(
                {
                    "expires_at": (
                        "Provide either expires_at or days, not both."
                    )
                }
            )

        if days is not None:
            if (
                isinstance(days, bool)
                or not isinstance(days, int)
                or days <= 0
            ):
                raise ValidationError(
                    {"days": "Days must be a positive integer."}
                )

            expires_at = timezone.now() + timedelta(days=days)

        if expires_at is None:
            raise ValidationError(
                {
                    "expires_at": (
                        "A future expiration datetime or positive number "
                        "of days is required."
                    )
                }
            )

        if expires_at <= timezone.now():
            raise ValidationError(
                {"expires_at": "The expiration date must be in the future."}
            )

        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status in {
                cls.model.AccountStatus.EXPIRED,
                cls.model.AccountStatus.CLOSED,
            }:
                raise ValidationError(
                    {
                        "status": (
                            "Expired or closed virtual accounts cannot "
                            "have their expiration extended."
                        )
                    }
                )

            account.expires_at = expires_at
            account.full_clean()
            account.save()

            return account

    @classmethod
    def remove_expiration(cls, account_id):
        """Remove the expiration date from an eligible virtual account."""
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            if account.status in {
                cls.model.AccountStatus.EXPIRED,
                cls.model.AccountStatus.CLOSED,
            }:
                raise ValidationError(
                    {
                        "status": (
                            "Expiration cannot be removed from an "
                            "expired or closed virtual account."
                        )
                    }
                )

            account.expires_at = None
            account.full_clean()
            account.save()

            return account

    @classmethod
    def delete(cls, account_id):
        """
        Delete a virtual account allocation.

        The associated central PaymentMethod is not deleted.
        """
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return False

            account.delete()
            return True

    @classmethod
    def exists_for_payment_method(cls, payment_method_id):
        """Check whether a virtual account exists for a payment method."""
        return cls.selector.exists_for_payment_method(payment_method_id)

    @classmethod
    def exists_for_bank_account(cls, bank_code, account_number):
        """Check whether a bank code and account number combination exists."""
        return cls.selector.exists_for_bank_account(
            bank_code,
            account_number,
        )

    @classmethod
    def get_by_bank_account(cls, bank_code, account_number):
        """Retrieve a virtual account by its bank and account number."""
        return cls.selector.get_by_bank_account(
            bank_code,
            account_number,
        )

    @classmethod
    def get_by_provider_reference(cls, provider_reference):
        """Retrieve a virtual account by its provider reference."""
        return cls.selector.get_by_provider_reference(provider_reference)

    @classmethod
    def count_all(cls):
        """Return the total number of virtual account allocations."""
        return cls.selector.count_all()

    @classmethod
    def count_available(cls):
        """Return the number of accounts marked as available."""
        return cls.selector.count_available()

    @classmethod
    def count_usable(cls):
        """Return the number of currently usable virtual accounts."""
        return cls.selector.count_usable()

    @classmethod
    def _transition_status(
        cls,
        account_id,
        *,
        status,
        is_available,
    ):
        """Apply a validated virtual account status transition."""
        with transaction.atomic():
            account = cls._get_locked_account(account_id)

            if account is None:
                return None

            account.status = status
            account.is_available = is_available
            account.full_clean()
            account.save()

            return account

    @classmethod
    def _get_locked_account(cls, account_id):
        """Retrieve and lock a virtual account for a mutation."""
        if not account_id:
            return None

        return (
            cls.selector.get_queryset()
            .select_for_update()
            .filter(pk=account_id)
            .first()
        )

    @classmethod
    def _combine_update_data(cls, data, changes):
        """Combine dictionary and keyword update values safely."""
        if data is None:
            updates = {}
        elif isinstance(data, dict):
            updates = data.copy()
        else:
            raise ValidationError(
                {"data": "Update data must be a dictionary."}
            )

        overlapping_fields = set(updates).intersection(changes)

        if overlapping_fields:
            raise ValidationError(
                {
                    field: "The update field was supplied more than once."
                    for field in overlapping_fields
                }
            )

        updates.update(changes)
        return updates

    @classmethod
    def _validate_update_fields(cls, updates):
        """Reject unsupported and protected update fields."""
        invalid_fields = set(updates) - cls.UPDATABLE_FIELDS

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This field cannot be changed through the general "
                        "virtual account update operation."
                    )
                    for field in invalid_fields
                }
            )

    @classmethod
    def _validate_metadata(cls, metadata):
        """
        Validate metadata structure and reject credential-like keys.

        Secret-key checks are recursive so nested dictionaries and lists
        cannot be used to bypass the metadata restrictions.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        violations = []

        def inspect_value(value, path):
            if isinstance(value, dict):
                for key, nested_value in value.items():
                    normalized_key = str(key).strip().lower().replace("-", "_")
                    compact_key = normalized_key.replace("_", "")

                    if cls._is_secret_metadata_key(
                        normalized_key,
                        compact_key,
                    ):
                        violations.append(path + str(key))
                        continue

                    inspect_value(
                        nested_value,
                        f"{path}{key}.",
                    )

            elif isinstance(value, list):
                for index, nested_value in enumerate(value):
                    inspect_value(
                        nested_value,
                        f"{path}[{index}].",
                    )

        inspect_value(metadata, "")

        if violations:
            raise ValidationError(
                {
                    "metadata": (
                        "Metadata cannot contain authentication credentials "
                        "or security secrets. Remove the following "
                        "credential-like keys: "
                        + ", ".join(violations)
                    )
                }
            )

    @classmethod
    def _is_secret_metadata_key(cls, normalized_key, compact_key):
        """Determine whether a metadata key represents a security secret."""
        for part in cls.SECRET_METADATA_KEY_PARTS:
            normalized_part = part.lower()
            compact_part = normalized_part.replace("_", "")

            if (
                normalized_part in normalized_key
                or compact_part in compact_key
            ):
                return True

        return False

    @classmethod
    def _build_integrity_validation_error(cls, error):
        """Translate database integrity failures into validation errors."""
        message = str(error).lower()

        if (
            "fvap_unique_bank_account" in message
            or (
                "finance_virtual_account_payment_methods.bank_code" in message
                and "account_number" in message
            )
        ):
            return ValidationError(
                {
                    "account_number": (
                        "A virtual account with this bank code and account "
                        "number already exists."
                    )
                }
            )

        if (
            "payment_method_id" in message
            or "virtual_account_details" in message
        ):
            return ValidationError(
                {
                    "payment_method": (
                        "A virtual account already exists for this "
                        "payment method."
                    )
                }
            )

        return ValidationError(
            {
                "__all__": (
                    "The virtual account could not be saved because it "
                    "conflicts with an existing record or database "
                    "constraint."
                )
            }
        )