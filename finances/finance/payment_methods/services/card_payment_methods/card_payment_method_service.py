from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_payment_method import (
    CardPaymentMethod,
)
from core.finance.payment_methods.selectors.card_payment_methods import (
    card_payment_method_selector as card_selector,
)


class CardPaymentMethodService:
    """
    Business operations for reusable card payment methods.

    This service owns creation, modification, deletion, and retrieval of
    CardPaymentMethod records. Query construction and filtering remain in
    the selector layer.

    Only non-sensitive card metadata and provider-issued references may be
    stored. Full PANs, CVVs, PINs, magnetic-stripe data, and authentication
    secrets must never be stored or passed into this service.
    """

    model = CardPaymentMethod

    # ------------------------------------------------------------------
    # Creation and updates
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def create_card_payment_method(
        cls,
        *,
        payment_method,
        card_network,
        **card_data,
    ) -> CardPaymentMethod:
        """
        Create card-specific information for a reusable payment method.

        A reusable payment method can have only one associated card record.
        Model validation is executed by the model's save() implementation.
        """
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        if card_network is None:
            raise ValidationError(
                {"card_network": "A card network is required."}
            )

        reserved_fields = {
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        }
        invalid_fields = reserved_fields.intersection(card_data)

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This field must be supplied through the "
                        "corresponding service argument or is generated "
                        "automatically."
                    )
                    for field in invalid_fields
                }
            )

        try:
            card_payment_method = cls.model(
                payment_method=payment_method,
                card_network=card_network,
                **card_data,
            )
            card_payment_method.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method": (
                        "Card details already exist for this payment "
                        "method, or the supplied card relationships "
                        "conflict with an existing record."
                    )
                }
            ) from exc

        return card_payment_method

    @classmethod
    @transaction.atomic
    def update_card_payment_method(
        cls,
        card_payment_method_id,
        **updates,
    ) -> CardPaymentMethod:
        """
        Update an existing card payment method.

        The owning payment method and primary key cannot be changed through
        this operation. Model validation is executed when the record is saved.
        """
        card_payment_method = cls.get_card_payment_method(
            card_payment_method_id
        )

        if card_payment_method is None:
            raise ValidationError(
                {
                    "card_payment_method_id": (
                        "Card payment method was not found."
                    )
                }
            )

        if not updates:
            return card_payment_method

        forbidden_fields = {
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "created_at",
            "updated_at",
        }
        invalid_fields = forbidden_fields.intersection(updates)

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This card payment method attribute cannot "
                        "be changed through this operation."
                    )
                    for field in invalid_fields
                }
            )

        model_fields = {
            field.name
            for field in cls.model._meta.concrete_fields
        }
        model_field_attributes = {
            field.attname
            for field in cls.model._meta.concrete_fields
        }
        valid_fields = model_fields | model_field_attributes

        for field, value in updates.items():
            if field.startswith("_") or field not in valid_fields:
                raise ValidationError(
                    {
                        field: (
                            "This is not a valid card payment method "
                            "field."
                        )
                    }
                )

            setattr(card_payment_method, field, value)

        try:
            card_payment_method.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "The card payment method could not be updated "
                        "because the supplied data conflicts with an "
                        "existing record."
                    )
                }
            ) from exc

        return card_payment_method

    @classmethod
    @transaction.atomic
    def update_card_payment_method_fields(
        cls,
        card_payment_method_id,
        updates: dict,
    ) -> CardPaymentMethod:
        """Update a card payment method using a dictionary of field values."""
        if not isinstance(updates, dict):
            raise ValidationError(
                {"updates": "Updates must be supplied as a dictionary."}
            )

        return cls.update_card_payment_method(
            card_payment_method_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def get_or_create_card_payment_method(
        cls,
        *,
        payment_method,
        card_network,
        defaults: dict | None = None,
    ) -> tuple[CardPaymentMethod, bool]:
        """
        Retrieve an existing card record or create one for a payment method.

        Returns the card payment method instance and a boolean indicating
        whether it was created.
        """
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        if card_network is None:
            raise ValidationError(
                {"card_network": "A card network is required."}
            )

        if defaults is None:
            defaults = {}

        if not isinstance(defaults, dict):
            raise ValidationError(
                {"defaults": "Defaults must be supplied as a dictionary."}
            )

        forbidden_fields = {
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        }
        invalid_fields = forbidden_fields.intersection(defaults)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied in defaults."
                    for field in invalid_fields
                }
            )

        try:
            card_payment_method, created = cls.model.objects.get_or_create(
                payment_method=payment_method,
                defaults={
                    "card_network": card_network,
                    **defaults,
                },
            )
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method": (
                        "Card details could not be created for this "
                        "payment method."
                    )
                }
            ) from exc

        return card_payment_method, created

    @classmethod
    @transaction.atomic
    def update_or_create_card_payment_method(
        cls,
        *,
        payment_method,
        card_network,
        defaults: dict | None = None,
    ) -> tuple[CardPaymentMethod, bool]:
        """
        Update an existing card record or create one for a payment method.

        The owning payment method is used as the lookup key and cannot be
        replaced through defaults. Returns the instance and a boolean
        indicating whether it was created.
        """
        if payment_method is None:
            raise ValidationError(
                {"payment_method": "A payment method is required."}
            )

        if card_network is None:
            raise ValidationError(
                {"card_network": "A card network is required."}
            )

        if defaults is None:
            defaults = {}

        if not isinstance(defaults, dict):
            raise ValidationError(
                {"defaults": "Defaults must be supplied as a dictionary."}
            )

        forbidden_fields = {
            "id",
            "pk",
            "payment_method",
            "payment_method_id",
            "card_network",
            "card_network_id",
        }
        invalid_fields = forbidden_fields.intersection(defaults)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied in defaults."
                    for field in invalid_fields
                }
            )

        try:
            card_payment_method, created = cls.model.objects.update_or_create(
                payment_method=payment_method,
                defaults={
                    "card_network": card_network,
                    **defaults,
                },
            )
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method": (
                        "Card details could not be saved for this "
                        "payment method."
                    )
                }
            ) from exc

        return card_payment_method, created

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def delete_card_payment_method(
        cls,
        card_payment_method_id,
    ) -> bool:
        """
        Delete a card payment method by primary key.

        Returns True when a record was deleted and False when it did not
        exist. Deleting the card record does not delete its reusable
        PaymentMethod.
        """
        card_payment_method = cls.get_card_payment_method(
            card_payment_method_id
        )

        if card_payment_method is None:
            return False

        card_payment_method.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_card_payment_method_for_payment_method(
        cls,
        payment_method_id,
    ) -> bool:
        """Delete the card record associated with a reusable payment method."""
        card_payment_method = (
            cls.get_card_payment_method_by_payment_method_id(
                payment_method_id
            )
        )

        if card_payment_method is None:
            return False

        card_payment_method.delete()
        return True

    # ------------------------------------------------------------------
    # Primary retrieval operations
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_queryset():
        """Return the optimized base card payment method queryset."""
        return card_selector.get_card_payment_method_queryset()

    @staticmethod
    def get_card_payment_method(
        card_payment_method_id,
    ) -> CardPaymentMethod | None:
        """Retrieve a card payment method by primary key."""
        return card_selector.get_card_payment_method_by_id(
            card_payment_method_id
        )

    @staticmethod
    def get_card_payment_method_by_payment_method_id(
        payment_method_id,
    ) -> CardPaymentMethod | None:
        """Retrieve card details by their associated payment method."""
        return (
            card_selector
            .get_card_payment_method_by_payment_method_id(
                payment_method_id
            )
        )

    @staticmethod
    def get_card_payment_method_by_card_token(
        card_token: str,
    ) -> CardPaymentMethod | None:
        """Retrieve a card payment method by its exact provider token."""
        if not isinstance(card_token, str):
            raise ValidationError(
                {"card_token": "The card token must be a string."}
            )

        return card_selector.get_card_payment_method_by_card_token(
            card_token
        )

    @staticmethod
    def get_card_payment_method_by_provider_reference(
        provider_payment_method_reference: str,
    ) -> CardPaymentMethod | None:
        """Retrieve a card payment method by its provider-side reference."""
        if not isinstance(provider_payment_method_reference, str):
            raise ValidationError(
                {
                    "provider_payment_method_reference": (
                        "The provider reference must be a string."
                    )
                }
            )

        return (
            card_selector
            .get_card_payment_method_by_provider_reference(
                provider_payment_method_reference
            )
        )

    @staticmethod
    def get_card_payment_methods_by_payment_method_ids(
        payment_method_ids,
    ):
        """Retrieve card records associated with a collection of payment IDs."""
        return (
            card_selector
            .get_card_payment_methods_by_payment_method_ids(
                payment_method_ids
            )
        )

    # ------------------------------------------------------------------
    # Related card identity retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_methods_by_network(card_network_id):
        """Retrieve all card payment methods associated with a network."""
        return card_selector.get_card_payment_methods_by_network(
            card_network_id
        )

    @staticmethod
    def get_card_payment_methods_by_issuer(card_issuer_id):
        """Retrieve all card payment methods associated with an issuer."""
        return card_selector.get_card_payment_methods_by_issuer(
            card_issuer_id
        )

    @staticmethod
    def get_card_payment_methods_by_card_type(card_type: str):
        """Retrieve card payment methods matching a card classification."""
        return card_selector.get_card_payment_methods_by_card_type(
            card_type
        )

    @staticmethod
    def get_card_payment_methods_by_funding_type(funding_type: str):
        """Retrieve card payment methods matching a funding classification."""
        return card_selector.get_card_payment_methods_by_funding_type(
            funding_type
        )

    @staticmethod
    def get_card_payment_methods_by_country(country_code: str):
        """Retrieve card payment methods issued in a specified country."""
        if not isinstance(country_code, str):
            raise ValidationError(
                {"country_code": "The country code must be a string."}
            )

        return card_selector.get_card_payment_methods_by_country(
            country_code
        )

    # ------------------------------------------------------------------
    # Tokenization and card characteristics
    # ------------------------------------------------------------------

    @staticmethod
    def get_tokenized_card_payment_methods():
        """Retrieve card payment methods represented by provider tokens."""
        return card_selector.get_tokenized_card_payment_methods()

    @staticmethod
    def get_non_tokenized_card_payment_methods():
        """Retrieve card payment methods not marked as provider-tokenized."""
        return card_selector.get_non_tokenized_card_payment_methods()

    @staticmethod
    def get_virtual_card_payment_methods():
        """Retrieve virtual card payment methods."""
        return card_selector.get_virtual_card_payment_methods()

    @staticmethod
    def get_physical_card_payment_methods():
        """Retrieve card payment methods not marked as virtual."""
        return card_selector.get_physical_card_payment_methods()

    @staticmethod
    def get_commercial_card_payment_methods():
        """Retrieve commercial or business card payment methods."""
        return card_selector.get_commercial_card_payment_methods()

    @staticmethod
    def get_contactless_card_payment_methods():
        """Retrieve card payment methods supporting contactless transactions."""
        return card_selector.get_contactless_card_payment_methods()

    @staticmethod
    def get_network_tokenized_card_payment_methods():
        """Retrieve card payment methods using network tokens."""
        return card_selector.get_network_tokenized_card_payment_methods()

    # ------------------------------------------------------------------
    # Expiration retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_methods_with_known_expiry():
        """Retrieve card payment methods with a known expiration date."""
        return card_selector.get_card_payment_methods_with_known_expiry()

    @staticmethod
    def get_card_payment_methods_with_unknown_expiry():
        """Retrieve card payment methods without an expiration date."""
        return card_selector.get_card_payment_methods_with_unknown_expiry()

    @staticmethod
    def get_expired_card_payment_methods(*, as_of=None):
        """
        Retrieve cards whose expiration month precedes the supplied date.

        Cards remain valid through the final day of their expiration month.
        """
        return card_selector.get_expired_card_payment_methods(
            as_of=as_of
        )

    @staticmethod
    def get_unexpired_card_payment_methods(*, as_of=None):
        """
        Retrieve cards that have no known expiration or have not expired.

        The current expiration month is included.
        """
        return card_selector.get_unexpired_card_payment_methods(
            as_of=as_of
        )

    @staticmethod
    def get_card_payment_methods_expiring_in_month(
        month: int,
        year: int,
    ):
        """Retrieve cards expiring in the specified month and year."""
        if (
            not isinstance(month, int)
            or isinstance(month, bool)
            or not isinstance(year, int)
            or isinstance(year, bool)
        ):
            raise ValidationError(
                {"expiry_date": "Month and year must be integers."}
            )

        return card_selector.get_card_payment_methods_expiring_in_month(
            month,
            year,
        )

    # ------------------------------------------------------------------
    # Search and filtering
    # ------------------------------------------------------------------

    @staticmethod
    def search_card_payment_methods(search_term: str):
        """
        Search safe card metadata and related names.

        Searches do not inspect or expose full card credentials.
        """
        if not isinstance(search_term, str):
            raise ValidationError(
                {"search_term": "The search term must be a string."}
            )

        return card_selector.search_card_payment_methods(
            search_term
        )

    @staticmethod
    def filter_card_payment_methods(
        queryset=None,
        **filters,
    ):
        """
        Apply supported optional filters to a card payment method queryset.

        Boolean filters preserve the distinction between False and an
        omitted value in the selector layer.
        """
        return card_selector.filter_card_payment_methods(
            queryset,
            **filters,
        )

    # ------------------------------------------------------------------
    # Payment method status and verification
    # ------------------------------------------------------------------

    @staticmethod
    def get_available_card_payment_methods():
        """Retrieve cards whose reusable payment methods are active."""
        return card_selector.get_available_card_payment_methods()

    @staticmethod
    def get_unavailable_card_payment_methods():
        """Retrieve cards whose reusable payment methods are inactive."""
        return card_selector.get_unavailable_card_payment_methods()

    @staticmethod
    def get_verified_card_payment_methods():
        """Retrieve cards with a verified reusable payment method."""
        return card_selector.get_verified_card_payment_methods()

    @staticmethod
    def get_unverified_card_payment_methods():
        """Retrieve cards with an unverified reusable payment method."""
        return card_selector.get_unverified_card_payment_methods()

    @staticmethod
    def get_card_payment_methods_by_payment_method_status(status: str):
        """Retrieve cards matching their payment method's status."""
        return (
            card_selector
            .get_card_payment_methods_by_payment_method_status(
                status
            )
        )

    @staticmethod
    def get_card_payment_methods_by_verification_status(
        verification_status: str,
    ):
        """Retrieve cards matching their payment method's verification status."""
        return (
            card_selector
            .get_card_payment_methods_by_verification_status(
                verification_status
            )
        )

    # ------------------------------------------------------------------
    # Counts and existence checks
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_count(queryset=None) -> int:
        """Return the number of matching card payment methods."""
        if queryset is None:
            queryset = card_selector.get_card_payment_method_queryset()

        return queryset.count()

    @staticmethod
    def card_payment_method_exists(
        *,
        card_payment_method_id=None,
        payment_method_id=None,
        card_token=None,
        provider_payment_method_reference=None,
    ) -> bool:
        """
        Check whether a card payment method matches any supplied identifier.

        Returns False when no usable identifier is supplied.
        """
        return card_selector.card_payment_method_exists(
            card_payment_method_id=card_payment_method_id,
            payment_method_id=payment_method_id,
            card_token=card_token,
            provider_payment_method_reference=(
                provider_payment_method_reference
            ),
        )

    # ------------------------------------------------------------------
    # Ordered retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_latest_card_payment_methods(limit: int = 10):
        """Retrieve the most recently created card payment methods."""
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise ValidationError(
                {"limit": "The result limit must be an integer."}
            )

        return card_selector.get_latest_card_payment_methods(
            limit
        )

    @staticmethod
    def get_ordered_card_payment_methods(
        *,
        ordering=("-created_at", "id"),
    ):
        """Retrieve card payment methods using the requested ordering."""
        if isinstance(ordering, str):
            ordering = (ordering,)

        if not isinstance(ordering, (tuple, list)):
            raise ValidationError(
                {"ordering": "Ordering must be a string, tuple, or list."}
            )

        if not ordering or any(
            not isinstance(field, str) or not field.strip()
            for field in ordering
        ):
            raise ValidationError(
                {
                    "ordering": (
                        "At least one valid ordering field is required."
                    )
                }
            )

        return card_selector.get_ordered_card_payment_methods(
            ordering=tuple(ordering)
        )

    # ------------------------------------------------------------------
    # Payment method queryset composition
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_methods_queryset_for_payment_method(
        payment_method_queryset,
    ):
        """
        Restrict card records to payment methods in a supplied queryset.

        This allows card selectors to be composed with higher-level payment
        method selectors without materializing related IDs in application
        memory.
        """
        if payment_method_queryset is None:
            raise ValidationError(
                {
                    "payment_method_queryset": (
                        "A payment method queryset is required."
                    )
                }
            )

        return (
            card_selector
            .get_card_payment_methods_queryset_for_payment_method(
                payment_method_queryset
            )
        )