import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderSetting(models.Model):
    """
    Stores an individual, non-sensitive operational setting for a payment
    provider in a specific processing environment.

    Settings provide a structured alternative to storing every operational
    option inside a single provider configuration JSON object.

    Credentials, API keys, access tokens, private keys, passwords, payment
    card data, and other sensitive authentication material must be stored
    through the dedicated provider credential models.
    """

    class SettingType(models.TextChoices):
        STRING = "STRING", _("String")
        INTEGER = "INTEGER", _("Integer")
        DECIMAL = "DECIMAL", _("Decimal")
        BOOLEAN = "BOOLEAN", _("Boolean")
        JSON = "JSON", _("JSON")
        NULL = "NULL", _("Null")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="settings",
        help_text=_("Payment provider to which this setting belongs."),
    )

    environment = models.ForeignKey(
        "payment_providers.PaymentProviderEnvironment",
        on_delete=models.PROTECT,
        related_name="provider_settings",
        help_text=_("Environment in which this setting is applied."),
    )

    key = models.CharField(
        max_length=150,
        help_text=_(
            "Unique machine-readable setting identifier for this provider "
            "and environment. Dotted keys may be used for namespacing."
        ),
    )

    value = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Non-sensitive setting value. Sensitive credentials and payment "
            "data must be stored in the dedicated credential models."
        ),
    )

    setting_type = models.CharField(
        max_length=20,
        choices=SettingType.choices,
        default=SettingType.JSON,
        db_index=True,
        help_text=_("Expected data type of the setting value."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional explanation of the setting and its purpose."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this setting is available for use."),
    )

    is_required = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether the provider integration requires this setting "
            "to be configured."
        ),
    )

    is_system = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether this is a protected platform-defined provider setting."
        ),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider settings."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive setting metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    SENSITIVE_SETTING_KEYS = frozenset({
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

    class Meta:
        verbose_name = _("Payment Provider Setting")
        verbose_name_plural = _("Payment Provider Settings")
        ordering = (
            "provider__name",
            "environment__name",
            "display_order",
            "key",
        )
        indexes = [
            models.Index(
                fields=["provider", "environment", "is_active"],
                name="pps_provider_env_active_idx",
            ),
            models.Index(
                fields=["provider", "environment", "setting_type"],
                name="pps_provider_env_type_idx",
            ),
            models.Index(
                fields=["is_active", "is_required"],
                name="pps_active_required_idx",
            ),
            models.Index(
                fields=["is_system", "display_order"],
                name="pps_system_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "environment", "key"],
                name="pps_provider_env_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(key__gt=""),
                name="pps_key_not_empty",
            ),
        ]

    def __str__(self):
        return (
            f"{self.provider.name} - "
            f"{self.environment} - "
            f"{self.key}"
        )

    @classmethod
    def _validate_non_sensitive_data(cls, value, field_name):
        """
        Reject sensitive setting keys recursively.

        Setting values and metadata must not contain credentials, secrets,
        authentication material, or sensitive payment card information.
        """
        if isinstance(value, dict):
            for key, nested_value in value.items():
                normalized_key = (
                    str(key)
                    .strip()
                    .lower()
                    .replace("-", "_")
                    .replace(" ", "_")
                )

                if (
                    normalized_key in cls.SENSITIVE_SETTING_KEYS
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
                            "Sensitive credentials and payment data must "
                            "not be stored in provider settings."
                        )
                    })

                cls._validate_non_sensitive_data(
                    nested_value,
                    field_name,
                )

        elif isinstance(value, (list, tuple)):
            for nested_value in value:
                cls._validate_non_sensitive_data(
                    nested_value,
                    field_name,
                )

    def clean(self):
        super().clean()

        if self.key:
            self.key = self.key.strip().lower()

        if not self.key:
            raise ValidationError({
                "key": _("Setting key cannot be empty.")
            })

        if self.setting_type not in self.SettingType.values:
            raise ValidationError({
                "setting_type": _("Invalid payment provider setting type.")
            })

        if self.value is None:
            if self.setting_type != self.SettingType.NULL:
                raise ValidationError({
                    "value": _(
                        "A null value requires the setting type to be NULL."
                    )
                })

        elif self.setting_type == self.SettingType.NULL:
            raise ValidationError({
                "value": _(
                    "A setting with type NULL must have a null value."
                )
            })

        elif self.setting_type == self.SettingType.STRING:
            if not isinstance(self.value, str):
                raise ValidationError({
                    "value": _("The setting value must be a string.")
                })

        elif self.setting_type == self.SettingType.INTEGER:
            if (
                not isinstance(self.value, int)
                or isinstance(self.value, bool)
            ):
                raise ValidationError({
                    "value": _("The setting value must be an integer.")
                })

        elif self.setting_type == self.SettingType.DECIMAL:
            if (
                not isinstance(self.value, (int, float))
                or isinstance(self.value, bool)
            ):
                raise ValidationError({
                    "value": _("The setting value must be numeric.")
                })

        elif self.setting_type == self.SettingType.BOOLEAN:
            if not isinstance(self.value, bool):
                raise ValidationError({
                    "value": _("The setting value must be a boolean.")
                })

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Metadata must be a JSON object.")
            })

        self._validate_non_sensitive_data(
            self.key,
            "key",
        )
        self._validate_non_sensitive_data(
            self.value,
            "value",
        )
        self._validate_non_sensitive_data(
            self.metadata,
            "metadata",
        )

        if self.provider_id:
            if not self.provider.is_active and self.is_active:
                raise ValidationError({
                    "is_active": _(
                        "An active setting cannot belong to an inactive "
                        "payment provider."
                    )
                })

            if not self.provider.is_enabled and self.is_active:
                raise ValidationError({
                    "is_active": _(
                        "A setting cannot be active for a provider that "
                        "has not been enabled for processing."
                    )
                })

        if self.environment_id and self.is_active:
            if not self.environment.is_active:
                raise ValidationError({
                    "is_active": _(
                        "An active setting cannot belong to an inactive "
                        "payment provider environment."
                    )
                })

    def save(self, *args, **kwargs):
        if self.key:
            self.key = self.key.strip().lower()

        self.full_clean()
        super().save(*args, **kwargs)