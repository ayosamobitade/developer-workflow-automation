from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkUsage(models.Model):
    """
    Tracks cumulative usage against a payment link's configured limits.

    A usage record represents an aggregate usage bucket for a payment link.
    Buckets can track overall usage or usage belonging to a particular
    customer or beneficiary, optionally within a defined usage period.

    Individual redemption records remain the source of truth for each
    redemption. This model maintains the counters used to enforce and
    report payment-link usage limits.
    """

    class Scope(models.TextChoices):
        GLOBAL = "global", "Global"
        CUSTOMER = "customer", "Customer"
        BENEFICIARY = "beneficiary", "Beneficiary"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        EXHAUSTED = "exhausted", "Exhausted"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.PROTECT,
        related_name="usage_records",
        help_text="Payment link whose usage is being tracked.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="Organization that owns this usage record.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Active organization context associated with this usage record.",
    )

    scope = models.CharField(
        max_length=20,
        choices=Scope.choices,
        default=Scope.GLOBAL,
        db_index=True,
        help_text="Entity or population whose usage is aggregated.",
    )

    scope_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text=(
            "Identifier for the customer or beneficiary represented by "
            "this usage bucket. Global usage records leave this blank."
        ),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Current state of this usage bucket.",
    )

    currency = models.CharField(
        max_length=3,
        db_index=True,
        help_text="ISO 4217 currency code used for monetary usage totals.",
    )

    usage_count = models.PositiveBigIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Number of successful usages recorded in this bucket.",
    )

    used_quantity = models.PositiveBigIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Total number of units consumed in this bucket.",
    )

    used_amount = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Total monetary amount consumed in this bucket.",
    )

    usage_limit = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Maximum number of usage events allowed, if limited.",
    )

    quantity_limit = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Maximum number of units allowed, if limited.",
    )

    amount_limit = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Maximum monetary amount allowed, if limited.",
    )

    period_start = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Inclusive beginning of this usage bucket's period.",
    )

    period_end = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Exclusive end of this usage bucket's period.",
    )

    first_used_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of the first successful usage in this bucket.",
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Timestamp of the most recent successful usage.",
    )

    exhausted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the usage bucket reached one of its limits.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive usage tracking metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_usage"

        verbose_name = "Payment Link Usage"
        verbose_name_plural = "Payment Link Usage Records"

        ordering = ["-updated_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "scope", "status"],
                name="plusage_link_scope_status_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plusage_org_created_idx",
            ),
            models.Index(
                fields=["status", "last_used_at"],
                name="plusage_status_last_used_idx",
            ),
            models.Index(
                fields=["scope", "scope_reference"],
                name="plusage_scope_ref_idx",
            ),
            models.Index(
                fields=["currency", "status"],
                name="plusage_currency_status_idx",
            ),
            models.Index(
                fields=["period_start", "period_end"],
                name="plusage_period_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(used_amount__gte=0),
                name="plusage_used_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(usage_limit__isnull=True)
                    | Q(usage_limit__gte=1)
                ),
                name="plusage_usage_limit_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(quantity_limit__isnull=True)
                    | Q(quantity_limit__gte=1)
                ),
                name="plusage_quantity_limit_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(amount_limit__isnull=True)
                    | Q(amount_limit__gt=0)
                ),
                name="plusage_amount_limit_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(period_start__isnull=True)
                    | Q(period_end__isnull=True)
                    | Q(period_end__gt=models.F("period_start"))
                ),
                name="plusage_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(scope=Scope.GLOBAL, scope_reference="")
                    | (
                        Q(scope__in=[Scope.CUSTOMER, Scope.BENEFICIARY])
                        & ~Q(scope_reference="")
                    )
                ),
                name="plusage_scope_reference_valid",
            ),
            models.UniqueConstraint(
                fields=[
                    "payment_link",
                    "scope",
                    "scope_reference",
                    "period_start",
                    "period_end",
                ],
                name="plusage_bucket_period_uniq",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.payment_link_id} - {self.scope} - "
            f"{self.scope_reference or 'all'}"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.currency and (
            len(self.currency) != 3
            or not self.currency.isalpha()
            or not self.currency.isupper()
        ):
            errors["currency"] = (
                "Currency must be a valid three-letter uppercase "
                "ISO 4217 currency code."
            )

        if self.scope not in self.Scope.values:
            errors["scope"] = "Unsupported payment link usage scope."

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment link usage status."

        if self.scope == self.Scope.GLOBAL and self.scope_reference:
            errors["scope_reference"] = (
                "Global usage records cannot have a scope reference."
            )
        elif self.scope in {
            self.Scope.CUSTOMER,
            self.Scope.BENEFICIARY,
        } and not self.scope_reference.strip():
            errors["scope_reference"] = (
                "Customer and beneficiary usage records require "
                "a scope reference."
            )

        if self.payment_link_id and self.organization_id:
            link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )
            if (
                link_organization_id is not None
                and link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

        if self.payment_link_id and self.context_id:
            link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )
            if (
                link_context_id is not None
                and link_context_id != self.context_id
            ):
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if self.period_start and self.period_end:
            if self.period_end <= self.period_start:
                errors["period_end"] = (
                    "The period end must be later than the period start."
                )

        if self.first_used_at and self.last_used_at:
            if self.last_used_at < self.first_used_at:
                errors["last_used_at"] = (
                    "The last usage timestamp cannot precede the first "
                    "usage timestamp."
                )

        if self.usage_count == 0 and (
            self.first_used_at is not None
            or self.last_used_at is not None
        ):
            errors["usage_count"] = (
                "Usage timestamps cannot be set when usage count is zero."
            )

        if self.usage_count > 0 and (
            self.first_used_at is None
            or self.last_used_at is None
        ):
            errors["usage_count"] = (
                "Both first and last usage timestamps are required "
                "when usage has been recorded."
            )

        if self.usage_limit is not None:
            if self.usage_limit < 1:
                errors["usage_limit"] = (
                    "The usage limit must be greater than zero."
                )
            elif self.usage_count > self.usage_limit:
                errors["usage_count"] = (
                    "Usage count cannot exceed the configured usage limit."
                )

        if self.quantity_limit is not None:
            if self.quantity_limit < 1:
                errors["quantity_limit"] = (
                    "The quantity limit must be greater than zero."
                )
            elif self.used_quantity > self.quantity_limit:
                errors["used_quantity"] = (
                    "Used quantity cannot exceed the configured quantity limit."
                )

        if self.amount_limit is not None:
            if self.amount_limit <= Decimal("0.00"):
                errors["amount_limit"] = (
                    "The amount limit must be greater than zero."
                )
            elif self.used_amount > self.amount_limit:
                errors["used_amount"] = (
                    "Used amount cannot exceed the configured amount limit."
                )

        if self.used_amount is not None:
            if not isinstance(self.used_amount, Decimal):
                try:
                    self.used_amount = Decimal(str(self.used_amount))
                except (TypeError, ValueError, ArithmeticError):
                    errors["used_amount"] = (
                        "A valid decimal usage amount is required."
                    )
            elif not self.used_amount.is_finite():
                errors["used_amount"] = (
                    "The used amount must be a finite decimal value."
                )

        if self.amount_limit is not None:
            if not isinstance(self.amount_limit, Decimal):
                try:
                    self.amount_limit = Decimal(str(self.amount_limit))
                except (TypeError, ValueError, ArithmeticError):
                    errors["amount_limit"] = (
                        "A valid decimal amount limit is required."
                    )
            elif not self.amount_limit.is_finite():
                errors["amount_limit"] = (
                    "The amount limit must be a finite decimal value."
                )

        if self.status == self.Status.EXHAUSTED and not self.exhausted_at:
            errors["exhausted_at"] = (
                "An exhausted usage record must have an exhaustion timestamp."
            )

        if self.status != self.Status.EXHAUSTED and self.exhausted_at:
            errors["status"] = (
                "Only exhausted usage records can have an exhaustion timestamp."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Usage metadata must be provided as a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def is_exhausted(self) -> bool:
        return self.status == self.Status.EXHAUSTED

    @property
    def is_inactive(self) -> bool:
        return self.status == self.Status.INACTIVE

    @property
    def has_usage_limit(self) -> bool:
        return self.usage_limit is not None

    @property
    def has_quantity_limit(self) -> bool:
        return self.quantity_limit is not None

    @property
    def has_amount_limit(self) -> bool:
        return self.amount_limit is not None

    @property
    def remaining_usage_count(self) -> int | None:
        if self.usage_limit is None:
            return None
        return max(self.usage_limit - self.usage_count, 0)

    @property
    def remaining_quantity(self) -> int | None:
        if self.quantity_limit is None:
            return None
        return max(self.quantity_limit - self.used_quantity, 0)

    @property
    def remaining_amount(self) -> Decimal | None:
        if self.amount_limit is None:
            return None
        return max(
            self.amount_limit - self.used_amount,
            Decimal("0.00"),
        )

    @property
    def usage_limit_reached(self) -> bool:
        return (
            self.usage_limit is not None
            and self.usage_count >= self.usage_limit
        )

    @property
    def quantity_limit_reached(self) -> bool:
        return (
            self.quantity_limit is not None
            and self.used_quantity >= self.quantity_limit
        )

    @property
    def amount_limit_reached(self) -> bool:
        return (
            self.amount_limit is not None
            and self.used_amount >= self.amount_limit
        )

    @property
    def is_limit_reached(self) -> bool:
        return (
            self.usage_limit_reached
            or self.quantity_limit_reached
            or self.amount_limit_reached
        )

    @property
    def is_within_period(self) -> bool:
        now = timezone.now()

        if self.period_start and now < self.period_start:
            return False

        if self.period_end and now >= self.period_end:
            return False

        return True

    @property
    def is_usable(self) -> bool:
        return (
            self.is_active
            and self.is_within_period
            and not self.is_limit_reached
        )