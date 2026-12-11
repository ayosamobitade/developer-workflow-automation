import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderAPIRequest(models.Model):
    """
    Records an outbound API request made to a payment provider.

    This model captures request configuration, execution state, timing, and
    non-sensitive diagnostic information. Authentication credentials,
    authorization headers, API keys, access tokens, and other secrets must
    never be stored in request headers, payloads, or metadata.

    Response content belongs to the related API response model, while
    structured request failures belong to the API error model.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        PROCESSING = "PROCESSING", _("Processing")
        SUCCEEDED = "SUCCEEDED", _("Succeeded")
        FAILED = "FAILED", _("Failed")
        TIMEOUT = "TIMEOUT", _("Timed out")
        CANCELLED = "CANCELLED", _("Cancelled")

    class HTTPMethod(models.TextChoices):
        GET = "GET", _("GET")
        POST = "POST", _("POST")
        PUT = "PUT", _("PUT")
        PATCH = "PATCH", _("PATCH")
        DELETE = "DELETE", _("DELETE")
        HEAD = "HEAD", _("HEAD")
        OPTIONS = "OPTIONS", _("OPTIONS")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="api_requests",
        help_text=_("Payment provider that received this API request."),
    )

    api_endpoint = models.ForeignKey(
        "payment_providers.PaymentProviderAPIEndpoint",
        on_delete=models.PROTECT,
        related_name="api_requests",
        null=True,
        blank=True,
        help_text=_(
            "Configured provider API endpoint used for this request, "
            "when the request was made through a registered endpoint."
        ),
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        help_text=_("Unique internal reference for this API request."),
    )

    external_reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional request reference assigned by the payment provider."
        ),
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_(
            "Non-secret idempotency key used to prevent duplicate operations."
        ),
    )

    environment = models.CharField(
        max_length=10,
        choices=[
            ("TEST", _("Test")),
            ("LIVE", _("Live")),
        ],
        db_index=True,
        help_text=_("Provider environment targeted by this request."),
    )

    http_method = models.CharField(
        max_length=10,
        choices=HTTPMethod.choices,
        default=HTTPMethod.POST,
        help_text=_("HTTP method used for the outbound request."),
    )

    request_url = models.URLField(
        max_length=2048,
        help_text=_("Complete URL targeted by the outbound API request."),
    )

    request_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive request headers. Authorization headers, API keys, "
            "tokens, cookies, and other secrets must be redacted or excluded."
        ),
    )

    request_query_params = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive query parameters included in the API request."
        ),
    )

    request_payload = models.JSONField(
        null=True,
        blank=True,
        help_text=_(
            "Request payload containing only data approved for operational "
            "logging. Sensitive payment data and authentication secrets must "
            "be excluded or appropriately redacted."
        ),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Execution status of the API request."),
    )

    attempt_number = models.PositiveSmallIntegerField(
        default=1,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
        help_text=_("Sequential attempt number for this request operation."),
    )

    timeout_seconds = models.PositiveSmallIntegerField(
        default=30,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(300),
        ],
        help_text=_("Maximum duration allowed for the API request."),
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Timestamp when request execution started."),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Timestamp when request execution completed."),
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Measured request execution duration in milliseconds."),
    )

    retryable = models.BooleanField(
        default=False,
        help_text=_("Whether the failed request may be retried."),
    )

    retry_count = models.PositiveSmallIntegerField(
        default=0,
        validators=[
            MaxValueValidator(100),
        ],
        help_text=_("Number of retries performed for this request operation."),
    )

    correlation_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional correlation identifier for tracing related operations."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive request execution metadata. "
            "Credentials, tokens, and sensitive financial information "
            "must not be stored here."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider API Request")
        verbose_name_plural = _("Payment Provider API Requests")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["payment_provider", "status", "created_at"],
                name="ppar_provider_status_created_idx",
            ),
            models.Index(
                fields=["payment_provider", "environment", "created_at"],
                name="ppar_provider_env_created_idx",
            ),
            models.Index(
                fields=["api_endpoint", "status"],
                name="ppar_endpoint_status_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="ppar_status_created_idx",
            ),
            models.Index(
                fields=["correlation_id", "created_at"],
                name="ppar_correlation_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(attempt_number__gte=1)
                & Q(attempt_number__lte=100),
                name="ppar_attempt_number_valid",
            ),
            models.CheckConstraint(
                condition=Q(timeout_seconds__gte=1)
                & Q(timeout_seconds__lte=300),
                name="ppar_timeout_valid",
            ),
            models.CheckConstraint(
                condition=Q(retry_count__lte=100),
                name="ppar_retry_count_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("started_at"))
                ),
                name="ppar_completion_after_start",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status__in=["PENDING", "PROCESSING"])
                    | Q(completed_at__isnull=False)
                ),
                name="ppar_terminal_status_completed",
            ),
        ]

    def __str__(self):
        return f"{self.reference} - {self.payment_provider.name} ({self.status})"

    def clean(self):
        """
        Validate provider ownership, environment, request configuration,
        and execution timing.
        """
        super().clean()

        errors = {}

        if self.reference:
            self.reference = self.reference.strip()

            if not self.reference:
                errors["reference"] = _(
                    "Request reference cannot contain only whitespace."
                )

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        if self.request_url:
            self.request_url = self.request_url.strip()

        if self.environment not in ("TEST", "LIVE"):
            errors["environment"] = _(
                "Select a valid provider environment."
            )

        if self.http_method not in self.HTTPMethod.values:
            errors["http_method"] = _("Select a valid HTTP method.")

        if self.status not in self.Status.values:
            errors["status"] = _("Select a valid request status.")

        if not isinstance(self.request_headers, dict):
            errors["request_headers"] = _(
                "Request headers must be a JSON object."
            )

        if not isinstance(self.request_query_params, dict):
            errors["request_query_params"] = _(
                "Request query parameters must be a JSON object."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Request metadata must be a JSON object."
            )

        if self.timeout_seconds is not None and not (
            1 <= self.timeout_seconds <= 300
        ):
            errors["timeout_seconds"] = _(
                "Timeout must be between 1 and 300 seconds."
            )

        if self.attempt_number is not None and not (
            1 <= self.attempt_number <= 100
        ):
            errors["attempt_number"] = _(
                "Attempt number must be between 1 and 100."
            )

        if self.retry_count is not None and self.retry_count > 100:
            errors["retry_count"] = _(
                "Retry count cannot exceed 100."
            )

        if (
            self.started_at
            and self.completed_at
            and self.completed_at < self.started_at
        ):
            errors["completed_at"] = _(
                "Completion time cannot be earlier than start time."
            )

        terminal_statuses = {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.TIMEOUT,
            self.Status.CANCELLED,
        }

        if (
            self.status in terminal_statuses
            and self.completed_at is None
        ):
            errors["completed_at"] = _(
                "Completed requests must have a completion timestamp."
            )

        if self.api_endpoint_id:
            endpoint = self.api_endpoint

            if self.payment_provider_id and (
                endpoint.payment_provider_id != self.payment_provider_id
            ):
                errors["api_endpoint"] = _(
                    "The selected endpoint does not belong to this payment provider."
                )

            if self.environment and endpoint.environment != self.environment:
                errors["environment"] = _(
                    "Request environment must match the selected API endpoint."
                )

            if self.http_method and endpoint.http_method != self.http_method:
                errors["http_method"] = _(
                    "Request HTTP method must match the selected API endpoint."
                )

        if self.payment_provider_id:
            provider = self.payment_provider

            if self.environment == "TEST" and not provider.is_test_mode_supported:
                errors["environment"] = _(
                    "This payment provider does not support test mode."
                )

            elif (
                self.environment == "LIVE"
                and not provider.is_live_mode_supported
            ):
                errors["environment"] = _(
                    "This payment provider does not support live mode."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize request identifiers and execution fields before saving.

        Full model validation is intentionally left to callers and services.
        Django does not invoke full_clean() automatically during save().
        """
        if self.reference:
            self.reference = self.reference.strip()

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        if self.request_url:
            self.request_url = self.request_url.strip()

        if self.environment:
            self.environment = self.environment.strip().upper()

        if self.http_method:
            self.http_method = self.http_method.strip().upper()

        if self.status:
            self.status = self.status.strip().upper()

        super().save(*args, **kwargs)