import re
import uuid

from django.core.exceptions import ValidationError
from django.db import models


class USSDPaymentMethod(models.Model):
    """
    Stores supplementary information for a USSD-based payment method.

    The central PaymentMethod model remains the source of truth for payment
    method classification, provider association, ownership, verification,
    and lifecycle status.

    This model stores the publicly displayable USSD access code and
    non-sensitive information about the institution or network providing
    the USSD payment channel.

    USSD PINs, transaction PINs, OTPs, banking passwords, authentication
    credentials, session tokens, and other security secrets must never be
    stored by this model.

    Provider-issued transaction references and external identifiers belong
    in the payment method provider reference model. Transaction execution
    and payment confirmation belong in the payment transaction workflow.
    """

    class USSDProviderType(models.TextChoices):
        BANK = "BANK", "Bank"
        MOBILE_NETWORK = "MOBILE_NETWORK", "Mobile Network Operator"
        PAYMENT_PROVIDER = "PAYMENT_PROVIDER", "Payment Service Provider"
        FINANCIAL_INSTITUTION = (
            "FINANCIAL_INSTITUTION",
            "Financial Institution",
        )
        OTHER = "OTHER", "Other"

    class USSDChannelType(models.TextChoices):
        BANKING = "BANKING", "Banking"
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"
        BILL_PAYMENT = "BILL_PAYMENT", "Bill Payment"
        MERCHANT_PAYMENT = "MERCHANT_PAYMENT", "Merchant Payment"
        ACCOUNT_SERVICES = "ACCOUNT_SERVICES", "Account Services"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="ussd_details",
        help_text=(
            "Central payment method record extended by these USSD details."
        ),
    )

    provider_type = models.CharField(
        max_length=30,
        choices=USSDProviderType.choices,
        default=USSDProviderType.OTHER,
        db_index=True,
        help_text="Category of institution or network providing the USSD channel.",
    )

    provider_name = models.CharField(
        max_length=180,
        blank=True,
        help_text=(
            "Display name of the bank, mobile network, or payment provider "
            "offering the USSD channel."
        ),
    )

    channel_type = models.CharField(
        max_length=30,
        choices=USSDChannelType.choices,
        default=USSDChannelType.OTHER,
        db_index=True,
        help_text="Type of payment or financial service offered through USSD.",
    )

    channel_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Optional display name of the USSD payment channel.",
    )

    ussd_code = models.CharField(
        max_length=80,
        help_text=(
            "Public USSD access code, such as *737#. Never store a PIN, "
            "OTP, password, or other authentication secret here."
        ),
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text="Two-letter ISO 3166-1 alpha-2 country code.",
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        db_index=True,
        help_text=(
            "Three-letter ISO 4217 currency code supported by this channel."
        ),
    )

    instructions = models.TextField(
        blank=True,
        help_text=(
            "Customer-facing instructions for accessing the USSD channel. "
            "Do not include PINs, OTPs, passwords, or authentication secrets."
        ),
    )

    is_available = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "Indicates whether this USSD channel is currently available "
            "for customer use."
        ),
    )

    requires_mobile_number = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether the customer must use or provide a mobile "
            "phone number to access the USSD channel."
        ),
    )

    supports_smartphone = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether the USSD channel can be accessed from "
            "smartphones."
        ),
    )

    supports_feature_phone = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether the USSD channel can be accessed from "
            "feature phones."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive USSD channel metadata. Never store "
            "PINs, OTPs, passwords, authentication credentials, session "
            "tokens, or other security secrets."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_ussd_payment_methods"
        verbose_name = "USSD Payment Method"
        verbose_name_plural = "USSD Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider_type", "channel_type"],
                name="fup_provider_channel_idx",
            ),
            models.Index(
                fields=["country_code", "currency"],
                name="fup_country_currency_idx",
            ),
            models.Index(
                fields=["is_available", "provider_type"],
                name="fup_available_provider_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    provider_type__in=[
                        choice
                        for choice, _label in USSDProviderType.choices
                    ]
                ),
                name="fup_valid_provider_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    channel_type__in=[
                        choice
                        for choice, _label in USSDChannelType.choices
                    ]
                ),
                name="fup_valid_channel_type",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.provider_name:
            self.provider_name = self.provider_name.strip()

        if self.channel_name:
            self.channel_name = self.channel_name.strip()

        if self.ussd_code:
            self.ussd_code = self.ussd_code.strip()

            if not re.fullmatch(
                r"\*[0-9*#]{1,77}#",
                self.ussd_code,
            ):
                errors["ussd_code"] = (
                    "USSD code must begin with * and end with #, "
                    "and contain only digits, * or # between them."
                )

        if self.country_code:
            self.country_code = self.country_code.strip().upper()

            if not re.fullmatch(r"[A-Z]{2}", self.country_code):
                errors["country_code"] = (
                    "Country code must be a two-letter ISO country code."
                )

        if self.currency:
            self.currency = self.currency.strip().upper()

            if not re.fullmatch(r"[A-Z]{3}", self.currency):
                errors["currency"] = (
                    "Currency must be a three-letter ISO currency code."
                )

        if self.instructions:
            self.instructions = self.instructions.strip()

        if self.provider_type == self.USSDProviderType.OTHER:
            if not self.provider_name:
                errors["provider_name"] = (
                    "Provide a provider name when provider type is OTHER."
                )

        if self.channel_type == self.USSDChannelType.OTHER:
            if not self.channel_name:
                errors["channel_name"] = (
                    "Provide a channel name when channel type is OTHER."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def provider_display_name(self):
        """Return the configured provider name or provider type label."""
        if self.provider_name:
            return self.provider_name

        return self.get_provider_type_display()

    @property
    def channel_display_name(self):
        """Return the configured channel name or channel type label."""
        if self.channel_name:
            return self.channel_name

        return self.get_channel_type_display()

    @property
    def has_instructions(self):
        """Indicate whether customer-facing access instructions exist."""
        return bool(self.instructions)

    @property
    def supports_mobile_devices(self):
        """Indicate whether at least one supported phone category is enabled."""
        return (
            self.supports_smartphone
            or self.supports_feature_phone
        )

    def __str__(self):
        return (
            f"{self.provider_display_name} USSD payment "
            f"({self.ussd_code}) for payment method "
            f"{self.payment_method_id}"
        )