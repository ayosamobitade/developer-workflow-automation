import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentProviderHealthIncident(models.Model):
    class IncidentType(models.TextChoices):
        OUTAGE = "outage", "Outage"
        DEGRADED_PERFORMANCE = "degraded_performance", "Degraded Performance"
        INTERMITTENT_FAILURE = "intermittent_failure", "Intermittent Failure"
        API_FAILURE = "api_failure", "API Failure"
        AUTHENTICATION_FAILURE = "authentication_failure", "Authentication Failure"
        CONNECTIVITY_ISSUE = "connectivity_issue", "Connectivity Issue"
        MAINTENANCE = "maintenance", "Maintenance"
        SECURITY_INCIDENT = "security_incident", "Security Incident"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        INVESTIGATING = "investigating", "Investigating"
        IDENTIFIED = "identified", "Identified"
        MONITORING = "monitoring", "Monitoring"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"
        REOPENED = "reopened", "Reopened"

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
        related_name="health_incidents",
    )
    incident_type = models.CharField(
        max_length=40,
        choices=IncidentType.choices,
        default=IncidentType.OTHER,
        db_index=True,
    )
    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.MEDIUM,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
    )
    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.UNKNOWN,
        db_index=True,
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    affected_services = models.JSONField(default=list, blank=True)
    affected_regions = models.JSONField(default=list, blank=True)
    affected_countries = models.JSONField(default=list, blank=True)
    impact_summary = models.TextField(blank=True)
    root_cause = models.TextField(blank=True)
    resolution_summary = models.TextField(blank=True)
    remediation_steps = models.JSONField(default=list, blank=True)
    external_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
    )
    source = models.CharField(max_length=100, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    detected_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the incident was detected by monitoring or an operator.",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    identified_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True, db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    last_occurred_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Most recent known occurrence for a recurring incident.",
    )

    occurrence_count = models.PositiveIntegerField(default=1)
    is_customer_visible = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_health_incidents"
        ordering = ["-started_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["provider", "status", "-started_at"],
                name="pphi_prov_status_start_idx",
            ),
            models.Index(
                fields=["provider", "severity", "-started_at"],
                name="pphi_prov_sev_start_idx",
            ),
            models.Index(
                fields=["provider", "incident_type", "-started_at"],
                name="pphi_prov_type_start_idx",
            ),
            models.Index(
                fields=["environment", "status", "-started_at"],
                name="pphi_env_status_start_idx",
            ),
            models.Index(
                fields=["is_active", "severity", "-started_at"],
                name="pphi_active_sev_start_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(occurrence_count__gte=1),
                name="pphi_occurrence_count_gte_one",
            ),
            models.CheckConstraint(
                condition=(
                    Q(resolved_at__isnull=True)
                    | Q(resolved_at__gte=models.F("started_at"))
                ),
                name="pphi_resolved_after_started",
            ),
            models.CheckConstraint(
                condition=(
                    Q(closed_at__isnull=True)
                    | Q(closed_at__gte=models.F("started_at"))
                ),
                name="pphi_closed_after_started",
            ),
            models.CheckConstraint(
                condition=(
                    Q(last_occurred_at__isnull=True)
                    | Q(last_occurred_at__gte=models.F("started_at"))
                ),
                name="pphi_last_occurrence_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.provider_id})"

    def clean(self):
        super().clean()
        errors = {}

        if self.title:
            self.title = self.title.strip()
            if not self.title:
                errors["title"] = "Incident title cannot be blank."

        if self.source:
            self.source = self.source.strip().lower()

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self.description:
            self.description = self.description.strip()

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a dictionary."

        for field_name in (
            "affected_services",
            "affected_regions",
            "affected_countries",
            "remediation_steps",
        ):
            value = getattr(self, field_name)
            if value is None:
                setattr(self, field_name, [])
            elif not isinstance(value, list):
                errors[field_name] = "This field must contain a list."

        if self.occurrence_count < 1:
            errors["occurrence_count"] = "Occurrence count must be at least one."

        if self.started_at:
            for field_name in (
                "detected_at",
                "acknowledged_at",
                "identified_at",
                "resolved_at",
                "closed_at",
                "last_occurred_at",
            ):
                value = getattr(self, field_name)
                if value and value < self.started_at:
                    errors[field_name] = (
                        "This timestamp cannot be earlier than the incident start."
                    )

        if self.resolved_at and self.status not in {
            self.Status.RESOLVED,
            self.Status.CLOSED,
        }:
            errors["resolved_at"] = (
                "A resolved timestamp requires a resolved or closed status."
            )

        if self.status in {self.Status.RESOLVED, self.Status.CLOSED}:
            if not self.resolved_at:
                errors["resolved_at"] = (
                    "A resolved or closed incident must have a resolved timestamp."
                )

        if self.status == self.Status.CLOSED and not self.closed_at:
            errors["closed_at"] = "A closed incident must have a closed timestamp."

        if self.status not in {self.Status.RESOLVED, self.Status.CLOSED}:
            if self.resolved_at:
                errors["resolved_at"] = (
                    "An unresolved incident cannot have a resolved timestamp."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.status in {self.Status.RESOLVED, self.Status.CLOSED}:
            if not self.resolved_at:
                self.resolved_at = timezone.now()

        if self.status == self.Status.CLOSED and not self.closed_at:
            self.closed_at = timezone.now()

        if self.status not in {self.Status.RESOLVED, self.Status.CLOSED}:
            self.resolved_at = None
            self.closed_at = None

        if self.status == self.Status.ACKNOWLEDGED and not self.acknowledged_at:
            self.acknowledged_at = timezone.now()

        if self.status == self.Status.IDENTIFIED and not self.identified_at:
            self.identified_at = timezone.now()

        if self.status == self.Status.REOPENED:
            self.is_active = True

        if self.status in {self.Status.RESOLVED, self.Status.CLOSED}:
            self.is_active = False

        self.full_clean()
        super().save(*args, **kwargs)

    def acknowledge(self, *, save=True):
        self.status = self.Status.ACKNOWLEDGED
        if not self.acknowledged_at:
            self.acknowledged_at = timezone.now()
        if save:
            self.save()
        return self

    def resolve(self, *, resolution_summary="", save=True):
        self.status = self.Status.RESOLVED
        self.resolution_summary = resolution_summary.strip()
        self.resolved_at = timezone.now()
        self.is_active = False
        if save:
            self.save()
        return self

    def close(self, *, save=True):
        if not self.resolved_at:
            self.resolved_at = timezone.now()
        self.status = self.Status.CLOSED
        self.closed_at = timezone.now()
        self.is_active = False
        if save:
            self.save()
        return self

    def reopen(self, *, save=True):
        self.status = self.Status.REOPENED
        self.resolved_at = None
        self.closed_at = None
        self.is_active = True
        if save:
            self.save()
        return self

    @property
    def is_resolved(self):
        return self.status in {self.Status.RESOLVED, self.Status.CLOSED}

    @property
    def duration(self):
        end_time = self.resolved_at or timezone.now()
        return end_time - self.started_at

    @property
    def duration_seconds(self):
        return self.duration.total_seconds()

    @property
    def is_critical(self):
        return self.severity == self.Severity.CRITICAL

    @property
    def is_open(self):
        return self.is_active and not self.is_resolved