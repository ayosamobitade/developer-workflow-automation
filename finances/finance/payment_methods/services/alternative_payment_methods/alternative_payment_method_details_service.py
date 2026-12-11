from typing import Any, Optional

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.alternative_payment_method_details_selector import (
    AlternativePaymentMethodDetailsSelector,
)


class AlternativePaymentMethodDetailsService:
    """
    Handles business operations for alternative payment method details.

    This service manages supplementary customer-action configuration only.
    Payment method ownership, provider association, verification, and
    lifecycle transitions remain responsibilities of their respective
    services.

    The service never accepts or stores payment credentials, PINs, passwords,
    provider secrets, authentication tokens, or other sensitive financial
    information.
    """

    MODEL = AlternativePaymentMethodDetails

    WRITABLE_FIELDS = {
        "customer_action_type",
        "requires_customer_action",
        "customer_action_instructions",
        "customer_action_label",
        "country_code",
        "currency_code",
        "metadata",
    }

    @classmethod
    @transaction.atomic
    def create(
        cls,
        payment_method,
        *,
        customer_action_type: str = (
            AlternativePaymentMethodDetails.CustomerActionType.NONE
        ),
        requires_customer_action: bool = False,
        customer_action_instructions: str = "",
        customer_action_label: str = "",
        country_code: str = "",
        currency_code: str = "",
        metadata: Optional[dict[str, Any]] = None,
    ) -> AlternativePaymentMethodDetails:
        """
        Create supplementary details for a payment method.

        Args:
            payment_method: A PaymentMethod instance or its primary key.
            customer_action_type: The required customer action.
            requires_customer_action: Whether the customer must take action.
            customer_action_instructions: Non-sensitive customer instructions.
            customer_action_label: Short customer-facing action label.
            country_code: Optional ISO 3166-1 alpha-2 country code.
            currency_code: Optional ISO 4217 currency code.
            metadata: Additional non-sensitive flow metadata.

        Raises:
            ValidationError: If the supplied configuration is invalid.
            IntegrityError: If details already exist for the payment method.
        """
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        payment_method_id = getattr(
            payment_method,
            "pk",
            payment_method,
        )

        if payment_method_id is None:
            raise ValidationError(
                {"payment_method": "A valid payment method is required."}
            )

        details = cls.MODEL(
            payment_method_id=payment_method_id,
            customer_action_type=customer_action_type,
            requires_customer_action=requires_customer_action,
            customer_action_instructions=customer_action_instructions,
            customer_action_label=customer_action_label,
            country_code=country_code,
            currency_code=currency_code,
            metadata={} if metadata is None else metadata,
        )

        details.full_clean()
        details.save()

        return details

    @classmethod
    @transaction.atomic
    def get_or_create(
        cls,
        payment_method,
        *,
        defaults: Optional[dict[str, Any]] = None,
    ) -> tuple[AlternativePaymentMethodDetails, bool]:
        """
        Return existing details or create them for a payment method.

        The payment method's OneToOne relationship guarantees that only one
        details record can exist for each payment method.
        """
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        payment_method_id = getattr(
            payment_method,
            "pk",
            payment_method,
        )

        if payment_method_id is None:
            raise ValidationError(
                {"payment_method": "A valid payment method is required."}
            )

        details = (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method_id(payment_method_id)
            .first()
        )

        if details is not None:
            return details, False

        values = dict(defaults or {})
        cls._validate_writable_fields(values)

        details = cls.create(
            payment_method,
            **values,
        )

        return details, True

    @classmethod
    @transaction.atomic
    def update(
        cls,
        details_id,
        *,
        **kwargs,
    ) -> AlternativePaymentMethodDetails:
        """
        Update an existing alternative payment details record.

        Only fields explicitly supported by this service can be changed.
        The associated payment method cannot be reassigned through this
        operation.
        """
        cls._validate_writable_fields(kwargs)

        details = cls._get_required(details_id)

        for field, value in kwargs.items():
            setattr(details, field, value)

        details.full_clean()
        details.save()

        return details

    @classmethod
    @transaction.atomic
    def update_by_payment_method(
        cls,
        payment_method,
        **kwargs,
    ) -> AlternativePaymentMethodDetails:
        """Update details using the associated payment method."""
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        payment_method_id = getattr(
            payment_method,
            "pk",
            payment_method,
        )

        details = (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method_id(payment_method_id)
            .first()
        )

        if details is None:
            raise cls.MODEL.DoesNotExist(
                "Alternative payment method details do not exist."
            )

        return cls.update(details.pk, **kwargs)

    @classmethod
    @transaction.atomic
    def configure_customer_action(
        cls,
        details_id,
        *,
        action_type: str,
        instructions: str = "",
        label: str = "",
    ) -> AlternativePaymentMethodDetails:
        """
        Configure an additional customer action.

        The action type must be a supported CustomerActionType other than
        NONE. Model validation enforces consistency between the action type
        and requires_customer_action.
        """
        valid_action_types = {
            value
            for value, _label in cls.MODEL.CustomerActionType.choices
        }

        if action_type not in valid_action_types:
            raise ValidationError(
                {
                    "customer_action_type": (
                        "Select a valid customer action type."
                    )
                }
            )

        if action_type == cls.MODEL.CustomerActionType.NONE:
            raise ValidationError(
                {
                    "customer_action_type": (
                        "Select an action type other than NONE when "
                        "configuring a customer action."
                    )
                }
            )

        return cls.update(
            details_id,
            customer_action_type=action_type,
            requires_customer_action=True,
            customer_action_instructions=instructions,
            customer_action_label=label,
        )

    @classmethod
    @transaction.atomic
    def clear_customer_action(
        cls,
        details_id,
    ) -> AlternativePaymentMethodDetails:
        """
        Remove the additional customer-action requirement.

        Existing country, currency, and metadata configuration is preserved.
        """
        return cls.update(
            details_id,
            customer_action_type=cls.MODEL.CustomerActionType.NONE,
            requires_customer_action=False,
            customer_action_instructions="",
            customer_action_label="",
        )

    @classmethod
    @transaction.atomic
    def update_customer_action_instructions(
        cls,
        details_id,
        *,
        instructions: str,
        label: Optional[str] = None,
    ) -> AlternativePaymentMethodDetails:
        """Update customer-facing instructions without changing action type."""
        details = cls._get_required(details_id)

        details.customer_action_instructions = instructions

        if label is not None:
            details.customer_action_label = label

        details.full_clean()
        details.save()

        return details

    @classmethod
    @transaction.atomic
    def update_localization(
        cls,
        details_id,
        *,
        country_code: Optional[str] = None,
        currency_code: Optional[str] = None,
    ) -> AlternativePaymentMethodDetails:
        """
        Update the country and currency applicability configuration.

        Supplied codes are normalized to uppercase by model validation.
        Passing None leaves the corresponding field unchanged. An empty
        string clears the corresponding field.
        """
        updates = {}

        if country_code is not None:
            updates["country_code"] = country_code

        if currency_code is not None:
            updates["currency_code"] = currency_code

        return cls.update(details_id, **updates)

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        details_id,
        metadata: dict[str, Any],
        *,
        merge: bool = False,
    ) -> AlternativePaymentMethodDetails:
        """
        Replace or merge supplementary non-sensitive metadata.

        By default, the existing metadata is replaced. Set merge=True to
        preserve existing top-level keys and update them with the supplied
        values.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        details = cls._get_required(details_id)

        if merge:
            current_metadata = (
                details.metadata.copy()
                if isinstance(details.metadata, dict)
                else {}
            )
            current_metadata.update(metadata)
            details.metadata = current_metadata
        else:
            details.metadata = metadata

        details.full_clean()
        details.save()

        return details

    @classmethod
    @transaction.atomic
    def remove_metadata_key(
        cls,
        details_id,
        key: str,
    ) -> AlternativePaymentMethodDetails:
        """Remove a top-level key from supplementary metadata."""
        if not key:
            raise ValidationError(
                {"key": "A metadata key is required."}
            )

        details = cls._get_required(details_id)

        metadata = (
            details.metadata.copy()
            if isinstance(details.metadata, dict)
            else {}
        )
        metadata.pop(key, None)

        details.metadata = metadata
        details.full_clean()
        details.save()

        return details

    @classmethod
    @transaction.atomic
    def delete(cls, details_id) -> bool:
        """
        Delete supplementary details without deleting the payment method.

        The model's CASCADE relationship applies in the opposite direction:
        deleting a payment method automatically deletes its supplementary
        details.
        """
        details = cls._get_required(details_id)
        details.delete()
        return True

    @classmethod
    def get_by_id(
        cls,
        details_id,
    ) -> Optional[AlternativePaymentMethodDetails]:
        """Retrieve details by their primary key, returning None if absent."""
        return (
            AlternativePaymentMethodDetailsSelector
            .get_by_id(details_id)
            .first()
        )

    @classmethod
    def get_by_payment_method(
        cls,
        payment_method,
    ) -> Optional[AlternativePaymentMethodDetails]:
        """Retrieve details associated with a payment method."""
        if payment_method is None:
            return None

        return (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method(payment_method)
            .first()
        )

    @classmethod
    def get_required(
        cls,
        details_id,
    ) -> AlternativePaymentMethodDetails:
        """Retrieve details or raise the model's DoesNotExist exception."""
        return cls._get_required(details_id)

    @classmethod
    def list_requiring_customer_action(cls):
        """Return details requiring an additional customer action."""
        return (
            AlternativePaymentMethodDetailsSelector
            .filter_requiring_customer_action()
        )

    @classmethod
    def list_available_payment_methods(cls):
        """Return details associated with available payment methods."""
        return (
            AlternativePaymentMethodDetailsSelector
            .filter_available_payment_methods()
        )

    @classmethod
    def list_available_payment_methods_requiring_action(cls):
        """Return available payment methods that require customer action."""
        return (
            AlternativePaymentMethodDetailsSelector
            .filter_available_payment_methods_requiring_action()
        )

    @classmethod
    def list_by_country(cls, country_code: str):
        """Return details applicable to the supplied country."""
        return AlternativePaymentMethodDetailsSelector.filter_by_country(
            country_code
        )

    @classmethod
    def list_by_currency(cls, currency_code: str):
        """Return details applicable to the supplied currency."""
        return AlternativePaymentMethodDetailsSelector.filter_by_currency(
            currency_code
        )

    @classmethod
    def list_by_country_and_currency(
        cls,
        country_code: str,
        currency_code: str,
    ):
        """Return details applicable to a country and currency combination."""
        return (
            AlternativePaymentMethodDetailsSelector
            .filter_by_country_and_currency(
                country_code,
                currency_code,
            )
        )

    @classmethod
    def search(cls, search_term: str):
        """Search customer-facing instructions and related payment details."""
        return AlternativePaymentMethodDetailsSelector.search(search_term)

    @classmethod
    def get_recent(cls, limit: int = 20):
        """Return recently created alternative payment details."""
        return AlternativePaymentMethodDetailsSelector.get_recent(limit)

    @classmethod
    def _get_required(
        cls,
        details_id,
    ) -> AlternativePaymentMethodDetails:
        """Retrieve a record or raise DoesNotExist."""
        details = (
            AlternativePaymentMethodDetailsSelector
            .get_by_id(details_id)
            .first()
        )

        if details is None:
            raise cls.MODEL.DoesNotExist(
                f"Alternative payment method details '{details_id}' "
                "do not exist."
            )

        return details

    @classmethod
    def _validate_writable_fields(cls, values: dict[str, Any]) -> None:
        """Reject fields that are not supported by the service."""
        invalid_fields = set(values) - cls.WRITABLE_FIELDS

        if invalid_fields:
            raise ValidationError(
                {
                    "fields": (
                        "Unsupported alternative payment details fields: "
                        + ", ".join(sorted(invalid_fields))
                    )
                }
            )