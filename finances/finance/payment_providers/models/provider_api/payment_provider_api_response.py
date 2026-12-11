import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderAPIResponse(models.Model):
    """
    Records the HTTP response received for an outbound payment provider API
    request.

    Each API request may have at most one associated response. This model
    stores response status, HTTP metadata, content, and timing information.

    Response headers and content must be reviewed and sanitized before
    persistence. Authentication credentials, access tokens, cookies,
    cardholder data, payment credentials, and other sensitive information
    must never be stored in unredacted form.

    Structured errors associated with a request belong to the related API
    error model. This model records the provider's response rather than
    duplicating request or error lifecycle information.
    """

    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", _("Received")
        EMPTY = "EMPTY", _("Empty response")
        INVALID = "INVALID", _("Invalid response")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    api_request = models.OneToOneField(
        "payment_providers.PaymentProviderAPIRequest",
        on_delete=models.PROTECT,
        related_name="response",
        help_text=_(
            "Outbound payment provider API request associated with this response."
        ),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RECEIVED,
        db_index=True,
        help_text=_("Processing status of the received API response."),
    )

    http_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(100),
            MaxValueValidator(599),
        ],
        db_index=True,
        help_text=_(
            "HTTP status code returned by the payment provider, when available."
        ),
    )

    response_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Sanitized response headers. Cookies, authentication credentials, "
            "tokens, and other sensitive header values must be excluded or "
            "redacted."
        ),
    )

    response_body = models.TextField(
        blank=True,
        help_text=_(
            "Sanitized raw response body. Sensitive payment information, "
            "credentials, tokens, and other confidential data must be excluded "
            "or redacted before storage."
        ),
    )

    response_payload = models.JSONField(
        null=True,
        blank=True,
        help_text=_(
            "Parsed JSON response payload, when the provider returns valid "
            "JSON. Sensitive values must be excluded or redacted."
        ),
    )

    content_type = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Content type declared by the provider response."),
    )

    content_length = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=_(
            "Response content length in bytes, when available."
        ),
    )

    received_at = models.DateTimeField(
        db_index=True,
        help_text=_("Timestamp when the provider response was received."),
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_(
            "Elapsed time in milliseconds between request execution start "
            "and response receipt."
        ),
    )

    is_successful = models.BooleanField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_(
            "Whether the HTTP response represents a successful HTTP status. "
            "Null when the HTTP status code is unavailable."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive response metadata. Credentials, tokens, "
            "cookies, and sensitive financial information must not be stored."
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
        verbose_name = _("Payment Provider API Response")
        verbose_name_plural = _("Payment Provider API Responses")
        ordering = ("-received_at",)
        indexes = [
            models.Index(
                fields=["status", "received_at"],
                name="ppares_status_received_idx",
            ),
            models.Index(
                fields=["http_status_code", "received_at"],
                name="ppares_http_received_idx",
            ),
            models.Index(
                fields=["is_successful", "received_at"],
                name="ppares_success_received_idx",
            ),
            models.Index(
                fields=["content_type", "received_at"],
                name="ppares_content_received_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(http_status_code__isnull=True)
                    | (
                        Q(http_status_code__gte=100)
                        & Q(http_status_code__lte=599)
                    )
                ),
                name="ppares_http_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="RECEIVED")
                    | Q(status="EMPTY")
                    | Q(status="INVALID")
                ),
                name="ppares_status_valid",
            ),
        ]

    def __str__(self):
        status_code = (
            self.http_status_code
            if self.http_status_code is not None
            else "No HTTP status"
        )
        return (
            f"Response for {self.api_request.reference} "
            f"({status_code})"
        )

    def clean(self):
        """
        Validate response status, HTTP metadata, and request relationships.
        """
        super().clean()

        errors = {}

        if self.status not in self.Status.values:
            errors["status"] = _(
                "Select a valid API response status."
            )

        if self.http_status_code is not None and not (
            100 <= self.http_status_code <= 599
        ):
            errors["http_status_code"] = _(
                "HTTP status code must be between 100 and 599."
            )

        if not isinstance(self.response_headers, dict):
            errors["response_headers"] = _(
                "Response headers must be a JSON object."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Response metadata must be a JSON object."
            )

        if self.content_length is not None and self.content_length < 0:
            errors["content_length"] = _(
                "Response content length cannot be negative."
            )

        if self.duration_ms is not None and self.duration_ms < 0:
            errors["duration_ms"] = _(
                "Response duration cannot be negative."
            )

        if self.http_status_code is None:
            if self.is_successful is not None:
                errors["is_successful"] = _(
                    "Response success cannot be determined without an HTTP "
                    "status code."
                )
        else:
            expected_success = 200 <= self.http_status_code < 300

            if (
                self.is_successful is not None
                and self.is_successful != expected_success
            ):
                errors["is_successful"] = _(
                    "Response success must match the HTTP status code."
                )

        if self.status == self.Status.EMPTY:
            if self.response_body:
                errors["response_body"] = _(
                    "An empty response cannot contain a response body."
                )

            if self.response_payload is not None:
                errors["response_payload"] = _(
                    "An empty response cannot contain a parsed response payload."
                )

        if self.status == self.Status.INVALID and self.response_payload is not None:
            errors["response_payload"] = _(
                "An invalid response cannot contain a parsed JSON payload."
            )

        if self.api_request_id:
            request = self.api_request

            if request.started_at and self.received_at:
                if self.received_at < request.started_at:
                    errors["received_at"] = _(
                        "Response receipt time cannot be earlier than "
                        "the associated request start time."
                    )

            if (
                self.duration_ms is not None
                and request.started_at
                and self.received_at
            ):
                elapsed_ms = max(
                    0,
                    round(
                        (
                            self.received_at - request.started_at
                        ).total_seconds()
                        * 1000
                    ),
                )

                if self.duration_ms != elapsed_ms:
                    errors["duration_ms"] = _(
                        "Response duration must match the elapsed time "
                        "between request start and response receipt."
                    )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize response metadata before persistence.

        Full model validation is intentionally left to callers and services.
        Django does not invoke full_clean() automatically during save().
        """
        if self.status:
            self.status = self.status.strip().upper()

        if self.content_type:
            self.content_type = self.content_type.strip()

        super().save(*args, **kwargs)