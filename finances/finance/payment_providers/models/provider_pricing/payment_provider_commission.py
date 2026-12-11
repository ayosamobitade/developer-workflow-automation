import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderCommission(models.Model):
    """
    Defines a commission associated with a payment provider.

    Commissions represent amounts earned, charged, or shared by a payment
    provider according to transaction characteristics and commission
    agreements. A commission can be calculated as a fixed amount, a
    percentage of a transaction, or a combination of both.
    """

    class CommissionType(models.TextChoices):
        TRANSACTION = "TRANSACTION", _("Transaction Commission")
        REFERRAL = "REFERRAL", _("Referral Commission")
        PARTNER = "PARTNER", _("Partner Commission")
        AFFILIATE = "AFFILIATE", _("Affiliate Commission")
        SETTLEMENT = "SETTLEMENT", _("Settlement Commission")
        PROCESSING = "PROCESSING", _("Processing Commission")
        OTHER = "OTHER", _("Other Commission")

    class CalculationType(models.TextChoices):
        FIXED = "FIXED", _("Fixed Amount")
        PERCENTAGE = "PERCENTAGE", _("Percentage")
        FIXED_AND_PERCENTAGE = (
            "FIXED_AND_PERCENTAGE",
            _("Fixed Amount and Percentage"),
        )

    class ApplicationType(models.TextChoices):
        ALL = "ALL", _("All Transactions")
        DOMESTIC = "DOMESTIC", _("Domestic Transactions")
        INTERNATIONAL = "INTERNATIONAL", _("International Transactions")
        INCOMING = "INCOMING", _("Incoming Transactions")
        OUTGOING = "OUTGOING", _("Outgoing Transactions")

    class Direction(models.TextChoices):
        EARNED = "EARNED", _("Commission Earned")
        CHARGED = "CHARGED", _("Commission Charged")
        SHARED = "SHARED", _("Commission Shared")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="commissions",
        help_text=_("Payment provider associated with this commission."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying this commission."),
    )

    code = models.SlugField(
        max_length=100,
        help_text=_("Unique code identifying this commission for the provider."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the commission and its purpose."),
    )

    commission_type = models.CharField(
        max_length=30,
        choices=CommissionType.choices,
        default=CommissionType.TRANSACTION,
        db_index=True,
        help_text=_("Category of commission represented by this record."),
    )

    direction = models.CharField(
        max_length=10,
        choices=Direction.choices,
        default=Direction.EARNED,
        db_index=True,
        help_text=_("Whether the commission is earned, charged, or shared."),
    )

    calculation_type = models.CharField(
        max_length=30,
        choices=CalculationType.choices,
        default=CalculationType.FIXED,
        help_text=_("Method used to calculate the commission."),
    )

    application_type = models.CharField(
        max_length=20,
        choices=ApplicationType.choices,
        default=ApplicationType.ALL,
        db_index=True,
        help_text=_("Transaction category to which the commission applies."),
    )

    fixed_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        default=0,
        help_text=_(
            "Fixed monetary component of the commission, expressed in "
            "the commission currency."
        ),
    )

    percentage = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        default=0,
        help_text=_(
            "Percentage component of the commission. For example, "
            "1.5 represents 1.5 percent."
        ),
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        db_index=True,
        help_text=_(
            "ISO 4217 currency code for the fixed commission component. "
            "Required when the calculation includes a fixed amount."
        ),
    )

    minimum_commission = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("Optional minimum calculated commission amount."),
    )

    maximum_commission = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("Optional maximum calculated commission amount."),
    )

    minimum_transaction_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Minimum transaction amount for which this commission applies."
        ),
    )

    maximum_transaction_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Maximum transaction amount for which this commission applies."
        ),
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text=_("Optional ISO 3166-1 alpha-2 country restriction."),
    )

    payment_method_code = models.CharField(
        max_length=50,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional payment method identifier required for this commission."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this commission is available for application."),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time from which this commission becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time after which this commission is no longer effective."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive commission configuration metadata."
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
        verbose_name = _("Payment Provider Commission")
        verbose_name_plural = _("Payment Provider Commissions")
        ordering = (
            "provider",
            "commission_type",
            "name",
        )
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="ppc_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "commission_type"],
                name="ppc_provider_type_idx",
            ),
            models.Index(
                fields=["provider", "currency"],
                name="ppc_provider_currency_idx",
            ),
            models.Index(
                fields=["is_active", "effective_from", "effective_until"],
                name="ppc_active_effective_idx",
            ),
            models.Index(
                fields=["country_code", "payment_method_code"],
                name="ppc_country_method_idx",
            ),
            models.Index(
                fields=["provider", "application_type"],
                name="ppc_provider_application_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "code"],
                name="ppc_provider_code_unique",
            ),
            models.CheckConstraint(
                condition=Q(fixed_amount__gte=0),
                name="ppc_fixed_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(percentage__gte=0),
                name="ppc_percentage_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(percentage__lte=100),
                name="ppc_percentage_lte_100",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_commission__isnull=True)
                    | Q(minimum_commission__gte=0)
                ),
                name="ppc_minimum_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_commission__isnull=True)
                    | Q(maximum_commission__gte=0)
                ),
                name="ppc_maximum_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_commission__isnull=True)
                    | Q(maximum_commission__isnull=True)
                    | Q(minimum_commission__lte=F("maximum_commission"))
                ),
                name="ppc_minimum_lte_maximum",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(minimum_transaction_amount__gte=0)
                ),
                name="ppc_min_tx_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__gte=0)
                ),
                name="ppc_max_tx_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__isnull=True)
                    | Q(
                        minimum_transaction_amount__lte=F(
                            "maximum_transaction_amount"
                        )
                    )
                ),
                name="ppc_tx_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gte=F("effective_from"))
                ),
                name="ppc_effective_dates_valid",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.name}"

    def clean(self):
        super().clean()

        errors = {}

        if self.name is not None:
            self.name = self.name.strip()
            if not self.name:
                errors["name"] = _("Commission name cannot be empty.")

        if self.code is not None:
            self.code = self.code.strip().lower()
            if not self.code:
                errors["code"] = _("Commission code cannot be empty.")

        if (
            self.commission_type
            and self.commission_type not in self.CommissionType.values
        ):
            errors["commission_type"] = _(
                "Invalid payment provider commission type."
            )

        if self.direction and self.direction not in self.Direction.values:
            errors["direction"] = _(
                "Invalid payment provider commission direction."
            )

        if (
            self.calculation_type
            and self.calculation_type not in self.CalculationType.values
        ):
            errors["calculation_type"] = _(
                "Invalid payment provider commission calculation type."
            )

        if (
            self.application_type
            and self.application_type not in self.ApplicationType.values
        ):
            errors["application_type"] = _(
                "Invalid payment provider commission application type."
            )

        if self.fixed_amount is not None and self.fixed_amount < 0:
            errors["fixed_amount"] = _(
                "Fixed commission amount cannot be negative."
            )

        if self.percentage is not None:
            if self.percentage < 0:
                errors["percentage"] = _(
                    "Commission percentage cannot be negative."
                )
            elif self.percentage > 100:
                errors["percentage"] = _(
                    "Commission percentage cannot exceed 100."
                )

        if (
            self.minimum_commission is not None
            and self.minimum_commission < 0
        ):
            errors["minimum_commission"] = _(
                "Minimum commission cannot be negative."
            )

        if (
            self.maximum_commission is not None
            and self.maximum_commission < 0
        ):
            errors["maximum_commission"] = _(
                "Maximum commission cannot be negative."
            )

        if (
            self.minimum_commission is not None
            and self.maximum_commission is not None
            and self.minimum_commission > self.maximum_commission
        ):
            errors["maximum_commission"] = _(
                "Maximum commission cannot be less than minimum commission."
            )

        if (
            self.minimum_transaction_amount is not None
            and self.minimum_transaction_amount < 0
        ):
            errors["minimum_transaction_amount"] = _(
                "Minimum transaction amount cannot be negative."
            )

        if (
            self.maximum_transaction_amount is not None
            and self.maximum_transaction_amount < 0
        ):
            errors["maximum_transaction_amount"] = _(
                "Maximum transaction amount cannot be negative."
            )

        if (
            self.minimum_transaction_amount is not None
            and self.maximum_transaction_amount is not None
            and self.minimum_transaction_amount
            > self.maximum_transaction_amount
        ):
            errors["maximum_transaction_amount"] = _(
                "Maximum transaction amount cannot be less than minimum "
                "transaction amount."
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
            if self.fixed_amount is not None and self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A fixed commission must have a fixed amount greater than zero."
                )
            if self.percentage is not None and self.percentage != 0:
                errors["percentage"] = _(
                    "A fixed commission cannot have a percentage component."
                )

        elif self.calculation_type == self.CalculationType.PERCENTAGE:
            if self.percentage is not None and self.percentage <= 0:
                errors["percentage"] = _(
                    "A percentage commission must have a percentage greater than zero."
                )
            if self.fixed_amount is not None and self.fixed_amount != 0:
                errors["fixed_amount"] = _(
                    "A percentage commission cannot have a fixed amount component."
                )

        elif self.calculation_type == self.CalculationType.FIXED_AND_PERCENTAGE:
            if self.fixed_amount is not None and self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A combined commission must have a fixed amount greater than zero."
                )
            if self.percentage is not None and self.percentage <= 0:
                errors["percentage"] = _(
                    "A combined commission must have a percentage greater than zero."
                )

        if self.calculation_type in (
            self.CalculationType.FIXED,
            self.CalculationType.FIXED_AND_PERCENTAGE,
        ):
            if not self.currency:
                errors["currency"] = _(
                    "Currency is required when the commission includes "
                    "a fixed amount."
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

        if self.country_code:
            self.country_code = self.country_code.strip().upper()
            if len(self.country_code) != 2 or not self.country_code.isalpha():
                errors["country_code"] = _(
                    "Country code must be a valid two-letter country code."
                )

        if self.payment_method_code:
            self.payment_method_code = self.payment_method_code.strip().lower()
            if not self.payment_method_code:
                errors["payment_method_code"] = _(
                    "Payment method code cannot be empty."
                )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Payment provider commission metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)