from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class PaymentLinkRedemption(models.Model):
    """
    Records the redemption of a payment link.

    A redemption represents the successful use of a payment link by a
    customer or beneficiary. It provides an auditable record of the
    associated payment, redemption reference, amount, and redemption state.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        REDEEMED = "redeemed", "Redeemed"
        FAILED = "failed", "Failed"
        REVERSED = "reversed", "Reversed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.PROTECT,
        related_name="redemptions",
        help_text="Payment link associated with this redemption.",
    )

    payment = models.ForeignKey(
        "payment_links.PaymentLinkPayment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="redemptions",
        help_text="Payment transaction associated with this redemption, if any.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="Organization that owns this redemption.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Active organization context associated with this redemption.",
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        help_text="Unique internal redemption reference.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional reference supplied by an external system.",
    )

    idempotency_key = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Optional key used to prevent duplicate redemption requests.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current state of the redemption.",
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Amount associated with this redemption.",
    )

    currency = models.CharField(
        max_length=3,
        db_index=True,
        help_text="ISO 4217 currency code for the redemption.",
    )

    redeemed_by = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Name or identifier of the person who redeemed the link.",
    )

    beneficiary_reference = models.CharField(
        max_length=150,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional reference identifying the redemption beneficiary.",
    )

    beneficiary_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Name of the redemption beneficiary.",
    )

    customer_email = models.EmailField(
        blank=True,
        default="",
        db_index=True,
        help_text="Customer email associated with the redemption.",
    )

    customer_phone = models.CharField(
        max_length=30,
        blank=True,
        default="",
        help_text="Customer phone number associated with the redemption.",
    )

    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text="Number of units consumed by this redemption.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Optional description of the redemption.",
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Machine-readable reason for a failed redemption.",
    )

    failure_message = models.TextField(
        blank=True,
        default="",
        help_text="Non-sensitive explanation of a failed redemption.",
    )

    redeemed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the redemption was completed.",
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the redemption failed.",
    )

    reversed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the redemption was reversed.",
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the redemption was cancelled.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive redemption metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_redemptions"

        verbose_name = "Payment Link Redemption"
        verbose_name_plural = "Payment Link Redemptions"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="plred_link_status_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plred_org_created_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="plred_status_created_idx",
            ),
            models.Index(
                fields=["payment", "status"],
                name="plred_payment_status_idx",
            ),
            models.Index(
                fields=["customer_email", "created_at"],
                name="plred_email_created_idx",
            ),
            models.Index(
                fields=["currency", "status"],
                name="plred_currency_status_idx",
            ),
            models.Index(
                fields=["beneficiary_reference", "status"],
                name="plred_beneficiary_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="plred_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="plred_quantity_positive",
            ),
            models.UniqueConstraint(
                fields=["organization_id", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="plred_org_idempotency_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} - {self.amount} {self.currency}"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.reference or not self.reference.strip():
            errors["reference"] = "Redemption reference is required."

        if self.currency and (
            len(self.currency) != 3 or not self.currency.isalpha()
            or not self.currency.isupper()
        ):
            errors["currency"] = (
                "Currency must be a valid three-letter uppercase "
                "ISO 4217 currency code."
            )

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported redemption status."

        if self.amount is None:
            errors["amount"] = "A redemption amount is required."
        elif not isinstance(self.amount, Decimal):
            try:
                self.amount = Decimal(str(self.amount))
            except (TypeError, ValueError, ArithmeticError):
                errors["amount"] = "A valid decimal amount is required."
        elif not self.amount.is_finite():
            errors["amount"] = "Redemption amount must be finite."

        if not errors.get("amount") and self.amount is not None:
            if not self.amount.is_finite():
                errors["amount"] = "Redemption amount must be finite."
            elif self.amount <= Decimal("0.00"):
                errors["amount"] = "Redemption amount must be greater than zero."

        if self.quantity is None or self.quantity < 1:
            errors["quantity"] = "Redemption quantity must be at least one."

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

        if self.payment_id:
            if self.payment.payment_link_id != self.payment_link_id:
                errors["payment"] = (
                    "The payment must belong to the selected payment link."
                )

            if self.payment.organization_id != self.organization_id:
                errors["organization_id"] = (
                    "The organization must match the associated payment."
                )

            if self.payment.context_id != self.context_id:
                errors["context_id"] = (
                    "The context must match the associated payment."
                )

            if self.payment.currency != self.currency:
                errors["currency"] = (
                    "The currency must match the associated payment."
                )

            if self.amount > self.payment.amount:
                errors["amount"] = (
                    "Redemption amount cannot exceed the associated payment amount."
                )

        required_timestamps = {
            self.Status.REDEEMED: ("redeemed_at", self.redeemed_at),
            self.Status.FAILED: ("failed_at", self.failed_at),
            self.Status.REVERSED: ("reversed_at", self.reversed_at),
            self.Status.CANCELLED: ("cancelled_at", self.cancelled_at),
        }

        timestamp_field = required_timestamps.get(self.status)
        if timestamp_field:
            field_name, timestamp_value = timestamp_field
            if not timestamp_value:
                errors[field_name] = (
                    f"A {self.get_status_display().lower()} redemption "
                    "must have a corresponding timestamp."
                )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Redemption metadata must be provided as a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_redeemed(self) -> bool:
        return self.status == self.Status.REDEEMED

    @property
    def is_failed(self) -> bool:
        return self.status == self.Status.FAILED

    @property
    def is_reversed(self) -> bool:
        return self.status == self.Status.REVERSED

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def is_successful(self) -> bool:
        return self.is_redeemed

    @property
    def is_terminal(self) -> bool:
        return self.status in {
            self.Status.REDEEMED,
            self.Status.FAILED,
            self.Status.REVERSED,
            self.Status.CANCELLED,
        }

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_reversible(self) -> bool:
        return self.status == self.Status.REDEEMED