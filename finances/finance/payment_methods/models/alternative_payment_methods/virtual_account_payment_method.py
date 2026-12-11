import re
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class VirtualAccountPaymentMethod(models.Model):
    """
    Stores supplementary information for a virtual bank account payment method.

    The central PaymentMethod model remains the source of truth for ownership,
    provider association, classification, verification, and lifecycle status.

    This model stores virtual account details used to identify and display a
    bank account allocated to a customer for receiving payments.

    Account numbers and provider references are financial identifiers and
    should only be exposed through appropriately authorized application
    workflows. Banking passwords, PINs, OTPs, authentication credentials,
    session tokens, and other security secrets must never be stored here.
    """

    class AccountType(models.TextChoices):
        STATIC = "STATIC", "Static"
        DYNAMIC = "DYNAMIC", "Dynamic"
        RESERVED = "RESERVED", "Reserved"
        OTHER = "OTHER", "Other"

    class AccountStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        EXPIRED = "EXPIRED", "Expired"
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="virtual_account_details",
        help_text=(
            "Central payment method record extended by these virtual "
            "account details."
        ),
    )

    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.STATIC,
        db_index=True,
        help_text="Allocation type of the virtual bank account.",
    )

    account_number = models.CharField(
        max_length=34,
        db_index=True,
        help_text=(
            "Virtual bank account number allocated to the customer. "
            "Do not store card numbers, PINs, or authentication secrets."
        ),
    )

    account_name = models.CharField(
        max_length=180,
        help_text="Account holder or beneficiary name displayed for payments.",
    )

    bank_name = models.CharField(
        max_length=180,
        help_text="Name of the bank or financial institution holding the account.",
    )

    bank_code = models.CharField(
        max_length=32,
        blank=True,
        db_index=True,
        help_text="Bank or financial institution code, where applicable.",
    )

    provider_reference = models.CharField(
        max_length=180,
        blank=True,
        db_index=True,
        help_text=(
            "Non-secret reference assigned by the virtual account provider. "
            "Do not store authentication tokens or credentials."
        ),
    )

    provider_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Name of the provider that allocated the virtual account.",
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
        help_text="Three-letter ISO 4217 currency code supported by the account.",
    )

    status = models.CharField(
        max_length=20,
        choices=AccountStatus.choices,
        default=AccountStatus.PENDING,
        db_index=True,
        help_text="Operational status of this virtual account allocation.",
    )

    is_available = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "Indicates whether this virtual account is currently available "
            "for customer payment instructions."
        ),
    )

    is_reusable = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether the virtual account can be reused for "
            "subsequent payment instructions."
        ),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Expiration date and time for temporary virtual accounts. "
            "Leave empty when the account does not expire."
        ),
    )

    instructions = models.TextField(
        blank=True,
        help_text=(
            "Customer-facing instructions for making payments into this "
            "virtual account. Do not include PINs, OTPs, passwords, or "
            "authentication secrets."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive virtual account metadata. Never store "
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
        db_table = "finance_virtual_account_payment_methods"
        verbose_name = "Virtual Account Payment Method"
        verbose_name_plural = "Virtual Account Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["account_type", "status"],
                name="fvap_type_status_idx",
            ),
            models.Index(
                fields=["country_code", "currency"],
                name="fvap_country_currency_idx",
            ),
            models.Index(
                fields=["is_available", "status"],
                name="fvap_available_status_idx",
            ),
            models.Index(
                fields=["bank_code", "account_number"],
                name="fvap_bank_account_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    account_type__in=[
                        choice
                        for choice, _label in AccountType.choices
                    ]
                ),
                name="fvap_valid_account_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        choice
                        for choice, _label in AccountStatus.choices
                    ]
                ),
                name="fvap_valid_account_status",
            ),
            models.UniqueConstraint(
                fields=["bank_code", "account_number"],
                condition=~models.Q(bank_code=""),
                name="fvap_unique_bank_account",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.account_number:
            self.account_number = re.sub(
                r"\s+",
                "",
                self.account_number.strip(),
            )

            if not re.fullmatch(r"[A-Za-z0-9-]{4,34}", self.account_number):
                errors["account_number"] = (
                    "Account number must contain between 4 and 34 "
                    "alphanumeric characters or hyphens."
                )

        if self.account_name:
            self.account_name = self.account_name.strip()

            if not self.account_name:
                errors["account_name"] = "Account name cannot be blank."

        if self.bank_name:
            self.bank_name = self.bank_name.strip()

            if not self.bank_name:
                errors["bank_name"] = "Bank name cannot be blank."

        if self.bank_code:
            self.bank_code = self.bank_code.strip()

        if self.provider_reference:
            self.provider_reference = self.provider_reference.strip()

        if self.provider_name:
            self.provider_name = self.provider_name.strip()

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

        if self.expires_at and self.expires_at <= timezone.now():
            if self.status not in {
                self.AccountStatus.EXPIRED,
                self.AccountStatus.CLOSED,
            }:
                errors["expires_at"] = (
                    "An account expiration date must be in the future "
                    "unless the account is expired or closed."
                )

        if self.status == self.AccountStatus.ACTIVE:
            if not self.is_available:
                errors["is_available"] = (
                    "An active virtual account must be available."
                )

            if self.expires_at and self.expires_at <= timezone.now():
                errors["status"] = (
                    "An expired virtual account cannot have active status."
                )

        if self.status in {
            self.AccountStatus.INACTIVE,
            self.AccountStatus.EXPIRED,
            self.AccountStatus.CLOSED,
        } and self.is_available:
            errors["is_available"] = (
                "An inactive, expired, or closed virtual account "
                "cannot be available."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a dictionary."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def masked_account_number(self):
        """
        Return a masked account number suitable for ordinary display.

        Only the last four characters are exposed. Callers must still apply
        the application's authorization rules before exposing account data.
        """
        account_number = self.account_number or ""

        if len(account_number) <= 4:
            return "*" * len(account_number)

        return f"{'*' * (len(account_number) - 4)}{account_number[-4:]}"

    @property
    def is_expired(self):
        """Indicate whether the account has expired by status or date."""
        if self.status == self.AccountStatus.EXPIRED:
            return True

        return bool(
            self.expires_at
            and self.expires_at <= timezone.now()
        )

    @property
    def has_instructions(self):
        """Indicate whether customer-facing payment instructions exist."""
        return bool(self.instructions)

    @property
    def is_usable(self):
        """
        Indicate whether the account is currently usable for payment.

        This property does not confirm that the associated central payment
        method is active, verified, or otherwise eligible for use.
        """
        return (
            self.is_available
            and self.status == self.AccountStatus.ACTIVE
            and not self.is_expired
        )

    def __str__(self):
        return (
            f"{self.bank_name} virtual account "
            f"({self.masked_account_number}) for payment method "
            f"{self.payment_method_id}"
        )