from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkDistribution(models.Model):
    """
    Represents an individual distribution or delivery attempt for a
    payment link share.

    A share may have multiple distribution records, for example when a
    delivery is retried or dispatched through an external provider.
    The share remains the source of truth for the payment link, sharing
    channel, and intended recipient.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    class DistributionType(models.TextChoices):
        DIRECT = "direct", "Direct"
        AUTOMATED = "automated", "Automated"
        BULK = "bulk", "Bulk"
        SCHEDULED = "scheduled", "Scheduled"
        RETRY = "retry", "Retry"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    share = models.ForeignKey(
        "payment_links.PaymentLinkShare",
        on_delete=models.CASCADE,
        related_name="distributions",
        help_text="Share associated with this distribution attempt.",
    )

    distribution_type = models.CharField(
        max_length=20,
        choices=DistributionType.choices,
        default=DistributionType.DIRECT,
        db_index=True,
        help_text="Process through which this distribution was initiated.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current status of this distribution attempt.",
    )

    attempt_number = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text="Sequential attempt number for this share.",
    )

    destination = models.CharField(
        max_length=2048,
        blank=True,
        default="",
        help_text=(
            "Destination used for this distribution, such as an email "
            "address, phone number, or external endpoint."
        ),
    )

    provider = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text="External service or provider responsible for delivery.",
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Reference assigned to this distribution by the provider.",
    )

    idempotency_key = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        unique=True,
        help_text="Optional key used to prevent duplicate distribution requests.",
    )

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when this distribution is scheduled.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when distribution processing started.",
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when the distribution was successfully sent.",
    )

    delivered_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when successful delivery was confirmed.",
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when the distribution failed.",
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when the distribution was cancelled.",
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Machine-readable error code returned during distribution.",
    )

    error_message = models.TextField(
        blank=True,
        default="",
        help_text="Description of the distribution failure, when applicable.",
    )

    response_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Structured response returned by the distribution provider.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured application-specific information.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_distributions"

        verbose_name = "Payment Link Distribution"
        verbose_name_plural = "Payment Link Distributions"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["share", "status"],
                name="pld_share_status_idx",
            ),
            models.Index(
                fields=["share", "created_at"],
                name="pld_share_created_idx",
            ),
            models.Index(
                fields=["status", "scheduled_at"],
                name="pld_status_scheduled_idx",
            ),
            models.Index(
                fields=["provider", "provider_reference"],
                name="pld_provider_ref_idx",
            ),
            models.Index(
                fields=["distribution_type", "status"],
                name="pld_type_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(attempt_number__gte=1),
                name="pld_attempt_number_positive",
            ),
            models.UniqueConstraint(
                fields=["share", "attempt_number"],
                name="pld_share_attempt_unique",
            ),
            models.CheckConstraint(
                condition=(
                    Q(delivered_at__isnull=True)
                    | Q(sent_at__isnull=False)
                ),
                name="pld_delivery_requires_sent",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="delivered",
                        delivered_at__isnull=False,
                    )
                    | ~Q(status="delivered")
                ),
                name="pld_delivered_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="failed",
                        failed_at__isnull=False,
                    )
                    | ~Q(status="failed")
                ),
                name="pld_failed_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="cancelled",
                        cancelled_at__isnull=False,
                    )
                    | ~Q(status="cancelled")
                ),
                name="pld_cancelled_requires_timestamp",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Distribution {self.id} - "
            f"{self.get_status_display()} "
            f"(Share: {self.share_id}, Attempt: {self.attempt_number})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.attempt_number < 1:
            errors["attempt_number"] = (
                "Distribution attempt number must be at least one."
            )

        if (
            self.delivered_at is not None
            and self.sent_at is None
        ):
            errors["delivered_at"] = (
                "A distribution must have a sent timestamp before delivery."
            )

        if (
            self.sent_at is not None
            and self.started_at is not None
            and self.sent_at < self.started_at
        ):
            errors["sent_at"] = (
                "Distribution cannot be sent before processing starts."
            )

        if (
            self.delivered_at is not None
            and self.sent_at is not None
            and self.delivered_at < self.sent_at
        ):
            errors["delivered_at"] = (
                "Delivery cannot occur before the distribution is sent."
            )

        if (
            self.failed_at is not None
            and self.started_at is not None
            and self.failed_at < self.started_at
        ):
            errors["failed_at"] = (
                "Distribution cannot fail before processing starts."
            )

        if (
            self.status == self.Status.DELIVERED
            and self.delivered_at is None
        ):
            errors["delivered_at"] = (
                "A delivered distribution must have a delivery timestamp."
            )

        if (
            self.status == self.Status.FAILED
            and self.failed_at is None
        ):
            errors["failed_at"] = (
                "A failed distribution must have a failure timestamp."
            )

        if (
            self.status == self.Status.CANCELLED
            and self.cancelled_at is None
        ):
            errors["cancelled_at"] = (
                "A cancelled distribution must have a cancellation timestamp."
            )

        if not isinstance(self.response_data, dict):
            errors["response_data"] = (
                "Provider response data must be a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Distribution metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_processing(self) -> bool:
        return self.status in {
            self.Status.QUEUED,
            self.Status.PROCESSING,
        }

    @property
    def is_sent(self) -> bool:
        return self.sent_at is not None

    @property
    def is_delivered(self) -> bool:
        return (
            self.status == self.Status.DELIVERED
            and self.delivered_at is not None
        )

    @property
    def is_failed(self) -> bool:
        return self.status == self.Status.FAILED

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def is_terminal(self) -> bool:
        return self.status in {
            self.Status.DELIVERED,
            self.Status.FAILED,
            self.Status.CANCELLED,
        }

    @property
    def can_be_retried(self) -> bool:
        return self.status == self.Status.FAILED

    def mark_as_queued(
        self,
        *,
        scheduled_at=None,
        save: bool = True,
    ) -> None:
        """Mark the distribution as queued for processing."""
        self.status = self.Status.QUEUED

        if scheduled_at is not None:
            self.scheduled_at = scheduled_at

        if save:
            self.save(
                update_fields=[
                    "status",
                    "scheduled_at",
                    "updated_at",
                ]
            )

    def mark_as_processing(
        self,
        *,
        started_at=None,
        save: bool = True,
    ) -> None:
        """Mark the distribution as currently being processed."""
        self.status = self.Status.PROCESSING
        self.started_at = started_at or timezone.now()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "started_at",
                    "updated_at",
                ]
            )

    def mark_as_sent(
        self,
        *,
        sent_at=None,
        provider_reference: str | None = None,
        save: bool = True,
    ) -> None:
        """Record successful dispatch to the distribution provider."""
        self.status = self.Status.SENT
        self.sent_at = sent_at or timezone.now()
        self.failed_at = None
        self.error_code = ""
        self.error_message = ""

        if provider_reference is not None:
            self.provider_reference = provider_reference

        if save:
            self.save(
                update_fields=[
                    "status",
                    "sent_at",
                    "failed_at",
                    "error_code",
                    "error_message",
                    "provider_reference",
                    "updated_at",
                ]
            )

    def mark_as_delivered(
        self,
        *,
        delivered_at=None,
        save: bool = True,
    ) -> None:
        """Record confirmation that the distribution reached its destination."""
        if self.sent_at is None:
            raise ValidationError(
                {
                    "sent_at": (
                        "A distribution must be sent before it can be delivered."
                    )
                }
            )

        self.status = self.Status.DELIVERED
        self.delivered_at = delivered_at or timezone.now()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "delivered_at",
                    "updated_at",
                ]
            )

    def mark_as_failed(
        self,
        *,
        error_code: str = "",
        error_message: str = "",
        failed_at=None,
        save: bool = True,
    ) -> None:
        """Record a failed distribution attempt."""
        self.status = self.Status.FAILED
        self.failed_at = failed_at or timezone.now()
        self.error_code = error_code
        self.error_message = error_message

        if save:
            self.save(
                update_fields=[
                    "status",
                    "failed_at",
                    "error_code",
                    "error_message",
                    "updated_at",
                ]
            )

    def cancel(
        self,
        *,
        cancelled_at=None,
        save: bool = True,
    ) -> None:
        """Cancel a distribution that has not reached a terminal state."""
        if self.is_terminal:
            raise ValidationError(
                {
                    "status": (
                        "A completed, failed, or cancelled distribution "
                        "cannot be cancelled again."
                    )
                }
            )

        self.status = self.Status.CANCELLED
        self.cancelled_at = cancelled_at or timezone.now()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "cancelled_at",
                    "updated_at",
                ]
            )