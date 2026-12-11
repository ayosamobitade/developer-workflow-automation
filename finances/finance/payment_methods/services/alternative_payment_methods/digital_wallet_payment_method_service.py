from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.digital_wallet_payment_method_selector import (
    DigitalWalletPaymentMethodSelector,
)


class DigitalWalletPaymentMethodService:
    """
    Provides transactional operations for digital wallet payment methods.

    The central PaymentMethod remains the source of truth for payment method
    ownership, classification, provider association, verification, and
    lifecycle status. This service manages only supplementary digital wallet
    information.

    Sensitive credentials, authentication secrets, passwords, PINs, raw
    account credentials, and provider-issued tokens must not be stored through
    this service.
    """

    model = DigitalWalletPaymentMethod
    selector = DigitalWalletPaymentMethodSelector

    WRITABLE_FIELDS = frozenset(
        {
            "payment_method",
            "payment_method_id",
            "wallet_provider",
            "wallet_provider_name",
            "wallet_type",
            "wallet_display_name",
            "masked_wallet_identifier",
            "is_tokenized",
            "metadata",
        }
    )

    PROTECTED_FIELDS = frozenset(
        {
            "id",
            "pk",
            "created_at",
            "updated_at",
        }
    )

    @classmethod
    @transaction.atomic
    def create(cls, **validated_data) -> DigitalWalletPaymentMethod:
        """
        Create a digital wallet record.

        The model's full_clean() validation is executed by save(), including
        the requirement for a custom provider name when wallet_provider is
        OTHER.
        """
        cls._validate_fields(validated_data)

        if not validated_data.get("payment_method") and not validated_data.get(
            "payment_method_id"
        ):
            raise ValidationError(
                {
                    "payment_method": (
                        "A central payment method is required."
                    )
                }
            )

        wallet = cls.model(**validated_data)
        wallet.full_clean()
        wallet.save()

        return wallet

    @classmethod
    @transaction.atomic
    def update(
        cls,
        wallet_id,
        **validated_data,
    ) -> DigitalWalletPaymentMethod:
        """
        Update an existing digital wallet record.

        Only explicitly supported model fields can be updated. The wallet
        record is locked during the operation to prevent concurrent updates
        from silently overwriting one another.
        """
        if not validated_data:
            raise ValidationError(
                "At least one field must be provided for an update."
            )

        cls._validate_fields(validated_data)

        wallet = cls._get_locked_wallet(wallet_id)

        for field, value in validated_data.items():
            setattr(wallet, field, value)

        wallet.full_clean()
        wallet.save()

        return wallet

    @classmethod
    @transaction.atomic
    def delete(cls, wallet_id) -> bool:
        """
        Delete a digital wallet record.

        The associated central PaymentMethod is not deleted.
        """
        wallet = cls._get_locked_wallet(wallet_id)
        wallet.delete()

        return True

    @classmethod
    @transaction.atomic
    def set_tokenized(
        cls,
        wallet_id,
        is_tokenized: bool,
    ) -> DigitalWalletPaymentMethod:
        """
        Update whether a wallet uses provider-managed tokenization.

        This flag records tokenization status only. It does not store or
        manage provider-issued tokens or credentials.
        """
        if not isinstance(is_tokenized, bool):
            raise ValidationError(
                {
                    "is_tokenized": (
                        "Tokenization status must be a boolean value."
                    )
                }
            )

        wallet = cls._get_locked_wallet(wallet_id)
        wallet.is_tokenized = is_tokenized
        wallet.full_clean()
        wallet.save()

        return wallet

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        wallet_id,
        metadata: dict,
        *,
        merge: bool = True,
    ) -> DigitalWalletPaymentMethod:
        """
        Update non-sensitive wallet metadata.

        By default, supplied keys are merged into the existing metadata.
        Set merge=False to replace the existing metadata entirely.

        Callers are responsible for ensuring that metadata contains no
        credentials, secrets, tokens, PINs, passwords, or authentication
        data.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {
                    "metadata": "Metadata must be a dictionary."
                }
            )

        if not isinstance(merge, bool):
            raise ValidationError(
                {
                    "merge": "The merge option must be a boolean value."
                }
            )

        wallet = cls._get_locked_wallet(wallet_id)

        if merge:
            updated_metadata = deepcopy(wallet.metadata or {})
            updated_metadata.update(deepcopy(metadata))
        else:
            updated_metadata = deepcopy(metadata)

        wallet.metadata = updated_metadata
        wallet.full_clean()
        wallet.save()

        return wallet

    @classmethod
    @transaction.atomic
    def clear_metadata(cls, wallet_id) -> DigitalWalletPaymentMethod:
        """Remove all supplementary metadata from a wallet record."""
        wallet = cls._get_locked_wallet(wallet_id)
        wallet.metadata = {}
        wallet.full_clean()
        wallet.save()

        return wallet

    @classmethod
    def _get_locked_wallet(cls, wallet_id) -> DigitalWalletPaymentMethod:
        """
        Retrieve and lock a wallet record using the selector's optimized
        queryset.
        """
        if wallet_id is None:
            raise ValidationError(
                {
                    "wallet_id": "A wallet ID is required."
                }
            )

        return (
            cls.selector.get_by_id(wallet_id)
            .select_for_update()
            .get()
        )

    @classmethod
    def _validate_fields(cls, values: dict) -> None:
        """
        Reject unsupported or protected model fields before applying changes.
        """
        if not isinstance(values, dict):
            raise ValidationError(
                "Wallet data must be supplied as keyword arguments."
            )

        supplied_fields = set(values)
        protected_fields = supplied_fields & cls.PROTECTED_FIELDS
        unsupported_fields = supplied_fields - cls.WRITABLE_FIELDS

        errors = {}

        if protected_fields:
            errors["protected_fields"] = (
                "The following fields cannot be modified: "
                + ", ".join(sorted(protected_fields))
            )

        if unsupported_fields:
            errors["unsupported_fields"] = (
                "The following fields are not supported: "
                + ", ".join(sorted(unsupported_fields))
            )

        if errors:
            raise ValidationError(errors)