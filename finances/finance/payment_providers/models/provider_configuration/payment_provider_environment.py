import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderEnvironment(models.Model):
    """
    Defines an execution environment supported by payment providers.

    Environments distinguish sandbox, testing, staging, and live processing
    contexts. Provider configurations and credentials can be associated with
    an environment to keep operational settings isolated.
    """

    class EnvironmentType(models.TextChoices):
        DEVELOPMENT = "DEVELOPMENT", _("Development")
        TEST = "TEST", _("Test")
        SANDBOX = "SANDBOX", _("Sandbox")
        STAGING = "STAGING", _("Staging")
        PRODUCTION = "PRODUCTION", _("Production")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.SlugField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text=_("Unique machine-readable environment identifier."),
    )

    name = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text=_("Human-readable environment name."),
    )

    environment_type = models.CharField(
        max_length=20,
        choices=EnvironmentType.choices,
        default=EnvironmentType.TEST,
        db_index=True,
        help_text=_("Classification of this payment processing environment."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the environment and its purpose."),
    )

    is_test = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this environment is intended for non-live processing."),
    )

    is_live = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this environment handles actual payment processing."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this environment is available for provider configuration."),
    )

    is_system = models.BooleanField(
        default=False,
        help_text=_("Whether this is a protected platform-defined environment."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing available environments."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive environment metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Environment")
        verbose_name_plural = _("Payment Provider Environments")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="ppe_active_order_idx",
            ),
            models.Index(
                fields=["environment_type", "is_active"],
                name="ppe_type_active_idx",
            ),
            models.Index(
                fields=["is_test", "is_live"],
                name="ppe_test_live_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="ppe_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="ppe_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_test=True, is_live=False)
                    | models.Q(is_test=False, is_live=True)
                ),
                name="ppe_exactly_one_processing_mode",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        if not self.code:
            raise ValidationError({
                "code": _("Environment code cannot be empty.")
            })

        if not self.name:
            raise ValidationError({
                "name": _("Environment name cannot be empty.")
            })

        if self.environment_type in {
            self.EnvironmentType.DEVELOPMENT,
            self.EnvironmentType.TEST,
            self.EnvironmentType.SANDBOX,
            self.EnvironmentType.STAGING,
        }:
            if not self.is_test or self.is_live:
                raise ValidationError({
                    "is_test": _(
                        "Development, test, sandbox, and staging environments "
                        "must be configured as non-live environments."
                    ),
                    "is_live": _(
                        "Development, test, sandbox, and staging environments "
                        "cannot process live payments."
                    ),
                })

        elif self.environment_type == self.EnvironmentType.PRODUCTION:
            if self.is_test or not self.is_live:
                raise ValidationError({
                    "is_test": _(
                        "Production environments cannot be marked as test environments."
                    ),
                    "is_live": _(
                        "Production environments must be configured for live processing."
                    ),
                })

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Metadata must be a JSON object.")
            })

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        self.full_clean()
        super().save(*args, **kwargs)