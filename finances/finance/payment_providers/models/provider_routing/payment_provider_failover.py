import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderFailover(models.Model):
    """
    Defines an ordered fallback route between payment provider configurations.

    When a primary provider configuration cannot successfully process a
    payment, an enabled failover configuration can be considered as an
    alternative. The fallback configuration must belong to a different
    provider and use the same processing environment as the primary
    configuration.

    Lower priority values represent higher failover precedence.
    """

    class FailureType(models.TextChoices):
        ANY = "ANY", _("Any Failure")
        TIMEOUT = "TIMEOUT", _("Request Timeout")
        CONNECTION_ERROR = "CONNECTION_ERROR", _("Connection Error")
        PROVIDER_ERROR = "PROVIDER_ERROR", _("Provider Error")
        SERVER_ERROR = "SERVER_ERROR", _("Server Error")
        RATE_LIMIT = "RATE_LIMIT", _("Rate Limit")
        UNAVAILABLE = "UNAVAILABLE", _("Provider Unavailable")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    routing_configuration = models.ForeignKey(
        "provider_configuration.PaymentProviderRoutingConfiguration",
        on_delete=models.CASCADE,
        related_name="failover_routes",
        help_text=_(
            "Primary provider routing configuration for which this failover "
            "route is defined."
        ),
    )

    fallback_configuration = models.ForeignKey(
        "provider_configuration.PaymentProviderRoutingConfiguration",
        on_delete=models.CASCADE,
        related_name="fallback_routes",
        help_text=_(
            "Alternative provider routing configuration to use when the "
            "primary provider cannot process a payment."
        ),
    )

    priority = models.PositiveIntegerField(
        default=100,
        db_index=True,
        help_text=_(
            "Order in which this fallback route is considered. "
            "Lower values represent higher precedence."
        ),
    )

    failure_type = models.CharField(
        max_length=30,
        choices=FailureType.choices,
        default=FailureType.ANY,
        db_index=True,
        help_text=_(
            "Failure category that can activate this failover route."
        ),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_(
            "Whether this failover route is eligible for routing decisions."
        ),
    )

    max_retry_attempts = models.PositiveSmallIntegerField(
        default=1,
        help_text=_(
            "Maximum number of attempts to make using this fallback "
            "configuration."
        ),
    )

    reason = models.TextField(
        blank=True,
        help_text=_(
            "Optional explanation for configuring this failover route."
        ),
    )

    conditions = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive conditions that must be satisfied "
            "before this failover route is selected."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive metadata associated with this "
            "failover route."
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
        verbose_name = _("Payment Provider Failover")
        verbose_name_plural = _("Payment Provider Failovers")
        ordering = (
            "routing_configuration",
            "priority",
            "created_at",
        )
        indexes = [
            models.Index(
                fields=["routing_configuration", "is_enabled"],
                name="ppf_config_enabled_idx",
            ),
            models.Index(
                fields=["fallback_configuration", "is_enabled"],
                name="ppf_fallback_enabled_idx",
            ),
            models.Index(
                fields=["routing_configuration", "priority"],
                name="ppf_config_priority_idx",
            ),
            models.Index(
                fields=["failure_type", "is_enabled"],
                name="ppf_failure_enabled_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "routing_configuration",
                    "fallback_configuration",
                ],
                name="ppf_primary_fallback_unique",
            ),
            models.CheckConstraint(
                condition=~Q(
                    routing_configuration=F("fallback_configuration")
                ),
                name="ppf_distinct_configurations",
            ),
            models.CheckConstraint(
                condition=Q(max_retry_attempts__gt=0),
                name="ppf_retry_attempts_positive",
            ),
        ]

    def __str__(self):
        return (
            f"{self.routing_configuration.provider.name} -> "
            f"{self.fallback_configuration.provider.name} "
            f"(Priority: {self.priority})"
        )

    def clean(self):
        super().clean()

        errors = {}

        if (
            self.routing_configuration_id
            and self.fallback_configuration_id
        ):
            if (
                self.routing_configuration_id
                == self.fallback_configuration_id
            ):
                errors["fallback_configuration"] = _(
                    "A provider routing configuration cannot fail over "
                    "to itself."
                )
            else:
                primary = self.routing_configuration
                fallback = self.fallback_configuration

                if primary.provider_id == fallback.provider_id:
                    errors["fallback_configuration"] = _(
                        "The fallback configuration must belong to a "
                        "different payment provider."
                    )

                if primary.environment != fallback.environment:
                    errors["fallback_configuration"] = _(
                        "The primary and fallback configurations must use "
                        "the same processing environment."
                    )

        if (
            self.failure_type
            and self.failure_type not in self.FailureType.values
        ):
            errors["failure_type"] = _(
                "Invalid payment provider failover failure type."
            )

        if (
            self.max_retry_attempts is not None
            and self.max_retry_attempts <= 0
        ):
            errors["max_retry_attempts"] = _(
                "Maximum retry attempts must be greater than zero."
            )

        if self.reason is not None:
            self.reason = self.reason.strip()

        if self.conditions is None:
            self.conditions = {}
        elif not isinstance(self.conditions, dict):
            errors["conditions"] = _(
                "Failover conditions must be a JSON object."
            )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Failover metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)