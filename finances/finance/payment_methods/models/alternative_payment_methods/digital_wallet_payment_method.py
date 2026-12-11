import uuid

from django.core.exceptions import ValidationError
from django.db import models


class DigitalWalletPaymentMethod(models.Model):
    """
    Stores supplementary information about a digital wallet payment method.

    The central PaymentMethod model remains the source of truth for payment
    method classification, provider association, ownership, verification,
    and lifecycle status.

    This model identifies the digital wallet service and stores only
    non-sensitive descriptive information about the wallet account.

    Wallet access tokens, provider credentials, authentication secrets,
    passwords, PINs, raw account credentials, and other sensitive payment
    data must not be stored here. Provider-issued tokens and external
    references belong in the payment method provider reference model.
    """

    class WalletProvider(models.TextChoices):
        APPLE_PAY = "APPLE_PAY", "Apple Pay"
        GOOGLE_PAY = "GOOGLE_PAY", "Google Pay"
        SAMSUNG_PAY = "SAMSUNG_PAY", "Samsung Pay"
        PAYPAL = "PAYPAL", "PayPal"
        AMAZON_PAY = "AMAZON_PAY", "Amazon Pay"
        PAYONEER = "PAYONEER", "Payoneer"
        OTHER = "OTHER", "Other"

    class WalletType(models.TextChoices):
        MOBILE_WALLET = "MOBILE_WALLET", "Mobile Wallet"
        ONLINE_WALLET = "ONLINE_WALLET", "Online Wallet"
        DEVICE_WALLET = "DEVICE_WALLET", "Device Wallet"
        MERCHANT_WALLET = "MERCHANT_WALLET", "Merchant Wallet"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="digital_wallet_details",
        help_text=(
            "Central payment method record extended by these "
            "digital wallet details."
        ),
    )

    wallet_provider = models.CharField(
        max_length=30,
        choices=WalletProvider.choices,
        default=WalletProvider.OTHER,
        db_index=True,
        help_text="Digital wallet service associated with this payment method.",
    )

    wallet_provider_name = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Display name of the wallet provider when the provider is "
            "not represented by a predefined wallet provider choice."
        ),
    )

    wallet_type = models.CharField(
        max_length=30,
        choices=WalletType.choices,
        default=WalletType.OTHER,
        db_index=True,
        help_text="Category of digital wallet.",
    )

    wallet_display_name = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Optional customer-facing name for this digital wallet."
        ),
    )

    masked_wallet_identifier = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Masked wallet account identifier for display purposes. "
            "Never store a raw account credential or authentication secret."
        ),
    )

    is_tokenized = models.BooleanField(
        default=False,
        help_text=(
            "Indicates whether the wallet payment method uses "
            "provider-managed tokenization."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive digital wallet metadata. "
            "Do not store credentials, provider secrets, tokens, PINs, "
            "passwords, or authentication data."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_digital_wallet_payment_methods"
        verbose_name = "Digital Wallet Payment Method"
        verbose_name_plural = "Digital Wallet Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["wallet_provider", "wallet_type"],
                name="fdw_provider_type_idx",
            ),
            models.Index(
                fields=["is_tokenized", "wallet_provider"],
                name="fdw_token_provider_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(wallet_provider__in=[
                        choice
                        for choice, _label in WalletProvider.choices
                    ])
                ),
                name="fdw_valid_wallet_provider",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(wallet_type__in=[
                        choice
                        for choice, _label in WalletType.choices
                    ])
                ),
                name="fdw_valid_wallet_type",
            ),
        ]

    def clean(self):
        super().clean()

        if self.wallet_provider == self.WalletProvider.OTHER:
            if not self.wallet_provider_name.strip():
                raise ValidationError(
                    {
                        "wallet_provider_name": (
                            "Provide a wallet provider name when "
                            "the provider is OTHER."
                        )
                    }
                )
        elif self.wallet_provider_name:
            self.wallet_provider_name = self.wallet_provider_name.strip()

        if self.wallet_display_name:
            self.wallet_display_name = self.wallet_display_name.strip()

        if self.masked_wallet_identifier:
            self.masked_wallet_identifier = (
                self.masked_wallet_identifier.strip()
            )

        if self.wallet_provider_name and len(self.wallet_provider_name) > 120:
            raise ValidationError(
                {
                    "wallet_provider_name": (
                        "Wallet provider name cannot exceed 120 characters."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def provider_display_name(self):
        """
        Return the configured provider name or its predefined label.
        """
        if self.wallet_provider == self.WalletProvider.OTHER:
            return self.wallet_provider_name

        return self.get_wallet_provider_display()

    @property
    def has_masked_identifier(self):
        """
        Indicate whether a masked wallet identifier is available.
        """
        return bool(self.masked_wallet_identifier)

    def __str__(self):
        provider_name = self.provider_display_name or self.wallet_provider

        return (
            f"{provider_name} digital wallet "
            f"for payment method {self.payment_method_id}"
        )