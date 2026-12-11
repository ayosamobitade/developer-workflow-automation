import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentProviderHealthCheck(models.Model):
    class CheckType(models.TextChoices):
        API = "api", "API"
        CONNECTIVITY = "connectivity", "Connectivity"
        AUTHENTICATION = "authentication", "Authentication"
        PAYMENT_INITIALIZATION = "payment_initialization", "Payment Initialization"
        PAYMENT_VERIFICATION = "payment_verification", "Payment Verification"
        WEBHOOK = "webhook", "Webhook"
        DATABASE = "database", "Database"
        CUSTOM = "custom", "Custom"

    class Status(models.TextChoices):
        HEALTHY = "healthy", "Healthy"
        DEGRADED = "degraded", "Degraded"
        UNHEALTHY = "unhealthy", "Unhealthy"
        TIMEOUT = "timeout", "Timeout"
        ERROR = "error", "Error"
        SKIPPED = "skipped", "Skipped"

    class Environment(models.TextChoices):
        TEST = "test", "Test"
        LIVE = "live", "Live"
        UNKNOWN = "unknown", "Unknown"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="health_checks",
    )

    check_type = models.CharField(
        max_length=40,
        choices=CheckType.choices,
        default=CheckType.API,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.HEALTHY,
        db_index=True,
    )
    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
    )

    name = models.CharField(max_length=150, blank=True)
    endpoint = models.URLField(max_length=500, blank=True)
    description = models.TextField(blank=True)

    response_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )
    response_time_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Time taken to complete the health check in milliseconds.",
    )
    timeout_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Configured timeout for the health check in milliseconds.",
    )

    error_code = models.CharField(max_length=100, blank=True)
    error_message = models.TextField(blank=True)
    response_summary = models.TextField(blank=True)

    checked_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_successful = models.BooleanField(default=True, db_index=True)
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this health check result is currently active.",
    )

    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_health_checks"
        ordering = ["-checked_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["provider", "status", "-checked_at"],
                name="pphc_prov_status_check_idx",
            ),
            models.Index(
                fields=["provider", "check_type", "-checked_at"],
                name="pphc_prov_type_check_idx",
            ),
            models.Index(
                fields=["provider", "environment", "-checked_at"],
                name="pphc_prov_env_check_idx",
            ),
            models.Index(
                fields=["is_active", "is_successful", "-checked_at"],
                name="pphc_active_success_check_idx",
            ),
            models.Index(
                fields=["status", "environment", "-checked_at"],
                name="pphc_status_env_check_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(response_time_ms__isnull=True)
                    | Q(response_time_ms__gte=0)
                ),
                name="pphc_response_time_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(timeout_ms__isnull=True)
                    | Q(timeout_ms__gt=0)
                ),
                name="pphc_timeout_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("checked_at"))
                ),
                name="pphc_completed_after_checked",
            ),
            models.CheckConstraint(
                condition=(
                    Q(response_status_code__isnull=True)
                    | Q(response_status_code__lte=599)
                ),
                name="pphc_response_status_code_valid",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_check_type_display()
        return f"{self.provider_id}: {label} ({self.status})"

    def clean(self):
        super().clean()
        errors = {}

        if self.name:
            self.name = self.name.strip()

        if self.endpoint:
            self.endpoint = self.endpoint.strip()

        if self.description:
            self.description = self.description.strip()

        if self.error_code:
            self.error_code = self.error_code.strip()

        if self.error_message:
            self.error_message = self.error_message.strip()

        if self.response_summary:
            self.response_summary = self.response_summary.strip()

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a dictionary."

        if (
            self.response_time_ms is not None
            and self.response_time_ms < 0
        ):
            errors["response_time_ms"] = (
                "Response time cannot be negative."
            )

        if self.timeout_ms is not None and self.timeout_ms < 1:
            errors["timeout_ms"] = "Timeout must be greater than zero."

        if (
            self.response_status_code is not None
            and self.response_status_code > 599
        ):
            errors["response_status_code"] = (
                "Response status code must not exceed 599."
            )

        if self.checked_at and self.completed_at:
            if self.completed_at < self.checked_at:
                errors["completed_at"] = (
                    "Completion time cannot precede the check time."
                )

        if self.status == self.Status.HEALTHY:
            if not self.is_successful:
                errors["is_successful"] = (
                    "A healthy check must be marked successful."
                )

        if self.status in {
            self.Status.DEGRADED,
            self.Status.UNHEALTHY,
            self.Status.TIMEOUT,
            self.Status.ERROR,
            self.Status.SKIPPED,
        }:
            if self.is_successful:
                errors["is_successful"] = (
                    "A non-healthy check cannot be marked successful."
                )

        if self.status == self.Status.TIMEOUT and not self.error_message:
            errors["error_message"] = (
                "A timeout check must include an error message."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.status == self.Status.HEALTHY:
            self.is_successful = True
        else:
            self.is_successful = False

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def duration_ms(self):
        if self.response_time_ms is not None:
            return self.response_time_ms

        if self.completed_at and self.checked_at:
            return int(
                (self.completed_at - self.checked_at).total_seconds()
                * 1000
            )

        return None

    @property
    def is_healthy(self):
        return (
            self.status == self.Status.HEALTHY
            and self.is_successful
        )

    @property
    def is_unhealthy(self):
        return self.status in {
            self.Status.UNHEALTHY,
            self.Status.TIMEOUT,
            self.Status.ERROR,
        }

    @property
    def has_error(self):
        return bool(self.error_code or self.error_message)

    @property
    def is_completed(self):
        return self.completed_at is not None