import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderConfiguration(models.Model):
    """
    Stores environment-specific, non-sensitive operational configuration
    for a payment provider.

    Sensitive credentials, API keys, access tokens, private keys, and other
    authentication material must be stored through the dedicated provider
    credentials models rather than in this configuration record.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="configurations",
        help_text=_("Payment provider to which this configuration belongs."),
    )

    environment = models.ForeignKey(
        "payment_providers.PaymentProviderEnvironment",
        on_delete=models.PROTECT,
        related_name="provider_configurations",
        help_text=_("Environment in which this configuration is used."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying this configuration."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of this provider configuration."),
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive environment-specific configuration values. "
            "Credentials and secrets must be stored separately."
        ),
    )

    version = models.PositiveIntegerField(
        default=1,
        help_text=_("Configuration version number."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this configuration is available for use."),
    )

    is_default = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether this is the default configuration for its provider "
            "and environment."
        ),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time from which this configuration is effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Optional date and time after which this configuration expires."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive configuration metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Configuration")
        verbose_name_plural = _("Payment Provider Configurations")
        ordering = ("provider__name", "environment__name", "name")
        indexes = [
            models.Index(
                fields=["provider", "environment", "is_active"],
                name="ppc_provider_env_active_idx",
            ),
            models.Index(
                fields=["provider", "environment", "is_default"],
                name="ppc_provider_env_default_idx",
            ),
            models.Index(
                fields=["is_active", "effective_from", "effective_until"],
                name="ppc_active_effective_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "environment", "name"],
                name="ppc_provider_env_name_uniq",
            ),
            models.UniqueConstraint(
                fields=["provider", "environment"],
                condition=models.Q(is_default=True),
                name="ppc_one_default_per_env",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="ppc_name_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1),
                name="ppc_version_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_from__isnull=True)
                    | models.Q(effective_until__gt=models.F("effective_from"))
                ),
                name="ppc_valid_effective_period",
            ),
        ]

    SENSITIVE_CONFIGURATION_KEYS = frozenset({
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "client_secret",
        "consumer_secret",
        "credential",
        "credentials",
        "encryption_key",
        "private_key",
        "refresh_token",
        "secret",
        "secret_key",
        "signing_key",
        "token",
        "webhook_secret",
        "password",
        "passphrase",
        "card_number",
        "cardnumber",
        "cvv",
        "cvc",
        "security_code",
        "pin",
        "pan",
    })

    def __str__(self):
        return (
            f"{self.provider.name} - "
            f"{self.environment} - "
            f"{self.name} (v{self.version})"
        )

    @classmethod
    def _validate_non_sensitive_data(cls, value, field_name):
        """
        Reject sensitive configuration keys recursively.

        Secrets and payment credentials must be managed through the dedicated
        provider credential models, not embedded in configuration JSON.
        """
        if isinstance(value, dict):
            for key, nested_value in value.items():
                normalized_key = str(key).strip().lower().replace("-", "_").replace(" ", "_")

                if (
                    normalized_key in cls.SENSITIVE_CONFIGURATION_KEYS
                    or any(
                        sensitive_key in normalized_key
                        for sensitive_key in (
                            "password",
                            "secret",
                            "private_key",
                            "access_token",
                            "refresh_token",
                            "api_key",
                            "credential",
                            "card_number",
                            "security_code",
                        )
                    )
                ):
                    raise ValidationError({
                        field_name: _(
                            "Sensitive credentials and payment data must not "
                            "be stored in provider configuration."
                        )
                    })

                cls._validate_non_sensitive_data(nested_value, field_name)

        elif isinstance(value, (list, tuple)):
            for nested_value in value:
                cls._validate_non_sensitive_data(nested_value, field_name)

    def clean(self):
        super().clean()

        if self.name:
            self.name = self.name.strip()

        if not self.name:
            raise ValidationError({
                "name": _("Configuration name cannot be empty.")
            })

        if self.version < 1:
            raise ValidationError({
                "version": _("Configuration version must be at least 1.")
            })

        if self.configuration is None:
            self.configuration = {}

        if not isinstance(self.configuration, dict):
            raise ValidationError({
                "configuration": _("Configuration must be a JSON object.")
            })

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Metadata must be a JSON object.")
            })

        self._validate_non_sensitive_data(
            self.configuration,
            "configuration",
        )
        self._validate_non_sensitive_data(
            self.metadata,
            "metadata",
        )

        if (
            self.effective_from
            and self.effective_until
            and self.effective_until <= self.effective_from
        ):
            raise ValidationError({
                "effective_until": _(
                    "The expiration date must be later than the effective date."
                )
            })

        if self.provider_id:
            if not self.provider.is_active and self.is_active:
                raise ValidationError({
                    "is_active": _(
                        "An active configuration cannot belong to an inactive provider."
                    )
                })

            if not self.provider.is_enabled and self.is_active:
                raise ValidationError({
                    "is_active": _(
                        "A configuration cannot be active for a provider "
                        "that has not been enabled for processing."
                    )
                })

    def save(self, *args, **kwargs):
        if self.name:
            self.name = self.name.strip()

        if self.full_clean:
            self.full_clean()

        super().save(*args, **kwargs)