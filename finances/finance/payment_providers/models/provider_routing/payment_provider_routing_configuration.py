import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderRoutingConfiguration(models.Model):
    """
    Defines how a payment provider participates in payment routing.

    A provider may have separate routing configurations for different
    environments. Each configuration can contain multiple routing rules
    that determine whether the provider is eligible for a payment.
    """

    class Environment(models.TextChoices):
        TEST = "TEST", _("Test")
        LIVE = "LIVE", _("Live")

    class RoutingStrategy(models.TextChoices):
        PRIORITY = "PRIORITY", _("Priority")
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

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Optional name identifying this routing configuration."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional explanation of this routing configuration."),
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.LIVE,
        db_index=True,
        help_text=_("Environment in which this routing configuration applies."),
    )

    routing_strategy = models.CharField(
        max_length=30,
        choices=RoutingStrategy.choices,
        default=RoutingStrategy.PRIORITY,
        db_index=True,
        help_text=_("Strategy used to determine provider routing order."),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this routing configuration is available for routing."),
    )

    priority = models.PositiveIntegerField(
        default=100,
        help_text=_(
            "Priority of this configuration relative to other configurations. "
            "Lower values are evaluated first."
        ),
    )

    weight = models.PositiveIntegerField(
        default=1,
        help_text=_(
            "Relative routing weight used by the weighted routing strategy."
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
        ordering = (
            "priority",
            "provider__name",
            "environment",
        )
        indexes = [
            models.Index(
                fields=["provider", "environment"],
                name="pprc_provider_env_idx",
            ),
            models.Index(
                fields=["provider", "is_enabled"],
                name="pprc_provider_enabled_idx",
            ),
            models.Index(
                fields=["environment", "is_enabled"],
                name="pprc_env_enabled_idx",
            ),
            models.Index(
                fields=["routing_strategy", "is_enabled"],
                name="pprc_strategy_enabled_idx",
            ),
            models.Index(
                fields=["priority", "is_enabled"],
                name="pprc_priority_enabled_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "environment"],
                name="pprc_provider_env_unique",
            ),
            models.CheckConstraint(
                condition=Q(weight__gte=1),
                name="pprc_weight_positive",
            ),
        ]

    def __str__(self):
        return (
            f"{self.provider} - {self.environment} "
            f"({self.routing_strategy})"
        )

    def clean(self):
        super().clean()

        errors = {}

        if (
            self.environment
            and self.environment not in self.Environment.values
        ):
            errors["environment"] = _(
                "Invalid payment provider routing environment."
            )

        if (
            self.routing_strategy
            and self.routing_strategy not in self.RoutingStrategy.values
        ):
            errors["routing_strategy"] = _(
                "Invalid payment provider routing strategy."
            )

        if self.weight is not None and self.weight < 1:
            errors["weight"] = _(
                "Routing weight must be greater than zero."
            )

        if self.priority is not None and self.priority < 0:
            errors["priority"] = _(
                "Routing priority cannot be negative."
            )

        if self.provider_id and self.environment:
            existing = type(self).objects.filter(
                provider_id=self.provider_id,
                environment=self.environment,
            )

            if self.pk:
                existing = existing.exclude(pk=self.pk)

            if existing.exists():
                errors["environment"] = _(
                    "A routing configuration already exists for this "
                    "provider and environment."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)