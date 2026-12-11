import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderType(models.Model):
    """
    Defines the supported types of payment service providers.

    A provider type classifies payment providers according to their primary
    financial processing role, integration model, and supported operations.
    """

    class TypeChoices(models.TextChoices):
        PAYMENT_GATEWAY = "PAYMENT_GATEWAY", _("Payment Gateway")
        PAYMENT_PROCESSOR = "PAYMENT_PROCESSOR", _("Payment Processor")
        ACQUIRER = "ACQUIRER", _("Acquirer")
        BANK = "BANK", _("Bank")
        MOBILE_MONEY_OPERATOR = "MOBILE_MONEY_OPERATOR", _("Mobile Money Operator")
        DIGITAL_WALLET = "DIGITAL_WALLET", _("Digital Wallet")
        PAYMENT_FACILITATOR = "PAYMENT_FACILITATOR", _("Payment Facilitator")
        PAYMENT_ORCHESTRATOR = "PAYMENT_ORCHESTRATOR", _("Payment Orchestrator")
        BUY_NOW_PAY_LATER = "BUY_NOW_PAY_LATER", _("Buy Now Pay Later")
        CRYPTOCURRENCY_PROCESSOR = "CRYPTOCURRENCY_PROCESSOR", _("Cryptocurrency Processor")
        ALTERNATIVE_PAYMENT_PROVIDER = "ALTERNATIVE_PAYMENT_PROVIDER", _("Alternative Payment Provider")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
        help_text=_("Unique machine-readable identifier for this provider type."),
    )

    name = models.CharField(
        max_length=100,
        unique=True,
        help_text=_("Human-readable name of the payment provider type."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Detailed description of this payment provider type."),
    )

    type = models.CharField(
        max_length=50,
        choices=TypeChoices.choices,
        unique=True,
        db_index=True,
        help_text=_("Classification of the payment provider."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this provider type can be assigned to providers."),
    )

    is_system = models.BooleanField(
        default=False,
        help_text=_("Whether this provider type is a protected system-defined type."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Position used when displaying provider types."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional structured configuration for this provider type."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Type")
        verbose_name_plural = _("Payment Provider Types")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="pp_type_active_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_type_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_type_name_not_empty",
            ),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        self.name = self.name.strip()
        super().save(*args, **kwargs)