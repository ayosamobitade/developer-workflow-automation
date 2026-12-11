import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderAccessToken(models.Model):
    """
    Stores an access token issued by an external payment provider.

    Access tokens are associated with a payment provider and may be scoped
    to a specific provider account. Token values and refresh credentials are
    sensitive and must never be exposed through ordinary representations,
    logs, or administrative listings.
    """

    class TokenType(models.TextChoices):
        BEARER = "BEARER", _("Bearer")
        MAC = "MAC", _("MAC")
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
        related_name="access_tokens",
        help_text=_("Payment provider that issued this access token."),
    )

    provider_account = models.ForeignKey(
        "provider_accounts.PaymentProviderAccount",
        on_delete=models.CASCADE,
        related_name="access_tokens",
        null=True,
        blank=True,
        help_text=_("Optional provider account associated with this token."),
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Optional internal label identifying this token."),
    )

    token_type = models.CharField(
        max_length=20,
        choices=TokenType.choices,
        default=TokenType.BEARER,
        help_text=_("Authentication scheme used with the access token."),
    )

    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.TEST,
        db_index=True,
        help_text=_("Provider environment for which this token is valid."),
    )

    access_token = models.TextField(
        help_text=_("Encrypted or otherwise securely stored access token value."),
    )

    refresh_token = models.TextField(
        blank=True,
        help_text=_("Encrypted or otherwise securely stored refresh token value."),
    )

    token_prefix = models.CharField(
        max_length=30,
        blank=True,
        help_text=_("Non-sensitive token prefix for identification, if available."),
    )

    scopes = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Permissions or scopes granted to this access token."),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Current lifecycle status of this access token."),
    )

    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this token is currently available for authentication."),
    )

    issued_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when the provider issued this token."),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time when this token expires."),
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Most recent date and time this token was used."),
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when this token was revoked."),
    )

    last_refreshed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Most recent date and time the token was refreshed."),
    )

    refresh_failure_count = models.PositiveIntegerField(
        default=0,
        help_text=_("Number of consecutive refresh attempts that failed."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive token metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Access Token")
        verbose_name_plural = _("Payment Provider Access Tokens")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider", "environment", "status"],
                name="pp_token_prov_env_status_idx",
            ),
            models.Index(
                fields=["provider_account", "status"],
                name="pp_token_account_status_idx",
            ),
            models.Index(
                fields=["is_active", "expires_at"],
                name="pp_token_active_expiry_idx",
            ),
            models.Index(
                fields=["provider", "is_active"],
                name="pp_token_provider_active_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(refresh_failure_count__gte=0),
                name="pp_token_refresh_fail_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expires_at__isnull=True)
                    | models.Q(issued_at__isnull=True)
                    | models.Q(expires_at__gt=models.F("issued_at"))
                ),
                name="pp_token_expiry_after_issue",
            ),
            models.UniqueConstraint(
                fields=["provider", "provider_account", "environment", "name"],
                condition=~models.Q(name=""),
                name="pp_token_provider_account_name_uniq",
            ),
        ]

    def __str__(self):
        label = self.name or self.get_environment_display()
        return f"{self.provider} - {label} access token"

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

        if self.token_prefix:
            self.token_prefix = self.token_prefix.strip()

        if not isinstance(self.scopes, list):
            raise ValidationError({
                "scopes": _("Token scopes must be provided as a list.")
            })

        if not all(isinstance(scope, str) and scope.strip() for scope in self.scopes):
            raise ValidationError({
                "scopes": _("Each token scope must be a non-empty string.")
            })

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Token metadata must be a dictionary.")
            })

        if self.issued_at and self.expires_at and self.expires_at <= self.issued_at:
            raise ValidationError({
                "expires_at": _("Token expiration must be later than its issue time.")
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
                    "status": _("An active token must have ACTIVE status.")
                })

            if not self.access_token:
                raise ValidationError({
                    "access_token": _("An active token must have an access token value.")
                })

            if self.revoked_at is not None:
                raise ValidationError({
                    "revoked_at": _("A revoked token cannot be active.")
                })

            if self.expires_at and self.expires_at <= timezone.now():
                raise ValidationError({
                    "expires_at": _("An expired token cannot be active.")
                })

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            raise ValidationError({
                "revoked_at": _("A revoked token must have a revocation timestamp.")
            })

        if self.status != self.Status.REVOKED and self.revoked_at is not None:
            raise ValidationError({
                "status": _("A token with a revocation timestamp must be REVOKED.")
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)