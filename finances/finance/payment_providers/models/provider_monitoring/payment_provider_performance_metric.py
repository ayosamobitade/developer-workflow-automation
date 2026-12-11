import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderPerformanceMetric(models.Model):
    """
    Stores time-series performance measurements for a payment provider.

    Metrics can represent response latency, transaction success rates,
    throughput, error rates, availability, and other operational measurements.
    Each record preserves the measurement value, unit, collection source,
    timestamp, and optional contextual metadata.
    """

    class MetricType(models.TextChoices):
        RESPONSE_TIME = "response_time", _("Response Time")
        SUCCESS_RATE = "success_rate", _("Success Rate")
        FAILURE_RATE = "failure_rate", _("Failure Rate")
        TRANSACTION_THROUGHPUT = (
            "transaction_throughput",
            _("Transaction Throughput"),
        )
        ERROR_RATE = "error_rate", _("Error Rate")
        AVAILABILITY = "availability", _("Availability")
        CPU_USAGE = "cpu_usage", _("CPU Usage")
        MEMORY_USAGE = "memory_usage", _("Memory Usage")
        CUSTOM = "custom", _("Custom")

    class Unit(models.TextChoices):
        MILLISECONDS = "ms", _("Milliseconds")
        SECONDS = "seconds", _("Seconds")
        PERCENTAGE = "percent", _("Percentage")
        COUNT = "count", _("Count")
        REQUESTS_PER_SECOND = "requests_per_second", _("Requests Per Second")
        BYTES = "bytes", _("Bytes")
        KILOBYTES = "kilobytes", _("Kilobytes")
        MEGABYTES = "megabytes", _("Megabytes")
        GIGABYTES = "gigabytes", _("Gigabytes")
        NONE = "none", _("No Unit")
        CUSTOM = "custom", _("Custom")

    class Environment(models.TextChoices):
        TEST = "test", _("Test")
        LIVE = "live", _("Live")
        UNKNOWN = "unknown", _("Unknown")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="performance_metrics",
        help_text=_("Payment provider associated with this measurement."),
    )

    metric_type = models.CharField(
        max_length=50,
        choices=MetricType.choices,
        db_index=True,
        help_text=_("Category of performance measurement."),
    )

    metric_name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_(
            "Optional descriptive name for the metric, especially for "
            "custom measurements."
        ),
    )

    value = models.DecimalField(
        max_digits=24,
        decimal_places=8,
        help_text=_("Numeric value recorded for this performance measurement."),
    )

    unit = models.CharField(
        max_length=30,
        choices=Unit.choices,
        default=Unit.NONE,
        help_text=_("Unit used to interpret the recorded measurement value."),
    )

    custom_unit = models.CharField(
        max_length=50,
        blank=True,
        help_text=_("Unit description when the measurement uses a custom unit."),
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
        help_text=_("Provider environment in which the measurement was taken."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_(
            "Origin of the measurement, such as a health monitor, "
            "transaction processor, integration, or administrator."
        ),
    )

    measurement_key = models.CharField(
        max_length=150,
        blank=True,
        help_text=_(
            "Optional identifier used to group related measurements or "
            "distinguish measurement dimensions."
        ),
    )

    measured_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time when the performance measurement occurred."),
    )

    recorded_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text=_("Date and time when the measurement was stored."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive measurement context, such as endpoint, "
            "region, HTTP status, or monitoring details."
        ),
    )

    class Meta:
        verbose_name = _("Payment Provider Performance Metric")
        verbose_name_plural = _("Payment Provider Performance Metrics")
        ordering = ("-measured_at", "-recorded_at")
        indexes = [
            models.Index(
                fields=["provider", "-measured_at"],
                name="pppm_provider_measured_idx",
            ),
            models.Index(
                fields=["provider", "metric_type", "-measured_at"],
                name="pppm_provider_type_idx",
            ),
            models.Index(
                fields=["metric_type", "-measured_at"],
                name="pppm_type_measured_idx",
            ),
            models.Index(
                fields=["environment", "-measured_at"],
                name="pppm_env_measured_idx",
            ),
            models.Index(
                fields=["source", "-measured_at"],
                name="pppm_source_measured_idx",
            ),
            models.Index(
                fields=["provider", "measurement_key", "-measured_at"],
                name="pppm_provider_key_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(value__gte=0),
                name="pppm_value_non_negative",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(metric_type=MetricType.CUSTOM)
                    | ~Q(metric_name="")
                ),
                name="pppm_custom_metric_name_required",
            ),
            models.CheckConstraint(
                condition=(
                    Q(unit=Unit.CUSTOM, custom_unit__gt="")
                    | (
                        ~Q(unit=Unit.CUSTOM)
                        & Q(custom_unit="")
                    )
                ),
                name="pppm_custom_unit_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    Q(metric_type=MetricType.SUCCESS_RATE)
                    | Q(metric_type=MetricType.FAILURE_RATE)
                    | Q(metric_type=MetricType.ERROR_RATE)
                    | Q(metric_type=MetricType.AVAILABILITY)
                    | Q(value__lte=100)
                ),
                name="pppm_percentage_metric_max_100",
            ),
        ]

    def __str__(self):
        metric_label = self.metric_name or self.get_metric_type_display()
        unit_label = self.custom_unit or self.get_unit_display()

        return (
            f"{self.provider} - {metric_label}: "
            f"{self.value} {unit_label} ({self.measured_at})"
        )

    def clean(self):
        super().clean()

        errors = {}

        if self.source:
            self.source = self.source.strip().lower()

        if self.metric_name:
            self.metric_name = self.metric_name.strip()

        if self.measurement_key:
            self.measurement_key = self.measurement_key.strip()

        if self.custom_unit:
            self.custom_unit = self.custom_unit.strip().lower()

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Performance metric metadata must be a dictionary."
            )

        if self.value is not None and self.value < 0:
            errors["value"] = _(
                "Performance metric values cannot be negative."
            )

        percentage_metrics = {
            self.MetricType.SUCCESS_RATE,
            self.MetricType.FAILURE_RATE,
            self.MetricType.ERROR_RATE,
            self.MetricType.AVAILABILITY,
        }

        if (
            self.metric_type in percentage_metrics
            and self.value is not None
            and self.value > 100
        ):
            errors["value"] = _(
                "Percentage-based performance metrics cannot exceed 100."
            )

        if (
            self.metric_type == self.MetricType.CUSTOM
            and not self.metric_name
        ):
            errors["metric_name"] = _(
                "A descriptive name is required for custom metrics."
            )

        if self.unit == self.Unit.CUSTOM and not self.custom_unit:
            errors["custom_unit"] = _(
                "A custom unit description is required when using a custom unit."
            )

        if self.unit != self.Unit.CUSTOM and self.custom_unit:
            errors["custom_unit"] = _(
                "A custom unit description can only be provided for custom units."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.source:
            self.source = self.source.strip().lower()

        if self.metric_name:
            self.metric_name = self.metric_name.strip()

        if self.measurement_key:
            self.measurement_key = self.measurement_key.strip()

        if self.custom_unit:
            self.custom_unit = self.custom_unit.strip().lower()

        self.full_clean()
        super().save(*args, **kwargs)