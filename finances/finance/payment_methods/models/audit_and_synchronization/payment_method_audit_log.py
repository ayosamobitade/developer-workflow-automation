import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class PaymentMethodAuditLog(models.Model):
    """
    Records auditable events affecting a payment method.

    Audit entries provide an immutable historical record of important
    payment-method operations, including creation, updates, verification,
    status transitions, access changes, and removal.

    The audit log supplements the central PaymentMethod lifecycle and does
    not replace its current state or the dedicated status-history and
    security-event records.

    Audit metadata must contain only non-sensitive information. Account
    numbers, card data, passwords, PINs, OTPs, authentication credentials,
    session tokens, and other security secrets must never be stored here.
    """

    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        UPDATED = "UPDATED", "Updated"
        ACTIVATED = "ACTIVATED", "Activated"
        DEACTIVATED = "DEACTIVATED", "Deactivated"
        VERIFIED = "VERIFIED", "Verified"
        VERIFICATION_FAILED = "VERIFICATION_FAILED", "Verification Failed"
        DEFAULT_SET = "DEFAULT_SET", "Default Set"
        DEFAULT_REMOVED = "DEFAULT_REMOVED", "Default Removed"
        SHARED = "SHARED", "Shared"
        ACCESS_GRANTED = "ACCESS_GRANTED", "Access Granted"
        ACCESS_REVOKED = "ACCESS_REVOKED", "Access Revoked"
        AUTHORIZATION_GRANTED = "AUTHORIZATION_GRANTED", "Authorization Granted"
        AUTHORIZATION_REVOKED = "AUTHORIZATION_REVOKED", "Authorization Revoked"
        EXPIRED = "EXPIRED", "Expired"
        REMOVED = "REMOVED", "Removed"
        PROVIDER_SYNCHRONIZED = "PROVIDER_SYNCHRONIZED", "Provider Synchronized"
        PROVIDER_SYNC_FAILED = "PROVIDER_SYNC_FAILED", "Provider Synchronization Failed"
        COMPLIANCE_UPDATED = "COMPLIANCE_UPDATED", "Compliance Updated"
        SECURITY_EVENT = "SECURITY_EVENT", "Security Event"
        OTHER = "OTHER", "Other"

    class ActorType(models.TextChoices):
        USER = "USER", "User"
        SYSTEM = "SYSTEM", "System"
        ADMIN = "ADMIN", "Administrator"
        PROVIDER = "PROVIDER", "Payment Provider"
        API = "API", "API Client"
        UNKNOWN = "UNKNOWN", "Unknown"

    class Severity(models.TextChoices):
        INFO = "INFO", "Informational"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"
        CRITICAL = "CRITICAL", "Critical"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Payment method associated with this audit event. "
            "The reference is retained as a snapshot when the payment "
            "method is deleted."
        ),
    )

    payment_method_id_snapshot = models.CharField(
        max_length=64,
        blank=True,
        db_index=True,
        help_text=(
            "String representation of the payment method identifier at "
            "the time of the event, retained when the related record "
            "is deleted."
        ),
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
        default=EventType.OTHER,
        db_index=True,
        help_text="Type of operation or event being recorded.",
    )

    actor_type = models.CharField(
        max_length=20,
        choices=ActorType.choices,
        default=ActorType.UNKNOWN,
        db_index=True,
        help_text="Category of actor responsible for the event.",
    )

    actor_id = models.CharField(
        max_length=64,
        blank=True,
        db_index=True,
        help_text=(
            "Identifier of the user, administrator, provider, or system "
            "actor responsible for the event."
        ),
    )

    actor_name = models.CharField(
        max_length=180,
        blank=True,
        help_text="Non-sensitive display name of the actor, when available.",
    )

    actor_email = models.EmailField(
        max_length=254,
        blank=True,
        help_text="Actor email snapshot, when required for audit purposes.",
    )

    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text="Severity classification of the recorded event.",
    )

    description = models.TextField(
        blank=True,
        help_text=(
            "Human-readable explanation of the event. Do not include "
            "financial identifiers or authentication secrets."
        ),
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive before-and-after values describing the change. "
            "Sensitive financial identifiers and security secrets must "
            "be excluded."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive event context, such as request "
            "correlation identifiers or source information. Never store "
            "credentials, tokens, PINs, OTPs, or other security secrets."
        ),
    )

    correlation_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Identifier used to correlate related application events.",
    )

    request_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Non-secret identifier of the request that caused the event.",
    )

    source = models.CharField(
        max_length=80,
        blank=True,
        db_index=True,
        help_text=(
            "Application component or integration that originated the event."
        ),
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text=(
            "Originating IP address, when collected under the application's "
            "privacy and retention policies."
        ),
    )

    user_agent = models.TextField(
        blank=True,
        help_text=(
            "Request user-agent snapshot. Do not store authorization headers "
            "or session credentials."
        ),
    )

    occurred_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="Timestamp when the audit event was recorded.",
    )

    class Meta:
        db_table = "finance_payment_method_audit_logs"
        verbose_name = "Payment Method Audit Log"
        verbose_name_plural = "Payment Method Audit Logs"
        ordering = ("-occurred_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_method", "event_type"],
                name="fpma_method_event_idx",
            ),
            models.Index(
                fields=["actor_type", "actor_id"],
                name="fpma_actor_idx",
            ),
            models.Index(
                fields=["event_type", "occurred_at"],
                name="fpma_event_time_idx",
            ),
            models.Index(
                fields=["severity", "occurred_at"],
                name="fpma_severity_time_idx",
            ),
            models.Index(
                fields=["correlation_id", "occurred_at"],
                name="fpma_correlation_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    event_type__in=[
                        choice
                        for choice, _label in EventType.choices
                    ]
                ),
                name="fpma_valid_event_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    actor_type__in=[
                        choice
                        for choice, _label in ActorType.choices
                    ]
                ),
                name="fpma_valid_actor_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    severity__in=[
                        choice
                        for choice, _label in Severity.choices
                    ]
                ),
                name="fpma_valid_severity",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.event_type:
            self.event_type = self.event_type.strip().upper()

            if self.event_type not in self.EventType.values:
                errors["event_type"] = "Select a valid audit event type."

        if self.actor_type:
            self.actor_type = self.actor_type.strip().upper()

            if self.actor_type not in self.ActorType.values:
                errors["actor_type"] = "Select a valid actor type."

        if self.severity:
            self.severity = self.severity.strip().upper()

            if self.severity not in self.Severity.values:
                errors["severity"] = "Select a valid severity."

        for field in (
            "payment_method_id_snapshot",
            "actor_id",
            "actor_name",
            "actor_email",
            "correlation_id",
            "request_id",
            "source",
        ):
            value = getattr(self, field, None)

            if isinstance(value, str):
                setattr(self, field, value.strip())

        if self.actor_email:
            from django.core.validators import validate_email

            try:
                validate_email(self.actor_email)
            except ValidationError:
                errors["actor_email"] = "Enter a valid actor email address."

        if not isinstance(self.changes, dict):
            errors["changes"] = "Changes must be a dictionary."

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a dictionary."

        if self.payment_method_id and not self.payment_method_id_snapshot:
            self.payment_method_id_snapshot = str(self.payment_method_id)

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.payment_method_id and not self.payment_method_id_snapshot:
            self.payment_method_id_snapshot = str(self.payment_method_id)

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_critical(self):
        """Indicate whether this event has critical severity."""
        return self.severity == self.Severity.CRITICAL

    @property
    def is_failure(self):
        """Indicate whether the event represents a failed operation."""
        return self.event_type in {
            self.EventType.VERIFICATION_FAILED,
            self.EventType.PROVIDER_SYNC_FAILED,
        } or self.severity in {
            self.Severity.ERROR,
            self.Severity.CRITICAL,
        }

    @property
    def has_changes(self):
        """Indicate whether the event contains before-and-after changes."""
        return bool(self.changes)

    @property
    def has_metadata(self):
        """Indicate whether additional event metadata is available."""
        return bool(self.metadata)

    def __str__(self):
        payment_method_reference = (
            self.payment_method_id_snapshot
            or str(self.payment_method_id or "unknown")
        )

        return (
            f"{self.event_type} audit event for payment method "
            f"{payment_method_reference} at {self.occurred_at}"
        )