import hashlib
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class BankAccountDetails(models.Model):
    """
    Stores the account-specific information for a bank account payment method.

    The encrypted account number is stored as binary data. Encryption and
    decryption must be performed by the application's approved encryption
    service before data is written to or read from this model. Encryption
    keys must never be stored in this model or in its metadata.

    This model deliberately does not store plaintext account numbers,
    account passwords, PINs, online banking credentials, or authentication
    secrets. Verification state and ownership evidence belong in the
    dedicated bank account verification models.
    """

    class AccountType(models.TextChoices):
        CURRENT = "CURRENT", "Current"
        SAVINGS = "SAVINGS", "Savings"
        DOMICILIARY = "DOMICILIARY", "Domiciliary"
        CORPORATE = "CORPORATE", "Corporate"
        BUSINESS = "BUSINESS", "Business"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bank_account_payment_method = models.OneToOneField(
        "bank_account_methods.BankAccountPaymentMethod",
        on_delete=models.CASCADE,
        related_name="account_details",
        help_text=(
            "Bank account payment method to which these account details belong."
        ),
    )

    account_holder_name = models.CharField(
        max_length=200,
        help_text="Name of the individual or organization that owns the account.",
    )

    account_number_encrypted = models.BinaryField(
        editable=False,
        help_text=(
            "Encrypted account number bytes produced by the application's "
            "approved encryption service. Plaintext account numbers must "
            "never be stored in this field."
        ),
    )

    account_number_fingerprint = models.CharField(
        max_length=64,
        db_index=True,
        editable=False,
        help_text=(
            "HMAC-SHA256 fingerprint of the normalized account number, "
            "generated with a separately managed secret key. Do not use an "
            "ordinary unsalted hash for account-number fingerprints."
        ),
    )

    account_number_last4 = models.CharField(
        max_length=4,
        editable=False,
        help_text="Last four digits of the account number for safe display.",
    )

    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.CURRENT,
        db_index=True,
    )

    currency_code = models.CharField(
        max_length=3,
        help_text="ISO 4217 currency code associated with the bank account.",
    )

    branch_name = models.CharField(
        max_length=150,
        blank=True,
    )

    branch_code = models.CharField(
        max_length=50,
        blank=True,
    )

    account_holder_address = models.TextField(
        blank=True,
        help_text="Optional address registered to the bank account.",
    )

    is_business_account = models.BooleanField(
        default=False,
        db_index=True,
    )

    business_name = models.CharField(
        max_length=200,
        blank=True,
        help_text="Registered business name when the account is a business account.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive account information. Never store "
            "plaintext account numbers, encryption keys, PINs, passwords, "
            "or banking credentials here."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_bank_account_details"
        verbose_name = "Bank Account Details"
        verbose_name_plural = "Bank Account Details"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["account_type", "currency_code"],
                name="bad_type_currency_idx",
            ),
            models.Index(
                fields=["account_number_fingerprint"],
                name="bad_account_fingerprint_idx",
            ),
            models.Index(
                fields=["is_business_account", "created_at"],
                name="bad_business_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(account_number_last4__regex=r"^[0-9]{4}$"),
                name="bad_account_last4_numeric",
            ),
            models.CheckConstraint(
                condition=Q(currency_code__regex=r"^[A-Z]{3}$"),
                name="bad_currency_code_format",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_business_account=True)
                    | Q(business_name="")
                ),
                name="bad_business_name_consistent",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        self.account_holder_name = (
            self.account_holder_name or ""
        ).strip()

        self.currency_code = (
            self.currency_code or ""
        ).strip().upper()

        self.account_number_last4 = (
            self.account_number_last4 or ""
        ).strip()

        self.branch_name = (self.branch_name or "").strip()
        self.branch_code = (self.branch_code or "").strip()
        self.business_name = (self.business_name or "").strip()

        if not self.account_holder_name:
            errors["account_holder_name"] = (
                "Account holder name is required."
            )

        if not self.account_number_encrypted:
            errors["account_number_encrypted"] = (
                "An encrypted account number is required."
            )
        elif not isinstance(
            self.account_number_encrypted,
            (bytes, bytearray, memoryview),
        ):
            errors["account_number_encrypted"] = (
                "Account number must be supplied as encrypted binary data."
            )

        if not self.account_number_fingerprint:
            errors["account_number_fingerprint"] = (
                "An account number fingerprint is required."
            )
        elif len(self.account_number_fingerprint) != 64:
            errors["account_number_fingerprint"] = (
                "Account number fingerprint must be a 64-character "
                "hexadecimal HMAC-SHA256 value."
            )
        elif any(
            character not in "0123456789abcdefABCDEF"
            for character in self.account_number_fingerprint
        ):
            errors["account_number_fingerprint"] = (
                "Account number fingerprint must contain hexadecimal characters."
            )

        if (
            len(self.account_number_last4) != 4
            or not self.account_number_last4.isdigit()
        ):
            errors["account_number_last4"] = (
                "Enter exactly four numeric digits for the account number suffix."
            )

        if (
            len(self.currency_code) != 3
            or not self.currency_code.isalpha()
            or not self.currency_code.isupper()
        ):
            errors["currency_code"] = (
                "Enter a valid three-letter uppercase ISO 4217 currency code."
            )

        if self.is_business_account and not self.business_name:
            errors["business_name"] = (
                "Business name is required for a business account."
            )

        if not self.is_business_account and self.business_name:
            errors["business_name"] = (
                "Business name must only be supplied for a business account."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Account details metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.account_holder_name = (
            self.account_holder_name or ""
        ).strip()

        self.currency_code = (
            self.currency_code or ""
        ).strip().upper()

        self.account_number_last4 = (
            self.account_number_last4 or ""
        ).strip()

        self.account_number_fingerprint = (
            self.account_number_fingerprint or ""
        ).strip().lower()

        self.branch_name = (self.branch_name or "").strip()
        self.branch_code = (self.branch_code or "").strip()
        self.business_name = (self.business_name or "").strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def bank(self):
        """Return the financial institution associated with this account."""
        return self.bank_account_payment_method.bank

    @property
    def payment_method(self):
        """Return the canonical payment method associated with this account."""
        return self.bank_account_payment_method.payment_method

    @property
    def masked_account_number(self):
        """Return a safe display representation of the account number."""
        return f"••••{self.account_number_last4}"

    @property
    def is_available(self):
        """
        Indicate whether the associated bank account payment method is available.
        """
        return self.bank_account_payment_method.is_available

    def __str__(self):
        return (
            f"{self.account_holder_name} - "
            f"{self.masked_account_number}"
        )