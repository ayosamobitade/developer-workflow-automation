import uuid

from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderAPIEndpoint(models.Model):
    """
    Represents an API endpoint exposed by an external payment provider.

    An endpoint defines the URL, HTTP method, environment, and operational
    settings required to communicate with a provider API. It belongs to one
    payment provider and can be independently enabled or disabled.

    Authentication credentials and access tokens must remain in the provider
    credentials domain. They must not be stored in endpoint configuration
    fields or metadata.
    """

    class Environment(models.TextChoices):
        TEST = "TEST", _("Test")
        LIVE = "LIVE", _("Live")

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
        related_name="api_endpoints",
        help_text=_("Payment provider that owns this API endpoint."),
    )

    code = models.SlugField(
        max_length=100,
        validators=[
            RegexValidator(
                regex=r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$",
                message=_(
                    "Endpoint code must contain lowercase letters, "
                    "numbers, hyphens, or underscores."
                ),
            ),
        ],
        help_text=_(
            "Unique machine-readable identifier within the provider "
            "and environment."
        ),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name of the API endpoint."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of the endpoint's purpose and behavior."),
    )

    endpoint_url = models.URLField(
        max_length=2048,
        help_text=_("Complete URL used to access this provider API endpoint."),
    )

    http_method = models.CharField(
        max_length=10,
        choices=HTTPMethod.choices,
        default=HTTPMethod.POST,
        help_text=_("HTTP method used when calling this endpoint."),
    )

    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.TEST,
        db_index=True,
        help_text=_("Provider environment in which this endpoint is used."),
    )

    api_version = models.CharField(
        max_length=50,
        blank=True,
        help_text=_("Optional API version associated with this endpoint."),
    )

    timeout_seconds = models.PositiveSmallIntegerField(
        default=30,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(300),
        ],
        help_text=_("Maximum time in seconds allowed for an API request."),
    )

    retry_attempts = models.PositiveSmallIntegerField(
        default=2,
        validators=[
            MaxValueValidator(10),
        ],
        help_text=_(
            "Maximum number of retry attempts for eligible failed requests."
        ),
    )

    retry_delay_seconds = models.PositiveSmallIntegerField(
        default=1,
        validators=[
            MaxValueValidator(300),
        ],
        help_text=_(
            "Base delay in seconds between eligible retry attempts."
        ),
    )

    default_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive default HTTP headers for requests to this endpoint. "
            "Do not store authorization headers, API keys, tokens, or secrets."
        ),
    )

    default_query_params = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive default query parameters for requests to this endpoint."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this endpoint is available for API operations."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider API endpoints."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive endpoint configuration metadata. "
            "Do not store credentials, access tokens, or sensitive financial data."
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
        verbose_name = _("Payment Provider API Endpoint")
        verbose_name_plural = _("Payment Provider API Endpoints")
        ordering = (
            "payment_provider__name",
            "environment",
            "display_order",
            "name",
        )
        indexes = [
            models.Index(
                fields=[
                    "payment_provider",
                    "environment",
                    "is_active",
                ],
                name="ppae_provider_env_active_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider",
                    "is_active",
                ],
                name="ppae_provider_active_idx",
            ),
            models.Index(
                fields=[
                    "environment",
                    "is_active",
                ],
                name="ppae_env_active_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "payment_provider",
                    "environment",
                    "code",
                ],
                name="uniq_ppae_provider_env_code",
            ),
            models.CheckConstraint(
                condition=Q(timeout_seconds__gte=1)
                & Q(timeout_seconds__lte=300),
                name="ppae_timeout_valid",
            ),
            models.CheckConstraint(
                condition=Q(retry_attempts__lte=10),
                name="ppae_retry_attempts_valid",
            ),
            models.CheckConstraint(
                condition=Q(retry_delay_seconds__lte=300),
                name="ppae_retry_delay_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.payment_provider.name} - "
            f"{self.name} ({self.environment})"
        )

    def clean(self):
        """
        Validate endpoint identity, URL, request settings, and JSON data.
        """
        super().clean()

        errors = {}

        if self.code:
            self.code = self.code.strip().lower()

            if not self.code:
                errors["code"] = _(
                    "Endpoint code cannot contain only whitespace."
                )

        if self.name:
            self.name = self.name.strip()

            if not self.name:
                errors["name"] = _(
                    "Endpoint name cannot contain only whitespace."
                )

        if self.api_version:
            self.api_version = self.api_version.strip()

        if self.endpoint_url:
            self.endpoint_url = self.endpoint_url.strip()

        if self.http_method not in self.HTTPMethod.values:
            errors["http_method"] = _("Select a valid HTTP method.")

        if self.environment not in self.Environment.values:
            errors["environment"] = _("Select a valid endpoint environment.")

        if not isinstance(self.default_headers, dict):
            errors["default_headers"] = _(
                "Default headers must be a JSON object."
            )

        if not isinstance(self.default_query_params, dict):
            errors["default_query_params"] = _(
                "Default query parameters must be a JSON object."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Endpoint metadata must be a JSON object."
            )

        if self.timeout_seconds is not None and not (
            1 <= self.timeout_seconds <= 300
        ):
            errors["timeout_seconds"] = _(
                "Timeout must be between 1 and 300 seconds."
            )

        if self.retry_attempts is not None and self.retry_attempts > 10:
            errors["retry_attempts"] = _(
                "Retry attempts cannot exceed 10."
            )

        if (
            self.retry_delay_seconds is not None
            and self.retry_delay_seconds > 300
        ):
            errors["retry_delay_seconds"] = _(
                "Retry delay cannot exceed 300 seconds."
            )

        if self.payment_provider_id:
            provider = self.payment_provider

            if self.environment == self.Environment.TEST:
                if not provider.is_test_mode_supported:
                    errors["environment"] = _(
                        "This payment provider does not support test mode."
                    )

            elif self.environment == self.Environment.LIVE:
                if not provider.is_live_mode_supported:
                    errors["environment"] = _(
                        "This payment provider does not support live mode."
                    )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize endpoint identity fields before persistence.

        Full model validation is intentionally left to callers and services.
        Django does not invoke full_clean() automatically during save().
        """
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        if self.endpoint_url:
            self.endpoint_url = self.endpoint_url.strip()

        if self.api_version:
            self.api_version = self.api_version.strip()

        if self.http_method:
            self.http_method = self.http_method.strip().upper()

        if self.environment:
            self.environment = self.environment.strip().upper()

        super().save(*args, **kwargs)