from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkWebhook(models.Model):
    """
    Records webhook endpoints and delivery activity for payment link integrations.

    Sensitive signing secrets must be stored in secure external storage. This
    model retains only a reference to the secret, together with non-sensitive
    endpoint configuration and delivery statistics.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        FAILED = "failed", "Failed"
        REVOKED = "revoked", "Revoked"

    class EventType(models.TextChoices):
        PAYMENT_CREATED = "payment.created", "Payment Created"
        PAYMENT_PENDING = "payment.pending", "Payment Pending"
        PAYMENT_SUCCESSFUL = "payment.successful", "Payment Successful"
        PAYMENT_FAILED = "payment.failed", "Payment Failed"
        PAYMENT_CANCELLED = "payment.cancelled", "Payment Cancelled"
        PAYMENT_REFUNDED = "payment.refunded", "Payment Refunded"
        PAYMENT_EXPIRED = "payment.expired", "Payment Expired"
        CHECKOUT_COMPLETED = "checkout.completed", "Checkout Completed"
        CHECKOUT_EXPIRED = "checkout.expired", "Checkout Expired"
        LINK_CREATED = "payment_link.created", "Payment Link Created"
        LINK_UPDATED = "payment_link.updated", "Payment Link Updated"
        LINK_DISABLED = "payment_link.disabled", "Payment Link Disabled"
        CUSTOM = "custom", "Custom"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    integration = models.ForeignKey(
        "payment_links.PaymentLinkIntegration",
        on_delete=models.CASCADE,
        related_name="webhooks",
        help_text="Integration responsible for this webhook endpoint.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Human-readable name identifying this webhook.",
    )

    endpoint_url = models.URLField(
        max_length=2048,
        help_text="Endpoint that receives webhook requests.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current operational status of this webhook.",
    )

    event_types = models.JSONField(
        default=list,
        blank=True,
        help_text="List of provider events subscribed to by this webhook.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether webhook delivery is enabled.",
    )

    signing_secret_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Reference to a signing secret stored in secure external storage. "
            "Never store the plaintext secret here."
        ),
    )

    headers = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive HTTP headers sent with webhook requests. "
            "Do not store credentials or secrets here."
        ),
    )

    timeout_seconds = models.PositiveSmallIntegerField(
        default=10,
        help_text="Maximum duration in seconds allowed for a webhook request.",
    )

    max_retries = models.PositiveSmallIntegerField(
        default=5,
        help_text="Maximum number of delivery retry attempts.",
    )

    retry_interval_seconds = models.PositiveIntegerField(
        default=60,
        help_text="Base interval in seconds between delivery retry attempts.",
    )

    last_triggered_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when this webhook was most recently triggered.",
    )

    last_success_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the most recent successful delivery.",
    )

    last_failure_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the most recent failed delivery.",
    )

    last_http_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="HTTP status code returned by the most recent delivery.",
    )

    last_error = models.TextField(
        blank=True,
        default="",
        help_text="Description of the most recent webhook delivery failure.",
    )

    failure_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of recorded failed delivery attempts.",
    )

    success_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of successful webhook deliveries.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional date and time when this webhook expires.",
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this webhook became active.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this webhook was revoked.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who configured this webhook.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured application-specific webhook metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_webhooks"

        verbose_name = "Payment Link Webhook"
        verbose_name_plural = "Payment Link Webhooks"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["integration", "status"],
                name="plw_integration_status_idx",
            ),
            models.Index(
                fields=["integration", "is_enabled"],
                name="plw_integration_enabled_idx",
            ),
            models.Index(
                fields=["status", "last_triggered_at"],
                name="plw_status_triggered_idx",
            ),
            models.Index(
                fields=["created_by_id", "created_at"],
                name="plw_creator_created_idx",
            ),
            models.Index(
                fields=["expires_at", "status"],
                name="plw_expires_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status="active", activated_at__isnull=False)
                    | ~Q(status="active")
                ),
                name="plw_active_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="revoked", revoked_at__isnull=False)
                    | ~Q(status="revoked")
                ),
                name="plw_revoked_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=Q(timeout_seconds__gt=0),
                name="plw_timeout_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.integration.name})"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not isinstance(self.event_types, list):
            errors["event_types"] = (
                "Webhook event subscriptions must be provided as a list."
            )
        elif any(
            not isinstance(event_type, str) or not event_type.strip()
            for event_type in self.event_types
        ):
            errors["event_types"] = (
                "Each subscribed webhook event must be a non-empty string."
            )
        elif len(self.event_types) != len(set(self.event_types)):
            errors["event_types"] = (
                "Webhook event subscriptions must not contain duplicates."
            )

        if not isinstance(self.headers, dict):
            errors["headers"] = (
                "Webhook headers must be provided as a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Webhook metadata must be provided as a dictionary."
            )

        if self.timeout_seconds <= 0:
            errors["timeout_seconds"] = (
                "Webhook request timeout must be greater than zero."
            )

        if (
            self.expires_at is not None
            and self.activated_at is not None
            and self.expires_at <= self.activated_at
        ):
            errors["expires_at"] = (
                "Webhook expiration must occur after activation."
            )

        if self.status == self.Status.ACTIVE and self.activated_at is None:
            errors["activated_at"] = (
                "An active webhook must have an activation timestamp."
            )

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = (
                "A revoked webhook must have a revocation timestamp."
            )

        if (
            self.last_success_at is not None
            and self.last_failure_at is not None
            and self.last_failure_at > self.last_success_at
            and self.status == self.Status.ACTIVE
        ):
            errors["last_failure_at"] = (
                "An active webhook cannot have a failure timestamp later "
                "than its last successful delivery."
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
            and self.integration.is_active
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
    def has_signing_secret_reference(self) -> bool:
        return bool(self.signing_secret_reference)

    @property
    def has_recent_success(self) -> bool:
        return (
            self.last_success_at is not None
            and (
                self.last_failure_at is None
                or self.last_success_at >= self.last_failure_at
            )
        )

    @property
    def has_subscriptions(self) -> bool:
        return bool(self.event_types)

    def subscribes_to(self, event_type: str) -> bool:
        return (
            event_type in self.event_types
            or self.EventType.CUSTOM in self.event_types
        )

    def activate(
        self,
        *,
        activated_at=None,
        save: bool = True,
    ) -> None:
        """Activate this webhook and clear any previous revocation timestamp."""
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
        """Disable webhook delivery without revoking its configuration."""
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
        """Revoke this webhook and disable delivery."""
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
        http_status_code: int | None = None,
        save: bool = True,
    ) -> None:
        """Record a successful webhook delivery."""
        timestamp = occurred_at or timezone.now()

        self.last_triggered_at = timestamp
        self.last_success_at = timestamp
        self.last_http_status_code = http_status_code
        self.last_error = ""
        self.success_count += 1

        if save:
            self.save(
                update_fields=[
                    "last_triggered_at",
                    "last_success_at",
                    "last_http_status_code",
                    "last_error",
                    "success_count",
                    "updated_at",
                ]
            )

    def record_failure(
        self,
        error: str,
        *,
        occurred_at=None,
        http_status_code: int | None = None,
        save: bool = True,
    ) -> None:
        """Record a failed webhook delivery attempt."""
        timestamp = occurred_at or timezone.now()

        self.last_triggered_at = timestamp
        self.last_failure_at = timestamp
        self.last_http_status_code = http_status_code
        self.last_error = str(error)
        self.failure_count += 1

        if save:
            self.save(
                update_fields=[
                    "last_triggered_at",
                    "last_failure_at",
                    "last_http_status_code",
                    "last_error",
                    "failure_count",
                    "updated_at",
                ]
            )

    def reset_failure_count(self, *, save: bool = True) -> None:
        """Reset the accumulated delivery failure count."""
        self.failure_count = 0

        if save:
            self.save(
                update_fields=[
                    "failure_count",
                    "updated_at",
                ]
            )