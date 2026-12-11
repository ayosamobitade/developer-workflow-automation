import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderStatus(models.Model):
    """
    Defines reusable lifecycle and operational statuses for payment providers.

    Status records provide a consistent, machine-readable vocabulary for
    representing provider states across provider management, monitoring,
    integrations, and administrative workflows.

    System statuses are platform-defined records. Custom statuses may be
    created to support application-specific provider management workflows.
    """

    class StatusChoices(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        UNDER_REVIEW = "UNDER_REVIEW", _("Under Review")
        ACTIVE = "ACTIVE", _("Active")
        INACTIVE = "INACTIVE", _("Inactive")
        SUSPENDED = "SUSPENDED", _("Suspended")
        DISABLED = "DISABLED", _("Disabled")
        MAINTENANCE = "MAINTENANCE", _("Maintenance")
        DEGRADED = "DEGRADED", _("Degraded")
        UNAVAILABLE = "UNAVAILABLE", _("Unavailable")
        DEPRECATED = "DEPRECATED", _("Deprecated")
        FAILED = "FAILED", _("Failed")
        RETIRED = "RETIRED", _("Retired")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.SlugField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text=_("Unique machine-readable payment provider status identifier."),
    )

    name = models.CharField(
        max_length=150,
        unique=True,
        help_text=_("Human-readable payment provider status name."),
    )

    status = models.CharField(
        max_length=30,
        choices=StatusChoices.choices,
        unique=True,
        help_text=_("Standardized status represented by this record."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of the payment provider status and its meaning."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this status is available for provider classification."),
    )

    is_system = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this status is managed by the platform."),
    )

    is_available = models.BooleanField(
        default=False,
        help_text=_(
            "Whether providers assigned this status may be considered available "
            "for payment operations."
        ),
    )

    is_terminal = models.BooleanField(
        default=False,
        help_text=_(
            "Whether this status represents a terminal provider lifecycle state."
        ),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider statuses."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive status-specific metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Status")
        verbose_name_plural = _("Payment Provider Statuses")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="pp_status_active_order_idx",
            ),
            models.Index(
                fields=["is_system", "is_active"],
                name="pp_status_system_active_idx",
            ),
            models.Index(
                fields=["is_available", "is_active"],
                name="pp_status_available_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_status_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_status_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_terminal=False)
                    | models.Q(is_available=False)
                ),
                name="pp_status_terminal_not_available",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        errors = {}

        if self.code and not self.code.strip():
            errors["code"] = _("Payment provider status code cannot be empty.")

        if self.name and not self.name.strip():
            errors["name"] = _("Payment provider status name cannot be empty.")

        if self.status and self.status not in self.StatusChoices.values:
            errors["status"] = _("Select a valid payment provider status.")

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = _("Status metadata must be a dictionary.")

        if self.is_terminal and self.is_available:
            errors["is_available"] = _(
                "A terminal provider status cannot be marked as available."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        super().save(*args, **kwargs)