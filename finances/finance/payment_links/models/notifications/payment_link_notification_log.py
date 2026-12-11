from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentLinkNotificationLog(models.Model):
    """
    Records an individual notification delivery attempt for a payment link
    notification configuration.

    Each log represents one delivery attempt. Multiple logs may belong to the
    same configuration when a notification is retried.

    Sensitive credentials, authentication headers, and provider secrets must
    never be stored in this model. Provider request and response information
    should contain only non-sensitive diagnostic metadata.
    """

    class DeliveryStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"
        CANCELLED = "cancelled", "Cancelled"

    class AttemptType(models.TextChoices):
        INITIAL = "initial", "Initial Attempt"
        RETRY = "retry", "Retry"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    configuration = models.ForeignKey(
        "payment_links.PaymentLinkNotificationConfiguration",
        on_delete=models.CASCADE,
        related_name="delivery_logs",
        help_text="Notification configuration responsible for this delivery attempt.",
    )

    event_type = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Payment link event that triggered the notification.",
    )

    event_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional reference identifying the originating payment or event.",
    )

    channel = models.CharField(
        max_length=20,
        choices=[
            ("email", "Email"),
            ("sms", "SMS"),
            ("whatsapp", "WhatsApp"),
            ("webhook", "Webhook"),
        ],
        db_index=True,
        help_text="Delivery channel used for this notification attempt.",
    )

    status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
        db_index=True,
        help_text="Current outcome or processing state of this delivery attempt.",
    )

    attempt_type = models.CharField(
        max_length=20,
        choices=AttemptType.choices,
        default=AttemptType.INITIAL,
        help_text="Whether this is the initial delivery attempt or a retry.",
    )

    attempt_number = models.PositiveSmallIntegerField(
        default=1,
        help_text="Sequential attempt number for the originating notification.",
    )

    recipient = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="Recipient destination used for this delivery attempt.",
    )

    recipient_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="External secure reference identifying the recipient.",
    )

    provider = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text="Notification provider used to process this attempt.",
    )

    provider_message_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Message or transaction reference returned by the provider.",
    )

    template_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="Notification template reference used for this attempt.",
    )

    subject = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="Optional rendered notification subject, where applicable.",
    )

    content_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text=(
            "Optional reference to the rendered notification content stored "
            "outside this model."
        ),
    )

    request_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata describing the notification request. "
            "Credentials and authentication headers must not be stored here."
        ),
    )

    response_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata returned by the notification provider. "
            "Sensitive provider response data must not be stored here."
        ),
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional provider or application error code.",
    )

    error_message = models.TextField(
        blank=True,
        default="",
        help_text="Description of the delivery failure or processing error.",
    )

    is_retryable = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the recorded failure can be retried.",
    )

    retry_after = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Earliest date and time when this attempt may be retried.",
    )

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when this delivery attempt is scheduled to run.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when processing of this attempt started.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when this delivery attempt reached a final state.",
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Processing duration of this delivery attempt in milliseconds.",
    )

    triggered_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user or system actor that triggered the notification.",
    )

    correlation_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional identifier correlating this attempt with related operations.",
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional idempotency identifier used to prevent duplicate delivery.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive application-specific delivery metadata.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_notification_logs"

        verbose_name = "Payment Link Notification Log"
        verbose_name_plural = "Payment Link Notification Logs"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["configuration", "created_at"],
                name="plnl_config_created_idx",
            ),
            models.Index(
                fields=["configuration", "status"],
                name="plnl_config_status_idx",
            ),
            models.Index(
                fields=["configuration", "event_type"],
                name="plnl_config_event_idx",
            ),
            models.Index(
                fields=["channel", "status"],
                name="plnl_channel_status_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="plnl_provider_status_idx",
            ),
            models.Index(
                fields=["status", "scheduled_at"],
                name="plnl_status_sched_idx",
            ),
            models.Index(
                fields=["status", "retry_after"],
                name="plnl_status_retry_idx",
            ),
            models.Index(
                fields=["event_reference", "event_type"],
                name="plnl_event_ref_type_idx",
            ),
            models.Index(
                fields=["correlation_id", "created_at"],
                name="plnl_corr_created_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=1),
                name="plnl_attempt_number_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="processing",
                        started_at__isnull=False,
                    )
                    | ~models.Q(status="processing")
                ),
                name="plnl_processing_requires_start",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status__in=["succeeded", "failed", "skipped", "cancelled"],
                        completed_at__isnull=False,
                    )
                    | ~models.Q(
                        status__in=["succeeded", "failed", "skipped", "cancelled"]
                    )
                ),
                name="plnl_final_status_requires_completion",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.event_type} ({self.channel}) - "
            f"{self.status} - Attempt {self.attempt_number}"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        valid_channels = {
            "email",
            "sms",
            "whatsapp",
            "webhook",
        }

        if self.channel not in valid_channels:
            errors["channel"] = "Unsupported notification delivery channel."

        if self.attempt_number < 1:
            errors["attempt_number"] = (
                "Notification delivery attempt number must be at least one."
            )

        if not isinstance(self.request_metadata, dict):
            errors["request_metadata"] = (
                "Notification request metadata must be provided as a dictionary."
            )

        if not isinstance(self.response_metadata, dict):
            errors["response_metadata"] = (
                "Notification response metadata must be provided as a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Notification metadata must be provided as a dictionary."
            )

        if self.status == self.DeliveryStatus.PROCESSING:
            if self.started_at is None:
                errors["started_at"] = (
                    "A processing notification attempt must have a start timestamp."
                )

        final_statuses = {
            self.DeliveryStatus.SUCCEEDED,
            self.DeliveryStatus.FAILED,
            self.DeliveryStatus.SKIPPED,
            self.DeliveryStatus.CANCELLED,
        }

        if self.status in final_statuses and self.completed_at is None:
            errors["completed_at"] = (
                "A completed notification attempt must have a completion timestamp."
            )

        if (
            self.started_at is not None
            and self.completed_at is not None
            and self.completed_at < self.started_at
        ):
            errors["completed_at"] = (
                "Notification completion cannot occur before processing starts."
            )

        if self.status == self.DeliveryStatus.SUCCEEDED:
            if self.error_message or self.error_code:
                errors["error_message"] = (
                    "A successful notification attempt cannot contain failure details."
                )

            if self.is_retryable:
                errors["is_retryable"] = (
                    "A successful notification attempt cannot be marked retryable."
                )

        if self.status == self.DeliveryStatus.FAILED:
            if not self.error_message.strip() and not self.error_code.strip():
                errors["error_message"] = (
                    "A failed notification attempt must include an error message "
                    "or error code."
                )

        if self.retry_after is not None:
            if self.status != self.DeliveryStatus.FAILED:
                errors["retry_after"] = (
                    "A retry timestamp can only be set for a failed attempt."
                )
            elif not self.is_retryable:
                errors["retry_after"] = (
                    "A non-retryable notification failure cannot have a retry timestamp."
                )

        if self.duration_ms is not None and self.started_at is None:
            errors["duration_ms"] = (
                "A processing duration requires a start timestamp."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_final(self) -> bool:
        return self.status in {
            self.DeliveryStatus.SUCCEEDED,
            self.DeliveryStatus.FAILED,
            self.DeliveryStatus.SKIPPED,
            self.DeliveryStatus.CANCELLED,
        }

    @property
    def is_successful(self) -> bool:
        return self.status == self.DeliveryStatus.SUCCEEDED

    @property
    def is_failed(self) -> bool:
        return self.status == self.DeliveryStatus.FAILED

    @property
    def is_pending(self) -> bool:
        return self.status == self.DeliveryStatus.PENDING

    @property
    def is_processing(self) -> bool:
        return self.status == self.DeliveryStatus.PROCESSING

    @property
    def can_retry(self) -> bool:
        return (
            self.status == self.DeliveryStatus.FAILED
            and self.is_retryable
        )

    @property
    def is_retry(self) -> bool:
        return self.attempt_type == self.AttemptType.RETRY

    def mark_processing(
        self,
        *,
        started_at=None,
        save: bool = True,
    ) -> None:
        """Mark this notification delivery attempt as processing."""
        if self.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be processed again."}
            )

        timestamp = started_at or timezone.now()

        self.status = self.DeliveryStatus.PROCESSING
        self.started_at = timestamp
        self.completed_at = None
        self.duration_ms = None
        self.error_code = ""
        self.error_message = ""
        self.is_retryable = False
        self.retry_after = None

        if save:
            self.save(
                update_fields=[
                    "status",
                    "started_at",
                    "completed_at",
                    "duration_ms",
                    "error_code",
                    "error_message",
                    "is_retryable",
                    "retry_after",
                    "updated_at",
                ]
            )

    def mark_succeeded(
        self,
        *,
        completed_at=None,
        provider_message_id: str | None = None,
        response_metadata: dict | None = None,
        save: bool = True,
    ) -> None:
        """Mark this notification delivery attempt as successful."""
        if self.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be changed."}
            )

        timestamp = completed_at or timezone.now()

        self.status = self.DeliveryStatus.SUCCEEDED
        self.completed_at = timestamp
        self.error_code = ""
        self.error_message = ""
        self.is_retryable = False
        self.retry_after = None

        if provider_message_id is not None:
            self.provider_message_id = provider_message_id

        if response_metadata is not None:
            if not isinstance(response_metadata, dict):
                raise ValidationError(
                    {
                        "response_metadata": (
                            "Notification response metadata must be a dictionary."
                        )
                    }
                )
            self.response_metadata = response_metadata

        self._update_duration()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "duration_ms",
                    "provider_message_id",
                    "response_metadata",
                    "error_code",
                    "error_message",
                    "is_retryable",
                    "retry_after",
                    "updated_at",
                ]
            )

    def mark_failed(
        self,
        error_message: str,
        *,
        error_code: str = "",
        completed_at=None,
        is_retryable: bool = False,
        retry_after=None,
        response_metadata: dict | None = None,
        save: bool = True,
    ) -> None:
        """Mark this notification delivery attempt as failed."""
        if self.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be changed."}
            )

        if not isinstance(error_message, str) or not error_message.strip():
            raise ValidationError(
                {"error_message": "A non-empty notification failure description is required."}
            )

        if retry_after is not None and not is_retryable:
            raise ValidationError(
                {"retry_after": "A retry timestamp requires a retryable failure."}
            )

        if response_metadata is not None and not isinstance(response_metadata, dict):
            raise ValidationError(
                {
                    "response_metadata": (
                        "Notification response metadata must be a dictionary."
                    )
                }
            )

        self.status = self.DeliveryStatus.FAILED
        self.completed_at = completed_at or timezone.now()
        self.error_code = error_code
        self.error_message = error_message
        self.is_retryable = is_retryable
        self.retry_after = retry_after

        if response_metadata is not None:
            self.response_metadata = response_metadata

        self._update_duration()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "duration_ms",
                    "error_code",
                    "error_message",
                    "is_retryable",
                    "retry_after",
                    "response_metadata",
                    "updated_at",
                ]
            )

    def mark_skipped(
        self,
        reason: str = "",
        *,
        completed_at=None,
        save: bool = True,
    ) -> None:
        """Mark a notification attempt as skipped without delivery."""
        if self.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be changed."}
            )

        self.status = self.DeliveryStatus.SKIPPED
        self.completed_at = completed_at or timezone.now()
        self.error_message = reason
        self.error_code = ""
        self.is_retryable = False
        self.retry_after = None

        self._update_duration()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "duration_ms",
                    "error_message",
                    "error_code",
                    "is_retryable",
                    "retry_after",
                    "updated_at",
                ]
            )

    def mark_cancelled(
        self,
        reason: str = "",
        *,
        completed_at=None,
        save: bool = True,
    ) -> None:
        """Cancel a pending or processing notification attempt."""
        if self.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be cancelled."}
            )

        self.status = self.DeliveryStatus.CANCELLED
        self.completed_at = completed_at or timezone.now()
        self.error_message = reason
        self.error_code = ""
        self.is_retryable = False
        self.retry_after = None

        self._update_duration()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "duration_ms",
                    "error_message",
                    "error_code",
                    "is_retryable",
                    "retry_after",
                    "updated_at",
                ]
            )

    def _update_duration(self) -> None:
        """Calculate elapsed processing time when both timestamps are available."""
        if self.started_at is None or self.completed_at is None:
            self.duration_ms = None
            return

        elapsed = self.completed_at - self.started_at
        self.duration_ms = max(
            0,
            int(elapsed.total_seconds() * 1000),
        )

    def prepare_retry(
        self,
        *,
        scheduled_at=None,
        save: bool = True,
    ) -> None:
        """
        Prepare this failed attempt for a subsequent retry.

        This method resets the current log to a pending retry state. Callers
        should normally create a separate log for each delivery attempt so
        that the complete delivery history remains available.
        """
        if not self.can_retry:
            raise ValidationError(
                {"status": "Only retryable failed notification attempts can be retried."}
            )

        self.status = self.DeliveryStatus.PENDING
        self.attempt_type = self.AttemptType.RETRY
        self.attempt_number += 1
        self.scheduled_at = scheduled_at or timezone.now()
        self.started_at = None
        self.completed_at = None
        self.duration_ms = None
        self.error_code = ""
        self.error_message = ""
        self.is_retryable = False
        self.retry_after = None

        if save:
            self.save(
                update_fields=[
                    "status",
                    "attempt_type",
                    "attempt_number",
                    "scheduled_at",
                    "started_at",
                    "completed_at",
                    "duration_ms",
                    "error_code",
                    "error_message",
                    "is_retryable",
                    "retry_after",
                    "updated_at",
                ]
            )