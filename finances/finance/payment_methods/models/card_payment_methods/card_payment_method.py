import uuid
from datetime import date

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class CardPaymentMethod(models.Model):
    """
    Represents card-specific information for a reusable payment method.

    Sensitive card data such as the full primary account number (PAN), CVV,
    PIN, and magnetic-stripe data must never be stored in this model. Card
    credentials should be handled by a compliant payment provider or
    tokenization service. This model stores only non-sensitive card metadata
    and provider-issued references.
    """

    class CardType(models.TextChoices):
        CREDIT = "CREDIT", "Credit"
        DEBIT = "DEBIT", "Debit"
        PREPAID = "PREPAID", "Prepaid"
        CHARGE = "CHARGE", "Charge"
        OTHER = "OTHER", "Other"

    class FundingType(models.TextChoices):
        CREDIT = "CREDIT", "Credit"
        DEBIT = "DEBIT", "Debit"
        PREPAID = "PREPAID", "Prepaid"
        DEFERRED_DEBIT = "DEFERRED_DEBIT", "Deferred debit"
        UNKNOWN = "UNKNOWN", "Unknown"

    class EntryMode(models.TextChoices):
        MANUAL = "MANUAL", "Manual entry"
        CHIP = "CHIP", "EMV chip"
        CONTACTLESS = "CONTACTLESS", "Contactless"
        MAGSTRIPE = "MAGSTRIPE", "Magnetic stripe"
        TOKENIZED = "TOKENIZED", "Tokenized"
        DIGITAL_WALLET = "DIGITAL_WALLET", "Digital wallet"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="card_payment_method",
        help_text="The reusable payment method represented by this card.",
    )

    card_network = models.ForeignKey(
        "card_payment_methods.CardNetwork",
        on_delete=models.PROTECT,
        related_name="card_payment_methods",
        help_text="The payment network or scheme associated with the card.",
    )

    card_issuer = models.ForeignKey(
        "card_payment_methods.CardIssuer",
        on_delete=models.PROTECT,
        related_name="card_payment_methods",
        null=True,
        blank=True,
        help_text="The financial institution that issued the card, when known.",
    )

    cardholder_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Cardholder name as supplied by the card issuer or provider.",
    )

    card_type = models.CharField(
        max_length=20,
        choices=CardType.choices,
        default=CardType.OTHER,
        db_index=True,
        help_text="Business classification of the card.",
    )

    funding_type = models.CharField(
        max_length=20,
        choices=FundingType.choices,
        default=FundingType.UNKNOWN,
        db_index=True,
        help_text="Funding classification reported by the card network.",
    )

    entry_mode = models.CharField(
        max_length=20,
        choices=EntryMode.choices,
        blank=True,
        help_text="How the card credentials are presented for a transaction.",
    )

    last_four = models.CharField(
        max_length=4,
        blank=True,
        help_text="Last four digits of the card number; never store the full PAN.",
    )

    first_six = models.CharField(
        max_length=6,
        blank=True,
        help_text="First six digits of the card number, when permitted by policy.",
    )

    expiry_month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Card expiration month, from 1 through 12.",
    )

    expiry_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Four-digit card expiration year.",
    )

    issuing_country_code = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text="ISO 3166-1 alpha-2 country code of the issuing country.",
    )

    issuing_country_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Display name of the card's issuing country.",
    )

    card_token = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Opaque token representing the card at a payment provider. "
            "Do not store raw card credentials here."
        ),
    )

    provider_payment_method_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Provider-side reference identifying the stored card payment "
            "method."
        ),
    )

    provider_customer_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Provider-side customer reference associated with the card.",
    )

    is_tokenized = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the card is represented by a provider-issued token.",
    )

    is_virtual = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the card is a virtual card rather than a physical card.",
    )

    is_commercial = models.BooleanField(
        default=False,
        help_text="Whether the card is classified as a commercial or business card.",
    )

    is_contactless = models.BooleanField(
        default=False,
        help_text="Whether the card supports contactless transactions.",
    )

    is_network_tokenized = models.BooleanField(
        default=False,
        help_text="Whether a network token is used instead of the underlying PAN.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive card metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_card_payment_methods"
        verbose_name = "Card Payment Method"
        verbose_name_plural = "Card Payment Methods"
        ordering = ("-created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(last_four="")
                    | models.Q(last_four__regex=r"^[0-9]{4}$")
                ),
                name="fpmcpm_valid_last_four",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(first_six="")
                    | models.Q(first_six__regex=r"^[0-9]{6}$")
                ),
                name="fpmcpm_valid_first_six",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expiry_month__isnull=True)
                    | models.Q(
                        expiry_month__gte=1,
                        expiry_month__lte=12,
                    )
                ),
                name="fpmcpm_valid_expiry_month",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expiry_year__isnull=True)
                    | models.Q(
                        expiry_year__gte=2000,
                        expiry_year__lte=9999,
                    )
                ),
                name="fpmcpm_valid_expiry_year",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expiry_month__isnull=True)
                    & models.Q(expiry_year__isnull=True)
                )
                | (
                    models.Q(expiry_month__isnull=False)
                    & models.Q(expiry_year__isnull=False)
                ),
                name="fpmcpm_expiry_fields_paired",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    issuing_country_code=""
                )
                | models.Q(
                    issuing_country_code__regex=r"^[A-Z]{2}$"
                ),
                name="fpmcpm_valid_issuing_country",
            ),
        ]
        indexes = [
            models.Index(
                fields=["card_network", "card_type"],
                name="fpmcpm_network_type_idx",
            ),
            models.Index(
                fields=["issuing_country_code", "card_network"],
                name="fpmcpm_country_network_idx",
            ),
            models.Index(
                fields=["is_tokenized", "is_virtual"],
                name="fpmcpm_token_virtual_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "cardholder_name",
            "last_four",
            "first_six",
            "issuing_country_code",
            "issuing_country_name",
            "card_token",
            "provider_payment_method_reference",
            "provider_customer_reference",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.issuing_country_code = (
            self.issuing_country_code or ""
        ).upper()

        if self.last_four and (
            len(self.last_four) != 4 or not self.last_four.isdigit()
        ):
            errors["last_four"] = (
                "Enter exactly four numeric digits."
            )

        if self.first_six and (
            len(self.first_six) != 6 or not self.first_six.isdigit()
        ):
            errors["first_six"] = (
                "Enter exactly six numeric digits."
            )

        if self.expiry_month is not None and not (
            1 <= self.expiry_month <= 12
        ):
            errors["expiry_month"] = (
                "Expiration month must be between 1 and 12."
            )

        if self.expiry_year is not None and not (
            2000 <= self.expiry_year <= 9999
        ):
            errors["expiry_year"] = (
                "Expiration year must be a four-digit year."
            )

        if (self.expiry_month is None) != (self.expiry_year is None):
            errors["expiry_month"] = (
                "Expiration month and year must be supplied together."
            )
            errors["expiry_year"] = (
                "Expiration month and year must be supplied together."
            )

        if self.issuing_country_code and (
            len(self.issuing_country_code) != 2
            or not self.issuing_country_code.isalpha()
        ):
            errors["issuing_country_code"] = (
                "Enter a valid ISO 3166-1 alpha-2 country code."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Card payment method metadata must be a dictionary."
            )

        if self.is_tokenized and not self.card_token:
            errors["card_token"] = (
                "A token reference is required for a tokenized card."
            )

        if self.card_network_id and self.card_type:
            network = self.card_network
            supported_types = {
                self.CardType.CREDIT: network.supports_credit,
                self.CardType.DEBIT: network.supports_debit,
                self.CardType.PREPAID: network.supports_prepaid,
            }

            supported = supported_types.get(self.card_type)
            if supported is False:
                errors["card_type"] = (
                    "The selected card network does not support this "
                    "card type."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.cardholder_name = (
            self.cardholder_name or ""
        ).strip()
        self.last_four = (self.last_four or "").strip()
        self.first_six = (self.first_six or "").strip()
        self.issuing_country_code = (
            self.issuing_country_code or ""
        ).strip().upper()
        self.issuing_country_name = (
            self.issuing_country_name or ""
        ).strip()
        self.card_token = (self.card_token or "").strip()
        self.provider_payment_method_reference = (
            self.provider_payment_method_reference or ""
        ).strip()
        self.provider_customer_reference = (
            self.provider_customer_reference or ""
        ).strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        """
        Return whether the card has expired.

        A card remains valid through the final day of its stated expiration
        month.
        """
        if self.expiry_month is None or self.expiry_year is None:
            return False

        today = timezone.localdate()
        return (self.expiry_year, self.expiry_month) < (
            today.year,
            today.month,
        )

    @property
    def masked_number(self):
        """Return a safe display representation without exposing the PAN."""
        if not self.last_four:
            return ""

        return f"•••• •••• •••• {self.last_four}"

    @property
    def expiry_date(self):
        """Return the final date of the card's expiration month, if known."""
        if self.expiry_month is None or self.expiry_year is None:
            return None

        if self.expiry_month == 12:
            return date(self.expiry_year, 12, 31)

        return date(
            self.expiry_year,
            self.expiry_month + 1,
            1,
        ).replace(day=1) - timezone.timedelta(days=1)

    @property
    def is_expiry_known(self):
        """Return whether both expiration components are available."""
        return (
            self.expiry_month is not None
            and self.expiry_year is not None
        )

    def __str__(self):
        network_name = (
            self.card_network.display_name
            or self.card_network.name
        )
        if self.last_four:
            return f"{network_name} ending in {self.last_four}"

        return f"{network_name} card"