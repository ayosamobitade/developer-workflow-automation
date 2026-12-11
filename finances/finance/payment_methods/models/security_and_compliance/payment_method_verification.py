import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentMethodVerification(models.Model):
    """
    Stores verification records for canonical payment methods.

    This model represents the shared verification lifecycle across payment
    method types. Instrument-specific verification evidence and attributes
    belong in their respective domain models.

    Individual verification attempts and security events are tracked by their
    dedicated models. Provider credentials, authentication secrets, PINs,
    passwords, and raw sensitive instrument data must never be stored here.
    """

    class VerificationType(models.TextChoices):
        OWNERSHIP = "OWNERSHIP", "Ownership"
        IDENTITY = "IDENTITY", "Identity"
        BANK_ACCOUNT = "BANK_ACCOUNT", "Bank Account"
        CARD = "CARD", "Card"
        PROVIDER = "PROVIDER", "Provider"
        MANUAL = "MANUAL", "Manual"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        VERIFIED = "VERIFIED", "Verified"
        FAILED = "FAILED", "Failed"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="verification_records",
        help_text="Canonical payment method undergoing verification.",
    )

    verification_type = models.CharField(
        max_length=20,
        choices=VerificationType.choices,
        default=VerificationType.OTHER,
        db_index=True,
        help_text="Category of verification performed.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current outcome or lifecycle state of this verification.",
    )

    provider_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Name of the external verification provider, if applicable.",
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-secret reference supplied by the verification provider.",
    )

    verification_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Internal reference identifying this verification workflow.",
    )

    initiated_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time this verification workflow was initiated.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the verification reached a terminal outcome.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional date and time after which verification is no longer valid.",
    )

    failure_reason = models.TextField(
        blank=True,
        help_text="Non-sensitive explanation of why verification failed or was rejected.",
    )

    rejection_reason = models.TextField(
        blank=True,
        help_text="Non-sensitive explanation supplied when verification is rejected.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive verification context. Do not store "
            "provider credentials, authentication secrets, or raw instrument data."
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
        db_table = "finance_payment_method_verifications"
        verbose_name = "Payment Method Verification"
        verbose_name_plural = "Payment Method Verifications"
        ordering = ("-initiated_at", "-created_at")
        indexes = [
            models.Index(
                fields=["payment_method", "status"],
                name="pmv_method_status_idx",
            ),
            models.Index(
                fields=["payment_method", "verification_type"],
                name="pmv_method_type_idx",
            ),
            models.Index(
                fields=["status", "initiated_at"],
                name="pmv_status_initiated_idx",
            ),
            models.Index(
                fields=["verification_type", "completed_at"],
                name="pmv_type_completed_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("initiated_at"))
                ),
                name="pmv_completed_after_initiated",
            ),
            models.CheckConstraint(
                condition=(
                    Q(expires_at__isnull=True)
                    | Q(expires_at__gte=models.F("initiated_at"))
                ),
                name="pmv_expiry_after_initiated",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status__in=[
                            Status.PENDING,
                            Status.IN_PROGRESS,
                        ],
                        completed_at__isnull=True,
                    )
                    | Q(
                        status__in=[
                            Status.VERIFIED,
                            Status.FAILED,
                            Status.REJECTED,
                            Status.EXPIRED,
                            Status.CANCELLED,
                        ],
                        completed_at__isnull=False,
                    )
                ),
                name="pmv_terminal_status_has_completion",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=Status.FAILED, failure_reason__gt="")
                    | ~Q(status=Status.FAILED)
                ),
                name="pmv_failed_has_reason",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=Status.REJECTED, rejection_reason__gt="")
                    | ~Q(status=Status.REJECTED)
                ),
                name="pmv_rejected_has_reason",
            ),
        ]

    TERMINAL_STATUSES = {
        Status.VERIFIED,
        Status.FAILED,
        Status.REJECTED,
        Status.EXPIRED,
        Status.CANCELLED,
    }

    def clean(self):
        super().clean()

        errors = {}

        self.provider_name = (self.provider_name or "").strip()
        self.provider_reference = (self.provider_reference or "").strip()
        self.verification_reference = (
            self.verification_reference or ""
        ).strip()
        self.failure_reason = (self.failure_reason or "").strip()
        self.rejection_reason = (self.rejection_reason or "").strip()

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Verification metadata must be a dictionary."
            )

        if self.completed_at and self.initiated_at:
            if self.completed_at < self.initiated_at:
                errors["completed_at"] = (
                    "Completion time cannot precede initiation time."
                )

        if self.expires_at and self.initiated_at:
            if self.expires_at < self.initiated_at:
                errors["expires_at"] = (
                    "Expiration time cannot precede initiation time."
                )

        if self.status in {
            self.Status.PENDING,
            self.Status.IN_PROGRESS,
        } and self.completed_at is not None:
            errors["completed_at"] = (
                "An incomplete verification cannot have a completion time."
            )

        if self.status in self.TERMINAL_STATUSES:
            if self.completed_at is None:
                errors["completed_at"] = (
                    "A completed verification must have a completion time."
                )

        if self.status == self.Status.FAILED and not self.failure_reason:
            errors["failure_reason"] = (
                "A failure reason is required for failed verification."
            )

        if self.status == self.Status.REJECTED and not self.rejection_reason:
            errors["rejection_reason"] = (
                "A rejection reason is required for rejected verification."
            )

        if self.status == self.Status.VERIFIED:
            if self.failure_reason or self.rejection_reason:
                errors["status"] = (
                    "A verified record cannot contain failure or rejection reasons."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.provider_name = (self.provider_name or "").strip()
        self.provider_reference = (self.provider_reference or "").strip()
        self.verification_reference = (
            self.verification_reference or ""
        ).strip()
        self.failure_reason = (self.failure_reason or "").strip()
        self.rejection_reason = (self.rejection_reason or "").strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_terminal(self):
        """Return whether this verification has reached a final outcome."""
        return self.status in self.TERMINAL_STATUSES

    @property
    def is_successful(self):
        """Return whether verification completed successfully."""
        return self.status == self.Status.VERIFIED

    @property
    def is_pending(self):
        """Return whether verification is waiting to be processed."""
        return self.status == self.Status.PENDING

    @property
    def is_in_progress(self):
        """Return whether verification is currently being processed."""
        return self.status == self.Status.IN_PROGRESS

    @property
    def is_expired(self):
        """Return whether the verification has passed its expiry time."""
        return bool(
            self.expires_at
            and self.expires_at <= timezone.now()
        )

    def __str__(self):
        return (
            f"{self.get_verification_type_display()} verification "
            f"for payment method {self.payment_method_id} "
            f"({self.get_status_display()})"
        )