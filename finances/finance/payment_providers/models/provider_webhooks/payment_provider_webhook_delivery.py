import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentProviderWebhookDelivery(models.Model):
    """
    Tracks the delivery of a webhook event to a configured provider endpoint.

    A delivery represents one logical attempt to deliver an event to an endpoint.
    Individual network executions and retries are tracked by
    PaymentProviderWebhookAttempt.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Failed"
        RETRYING = "RETRYING", "Retrying"
        CANCELLED = "CANCELLED", "Cancelled"
        EXHAUSTED = "EXHAUSTED", "Retries Exhausted"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    endpoint = models.ForeignKey(
        "payment_providers.PaymentProviderWebhookEndpoint",
        on_delete=models.PROTECT,
        related_name="deliveries",
    )

    event = models.ForeignKey(
        "payment_providers.PaymentProviderWebhookEvent",
        on_delete=models.PROTECT,
        related_name="deliveries",
    )

    delivery_reference = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        help_text="Unique reference identifying this logical webhook delivery.",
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
        help_text="Immutable payload snapshot used for this delivery.",
    )

    payload_hash = models.CharField(
        max_length=128,
        blank=True,
        help_text="Hash of the serialized payload snapshot.",
    )

    event_type = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
    )

    event_reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
    )

    http_method = models.CharField(
        max_length=10,
        default="POST",
    )

    request_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text="Non-sensitive headers associated with the delivery.",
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
        help_text="Response body from the most recent delivery attempt.",
    )

    response_received_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    maximum_attempts = models.PositiveIntegerField(
        default=5,
    )

    next_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    scheduled_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    delivered_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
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
        db_table = "payment_provider_webhook_deliveries"
        verbose_name = "Payment Provider Webhook Delivery"
        verbose_name_plural = "Payment Provider Webhook Deliveries"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=("endpoint", "status", "next_attempt_at"),
                name="ppwh_del_ep_st_next_idx",
            ),
            models.Index(
                fields=("event", "endpoint"),
                name="ppwh_del_event_ep_idx",
            ),
            models.Index(
                fields=("status", "scheduled_at"),
                name="ppwh_del_st_sched_idx",
            ),
            models.Index(
                fields=("is_active", "status"),
                name="ppwh_del_active_st_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(maximum_attempts__gte=1),
                name="ppwh_del_max_attempts_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_count__gte=0),
                name="ppwh_del_attempt_count_gte_0",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_count__lte=models.F("maximum_attempts")),
                name="ppwh_del_attempts_lte_max",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(response_status_code__isnull=True)
                    | models.Q(
                        response_status_code__gte=100,
                        response_status_code__lte=599,
                    )
                ),
                name="ppwh_del_response_code_valid",
            ),
        ]

    def __str__(self):
        return f"{self.delivery_reference} ({self.status})"

    def clean(self):
        super().clean()
        errors = {}

        if self.payload is not None and not isinstance(self.payload, dict):
            errors["payload"] = "Payload must be a JSON object."

        if self.request_headers is not None and not isinstance(
            self.request_headers,
            dict,
        ):
            errors["request_headers"] = "Request headers must be a JSON object."

        if self.response_headers is not None and not isinstance(
            self.response_headers,
            dict,
        ):
            errors["response_headers"] = "Response headers must be a JSON object."

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.maximum_attempts is not None and self.maximum_attempts < 1:
            errors["maximum_attempts"] = "Maximum attempts must be at least one."

        if (
            self.attempt_count is not None
            and self.maximum_attempts is not None
            and self.attempt_count > self.maximum_attempts
        ):
            errors["attempt_count"] = (
                "Attempt count cannot exceed the maximum number of attempts."
            )

        if self.http_method and self.http_method.upper() != self.http_method:
            errors["http_method"] = "HTTP method must use uppercase characters."

        if self.status == self.Status.DELIVERED and self.delivered_at is None:
            errors["delivered_at"] = (
                "A successfully delivered webhook must have a delivery timestamp."
            )

        if self.status == self.Status.CANCELLED and self.cancelled_at is None:
            errors["cancelled_at"] = (
                "A cancelled delivery must have a cancellation timestamp."
            )

        if self.status == self.Status.EXHAUSTED:
            if self.attempt_count < self.maximum_attempts:
                errors["status"] = (
                    "A delivery can be exhausted only after reaching its "
                    "maximum number of attempts."
                )

        if self.status == self.Status.PROCESSING and self.started_at is None:
            errors["started_at"] = (
                "A processing delivery must have a start timestamp."
            )

        if self.status == self.Status.RETRYING and self.next_attempt_at is None:
            errors["next_attempt_at"] = (
                "A retrying delivery must have a scheduled next attempt."
            )

        if self.status == self.Status.DELIVERED and self.is_active:
            errors["is_active"] = (
                "A completed delivery cannot remain active."
            )

        if self.status in {
            self.Status.CANCELLED,
            self.Status.EXHAUSTED,
        } and self.is_active:
            errors["is_active"] = (
                "A cancelled or exhausted delivery cannot remain active."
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
            self.Status.DELIVERED,
            self.Status.CANCELLED,
            self.Status.EXHAUSTED,
        }

    @property
    def can_retry(self):
        return (
            self.is_active
            and self.status in {
                self.Status.PENDING,
                self.Status.FAILED,
                self.Status.RETRYING,
            }
            and self.attempt_count < self.maximum_attempts
        )

    @property
    def remaining_attempts(self):
        return max(self.maximum_attempts - self.attempt_count, 0)