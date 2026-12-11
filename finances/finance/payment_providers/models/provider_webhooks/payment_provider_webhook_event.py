import hashlib
import json
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentProviderWebhookEvent(models.Model):
    """
    Represents a webhook event generated for a payment provider.

    An event is the canonical source record from which one or more endpoint
    deliveries are created. Each delivery references this event and maintains
    its own payload snapshot, response information, and retry lifecycle.

    Event processing tracks the creation and dispatch of deliveries. It is
    independent of the individual delivery statuses.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        PROCESSED = "PROCESSED", "Processed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="webhook_events",
    )

    provider_account = models.ForeignKey(
        "payment_providers.PaymentProviderAccount",
        on_delete=models.SET_NULL,
        related_name="webhook_events",
        null=True,
        blank=True,
    )

    event_type = models.CharField(
        max_length=150,
        db_index=True,
        help_text="Canonical event type, such as payment.succeeded.",
    )

    event_reference = models.CharField(
        max_length=150,
        help_text="Stable reference identifying this event within its provider.",
    )

    idempotency_key = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text="Optional key used to prevent duplicate event creation.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    payload = models.JSONField(
        default=dict,
        blank=True,
        help_text="Canonical JSON payload associated with this event.",
    )

    payload_hash = models.CharField(
        max_length=128,
        blank=True,
        help_text="SHA-256 hash of the canonical serialized event payload.",
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text="Internal component or process that generated the event.",
    )

    occurred_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Time at which the represented business event occurred.",
    )

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_error_code = models.CharField(
        max_length=100,
        blank=True,
    )

    last_error_message = models.TextField(
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive event metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_webhook_events"
        verbose_name = "Payment Provider Webhook Event"
        verbose_name_plural = "Payment Provider Webhook Events"
        ordering = ("-occurred_at", "-created_at")
        indexes = [
            models.Index(
                fields=("provider", "event_type", "occurred_at"),
                name="ppwh_evt_provider_type_idx",
            ),
            models.Index(
                fields=("provider", "status", "created_at"),
                name="ppwh_evt_provider_st_idx",
            ),
            models.Index(
                fields=("provider_account", "event_type"),
                name="ppwh_evt_account_type_idx",
            ),
            models.Index(
                fields=("status", "is_active", "created_at"),
                name="ppwh_evt_status_active_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("provider", "event_reference"),
                name="ppwh_evt_provider_ref_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(event_type=""),
                name="ppwh_evt_event_type_nonempty",
            ),
            models.CheckConstraint(
                condition=~models.Q(event_reference=""),
                name="ppwh_evt_reference_nonempty",
            ),
        ]

    def __str__(self):
        return f"{self.event_type} ({self.event_reference})"

    def clean(self):
        super().clean()
        errors = {}

        if not isinstance(self.event_type, str) or not self.event_type.strip():
            errors["event_type"] = "Event type must be a non-empty string."

        if (
            not isinstance(self.event_reference, str)
            or not self.event_reference.strip()
        ):
            errors["event_reference"] = (
                "Event reference must be a non-empty string."
            )

        if self.payload is not None and not isinstance(self.payload, dict):
            errors["payload"] = "Event payload must be a JSON object."

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.status == self.Status.PROCESSED and self.processed_at is None:
            errors["processed_at"] = (
                "A processed event must have a processing timestamp."
            )

        if self.status == self.Status.FAILED and self.failed_at is None:
            errors["failed_at"] = (
                "A failed event must have a failure timestamp."
            )

        if self.status == self.Status.CANCELLED and self.cancelled_at is None:
            errors["cancelled_at"] = (
                "A cancelled event must have a cancellation timestamp."
            )

        if self.status in {
            self.Status.PROCESSED,
            self.Status.CANCELLED,
        } and self.is_active:
            errors["is_active"] = (
                "A processed or cancelled event cannot remain active."
            )

        if self.provider_account_id and self.provider_id:
            account_provider_id = getattr(
                self.provider_account,
                "provider_id",
                None,
            )
            if (
                account_provider_id is not None
                and account_provider_id != self.provider_id
            ):
                errors["provider_account"] = (
                    "The provider account must belong to the selected provider."
                )

        if errors:
            raise ValidationError(errors)

    def calculate_payload_hash(self):
        """
        Calculate the SHA-256 hash of the canonical JSON payload.

        Sorting dictionary keys and using compact separators ensures that
        equivalent JSON objects produce the same hash.
        """
        serialized_payload = json.dumps(
            self.payload or {},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(
            serialized_payload.encode("utf-8")
        ).hexdigest()

    def save(self, *args, **kwargs):
        self.payload_hash = self.calculate_payload_hash()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_terminal(self):
        return self.status in {
            self.Status.PROCESSED,
            self.Status.CANCELLED,
        }

    @property
    def can_be_processed(self):
        return (
            self.is_active
            and self.status in {
                self.Status.PENDING,
                self.Status.FAILED,
            }
        )

    @property
    def has_deliveries(self):
        if not self.pk:
            return False
        return self.deliveries.exists()

    @property
    def delivery_count(self):
        if not self.pk:
            return 0
        return self.deliveries.count()

    def mark_processing(self, *, save=True):
        """Mark the event as currently undergoing processing."""
        self.status = self.Status.PROCESSING
        self.failed_at = None
        self.last_error_code = ""
        self.last_error_message = ""

        if save:
            self.save()

    def mark_processed(self, *, processed_at=None, save=True):
        """Mark event processing as successfully completed."""
        self.status = self.Status.PROCESSED
        self.is_active = False
        self.processed_at = processed_at or timezone.now()
        self.failed_at = None
        self.last_error_code = ""
        self.last_error_message = ""

        if save:
            self.save()

    def mark_failed(
        self,
        *,
        error_code="",
        error_message="",
        failed_at=None,
        save=True,
    ):
        """Record an event processing failure."""
        self.status = self.Status.FAILED
        self.is_active = True
        self.failed_at = failed_at or timezone.now()
        self.last_error_code = error_code or ""
        self.last_error_message = error_message or ""

        if save:
            self.save()

    def cancel(self, *, cancelled_at=None, save=True):
        """Cancel the event and prevent further processing."""
        self.status = self.Status.CANCELLED
        self.is_active = False
        self.cancelled_at = cancelled_at or timezone.now()

        if save:
            self.save()