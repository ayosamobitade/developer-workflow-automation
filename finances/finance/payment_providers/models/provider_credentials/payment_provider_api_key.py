import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderApiKey(models.Model):
    """
    Stores an API key issued by an external payment provider.

    API keys may be associated with a payment provider globally or scoped
    to a specific provider account. Key values are sensitive credentials
    and must be encrypted at rest and excluded from ordinary representations,
    logs, administrative listings, and unprotected API responses.
    """

    class KeyType(models.TextChoices):
        SECRET = "SECRET", _("Secret")
        PUBLIC = "PUBLIC", _("Public")
        PUBLISHABLE = "PUBLISHABLE", _("Publishable")
        PRIVATE = "PRIVATE", _("Private")
        OTHER = "OTHER", _("Other")

    class Environment(models.TextChoices):
        TEST = "TEST", _("Test")
        LIVE = "LIVE", _("Live")

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", _("Active")
        EXPIRED = "EXPIRED", _("Expired")
        REVOKED = "REVOKED", _("Revoked")
        INVALID = "INVALID", _("Invalid")
        PENDING = "PENDING", _("Pending")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="api_keys",
        help_text=_("Payment provider that issued this API key."),
    )

    provider_account = models.ForeignKey(
        "provider_accounts.PaymentProviderAccount",
        on_delete=models.CASCADE,
        related_name="api_keys",
        null=True,
        blank=True,
        help_text=_("Optional provider account associated with this API key."),
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Optional internal label identifying this API key."),
    )

    key_type = models.CharField(
        max_length=20,
        choices=KeyType.choices,
        default=KeyType.SECRET,
        help_text=_("Classification of the API key issued by the provider."),
    )

    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.TEST,
        db_index=True,
        help_text=_("Provider environment for which this API key is valid."),
    )

    api_key = models.TextField(
        help_text=_("Encrypted or otherwise securely stored API key value."),
    )

    key_prefix = models.CharField(
        max_length=30,
        blank=True,
        help_text=_("Non-sensitive API key prefix for identification, if available."),
    )

    scopes = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Permissions or scopes granted to this API key."),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Current lifecycle status of this API key."),
    )

    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this API key is currently available for authentication."),
    )

    issued_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when the provider issued this API key."),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time when this API key expires."),
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Most recent date and time this API key was used."),
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when this API key was revoked."),
    )

    last_rotated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Most recent date and time this API key was rotated."),
    )

    rotation_failure_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Number of consecutive API key rotation attempts that failed."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive API key metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider API Key")
        verbose_name_plural = _("Payment Provider API Keys")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider", "environment", "status"],
                name="pp_api_key_prov_env_status_idx",
            ),
            models.Index(
                fields=["provider_account", "status"],
                name="pp_api_key_account_status_idx",
            ),
            models.Index(
                fields=["is_active", "expires_at"],
                name="pp_api_key_active_expiry_idx",
            ),
            models.Index(
                fields=["provider", "is_active"],
                name="pp_api_key_provider_active_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rotation_failure_count__gte=0),
                name="pp_api_key_rotate_fail_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expires_at__isnull=True)
                    | models.Q(issued_at__isnull=True)
                    | models.Q(expires_at__gt=models.F("issued_at"))
                ),
                name="pp_api_key_expiry_after_issue",
            ),
            models.UniqueConstraint(
                fields=["provider", "provider_account", "environment", "name"],
                condition=~models.Q(name=""),
                name="pp_api_key_provider_account_name_uniq",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_environment_display()
        return f"{self.provider} - {label} API key"

    @property
    def is_expired(self):
        if self.expires_at is None:
            return False
        return self.expires_at <= timezone.now()

    @property
    def is_valid(self):
        return (
            self.is_active
            and self.status == self.Status.ACTIVE
            and not self.is_expired
            and self.revoked_at is None
        )

    def clean(self):
        super().clean()

        if self.name:
            self.name = self.name.strip()

        if self.key_prefix:
            self.key_prefix = self.key_prefix.strip()

        if not isinstance(self.scopes, list):
            raise ValidationError({
                "scopes": _("API key scopes must be provided as a list.")
            })

        if not all(
            isinstance(scope, str) and scope.strip()
            for scope in self.scopes
        ):
            raise ValidationError({
                "scopes": _("Each API key scope must be a non-empty string.")
            })

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("API key metadata must be a dictionary.")
            })

        if self.issued_at and self.expires_at and self.expires_at <= self.issued_at:
            raise ValidationError({
                "expires_at": _("API key expiration must be later than its issue time.")
            })

        if self.provider_account_id and self.provider_id:
            if self.provider_account.provider_id != self.provider_id:
                raise ValidationError({
                    "provider_account": _(
                        "The provider account must belong to the selected provider."
                    )
                })

        if self.is_active:
            if self.status != self.Status.ACTIVE:
                raise ValidationError({
                    "status": _("An active API key must have ACTIVE status.")
                })

            if not self.api_key:
                raise ValidationError({
                    "api_key": _("An active API key must have a key value.")
                })

            if self.revoked_at is not None:
                raise ValidationError({
                    "revoked_at": _("A revoked API key cannot be active.")
                })

            if self.expires_at and self.expires_at <= timezone.now():
                raise ValidationError({
                    "expires_at": _("An expired API key cannot be active.")
                })

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            raise ValidationError({
                "revoked_at": _("A revoked API key must have a revocation timestamp.")
            })

        if self.status != self.Status.REVOKED and self.revoked_at is not None:
            raise ValidationError({
                "status": _("An API key with a revocation timestamp must be REVOKED.")
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)