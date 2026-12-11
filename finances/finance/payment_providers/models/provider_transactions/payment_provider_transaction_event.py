import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderTransactionEvent(models.Model):
    """
    Records an auditable event in a payment transaction's processing lifecycle.

    Events capture significant transaction activity, including status changes,
    provider communications, webhook processing, retries, reconciliation,
    administrative actions, and terminal outcomes.
    """

    class EventType(models.TextChoices):
        CREATED = "created", _("Created")
        INITIATED = "initiated", _("Initiated")
        PROCESSING_STARTED = "processing_started", _("Processing started")
        STATUS_CHANGED = "status_changed", _("Status changed")
        PROVIDER_REQUEST_SENT = "provider_request_sent", _("Provider request sent")
        PROVIDER_RESPONSE_RECEIVED = (
            "provider_response_received",
            _("Provider response received"),
        )
        WEBHOOK_RECEIVED = "webhook_received", _("Webhook received")
        WEBHOOK_PROCESSED = "webhook_processed", _("Webhook processed")
        COMPLETED = "completed", _("Completed")
        FAILED = "failed", _("Failed")
        CANCELLED = "cancelled", _("Cancelled")
        EXPIRED = "expired", _("Expired")
        REFUNDED = "refunded", _("Refunded")
        REVERSED = "reversed", _("Reversed")
        RETRY_SCHEDULED = "retry_scheduled", _("Retry scheduled")
        RETRY_ATTEMPTED = "retry_attempted", _("Retry attempted")
        RECONCILIATION = "reconciliation", _("Reconciliation")
        MANUAL_ACTION = "manual_action", _("Manual action")
        OTHER = "other", _("Other")

    class Severity(models.TextChoices):
        DEBUG = "debug", _("Debug")
        INFO = "info", _("Information")
        WARNING = "warning", _("Warning")
        ERROR = "error", _("Error")
        CRITICAL = "critical", _("Critical")

    class Source(models.TextChoices):
        PLATFORM = "platform", _("Platform")
        PROVIDER = "provider", _("Payment provider")
        WEBHOOK = "webhook", _("Webhook")
        SYSTEM = "system", _("System")
        ADMIN = "admin", _("Administrator")
        CUSTOMER = "customer", _("Customer")
        OTHER = "other", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    transaction = models.ForeignKey(
        "payment_providers.PaymentProviderTransaction",
        on_delete=models.CASCADE,
        related_name="events",
        help_text=_("Payment transaction associated with this event."),
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
        db_index=True,
        help_text=_("Type of transaction lifecycle event."),
    )

    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text=_("Severity level assigned to this event."),
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.PLATFORM,
        db_index=True,
        help_text=_("System or actor responsible for generating this event."),
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Optional short name identifying the event."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Human-readable description of the event."),
    )

    previous_status = models.ForeignKey(
        "payment_providers.PaymentProviderTransactionStatus",
        on_delete=models.SET_NULL,
        related_name="previous_transaction_events",
        null=True,
        blank=True,
        help_text=_("Transaction status before this event, when applicable."),
    )

    new_status = models.ForeignKey(
        "payment_providers.PaymentProviderTransactionStatus",
        on_delete=models.SET_NULL,
        related_name="new_transaction_events",
        null=True,
        blank=True,
        help_text=_("Transaction status after this event, when applicable."),
    )

    external_event_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Event identifier supplied by an external system."),
    )

    correlation_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Identifier used to correlate related processing events."),
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Optional key used to identify duplicate event processing."),
    )

    occurred_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time the event occurred."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive event information. "
            "Do not store credentials, access tokens, card security codes, "
            "or other payment secrets in this field."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text=_("Date and time the event record was created."),
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_transaction_events"
        verbose_name = _("Payment Provider Transaction Event")
        verbose_name_plural = _("Payment Provider Transaction Events")
        ordering = ("occurred_at", "created_at")
        indexes = [
            models.Index(
                fields=["transaction", "occurred_at"],
                name="pp_tx_event_transaction_time_idx",
            ),
            models.Index(
                fields=["transaction", "event_type"],
                name="pp_tx_event_transaction_type_idx",
            ),
            models.Index(
                fields=["event_type", "occurred_at"],
                name="pp_tx_event_type_time_idx",
            ),
            models.Index(
                fields=["severity", "occurred_at"],
                name="pp_tx_event_severity_time_idx",
            ),
            models.Index(
                fields=["source", "occurred_at"],
                name="pp_tx_event_source_time_idx",
            ),
            models.Index(
                fields=["correlation_id"],
                name="pp_tx_event_correlation_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(name=""),
                name="pp_tx_event_name_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(external_event_id=""),
                name="pp_tx_event_external_id_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(correlation_id=""),
                name="pp_tx_event_correlation_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(idempotency_key=""),
                name="pp_tx_event_idempotency_not_empty",
            ),
            models.UniqueConstraint(
                fields=["transaction", "source", "external_event_id"],
                condition=~Q(external_event_id=""),
                name="uniq_pp_tx_event_external_id",
            ),
            models.UniqueConstraint(
                fields=["transaction", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="uniq_pp_tx_event_idempotency",
            ),
        ]

    def __str__(self):
        return (
            f"{self.transaction.reference} - "
            f"{self.event_type} ({self.occurred_at})"
        )

    def clean(self):
        """
        Validate event classification, related statuses, and metadata.
        """
        super().clean()

        errors = {}

        if self.name:
            self.name = self.name.strip()

        if self.description:
            self.description = self.description.strip()

        if self.external_event_id:
            self.external_event_id = self.external_event_id.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        if self.metadata is None or not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Transaction event metadata must be a JSON object."
            )

        if self.event_type not in self.EventType.values:
            errors["event_type"] = _("The selected event type is invalid.")

        if self.severity not in self.Severity.values:
            errors["severity"] = _("The selected event severity is invalid.")

        if self.source not in self.Source.values:
            errors["source"] = _("The selected event source is invalid.")

        if self.previous_status_id and self.transaction_id:
            previous_status = self.previous_status

            if (
                previous_status.provider_id
                and previous_status.provider_id != self.transaction.provider_id
            ):
                errors["previous_status"] = _(
                    "The previous status belongs to a different payment provider."
                )

        if self.new_status_id and self.transaction_id:
            new_status = self.new_status

            if (
                new_status.provider_id
                and new_status.provider_id != self.transaction.provider_id
            ):
                errors["new_status"] = _(
                    "The new status belongs to a different payment provider."
                )

        if (
            self.previous_status_id
            and self.new_status_id
            and self.previous_status_id == self.new_status_id
            and self.event_type == self.EventType.STATUS_CHANGED
        ):
            errors["new_status"] = _(
                "A status change event must identify a different new status."
            )

        if self.event_type == self.EventType.STATUS_CHANGED:
            if not self.previous_status_id and not self.new_status_id:
                errors["event_type"] = _(
                    "A status change event must identify at least one status."
                )

        if self.event_type == self.EventType.COMPLETED:
            if self.new_status_id and not self.new_status.is_success:
                errors["new_status"] = _(
                    "A completion event must reference a successful status."
                )

        if self.event_type == self.EventType.FAILED:
            if self.new_status_id and not self.new_status.is_failure:
                errors["new_status"] = _(
                    "A failure event must reference a failure status."
                )

        if self.event_type == self.EventType.CANCELLED:
            if (
                self.new_status_id
                and self.new_status.category
                != self.new_status.Category.CANCELLED
            ):
                errors["new_status"] = _(
                    "A cancellation event must reference a cancelled status."
                )

        if self.event_type == self.EventType.EXPIRED:
            if (
                self.new_status_id
                and self.new_status.category
                != self.new_status.Category.EXPIRED
            ):
                errors["new_status"] = _(
                    "An expiration event must reference an expired status."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize event information and validate it before persistence.
        """
        if self.name:
            self.name = self.name.strip()

        if self.description:
            self.description = self.description.strip()

        if self.external_event_id:
            self.external_event_id = self.external_event_id.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_status_change(self):
        return self.event_type == self.EventType.STATUS_CHANGED

    @property
    def is_success_event(self):
        return self.event_type in {
            self.EventType.COMPLETED,
            self.EventType.REFUNDED,
            self.EventType.REVERSED,
        }

    @property
    def is_failure_event(self):
        return self.event_type == self.EventType.FAILED

    @property
    def is_webhook_event(self):
        return self.event_type in {
            self.EventType.WEBHOOK_RECEIVED,
            self.EventType.WEBHOOK_PROCESSED,
        }

    @property
    def is_error(self):
        return self.severity in {
            self.Severity.ERROR,
            self.Severity.CRITICAL,
        }

    @property
    def is_critical(self):
        return self.severity == self.Severity.CRITICAL

    @property
    def is_provider_generated(self):
        return self.source == self.Source.PROVIDER

    @property
    def is_platform_generated(self):
        return self.source == self.Source.PLATFORM