import re
import uuid

from django.core.exceptions import ValidationError
from django.db import models


class DirectDebitPaymentMethod(models.Model):
    """
    Stores supplementary information about a direct debit payment method.

    The central PaymentMethod model remains the source of truth for payment
    method classification, provider association, ownership, verification,
    and lifecycle status.

    This model stores descriptive information about the direct debit
    instrument and its banking network. It must not store raw bank account
    numbers, routing credentials, online banking passwords, PINs, security
    codes, or other authentication secrets.

    Mandate creation, authorization, usage, and revocation are managed by
    the payment mandate models. Provider-issued identifiers and external
    references belong in the payment method provider reference model.
    """

    class DebitScheme(models.TextChoices):
        SEPA_CORE = "SEPA_CORE", "SEPA Core Direct Debit"
        SEPA_B2B = "SEPA_B2B", "SEPA Business-to-Business Direct Debit"
        ACH = "ACH", "Automated Clearing House"
        BACS = "BACS", "Bacs Direct Debit"
        BECS = "BECS", "Bulk Electronic Clearing System"
        PAD = "PAD", "Pre-Authorized Debit"
        OTHER = "OTHER", "Other"

    class AccountType(models.TextChoices):
        CHECKING = "CHECKING", "Checking"
        SAVINGS = "SAVINGS", "Savings"
        CURRENT = "CURRENT", "Current"
        BUSINESS = "BUSINESS", "Business"
        OTHER = "OTHER", "Other"

    class AccountHolderType(models.TextChoices):
        INDIVIDUAL = "INDIVIDUAL", "Individual"
        BUSINESS = "BUSINESS", "Business"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="direct_debit_details",
        help_text=(
            "Central payment method record extended by these "
            "direct debit details."
        ),
    )

    debit_scheme = models.CharField(
        max_length=30,
        choices=DebitScheme.choices,
        default=DebitScheme.OTHER,
        db_index=True,
        help_text="Direct debit network or clearing scheme.",
    )

    debit_scheme_name = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Display name of the direct debit scheme when it is not "
            "represented by a predefined scheme choice."
        ),
    )

    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.OTHER,
        db_index=True,
        help_text="Type of bank account used for direct debit collection.",
    )

    account_holder_type = models.CharField(
        max_length=20,
        choices=AccountHolderType.choices,
        default=AccountHolderType.INDIVIDUAL,
        db_index=True,
        help_text="Whether the bank account belongs to an individual or business.",
    )

    account_holder_name = models.CharField(
        max_length=180,
        help_text="Name of the bank account holder.",
    )

    bank_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Display name of the bank holding the account.",
    )

    bank_country = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text="Two-letter ISO 3166-1 alpha-2 country code of the bank.",
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        db_index=True,
        help_text="Three-letter ISO 4217 currency code for direct debit collection.",
    )

    masked_account_identifier = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Masked bank account identifier for display purposes. "
            "Never store a raw account number or banking credential."
        ),
    )

    branch_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Optional display name of the bank branch.",
    )

    is_recurring_allowed = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether the direct debit arrangement supports "
            "recurring collections."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive direct debit metadata. Do not store "
            "raw account numbers, routing credentials, passwords, PINs, "
            "security codes, or authentication data."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_direct_debit_payment_methods"
        verbose_name = "Direct Debit Payment Method"
        verbose_name_plural = "Direct Debit Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["debit_scheme", "account_type"],
                name="fdd_scheme_account_idx",
            ),
            models.Index(
                fields=["bank_country", "currency"],
                name="fdd_country_currency_idx",
            ),
            models.Index(
                fields=["account_holder_type", "is_recurring_allowed"],
                name="fdd_holder_recurring_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    debit_scheme__in=[
                        choice
                        for choice, _label in DebitScheme.choices
                    ]
                ),
                name="fdd_valid_debit_scheme",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    account_type__in=[
                        choice
                        for choice, _label in AccountType.choices
                    ]
                ),
                name="fdd_valid_account_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    account_holder_type__in=[
                        choice
                        for choice, _label in AccountHolderType.choices
                    ]
                ),
                name="fdd_valid_holder_type",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.debit_scheme == self.DebitScheme.OTHER:
            if not self.debit_scheme_name or not self.debit_scheme_name.strip():
                errors["debit_scheme_name"] = (
                    "Provide a direct debit scheme name when the scheme is OTHER."
                )
        elif self.debit_scheme_name:
            self.debit_scheme_name = self.debit_scheme_name.strip()

        if self.account_holder_name:
            self.account_holder_name = self.account_holder_name.strip()

            if not self.account_holder_name:
                errors["account_holder_name"] = (
                    "Account holder name cannot contain only whitespace."
                )

        if self.bank_name:
            self.bank_name = self.bank_name.strip()

        if self.branch_name:
            self.branch_name = self.branch_name.strip()

        if self.masked_account_identifier:
            self.masked_account_identifier = (
                self.masked_account_identifier.strip()
            )

        if self.bank_country:
            self.bank_country = self.bank_country.strip().upper()

            if not re.fullmatch(r"[A-Z]{2}", self.bank_country):
                errors["bank_country"] = (
                    "Bank country must be a two-letter ISO country code."
                )

        if self.currency:
            self.currency = self.currency.strip().upper()

            if not re.fullmatch(r"[A-Z]{3}", self.currency):
                errors["currency"] = (
                    "Currency must be a three-letter ISO currency code."
                )

        if self.debit_scheme_name:
            self.debit_scheme_name = self.debit_scheme_name.strip()

            if len(self.debit_scheme_name) > 120:
                errors["debit_scheme_name"] = (
                    "Direct debit scheme name cannot exceed 120 characters."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def scheme_display_name(self):
        """
        Return the configured scheme name or its predefined display label.
        """
        if self.debit_scheme == self.DebitScheme.OTHER:
            return self.debit_scheme_name

        return self.get_debit_scheme_display()

    @property
    def has_masked_account_identifier(self):
        """Indicate whether a masked bank account identifier is available."""
        return bool(self.masked_account_identifier)

    @property
    def is_business_account(self):
        """Indicate whether the account holder is classified as a business."""
        return self.account_holder_type == self.AccountHolderType.BUSINESS

    def __str__(self):
        scheme_name = self.scheme_display_name or self.debit_scheme

        return (
            f"{scheme_name} direct debit "
            f"for payment method {self.payment_method_id}"
        )