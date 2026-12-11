import uuid

from django.core.exceptions import ValidationError
from django.db import models


class CardPaymentMethodDetails(models.Model):
    """
    Stores supplementary, non-sensitive information about a card payment
    method.

    Core card identity, network, issuer, expiry, and token references belong
    to CardPaymentMethod. This model stores additional card product,
    authentication, transaction capability, and provider-enrichment details.

    Never store a full PAN, CVV, PIN, magnetic-stripe data, or other
    authentication secrets in this model.
    """

    class CardLevel(models.TextChoices):
        CLASSIC = "CLASSIC", "Classic"
        STANDARD = "STANDARD", "Standard"
        GOLD = "GOLD", "Gold"
        PLATINUM = "PLATINUM", "Platinum"
        SIGNATURE = "SIGNATURE", "Signature"
        INFINITE = "INFINITE", "Infinite"
        WORLD = "WORLD", "World"
        WORLD_ELITE = "WORLD_ELITE", "World Elite"
        BUSINESS = "BUSINESS", "Business"
        CORPORATE = "CORPORATE", "Corporate"
        PURCHASING = "PURCHASING", "Purchasing"
        ELECTRON = "ELECTRON", "Electron"
        MAESTRO = "MAESTRO", "Maestro"
        OTHER = "OTHER", "Other"
        UNKNOWN = "UNKNOWN", "Unknown"

    class ThreeDSVersion(models.TextChoices):
        V1 = "1.0", "3-D Secure 1.0"
        V2_1 = "2.1", "3-D Secure 2.1"
        V2_2 = "2.2", "3-D Secure 2.2"
        V2_3 = "2.3", "3-D Secure 2.3"
        UNKNOWN = "UNKNOWN", "Unknown"

    class TokenAssuranceLevel(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        UNKNOWN = "UNKNOWN", "Unknown"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    card_payment_method = models.OneToOneField(
        "card_payment_methods.CardPaymentMethod",
        on_delete=models.CASCADE,
        related_name="details",
        help_text="The card payment method these supplementary details describe.",
    )

    card_product_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Name of the card product assigned by the issuer or network.",
    )

    card_product_code = models.CharField(
        max_length=50,
        blank=True,
        db_index=True,
        help_text="Issuer or network code identifying the card product.",
    )

    card_level = models.CharField(
        max_length=20,
        choices=CardLevel.choices,
        default=CardLevel.UNKNOWN,
        db_index=True,
        help_text="Commercial or consumer tier assigned to the card product.",
    )

    issuer_segment = models.CharField(
        max_length=100,
        blank=True,
        help_text="Issuer-defined segment or portfolio classification.",
    )

    issuer_contact_phone = models.CharField(
        max_length=40,
        blank=True,
        help_text="Public customer-support telephone number supplied by the issuer.",
    )

    issuer_website_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Public website address supplied for the card issuer.",
    )

    card_currency_code = models.CharField(
        max_length=3,
        blank=True,
        help_text="ISO 4217 currency code associated with the card product.",
    )

    card_region = models.CharField(
        max_length=100,
        blank=True,
        help_text="Geographical region or market associated with the card product.",
    )

    is_3ds_supported = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the card supports 3-D Secure authentication.",
    )

    three_ds_version = models.CharField(
        max_length=10,
        choices=ThreeDSVersion.choices,
        blank=True,
        help_text="The 3-D Secure protocol version supported by the card.",
    )

    supports_frictionless_authentication = models.BooleanField(
        default=False,
        help_text="Whether frictionless 3-D Secure authentication is supported.",
    )

    supports_challenge_authentication = models.BooleanField(
        default=False,
        help_text="Whether challenge-based 3-D Secure authentication is supported.",
    )

    supports_recurring_transactions = models.BooleanField(
        default=False,
        help_text="Whether recurring card transactions are supported.",
    )

    supports_installment_transactions = models.BooleanField(
        default=False,
        help_text="Whether installment transactions are supported.",
    )

    supports_stored_credentials = models.BooleanField(
        default=False,
        help_text="Whether card-on-file or stored-credential transactions are supported.",
    )

    supports_account_updater = models.BooleanField(
        default=False,
        help_text="Whether account-updater services are supported for this card.",
    )

    supports_network_tokenization = models.BooleanField(
        default=False,
        help_text="Whether the card product supports network tokenization.",
    )

    token_assurance_level = models.CharField(
        max_length=10,
        choices=TokenAssuranceLevel.choices,
        default=TokenAssuranceLevel.UNKNOWN,
        help_text="Assurance classification reported for a network token.",
    )

    token_requestor_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Non-sensitive token requestor identifier or reference.",
    )

    digital_wallet_provider = models.CharField(
        max_length=100,
        blank=True,
        help_text="Digital wallet provider associated with the card, if applicable.",
    )

    provider_enrichment_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Reference to the provider's card-enrichment record.",
    )

    enrichment_source = models.CharField(
        max_length=100,
        blank=True,
        help_text="Name of the service or provider that supplied these details.",
    )

    enrichment_timestamp = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Time at which the supplementary card information was retrieved.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive card product and enrichment metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_card_details"
        verbose_name = "Card Payment Method Details"
        verbose_name_plural = "Card Payment Method Details"
        ordering = ("-created_at", "id")
        indexes = [
            models.Index(
                fields=["card_level", "card_product_code"],
                name="fpmcd_level_product_idx",
            ),
            models.Index(
                fields=["is_3ds_supported", "three_ds_version"],
                name="fpmcd_3ds_version_idx",
            ),
            models.Index(
                fields=["supports_network_tokenization", "token_assurance_level"],
                name="fpmcd_token_assurance_idx",
            ),
            models.Index(
                fields=["enrichment_source", "enrichment_timestamp"],
                name="fpmcd_enrichment_source_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(card_currency_code="")
                    | models.Q(card_currency_code__regex=r"^[A-Z]{3}$")
                ),
                name="fpmcd_valid_currency_code",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_3ds_supported=True)
                    | models.Q(three_ds_version="")
                ),
                name="fpmcd_3ds_version_requires_support",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_3ds_supported=True)
                    | (
                        models.Q(supports_frictionless_authentication=False)
                        & models.Q(supports_challenge_authentication=False)
                    )
                ),
                name="fpmcd_3ds_features_require_support",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(supports_network_tokenization=True)
                    | models.Q(token_assurance_level="UNKNOWN")
                ),
                name="fpmcd_token_assurance_requires_support",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        text_fields = (
            "card_product_name",
            "card_product_code",
            "issuer_segment",
            "issuer_contact_phone",
            "issuer_website_url",
            "card_currency_code",
            "card_region",
            "token_requestor_reference",
            "digital_wallet_provider",
            "provider_enrichment_reference",
            "enrichment_source",
        )

        for field in text_fields:
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.card_currency_code = (
            self.card_currency_code or ""
        ).upper()

        if self.card_currency_code and (
            len(self.card_currency_code) != 3
            or not self.card_currency_code.isalpha()
        ):
            errors["card_currency_code"] = (
                "Enter a valid three-letter ISO 4217 currency code."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Card payment method details metadata must be a dictionary."
            )

        if not self.is_3ds_supported and self.three_ds_version:
            errors["three_ds_version"] = (
                "A 3-D Secure version cannot be specified when 3-D Secure "
                "is not supported."
            )

        if not self.is_3ds_supported and (
            self.supports_frictionless_authentication
            or self.supports_challenge_authentication
        ):
            errors["is_3ds_supported"] = (
                "3-D Secure must be supported when authentication features "
                "are enabled."
            )

        if (
            self.token_assurance_level
            != self.TokenAssuranceLevel.UNKNOWN
            and not self.supports_network_tokenization
        ):
            errors["token_assurance_level"] = (
                "A token assurance level requires network tokenization support."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        for field in (
            "card_product_name",
            "card_product_code",
            "issuer_segment",
            "issuer_contact_phone",
            "issuer_website_url",
            "card_currency_code",
            "card_region",
            "token_requestor_reference",
            "digital_wallet_provider",
            "provider_enrichment_reference",
            "enrichment_source",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.card_currency_code = (
            self.card_currency_code or ""
        ).upper()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def supports_3ds_authentication(self):
        """Return whether any 3-D Secure authentication is supported."""
        return self.is_3ds_supported and bool(
            self.three_ds_version
            or self.supports_frictionless_authentication
            or self.supports_challenge_authentication
        )

    @property
    def has_network_token_assurance(self):
        """Return whether a meaningful network token assurance level exists."""
        return (
            self.supports_network_tokenization
            and self.token_assurance_level
            != self.TokenAssuranceLevel.UNKNOWN
        )

    @property
    def has_enrichment_data(self):
        """Return whether the record contains provider-enriched information."""
        return bool(
            self.enrichment_source
            or self.provider_enrichment_reference
            or self.enrichment_timestamp
        )

    def __str__(self):
        card_method = self.card_payment_method
        card_label = card_method.masked_number or "Card"
        return f"{card_label} details"