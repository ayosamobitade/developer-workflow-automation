import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderCapability(models.Model):
    """
    Defines an individual capability supported by a payment provider.

    Capabilities describe the payment operations, processing features, and
    financial services a provider can perform. They allow provider selection,
    routing, and integration services to determine whether a provider supports
    a particular operation.
    """

    class CapabilityCategory(models.TextChoices):
        PAYMENT_PROCESSING = "PAYMENT_PROCESSING", _("Payment Processing")
        PAYMENT_METHOD = "PAYMENT_METHOD", _("Payment Method")
        TRANSACTION_OPERATION = "TRANSACTION_OPERATION", _("Transaction Operation")
        REFUND = "REFUND", _("Refund")
        SETTLEMENT = "SETTLEMENT", _("Settlement")
        PAYOUT = "PAYOUT", _("Payout")
        RECURRING_PAYMENT = "RECURRING_PAYMENT", _("Recurring Payment")
        SECURITY = "SECURITY", _("Security")
        VERIFICATION = "VERIFICATION", _("Verification")
        REPORTING = "REPORTING", _("Reporting")
        INTEGRATION = "INTEGRATION", _("Integration")
        OTHER = "OTHER", _("Other")

    class AvailabilityMode(models.TextChoices):
        LIVE = "LIVE", _("Live")
        TEST = "TEST", _("Test")
        BOTH = "BOTH", _("Live and Test")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="capabilities",
        help_text=_("Payment provider offering this capability."),
    )

    code = models.SlugField(
        max_length=100,
        help_text=_("Unique machine-readable capability identifier."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name of the capability."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of what the capability enables."),
    )

    category = models.CharField(
        max_length=40,
        choices=CapabilityCategory.choices,
        db_index=True,
        help_text=_("Functional category of this capability."),
    )

    availability_mode = models.CharField(
        max_length=10,
        choices=AvailabilityMode.choices,
        default=AvailabilityMode.BOTH,
        help_text=_("Environments in which this capability is supported."),
    )

    is_supported = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether the provider supports this capability."),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this capability is enabled for provider operations."),
    )

    requires_authorization = models.BooleanField(
        default=False,
        help_text=_("Whether additional authorization is required to use this capability."),
    )

    requires_verification = models.BooleanField(
        default=False,
        help_text=_("Whether verification is required before using this capability."),
    )

    is_system = models.BooleanField(
        default=False,
        help_text=_("Whether this is a platform-defined capability."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider capabilities."),
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Capability-specific configuration and supported parameters."),
    )

    limitations = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Restrictions, thresholds, and operational limitations."),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time from which this capability becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time after which this capability is no longer effective."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Capability")
        verbose_name_plural = _("Payment Provider Capabilities")
        ordering = ("provider", "display_order", "name")
        indexes = [
            models.Index(
                fields=["provider", "is_supported", "is_enabled"],
                name="pp_cap_provider_active_idx",
            ),
            models.Index(
                fields=["category", "is_supported"],
                name="pp_cap_category_support_idx",
            ),
            models.Index(
                fields=["availability_mode", "is_enabled"],
                name="pp_cap_mode_enabled_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "code"],
                name="pp_cap_provider_code_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_cap_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_cap_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_from__isnull=True)
                    | models.Q(effective_until__gt=models.F("effective_from"))
                ),
                name="pp_cap_valid_effective_period",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_enabled=False)
                    | models.Q(is_supported=True)
                ),
                name="pp_cap_enabled_must_be_supported",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.name}"

    def clean(self):
        super().clean()

        errors = {}

        if self.provider_id:
            if not self.provider.is_active and self.is_enabled:
                errors["is_enabled"] = _(
                    "Capabilities cannot be enabled for an inactive provider."
                )

            if not self.provider.is_enabled and self.is_enabled:
                errors["is_enabled"] = _(
                    "Capabilities cannot be enabled when the provider itself is disabled."
                )

        if self.is_enabled and not self.is_supported:
            errors["is_enabled"] = _(
                "An unsupported capability cannot be enabled."
            )

        if (
            self.effective_from
            and self.effective_until
            and self.effective_until <= self.effective_from
        ):
            errors["effective_until"] = _(
                "The effective end date must be later than the effective start date."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        super().save(*args, **kwargs)

    @property
    def is_currently_effective(self):
        from django.utils import timezone

        now = timezone.now()

        if self.effective_from and now < self.effective_from:
            return False

        if self.effective_until and now >= self.effective_until:
            return False

        return True

    @property
    def is_available(self):
        return (
            self.is_supported
            and self.is_enabled
            and self.provider.is_active
            and self.provider.is_enabled
            and self.is_currently_effective
        )