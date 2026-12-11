from __future__ import annotations

import secrets
import uuid

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLink(models.Model):
    """
    Represents a shareable payment link used to collect payments
    within an organization or educational platform context.

    PaymentLink acts as a collection interface. Actual financial
    transactions are managed by the payments application.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        EXPIRED = "expired", "Expired"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        ARCHIVED = "archived", "Archived"

    class LinkType(models.TextChoices):
        ONE_TIME = "one_time", "One Time"
        REUSABLE = "reusable", "Reusable"
        RECURRING = "recurring", "Recurring"

    class AmountType(models.TextChoices):
        FIXED = "fixed", "Fixed Amount"
        CUSTOMER_DEFINED = "customer_defined", "Customer Defined"
        RANGE = "range", "Amount Range"

    class Purpose(models.TextChoices):
        GENERAL = "general", "General Payment"
        INVOICE = "invoice", "Invoice Payment"
        BILLING = "billing", "Billing Payment"
        SUBSCRIPTION = "subscription", "Subscription Payment"
        ENROLLMENT = "enrollment", "Enrollment Payment"
        EXAMINATION = "examination", "Examination Payment"
        COURSE = "course", "Course Payment"
        DONATION = "donation", "Donation"
        OTHER = "other", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    public_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns this payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with this link.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who created this payment link.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Internal name used to identify the payment link.",
    )

    title = models.CharField(
        max_length=255,
        help_text="Public-facing payment link title.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Public-facing description of the payment request.",
    )

    slug = models.SlugField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Human-readable identifier for the payment link.",
    )

    public_token = models.CharField(
        max_length=128,
        unique=True,
        editable=False,
        db_index=True,
        help_text="Unpredictable public token used to access the payment link.",
    )

    link_type = models.CharField(
        max_length=20,
        choices=LinkType.choices,
        default=LinkType.ONE_TIME,
        db_index=True,
    )

    purpose = models.CharField(
        max_length=30,
        choices=Purpose.choices,
        default=Purpose.GENERAL,
        db_index=True,
    )

    amount_type = models.CharField(
        max_length=20,
        choices=AmountType.choices,
        default=AmountType.FIXED,
    )

    amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Fixed payment amount when amount_type is fixed.",
    )

    minimum_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Minimum acceptable amount for customer-defined or range payments.",
    )

    maximum_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Maximum acceptable amount for customer-defined or range payments.",
    )

    currency = models.CharField(
        max_length=3,
        default="NGN",
        validators=[
            RegexValidator(
                regex=r"^[A-Z]{3}$",
                message="Currency must be a three-character uppercase currency code.",
            )
        ],
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    is_active = models.BooleanField(
        default=False,
        db_index=True,
    )

    is_public = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Determines whether the link can be accessed publicly.",
    )

    requires_authentication = models.BooleanField(
        default=False,
        help_text="Whether customers must authenticate before checkout.",
    )

    allow_partial_payment = models.BooleanField(
        default=False,
        help_text="Whether partial payments are permitted.",
    )

    allow_overpayment = models.BooleanField(
        default=False,
        help_text="Whether customers may pay more than the requested amount.",
    )

    max_uses = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Maximum number of successful redemptions. Null means unlimited.",
    )

    max_uses_per_customer = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Maximum successful redemptions allowed per customer.",
    )

    usage_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of successful redemptions recorded for this link.",
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when the payment link becomes available.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when the payment link expires.",
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured application-specific information.",
    )

    internal_notes = models.TextField(
        blank=True,
        default="",
        help_text="Private notes visible only to authorized organization users.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_links"

        verbose_name = "Payment Link"
        verbose_name_plural = "Payment Links"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["organization_id", "status"],
                name="pl_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id"],
                name="pl_org_context_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="pl_org_created_idx",
            ),
            models.Index(
                fields=["status", "is_active", "expires_at"],
                name="pl_status_active_exp_idx",
            ),
            models.Index(
                fields=["purpose", "link_type"],
                name="pl_purpose_type_idx",
            ),
            models.Index(
                fields=["organization_id", "slug"],
                name="pl_org_slug_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(usage_count__gte=0),
                name="pl_usage_count_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(amount_type="fixed", amount__gt=0)
                    | Q(
                        amount_type__in=["customer_defined", "range"],
                        amount__isnull=True,
                    )
                ),
                name="pl_amount_type_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_amount__isnull=True)
                    | Q(maximum_amount__isnull=True)
                    | Q(maximum_amount__gte=models.F("minimum_amount"))
                ),
                name="pl_amount_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(max_uses__isnull=True)
                    | Q(usage_count__lte=models.F("max_uses"))
                ),
                name="pl_usage_within_limit",
            ),
            models.CheckConstraint(
                condition=(
                    Q(starts_at__isnull=True)
                    | Q(expires_at__isnull=True)
                    | Q(expires_at__gt=models.F("starts_at"))
                ),
                name="pl_expiry_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.public_id})"

    def save(self, *args, **kwargs):
        if not self.public_token:
            self.public_token = self.generate_public_token()

        super().save(*args, **kwargs)

    @staticmethod
    def generate_public_token() -> str:
        """
        Generate a cryptographically secure public access token.
        """
        return secrets.token_urlsafe(32)

    def clean(self):
        super().clean()

        errors = {}

        if not self.organization_id:
            errors["organization_id"] = (
                "A payment link must belong to an organization."
            )

        if self.amount_type == self.AmountType.FIXED:
            if self.amount is None or self.amount <= 0:
                errors["amount"] = (
                    "A positive fixed amount is required for fixed payment links."
                )

        elif self.amount_type == self.AmountType.CUSTOMER_DEFINED:
            if self.amount is not None:
                errors["amount"] = (
                    "Customer-defined payment links must not have a fixed amount."
                )

        elif self.amount_type == self.AmountType.RANGE:
            if self.amount is not None:
                errors["amount"] = (
                    "Range-based payment links must not have a fixed amount."
                )

            if self.minimum_amount is None or self.maximum_amount is None:
                errors["minimum_amount"] = (
                    "Both minimum and maximum amounts are required for range-based links."
                )

        if (
            self.minimum_amount is not None
            and self.maximum_amount is not None
            and self.minimum_amount > self.maximum_amount
        ):
            errors["maximum_amount"] = (
                "Maximum amount cannot be less than minimum amount."
            )

        if (
            self.expires_at is not None
            and self.starts_at is not None
            and self.expires_at <= self.starts_at
        ):
            errors["expires_at"] = (
                "Expiration must occur after the payment link start date."
            )

        if (
            self.max_uses is not None
            and self.usage_count > self.max_uses
        ):
            errors["usage_count"] = (
                "Usage count cannot exceed the maximum allowed uses."
            )

        if (
            self.status == self.Status.ACTIVE
            and self.max_uses is not None
            and self.usage_count >= self.max_uses
        ):
            errors["status"] = (
                "A payment link that has reached its usage limit cannot be active."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_expired(self) -> bool:
        if self.status == self.Status.EXPIRED:
            return True

        return (
            self.expires_at is not None
            and timezone.now() >= self.expires_at
        )

    @property
    def has_started(self) -> bool:
        return (
            self.starts_at is None
            or timezone.now() >= self.starts_at
        )

    @property
    def has_remaining_uses(self) -> bool:
        return (
            self.max_uses is None
            or self.usage_count < self.max_uses
        )

    @property
    def can_accept_payments(self) -> bool:
        now = timezone.now()

        return (
            self.status == self.Status.ACTIVE
            and self.is_active
            and self.has_started
            and not self.is_expired
            and self.has_remaining_uses
            and (
                self.starts_at is None
                or self.starts_at <= now
            )
        )

    @property
    def is_fixed_amount(self) -> bool:
        return self.amount_type == self.AmountType.FIXED

    @property
    def is_reusable(self) -> bool:
        return self.link_type == self.LinkType.REUSABLE

    @property
    def is_recurring(self) -> bool:
        return self.link_type == self.LinkType.RECURRING

    def get_amount_bounds(self) -> tuple[Decimal | None, Decimal | None]:
        """
        Return the minimum and maximum acceptable payment amounts.
        """
        if self.amount_type == self.AmountType.FIXED:
            return self.amount, self.amount

        return self.minimum_amount, self.maximum_amount

    def validate_payment_amount(self, payment_amount: Decimal) -> None:
        """
        Validate a proposed payment amount against link configuration.

        This method validates the amount only. Usage limits and payment
        acceptance must also be enforced transactionally by the service layer.
        """
        if not isinstance(payment_amount, Decimal):
            raise ValidationError(
                "Payment amount must be provided as a Decimal value."
            )

        if payment_amount <= 0:
            raise ValidationError(
                "Payment amount must be greater than zero."
            )

        if self.amount_type == self.AmountType.FIXED:
            if payment_amount != self.amount:
                raise ValidationError(
                    "Payment amount must match the configured fixed amount."
                )

        elif self.amount_type == self.AmountType.RANGE:
            if (
                self.minimum_amount is not None
                and payment_amount < self.minimum_amount
            ):
                raise ValidationError(
                    "Payment amount is below the minimum permitted amount."
                )

            if (
                self.maximum_amount is not None
                and payment_amount > self.maximum_amount
            ):
                raise ValidationError(
                    "Payment amount exceeds the maximum permitted amount."
                )

        elif self.amount_type == self.AmountType.CUSTOMER_DEFINED:
            if (
                self.minimum_amount is not None
                and payment_amount < self.minimum_amount
            ):
                raise ValidationError(
                    "Payment amount is below the minimum permitted amount."
                )

            if (
                self.maximum_amount is not None
                and payment_amount > self.maximum_amount
            ):
                raise ValidationError(
                    "Payment amount exceeds the maximum permitted amount."
                )