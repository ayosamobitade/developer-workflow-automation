import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProvider(models.Model):
    """
    Represents an external payment service provider integrated with the platform.

    A payment provider supplies payment processing capabilities through an
    external financial institution, payment gateway, processor, or alternative
    payment service.
    """

    class IntegrationMode(models.TextChoices):
        API = "API", _("API Integration")
        HOSTED_CHECKOUT = "HOSTED_CHECKOUT", _("Hosted Checkout")
        REDIRECT = "REDIRECT", _("Redirect Integration")
        EMBEDDED = "EMBEDDED", _("Embedded Integration")
        WEBHOOK = "WEBHOOK", _("Webhook Integration")
        MANUAL = "MANUAL", _("Manual Integration")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.SlugField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text=_("Unique machine-readable identifier for the provider."),
    )

    name = models.CharField(
        max_length=150,
        db_index=True,
        help_text=_("Official or commonly recognized name of the provider."),
    )

    legal_name = models.CharField(
        max_length=200,
        blank=True,
        help_text=_("Registered legal name of the provider."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of the provider and its payment services."),
    )

    provider_type = models.ForeignKey(
        "core_provider.PaymentProviderType",
        on_delete=models.PROTECT,
        related_name="providers",
        help_text=_("Classification of this payment provider."),
    )

    integration_mode = models.CharField(
        max_length=30,
        choices=IntegrationMode.choices,
        default=IntegrationMode.API,
        help_text=_("Primary integration method used to communicate with the provider."),
    )

    website_url = models.URLField(
        blank=True,
        help_text=_("Official website of the payment provider."),
    )

    documentation_url = models.URLField(
        blank=True,
        help_text=_("Developer documentation URL."),
    )

    support_email = models.EmailField(
        blank=True,
        help_text=_("Provider's technical or customer support email."),
    )

    support_phone = models.CharField(
        max_length=30,
        blank=True,
        help_text=_("Provider's support telephone number."),
    )

    logo_url = models.URLField(
        blank=True,
        help_text=_("URL of the provider's logo."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether the provider is available for platform operations."),
    )

    is_enabled = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether the provider has been enabled for actual processing."),
    )

    is_test_mode_supported = models.BooleanField(
        default=True,
        help_text=_("Whether the provider supports test or sandbox operations."),
    )

    is_live_mode_supported = models.BooleanField(
        default=True,
        help_text=_("Whether the provider supports live payment processing."),
    )

    is_system = models.BooleanField(
        default=False,
        help_text=_("Whether this is a protected platform-defined provider."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing available providers."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive provider metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider")
        verbose_name_plural = _("Payment Providers")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "is_enabled"],
                name="pp_active_enabled_idx",
            ),
            models.Index(
                fields=["provider_type", "is_active"],
                name="pp_type_active_idx",
            ),
            models.Index(
                fields=["is_active", "display_order"],
                name="pp_active_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_live_mode_supported=True)
                    | models.Q(is_test_mode_supported=True)
                ),
                name="pp_supports_processing_mode",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        if self.provider_type_id and not self.provider_type.is_active:
            raise ValidationError({
                "provider_type": _(
                    "An inactive provider type cannot be assigned to a provider."
                )
            })

        if self.is_enabled and not self.is_active:
            raise ValidationError({
                "is_enabled": _(
                    "An inactive provider cannot be enabled for processing."
                )
            })

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        if self.legal_name:
            self.legal_name = self.legal_name.strip()

        super().save(*args, **kwargs)