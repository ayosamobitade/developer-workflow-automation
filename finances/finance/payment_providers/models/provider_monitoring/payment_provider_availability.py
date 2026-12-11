import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentProviderAvailability(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        PARTIALLY_AVAILABLE = "partially_available", "Partially Available"
        UNAVAILABLE = "unavailable", "Unavailable"
        DEGRADED = "degraded", "Degraded"
        UNKNOWN = "unknown", "Unknown"
        MAINTENANCE = "maintenance", "Maintenance"

    class Environment(models.TextChoices):
        TEST = "test", "Test"
        LIVE = "live", "Live"
        UNKNOWN = "unknown", "Unknown"

    class AvailabilityType(models.TextChoices):
        CURRENT = "current", "Current"
        HISTORICAL = "historical", "Historical"
        SCHEDULED = "scheduled", "Scheduled"
        INCIDENT = "incident", "Incident"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="availability_records",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.UNKNOWN,
        db_index=True,
    )
    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
    )
    availability_type = models.CharField(
        max_length=20,
        choices=AvailabilityType.choices,
        default=AvailabilityType.CURRENT,
        db_index=True,
    )

    name = models.CharField(
        max_length=150,
        blank=True,
    )
    description = models.TextField(blank=True)

    availability_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Availability percentage for the recorded period.",
    )
    uptime_duration_seconds = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )
    downtime_duration_seconds = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Beginning of the availability period or incident.",
    )
    ended_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="End of the availability period or incident.",
    )
    checked_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )
    next_check_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_available = models.BooleanField(
        default=False,
        db_index=True,
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this availability record is currently active.",
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text="Source used to determine provider availability.",
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_availability"
        ordering = ["-checked_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["provider", "status", "-checked_at"],
                name="ppa_provider_status_idx",
            ),
            models.Index(
                fields=["provider", "environment", "-checked_at"],
                name="ppa_provider_env_idx",
            ),
            models.Index(
                fields=["provider", "is_available", "-checked_at"],
                name="ppa_provider_avail_idx",
            ),
            models.Index(
                fields=["availability_type", "is_active", "-checked_at"],
                name="ppa_type_active_idx",
            ),
            models.Index(
                fields=["started_at", "ended_at"],
                name="ppa_period_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(availability_percentage__isnull=True)
                    | (
                        Q(availability_percentage__gte=0)
                        & Q(availability_percentage__lte=100)
                    )
                ),
                name="ppa_percentage_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(ended_at__isnull=True)
                    | Q(ended_at__gte=models.F("started_at"))
                ),
                name="ppa_period_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(next_check_at__isnull=True)
                    | Q(next_check_at__gte=models.F("checked_at"))
                ),
                name="ppa_next_check_valid",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_status_display()
        return f"{self.provider_id}: {label} ({self.environment})"

    def clean(self):
        super().clean()
        errors = {}

        if self.name:
            self.name = self.name.strip()

        if self.description:
            self.description = self.description.strip()

        if self.source:
            self.source = self.source.strip()

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a dictionary."

        if self.availability_percentage is not None:
            if not 0 <= self.availability_percentage <= 100:
                errors["availability_percentage"] = (
                    "Availability percentage must be between 0 and 100."
                )

        if (
            self.started_at
            and self.ended_at
            and self.ended_at < self.started_at
        ):
            errors["ended_at"] = (
                "End time cannot precede the start time."
            )

        if (
            self.next_check_at
            and self.checked_at
            and self.next_check_at < self.checked_at
        ):
            errors["next_check_at"] = (
                "Next check time cannot precede the current check time."
            )

        if self.status == self.Status.AVAILABLE and not self.is_available:
            errors["is_available"] = (
                "An available provider must be marked as available."
            )

        if self.status in {
            self.Status.UNAVAILABLE,
            self.Status.MAINTENANCE,
        } and self.is_available:
            errors["is_available"] = (
                "An unavailable or maintenance provider cannot be marked "
                "as available."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.status == self.Status.AVAILABLE:
            self.is_available = True
        elif self.status in {
            self.Status.UNAVAILABLE,
            self.Status.MAINTENANCE,
        }:
            self.is_available = False

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_current(self):
        return (
            self.availability_type == self.AvailabilityType.CURRENT
            and self.is_active
            and self.ended_at is None
        )

    @property
    def is_resolved(self):
        return self.ended_at is not None

    @property
    def duration_seconds(self):
        if not self.started_at:
            return None

        end_time = self.ended_at or timezone.now()
        return max(
            0,
            int((end_time - self.started_at).total_seconds()),
        )

    @property
    def is_degraded(self):
        return self.status == self.Status.DEGRADED

    @property
    def is_fully_available(self):
        return (
            self.status == self.Status.AVAILABLE
            and self.is_available
        )