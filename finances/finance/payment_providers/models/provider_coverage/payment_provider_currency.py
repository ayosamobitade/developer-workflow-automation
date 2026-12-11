import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderCurrency(models.Model):
    """
    Represents a currency supported by a payment provider.

    Stores provider-specific currency configuration, including supported
    payment operations, transaction limits, and the period during which
    the currency configuration is effective.
    """

    class CurrencyStatus(models.TextChoices):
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
        related_name="supported_currencies",
        verbose_name=_("payment provider"),
    )

    currency_code = models.CharField(
        max_length=3,
        verbose_name=_("currency code"),
        help_text=_("Three-letter ISO 4217 currency code."),
    )
    currency_name = models.CharField(
        max_length=100,
        verbose_name=_("currency name"),
    )
    currency_symbol = models.CharField(
        max_length=10,
        blank=True,
        default="",
        verbose_name=_("currency symbol"),
    )
    decimal_places = models.PositiveSmallIntegerField(
        default=2,
        verbose_name=_("decimal places"),
        help_text=_("Number of fractional digits used by the currency."),
    )

    status = models.CharField(
        max_length=20,
        choices=CurrencyStatus.choices,
        default=CurrencyStatus.PENDING,
        db_index=True,
        verbose_name=_("status"),
    )
    is_active = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("active"),
    )
    is_default = models.BooleanField(
        default=False,
        verbose_name=_("default currency"),
        help_text=_("Whether this is the provider's default transaction currency."),
    )

    supports_collections = models.BooleanField(
        default=True,
        verbose_name=_("supports collections"),
    )
    supports_payouts = models.BooleanField(
        default=False,
        verbose_name=_("supports payouts"),
    )
    supports_refunds = models.BooleanField(
        default=True,
        verbose_name=_("supports refunds"),
    )
    supports_cross_border = models.BooleanField(
        default=False,
        verbose_name=_("supports cross-border transactions"),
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
        verbose_name = _("payment provider currency")
        verbose_name_plural = _("payment provider currencies")
        ordering = [
            "provider__name",
            "display_order",
            "currency_name",
        ]
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="ppcur_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="ppcur_provider_status_idx",
            ),
            models.Index(
                fields=["currency_code", "is_active"],
                name="ppcur_code_active_idx",
            ),
            models.Index(
                fields=["effective_from", "effective_until"],
                name="ppcur_effective_period_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "currency_code"],
                name="ppcur_provider_currency_uniq",
            ),
            models.CheckConstraint(
                condition=~Q(currency_code=""),
                name="ppcur_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(currency_name=""),
                name="ppcur_name_not_empty",
            ),
            models.CheckConstraint(
                condition=Q(decimal_places__gte=0) & Q(decimal_places__lte=6),
                name="ppcur_decimal_places_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_transaction_amount__isnull=True)
                    | Q(minimum_transaction_amount__gte=Decimal("0"))
                ),
                name="ppcur_min_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_transaction_amount__isnull=True)
                    | Q(maximum_transaction_amount__gt=Decimal("0"))
                ),
                name="ppcur_max_amount_positive",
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
                name="ppcur_valid_amount_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gt=F("effective_from"))
                ),
                name="ppcur_valid_effective_period",
            ),
        ]

    def __str__(self):
        return f"{self.currency_code} - {self.provider.name}"

    def clean(self):
        super().clean()

        self.currency_code = (self.currency_code or "").strip().upper()
        self.currency_name = (self.currency_name or "").strip()
        self.currency_symbol = (self.currency_symbol or "").strip()

        errors = {}

        if not self.currency_code:
            errors["currency_code"] = _("Currency code is required.")
        elif (
            len(self.currency_code) != 3
            or not self.currency_code.isalpha()
            or not self.currency_code.isascii()
        ):
            errors["currency_code"] = _(
                "Currency code must be a three-letter ISO 4217 code."
            )

        if not self.currency_name:
            errors["currency_name"] = _("Currency name is required.")

        if not isinstance(self.decimal_places, int) or not 0 <= self.decimal_places <= 6:
            errors["decimal_places"] = _(
                "Decimal places must be an integer between 0 and 6."
            )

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
            and self.maximum_transaction_amount < self.minimum_transaction_amount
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
                "Currency expiration must be later than its effective start date."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _("Currency metadata must be a dictionary.")

        if self.is_default and not self.is_active:
            errors["is_default"] = _(
                "An inactive currency cannot be the provider's default currency."
            )

        if self.is_active:
            now = timezone.now()

            if self.status != self.CurrencyStatus.ACTIVE:
                errors["status"] = _(
                    "Currency must have an ACTIVE status before activation."
                )

            if self.effective_from and self.effective_from > now:
                errors["effective_from"] = _(
                    "Currency cannot be activated before its effective start date."
                )

            if self.effective_until and self.effective_until <= now:
                errors["effective_until"] = _(
                    "Expired currency configuration cannot be active."
                )

            if self.provider_id:
                if not self.provider.is_active:
                    errors["provider"] = _(
                        "Currency cannot be active for an inactive payment provider."
                    )
                elif not self.provider.is_enabled:
                    errors["provider"] = _(
                        "Currency cannot be active for a provider that is not "
                        "enabled for processing."
                    )

            if not any(
                (
                    self.supports_collections,
                    self.supports_payouts,
                    self.supports_refunds,
                )
            ):
                errors["supports_collections"] = _(
                    "Active currency must support at least one of collections, "
                    "payouts, or refunds."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.currency_code = (self.currency_code or "").strip().upper()
        self.currency_name = (self.currency_name or "").strip()
        self.currency_symbol = (self.currency_symbol or "").strip()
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
            and self.status == self.CurrencyStatus.ACTIVE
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

        return tuple(operations)