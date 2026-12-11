import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderWebhookEndpoint(models.Model):
    """
    Configures a destination to which payment provider webhook events are sent.

    Endpoints belong to a payment provider and define the destination URL,
    supported events, authentication configuration, and delivery behaviour.
    Secret values should be encrypted by the application before persistence.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        ACTIVE = "ACTIVE", _("Active")
        INACTIVE = "INACTIVE", _("Inactive")
        SUSPENDED = "SUSPENDED", _("Suspended")
        DISABLED = "DISABLED", _("Disabled")
        FAILED = "FAILED", _("Failed")

    class Environment(models.TextChoices):
        TEST = "TEST", _("Test")
        LIVE = "LIVE", _("Live")
        BOTH = "BOTH", _("Both")

    class AuthenticationType(models.TextChoices):
        NONE = "NONE", _("None")
        BEARER = "BEARER", _("Bearer Token")
        BASIC = "BASIC", _("Basic Authentication")
        API_KEY = "API_KEY", _("API Key")
        HMAC = "HMAC", _("HMAC Signature")
        CUSTOM = "CUSTOM", _("Custom")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="webhook_endpoints",
    )

    provider_account = models.ForeignKey(
        "payment_providers.PaymentProviderAccount",
        on_delete=models.SET_NULL,
        related_name="webhook_endpoints",
        null=True,
        blank=True,
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    url = models.URLField(
        max_length=2048,
        help_text="HTTPS destination that receives webhook requests.",
    )

    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.LIVE,
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    authentication_type = models.CharField(
        max_length=20,
        choices=AuthenticationType.choices,
        default=AuthenticationType.NONE,
    )

    authentication_config = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Authentication configuration. Store secrets encrypted and "
            "never expose them in API responses or logs."
        ),
    )

    signing_secret = models.TextField(
        blank=True,
        help_text="Encrypted secret used to sign or verify webhook requests.",
    )

    subscribed_events = models.JSONField(
        default=list,
        blank=True,
        help_text="List of event types this endpoint is subscribed to.",
    )

    custom_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive HTTP headers sent with requests.",
    )

    http_method = models.CharField(
        max_length=10,
        default="POST",
    )

    timeout_seconds = models.PositiveIntegerField(
        default=30,
    )

    maximum_attempts = models.PositiveIntegerField(
        default=5,
    )

    retry_interval_seconds = models.PositiveIntegerField(
        default=60,
    )

    retry_backoff_multiplier = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=2.00,
    )

    maximum_retry_interval_seconds = models.PositiveIntegerField(
        default=3600,
    )

    verify_ssl = models.BooleanField(
        default=True,
    )

    allow_redirects = models.BooleanField(
        default=False,
    )

    last_verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_delivery_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    last_successful_delivery_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_failed_delivery_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    consecutive_failure_count = models.PositiveIntegerField(
        default=0,
    )

    total_delivery_count = models.PositiveBigIntegerField(
        default=0,
    )

    successful_delivery_count = models.PositiveBigIntegerField(
        default=0,
    )

    failed_delivery_count = models.PositiveBigIntegerField(
        default=0,
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    disabled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    suspended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    suspension_reason = models.TextField(
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_webhook_endpoints"
        verbose_name = "Payment Provider Webhook Endpoint"
        verbose_name_plural = "Payment Provider Webhook Endpoints"
        ordering = ("provider", "name")
        indexes = [
            models.Index(
                fields=("provider", "status"),
                name="ppwh_ep_provider_status_idx",
            ),
            models.Index(
                fields=("provider", "environment", "is_active"),
                name="ppwh_ep_provider_env_idx",
            ),
            models.Index(
                fields=("status", "last_delivery_at"),
                name="ppwh_ep_status_delivery_idx",
            ),
            models.Index(
                fields=("is_active", "is_primary"),
                name="ppwh_ep_active_primary_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(timeout_seconds__gte=1),
                name="ppwh_ep_timeout_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(maximum_attempts__gte=1),
                name="ppwh_ep_max_attempts_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(retry_backoff_multiplier__gte=1),
                name="ppwh_ep_backoff_gte_1",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        successful_delivery_count__lte=models.F(
                            "total_delivery_count"
                        )
                    )
                ),
                name="ppwh_ep_success_lte_total",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        failed_delivery_count__lte=models.F(
                            "total_delivery_count"
                        )
                    )
                ),
                name="ppwh_ep_failed_lte_total",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.provider})"

    def clean(self):
        super().clean()
        errors = {}

        if self.url and not self.url.lower().startswith("https://"):
            errors["url"] = "Webhook endpoint URLs must use HTTPS."

        if self.authentication_config is not None and not isinstance(
            self.authentication_config,
            dict,
        ):
            errors["authentication_config"] = (
                "Authentication configuration must be a JSON object."
            )

        if self.custom_headers is not None and not isinstance(
            self.custom_headers,
            dict,
        ):
            errors["custom_headers"] = (
                "Custom headers must be a JSON object."
            )

        if self.subscribed_events is not None:
            if not isinstance(self.subscribed_events, list):
                errors["subscribed_events"] = (
                    "Subscribed events must be a list."
                )
            elif any(
                not isinstance(event, str) or not event.strip()
                for event in self.subscribed_events
            ):
                errors["subscribed_events"] = (
                    "Each subscribed event must be a non-empty string."
                )
            elif len(self.subscribed_events) != len(set(self.subscribed_events)):
                errors["subscribed_events"] = (
                    "Subscribed events must not contain duplicates."
                )

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.timeout_seconds is not None and self.timeout_seconds < 1:
            errors["timeout_seconds"] = (
                "Timeout must be at least one second."
            )

        if self.maximum_attempts is not None and self.maximum_attempts < 1:
            errors["maximum_attempts"] = (
                "Maximum attempts must be at least one."
            )

        if (
            self.retry_backoff_multiplier is not None
            and self.retry_backoff_multiplier < 1
        ):
            errors["retry_backoff_multiplier"] = (
                "Retry backoff multiplier must be at least one."
            )

        if (
            self.successful_delivery_count is not None
            and self.total_delivery_count is not None
            and self.successful_delivery_count > self.total_delivery_count
        ):
            errors["successful_delivery_count"] = (
                "Successful delivery count cannot exceed total delivery count."
            )

        if (
            self.failed_delivery_count is not None
            and self.total_delivery_count is not None
            and self.failed_delivery_count > self.total_delivery_count
        ):
            errors["failed_delivery_count"] = (
                "Failed delivery count cannot exceed total delivery count."
            )

        if self.status == self.Status.ACTIVE and not self.is_active:
            errors["is_active"] = (
                "An active endpoint must have is_active set to True."
            )

        if self.status in {
            self.Status.DISABLED,
            self.Status.SUSPENDED,
        } and self.is_active:
            errors["is_active"] = (
                "A disabled or suspended endpoint cannot be active."
            )

        if self.status == self.Status.SUSPENDED and self.suspended_at is None:
            errors["suspended_at"] = (
                "A suspended endpoint must have a suspension timestamp."
            )

        if self.status == self.Status.DISABLED and self.disabled_at is None:
            errors["disabled_at"] = (
                "A disabled endpoint must have a disabled timestamp."
            )

        if self.provider_account_id and self.provider_id:
            account_provider_id = getattr(
                self.provider_account,
                "provider_id",
                None,
            )
            if (
                account_provider_id is not None
                and account_provider_id != self.provider_id
            ):
                errors["provider_account"] = (
                    "The provider account must belong to the selected provider."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.http_method:
            self.http_method = self.http_method.upper()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def accepts_deliveries(self):
        return (
            self.is_active
            and self.status == self.Status.ACTIVE
            and self.url.lower().startswith("https://")
        )

    @property
    def has_subscriptions(self):
        return bool(self.subscribed_events)

    @property
    def delivery_success_rate(self):
        if not self.total_delivery_count:
            return 0.0

        return (
            self.successful_delivery_count
            / self.total_delivery_count
        ) * 100

    def is_subscribed_to(self, event_type):
        if not isinstance(event_type, str) or not event_type.strip():
            return False

        return event_type in self.subscribed_events

    def activate(self, *, save=True):
        self.status = self.Status.ACTIVE
        self.is_active = True
        self.activated_at = timezone.now()
        self.disabled_at = None
        self.suspended_at = None
        self.suspension_reason = ""

        if save:
            self.save()

    def disable(self, *, save=True):
        self.status = self.Status.DISABLED
        self.is_active = False
        self.disabled_at = timezone.now()

        if save:
            self.save()

    def suspend(self, reason="", *, save=True):
        self.status = self.Status.SUSPENDED
        self.is_active = False
        self.suspended_at = timezone.now()
        self.suspension_reason = reason or ""

        if save:
            self.save()