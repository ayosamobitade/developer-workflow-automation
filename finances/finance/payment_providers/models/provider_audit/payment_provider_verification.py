import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderVerification(models.Model):
    """
    Records verification activities and outcomes for an external payment
    provider, including identity, business, compliance, technical, and
    operational verification.
    """

    class VerificationType(models.TextChoices):
        IDENTITY = "identity", _("Identity Verification")
        BUSINESS = "business", _("Business Verification")
        COMPLIANCE = "compliance", _("Compliance Verification")
        BANK_ACCOUNT = "bank_account", _("Bank Account Verification")
        TECHNICAL = "technical", _("Technical Verification")
        INTEGRATION = "integration", _("Integration Verification")
        SECURITY = "security", _("Security Verification")
        OPERATIONAL = "operational", _("Operational Verification")
        OTHER = "other", _("Other Verification")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        IN_PROGRESS = "in_progress", _("In Progress")
        VERIFIED = "verified", _("Verified")
        REJECTED = "rejected", _("Rejected")
        FAILED = "failed", _("Failed")
        EXPIRED = "expired", _("Expired")
        REQUIRES_REVIEW = "requires_review", _("Requires Review")
        CANCELLED = "cancelled", _("Cancelled")

    class Environment(models.TextChoices):
        TEST = "test", _("Test")
        LIVE = "live", _("Live")
        BOTH = "both", _("Both")
        UNKNOWN = "unknown", _("Unknown")

    class VerificationMethod(models.TextChoices):
        AUTOMATED = "automated", _("Automated")
        MANUAL = "manual", _("Manual")
        DOCUMENT_REVIEW = "document_review", _("Document Review")
        API_CHECK = "api_check", _("API Check")
        EXTERNAL_AUDIT = "external_audit", _("External Audit")
        OTHER = "other", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="verification_records",
        help_text=_("Payment provider associated with this verification."),
    )

    verification_type = models.CharField(
        max_length=30,
        choices=VerificationType.choices,
        db_index=True,
        help_text=_("Category of verification being performed."),
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Current outcome or progress of the verification."),
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
        help_text=_("Provider environment covered by this verification."),
    )

    verification_method = models.CharField(
        max_length=30,
        choices=VerificationMethod.choices,
        default=VerificationMethod.MANUAL,
        help_text=_("Method used to perform the verification."),
    )

    reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("External or internal verification reference."),
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Short descriptive name for the verification."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Details about the verification and its scope."),
    )

    requirements = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Verification requirements or criteria."),
    )

    evidence = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Non-sensitive evidence and references supporting the verification."),
    )

    result = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Structured verification outcome and findings."),
    )

    failure_reason = models.TextField(
        blank=True,
        help_text=_("Explanation of a failed or rejected verification."),
    )

    reviewer = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Name or identifier of the person or system that reviewed the verification."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("System, service, or external source that initiated the verification."),
    )

    score = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Optional verification score between 0 and 100."),
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Time when verification processing started."),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Time when verification processing completed."),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Time after which the verification result expires."),
    )

    next_review_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Scheduled time for the next verification review."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this verification record is active."),
    )

    is_required = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this verification is required for provider operation."),
    )

    is_current = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this is the current verification record for its scope."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive verification metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Verification")
        verbose_name_plural = _("Payment Provider Verifications")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider", "verification_type", "status"],
                name="ppv_provider_type_status_idx",
            ),
            models.Index(
                fields=["provider", "environment", "is_current"],
                name="ppv_provider_env_current_idx",
            ),
            models.Index(
                fields=["status", "is_active", "-created_at"],
                name="ppv_status_active_created_idx",
            ),
            models.Index(
                fields=["verification_type", "is_required", "is_active"],
                name="ppv_type_required_active_idx",
            ),
            models.Index(
                fields=["expires_at", "status"],
                name="ppv_expiry_status_idx",
            ),
            models.Index(
                fields=["next_review_at", "is_active"],
                name="ppv_review_active_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(score__isnull=True)
                    | (Q(score__gte=0) & Q(score__lte=100))
                ),
                name="ppv_score_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("started_at"))
                ),
                name="ppv_completion_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(expires_at__isnull=True)
                    | Q(expires_at__gte=models.F("started_at"))
                ),
                name="ppv_expiry_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status__in=[
                        "pending",
                        "in_progress",
                        "requires_review",
                        "cancelled",
                    ])
                    | Q(completed_at__isnull=False)
                ),
                name="ppv_terminal_status_completed",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_current=False)
                    | Q(is_active=True)
                ),
                name="ppv_current_must_be_active",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_verification_type_display()
        return f"{self.provider_id}: {label} ({self.status})"

    def clean(self):
        super().clean()
        errors = {}

        text_fields = (
            "name",
            "reference",
            "description",
            "failure_reason",
            "reviewer",
            "source",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, value.strip())

        dictionary_fields = (
            "requirements",
            "evidence",
            "result",
            "metadata",
        )

        for field_name in dictionary_fields:
            value = getattr(self, field_name)
            if value is None:
                setattr(self, field_name, {})
            elif not isinstance(value, dict):
                errors[field_name] = _("This field must be a dictionary.")

        if self.score is not None and not 0 <= self.score <= 100:
            errors["score"] = _("Verification score must be between 0 and 100.")

        if self.started_at and self.completed_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = _(
                    "Completion time cannot precede the start time."
                )

        if self.started_at and self.expires_at:
            if self.expires_at < self.started_at:
                errors["expires_at"] = _(
                    "Expiry time cannot precede the start time."
                )

        completed_statuses = {
            self.Status.VERIFIED,
            self.Status.REJECTED,
            self.Status.FAILED,
            self.Status.EXPIRED,
        }

        if self.status in completed_statuses and self.completed_at is None:
            errors["completed_at"] = _(
                "A completed verification status requires a completion time."
            )

        if (
            self.status == self.Status.IN_PROGRESS
            and self.started_at is None
        ):
            errors["started_at"] = _(
                "An in-progress verification requires a start time."
            )

        if self.is_current and not self.is_active:
            errors["is_current"] = _(
                "A current verification must be active."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        text_fields = (
            "name",
            "reference",
            "description",
            "failure_reason",
            "reviewer",
            "source",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, value.strip())

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_verified(self):
        return self.status == self.Status.VERIFIED

    @property
    def is_completed(self):
        return self.completed_at is not None

    @property
    def is_expired(self):
        if self.status == self.Status.EXPIRED:
            return True

        return (
            self.expires_at is not None
            and self.expires_at <= timezone.now()
        )

    @property
    def duration_seconds(self):
        if self.started_at is None:
            return None

        end_time = self.completed_at or timezone.now()
        return max(0, int((end_time - self.started_at).total_seconds()))

    @property
    def requires_attention(self):
        return self.status in {
            self.Status.REQUIRES_REVIEW,
            self.Status.FAILED,
            self.Status.REJECTED,
            self.Status.EXPIRED,
        }

    @property
    def is_successful(self):
        return self.status == self.Status.VERIFIED and not self.is_expired