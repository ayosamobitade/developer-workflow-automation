import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderPaymentMethod(models.Model):
    """
    Represents a payment method supported by a payment provider.

    Stores provider-specific payment method configuration, including its
    classification, supported transaction operations, processing requirements,
    transaction limits, and effective period.
    """

    class PaymentMethodType(models.TextChoices):
        CARD = "CARD", _("Card")
        BANK_TRANSFER = "BANK_TRANSFER", _("Bank transfer")
        BANK_ACCOUNT = "BANK_ACCOUNT", _("Bank account")
        MOBILE_MONEY = "MOBILE_MONEY", _("Mobile money")
        USSD = "USSD", _("USSD")
        WALLET = "WALLET", _("Digital wallet")
        DIRECT_DEBIT = "DIRECT_DEBIT", _("Direct debit")
        QR_CODE = "QR_CODE", _("QR code")
        CASH = "CASH", _("Cash")
        CRYPTOCURRENCY = "CRYPTOCURRENCY", _("Cryptocurrency")
        BUY_NOW_PAY_LATER = "BUY_NOW_PAY_LATER", _("Buy now, pay later")
        OTHER = "OTHER", _("Other")

    class PaymentMethodStatus(models.TextChoices):
        ACTIVE = "ACTIVE", _("Active")
        INACTIVE = "INACTIVE", _("Inactive")
        PENDING = "PENDING", _("Pending")
        SUSPENDED = "SUSPENDED", _("Suspended")
        RESTRICTED = "RESTRICTED", _("Restricted")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="supported_payment_methods",
        verbose_name=_("payment provider"),
    )

    method_code = models.CharField(
        max_length=50,
        verbose_name=_("payment method code"),
        help_text=_(
            "Provider-specific unique code identifying this payment method."
        ),
    )
    method_name = models.CharField(
        max_length=100,
        verbose_name=_("payment method name"),
    )
    method_type = models.CharField(
        max_length=30,
        choices=PaymentMethodType.choices,
        default=PaymentMethodType.OTHER,
        db_index=True,
        verbose_name=_("payment method type"),
    )
    description = models.TextField(
        blank=True,
        default="",
        verbose_name=_("description"),
    )

    status = models.CharField(
        max_length=20,
        choices=PaymentMethodStatus.choices,
        default=PaymentMethodStatus.PENDING,
        db_index=True,
        verbose_name=_("status"),
    )
    is_active = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("active"),
    )

    supports_collections = models.BooleanField(
        default=True,
        verbose_name=_("supports collections"),
        help_text=_("Whether this method can be used to collect payments."),
    )
    supports_payouts = models.BooleanField(
        default=False,
        verbose_name=_("supports payouts"),
        help_text=_("Whether this method can be used to send payouts."),
    )
    supports_refunds = models.BooleanField(
        default=True,
        verbose_name=_("supports refunds"),
    )
    supports_cross_border = models.BooleanField(
        default=False,
        verbose_name=_("supports cross-border transactions"),
    )
    supports_recurring = models.BooleanField(
        default=False,
        verbose_name=_("supports recurring payments"),
    )

    requires_customer_action = models.BooleanField(
        default=False,
        verbose_name=_("requires customer action"),
        help_text=_(
            "Whether the customer must take an additional action to complete "
            "a transaction."
        ),
    )
    requires_redirect = models.BooleanField(
        default=False,
        verbose_name=_("requires redirect"),
        help_text=_(
            "Whether transaction processing requires redirecting the customer "
            "to an external page."
        ),
    )
    requires_authorization = models.BooleanField(
        default=False,
        verbose_name=_("requires authorization"),
        help_text=_(
            "Whether the payment method requires a separate authorization step."
        ),
    )

    minimum_transaction_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name=_("minimum transaction amount"),
    )
    maximum_transaction_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name=_("maximum transaction amount"),
    )

    settlement_delay_days = models.PositiveSmallIntegerField(
        default=0,
        verbose_name=_("settlement delay in days"),
        help_text=_(
            "Expected number of days before collected funds are settled."
        ),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("effective from"),
    )
    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("effective until"),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        verbose_name=_("display order"),
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("metadata"),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("created at"),
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_("updated at"),
    )

    class Meta:
        verbose_name = _("payment provider payment method")
        verbose_name_plural = _("payment provider payment methods")
        ordering = [
            "provider__name",
            "display_order",
            "method_name",
        ]
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="pppm_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="pppm_provider_status_idx",
            ),
            models.Index(
                fields=["method_type", "is_active"],
                name="pppm_type_active_idx",
            ),
            models.Index(
                fields=["effective_from", "effective_until"],
                name="pppm_effective_period_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "method_code"],
                name="pppm_provider_method_code_uniq",
            ),
            models.CheckConstraint(
                condition=~Q(method_code=""),
                name="pppm_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(method_name=""),
                name="pppm_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(minimum_transaction_amount__gte=Decimal("0"))
                ),
                name="pppm_min_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__gt=Decimal("0"))
                ),
                name="pppm_max_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__isnull=True)
                    | Q(
                        maximum_transaction_amount__gte=F(
                            "minimum_transaction_amount"
                        )
                    )
                ),
                name="pppm_valid_amount_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gt=F("effective_from"))
                ),
                name="pppm_valid_effective_period",
            ),
        ]

    def __str__(self):
        return f"{self.method_name} ({self.method_code}) - {self.provider.name}"

    def clean(self):
        super().clean()

        self.method_code = (self.method_code or "").strip().upper()
        self.method_name = (self.method_name or "").strip()
        self.description = (self.description or "").strip()

        errors = {}

        if not self.method_code:
            errors["method_code"] = _("Payment method code is required.")

        if not self.method_name:
            errors["method_name"] = _("Payment method name is required.")

        if self.method_type not in self.PaymentMethodType.values:
            errors["method_type"] = _("Select a valid payment method type.")

        if self.minimum_transaction_amount is not None:
            if self.minimum_transaction_amount < Decimal("0"):
                errors["minimum_transaction_amount"] = _(
                    "Minimum transaction amount cannot be negative."
                )

        if self.maximum_transaction_amount is not None:
            if self.maximum_transaction_amount <= Decimal("0"):
                errors["maximum_transaction_amount"] = _(
                    "Maximum transaction amount must be greater than zero."
                )

        if (
            self.minimum_transaction_amount is not None
            and self.maximum_transaction_amount is not None
            and self.maximum_transaction_amount
            < self.minimum_transaction_amount
        ):
            errors["maximum_transaction_amount"] = _(
                "Maximum transaction amount must be greater than or equal "
                "to the minimum transaction amount."
            )

        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            errors["effective_until"] = _(
                "Payment method expiration must be later than its effective "
                "start date."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Payment method metadata must be a dictionary."
            )

        if self.is_active:
            now = timezone.now()

            if self.status != self.PaymentMethodStatus.ACTIVE:
                errors["status"] = _(
                    "Payment method must have an ACTIVE status before activation."
                )

            if self.effective_from and self.effective_from > now:
                errors["effective_from"] = _(
                    "Payment method cannot be activated before its effective "
                    "start date."
                )

            if self.effective_until and self.effective_until <= now:
                errors["effective_until"] = _(
                    "Expired payment method configuration cannot be active."
                )

            if self.provider_id:
                if not self.provider.is_active:
                    errors["provider"] = _(
                        "Payment method cannot be active for an inactive "
                        "payment provider."
                    )
                elif not self.provider.is_enabled:
                    errors["provider"] = _(
                        "Payment method cannot be active for a provider that "
                        "is not enabled for processing."
                    )

            if not any(
                (
                    self.supports_collections,
                    self.supports_payouts,
                    self.supports_refunds,
                )
            ):
                errors["supports_collections"] = _(
                    "Active payment method must support at least one of "
                    "collections, payouts, or refunds."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.method_code = (self.method_code or "").strip().upper()
        self.method_name = (self.method_name or "").strip()
        self.description = (self.description or "").strip()
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def is_currently_effective(self):
        now = timezone.now()

        return (
            (self.effective_from is None or self.effective_from <= now)
            and (self.effective_until is None or self.effective_until > now)
        )

    @property
    def is_available(self):
        return (
            self.is_active
            and self.status == self.PaymentMethodStatus.ACTIVE
            and self.is_currently_effective
            and self.provider.is_active
            and self.provider.is_enabled
        )

    @property
    def supported_operations(self):
        operations = []

        if self.supports_collections:
            operations.append("collections")

        if self.supports_payouts:
            operations.append("payouts")

        if self.supports_refunds:
            operations.append("refunds")

        if self.supports_cross_border:
            operations.append("cross_border")

        if self.supports_recurring:
            operations.append("recurring")

        return tuple(operations)