from __future__ import annotations

import re
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class PaymentLinkPayment(models.Model):
    """
    Represents a payment transaction initiated through a payment link.

    This model stores transaction details, payment amounts, processing
    status, provider references, customer information, and non-sensitive
    transaction metadata.

    Provider credentials, API keys, access tokens, private keys, and other
    authentication secrets must never be stored on this model.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially Refunded"
        REFUNDED = "refunded", "Refunded"

    class PaymentChannel(models.TextChoices):
        ONLINE = "online", "Online"
        MANUAL = "manual", "Manual"
        API = "api", "API"
        OTHER = "other", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.PROTECT,
        related_name="payments",
        help_text="Payment link through which this transaction was initiated.",
    )

    payment_method = models.ForeignKey(
        "payment_links.PaymentLinkPaymentMethod",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
        help_text="Payment method selected for this transaction.",
    )

    provider = models.ForeignKey(
        "payment_links.PaymentLinkProvider",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
        help_text="Payment provider responsible for processing this transaction.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="Organization that owns the payment transaction.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Active organization context associated with the transaction.",
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        help_text="Unique internal payment transaction reference.",
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Transaction reference assigned by the payment provider.",
    )

    idempotency_key = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Optional key used to prevent duplicate payment processing.",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current processing status of the payment.",
    )

    payment_channel = models.CharField(
        max_length=20,
        choices=PaymentChannel.choices,
        default=PaymentChannel.ONLINE,
        db_index=True,
        help_text="Channel through which the payment was initiated.",
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Original payment amount before fees and refunds.",
    )

    currency = models.CharField(
        max_length=3,
        db_index=True,
        help_text="ISO 4217 currency code used for the transaction.",
    )

    provider_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Fee charged by the payment provider.",
    )

    platform_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Platform fee associated with the transaction.",
    )

    total_fee = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Total fees charged against the transaction.",
    )

    net_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Amount remaining after applicable fees.",
    )

    refunded_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Cumulative amount refunded from this payment.",
    )

    customer_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Customer name supplied during checkout.",
    )

    customer_email = models.EmailField(
        blank=True,
        default="",
        db_index=True,
        help_text="Customer email address supplied during checkout.",
    )

    customer_phone = models.CharField(
        max_length=30,
        blank=True,
        default="",
        help_text="Customer phone number supplied during checkout.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Optional description of the payment transaction.",
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Machine-readable failure code returned during processing.",
    )

    failure_message = models.TextField(
        blank=True,
        default="",
        help_text="Non-sensitive explanation of a payment failure.",
    )

    provider_response_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Non-sensitive response code returned by the provider.",
    )

    provider_response_message = models.TextField(
        blank=True,
        default="",
        help_text="Non-sensitive response message returned by the provider.",
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the payment was successfully completed.",
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the payment failed.",
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the payment was cancelled.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional expiration time for the payment transaction.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive transaction metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_payments"

        verbose_name = "Payment Link Payment"
        verbose_name_plural = "Payment Link Payments"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="plpay_link_status_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plpay_org_created_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="plpay_status_created_idx",
            ),
            models.Index(
                fields=["provider", "provider_reference"],
                name="plpay_provider_ref_idx",
            ),
            models.Index(
                fields=["customer_email", "created_at"],
                name="plpay_email_created_idx",
            ),
            models.Index(
                fields=["currency", "status"],
                name="plpay_currency_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="plpay_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(provider_fee__gte=0),
                name="plpay_provider_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(platform_fee__gte=0),
                name="plpay_platform_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(total_fee__gte=0),
                name="plpay_total_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(net_amount__gte=0),
                name="plpay_net_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(refunded_amount__gte=0),
                name="plpay_refunded_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(refunded_amount__lte=models.F("amount")),
                name="plpay_refund_not_over_amount",
            ),
            models.UniqueConstraint(
                fields=["organization_id", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="plpay_org_idempotency_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} - {self.amount} {self.currency}"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.reference or not self.reference.strip():
            errors["reference"] = "Payment reference is required."

        if (
            self.currency
            and not re.fullmatch(r"[A-Z]{3}", self.currency)
        ):
            errors["currency"] = (
                "Currency must be a valid three-letter uppercase "
                "ISO 4217 currency code."
            )

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment status."

        if self.payment_channel not in self.PaymentChannel.values:
            errors["payment_channel"] = "Unsupported payment channel."

        monetary_fields = (
            "amount",
            "provider_fee",
            "platform_fee",
            "total_fee",
            "net_amount",
            "refunded_amount",
        )

        for field in monetary_fields:
            value = getattr(self, field)

            if value is None:
                errors[field] = "A monetary value is required."
            elif not isinstance(value, Decimal):
                try:
                    setattr(self, field, Decimal(str(value)))
                except (TypeError, ValueError, ArithmeticError):
                    errors[field] = "A valid decimal amount is required."

        if not errors:
            if self.amount <= Decimal("0.00"):
                errors["amount"] = "Payment amount must be greater than zero."

            if self.provider_fee < Decimal("0.00"):
                errors["provider_fee"] = "Provider fee cannot be negative."

            if self.platform_fee < Decimal("0.00"):
                errors["platform_fee"] = "Platform fee cannot be negative."

            if self.total_fee < Decimal("0.00"):
                errors["total_fee"] = "Total fee cannot be negative."

            if self.net_amount < Decimal("0.00"):
                errors["net_amount"] = "Net amount cannot be negative."

            if self.refunded_amount < Decimal("0.00"):
                errors["refunded_amount"] = (
                    "Refunded amount cannot be negative."
                )

            if self.refunded_amount > self.amount:
                errors["refunded_amount"] = (
                    "Refunded amount cannot exceed the original payment amount."
                )

            expected_total_fee = self.provider_fee + self.platform_fee

            if self.total_fee != expected_total_fee:
                errors["total_fee"] = (
                    "Total fee must equal the provider fee plus platform fee."
                )

            expected_net_amount = self.amount - self.total_fee

            if self.net_amount != expected_net_amount:
                errors["net_amount"] = (
                    "Net amount must equal the payment amount minus total fees."
                )

        if self.status == self.Status.SUCCEEDED and not self.paid_at:
            errors["paid_at"] = (
                "A successful payment must have a completion timestamp."
            )

        if self.status == self.Status.FAILED and not self.failed_at:
            errors["failed_at"] = (
                "A failed payment must have a failure timestamp."
            )

        if self.status == self.Status.CANCELLED and not self.cancelled_at:
            errors["cancelled_at"] = (
                "A cancelled payment must have a cancellation timestamp."
            )

        if self.status == self.Status.REFUNDED:
            if self.refunded_amount != self.amount:
                errors["refunded_amount"] = (
                    "A fully refunded payment must have its entire amount refunded."
                )

        if self.status == self.Status.PARTIALLY_REFUNDED:
            if not (
                Decimal("0.00")
                < self.refunded_amount
                < self.amount
            ):
                errors["refunded_amount"] = (
                    "A partially refunded payment must have a refund amount "
                    "greater than zero and less than the original amount."
                )

        if self.payment_method_id and self.payment_link_id:
            if (
                self.payment_method.payment_link_id
                != self.payment_link_id
            ):
                errors["payment_method"] = (
                    "The selected payment method must belong to this payment link."
                )

        if self.provider_id and self.payment_method_id:
            if self.payment_method.provider_id != self.provider_id:
                errors["provider"] = (
                    "The provider must match the selected payment method's provider."
                )

        if self.payment_link_id and self.organization_id:
            payment_link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )

            if (
                payment_link_organization_id is not None
                and payment_link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

        if self.payment_link_id and self.context_id:
            payment_link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )

            if (
                payment_link_context_id is not None
                and payment_link_context_id != self.context_id
            ):
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Payment metadata must be provided as a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_processing(self) -> bool:
        return self.status == self.Status.PROCESSING

    @property
    def is_successful(self) -> bool:
        return self.status == self.Status.SUCCEEDED

    @property
    def is_failed(self) -> bool:
        return self.status == self.Status.FAILED

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def is_refunded(self) -> bool:
        return self.status == self.Status.REFUNDED

    @property
    def is_partially_refunded(self) -> bool:
        return self.status == self.Status.PARTIALLY_REFUNDED

    @property
    def remaining_refundable_amount(self) -> Decimal:
        return max(
            Decimal("0.00"),
            self.amount - self.refunded_amount,
        )

    @property
    def is_refundable(self) -> bool:
        return (
            self.status
            in {
                self.Status.SUCCEEDED,
                self.Status.PARTIALLY_REFUNDED,
            }
            and self.remaining_refundable_amount > Decimal("0.00")
        )

    @property
    def is_terminal(self) -> bool:
        return self.status in {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.CANCELLED,
            self.Status.EXPIRED,
            self.Status.REFUNDED,
        }