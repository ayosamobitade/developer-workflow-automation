from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkNotificationConfiguration(models.Model):
    """
    Stores notification preferences and delivery configuration for a payment
    link.

    This model contains configuration only. Individual notification delivery
    attempts and their outcomes are recorded by PaymentLinkNotificationLog.
    Sensitive credentials must be stored in secure external storage and
    referenced here rather than persisted as plaintext.
    """

    class NotificationChannel(models.TextChoices):
        EMAIL = "email", "Email"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        WEBHOOK = "webhook", "Webhook"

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

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        PAUSED = "paused", "Paused"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="notification_configurations",
        help_text="Payment link whose notification preferences are configured.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Human-readable name identifying this notification configuration.",
    )

    channel = models.CharField(
        max_length=20,
        choices=NotificationChannel.choices,
        db_index=True,
        help_text="Delivery channel used for notifications.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Current operational status of this configuration.",
    )

    event_types = models.JSONField(
        default=list,
        blank=True,
        help_text="List of payment-link events that trigger notifications.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether notifications can be delivered using this configuration.",
    )

    recipient = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Notification destination, such as an email address, phone number, "
            "or webhook endpoint identifier."
        ),
    )

    recipient_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Reference to a recipient or destination stored in an external "
            "secure service."
        ),
    )

    template_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="Optional reference to the notification template to use.",
    )

    provider = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional notification delivery provider identifier.",
    )

    provider_configuration_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Reference to provider credentials or configuration stored "
            "securely outside this model."
        ),
    )

    locale = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Optional locale used to render notification content.",
    )

    timezone_name = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Optional IANA timezone name for scheduled notifications.",
    )

    settings = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive channel-specific notification settings.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured application-specific configuration metadata.",
    )

    max_retries = models.PositiveSmallIntegerField(
        default=3,
        help_text="Maximum number of retry attempts for failed notification delivery.",
    )

    retry_interval_seconds = models.PositiveIntegerField(
        default=60,
        help_text="Base interval in seconds between notification retry attempts.",
    )

    last_triggered_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when this configuration was most recently triggered.",
    )

    last_success_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the most recent successful notification delivery.",
    )

    last_failure_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time of the most recent failed notification delivery.",
    )

    last_error = models.TextField(
        blank=True,
        default="",
        help_text="Description of the most recent notification delivery failure.",
    )

    success_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of successful notification deliveries.",
    )

    failure_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of failed notification delivery attempts.",
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional date and time when this configuration becomes effective.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional date and time when this configuration expires.",
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this configuration was activated.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this configuration was revoked.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who created this notification configuration.",
    )

    updated_by_id = models.UUIDField(
        null=True,
        blank=True,
        help_text="UUID of the user who most recently updated this configuration.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_notification_configurations"

        verbose_name = "Payment Link Notification Configuration"
        verbose_name_plural = "Payment Link Notification Configurations"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "channel"],
                name="plnc_link_channel_idx",
            ),
            models.Index(
                fields=["payment_link", "status"],
                name="plnc_link_status_idx",
            ),
            models.Index(
                fields=["payment_link", "is_enabled"],
                name="plnc_link_enabled_idx",
            ),
            models.Index(
                fields=["channel", "status"],
                name="plnc_channel_status_idx",
            ),
            models.Index(
                fields=["created_by_id", "created_at"],
                name="plnc_creator_created_idx",
            ),
            models.Index(
                fields=["expires_at", "status"],
                name="plnc_expires_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status="active", activated_at__isnull=False)
                    | ~Q(status="active")
                ),
                name="plnc_active_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="revoked", revoked_at__isnull=False)
                    | ~Q(status="revoked")
                ),
                name="plnc_revoked_requires_timestamp",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.channel})"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not isinstance(self.event_types, list):
            errors["event_types"] = (
                "Notification event subscriptions must be provided as a list."
            )
        elif any(
            not isinstance(event_type, str) or not event_type.strip()
            for event_type in self.event_types
        ):
            errors["event_types"] = (
                "Each subscribed notification event must be a non-empty string."
            )
        elif len(self.event_types) != len(set(self.event_types)):
            errors["event_types"] = (
                "Notification event subscriptions must not contain duplicates."
            )

        if not isinstance(self.settings, dict):
            errors["settings"] = (
                "Notification settings must be provided as a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Notification metadata must be provided as a dictionary."
            )

        if (
            self.starts_at is not None
            and self.expires_at is not None
            and self.expires_at <= self.starts_at
        ):
            errors["expires_at"] = (
                "Notification configuration expiration must occur after its start."
            )

        if self.status == self.Status.ACTIVE and self.activated_at is None:
            errors["activated_at"] = (
                "An active notification configuration must have an activation timestamp."
            )

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = (
                "A revoked notification configuration must have a revocation timestamp."
            )

        if (
            self.last_success_at is not None
            and self.last_failure_at is not None
            and self.last_failure_at > self.last_success_at
            and self.status == self.Status.ACTIVE
        ):
            errors["last_failure_at"] = (
                "An active notification configuration cannot have a failure "
                "timestamp later than its last successful delivery."
            )

        if errors:
            raise ValidationError(errors)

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
    def has_started(self) -> bool:
        return (
            self.starts_at is None
            or timezone.now() >= self.starts_at
        )

    @property
    def is_active(self) -> bool:
        now = timezone.now()

        return (
            self.status == self.Status.ACTIVE
            and self.is_enabled
            and self.revoked_at is None
            and (self.starts_at is None or now >= self.starts_at)
            and (self.expires_at is None or now < self.expires_at)
        )

    @property
    def has_subscriptions(self) -> bool:
        return bool(self.event_types)

    @property
    def has_recipient(self) -> bool:
        return bool(self.recipient or self.recipient_reference)

    @property
    def has_recent_success(self) -> bool:
        return (
            self.last_success_at is not None
            and (
                self.last_failure_at is None
                or self.last_success_at >= self.last_failure_at
            )
        )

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
        """Activate this configuration and clear any previous revocation."""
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
        """Disable notifications without revoking the configuration."""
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
        """Revoke this configuration and permanently disable notifications."""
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
        """Record a successful notification delivery."""
        timestamp = occurred_at or timezone.now()

        self.last_triggered_at = timestamp
        self.last_success_at = timestamp
        self.last_error = ""
        self.success_count += 1

        if save:
            self.save(
                update_fields=[
                    "last_triggered_at",
                    "last_success_at",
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
        save: bool = True,
    ) -> None:
        """Record a failed notification delivery attempt."""
        timestamp = occurred_at or timezone.now()

        self.last_triggered_at = timestamp
        self.last_failure_at = timestamp
        self.last_error = str(error)
        self.failure_count += 1

        if save:
            self.save(
                update_fields=[
                    "last_triggered_at",
                    "last_failure_at",
                    "last_error",
                    "failure_count",
                    "updated_at",
                ]
            )

    def reset_failure_count(self, *, save: bool = True) -> None:
        """Reset the accumulated notification delivery failure count."""
        self.failure_count = 0

        if save:
            self.save(
                update_fields=[
                    "failure_count",
                    "updated_at",
                ]
            )