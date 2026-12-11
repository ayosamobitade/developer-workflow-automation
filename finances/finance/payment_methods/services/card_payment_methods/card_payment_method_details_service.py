from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)
from core.finance.payment_methods.selectors.card_payment_methods import (
    card_payment_method_details_selector as details_selector,
)


class CardPaymentMethodDetailsService:
    """
    Business operations for supplementary card payment method details.

    This service owns creation, modification, deletion, and retrieval of
    CardPaymentMethodDetails records. Query construction and filtering remain
    in the selector layer.

    Only non-sensitive card product and enrichment information should be
    stored here. Never pass full PANs, CVVs, PINs, magnetic-stripe data, or
    other authentication secrets into this service.
    """

    model = CardPaymentMethodDetails

    # ------------------------------------------------------------------
    # Creation and updates
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def create_card_payment_method_details(
        cls,
        *,
        card_payment_method,
        **details_data,
    ) -> CardPaymentMethodDetails:
        """
        Create supplementary details for a card payment method.

        A card payment method can have only one supplementary details record.
        Model validation is executed by the model's save() implementation.
        """
        if card_payment_method is None:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "A card payment method is required."
                    )
                }
            )

        if "card_payment_method" in details_data:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "Pass the card payment method using the "
                        "card_payment_method argument."
                    )
                }
            )

        try:
            details = cls.model(
                card_payment_method=card_payment_method,
                **details_data,
            )
            details.save()
            return details
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "Supplementary details already exist for this "
                        "card payment method."
                    )
                }
            ) from exc

    @classmethod
    @transaction.atomic
    def update_card_payment_method_details(
        cls,
        details_id,
        **updates,
    ) -> CardPaymentMethodDetails:
        """
        Update an existing supplementary details record.

        The associated card payment method cannot be changed through this
        operation because it is the record's unique owning relationship.
        """
        details = cls.get_card_payment_method_details(details_id)

        if details is None:
            raise ValidationError(
                {
                    "details_id": (
                        "Card payment method details were not found."
                    )
                }
            )

        if not updates:
            return details

        if "id" in updates or "pk" in updates:
            raise ValidationError(
                {
                    "id": "The details primary key cannot be changed."
                }
            )

        if "card_payment_method" in updates:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "The associated card payment method cannot be "
                        "changed."
                    )
                }
            )

        if "card_payment_method_id" in updates:
            raise ValidationError(
                {
                    "card_payment_method_id": (
                        "The associated card payment method cannot be "
                        "changed."
                    )
                }
            )

        for field, value in updates.items():
            if not hasattr(details, field):
                raise ValidationError(
                    {field: "This is not a valid details attribute."}
                )

            if field.startswith("_"):
                raise ValidationError(
                    {field: "Private attributes cannot be updated."}
                )

            setattr(details, field, value)

        details.save()
        return details

    @classmethod
    @transaction.atomic
    def update_card_payment_method_details_fields(
        cls,
        details_id,
        updates: dict,
    ) -> CardPaymentMethodDetails:
        """
        Update supplementary details using a dictionary of field values.
        """
        if not isinstance(updates, dict):
            raise ValidationError(
                {"updates": "Updates must be supplied as a dictionary."}
            )

        return cls.update_card_payment_method_details(
            details_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def get_or_create_card_payment_method_details(
        cls,
        *,
        card_payment_method,
        defaults: dict | None = None,
    ) -> tuple[CardPaymentMethodDetails, bool]:
        """
        Retrieve existing details or create them for a card payment method.

        Returns the details instance and a boolean indicating whether it
        was created.
        """
        if card_payment_method is None:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "A card payment method is required."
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
        }

        invalid_fields = forbidden_fields.intersection(defaults)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied in defaults."
                    for field in invalid_fields
                }
            )

        details, created = cls.model.objects.get_or_create(
            card_payment_method=card_payment_method,
            defaults=defaults,
        )

        return details, created

    @classmethod
    @transaction.atomic
    def update_or_create_card_payment_method_details(
        cls,
        *,
        card_payment_method,
        defaults: dict | None = None,
    ) -> tuple[CardPaymentMethodDetails, bool]:
        """
        Update existing details or create them for a card payment method.

        Returns the details instance and a boolean indicating whether it
        was created.
        """
        if card_payment_method is None:
            raise ValidationError(
                {
                    "card_payment_method": (
                        "A card payment method is required."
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
        }

        invalid_fields = forbidden_fields.intersection(defaults)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied in defaults."
                    for field in invalid_fields
                }
            )

        details, created = cls.model.objects.update_or_create(
            card_payment_method=card_payment_method,
            defaults=defaults,
        )

        return details, created

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def delete_card_payment_method_details(cls, details_id) -> bool:
        """
        Delete supplementary details by primary key.

        Returns True when a record was deleted and False when it did not
        exist.
        """
        details = cls.get_card_payment_method_details(details_id)

        if details is None:
            return False

        details.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_card_payment_method_details_for_card(
        cls,
        card_payment_method_id,
    ) -> bool:
        """
        Delete supplementary details associated with a card payment method.
        """
        details = (
            cls.get_card_payment_method_details_by_card_payment_method(
                card_payment_method_id
            )
        )

        if details is None:
            return False

        details.delete()
        return True

    # ------------------------------------------------------------------
    # Primary retrieval operations
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_queryset():
        """Return the optimized base details queryset."""
        return details_selector.get_card_payment_method_details_queryset()

    @staticmethod
    def get_card_payment_method_details(
        details_id,
    ) -> CardPaymentMethodDetails | None:
        """Retrieve details by primary key."""
        return details_selector.get_card_payment_method_details(
            details_id
        )

    @staticmethod
    def get_card_payment_method_details_by_card_payment_method(
        card_payment_method_id,
    ) -> CardPaymentMethodDetails | None:
        """Retrieve details by their associated card payment method."""
        return (
            details_selector
            .get_card_payment_method_details_by_card_payment_method(
                card_payment_method_id
            )
        )

    # ------------------------------------------------------------------
    # Product and card classification retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_by_product_code(
        product_code: str,
    ):
        """Retrieve details matching a card product code."""
        return (
            details_selector
            .get_card_payment_method_details_by_product_code(
                product_code
            )
        )

    @staticmethod
    def get_card_payment_method_details_by_product_name(
        product_name: str,
    ):
        """Retrieve details matching a card product name."""
        return (
            details_selector
            .get_card_payment_method_details_by_product_name(
                product_name
            )
        )

    @staticmethod
    def get_card_payment_method_details_by_card_level(
        card_level: str,
    ):
        """Retrieve details matching a card level."""
        return details_selector.get_card_payment_method_details_by_card_level(
            card_level
        )

    @staticmethod
    def get_card_payment_method_details_by_issuer_segment(
        issuer_segment: str,
    ):
        """Retrieve details matching an issuer-defined segment."""
        return (
            details_selector
            .get_card_payment_method_details_by_issuer_segment(
                issuer_segment
            )
        )

    @staticmethod
    def get_card_payment_method_details_by_currency(
        currency_code: str,
    ):
        """Retrieve details associated with a card currency."""
        return details_selector.get_card_payment_method_details_by_currency(
            currency_code
        )

    @staticmethod
    def get_card_payment_method_details_by_region(
        region: str,
    ):
        """Retrieve details associated with a geographical region."""
        return details_selector.get_card_payment_method_details_by_region(
            region
        )

    # ------------------------------------------------------------------
    # Related card identity retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_by_card_network(
        card_network_id,
    ):
        """Retrieve details belonging to a card network."""
        return (
            details_selector
            .get_card_payment_method_details_by_card_network(
                card_network_id
            )
        )

    @staticmethod
    def get_card_payment_method_details_by_card_issuer(
        card_issuer_id,
    ):
        """Retrieve details belonging to a card issuer."""
        return (
            details_selector
            .get_card_payment_method_details_by_card_issuer(
                card_issuer_id
            )
        )

    @staticmethod
    def get_card_payment_method_details_by_issuing_country(
        country_code: str,
    ):
        """Retrieve details for cards issued in a country."""
        return (
            details_selector
            .get_card_payment_method_details_by_issuing_country(
                country_code
            )
        )

    # ------------------------------------------------------------------
    # 3-D Secure retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_with_3ds_support():
        """Retrieve details for cards supporting 3-D Secure."""
        return (
            details_selector
            .get_card_payment_method_details_with_3ds_support()
        )

    @staticmethod
    def get_card_payment_method_details_without_3ds_support():
        """Retrieve details for cards without 3-D Secure support."""
        return (
            details_selector
            .get_card_payment_method_details_without_3ds_support()
        )

    @staticmethod
    def get_card_payment_method_details_by_3ds_version(
        version: str,
    ):
        """Retrieve details supporting a specific 3-D Secure version."""
        return details_selector.get_card_payment_method_details_by_3ds_version(
            version
        )

    @staticmethod
    def get_card_payment_method_details_with_frictionless_authentication():
        """Retrieve details supporting frictionless authentication."""
        return (
            details_selector
            .get_card_payment_method_details_with_frictionless_authentication()
        )

    @staticmethod
    def get_card_payment_method_details_with_challenge_authentication():
        """Retrieve details supporting challenge authentication."""
        return (
            details_selector
            .get_card_payment_method_details_with_challenge_authentication()
        )

    @staticmethod
    def get_card_payment_method_details_with_3ds_authentication():
        """Retrieve details supporting at least one 3-D Secure feature."""
        return (
            details_selector
            .get_card_payment_method_details_with_3ds_authentication()
        )

    # ------------------------------------------------------------------
    # Network tokenization retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_with_network_tokenization():
        """Retrieve details supporting network tokenization."""
        return (
            details_selector
            .get_card_payment_method_details_with_network_tokenization()
        )

    @staticmethod
    def get_card_payment_method_details_without_network_tokenization():
        """Retrieve details without network tokenization support."""
        return (
            details_selector
            .get_card_payment_method_details_without_network_tokenization()
        )

    @staticmethod
    def get_card_payment_method_details_by_token_assurance_level(
        assurance_level: str,
    ):
        """Retrieve tokenized details matching an assurance level."""
        return (
            details_selector
            .get_card_payment_method_details_by_token_assurance_level(
                assurance_level
            )
        )

    @staticmethod
    def get_card_payment_method_details_with_network_token_assurance():
        """Retrieve tokenized details with a known assurance level."""
        return (
            details_selector
            .get_card_payment_method_details_with_network_token_assurance()
        )

    # ------------------------------------------------------------------
    # Transaction capability retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_with_recurring_transactions():
        """Retrieve details supporting recurring transactions."""
        return (
            details_selector
            .get_card_payment_method_details_with_recurring_transactions()
        )

    @staticmethod
    def get_card_payment_method_details_with_installment_transactions():
        """Retrieve details supporting installment transactions."""
        return (
            details_selector
            .get_card_payment_method_details_with_installment_transactions()
        )

    @staticmethod
    def get_card_payment_method_details_with_stored_credentials():
        """Retrieve details supporting stored-credential transactions."""
        return (
            details_selector
            .get_card_payment_method_details_with_stored_credentials()
        )

    @staticmethod
    def get_card_payment_method_details_with_account_updater():
        """Retrieve details supporting account-updater services."""
        return (
            details_selector
            .get_card_payment_method_details_with_account_updater()
        )

    # ------------------------------------------------------------------
    # Digital wallet retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_by_digital_wallet(
        provider: str,
    ):
        """Retrieve details associated with a specific digital wallet."""
        return (
            details_selector
            .get_card_payment_method_details_by_digital_wallet(
                provider
            )
        )

    @staticmethod
    def get_card_payment_method_details_with_digital_wallet():
        """Retrieve details associated with any digital wallet."""
        return (
            details_selector
            .get_card_payment_method_details_with_digital_wallet()
        )

    # ------------------------------------------------------------------
    # Provider enrichment retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_with_enrichment_data():
        """Retrieve details containing provider-enriched information."""
        return (
            details_selector
            .get_card_payment_method_details_with_enrichment_data()
        )

    @staticmethod
    def get_card_payment_method_details_by_enrichment_source(
        source: str,
    ):
        """Retrieve details enriched by a specified provider or service."""
        return (
            details_selector
            .get_card_payment_method_details_by_enrichment_source(
                source
            )
        )

    @staticmethod
    def get_card_payment_method_details_enriched_since(timestamp):
        """Retrieve details enriched at or after a timestamp."""
        return (
            details_selector
            .get_card_payment_method_details_enriched_since(
                timestamp
            )
        )

    # ------------------------------------------------------------------
    # Date-based retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_created_between(
        start_datetime,
        end_datetime,
    ):
        """Retrieve details created within an inclusive datetime range."""
        if start_datetime > end_datetime:
            raise ValidationError(
                {
                    "date_range": (
                        "The start datetime must not be later than "
                        "the end datetime."
                    )
                }
            )

        return (
            details_selector
            .get_card_payment_method_details_created_between(
                start_datetime,
                end_datetime,
            )
        )

    @staticmethod
    def get_card_payment_method_details_updated_since(timestamp):
        """Retrieve details updated at or after a timestamp."""
        return (
            details_selector
            .get_card_payment_method_details_updated_since(
                timestamp
            )
        )

    # ------------------------------------------------------------------
    # Search and filtering
    # ------------------------------------------------------------------

    @staticmethod
    def search_card_payment_method_details(search_term: str):
        """Search supplementary details and related card identifiers."""
        if not isinstance(search_term, str):
            raise ValidationError(
                {"search_term": "The search term must be a string."}
            )

        return details_selector.search_card_payment_method_details(
            search_term
        )

    @staticmethod
    def filter_card_payment_method_details(
        queryset=None,
        **filters,
    ):
        """
        Apply supported optional filters to a details queryset.

        Boolean filters preserve the distinction between False and an
        omitted value in the selector layer.
        """
        return details_selector.filter_card_payment_method_details(
            queryset,
            **filters,
        )

    # ------------------------------------------------------------------
    # Counts and supported choices
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_count(queryset=None) -> int:
        """Return the number of matching details records."""
        return details_selector.get_card_payment_method_details_count(
            queryset
        )

    @staticmethod
    def get_card_payment_method_details_by_card_levels() -> list[str]:
        """Return all supported card-level values."""
        return (
            details_selector
            .get_card_payment_method_details_by_card_levels()
        )

    @staticmethod
    def get_card_payment_method_details_by_3ds_versions() -> list[str]:
        """Return all supported 3-D Secure protocol versions."""
        return (
            details_selector
            .get_card_payment_method_details_by_3ds_versions()
        )

    @staticmethod
    def get_card_payment_method_details_by_token_assurance_levels(
    ) -> list[str]:
        """Return all supported token assurance levels."""
        return (
            details_selector
            .get_card_payment_method_details_by_token_assurance_levels()
        )

    # ------------------------------------------------------------------
    # Ordered retrieval
    # ------------------------------------------------------------------

    @staticmethod
    def get_card_payment_method_details_ordered_by_product_name():
        """Retrieve details ordered alphabetically by product name."""
        return (
            details_selector
            .get_card_payment_method_details_ordered_by_product_name()
        )

    @staticmethod
    def get_card_payment_method_details_ordered_by_card_level():
        """Retrieve details ordered by card level and product name."""
        return (
            details_selector
            .get_card_payment_method_details_ordered_by_card_level()
        )

    @staticmethod
    def get_card_payment_method_details_ordered_by_enrichment_timestamp():
        """Retrieve details ordered by most recent enrichment timestamp."""
        return (
            details_selector
            .get_card_payment_method_details_ordered_by_enrichment_timestamp()
        )