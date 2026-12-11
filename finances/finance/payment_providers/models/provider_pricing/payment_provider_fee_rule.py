import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderFeeRule(models.Model):
    """
    Defines a conditional pricing rule for a payment provider fee.

    Rules allow a fee to vary according to transaction characteristics such
    as amount, currency, country, payment method, and transaction direction.

    A rule can either replace the base fee calculation or add an adjustment
    to it. More complex conditions can be represented through the conditions
    JSON object without introducing dependencies on other domain models.
    """

    class RuleType(models.TextChoices):
        CONDITIONAL = "CONDITIONAL", _("Conditional Rule")
        TIERED = "TIERED", _("Tiered Rule")
        VOLUME = "VOLUME", _("Volume-Based Rule")
        PROMOTIONAL = "PROMOTIONAL", _("Promotional Rule")
        CUSTOM = "CUSTOM", _("Custom Rule")

    class ActionType(models.TextChoices):
        OVERRIDE = "OVERRIDE", _("Override Base Fee")
        ADD = "ADD", _("Add to Base Fee")
        SUBTRACT = "SUBTRACT", _("Subtract from Base Fee")
        WAIVE = "WAIVE", _("Waive Base Fee")

    class CalculationType(models.TextChoices):
        FIXED = "FIXED", _("Fixed Amount")
        PERCENTAGE = "PERCENTAGE", _("Percentage")
        FIXED_AND_PERCENTAGE = (
            "FIXED_AND_PERCENTAGE",
            _("Fixed Amount and Percentage"),
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    fee = models.ForeignKey(
        "core_provider.PaymentProviderFee",
        on_delete=models.CASCADE,
        related_name="rules",
        help_text=_("Base payment provider fee governed by this rule."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying this fee rule."),
    )

    code = models.SlugField(
        max_length=100,
        help_text=_("Unique code identifying this rule within its fee."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the rule and its intended use."),
    )

    rule_type = models.CharField(
        max_length=20,
        choices=RuleType.choices,
        default=RuleType.CONDITIONAL,
        db_index=True,
        help_text=_("Category describing how this fee rule is applied."),
    )

    action_type = models.CharField(
        max_length=20,
        choices=ActionType.choices,
        default=ActionType.OVERRIDE,
        help_text=_("How this rule affects the base fee calculation."),
    )

    calculation_type = models.CharField(
        max_length=30,
        choices=CalculationType.choices,
        default=CalculationType.FIXED,
        help_text=_("Calculation method used by this rule."),
    )

    fixed_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        default=0,
        help_text=_(
            "Fixed monetary component applied by this rule, "
            "expressed in the fee currency."
        ),
    )

    percentage = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        default=0,
        help_text=_(
            "Percentage component applied by this rule. "
            "For example, 1.5 represents 1.5 percent."
        ),
    )

    minimum_fee = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("Optional minimum result produced by this rule."),
    )

    maximum_fee = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_("Optional maximum result produced by this rule."),
    )

    minimum_transaction_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Minimum transaction amount for which this rule is applicable."
        ),
    )

    maximum_transaction_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Maximum transaction amount for which this rule is applicable."
        ),
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional ISO 4217 currency restriction for matching transactions."
        ),
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional ISO 3166-1 alpha-2 country restriction for matching "
            "transactions."
        ),
    )

    payment_method_code = models.CharField(
        max_length=50,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional payment method identifier required for this rule."
        ),
    )

    application_type = models.CharField(
        max_length=20,
        choices=(
            ("ALL", _("All Transactions")),
            ("DOMESTIC", _("Domestic Transactions")),
            ("INTERNATIONAL", _("International Transactions")),
            ("INCOMING", _("Incoming Transactions")),
            ("OUTGOING", _("Outgoing Transactions")),
        ),
        default="ALL",
        db_index=True,
        help_text=_(
            "Transaction category to which this rule applies."
        ),
    )

    conditions = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional structured conditions required for this rule to match."
        ),
    )

    priority = models.PositiveIntegerField(
        default=100,
        db_index=True,
        help_text=_(
            "Evaluation priority. Lower values are evaluated before higher "
            "values."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this rule is available for fee evaluation."),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time from which this rule becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time after which this rule is no longer effective."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive configuration metadata for this rule."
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
        verbose_name = _("Payment Provider Fee Rule")
        verbose_name_plural = _("Payment Provider Fee Rules")
        ordering = (
            "fee",
            "priority",
            "name",
        )
        indexes = [
            models.Index(
                fields=["fee", "is_active", "priority"],
                name="ppfr_fee_active_priority_idx",
            ),
            models.Index(
                fields=["fee", "rule_type"],
                name="ppfr_fee_rule_type_idx",
            ),
            models.Index(
                fields=["fee", "currency", "country_code"],
                name="ppfr_fee_market_idx",
            ),
            models.Index(
                fields=["is_active", "effective_from", "effective_until"],
                name="ppfr_active_effective_idx",
            ),
            models.Index(
                fields=["payment_method_code", "application_type"],
                name="ppfr_method_app_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["fee", "code"],
                name="ppfr_fee_code_unique",
            ),
            models.CheckConstraint(
                condition=Q(fixed_amount__gte=0),
                name="ppfr_fixed_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(percentage__gte=0),
                name="ppfr_percentage_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(percentage__lte=100),
                name="ppfr_percentage_lte_100",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_fee__isnull=True)
                    | Q(minimum_fee__gte=0)
                ),
                name="ppfr_minimum_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_fee__isnull=True)
                    | Q(maximum_fee__gte=0)
                ),
                name="ppfr_maximum_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_fee__isnull=True)
                    | Q(maximum_fee__isnull=True)
                    | Q(minimum_fee__lte=F("maximum_fee"))
                ),
                name="ppfr_minimum_lte_maximum",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(minimum_transaction_amount__gte=0)
                ),
                name="ppfr_min_tx_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__gte=0)
                ),
                name="ppfr_max_tx_amount_nonnegative",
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
                name="ppfr_tx_amount_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gte=F("effective_from"))
                ),
                name="ppfr_effective_dates_valid",
            ),
        ]

    def __str__(self):
        return f"{self.fee} - {self.name}"

    def clean(self):
        super().clean()

        errors = {}

        if self.name is not None:
            self.name = self.name.strip()
            if not self.name:
                errors["name"] = _("Fee rule name cannot be empty.")

        if self.code is not None:
            self.code = self.code.strip().lower()
            if not self.code:
                errors["code"] = _("Fee rule code cannot be empty.")

        if self.rule_type and self.rule_type not in self.RuleType.values:
            errors["rule_type"] = _("Invalid payment provider fee rule type.")

        if self.action_type and self.action_type not in self.ActionType.values:
            errors["action_type"] = _("Invalid payment provider fee rule action.")

        if (
            self.calculation_type
            and self.calculation_type not in self.CalculationType.values
        ):
            errors["calculation_type"] = _(
                "Invalid payment provider fee rule calculation type."
            )

        valid_application_types = {
            "ALL",
            "DOMESTIC",
            "INTERNATIONAL",
            "INCOMING",
            "OUTGOING",
        }
        if self.application_type not in valid_application_types:
            errors["application_type"] = _(
                "Invalid payment provider fee rule application type."
            )

        if self.fixed_amount is not None and self.fixed_amount < 0:
            errors["fixed_amount"] = _("Fixed amount cannot be negative.")

        if self.percentage is not None:
            if self.percentage < 0:
                errors["percentage"] = _("Percentage cannot be negative.")
            elif self.percentage > 100:
                errors["percentage"] = _("Percentage cannot exceed 100.")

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

        if self.currency:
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

        if self.conditions is None:
            self.conditions = {}
        elif not isinstance(self.conditions, dict):
            errors["conditions"] = _(
                "Fee rule conditions must be a JSON object."
            )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Payment provider fee rule metadata must be a JSON object."
            )

        if self.calculation_type == self.CalculationType.FIXED:
            if self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A fixed rule must have a fixed amount greater than zero."
                )
            if self.percentage != 0:
                errors["percentage"] = _(
                    "A fixed rule cannot have a percentage component."
                )

        elif self.calculation_type == self.CalculationType.PERCENTAGE:
            if self.percentage <= 0:
                errors["percentage"] = _(
                    "A percentage rule must have a percentage greater than zero."
                )
            if self.fixed_amount != 0:
                errors["fixed_amount"] = _(
                    "A percentage rule cannot have a fixed amount component."
                )

        elif self.calculation_type == self.CalculationType.FIXED_AND_PERCENTAGE:
            if self.fixed_amount <= 0:
                errors["fixed_amount"] = _(
                    "A combined rule must have a fixed amount greater than zero."
                )
            if self.percentage <= 0:
                errors["percentage"] = _(
                    "A combined rule must have a percentage greater than zero."
                )

        if self.action_type == self.ActionType.WAIVE:
            if self.fixed_amount != 0:
                errors["fixed_amount"] = _(
                    "A fee-waiver rule cannot have a fixed amount."
                )
            if self.percentage != 0:
                errors["percentage"] = _(
                    "A fee-waiver rule cannot have a percentage component."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)