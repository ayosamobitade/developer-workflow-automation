from typing import Any, Optional
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.bank_account_methods.bank_account_details import (
    BankAccountDetails,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_details_selector import (
    bank_account_details_exists,
    get_available_bank_account_details,
    get_bank_account_details_by_bank_account_payment_method_id,
    get_bank_account_details_by_bank_id,
    get_bank_account_details_by_currency,
    get_bank_account_details_by_fingerprint,
    get_bank_account_details_by_id,
    get_bank_account_details_by_payment_method_id,
    get_bank_account_details_by_account_type,
    get_bank_account_details_count,
    get_bank_account_details_queryset,
    get_business_bank_account_details,
    get_personal_bank_account_details,
)


class BankAccountDetailsService:
    """
    Manage account-specific details for saved bank account payment methods.

    Account-number encryption and fingerprint generation must be performed
    by the application's approved security services before calling create().
    This service accepts only encrypted account-number bytes, an HMAC
    fingerprint, and the final four display digits. It never accepts or
    persists plaintext account numbers or banking credentials.

    Account-number material is immutable after creation through this service.
    Replacing it requires a dedicated security workflow that obtains newly
    encrypted material and a corresponding HMAC fingerprint.

    The canonical PaymentMethod and BankAccountPaymentMethod remain the
    sources of truth for payment-method identity, verification, and
    availability. This service manages only supplementary account details.
    """

    MODEL = BankAccountDetails

    WRITABLE_FIELDS = {
        "account_holder_name",
        "account_type",
        "currency_code",
        "branch_name",
        "branch_code",
        "account_holder_address",
        "is_business_account",
        "business_name",
        "metadata",
    }

    REQUIRED_CREATE_FIELDS = {
        "bank_account_payment_method",
        "account_holder_name",
        "account_number_encrypted",
        "account_number_fingerprint",
        "account_number_last4",
        "currency_code",
    }

    PROTECTED_FIELDS = {
        "id",
        "bank_account_payment_method",
        "bank_account_payment_method_id",
        "account_number_encrypted",
        "account_number_fingerprint",
        "account_number_last4",
        "created_at",
        "updated_at",
    }

    FORBIDDEN_METADATA_KEY_PARTS = {
        "account_number",
        "accountnumber",
        "card_number",
        "cardnumber",
        "password",
        "passwd",
        "pin",
        "cvv",
        "cvc",
        "credential",
        "private_key",
        "privatekey",
        "encryption_key",
        "encryptionkey",
        "secret",
        "token",
        "access_key",
        "accesskey",
        "refresh_key",
        "refreshkey",
    }

    @classmethod
    def _validate_metadata(cls, metadata: Any) -> None:
        """
        Reject metadata keys that indicate sensitive banking or authentication
        data. Metadata must remain a dictionary of non-sensitive information.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Account details metadata must be a dictionary."}
            )

        def inspect(value: Any, path: str = "metadata") -> None:
            if isinstance(value, dict):
                for key, nested_value in value.items():
                    normalized_key = str(key).lower().replace("-", "_").replace(
                        " ", "_"
                    )

                    if any(
                        forbidden in normalized_key
                        for forbidden in cls.FORBIDDEN_METADATA_KEY_PARTS
                    ):
                        raise ValidationError(
                            {
                                "metadata": (
                                    f"Sensitive metadata key is not permitted: "
                                    f"{path}.{key}."
                                )
                            }
                        )

                    inspect(nested_value, f"{path}.{key}")

            elif isinstance(value, list):
                for index, nested_value in enumerate(value):
                    inspect(nested_value, f"{path}[{index}]")

        inspect(metadata)

    @classmethod
    def _validate_create_data(cls, data: dict) -> None:
        if not isinstance(data, dict):
            raise ValidationError(
                "Account details creation data must be a dictionary."
            )

        missing_fields = cls.REQUIRED_CREATE_FIELDS.difference(data)

        if missing_fields:
            raise ValidationError(
                {
                    field: "This field is required when creating bank account details."
                    for field in sorted(missing_fields)
                }
            )

        unsupported_fields = set(data).intersection(cls.PROTECTED_FIELDS) - {
            "bank_account_payment_method",
        }

        if unsupported_fields:
            raise ValidationError(
                {
                    field: (
                        f"The field '{field}' cannot be supplied when creating "
                        "bank account details."
                    )
                    for field in sorted(unsupported_fields)
                }
            )

        if "metadata" in data:
            cls._validate_metadata(data["metadata"])

    @classmethod
    def _validate_update_data(cls, data: dict) -> None:
        if not isinstance(data, dict):
            raise ValidationError(
                "Account details update data must be a dictionary."
            )

        if not data:
            raise ValidationError(
                "At least one field must be supplied for an account details update."
            )

        unsupported_fields = set(data).difference(cls.WRITABLE_FIELDS)

        if unsupported_fields:
            raise ValidationError(
                {
                    field: (
                        f"The field '{field}' cannot be updated through "
                        "BankAccountDetailsService."
                    )
                    for field in sorted(unsupported_fields)
                }
            )

        if "metadata" in data:
            cls._validate_metadata(data["metadata"])

    @classmethod
    def _validate_model(cls, instance: BankAccountDetails) -> None:
        cls._validate_metadata(instance.metadata)
        instance.full_clean()

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        bank_account_payment_method,
        account_holder_name: str,
        account_number_encrypted: bytes,
        account_number_fingerprint: str,
        account_number_last4: str,
        currency_code: str,
        **optional_fields,
    ) -> BankAccountDetails:
        """
        Create account details for a bank account payment method.

        The caller must provide encrypted account-number material generated
        outside this service. The related bank account payment method must
        already exist and must not already have an account details record.
        """
        data = {
            "bank_account_payment_method": bank_account_payment_method,
            "account_holder_name": account_holder_name,
            "account_number_encrypted": account_number_encrypted,
            "account_number_fingerprint": account_number_fingerprint,
            "account_number_last4": account_number_last4,
            "currency_code": currency_code,
            **optional_fields,
        }

        cls._validate_create_data(data)

        bank_account_payment_method_id = getattr(
            bank_account_payment_method,
            "pk",
            None,
        )

        if bank_account_payment_method_id is None:
            raise ValidationError(
                {
                    "bank_account_payment_method": (
                        "A saved bank account payment method is required."
                    )
                }
            )

        if bank_account_details_exists(
            bank_account_payment_method_id=bank_account_payment_method_id
        ):
            raise ValidationError(
                {
                    "bank_account_payment_method": (
                        "Account details already exist for this bank account "
                        "payment method."
                    )
                }
            )

        instance = cls.MODEL(**data)
        cls._validate_model(instance)

        try:
            instance.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "bank_account_payment_method": (
                        "Account details could not be created because the "
                        "bank account payment method already has account details."
                    )
                }
            ) from exc

        return instance

    @classmethod
    @transaction.atomic
    def get_or_create(
        cls,
        *,
        bank_account_payment_method,
        defaults: Optional[dict] = None,
    ) -> tuple[BankAccountDetails, bool]:
        """
        Retrieve existing account details or create them atomically.

        Defaults must contain the complete encrypted account-number material
        and all other required fields when no record exists.
        """
        bank_account_payment_method_id = getattr(
            bank_account_payment_method,
            "pk",
            None,
        )

        if bank_account_payment_method_id is None:
            raise ValidationError(
                {
                    "bank_account_payment_method": (
                        "A saved bank account payment method is required."
                    )
                }
            )

        existing = get_bank_account_details_by_bank_account_payment_method_id(
            bank_account_payment_method_id
        )

        if existing is not None:
            return existing, False

        create_defaults = dict(defaults or {})
        create_defaults.pop("bank_account_payment_method", None)

        instance = cls.create(
            bank_account_payment_method=bank_account_payment_method,
            **create_defaults,
        )

        return instance, True

    @classmethod
    @transaction.atomic
    def update(
        cls,
        details_id: UUID,
        *,
        data: dict,
    ) -> BankAccountDetails:
        """
        Update permitted descriptive and configuration fields.

        Encrypted account-number material, its fingerprint, display suffix,
        and the associated bank account payment method cannot be changed
        through this general update operation.
        """
        cls._validate_update_data(data)

        instance = cls.get_required(details_id)

        for field, value in data.items():
            setattr(instance, field, value)

        cls._validate_model(instance)
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update_by_payment_method(
        cls,
        payment_method_id: UUID,
        *,
        data: dict,
    ) -> BankAccountDetails:
        """
        Update account details using the canonical payment method ID.
        """
        instance = get_bank_account_details_by_payment_method_id(
            payment_method_id
        )

        if instance is None:
            raise cls.MODEL.DoesNotExist(
                "Bank account details matching the payment method do not exist."
            )

        return cls.update(instance.pk, data=data)

    @classmethod
    @transaction.atomic
    def update_by_bank_account_payment_method(
        cls,
        bank_account_payment_method_id: UUID,
        *,
        data: dict,
    ) -> BankAccountDetails:
        """
        Update account details using the bank account payment method ID.
        """
        instance = get_bank_account_details_by_bank_account_payment_method_id(
            bank_account_payment_method_id
        )

        if instance is None:
            raise cls.MODEL.DoesNotExist(
                "Bank account details for this bank account payment method "
                "do not exist."
            )

        return cls.update(instance.pk, data=data)

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        details_id: UUID,
        *,
        metadata: dict,
        merge: bool = True,
    ) -> BankAccountDetails:
        """
        Replace or merge non-sensitive metadata.

        When merge is true, supplied keys are merged into the existing
        dictionary. When false, the supplied dictionary replaces it.
        """
        cls._validate_metadata(metadata)

        instance = cls.get_required(details_id)

        if merge:
            updated_metadata = {
                **instance.metadata,
                **metadata,
            }
        else:
            updated_metadata = dict(metadata)

        cls._validate_metadata(updated_metadata)

        instance.metadata = updated_metadata
        cls._validate_model(instance)
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def clear_metadata(
        cls,
        details_id: UUID,
    ) -> BankAccountDetails:
        """Remove all optional metadata from an account details record."""
        instance = cls.get_required(details_id)
        instance.metadata = {}
        instance.save(update_fields=["metadata", "updated_at"])

        return instance

    @classmethod
    @transaction.atomic
    def delete(cls, details_id: UUID) -> bool:
        """
        Delete account details without deleting the associated payment method.

        The model's OneToOne relationship is owned by the bank account payment
        method, so deleting this supplementary record leaves that payment
        method intact.
        """
        instance = cls.get_by_id(details_id)

        if instance is None:
            return False

        instance.delete()
        return True

    @classmethod
    def get_by_id(
        cls,
        details_id: UUID,
    ) -> Optional[BankAccountDetails]:
        """Retrieve account details by primary key."""
        return get_bank_account_details_by_id(details_id)

    @classmethod
    def get_required(
        cls,
        details_id: UUID,
    ) -> BankAccountDetails:
        """
        Retrieve account details or raise the model's DoesNotExist exception.
        """
        instance = cls.get_by_id(details_id)

        if instance is None:
            raise cls.MODEL.DoesNotExist(
                f"Bank account details with ID '{details_id}' do not exist."
            )

        return instance

    @classmethod
    def get_by_fingerprint(
        cls,
        fingerprint: str,
    ) -> Optional[BankAccountDetails]:
        """
        Retrieve account details by exact HMAC fingerprint.

        The fingerprint must be generated by the approved fingerprinting
        service. No plaintext account-number lookup is supported.
        """
        return get_bank_account_details_by_fingerprint(fingerprint)

    @classmethod
    def get_by_payment_method_id(
        cls,
        payment_method_id: UUID,
    ) -> Optional[BankAccountDetails]:
        """Retrieve account details by canonical payment method ID."""
        return get_bank_account_details_by_payment_method_id(
            payment_method_id
        )

    @classmethod
    def get_by_bank_account_payment_method_id(
        cls,
        bank_account_payment_method_id: UUID,
    ) -> Optional[BankAccountDetails]:
        """Retrieve account details by bank account payment method ID."""
        return get_bank_account_details_by_bank_account_payment_method_id(
            bank_account_payment_method_id
        )

    @classmethod
    def get_by_bank_id(
        cls,
        bank_id: UUID,
        *,
        limit: Optional[int] = None,
    ):
        """Retrieve account details associated with a bank."""
        return get_bank_account_details_by_bank_id(
            bank_id,
            limit=limit,
        )

    @classmethod
    def get_by_account_type(
        cls,
        account_type: str,
        *,
        currency_code: Optional[str] = None,
        ordering=None,
        limit: Optional[int] = None,
    ):
        """Retrieve account details filtered by account type."""
        return get_bank_account_details_by_account_type(
            account_type,
            currency_code=currency_code,
            ordering=ordering,
            limit=limit,
        )

    @classmethod
    def get_by_currency(
        cls,
        currency_code: str,
        *,
        ordering=None,
        limit: Optional[int] = None,
    ):
        """Retrieve account details filtered by currency."""
        return get_bank_account_details_by_currency(
            currency_code,
            ordering=ordering,
            limit=limit,
        )

    @classmethod
    def get_business_accounts(
        cls,
        *,
        currency_code: Optional[str] = None,
        bank_id: Optional[UUID] = None,
        ordering=None,
        limit: Optional[int] = None,
    ):
        """Retrieve business bank account details."""
        return get_business_bank_account_details(
            currency_code=currency_code,
            bank_id=bank_id,
            ordering=ordering,
            limit=limit,
        )

    @classmethod
    def get_personal_accounts(
        cls,
        *,
        currency_code: Optional[str] = None,
        bank_id: Optional[UUID] = None,
        ordering=None,
        limit: Optional[int] = None,
    ):
        """Retrieve personal bank account details."""
        return get_personal_bank_account_details(
            currency_code=currency_code,
            bank_id=bank_id,
            ordering=ordering,
            limit=limit,
        )

    @classmethod
    def get_available_accounts(
        cls,
        *,
        bank_id: Optional[UUID] = None,
        currency_code: Optional[str] = None,
        account_type: Optional[str] = None,
        is_business_account: Optional[bool] = None,
        ordering=None,
        limit: Optional[int] = None,
    ):
        """
        Retrieve records whose related bank and payment method satisfy the
        availability conditions implemented by the selector.
        """
        return get_available_bank_account_details(
            bank_id=bank_id,
            currency_code=currency_code,
            account_type=account_type,
            is_business_account=is_business_account,
            ordering=ordering,
            limit=limit,
        )

    @classmethod
    def list(
        cls,
        **filters,
    ):
        """
        Retrieve account details using the supported selector filters.

        Filtering, ordering validation, relationship loading, and result
        limits are delegated to the selector.
        """
        return get_bank_account_details_queryset(**filters)

    @classmethod
    def search(
        cls,
        search_term: str,
        **filters,
    ):
        """Search account holder, business, branch, and display suffix fields."""
        filters["search"] = search_term
        return get_bank_account_details_queryset(**filters)

    @classmethod
    def count(
        cls,
        **filters,
    ) -> int:
        """Count records matching the supplied selector filters."""
        return get_bank_account_details_count(**filters)

    @classmethod
    def exists(
        cls,
        *,
        bank_account_payment_method_id: Optional[UUID] = None,
        account_number_fingerprint: Optional[str] = None,
        exclude_id: Optional[UUID] = None,
    ) -> bool:
        """
        Check for an existing relationship or exact account fingerprint.

        This method does not retrieve or expose encrypted account-number data.
        """
        return bank_account_details_exists(
            bank_account_payment_method_id=bank_account_payment_method_id,
            account_number_fingerprint=account_number_fingerprint,
            exclude_id=exclude_id,
        )