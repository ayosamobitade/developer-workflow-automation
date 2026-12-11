import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentMethodExpiration(models.Model):
    """
    Tracks the expiration lifecycle of a payment method.

    Each record represents an expiration date and its associated lifecycle
    state. Historical records are retained when a payment method is renewed,
    replaced, or otherwise has its expiration configuration changed.

    A payment method may have multiple historical expiration records, but
    only one scheduled expiration record may exist for it at a time.
    """

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        EXPIRED = "EXPIRED", "Expired"
        RENEWED = "RENEWED", "Renewed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.PROTECT,
        related_name="expiration_records",
        help_text="Payment method associated with this expiration record.",
    )

    expiration_date = models.DateField(
        db_index=True,
        help_text="Date on which the payment method is expected to expire.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
        db_index=True,
        help_text="Current lifecycle state of this expiration record.",
    )

    grace_period_ends_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=(
            "Optional deadline until which the payment method may remain "
            "eligible for use after its expiration date."
        ),
    )

    expired_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the expiration was confirmed.",
    )

    renewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the payment method was renewed.",
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when this expiration record was cancelled.",
    )

    notification_scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when an expiration notification was scheduled.",
    )

    last_notification_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the most recent expiration notification was sent.",
    )

    notification_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of expiration notifications successfully sent.",
    )

    notes = models.TextField(
        blank=True,
        help_text="Optional internal notes about this expiration record.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive expiration lifecycle metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_expirations"
        verbose_name = "Payment Method Expiration"
        verbose_name_plural = "Payment Method Expirations"
        ordering = ("expiration_date", "-created_at")
        indexes = [
            models.Index(
                fields=["payment_method", "status"],
                name="pmexp_method_status_idx",
            ),
            models.Index(
                fields=["expiration_date", "status"],
                name="pmexp_date_status_idx",
            ),
            models.Index(
                fields=["status", "expiration_date"],
                name="pmexp_status_date_idx",
            ),
            models.Index(
                fields=["grace_period_ends_at", "status"],
                name="pmexp_grace_status_idx",
            ),
            models.Index(
                fields=["last_notification_sent_at"],
                name="pmexp_notification_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["payment_method"],
                condition=Q(status="SCHEDULED"),
                name="pmexp_one_scheduled_per_method",
            ),
            models.CheckConstraint(
                condition=Q(notification_count__gte=0),
                name="pmexp_notification_count_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="EXPIRED",
                        expired_at__isnull=False,
                    )
                    | ~Q(status="EXPIRED")
                ),
                name="pmexp_expired_timestamp_required",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="RENEWED",
                        renewed_at__isnull=False,
                    )
                    | ~Q(status="RENEWED")
                ),
                name="pmexp_renewed_timestamp_required",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="CANCELLED",
                        cancelled_at__isnull=False,
                    )
                    | ~Q(status="CANCELLED")
                ),
                name="pmexp_cancelled_timestamp_required",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.grace_period_ends_at:
            expiration_boundary = timezone.make_aware(
                timezone.datetime.combine(
                    self.expiration_date,
                    timezone.datetime.min.time(),
                ),
                timezone.get_current_timezone(),
            )

            if self.grace_period_ends_at < expiration_boundary:
                errors["grace_period_ends_at"] = (
                    "The grace period cannot end before the expiration date."
                )

        if self.status == self.Status.EXPIRED:
            if self.expired_at is None:
                errors["expired_at"] = (
                    "An expiration timestamp is required for an expired record."
                )

        elif self.expired_at is not None:
            errors["expired_at"] = (
                "An expiration timestamp is only valid for an expired record."
            )

        if self.status == self.Status.RENEWED:
            if self.renewed_at is None:
                errors["renewed_at"] = (
                    "A renewal timestamp is required for a renewed record."
                )

        elif self.renewed_at is not None:
            errors["renewed_at"] = (
                "A renewal timestamp is only valid for a renewed record."
            )

        if self.status == self.Status.CANCELLED:
            if self.cancelled_at is None:
                errors["cancelled_at"] = (
                    "A cancellation timestamp is required for a cancelled record."
                )

        elif self.cancelled_at is not None:
            errors["cancelled_at"] = (
                "A cancellation timestamp is only valid for a cancelled record."
            )

        if (
            self.last_notification_sent_at
            and self.notification_count == 0
        ):
            errors["notification_count"] = (
                "The notification count must be greater than zero when a "
                "notification has been sent."
            )

        if (
            self.notification_scheduled_at
            and self.status != self.Status.SCHEDULED
        ):
            errors["notification_scheduled_at"] = (
                "Notifications can only be scheduled for scheduled "
                "expiration records."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Expiration metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_scheduled(self):
        """Return whether this expiration record is still scheduled."""
        return self.status == self.Status.SCHEDULED

    @property
    def is_expired(self):
        """Return whether this expiration record has been confirmed expired."""
        return self.status == self.Status.EXPIRED

    @property
    def is_renewed(self):
        """Return whether this expiration record has been superseded by renewal."""
        return self.status == self.Status.RENEWED

    @property
    def is_cancelled(self):
        """Return whether this expiration record has been cancelled."""
        return self.status == self.Status.CANCELLED

    @property
    def has_expired(self):
        """
        Return whether the expiration date has passed.

        This property evaluates the calendar date independently of the
        lifecycle status.
        """
        return self.expiration_date < timezone.localdate()

    @property
    def is_due_for_expiration(self):
        """
        Return whether a scheduled expiration has reached its expiration date.
        """
        return self.is_scheduled and self.has_expired

    @property
    def is_within_grace_period(self):
        """
        Return whether the payment method is within its configured grace period.

        A grace period is considered active only after the expiration date
        and before its configured end timestamp.
        """
        if not self.is_scheduled or not self.grace_period_ends_at:
            return False

        now = timezone.now()

        return (
            self.has_expired
            and now <= self.grace_period_ends_at
        )

    @property
    def grace_period_has_ended(self):
        """Return whether a configured grace period has elapsed."""
        if not self.grace_period_ends_at:
            return False

        return timezone.now() > self.grace_period_ends_at

    @property
    def days_until_expiration(self):
        """
        Return the number of calendar days until expiration.

        Negative values indicate that the expiration date has passed.
        """
        return (self.expiration_date - timezone.localdate()).days

    @property
    def can_be_renewed(self):
        """Return whether this expiration record can be marked as renewed."""
        return self.status in (
            self.Status.SCHEDULED,
            self.Status.EXPIRED,
        )

    @property
    def can_be_cancelled(self):
        """Return whether this expiration record can be cancelled."""
        return self.status == self.Status.SCHEDULED

    @property
    def can_send_notification(self):
        """Return whether an expiration notification can be sent."""
        return (
            self.status == self.Status.SCHEDULED
            and self.notification_scheduled_at is not None
        )

    def mark_expired(self, *, expired_at=None):
        """
        Mark this expiration record as expired.

        The operation is only valid for a scheduled record whose expiration
        date has passed.
        """
        if not self.is_scheduled:
            raise ValidationError(
                {"status": "Only scheduled expiration records can expire."}
            )

        if not self.has_expired:
            raise ValidationError(
                {"expiration_date": "The expiration date has not yet passed."}
            )

        self.status = self.Status.EXPIRED
        self.expired_at = expired_at or timezone.now()
        self.notification_scheduled_at = None
        self.save(
            update_fields=[
                "status",
                "expired_at",
                "notification_scheduled_at",
                "updated_at",
            ]
        )

    def mark_renewed(self, *, renewed_at=None):
        """
        Mark this expiration record as superseded by a renewal.

        The record is retained for historical tracking.
        """
        if not self.can_be_renewed:
            raise ValidationError(
                {"status": "This expiration record cannot be renewed."}
            )

        self.status = self.Status.RENEWED
        self.renewed_at = renewed_at or timezone.now()
        self.expired_at = None
        self.cancelled_at = None
        self.notification_scheduled_at = None
        self.save(
            update_fields=[
                "status",
                "renewed_at",
                "expired_at",
                "cancelled_at",
                "notification_scheduled_at",
                "updated_at",
            ]
        )

    def cancel(self, *, cancelled_at=None):
        """
        Cancel a scheduled expiration record while retaining its history.
        """
        if not self.can_be_cancelled:
            raise ValidationError(
                {"status": "Only scheduled expiration records can be cancelled."}
            )

        self.status = self.Status.CANCELLED
        self.cancelled_at = cancelled_at or timezone.now()
        self.notification_scheduled_at = None
        self.save(
            update_fields=[
                "status",
                "cancelled_at",
                "notification_scheduled_at",
                "updated_at",
            ]
        )

    def schedule_notification(self, *, scheduled_at=None):
        """Record when an expiration notification is scheduled."""
        if not self.is_scheduled:
            raise ValidationError(
                {
                    "status": (
                        "Notifications can only be scheduled for "
                        "scheduled expiration records."
                    )
                }
            )

        self.notification_scheduled_at = scheduled_at or timezone.now()
        self.save(
            update_fields=[
                "notification_scheduled_at",
                "updated_at",
            ]
        )

    def record_notification_sent(self, *, sent_at=None):
        """Record a successfully sent expiration notification."""
        if not self.is_scheduled:
            raise ValidationError(
                {
                    "status": (
                        "Notifications can only be recorded for "
                        "scheduled expiration records."
                    )
                }
            )

        self.last_notification_sent_at = sent_at or timezone.now()
        self.notification_count += 1
        self.save(
            update_fields=[
                "last_notification_sent_at",
                "notification_count",
                "updated_at",
            ]
        )

    def __str__(self):
        return (
            f"Expiration for payment method {self.payment_method_id} "
            f"on {self.expiration_date} ({self.status})"
        )