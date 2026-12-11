import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderPriority(models.Model):
    """
    Defines a provider priority override for a specific routing rule.

    The routing configuration's priority remains the default priority for a
    provider. This model allows that priority to be overridden when evaluating
    a particular routing rule, without duplicating the provider's general
    routing configuration.

    Lower priority values represent higher routing precedence.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    routing_configuration = models.ForeignKey(
        "provider_configuration.PaymentProviderRoutingConfiguration",
        on_delete=models.CASCADE,
        related_name="priority_overrides",
        help_text=_(
            "Provider routing configuration whose priority is overridden."
        ),
    )

    routing_rule = models.ForeignKey(
        "provider_routing.PaymentProviderRoutingRule",
        on_delete=models.CASCADE,
        related_name="provider_priorities",
        help_text=_(
            "Routing rule for which this provider priority override applies."
        ),
    )

    priority = models.PositiveIntegerField(
        default=100,
        db_index=True,
        help_text=_(
            "Priority assigned to the provider when this routing rule matches. "
            "Lower values represent higher routing precedence."
        ),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_(
            "Whether this priority override participates in routing decisions."
        ),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_(
            "Optional date and time from which this priority override becomes "
            "effective. A blank value means it has no start-time restriction."
        ),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_(
            "Optional date and time after which this priority override expires. "
            "A blank value means it has no expiration."
        ),
    )

    reason = models.TextField(
        blank=True,
        help_text=_(
            "Optional explanation for assigning this provider priority."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive metadata associated with this priority "
            "override."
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
        verbose_name = _("Payment Provider Priority")
        verbose_name_plural = _("Payment Provider Priorities")
        ordering = (
            "routing_configuration",
            "priority",
            "created_at",
        )
        indexes = [
            models.Index(
                fields=["routing_configuration", "is_enabled"],
                name="ppp_config_enabled_idx",
            ),
            models.Index(
                fields=["routing_rule", "is_enabled"],
                name="ppp_rule_enabled_idx",
            ),
            models.Index(
                fields=["routing_configuration", "priority"],
                name="ppp_config_priority_idx",
            ),
            models.Index(
                fields=["is_enabled", "effective_from", "effective_until"],
                name="ppp_effective_period_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["routing_configuration", "routing_rule"],
                name="ppp_config_rule_unique",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gt=F("effective_from"))
                ),
                name="ppp_valid_effective_period",
            ),
        ]

    def __str__(self):
        return (
            f"{self.routing_configuration.provider.name} - "
            f"{self.routing_rule.name} "
            f"(Priority: {self.priority})"
        )

    @property
    def is_effective(self):
        """
        Return whether this priority override is currently effective.

        This property evaluates the enabled state and optional effective
        date boundaries. It does not evaluate the routing rule itself.
        """
        if not self.is_enabled:
            return False

        now = timezone.now()

        if self.effective_from and now < self.effective_from:
            return False

        if self.effective_until and now >= self.effective_until:
            return False

        return True

    def clean(self):
        super().clean()

        errors = {}

        if self.routing_configuration_id and self.routing_rule_id:
            if (
                self.routing_rule.routing_configuration_id
                != self.routing_configuration_id
            ):
                errors["routing_rule"] = _(
                    "The routing rule must belong to the selected routing "
                    "configuration."
                )

        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            errors["effective_until"] = _(
                "The effective end time must be later than the effective "
                "start time."
            )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Priority metadata must be a JSON object."
            )

        if self.reason is not None:
            self.reason = self.reason.strip()

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)