import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .payment_provider_account import PaymentProviderAccount


class PaymentProviderAccountVerification(models.Model):
    """
    Tracks verification requests and outcomes for payment provider accounts.

    Each record represents an individual verification process. Multiple
    verification records may exist for an account to preserve its verification
    history across renewals, rechecks, and failed attempts.

    Sensitive credentials, access tokens, full identity documents, and other
    confidential evidence must not be stored in metadata or evidence references.
    Store references to securely managed evidence instead.
    """

    class VerificationType(models.TextChoices):
        BUSINESS = "business", "Business Verification"
        IDENTITY = "identity", "Identity Verification"
        BANK_ACCOUNT = "bank_account", "Bank Account Verification"
        OWNERSHIP = "ownership", "Ownership Verification"
        ADDRESS = "address", "Address Verification"
        TAX = "tax", "Tax Verification"
        COMPLIANCE = "compliance", "Compliance Verification"
        DOCUMENT = "document", "Document Verification"
        OTHER = "other", "Other Verification"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_PROGRESS = "in_progress", "In Progress"
        REQUIRES_INFORMATION = "requires_information", "Requires Information"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"
        FAILED = "failed", "Failed"

    class VerificationMethod(models.TextChoices):
        PROVIDER_API = "provider_api", "Provider API"
        PROVIDER_DASHBOARD = "provider_dashboard", "Provider Dashboard"
        MANUAL_REVIEW = "manual_review", "Manual Review"
        DOCUMENT_UPLOAD = "document_upload", "Document Upload"
        BANK_TRANSFER = "bank_transfer", "Bank Transfer"
        MICRO_DEPOSIT = "micro_deposit", "Micro Deposit"
        AUTOMATED = "automated", "Automated"
        OTHER = "other", "Other"

    class InitiatedBy(models.TextChoices):
        USER = "user", "User"
        ADMIN = "admin", "Administrator"
        SYSTEM = "system", "System"
        PROVIDER = "provider", "Payment Provider"
        AUTOMATION = "automation", "Automation"

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # ------------------------------------------------------------------
    # Account relationship
    # ------------------------------------------------------------------

    payment_provider_account = models.ForeignKey(
        PaymentProviderAccount,
        on_delete=models.CASCADE,
        related_name="verifications",
        help_text="Payment provider account undergoing verification.",
    )

    # ------------------------------------------------------------------
    # Verification classification
    # ------------------------------------------------------------------

    verification_type = models.CharField(
        max_length=30,
        choices=VerificationType.choices,
        db_index=True,
        help_text="Category of verification being performed.",
    )

    verification_method = models.CharField(
        max_length=30,
        choices=VerificationMethod.choices,
        default=VerificationMethod.PROVIDER_API,
        help_text="Method used to perform the verification.",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current outcome or lifecycle state of this verification.",
    )

    # ------------------------------------------------------------------
    # Provider and external references
    # ------------------------------------------------------------------

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Verification identifier assigned by the payment provider "
            "or external verification service."
        ),
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Additional provider-specific reference associated with "
            "the verification."
        ),
    )

    # ------------------------------------------------------------------
    # Verification details
    # ------------------------------------------------------------------

    title = models.CharField(
        max_length=150,
        blank=True,
        help_text="Short descriptive title for the verification request.",
    )

    description = models.TextField(
        blank=True,
        help_text="Description of the verification requirement or process.",
    )

    rejection_reason = models.TextField(
        blank=True,
        help_text="Explanation supplied when the verification is rejected.",
    )

    failure_reason = models.TextField(
        blank=True,
        help_text="Explanation of a technical or operational verification failure.",
    )

    information_requested = models.TextField(
        blank=True,
        help_text=(
            "Description of additional information or documentation "
            "required to continue verification."
        ),
    )

    # ------------------------------------------------------------------
    # Evidence references
    # ------------------------------------------------------------------

    evidence_reference = models.CharField(
        max_length=500,
        blank=True,
        help_text=(
            "Secure reference to the primary verification evidence. "
            "Do not store document contents or credentials here."
        ),
    )

    evidence_references = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "List of secure references to supporting verification evidence. "
            "Do not store document contents, credentials, or access tokens."
        ),
    )

    # ------------------------------------------------------------------
    # Actor information
    # ------------------------------------------------------------------

    initiated_by = models.CharField(
        max_length=20,
        choices=InitiatedBy.choices,
        default=InitiatedBy.SYSTEM,
        db_index=True,
        help_text="Origin of the verification request.",
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="requested_payment_provider_account_verifications",
        help_text="User who initiated the verification, when applicable.",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_payment_provider_account_verifications",
        help_text="User responsible for the manual verification decision.",
    )

    # ------------------------------------------------------------------
    # Verification result
    # ------------------------------------------------------------------

    result = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Structured, non-sensitive verification result returned by "
            "the provider or verification process."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive verification information. "
            "Never store credentials, API secrets, or access tokens."
        ),
    )

    # ------------------------------------------------------------------
    # Verification lifecycle timestamps
    # ------------------------------------------------------------------

    requested_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time the verification was requested.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time verification processing began.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time the verification reached a final outcome.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time after which this verification is no longer valid.",
    )

    # ------------------------------------------------------------------
    # Audit timestamps
    # ------------------------------------------------------------------

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ------------------------------------------------------------------
    # Model configuration
    # ------------------------------------------------------------------

    class Meta:
        db_table = "payment_provider_account_verification"

        ordering = [
            "-requested_at",
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "payment_provider_account",
                    "-requested_at",
                ],
                name="ppav_account_requested_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider_account",
                    "status",
                ],
                name="ppav_account_status_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider_account",
                    "verification_type",
                ],
                name="ppav_account_type_idx",
            ),
            models.Index(
                fields=[
                    "verification_type",
                    "status",
                ],
                name="ppav_type_status_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "expires_at",
                ],
                name="ppav_status_expires_idx",
            ),
            models.Index(
                fields=[
                    "external_reference",
                    "verification_type",
                ],
                name="ppav_external_type_idx",
            ),
            models.Index(
                fields=[
                    "requested_by",
                    "-requested_at",
                ],
                name="ppav_requester_date_idx",
            ),
            models.Index(
                fields=[
                    "reviewed_by",
                    "-completed_at",
                ],
                name="ppav_reviewer_date_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=~Q(verification_type=""),
                name="ppav_type_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(status=""),
                name="ppav_status_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(verification_method=""),
                name="ppav_method_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(started_at__gte=models.F("requested_at"))
                ),
                name="ppav_started_after_requested",
            ),
            models.CheckConstraint(
                condition=(
                    Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("requested_at"))
                ),
                name="ppav_completed_after_requested",
            ),
            models.CheckConstraint(
                condition=(
                    Q(expires_at__isnull=True)
                    | Q(expires_at__gt=models.F("requested_at"))
                ),
                name="ppav_expiry_after_requested",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status__in=[
                            Status.APPROVED,
                            Status.REJECTED,
                            Status.EXPIRED,
                            Status.CANCELLED,
                            Status.FAILED,
                        ],
                        completed_at__isnull=False,
                    )
                    | Q(
                        status__in=[
                            Status.PENDING,
                            Status.IN_PROGRESS,
                            Status.REQUIRES_INFORMATION,
                        ],
                        completed_at__isnull=True,
                    )
                ),
                name="ppav_completion_matches_status",
            ),
        ]

        verbose_name = "Payment Provider Account Verification"
        verbose_name_plural = "Payment Provider Account Verifications"

    # ------------------------------------------------------------------
    # Representation
    # ------------------------------------------------------------------

    def __str__(self):
        return (
            f"{self.payment_provider_account.account_name}: "
            f"{self.get_verification_type_display()} "
            f"({self.get_status_display()})"
        )

    # ------------------------------------------------------------------
    # Convenience properties
    # ------------------------------------------------------------------

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING

    @property
    def is_in_progress(self):
        return self.status == self.Status.IN_PROGRESS

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED

    @property
    def is_rejected(self):
        return self.status == self.Status.REJECTED

    @property
    def is_terminal(self):
        return self.status in {
            self.Status.APPROVED,
            self.Status.REJECTED,
            self.Status.EXPIRED,
            self.Status.CANCELLED,
            self.Status.FAILED,
        }

    @property
    def is_expired(self):
        return bool(
            self.expires_at
            and self.expires_at <= timezone.now()
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate verification classification, lifecycle, and audit details.
        """

        super().clean()

        errors = {}

        valid_types = set(self.VerificationType.values)
        valid_methods = set(self.VerificationMethod.values)
        valid_statuses = set(self.Status.values)
        valid_initiators = set(self.InitiatedBy.values)

        if self.verification_type and self.verification_type not in valid_types:
            errors["verification_type"] = (
                "The selected verification type is invalid."
            )

        if self.verification_method and self.verification_method not in valid_methods:
            errors["verification_method"] = (
                "The selected verification method is invalid."
            )

        if self.status and self.status not in valid_statuses:
            errors["status"] = "The selected verification status is invalid."

        if self.initiated_by and self.initiated_by not in valid_initiators:
            errors["initiated_by"] = (
                "The selected verification initiator is invalid."
            )

        if self.result is not None and not isinstance(self.result, dict):
            errors["result"] = "The verification result must be a JSON object."

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.evidence_references is not None and not isinstance(
            self.evidence_references,
            list,
        ):
            errors["evidence_references"] = (
                "Evidence references must be a JSON list."
            )

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self.provider_reference:
            self.provider_reference = self.provider_reference.strip()

        if self.evidence_reference:
            self.evidence_reference = self.evidence_reference.strip()

        if self.title:
            self.title = self.title.strip()

        if self.description:
            self.description = self.description.strip()

        if self.rejection_reason:
            self.rejection_reason = self.rejection_reason.strip()

        if self.failure_reason:
            self.failure_reason = self.failure_reason.strip()

        if self.information_requested:
            self.information_requested = self.information_requested.strip()

        if self.status == self.Status.IN_PROGRESS and not self.started_at:
            errors["started_at"] = (
                "An in-progress verification must have a start timestamp."
            )

        terminal_statuses = {
            self.Status.APPROVED,
            self.Status.REJECTED,
            self.Status.EXPIRED,
            self.Status.CANCELLED,
            self.Status.FAILED,
        }

        if self.status in terminal_statuses and not self.completed_at:
            errors["completed_at"] = (
                "A completed verification must have a completion timestamp."
            )

        if self.status not in terminal_statuses and self.completed_at:
            errors["completed_at"] = (
                "A non-terminal verification cannot have a completion timestamp."
            )

        if self.status == self.Status.REJECTED and not self.rejection_reason:
            errors["rejection_reason"] = (
                "A rejection reason is required for rejected verifications."
            )

        if self.status == self.Status.FAILED and not self.failure_reason:
            errors["failure_reason"] = (
                "A failure reason is required for failed verifications."
            )

        if (
            self.status == self.Status.REQUIRES_INFORMATION
            and not self.information_requested
        ):
            errors["information_requested"] = (
                "Specify the additional information required."
            )

        if self.started_at and self.requested_at:
            if self.started_at < self.requested_at:
                errors["started_at"] = (
                    "The verification cannot start before it was requested."
                )

        if self.completed_at and self.requested_at:
            if self.completed_at < self.requested_at:
                errors["completed_at"] = (
                    "The verification cannot complete before it was requested."
                )

        if self.started_at and self.completed_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = (
                    "The verification cannot complete before it starts."
                )

        if self.expires_at and self.requested_at:
            if self.expires_at <= self.requested_at:
                errors["expires_at"] = (
                    "The expiration timestamp must be after the request timestamp."
                )

        now = timezone.now()

        for field in (
            "requested_at",
            "started_at",
            "completed_at",
        ):
            value = getattr(self, field, None)

            if value and value > now:
                errors[field] = (
                    "Verification lifecycle timestamps cannot be in the future."
                )

        if (
            self.status == self.Status.APPROVED
            and self.expires_at
            and self.expires_at <= now
        ):
            errors["status"] = (
                "An expired verification cannot have an approved status."
            )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize and validate verification information before persistence.
        """

        for field in (
            "external_reference",
            "provider_reference",
            "evidence_reference",
            "title",
            "description",
            "rejection_reason",
            "failure_reason",
            "information_requested",
        ):
            value = getattr(self, field, None)

            if value:
                setattr(self, field, value.strip())

        self.full_clean()

        super().save(*args, **kwargs)