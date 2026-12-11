import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderRoutingConfiguration(models.Model):
    """
    Stores routing configuration for a payment provider.

    A provider can have separate routing configurations for test and live
    processing environments. The configuration controls whether the provider
    participates in routing and defines the routing and retry behavior used
    when selecting or processing payments through that provider.
    """

    class Environment(models.TextChoices):
        TEST = "TEST", _("Test")
        LIVE = "LIVE", _("Live")

    class RoutingStrategy(models.TextChoices):
        PRIORITY = "PRIORITY", _("Priority Based")
        WEIGHTED = "WEIGHTED", _("Weighted")
        ROUND_ROBIN = "ROUND_ROBIN", _("Round Robin")
        LEAST_COST = "LEAST_COST", _("Least Cost")
        HEALTH_BASED = "HEALTH_BASED", _("Health Based")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="routing_configurations",
        help_text=_("Payment provider governed by this routing configuration."),
    )

    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.LIVE,
        db_index=True,
        help_text=_("Processing environment to which this configuration applies."),
    )

    routing_strategy = models.CharField(
        max_length=20,
        choices=RoutingStrategy.choices,
        default=RoutingStrategy.PRIORITY,
        help_text=_("Strategy used when selecting this provider for routing."),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this provider is eligible for payment routing."),
    )

    priority = models.PositiveIntegerField(
        default=100,
        help_text=_(
            "Routing priority for strategies that consider provider priority. "
            "Lower values represent higher priority."
        ),
    )

    weight = models.PositiveIntegerField(
        default=1,
        help_text=_(
            "Relative routing weight used by weighted routing strategies."
        ),
    )

    request_timeout_seconds = models.PositiveIntegerField(
        default=30,
        help_text=_("Maximum time allowed for a provider request, in seconds."),
    )

    max_retry_attempts = models.PositiveSmallIntegerField(
        default=2,
        help_text=_(
            "Maximum number of retry attempts after a retryable provider failure."
        ),
    )

    retry_delay_seconds = models.PositiveIntegerField(
        default=1,
        help_text=_("Delay between retry attempts, in seconds."),
    )

    is_failover_enabled = models.BooleanField(
        default=True,
        help_text=_(
            "Whether routing may move to another eligible provider after "
            "a failure involving this provider."
        ),
    )

    min_health_score = models.PositiveSmallIntegerField(
        default=0,
        help_text=_(
            "Minimum provider health score required for routing eligibility, "
            "on a scale from 0 to 100."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive routing configuration metadata."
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
        verbose_name = _("Payment Provider Routing Configuration")
        verbose_name_plural = _("Payment Provider Routing Configurations")
        ordering = ("environment", "priority", "provider__name")
        indexes = [
            models.Index(
                fields=["environment", "is_enabled"],
                name="pprc_env_enabled_idx",
            ),
            models.Index(
                fields=["environment", "routing_strategy"],
                name="pprc_env_strategy_idx",
            ),
            models.Index(
                fields=["provider", "environment", "is_enabled"],
                name="pprc_provider_env_enabled_idx",
            ),
            models.Index(
                fields=["environment", "priority"],
                name="pprc_env_priority_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "environment"],
                name="pprc_provider_environment_unique",
            ),
            models.CheckConstraint(
                condition=Q(weight__gt=0),
                name="pprc_weight_positive",
            ),
            models.CheckConstraint(
                condition=Q(request_timeout_seconds__gt=0),
                name="pprc_timeout_positive",
            ),
            models.CheckConstraint(
                condition=Q(min_health_score__lte=100),
                name="pprc_health_score_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.provider.name} - "
            f"{self.environment} Routing Configuration"
        )

    def clean(self):
        super().clean()

        errors = {}

        if self.environment and self.environment not in self.Environment.values:
            errors["environment"] = _(
                "Invalid payment processing environment."
            )

        if (
            self.routing_strategy
            and self.routing_strategy not in self.RoutingStrategy.values
        ):
            errors["routing_strategy"] = _(
                "Invalid payment provider routing strategy."
            )

        if self.weight is not None and self.weight <= 0:
            errors["weight"] = _(
                "Routing weight must be greater than zero."
            )

        if (
            self.request_timeout_seconds is not None
            and self.request_timeout_seconds <= 0
        ):
            errors["request_timeout_seconds"] = _(
                "Request timeout must be greater than zero."
            )

        if (
            self.min_health_score is not None
            and self.min_health_score > 100
        ):
            errors["min_health_score"] = _(
                "Minimum health score must be between 0 and 100."
            )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Routing configuration metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)