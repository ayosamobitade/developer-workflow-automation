from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.direct_debit_payment_method_selector import (
    DirectDebitPaymentMethodSelector,
)


class DirectDebitPaymentMethodService:
    """
    Manage direct debit payment method details.

    The central PaymentMethod record remains responsible for payment method
    classification, provider association, ownership, verification, and
    lifecycle status. This service manages only the supplementary direct
    debit details.

    Raw bank account numbers, routing credentials, online banking passwords,
    PINs, security codes, authentication secrets, and mandate authorization
    data must never be accepted or stored by this service.
    """

    model = DirectDebitPaymentMethod
    selector = DirectDebitPaymentMethodSelector

    WRITABLE_FIELDS = frozenset(
        {
            "payment_method",
            "payment_method_id",
            "debit_scheme",
            "debit_scheme_name",
            "account_type",
            "account_holder_type",
            "account_holder_name",
            "bank_name",
            "bank_country",
            "currency",
            "masked_account_identifier",
            "branch_name",
            "is_recurring_allowed",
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

    FORBIDDEN_FIELD_FRAGMENTS = (
        "account_number",
        "account_no",
        "routing_number",
        "routing_code",
        "sort_code",
        "iban",
        "bic",
        "swift",
        "password",
        "passcode",
        "pin",
        "cvv",
        "cvc",
        "security_code",
        "secret",
        "credential",
        "authorization_token",
        "access_token",
        "refresh_token",
        "banking_token",
        "mandate_token",
    )

    @classmethod
    @transaction.atomic
    def create(cls, **validated_data):
        """
        Create direct debit details after validating the supplied fields.

        A central payment method instance or its primary key is required.
        The model's own validation remains authoritative for field formats
        and business rules.
        """
        if not validated_data:
            raise ValidationError(
                "Direct debit payment method data is required."
            )

        cls._validate_fields(validated_data)

        if (
            validated_data.get("payment_method") is None
            and validated_data.get("payment_method_id") is None
        ):
            raise ValidationError(
                {
                    "payment_method": (
                        "A central payment method is required."
                    )
                }
            )

        instance = cls.model(**validated_data)
        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update(cls, direct_debit_id, **validated_data):
        """
        Update an existing direct debit record.

        Only explicitly writable fields can be changed. The record is locked
        during the operation to prevent concurrent updates from silently
        overwriting one another.
        """
        if not validated_data:
            raise ValidationError(
                "At least one field must be provided for update."
            )

        cls._validate_fields(validated_data)

        instance = cls._get_locked_record(direct_debit_id)

        for field, value in validated_data.items():
            setattr(instance, field, value)

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def delete(cls, direct_debit_id):
        """
        Delete supplementary direct debit details.

        The central PaymentMethod record is not deleted. Its lifecycle and
        removal remain the responsibility of the central payment method
        service.
        """
        instance = cls._get_locked_record(direct_debit_id)
        instance.delete()

        return True

    @classmethod
    @transaction.atomic
    def set_recurring_allowed(cls, direct_debit_id, is_allowed):
        """
        Enable or disable recurring collections for a direct debit record.
        """
        if not isinstance(is_allowed, bool):
            raise ValidationError(
                {
                    "is_recurring_allowed": (
                        "Recurring collection permission must be a boolean."
                    )
                }
            )

        instance = cls._get_locked_record(direct_debit_id)
        instance.is_recurring_allowed = is_allowed
        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        direct_debit_id,
        metadata,
        merge=True,
    ):
        """
        Update non-sensitive metadata.

        By default, the supplied dictionary is merged into the existing
        metadata. Set merge=False to replace the existing dictionary.

        Callers must not use metadata to store raw banking identifiers,
        credentials, authentication data, or mandate secrets.
        """
        cls._validate_metadata(metadata)

        if not isinstance(merge, bool):
            raise ValidationError(
                {"merge": "The merge option must be a boolean."}
            )

        instance = cls._get_locked_record(direct_debit_id)

        existing_metadata = deepcopy(instance.metadata or {})
        incoming_metadata = deepcopy(metadata)

        if merge:
            existing_metadata.update(incoming_metadata)
            instance.metadata = existing_metadata
        else:
            instance.metadata = incoming_metadata

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def clear_metadata(cls, direct_debit_id):
        """Remove all metadata from a direct debit record."""
        instance = cls._get_locked_record(direct_debit_id)
        instance.metadata = {}
        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update_bank_details(
        cls,
        direct_debit_id,
        *,
        bank_name=None,
        bank_country=None,
        branch_name=None,
        currency=None,
        masked_account_identifier=None,
    ):
        """
        Update the non-sensitive bank display details.

        This operation accepts only display information and a masked account
        identifier. It deliberately does not accept raw bank account numbers,
        routing information, or banking credentials.
        """
        values = {
            "bank_name": bank_name,
            "bank_country": bank_country,
            "branch_name": branch_name,
            "currency": currency,
            "masked_account_identifier": masked_account_identifier,
        }

        supplied_values = {
            field: value
            for field, value in values.items()
            if value is not None
        }

        if not supplied_values:
            raise ValidationError(
                "At least one bank display field must be provided."
            )

        cls._validate_fields(supplied_values)

        instance = cls._get_locked_record(direct_debit_id)

        for field, value in supplied_values.items():
            setattr(instance, field, value)

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update_account_holder(
        cls,
        direct_debit_id,
        *,
        account_holder_name=None,
        account_holder_type=None,
        account_type=None,
    ):
        """Update the descriptive account holder and account classification."""
        values = {
            "account_holder_name": account_holder_name,
            "account_holder_type": account_holder_type,
            "account_type": account_type,
        }

        supplied_values = {
            field: value
            for field, value in values.items()
            if value is not None
        }

        if not supplied_values:
            raise ValidationError(
                "At least one account holder or account type field "
                "must be provided."
            )

        cls._validate_fields(supplied_values)

        instance = cls._get_locked_record(direct_debit_id)

        for field, value in supplied_values.items():
            setattr(instance, field, value)

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def update_debit_scheme(
        cls,
        direct_debit_id,
        *,
        debit_scheme,
        debit_scheme_name=None,
    ):
        """
        Change the direct debit scheme and its optional custom display name.

        The model requires a non-empty debit_scheme_name when the scheme is
        OTHER. Its validation enforces that requirement.
        """
        values = {"debit_scheme": debit_scheme}

        if debit_scheme_name is not None:
            values["debit_scheme_name"] = debit_scheme_name

        cls._validate_fields(values)

        instance = cls._get_locked_record(direct_debit_id)

        for field, value in values.items():
            setattr(instance, field, value)

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    def get_by_id(cls, direct_debit_id):
        """Retrieve a direct debit record by its primary key."""
        return cls.selector.get_by_id(direct_debit_id).first()

    @classmethod
    def get_by_payment_method(cls, payment_method):
        """Retrieve direct debit details for a central payment method."""
        return cls.selector.get_by_payment_method(payment_method).first()

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id):
        """Retrieve direct debit details using a central payment method ID."""
        return cls.selector.get_by_payment_method_id(
            payment_method_id
        ).first()

    @classmethod
    def _get_locked_record(cls, direct_debit_id):
        """Retrieve and lock a direct debit record for mutation."""
        if direct_debit_id is None:
            raise ValidationError(
                {"direct_debit_id": "A direct debit record ID is required."}
            )

        return (
            cls.selector.get_by_id(direct_debit_id)
            .select_for_update()
            .get()
        )

    @classmethod
    def _validate_fields(cls, values):
        """
        Reject protected, unsupported, and sensitive banking fields.

        This check also prevents sensitive values from being passed through
        arbitrary keyword arguments or hidden inside metadata field names.
        """
        if not isinstance(values, dict):
            raise ValidationError(
                "The supplied direct debit data must be a dictionary."
            )

        errors = {}

        for field in values:
            if not isinstance(field, str):
                errors[str(field)] = "Field names must be strings."
                continue

            normalized_field = field.strip().lower()

            if normalized_field in cls.PROTECTED_FIELDS:
                errors[field] = (
                    f"The '{field}' field cannot be modified."
                )
                continue

            if normalized_field not in cls.WRITABLE_FIELDS:
                errors[field] = (
                    f"The '{field}' field is not supported."
                )
                continue

            if any(
                fragment in normalized_field
                for fragment in cls.FORBIDDEN_FIELD_FRAGMENTS
            ):
                errors[field] = (
                    "Sensitive banking credentials and raw account "
                    "identifiers are not accepted."
                )

        if errors:
            raise ValidationError(errors)

    @classmethod
    def _validate_metadata(cls, metadata):
        """
        Validate metadata structure and reject sensitive metadata keys.

        Metadata values remain the caller's responsibility. This validation
        checks key names to prevent obvious attempts to store banking
        credentials or raw account identifiers in the metadata dictionary.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        errors = {}

        def inspect_mapping(mapping, prefix=""):
            for key, value in mapping.items():
                if not isinstance(key, str):
                    errors["metadata"] = (
                        "Metadata keys must be strings."
                    )
                    continue

                normalized_key = key.strip().lower()
                full_key = (
                    f"{prefix}.{normalized_key}"
                    if prefix
                    else normalized_key
                )

                if any(
                    fragment in normalized_key
                    for fragment in cls.FORBIDDEN_FIELD_FRAGMENTS
                ):
                    errors[full_key] = (
                        "Sensitive banking credentials and raw account "
                        "identifiers must not be stored in metadata."
                    )
                    continue

                if isinstance(value, dict):
                    inspect_mapping(value, full_key)

        inspect_mapping(metadata)

        if errors:
            raise ValidationError(errors)