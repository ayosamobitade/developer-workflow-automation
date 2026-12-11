import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentProviderWebhookAttempt(models.Model):
    """
    Records an individual HTTP execution for a webhook delivery.

    A webhook delivery can have multiple attempts. Each attempt preserves its
    own request, response, timing, and error information for auditing,
    troubleshooting, and retry management.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        TIMED_OUT = "TIMED_OUT", "Timed Out"
        ABORTED = "ABORTED", "Aborted"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    delivery = models.ForeignKey(
        "payment_providers.PaymentProviderWebhookDelivery",
        on_delete=models.CASCADE,
        related_name="attempts",
    )

    attempt_number = models.PositiveIntegerField(
        help_text="One-based sequence number within the parent delivery.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    request_url = models.URLField(
        max_length=2048,
        blank=True,
    )

    http_method = models.CharField(
        max_length=10,
        default="POST",
    )

    request_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text="Request headers with credentials and sensitive values redacted.",
    )

    request_body = models.TextField(
        blank=True,
        help_text="Serialized request body sent during this attempt.",
    )

    request_body_hash = models.CharField(
        max_length=128,
        blank=True,
    )

    response_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    response_headers = models.JSONField(
        default=dict,
        blank=True,
    )

    response_body = models.TextField(
        blank=True,
    )

    response_body_hash = models.CharField(
        max_length=128,
        blank=True,
    )

    started_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Elapsed execution time in milliseconds.",
    )

    timeout_seconds = models.PositiveIntegerField(
        default=30,
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
    )

    error_message = models.TextField(
        blank=True,
    )

    error_details = models.JSONField(
        default=dict,
        blank=True,
    )

    is_retryable = models.BooleanField(
        default=False,
        db_index=True,
    )

    retry_scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    remote_request_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Request identifier returned by the remote provider.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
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
        db_table = "payment_provider_webhook_attempts"
        verbose_name = "Payment Provider Webhook Attempt"
        verbose_name_plural = "Payment Provider Webhook Attempts"
        ordering = ("delivery", "attempt_number")
        indexes = [
            models.Index(
                fields=("delivery", "attempt_number"),
                name="ppwh_att_del_num_idx",
            ),
            models.Index(
                fields=("delivery", "status"),
                name="ppwh_att_del_status_idx",
            ),
            models.Index(
                fields=("status", "started_at"),
                name="ppwh_att_status_start_idx",
            ),
            models.Index(
                fields=("is_retryable", "retry_scheduled_at"),
                name="ppwh_att_retry_sched_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("delivery", "attempt_number"),
                name="ppwh_att_del_num_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=1),
                name="ppwh_att_num_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(timeout_seconds__gte=1),
                name="ppwh_att_timeout_gte_1",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(response_status_code__isnull=True)
                    | models.Q(
                        response_status_code__gte=100,
                        response_status_code__lte=599,
                    )
                ),
                name="ppwh_att_response_code_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.delivery.delivery_reference} "
            f"attempt #{self.attempt_number} ({self.status})"
        )

    def clean(self):
        super().clean()
        errors = {}

        json_object_fields = (
            "request_headers",
            "response_headers",
            "error_details",
            "metadata",
        )

        for field_name in json_object_fields:
            value = getattr(self, field_name)

            if value is not None and not isinstance(value, dict):
                errors[field_name] = (
                    f"{field_name.replace('_', ' ').capitalize()} "
                    "must be a JSON object."
                )

        if self.attempt_number is not None and self.attempt_number < 1:
            errors["attempt_number"] = "Attempt number must be at least one."

        if self.timeout_seconds is not None and self.timeout_seconds < 1:
            errors["timeout_seconds"] = "Timeout must be at least one second."

        if (
            self.response_status_code is not None
            and not 100 <= self.response_status_code <= 599
        ):
            errors["response_status_code"] = (
                "HTTP response status code must be between 100 and 599."
            )

        if self.status in {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.TIMED_OUT,
            self.Status.ABORTED,
        } and self.completed_at is None:
            errors["completed_at"] = (
                "A completed attempt must have a completion timestamp."
            )

        if self.status == self.Status.SUCCEEDED:
            if self.response_status_code is None:
                errors["response_status_code"] = (
                    "A successful attempt must record an HTTP response status."
                )
            elif not 200 <= self.response_status_code < 300:
                errors["response_status_code"] = (
                    "A successful attempt must have a 2xx response status."
                )

        if self.status == self.Status.PROCESSING:
            if self.completed_at is not None:
                errors["completed_at"] = (
                    "A processing attempt cannot have a completion timestamp."
                )

        if (
            self.completed_at is not None
            and self.started_at is not None
            and self.completed_at < self.started_at
        ):
            errors["completed_at"] = (
                "Completion time cannot be earlier than the start time."
            )

        if self.retry_scheduled_at is not None:
            if self.status not in {
                self.Status.FAILED,
                self.Status.TIMED_OUT,
            }:
                errors["retry_scheduled_at"] = (
                    "A retry can only be scheduled after a failed or timed-out "
                    "attempt."
                )

            if not self.is_retryable:
                errors["is_retryable"] = (
                    "An attempt with a scheduled retry must be marked retryable."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.http_method:
            self.http_method = self.http_method.upper()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_terminal(self):
        return self.status in {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.TIMED_OUT,
            self.Status.ABORTED,
        }

    @property
    def succeeded(self):
        return self.status == self.Status.SUCCEEDED

    @property
    def failed(self):
        return self.status in {
            self.Status.FAILED,
            self.Status.TIMED_OUT,
        }

    @property
    def elapsed_ms(self):
        if self.duration_ms is not None:
            return self.duration_ms

        if self.started_at is None:
            return None

        end_time = self.completed_at or timezone.now()
        elapsed = (end_time - self.started_at).total_seconds()

        return max(int(elapsed * 1000), 0)