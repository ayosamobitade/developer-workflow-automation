from __future__ import annotations

import re
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum


class PaymentLinkPaymentAllocation(models.Model):
    """
    Represents the allocation of a payment transaction to a beneficiary.

    A payment may have multiple allocation records when its proceeds must
    be distributed among different beneficiaries, accounts, or settlement
    destinations.

    Beneficiaries are referenced through their type and external identifier
    rather than a direct foreign key because allocation destinations may
    belong to different application domains or external financial systems.

    Allocation amounts are denominated in the currency of the associated
    payment. The total active allocation amount must not exceed the payment's
    net amount after fees.
    """

    class AllocationType(models.TextChoices):
        BENEFICIARY = "beneficiary", "Beneficiary"
        ORGANIZATION = "organization", "Organization"
        PLATFORM = "platform", "Platform"
        ACCOUNT = "account", "Account"
        SETTLEMENT = "settlement", "Settlement"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ALLOCATED = "allocated", "Allocated"
        SETTLED = "settled", "Settled"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        REVERSED = "reversed", "Reversed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment = models.ForeignKey(
        "payment_links.PaymentLinkPayment",
        on_delete=models.PROTECT,
        related_name="allocations",
        help_text="Payment transaction from which this allocation is made.",
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        help_text="Unique internal reference identifying this allocation.",
    )

    allocation_type = models.CharField(
        max_length=20,
        choices=AllocationType.choices,
        default=AllocationType.BENEFICIARY,
        db_index=True,
        help_text="Category of beneficiary or destination receiving the allocation.",
    )

    beneficiary_reference = models.CharField(
        max_length=255,
        help_text=(
            "Stable identifier of the beneficiary or destination in its "
            "own domain or external system."
        ),
    )

    beneficiary_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Human-readable name of the allocation beneficiary.",
    )

    destination_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text=(
            "Optional account, wallet, settlement destination, or external "
            "destination reference."
        ),
    )

    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Amount allocated to this beneficiary.",
    )

    currency = models.CharField(
        max_length=3,
        db_index=True,
        help_text="ISO 4217 currency code inherited from the payment.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current processing status of this allocation.",
    )

    idempotency_key = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Optional key used to prevent duplicate allocation creation.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Optional explanation of the allocation.",
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Machine-readable code describing an allocation failure.",
    )

    failure_message = models.TextField(
        blank=True,
        default="",
        help_text="Non-sensitive explanation of an allocation failure.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text=(
            "Reference assigned by an external settlement, accounting, "
            "or disbursement system."
        ),
    )

    allocated_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the allocation was committed.",
    )

    settled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the allocated funds were settled.",
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time allocation processing failed.",
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the allocation was cancelled.",
    )

    reversed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the allocation was reversed.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive allocation metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_payment_allocations"

        verbose_name = "Payment Link Payment Allocation"
        verbose_name_plural = "Payment Link Payment Allocations"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment", "status"],
                name="plpa_payment_status_idx",
            ),
            models.Index(
                fields=["allocation_type", "status"],
                name="plpa_type_status_idx",
            ),
            models.Index(
                fields=["beneficiary_reference", "status"],
                name="plpa_beneficiary_status_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="plpa_status_created_idx",
            ),
            models.Index(
                fields=["currency", "status"],
                name="plpa_currency_status_idx",
            ),
            models.Index(
                fields=["external_reference"],
                name="plpa_external_ref_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="plpa_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["payment", "reference"],
                name="plpa_payment_reference_uniq",
            ),
            models.UniqueConstraint(
                fields=["payment", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="plpa_payment_idempotency_uniq",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.reference} - {self.amount} {self.currency} "
            f"({self.status})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.reference or not self.reference.strip():
            errors["reference"] = "Allocation reference is required."

        if not self.beneficiary_reference or not (
            self.beneficiary_reference.strip()
        ):
            errors["beneficiary_reference"] = (
                "A beneficiary reference is required."
            )

        if self.allocation_type not in self.AllocationType.values:
            errors["allocation_type"] = "Unsupported allocation type."

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported allocation status."

        if self.currency and not re.fullmatch(r"[A-Z]{3}", self.currency):
            errors["currency"] = (
                "Currency must be a valid three-letter uppercase "
                "ISO 4217 currency code."
            )

        if self.amount is None:
            errors["amount"] = "Allocation amount is required."
        else:
            try:
                amount = (
                    self.amount
                    if isinstance(self.amount, Decimal)
                    else Decimal(str(self.amount))
                )
                self.amount = amount

                if not amount.is_finite():
                    errors["amount"] = "Allocation amount must be finite."
                elif amount <= Decimal("0.00"):
                    errors["amount"] = (
                        "Allocation amount must be greater than zero."
                    )
            except (TypeError, ValueError, ArithmeticError):
                errors["amount"] = "A valid decimal allocation amount is required."

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Allocation metadata must be provided as a dictionary."
            )

        if not self.payment_id:
            errors["payment"] = "A payment transaction is required."

        if errors:
            raise ValidationError(errors)

        if self.payment_id:
            payment = self.payment

            if payment.currency != self.currency:
                errors["currency"] = (
                    "Allocation currency must match the payment currency."
                )

            if payment.status not in {
                payment.Status.SUCCEEDED,
                payment.Status.PARTIALLY_REFUNDED,
            } and self.status in {
                self.Status.ALLOCATED,
                self.Status.SETTLED,
            }:
                errors["status"] = (
                    "An allocation cannot be committed or settled before "
                    "the payment succeeds."
                )

            if self.status == self.Status.ALLOCATED and not self.allocated_at:
                errors["allocated_at"] = (
                    "A committed allocation must have an allocation timestamp."
                )

            if self.status == self.Status.SETTLED and not self.settled_at:
                errors["settled_at"] = (
                    "A settled allocation must have a settlement timestamp."
                )

            if self.status == self.Status.FAILED and not self.failed_at:
                errors["failed_at"] = (
                    "A failed allocation must have a failure timestamp."
                )

            if self.status == self.Status.CANCELLED and not self.cancelled_at:
                errors["cancelled_at"] = (
                    "A cancelled allocation must have a cancellation timestamp."
                )

            if self.status == self.Status.REVERSED and not self.reversed_at:
                errors["reversed_at"] = (
                    "A reversed allocation must have a reversal timestamp."
                )

            if self.status in {
                self.Status.ALLOCATED,
                self.Status.SETTLED,
            }:
                existing_allocations = (
                    self.payment.allocations.filter(
                        status__in=[
                            self.Status.ALLOCATED,
                            self.Status.SETTLED,
                        ],
                    )
                    .exclude(pk=self.pk)
                    .aggregate(total=Sum("amount"))
                )

                existing_total = (
                    existing_allocations["total"] or Decimal("0.00")
                )

                proposed_total = existing_total + self.amount

                if proposed_total > payment.net_amount:
                    errors["amount"] = (
                        "The total committed allocations cannot exceed "
                        "the payment's net amount."
                    )

        if errors:
            raise ValidationError(errors)

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_allocated(self) -> bool:
        return self.status == self.Status.ALLOCATED

    @property
    def is_settled(self) -> bool:
        return self.status == self.Status.SETTLED

    @property
    def is_failed(self) -> bool:
        return self.status == self.Status.FAILED

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def is_reversed(self) -> bool:
        return self.status == self.Status.REVERSED

    @property
    def is_active(self) -> bool:
        return self.status in {
            self.Status.PENDING,
            self.Status.ALLOCATED,
            self.Status.SETTLED,
        }

    @property
    def is_terminal(self) -> bool:
        return self.status in {
            self.Status.SETTLED,
            self.Status.FAILED,
            self.Status.CANCELLED,
            self.Status.REVERSED,
        }

    @property
    def payment_reference(self) -> str:
        return self.payment.reference

    @property
    def payment_amount(self) -> Decimal:
        return self.payment.amount

    @property
    def payment_net_amount(self) -> Decimal:
        return self.payment.net_amount

    @property
    def remaining_allocatable_amount(self) -> Decimal:
        committed_allocations = (
            self.payment.allocations.filter(
                status__in=[
                    self.Status.ALLOCATED,
                    self.Status.SETTLED,
                ],
            )
            .exclude(pk=self.pk)
            .aggregate(total=Sum("amount"))
        )

        committed_total = (
            committed_allocations["total"] or Decimal("0.00")
        )

        return max(
            Decimal("0.00"),
            self.payment.net_amount - committed_total,
        )