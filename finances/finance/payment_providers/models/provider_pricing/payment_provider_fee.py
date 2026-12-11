import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderFee(models.Model):
    """
    Defines a fee charged by a payment provider.

    A fee can be calculated as a fixed monetary amount or as a percentage
    of the transaction amount. More complex conditional and tiered pricing
    rules should be represented by the provider fee-rule model.
    """

    class FeeType(models.TextChoices):
        TRANSACTION = "TRANSACTION", _("Transaction Fee")
        PROCESSING = "PROCESSING", _("Processing Fee")
        SETTLEMENT = "SETTLEMENT", _("Settlement Fee")
        WITHDRAWAL = "WITHDRAWAL", _("Withdrawal Fee")
        REFUND = "REFUND", _("Refund Fee")
        CHARGEBACK = "CHARGEBACK", _("Chargeback Fee")
        REVERSAL = "REVERSAL", _("Reversal Fee")
        CURRENCY_CONVERSION = "CURRENCY_CONVERSION", _("Currency Conversion Fee")
        MONTHLY = "MONTHLY", _("Monthly Fee")
        SETUP = "SETUP", _("Setup Fee")
        OTHER = "OTHER", _("Other Fee")

    class CalculationType(models.TextChoices):
        FIXED = "FIXED", _("Fixed Amount")
        PERCENTAGE = "PERCENTAGE", _("Percentage")
        FIXED_AND_PERCENTAGE = "FIXED_AND_PERCENTAGE", _(
            "Fixed Amount and Percentage"
        )

    class ApplicationType(models.TextChoices):
        ALL = "ALL", _("All Transactions")
        DOMESTIC = "DOMESTIC", _("Domestic Transactions")
        INTERNATIONAL = "INTERNATIONAL", _("International Transactions")
        INCOMING = "INCOMING", _("Incoming Transactions")
        OUTGOING = "OUTGOING", _("Outgoing Transactions")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="fees",
        help_text=_("Payment provider that charges this fee."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying this provider fee."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the fee and when it applies."),
    )

    fee_type = models.CharField(
        max_length=30,
        choices=FeeType.choices,
        default=FeeType.TRANSACTION,
        db_index=True,
        help_text=_("Category of fee charged by the provider."),
    )

    calculation_type = models.CharField(
        max_length=30,
        choices=CalculationType.choices,
        default=CalculationType.FIXED,
        help_text=_("Method used to calculate the fee."),
    )

    application_type = models.CharField(
        max_length=20,
        choices=ApplicationType.choices,
        default=ApplicationType.ALL,
        db_index=True,
        help_text=_("Transaction category to which the fee applies."),
    )

    fixed_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        default=0,
        help_text=_(
            "Fixed monetary component of the fee, expressed in the fee currency."
        ),
    )

    percentage = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        default=0,
        help_text=_(
            "Percentage component of the fee, expressed as a percentage "
            "value. For example, 1.5 represents 1.5 percent."
        ),
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        db_index=True,
        help_text=_(
            "ISO 4217 currency code for the fixed fee component. "
            "Required when the calculation includes a fixed amount."
        ),
    )

    minimum_fee = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Optional minimum calculated fee in the specified currency."
        ),
    )

    maximum_fee = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Optional maximum calculated fee in the specified currency."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this fee is currently available for pricing."),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time from which this fee becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time after which this fee is no longer effective."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive provider fee configuration metadata."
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
        verbose_name = _("Payment Provider Fee")
        verbose_name_plural = _("Payment Provider Fees")
        ordering = (
            "provider",
            "fee_type",
            "name",
        )
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="ppf_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "fee_type"],
                name="ppf_provider_type_idx",
            ),
            models.Index(
                fields=["provider", "currency"],
                name="ppf_provider_currency_idx",
            ),
            models.Index(
                fields=["is_active", "effective_from", "effective_until"],
                name="ppf_active_effective_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(fixed_amount__gte=0),
                name="ppf_fixed_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(percentage__gte=0),
                name="ppf_percentage_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_fee__isnull=True)
                    | Q(minimum_fee__gte=0)
                ),
                name="ppf_minimum_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_fee__isnull=True)
                    | Q(maximum_fee__gte=0)
                ),
                name="ppf_maximum_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_fee__isnull=True)
                    | Q(maximum_fee__isnull=True)
                    | Q(maximum_fee__lte=F("maximum_fee"))
                ),
                name="ppf_minimum_lte_maximum",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gte=F("effective_from"))
                ),
                name="ppf_effective_dates_valid",
            ),
            models.UniqueConstraint(
                fields=["provider", "name"],
                name="ppf_provider_name_unique",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.name}"

    def clean(self):
        super().clean()

        errors = {}

        if self.fee_type and self.fee_type not in self.FeeType.values:
            errors["fee_type"] = _("Invalid payment provider fee type.")

        if (
            self.calculation_type
            and self.calculation_type not in self.CalculationType.values
        ):
            errors["calculation_type"] = _(
                "Invalid payment provider fee calculation type."
            )

        if (
            self.application_type
            and self.application_type not in self.ApplicationType.values
        ):
            errors["application_type"] = _(
                "Invalid payment provider fee application type."
            )

        if self.fixed_amount is not None and self.fixed_amount < 0:
            errors["fixed_amount"] = _("Fixed amount cannot be negative.")

        if self.percentage is not None and self.percentage < 0:
            errors["percentage"] = _("Percentage cannot be negative.")

        if self.percentage is not None and self.percentage > 100:
            errors["percentage"] = _(
                "Percentage cannot exceed 100."
            )

        if self.minimum_fee is not None and self.minimum_fee < 0:
            errors["minimum_fee"] = _("Minimum fee cannot be negative.")

        if self.maximum_fee is not None and self.maximum_fee < 0:
            errors["maximum_fee"] = _("Maximum fee cannot be negative.")

        if (
            self.minimum_fee is not None
            and self.maximum_fee is not None
            and self.minimum_fee > self.maximum_fee
        ):
            errors["maximum_fee"] = _(
                "Maximum fee cannot be less than minimum fee."
            )

        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until < self.effective_from
        ):
            errors["effective_until"] = _(
                "Effective end date cannot be earlier than effective start date."
            )

        if self.calculation_type == self.CalculationType.FIXED:
            if self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A fixed fee must have a fixed amount greater than zero."
                )

            if self.percentage != 0:
                errors["percentage"] = _(
                    "A fixed fee cannot have a percentage component."
                )

        elif self.calculation_type == self.CalculationType.PERCENTAGE:
            if self.percentage <= 0:
                errors["percentage"] = _(
                    "A percentage fee must have a percentage greater than zero."
                )

            if self.fixed_amount != 0:
                errors["fixed_amount"] = _(
                    "A percentage fee cannot have a fixed amount component."
                )

        elif self.calculation_type == self.CalculationType.FIXED_AND_PERCENTAGE:
            if self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A combined fee must have a fixed amount greater than zero."
                )

            if self.percentage <= 0:
                errors["percentage"] = _(
                    "A combined fee must have a percentage greater than zero."
                )

        if self.calculation_type in (
            self.CalculationType.FIXED,
            self.CalculationType.FIXED_AND_PERCENTAGE,
        ):
            if not self.currency:
                errors["currency"] = _(
                    "Currency is required when the fee includes a fixed amount."
                )
            else:
                self.currency = self.currency.strip().upper()

                if len(self.currency) != 3 or not self.currency.isalpha():
                    errors["currency"] = _(
                        "Currency must be a valid three-letter currency code."
                    )
        elif self.currency:
            self.currency = self.currency.strip().upper()

            if len(self.currency) != 3 or not self.currency.isalpha():
                errors["currency"] = _(
                    "Currency must be a valid three-letter currency code."
                )

        if self.name is not None:
            self.name = self.name.strip()

            if not self.name:
                errors["name"] = _("Fee name cannot be empty.")

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Payment provider fee metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)