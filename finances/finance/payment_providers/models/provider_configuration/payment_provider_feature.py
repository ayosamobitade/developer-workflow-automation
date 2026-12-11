import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderFeature(models.Model):
    """
    Defines a feature or processing capability supported by a payment provider.

    Features describe provider-specific functionality that can be enabled,
    disabled, or selectively exposed by the platform. Each feature belongs
    to a payment provider and has a unique machine-readable code within that
    provider.
    """

    class FeatureType(models.TextChoices):
        PAYMENT_METHOD = "PAYMENT_METHOD", _("Payment Method")
        TRANSACTION = "TRANSACTION", _("Transaction")
        REFUND = "REFUND", _("Refund")
        PAYOUT = "PAYOUT", _("Payout")
        SUBSCRIPTION = "SUBSCRIPTION", _("Subscription")
        INSTALLMENT = "INSTALLMENT", _("Installment")
        TOKENIZATION = "TOKENIZATION", _("Tokenization")
        FRAUD_PREVENTION = "FRAUD_PREVENTION", _("Fraud Prevention")
        DISPUTE = "DISPUTE", _("Dispute Management")
        RECURRING_PAYMENT = "RECURRING_PAYMENT", _("Recurring Payment")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="features",
        help_text=_("Payment provider that supplies this feature."),
    )

    code = models.SlugField(
        max_length=100,
        help_text=_("Unique machine-readable feature identifier for this provider."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name of the provider feature."),
    )

    feature_type = models.CharField(
        max_length=30,
        choices=FeatureType.choices,
        default=FeatureType.OTHER,
        db_index=True,
        help_text=_("Classification of the provider feature."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the feature and its functionality."),
    )

    is_supported = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether the provider supports this feature."),
    )

    is_enabled = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this feature is enabled for platform use."),
    )

    is_test_supported = models.BooleanField(
        default=True,
        help_text=_("Whether this feature is available in test environments."),
    )

    is_live_supported = models.BooleanField(
        default=True,
        help_text=_("Whether this feature is available in live environments."),
    )

    is_system = models.BooleanField(
        default=False,
        help_text=_("Whether this is a protected platform-defined feature."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider features."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive feature metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Feature")
        verbose_name_plural = _("Payment Provider Features")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["provider", "is_supported"],
                name="ppf_provider_supported_idx",
            ),
            models.Index(
                fields=["provider", "is_enabled"],
                name="ppf_provider_enabled_idx",
            ),
            models.Index(
                fields=["feature_type", "is_supported"],
                name="ppf_type_supported_idx",
            ),
            models.Index(
                fields=["provider", "display_order"],
                name="ppf_provider_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "code"],
                name="ppf_provider_code_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="ppf_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="ppf_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_test_supported=True)
                    | models.Q(is_live_supported=True)
                ),
                name="ppf_supports_processing_mode",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_enabled=False)
                    | models.Q(is_supported=True)
                ),
                name="ppf_enabled_requires_support",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name}: {self.name}"

    def clean(self):
        super().clean()

        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        if not self.code:
            raise ValidationError({
                "code": _("Feature code cannot be empty.")
            })

        if not self.name:
            raise ValidationError({
                "name": _("Feature name cannot be empty.")
            })

        if self.is_enabled and not self.is_supported:
            raise ValidationError({
                "is_enabled": _(
                    "A feature that is not supported cannot be enabled."
                )
            })

        if not self.is_test_supported and not self.is_live_supported:
            raise ValidationError({
                "is_test_supported": _(
                    "A feature must be supported in at least one processing mode."
                ),
                "is_live_supported": _(
                    "A feature must be supported in at least one processing mode."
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