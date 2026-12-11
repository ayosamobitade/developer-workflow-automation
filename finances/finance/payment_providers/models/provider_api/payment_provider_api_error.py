import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderAPIError(models.Model):
    """
    Records structured errors encountered during payment provider API
    request execution.

    An API request may produce multiple structured errors. An error may
    optionally reference the HTTP response associated with the request.
    This supports recording provider-declared errors, request validation
    failures, authentication failures, network problems, timeouts, and
    response-processing failures.

    The API request is the authoritative execution record. HTTP response
    status, headers, and response content remain the responsibility of
    PaymentProviderAPIResponse.

    Error messages, descriptions, details, and metadata must be sanitized
    before persistence. Authentication credentials, API keys, access
    tokens, cookies, private keys, cardholder data, payment credentials,
    and other sensitive information must never be stored unredacted.
    """

    class ErrorType(models.TextChoices):
        VALIDATION = "VALIDATION", _("Validation")
        AUTHENTICATION = "AUTHENTICATION", _("Authentication")
        AUTHORIZATION = "AUTHORIZATION", _("Authorization")
        NOT_FOUND = "NOT_FOUND", _("Not found")
        CONFLICT = "CONFLICT", _("Conflict")
        RATE_LIMIT = "RATE_LIMIT", _("Rate limit")
        BUSINESS = "BUSINESS", _("Business rule")
        NETWORK = "NETWORK", _("Network")
        TIMEOUT = "TIMEOUT", _("Timeout")
        SERVER = "SERVER", _("Server")
        CONFIGURATION = "CONFIGURATION", _("Configuration")
        PARSING = "PARSING", _("Response parsing")
        REQUEST = "REQUEST", _("Request execution")
        UNKNOWN = "UNKNOWN", _("Unknown")

    class Severity(models.TextChoices):
        INFO = "INFO", _("Informational")
        WARNING = "WARNING", _("Warning")
        ERROR = "ERROR", _("Error")
        CRITICAL = "CRITICAL", _("Critical")

    class Source(models.TextChoices):
        PROVIDER = "PROVIDER", _("Payment provider")
        CLIENT = "CLIENT", _("Application client")
        TRANSPORT = "TRANSPORT", _("Transport layer")
        VALIDATOR = "VALIDATOR", _("Request validator")
        PARSER = "PARSER", _("Response parser")
        SYSTEM = "SYSTEM", _("System")
        UNKNOWN = "UNKNOWN", _("Unknown")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    api_request = models.ForeignKey(
        "payment_providers.PaymentProviderAPIRequest",
        on_delete=models.PROTECT,
        related_name="api_errors",
        help_text=_(
            "Outbound payment provider API request associated with this error."
        ),
    )

    api_response = models.ForeignKey(
        "payment_providers.PaymentProviderAPIResponse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="api_errors",
        help_text=_(
            "HTTP response associated with this error, when a response "
            "was received and recorded."
        ),
    )

    error_type = models.CharField(
        max_length=20,
        choices=ErrorType.choices,
        default=ErrorType.UNKNOWN,
        db_index=True,
        help_text=_("Classification of the API error."),
    )

    severity = models.CharField(
        max_length=10,
        choices=Severity.choices,
        default=Severity.ERROR,
        db_index=True,
        help_text=_("Operational severity of the API error."),
    )

    source = models.CharField(
        max_length=15,
        choices=Source.choices,
        default=Source.UNKNOWN,
        db_index=True,
        help_text=_("Component or system that reported the error."),
    )

    error_code = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Stable application-level error code used to identify "
            "the error condition."
        ),
    )

    provider_error_code = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Non-sensitive error code returned by the payment provider, "
            "when available."
        ),
    )

    provider_error_type = models.CharField(
        max_length=150,
        blank=True,
        help_text=_(
            "Provider-specific error classification or type, when available."
        ),
    )

    message = models.CharField(
        max_length=1000,
        help_text=_(
            "Sanitized human-readable summary of the API error."
        ),
    )

    description = models.TextField(
        blank=True,
        help_text=_(
            "Additional sanitized explanation of the error. "
            "Sensitive information must be excluded or redacted."
        ),
    )

    error_parameter = models.CharField(
        max_length=255,
        blank=True,
        help_text=_(
            "Non-sensitive request parameter or field associated with "
            "the error, when applicable."
        ),
    )

    error_path = models.CharField(
        max_length=500,
        blank=True,
        help_text=_(
            "Non-sensitive path identifying the location of the error "
            "within a request or response structure."
        ),
    )

    details = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Structured, sanitized error details. Credentials, tokens, "
            "payment credentials, and other sensitive values must not "
            "be stored."
        ),
    )

    is_retryable = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether the associated request may be retried after this error."
        ),
    )

    occurred_at = models.DateTimeField(
        db_index=True,
        help_text=_("Timestamp when the API error occurred."),
    )

    correlation_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional correlation identifier connecting this error "
            "to related application operations."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive diagnostic context. Credentials, "
            "tokens, cookies, and sensitive financial information "
            "must not be stored."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        verbose_name = _("Payment Provider API Error")
        verbose_name_plural = _("Payment Provider API Errors")
        ordering = ("-occurred_at", "-created_at")
        indexes = [
            models.Index(
                fields=["api_request", "occurred_at"],
                name="ppaerr_request_time_idx",
            ),
            models.Index(
                fields=["api_response", "occurred_at"],
                name="ppaerr_response_time_idx",
            ),
            models.Index(
                fields=["error_type", "occurred_at"],
                name="ppaerr_type_time_idx",
            ),
            models.Index(
                fields=["severity", "occurred_at"],
                name="ppaerr_severity_time_idx",
            ),
            models.Index(
                fields=["source", "occurred_at"],
                name="ppaerr_source_time_idx",
            ),
            models.Index(
                fields=["error_code", "occurred_at"],
                name="ppaerr_code_time_idx",
            ),
            models.Index(
                fields=["provider_error_code", "occurred_at"],
                name="ppaerr_provider_code_idx",
            ),
            models.Index(
                fields=["is_retryable", "occurred_at"],
                name="ppaerr_retryable_time_idx",
            ),
            models.Index(
                fields=["correlation_id", "occurred_at"],
                name="ppaerr_correlation_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    error_type__in=[
                        "VALIDATION",
                        "AUTHENTICATION",
                        "AUTHORIZATION",
                        "NOT_FOUND",
                        "CONFLICT",
                        "RATE_LIMIT",
                        "BUSINESS",
                        "NETWORK",
                        "TIMEOUT",
                        "SERVER",
                        "CONFIGURATION",
                        "PARSING",
                        "REQUEST",
                        "UNKNOWN",
                    ]
                ),
                name="ppaerr_type_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    severity__in=[
                        "INFO",
                        "WARNING",
                        "ERROR",
                        "CRITICAL",
                    ]
                ),
                name="ppaerr_severity_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    source__in=[
                        "PROVIDER",
                        "CLIENT",
                        "TRANSPORT",
                        "VALIDATOR",
                        "PARSER",
                        "SYSTEM",
                        "UNKNOWN",
                    ]
                ),
                name="ppaerr_source_valid",
            ),
        ]

    def __str__(self):
        identifier = self.error_code or self.provider_error_code or self.error_type
        return (
            f"{identifier} - API request "
            f"{self.api_request.reference}"
        )

    def clean(self):
        """
        Validate error classification, structured data, and request
        and response relationships.
        """
        super().clean()

        errors = {}

        if self.error_type not in self.ErrorType.values:
            errors["error_type"] = _(
                "Select a valid API error type."
            )

        if self.severity not in self.Severity.values:
            errors["severity"] = _(
                "Select a valid API error severity."
            )

        if self.source not in self.Source.values:
            errors["source"] = _(
                "Select a valid API error source."
            )

        if not isinstance(self.details, dict):
            errors["details"] = _(
                "Error details must be a JSON object."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Error metadata must be a JSON object."
            )

        if self.message and self.message != self.message.strip():
            errors["message"] = _(
                "Error message cannot contain leading or trailing whitespace."
            )

        textual_fields = (
            "error_code",
            "provider_error_code",
            "provider_error_type",
            "description",
            "error_parameter",
            "error_path",
            "correlation_id",
        )

        for field_name in textual_fields:
            value = getattr(self, field_name)

            if value and value != value.strip():
                errors[field_name] = _(
                    "This field cannot contain leading or trailing whitespace."
                )

        if self.api_request_id and self.api_response_id:
            response = self.api_response

            if response.api_request_id != self.api_request_id:
                errors["api_response"] = _(
                    "The selected API response does not belong to "
                    "the associated API request."
                )

            if (
                response.received_at
                and self.occurred_at
                and self.occurred_at < response.received_at
                and self.source == self.Source.PROVIDER
            ):
                errors["occurred_at"] = _(
                    "A provider response error cannot occur before "
                    "the associated response was received."
                )

        if self.api_request_id:
            request = self.api_request

            if (
                request.started_at
                and self.occurred_at
                and self.occurred_at < request.started_at
            ):
                errors["occurred_at"] = _(
                    "API error occurrence time cannot be earlier than "
                    "the associated request start time."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize textual identifiers before persistence.

        Full model validation is intentionally left to callers and services.
        Django does not invoke full_clean() automatically during save().
        """
        if self.error_type:
            self.error_type = self.error_type.strip().upper()

        if self.severity:
            self.severity = self.severity.strip().upper()

        if self.source:
            self.source = self.source.strip().upper()

        if self.error_code:
            self.error_code = self.error_code.strip()

        if self.provider_error_code:
            self.provider_error_code = self.provider_error_code.strip()

        if self.provider_error_type:
            self.provider_error_type = self.provider_error_type.strip()

        if self.message:
            self.message = self.message.strip()

        if self.description:
            self.description = self.description.strip()

        if self.error_parameter:
            self.error_parameter = self.error_parameter.strip()

        if self.error_path:
            self.error_path = self.error_path.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        super().save(*args, **kwargs)