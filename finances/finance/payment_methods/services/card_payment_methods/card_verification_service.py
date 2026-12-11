from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)
from core.finance.payment_methods.selectors.card_payment_methods import (
    card_verification_selector as card_selector,
)


class CardVerificationService:
    """
    Business operations for card-specific verification records.

    This service owns creation, modification, deletion, and retrieval of
    CardVerification records. Query construction and filtering remain in the
    selector layer.

    The shared PaymentMethodVerification record owns the verification
    lifecycle. This service manages only card-specific verification results
    and non-sensitive evidence references.

    Full card numbers, CVV/CVC values, PINs, passwords, authentication
    secrets, magnetic-stripe data, and provider credentials must never be
    stored or passed into this service.
    """

    model = CardVerification

    # ------------------------------------------------------------------
    # Creation and updates
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def create_card_verification(
        cls,
        *,
        card_payment_method,
        payment_method_verification,
        **verification_data,
    ) -> CardVerification:
        """
        Create card-specific verification results.

        The shared verification must be a CARD verification belonging to
        the same canonical payment method as the supplied card payment
        method. Model validation is executed by save().
        """
        if card_payment_method is None:
            raise ValidationError(
                {"card_payment_method": "A card payment method is required."}
            )

        if payment_method_verification is None:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "A shared payment method verification is required."
                    )
                }
            )

        reserved_fields = {
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
        }
        invalid_fields = reserved_fields.intersection(verification_data)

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
            card_verification = cls.model(
                card_payment_method=card_payment_method,
                payment_method_verification=payment_method_verification,
                **verification_data,
            )
            card_verification.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "Card verification could not be created because "
                        "the shared verification is already associated "
                        "with another card verification or the supplied "
                        "relationships conflict with an existing record."
                    )
                }
            ) from exc

        return card_verification

    @classmethod
    @transaction.atomic
    def update_card_verification(
        cls,
        card_verification_id,
        **updates,
    ) -> CardVerification:
        """
        Update an existing card verification.

        The primary key, owning card payment method, shared verification,
        and creation timestamp cannot be changed through this operation.
        Model validation is executed when the record is saved.
        """
        card_verification = cls.get_card_verification(
            card_verification_id
        )

        if card_verification is None:
            raise ValidationError(
                {
                    "card_verification_id": (
                        "Card verification was not found."
                    )
                }
            )

        if not updates:
            return card_verification

        forbidden_fields = {
            "id",
            "pk",
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
            "created_at",
            "updated_at",
        }
        invalid_fields = forbidden_fields.intersection(updates)

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This card verification attribute cannot be "
                        "changed through this operation."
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
                            "This is not a valid card verification field."
                        )
                    }
                )

            setattr(card_verification, field, value)

        try:
            card_verification.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "card_verification": (
                        "The card verification could not be updated "
                        "because the supplied data conflicts with an "
                        "existing record."
                    )
                }
            ) from exc

        return card_verification

    @classmethod
    @transaction.atomic
    def update_card_verification_fields(
        cls,
        card_verification_id,
        updates: dict,
    ) -> CardVerification:
        """Update a card verification using a dictionary of field values."""
        if not isinstance(updates, dict):
            raise ValidationError(
                {"updates": "Updates must be supplied as a dictionary."}
            )

        return cls.update_card_verification(
            card_verification_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def get_or_create_card_verification(
        cls,
        *,
        card_payment_method,
        payment_method_verification,
        defaults: dict | None = None,
    ) -> tuple[CardVerification, bool]:
        """
        Retrieve or create a card verification for a shared verification.

        The shared verification is the lookup key because each shared
        PaymentMethodVerification can have only one associated
        CardVerification.

        Returns the card verification instance and a boolean indicating
        whether it was created.
        """
        if card_payment_method is None:
            raise ValidationError(
                {"card_payment_method": "A card payment method is required."}
            )

        if payment_method_verification is None:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "A shared payment method verification is required."
                    )
                }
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
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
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
            card_verification, created = cls.model.objects.get_or_create(
                payment_method_verification=payment_method_verification,
                defaults={
                    "card_payment_method": card_payment_method,
                    **defaults,
                },
            )
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "Card verification could not be created for "
                        "the supplied shared verification."
                    )
                }
            ) from exc

        return card_verification, created

    @classmethod
    @transaction.atomic
    def update_or_create_card_verification(
        cls,
        *,
        card_payment_method,
        payment_method_verification,
        defaults: dict | None = None,
    ) -> tuple[CardVerification, bool]:
        """
        Update or create a card verification for a shared verification.

        The shared verification is the lookup key and cannot be replaced
        through defaults. The owning card payment method is assigned when
        creating a record and remains unchanged when updating an existing
        record.

        Returns the card verification instance and a boolean indicating
        whether it was created.
        """
        if card_payment_method is None:
            raise ValidationError(
                {"card_payment_method": "A card payment method is required."}
            )

        if payment_method_verification is None:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "A shared payment method verification is required."
                    )
                }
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
            "card_payment_method",
            "card_payment_method_id",
            "payment_method_verification",
            "payment_method_verification_id",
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
            card_verification, created = cls.model.objects.update_or_create(
                payment_method_verification=payment_method_verification,
                defaults={
                    "card_payment_method": card_payment_method,
                    **defaults,
                },
            )
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method_verification": (
                        "Card verification could not be saved for "
                        "the supplied shared verification."
                    )
                }
            ) from exc

        return card_verification, created

    # ------------------------------------------------------------------
    # Verification result updates
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def record_card_verification_result(
        cls,
        card_verification_id,
        *,
        cardholder_name_match,
        card_number_match,
        **result_data,
    ) -> CardVerification:
        """
        Record the required cardholder-name and card-number comparison results.

        Additional card-specific results can be supplied through result_data.
        The model validates whether the resulting verification state is
        consistent with the shared verification lifecycle.
        """
        updates = {
            "cardholder_name_match": cardholder_name_match,
            "card_number_match": card_number_match,
            **result_data,
        }

        return cls.update_card_verification(
            card_verification_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def record_card_authentication_result(
        cls,
        card_verification_id,
        *,
        authentication_result,
        authentication_reference=None,
        provider_response_code=None,
        provider_response_message=None,
    ) -> CardVerification:
        """
        Record a cardholder authentication outcome.

        Only non-secret authentication references and provider response
        information may be supplied. Authentication credentials, passwords,
        one-time passwords, and other authentication secrets must never be
        passed into this operation.
        """
        updates = {
            "authentication_result": authentication_result,
        }

        if authentication_reference is not None:
            updates["authentication_reference"] = authentication_reference

        if provider_response_code is not None:
            updates["provider_response_code"] = provider_response_code

        if provider_response_message is not None:
            updates["provider_response_message"] = (
                provider_response_message
            )

        return cls.update_card_verification(
            card_verification_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def record_card_verification_evidence(
        cls,
        card_verification_id,
        *,
        evidence_reference,
        evidence_metadata=None,
    ) -> CardVerification:
        """
        Record a reference to externally stored verification evidence.

        Evidence files and sensitive identity or payment credentials must
        remain in their approved secure storage systems. Only a non-secret
        reference and non-sensitive metadata are stored here.
        """
        updates = {
            "evidence_reference": evidence_reference,
        }

        if evidence_metadata is not None:
            if not isinstance(evidence_metadata, dict):
                raise ValidationError(
                    {
                        "evidence_metadata": (
                            "Evidence metadata must be a dictionary."
                        )
                    }
                )

            updates["evidence_metadata"] = evidence_metadata

        return cls.update_card_verification(
            card_verification_id,
            **updates,
        )

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def delete_card_verification(
        cls,
        card_verification_id,
    ) -> bool:
        """
        Delete a card verification by primary key.

        Returns True when a record was deleted and False when it did not
        exist. Deleting this record does not delete the associated card
        payment method or shared verification.
        """
        card_verification = cls.get_card_verification(
            card_verification_id
        )

        if card_verification is None:
            return False

        card_verification.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_card_verification_for_shared_verification(
        cls,
        payment_method_verification_id,
    ) -> bool:
        """Delete the card verification associated with a shared verification."""
        card_verification = (
            cls.get_card_verification_by_payment_method_verification_id(
                payment_method_verification_id
            )
        )

        if card_verification is None:
            return False

        card_verification.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_card_verifications_for_card_payment_method(
        cls,
        card_payment_method_id,
    ) -> int:
        """Delete all card verification records belonging to a card payment method."""
        queryset = cls.get_card_verifications_by_card_payment_method_id(
            card_payment_method_id
        )

        deleted_count, _ = queryset.delete()
        return deleted_count

    # ------------------------------------------------------------------
    # Primary retrieval operations
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_verification_queryset(*, optimize=True):
        """Return the optimized base card verification queryset."""
        return card_selector.get_card_verification_queryset(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verification(
        card_verification_id,
        *,
        optimize=True,
    ) -> CardVerification | None:
        """Retrieve a card verification by primary key."""
        return card_selector.get_card_verification_by_id(
            card_verification_id,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verification_by_payment_method_verification_id(
        payment_method_verification_id,
        *,
        optimize=True,
    ) -> CardVerification | None:
        """Retrieve the card verification associated with a shared verification."""
        return (
            card_selector
            .get_card_verification_by_payment_method_verification_id(
                payment_method_verification_id,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verification_by_card_payment_method_id(
        card_payment_method_id,
        *,
        optimize=True,
    ) -> CardVerification | None:
        """Retrieve the latest card verification for a card payment method."""
        return (
            card_selector
            .get_card_verification_by_card_payment_method_id(
                card_payment_method_id,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_by_card_payment_method_id(
        card_payment_method_id,
        *,
        optimize=True,
    ):
        """Retrieve all verifications belonging to a card payment method."""
        return (
            card_selector
            .get_card_verifications_by_card_payment_method_id(
                card_payment_method_id,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_by_payment_method_id(
        payment_method_id,
        *,
        optimize=True,
    ):
        """Retrieve card verifications belonging to a canonical payment method."""
        return card_selector.get_card_verifications_by_payment_method_id(
            payment_method_id,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_payment_method_ids(
        payment_method_ids,
        *,
        optimize=True,
    ):
        """Retrieve card verifications for the supplied canonical payment methods."""
        return card_selector.get_card_verifications_by_payment_method_ids(
            payment_method_ids,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_network_id(
        card_network_id,
        *,
        optimize=True,
    ):
        """Retrieve verifications for cards belonging to a specified network."""
        return card_selector.get_card_verifications_by_network_id(
            card_network_id,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_verified_network_id(
        verified_card_network_id,
        *,
        optimize=True,
    ):
        """Retrieve verifications reporting a specified verified card network."""
        return card_selector.get_card_verifications_by_verified_network_id(
            verified_card_network_id,
            optimize=optimize,
        )

    # ------------------------------------------------------------------
    # Search and filtering
    # ------------------------------------------------------------------

    @staticmethod
    def filter_card_verifications(
        queryset=None,
        **filters,
    ):
        """
        Apply supported optional filters to a card verification queryset.

        Boolean filters preserve the distinction between False and an
        omitted value in the selector layer.
        """
        return card_selector.filter_card_verifications(
            queryset,
            **filters,
        )

    @staticmethod
    def get_card_verifications_by_verification_method(
        verification_method,
        *,
        optimize=True,
    ):
        """Retrieve verifications performed using the specified method."""
        return (
            card_selector
            .get_card_verifications_by_verification_method(
                verification_method,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_by_authentication_result(
        authentication_result,
        *,
        optimize=True,
    ):
        """Retrieve verifications with the specified authentication outcome."""
        return (
            card_selector
            .get_card_verifications_by_authentication_result(
                authentication_result,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_authenticated_card_verifications(*, optimize=True):
        """Retrieve verifications with successful cardholder authentication."""
        return card_selector.get_authenticated_card_verifications(
            optimize=optimize,
        )

    @staticmethod
    def get_unauthenticated_card_verifications(*, optimize=True):
        """Retrieve verifications without successful cardholder authentication."""
        return card_selector.get_unauthenticated_card_verifications(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_match_result(
        match_result,
        *,
        field="cardholder_name_match",
        optimize=True,
    ):
        """
        Retrieve verifications matching a result for a supported comparison field.

        Supported fields are cardholder_name_match, card_number_match,
        expiry_match, billing_address_match, and cvv_check_result.
        """
        return card_selector.get_card_verifications_by_match_result(
            match_result,
            field=field,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_with_complete_match(*, optimize=True):
        """Retrieve verifications where both cardholder and card number match."""
        return card_selector.get_card_verifications_with_complete_match(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_without_complete_match(*, optimize=True):
        """Retrieve verifications where either required comparison does not match."""
        return card_selector.get_card_verifications_without_complete_match(
            optimize=optimize,
        )

    # ------------------------------------------------------------------
    # Cardholder match score retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_verifications_by_cardholder_match_score(
        *,
        minimum=None,
        maximum=None,
        optimize=True,
    ):
        """Retrieve verifications whose optional match score is within a range."""
        if minimum is not None and (
            not isinstance(minimum, int) or isinstance(minimum, bool)
        ):
            raise ValidationError(
                {"minimum": "The minimum match score must be an integer."}
            )

        if maximum is not None and (
            not isinstance(maximum, int) or isinstance(maximum, bool)
        ):
            raise ValidationError(
                {"maximum": "The maximum match score must be an integer."}
            )

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise ValidationError(
                {
                    "cardholder_match_score": (
                        "The minimum match score cannot exceed the maximum."
                    )
                }
            )

        for field, value in (
            ("minimum", minimum),
            ("maximum", maximum),
        ):
            if value is not None and not 0 <= value <= 100:
                raise ValidationError(
                    {field: "The match score must be between 0 and 100."}
                )

        return (
            card_selector
            .get_card_verifications_by_cardholder_match_score(
                minimum=minimum,
                maximum=maximum,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_with_match_score(*, optimize=True):
        """Retrieve verifications with a recorded cardholder comparison score."""
        return card_selector.get_card_verifications_with_match_score(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_without_match_score(*, optimize=True):
        """Retrieve verifications without a cardholder comparison score."""
        return card_selector.get_card_verifications_without_match_score(
            optimize=optimize,
        )

    # ------------------------------------------------------------------
    # Verification lifecycle retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_verified_card_verifications(queryset=None, *, optimize=True):
        """
        Retrieve card verifications whose shared lifecycle and card checks succeeded.

        This mirrors the CardVerification.is_verified property.
        """
        return card_selector.get_verified_card_verifications(
            queryset=queryset,
            optimize=optimize,
        )

    @staticmethod
    def get_unverified_card_verifications(queryset=None, *, optimize=True):
        """Retrieve card verifications that do not satisfy all success conditions."""
        return card_selector.get_unverified_card_verifications(
            queryset=queryset,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_with_verified_at(*, optimize=True):
        """Retrieve records with a card-specific verification timestamp."""
        return card_selector.get_card_verifications_with_verified_at(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_without_verified_at(*, optimize=True):
        """Retrieve records without a card-specific verification timestamp."""
        return card_selector.get_card_verifications_without_verified_at(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_shared_verification_status(
        status,
        *,
        optimize=True,
    ):
        """Retrieve card verifications matching their shared lifecycle status."""
        return (
            card_selector
            .get_card_verifications_by_shared_verification_status(
                status,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_by_shared_verification_type(
        verification_type,
        *,
        optimize=True,
    ):
        """Retrieve card verifications matching their shared verification type."""
        return (
            card_selector
            .get_card_verifications_by_shared_verification_type(
                verification_type,
                optimize=optimize,
            )
        )

    # ------------------------------------------------------------------
    # Reference and verified card identity retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_verifications_by_provider_reference(
        provider_reference,
        *,
        optimize=True,
    ):
        """Retrieve verifications by an exact shared or card-specific reference."""
        if not isinstance(provider_reference, str):
            raise ValidationError(
                {
                    "provider_reference": (
                        "The provider reference must be a string."
                    )
                }
            )

        return card_selector.get_card_verifications_by_provider_reference(
            provider_reference,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_by_verified_last_four(
        last_four,
        *,
        optimize=True,
    ):
        """Retrieve verifications matching the exact verified last four digits."""
        if not isinstance(last_four, str):
            raise ValidationError(
                {"last_four": "The last four digits must be supplied as a string."}
            )

        normalized = last_four.strip()

        if normalized and (
            len(normalized) != 4 or not normalized.isdigit()
        ):
            raise ValidationError(
                {
                    "last_four": (
                        "The verified last four must contain exactly "
                        "four digits."
                    )
                }
            )

        return card_selector.get_card_verifications_by_verified_last_four(
            normalized,
            optimize=optimize,
        )

    @staticmethod
    def search_card_verifications(
        search_term: str,
        *,
        optimize=True,
    ):
        """
        Search safe card verification metadata and related display fields.

        Searches do not inspect or expose full card credentials, CVV/CVC
        values, PINs, authentication secrets, or provider credentials.
        """
        if not isinstance(search_term, str):
            raise ValidationError(
                {"search_term": "The search term must be a string."}
            )

        return card_selector.search_card_verifications(
            search_term,
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_with_verified_network(*, optimize=True):
        """Retrieve verifications where a verified card network was identified."""
        return card_selector.get_card_verifications_with_verified_network(
            optimize=optimize,
        )

    @staticmethod
    def get_card_verifications_without_verified_network(*, optimize=True):
        """Retrieve verifications without a separately confirmed card network."""
        return card_selector.get_card_verifications_without_verified_network(
            optimize=optimize,
        )

    # ------------------------------------------------------------------
    # Counts and existence checks
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_verification_count(queryset=None) -> int:
        """Return the number of matching card verification records."""
        if queryset is None:
            queryset = card_selector.get_card_verification_queryset()

        return queryset.count()

    @staticmethod
    def card_verification_exists(
        *,
        card_verification_id=None,
        card_payment_method_id=None,
        payment_method_verification_id=None,
        authentication_reference=None,
        evidence_reference=None,
    ) -> bool:
        """
        Check whether a card verification matches any supplied identifier.

        Returns False when no usable identifier is supplied.
        """
        return card_selector.card_verification_exists(
            card_verification_id=card_verification_id,
            card_payment_method_id=card_payment_method_id,
            payment_method_verification_id=(
                payment_method_verification_id
            ),
            authentication_reference=authentication_reference,
            evidence_reference=evidence_reference,
        )

    # ------------------------------------------------------------------
    # Ordered retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_latest_card_verifications(
        limit: int = 10,
        *,
        optimize=True,
    ):
        """Retrieve the most recently created card verification records."""
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise ValidationError(
                {"limit": "The result limit must be an integer."}
            )

        if limit < 0:
            raise ValidationError(
                {"limit": "The result limit cannot be negative."}
            )

        return card_selector.get_latest_card_verifications(
            limit,
            optimize=optimize,
        )

    @staticmethod
    def get_ordered_card_verifications(
        *,
        ordering=("-created_at", "id"),
        optimize=True,
    ):
        """Retrieve card verifications using the requested ordering."""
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

        return card_selector.get_ordered_card_verifications(
            ordering=tuple(ordering),
            optimize=optimize,
        )

    # ------------------------------------------------------------------
    # Card payment method queryset composition
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_verifications_queryset_for_card_payment_methods(
        card_payment_method_queryset,
        *,
        optimize=True,
    ):
        """
        Restrict verifications to a supplied card payment method queryset.

        This allows card verification selectors to be composed with
        higher-level card payment method selectors without materializing
        related IDs in application memory.
        """
        if card_payment_method_queryset is None:
            raise ValidationError(
                {
                    "card_payment_method_queryset": (
                        "A card payment method queryset is required."
                    )
                }
            )

        return (
            card_selector
            .get_card_verifications_queryset_for_card_payment_methods(
                card_payment_method_queryset,
                optimize=optimize,
            )
        )

    @staticmethod
    def get_card_verifications_queryset_for_payment_methods(
        payment_method_queryset,
        *,
        optimize=True,
    ):
        """
        Restrict verifications to a supplied canonical payment method queryset.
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
            .get_card_verifications_queryset_for_payment_methods(
                payment_method_queryset,
                optimize=optimize,
            )
        )