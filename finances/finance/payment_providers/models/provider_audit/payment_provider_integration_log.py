import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderIntegrationLog(models.Model):
    """
    Records integration activities between the platform and an external
    payment provider, including setup, configuration, synchronization,
    connection, testing, and deployment events.
    """

    class EventType(models.TextChoices):
        INTEGRATION_STARTED = "integration_started", _("Integration Started")
        INTEGRATION_COMPLETED = "integration_completed", _("Integration Completed")
        INTEGRATION_FAILED = "integration_failed", _("Integration Failed")
        CONFIGURATION_CREATED = "configuration_created", _("Configuration Created")
        CONFIGURATION_UPDATED = "configuration_updated", _("Configuration Updated")
        CONNECTION_ESTABLISHED = "connection_established", _("Connection Established")
        CONNECTION_LOST = "connection_lost", _("Connection Lost")
        AUTHENTICATION_SUCCEEDED = "authentication_succeeded", _("Authentication Succeeded")
        AUTHENTICATION_FAILED = "authentication_failed", _("Authentication Failed")
        API_TEST = "api_test", _("API Test")
        WEBHOOK_CONFIGURED = "webhook_configured", _("Webhook Configured")
        SYNCHRONIZATION_STARTED = "synchronization_started", _("Synchronization Started")
        SYNCHRONIZATION_COMPLETED = "synchronization_completed", _("Synchronization Completed")
        SYNCHRONIZATION_FAILED = "synchronization_failed", _("Synchronization Failed")
        ENVIRONMENT_CHANGED = "environment_changed", _("Environment Changed")
        DEPLOYMENT_STARTED = "deployment_started", _("Deployment Started")
        DEPLOYMENT_COMPLETED = "deployment_completed", _("Deployment Completed")
        DEPLOYMENT_FAILED = "deployment_failed", _("Deployment Failed")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        IN_PROGRESS = "in_progress", _("In Progress")
        SUCCESS = "success", _("Success")
        FAILED = "failed", _("Failed")
        PARTIAL = "partial", _("Partially Successful")
        CANCELLED = "cancelled", _("Cancelled")
        SKIPPED = "skipped", _("Skipped")

    class Environment(models.TextChoices):
        TEST = "test", _("Test")
        LIVE = "live", _("Live")
        BOTH = "both", _("Both")
        UNKNOWN = "unknown", _("Unknown")

    class Severity(models.TextChoices):
        DEBUG = "debug", _("Debug")
        INFO = "info", _("Information")
        WARNING = "warning", _("Warning")
        ERROR = "error", _("Error")
        CRITICAL = "critical", _("Critical")

    class TriggerType(models.TextChoices):
        MANUAL = "manual", _("Manual")
        AUTOMATIC = "automatic", _("Automatic")
        SCHEDULED = "scheduled", _("Scheduled")
        SYSTEM = "system", _("System")
        WEBHOOK = "webhook", _("Webhook")
        API = "api", _("API")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="integration_logs",
        help_text=_("Payment provider associated with this integration event."),
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
        db_index=True,
        help_text=_("Type of integration activity recorded."),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Outcome or current progress of the integration activity."),
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
        help_text=_("Provider environment in which the activity occurred."),
    )

    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text=_("Severity level of the integration event."),
    )

    trigger_type = models.CharField(
        max_length=20,
        choices=TriggerType.choices,
        default=TriggerType.MANUAL,
        help_text=_("Mechanism that initiated the integration activity."),
    )

    reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Internal or external reference identifying the event."),
    )

    correlation_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Identifier used to correlate related integration events."),
    )

    operation = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Name of the integration operation performed."),
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Short descriptive name for the integration event."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Detailed description of the integration activity."),
    )

    message = models.TextField(
        blank=True,
        help_text=_("Human-readable event message."),
    )

    request_data = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Non-sensitive request information associated with the event."),
    )

    response_data = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Non-sensitive response information associated with the event."),
    )

    context = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional structured context for the integration event."),
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_("Error code returned or generated during the activity."),
    )

    error_message = models.TextField(
        blank=True,
        help_text=_("Description of an error encountered during integration."),
    )

    initiated_by = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("User, service, or system that initiated the activity."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Application component or external source that generated the event."),
    )

    duration_ms = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=_("Duration of the integration activity in milliseconds."),
    )

    retry_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Number of retries performed for this activity."),
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Time when the integration activity started."),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Time when the integration activity completed."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this integration log record is active."),
    )

    is_sensitive = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether the event contains information requiring restricted handling."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive integration metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Integration Log")
        verbose_name_plural = _("Payment Provider Integration Logs")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider", "event_type", "status"],
                name="ppil_provider_event_status_idx",
            ),
            models.Index(
                fields=["provider", "environment", "-created_at"],
                name="ppil_provider_env_created_idx",
            ),
            models.Index(
                fields=["status", "severity", "-created_at"],
                name="ppil_status_severity_created_idx",
            ),
            models.Index(
                fields=["correlation_id", "created_at"],
                name="ppil_correlation_created_idx",
            ),
            models.Index(
                fields=["event_type", "is_active", "-created_at"],
                name="ppil_event_active_created_idx",
            ),
            models.Index(
                fields=["started_at", "completed_at"],
                name="ppil_execution_period_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(completed_at__isnull=True)
                    | Q(completed_at__gte=models.F("started_at"))
                ),
                name="ppil_completion_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status__in=[
                        "pending",
                        "in_progress",
                        "cancelled",
                        "skipped",
                    ])
                    | Q(completed_at__isnull=False)
                ),
                name="ppil_terminal_status_completed",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_event_type_display()
        return f"{self.provider_id}: {label} ({self.status})"

    def clean(self):
        super().clean()
        errors = {}

        text_fields = (
            "reference",
            "correlation_id",
            "operation",
            "name",
            "description",
            "message",
            "error_code",
            "error_message",
            "initiated_by",
            "source",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, value.strip())

        dictionary_fields = (
            "request_data",
            "response_data",
            "context",
            "metadata",
        )

        for field_name in dictionary_fields:
            value = getattr(self, field_name)
            if value is None:
                setattr(self, field_name, {})
            elif not isinstance(value, dict):
                errors[field_name] = _("This field must be a dictionary.")

        if self.started_at and self.completed_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = _(
                    "Completion time cannot precede the start time."
                )

        completed_statuses = {
            self.Status.SUCCESS,
            self.Status.FAILED,
            self.Status.PARTIAL,
        }

        if self.status in completed_statuses and self.completed_at is None:
            errors["completed_at"] = _(
                "A completed integration status requires a completion time."
            )

        if (
            self.status == self.Status.IN_PROGRESS
            and self.started_at is None
        ):
            errors["started_at"] = _(
                "An in-progress integration activity requires a start time."
            )

        if self.status == self.Status.SUCCESS and self.error_code:
            errors["error_code"] = _(
                "A successful integration event cannot have an error code."
            )

        if self.status == self.Status.SUCCESS and self.error_message:
            errors["error_message"] = _(
                "A successful integration event cannot have an error message."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        text_fields = (
            "reference",
            "correlation_id",
            "operation",
            "name",
            "description",
            "message",
            "error_code",
            "error_message",
            "initiated_by",
            "source",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, value.strip())

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_completed(self):
        return self.completed_at is not None

    @property
    def is_successful(self):
        return self.status == self.Status.SUCCESS

    @property
    def is_failed(self):
        return self.status == self.Status.FAILED

    @property
    def is_in_progress(self):
        return self.status == self.Status.IN_PROGRESS

    @property
    def requires_attention(self):
        return self.severity in {
            self.Severity.WARNING,
            self.Severity.ERROR,
            self.Severity.CRITICAL,
        } or self.status in {
            self.Status.FAILED,
            self.Status.PARTIAL,
        }

    @property
    def duration_seconds(self):
        if self.duration_ms is not None:
            return self.duration_ms / 1000

        if self.started_at is None:
            return None

        end_time = self.completed_at or timezone.now()
        return max(0, (end_time - self.started_at).total_seconds())

    @property
    def is_long_running(self):
        if self.started_at is None or self.completed_at is not None:
            return False

        return (timezone.now() - self.started_at).total_seconds() > 300