from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkIntegration(models.Model):
    """
    Records an external integration configured for a payment link.

    An integration connects a payment link to an external service or
    application. Credentials and sensitive configuration should be stored
    securely outside this model, with only references or non-sensitive
    configuration metadata retained here.
    """

    class Provider(models.TextChoices):
        PAYSTACK = "paystack", "Paystack"
        FLUTTERWAVE = "flutterwave", "Flutterwave"
        STRIPE = "stripe", "Stripe"
        MONNIFY = "monnify", "Monnify"
        REMITA = "remita", "Remita"
        SQUARE = "square", "Square"
        CUSTOM = "custom", "Custom"

    class IntegrationType(models.TextChoices):
        PAYMENT_PROCESSOR = "payment_processor", "Payment Processor"
        ACCOUNTING = "accounting", "Accounting"
        CRM = "crm", "Customer Relationship Management"
        ERP = "erp", "Enterprise Resource Planning"
        NOTIFICATION = "notification", "Notification"
        ANALYTICS = "analytics", "Analytics"
        WEBHOOK = "webhook", "Webhook"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        FAILED = "failed", "Failed"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="integrations",
        help_text="Payment link associated with this integration.",
    )

    provider = models.CharField(
        max_length=50,
        choices=Provider.choices,
        db_index=True,
        help_text="External service provider used by this integration.",
    )

    integration_type = models.CharField(
        max_length=30,
        choices=IntegrationType.choices,
        default=IntegrationType.PAYMENT_PROCESSOR,
        db_index=True,
        help_text="Functional category of the external integration.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Human-readable name identifying this integration.",
    )

    external_account_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Account or merchant identifier assigned by the provider.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Provider-specific reference associated with this integration.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current operational status of this integration.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this integration is enabled for the payment link.",
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this is the primary integration for its provider.",
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive provider-specific integration configuration. "
            "Do not store plaintext credentials or secrets here."
        ),
    )

    credentials_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Reference to credentials stored in a secure secret-management "
            "system."
        ),
    )

    endpoint_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Optional external endpoint associated with this integration.",
    )

    webhook_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Optional webhook endpoint registered with the provider.",
    )

    last_verified_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when the integration was last verified.",
    )

    last_success_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the last successful integration operation.",
    )

    last_failure_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the last failed integration operation.",
    )

    last_error = models.TextField(
        blank=True,
        default="",
        help_text="Description of the most recent integration failure.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional date and time when this integration expires.",
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this integration became active.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this integration was revoked.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who configured this integration.",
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
        db_table = "finance_payment_link_integrations"

        verbose_name = "Payment Link Integration"
        verbose_name_plural = "Payment Link Integrations"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "provider"],
                name="pli_link_provider_idx",
            ),
            models.Index(
                fields=["payment_link", "status"],
                name="pli_link_status_idx",
            ),
            models.Index(
                fields=["payment_link", "integration_type"],
                name="pli_link_type_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="pli_provider_status_idx",
            ),
            models.Index(
                fields=["payment_link", "is_enabled"],
                name="pli_link_enabled_idx",
            ),
            models.Index(
                fields=["created_by_id", "created_at"],
                name="pli_creator_created_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link", "provider", "external_account_id"],
                condition=~Q(external_account_id=""),
                name="pli_link_provider_account_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="active", activated_at__isnull=False)
                    | ~Q(status="active")
                ),
                name="pli_active_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="revoked", revoked_at__isnull=False)
                    | ~Q(status="revoked")
                ),
                name="pli_revoked_requires_timestamp",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_provider_display()})"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.status == self.Status.ACTIVE and self.activated_at is None:
            errors["activated_at"] = (
                "An active integration must have an activation timestamp."
            )

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = (
                "A revoked integration must have a revocation timestamp."
            )

        if (
            self.expires_at is not None
            and self.activated_at is not None
            and self.expires_at <= self.activated_at
        ):
            errors["expires_at"] = (
                "Integration expiration must occur after activation."
            )

        if not isinstance(self.configuration, dict):
            errors["configuration"] = (
                "Integration configuration must be a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Integration metadata must be a dictionary."
            )

        if (
            self.last_success_at is not None
            and self.last_failure_at is not None
            and self.last_failure_at > self.last_success_at
            and self.status == self.Status.ACTIVE
        ):
            errors["last_failure_at"] = (
                "An active integration cannot have a failure timestamp "
                "later than its last successful operation."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        return (
            self.status == self.Status.ACTIVE
            and self.is_enabled
            and not self.is_expired
            and self.revoked_at is None
        )

    @property
    def is_expired(self) -> bool:
        return (
            self.expires_at is not None
            and timezone.now() >= self.expires_at
        )

    @property
    def is_revoked(self) -> bool:
        return (
            self.status == self.Status.REVOKED
            or self.revoked_at is not None
        )

    @property
    def has_credentials_reference(self) -> bool:
        return bool(self.credentials_reference)

    @property
    def has_external_account(self) -> bool:
        return bool(self.external_account_id)

    @property
    def has_recent_success(self) -> bool:
        return (
            self.last_success_at is not None
            and (
                self.last_failure_at is None
                or self.last_success_at >= self.last_failure_at
            )
        )

    def activate(
        self,
        *,
        activated_at=None,
        save: bool = True,
    ) -> None:
        """Activate this integration."""
        timestamp = activated_at or timezone.now()

        self.status = self.Status.ACTIVE
        self.activated_at = timestamp
        self.revoked_at = None
        self.is_enabled = True

        if save:
            self.save(
                update_fields=[
                    "status",
                    "activated_at",
                    "revoked_at",
                    "is_enabled",
                    "updated_at",
                ]
            )

    def deactivate(self, *, save: bool = True) -> None:
        """Disable this integration without revoking its configuration."""
        self.is_enabled = False

        if save:
            self.save(
                update_fields=[
                    "is_enabled",
                    "updated_at",
                ]
            )

    def revoke(
        self,
        *,
        revoked_at=None,
        save: bool = True,
    ) -> None:
        """Revoke this integration."""
        self.status = self.Status.REVOKED
        self.revoked_at = revoked_at or timezone.now()
        self.is_enabled = False

        if save:
            self.save(
                update_fields=[
                    "status",
                    "revoked_at",
                    "is_enabled",
                    "updated_at",
                ]
            )

    def record_success(
        self,
        *,
        occurred_at=None,
        save: bool = True,
    ) -> None:
        """Record a successful integration operation."""
        self.last_success_at = occurred_at or timezone.now()
        self.last_error = ""

        if save:
            self.save(
                update_fields=[
                    "last_success_at",
                    "last_error",
                    "updated_at",
                ]
            )

    def record_failure(
        self,
        error: str,
        *,
        occurred_at=None,
        save: bool = True,
    ) -> None:
        """Record a failed integration operation."""
        self.last_failure_at = occurred_at or timezone.now()
        self.last_error = str(error)

        if save:
            self.save(
                update_fields=[
                    "last_failure_at",
                    "last_error",
                    "updated_at",
                ]
            )

    def mark_verified(
        self,
        *,
        verified_at=None,
        save: bool = True,
    ) -> None:
        """Record successful verification of the external integration."""
        self.last_verified_at = verified_at or timezone.now()

        if save:
            self.save(
                update_fields=[
                    "last_verified_at",
                    "updated_at",
                ]
            )