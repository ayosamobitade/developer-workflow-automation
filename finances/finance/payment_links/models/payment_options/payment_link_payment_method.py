from __future__ import annotations

import re
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class PaymentLinkPaymentMethod(models.Model):
    """
    Configures a payment method available on an individual payment link.

    A payment method connects a PaymentLink to a PaymentLinkProvider and
    stores the method-specific settings required to present and process that
    payment option during checkout.

    Provider credentials and other secrets must not be stored in this model.
    They belong in the dedicated secure credentials facility used by the
    payment integration layer.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        MAINTENANCE = "maintenance", "Maintenance"
        DEPRECATED = "deprecated", "Deprecated"

    class Environment(models.TextChoices):
        SANDBOX = "sandbox", "Sandbox"
        PRODUCTION = "production", "Production"
        BOTH = "both", "Sandbox and Production"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="payment_methods",
        db_index=True,
        help_text="Payment link on which this payment method is available.",
    )

    provider = models.ForeignKey(
        "payment_links.PaymentLinkProvider",
        on_delete=models.PROTECT,
        related_name="payment_methods",
        db_index=True,
        help_text="Payment provider responsible for processing this method.",
    )

    method_code = models.SlugField(
        max_length=100,
        help_text=(
            "Stable payment method identifier, matching a method code "
            "supported by the selected provider."
        ),
    )

    name = models.CharField(
        max_length=150,
        help_text="Internal name used to identify this payment method.",
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Customer-facing payment method name displayed at checkout.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Customer-facing description of this payment option.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Availability status of this payment method on the payment link.",
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.BOTH,
        help_text="Transaction environments enabled for this payment method.",
    )

    is_default = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this is the preferred payment method for the link.",
    )

    is_featured = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this method should receive featured placement at checkout.",
    )

    requires_customer_action = models.BooleanField(
        default=False,
        help_text=(
            "Whether the customer must complete an additional action, "
            "such as a bank transfer or authorization step."
        ),
    )

    supports_refunds = models.BooleanField(
        default=False,
        help_text="Whether transactions through this method support refunds.",
    )

    supports_recurring = models.BooleanField(
        default=False,
        help_text="Whether this method can be used for recurring payments.",
    )

    minimum_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Minimum amount accepted through this payment method.",
    )

    maximum_amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0001"))],
        help_text="Maximum amount accepted through this payment method.",
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive method-specific configuration. "
            "Credentials and secrets must not be stored here."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive application-specific information.",
    )

    priority = models.PositiveSmallIntegerField(
        default=100,
        db_index=True,
        help_text="Display and selection priority; lower values appear first.",
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this payment method was activated.",
    )

    deactivated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this payment method was deactivated.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_payment_methods"

        verbose_name = "Payment Link Payment Method"
        verbose_name_plural = "Payment Link Payment Methods"

        ordering = ["priority", "name"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="plpm_link_status_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="plpm_provider_status_idx",
            ),
            models.Index(
                fields=["payment_link", "priority"],
                name="plpm_link_priority_idx",
            ),
            models.Index(
                fields=["payment_link", "is_default"],
                name="plpm_link_default_idx",
            ),
            models.Index(
                fields=["method_code", "status"],
                name="plpm_method_status_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link", "provider", "method_code"],
                name="plpm_link_provider_method_uniq",
            ),
            models.UniqueConstraint(
                fields=["payment_link"],
                condition=Q(
                    is_default=True,
                    status="active",
                ),
                name="plpm_one_active_default_per_link",
            ),
            models.CheckConstraint(
                condition=Q(priority__gte=0),
                name="plpm_priority_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_amount__isnull=True)
                    | Q(maximum_amount__isnull=True)
                    | Q(maximum_amount__gte=models.F("minimum_amount"))
                ),
                name="plpm_amount_range_valid",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.display_name or self.name} "
            f"({self.payment_link_id})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.payment_link_id:
            errors["payment_link"] = (
                "A payment method must belong to a payment link."
            )

        if not self.provider_id:
            errors["provider"] = (
                "A payment method must be associated with a payment provider."
            )

        if not self.method_code or not re.fullmatch(
            r"[a-z0-9]+(?:-[a-z0-9]+)*",
            self.method_code,
        ):
            errors["method_code"] = (
                "Method code must contain lowercase letters, numbers, "
                "and single hyphens between segments."
            )

        if not self.name or not self.name.strip():
            errors["name"] = "Payment method name is required."

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment method status."

        if self.environment not in self.Environment.values:
            errors["environment"] = "Unsupported payment method environment."

        if (
            self.minimum_amount is not None
            and self.maximum_amount is not None
            and self.minimum_amount > self.maximum_amount
        ):
            errors["maximum_amount"] = (
                "Maximum amount cannot be less than minimum amount."
            )

        if not isinstance(self.configuration, dict):
            errors["configuration"] = (
                "Payment method configuration must be a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Payment method metadata must be a dictionary."
            )

        if self.is_default and self.status != self.Status.ACTIVE:
            errors["is_default"] = (
                "Only an active payment method can be the default method."
            )

        if (
            self.activated_at is not None
            and self.deactivated_at is not None
            and self.deactivated_at < self.activated_at
        ):
            errors["deactivated_at"] = (
                "Deactivation time cannot precede activation time."
            )

        if self.provider_id:
            provider = self.provider

            if provider.status != provider.Status.ACTIVE:
                errors["provider"] = (
                    "An inactive, unavailable, or deprecated provider "
                    "cannot be assigned to a payment method."
                )

            if (
                self.method_code
                and isinstance(provider.supported_payment_methods, list)
                and provider.supported_payment_methods
                and self.method_code not in provider.supported_payment_methods
            ):
                errors["method_code"] = (
                    "The selected payment method is not supported by "
                    "the selected provider."
                )

            if self.environment == self.Environment.SANDBOX:
                if not provider.supports_sandbox:
                    errors["environment"] = (
                        "The selected provider does not support sandbox transactions."
                    )

            elif self.environment == self.Environment.PRODUCTION:
                if not provider.supports_production:
                    errors["environment"] = (
                        "The selected provider does not support production transactions."
                    )

            elif self.environment == self.Environment.BOTH:
                if (
                    not provider.supports_sandbox
                    or not provider.supports_production
                ):
                    errors["environment"] = (
                        "The selected provider must support both sandbox "
                        "and production transactions."
                    )

        if self.payment_link_id and self.provider_id:
            payment_link = self.payment_link
            provider = self.provider

            if (
                payment_link.currency
                and isinstance(provider.supported_currencies, list)
                and provider.supported_currencies
                and payment_link.currency not in provider.supported_currencies
            ):
                errors["provider"] = (
                    "The selected provider does not support the payment "
                    "link's configured currency."
                )

            if (
                payment_link.status
                in {
                    payment_link.Status.CANCELLED,
                    payment_link.Status.ARCHIVED,
                }
                and self.status == self.Status.ACTIVE
            ):
                errors["status"] = (
                    "An active payment method cannot be assigned to a "
                    "cancelled or archived payment link."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def is_available(self) -> bool:
        return (
            self.status == self.Status.ACTIVE
            and self.provider.status == self.provider.Status.ACTIVE
        )

    @property
    def is_maintenance(self) -> bool:
        return self.status == self.Status.MAINTENANCE

    @property
    def is_deprecated(self) -> bool:
        return self.status == self.Status.DEPRECATED

    @property
    def is_disabled(self) -> bool:
        return self.status == self.Status.INACTIVE

    @property
    def supports_sandbox(self) -> bool:
        return (
            self.environment
            in {
                self.Environment.SANDBOX,
                self.Environment.BOTH,
            }
            and self.provider.supports_sandbox
        )

    @property
    def supports_production(self) -> bool:
        return (
            self.environment
            in {
                self.Environment.PRODUCTION,
                self.Environment.BOTH,
            }
            and self.provider.supports_production
        )

    @property
    def has_amount_limits(self) -> bool:
        return (
            self.minimum_amount is not None
            or self.maximum_amount is not None
        )

    def supports_amount(self, amount: Decimal) -> bool:
        """
        Return whether an amount falls within this method's configured limits.

        This checks method-specific limits only. The payment link's own
        amount rules must also be validated by the payment service.
        """
        if not isinstance(amount, Decimal):
            return False

        if amount <= 0:
            return False

        if (
            self.minimum_amount is not None
            and amount < self.minimum_amount
        ):
            return False

        if (
            self.maximum_amount is not None
            and amount > self.maximum_amount
        ):
            return False

        return True

    def supports_currency(self, currency: str) -> bool:
        """Return whether the provider supports the supplied currency."""
        if not currency:
            return False

        supported_currencies = self.provider.supported_currencies

        if not supported_currencies:
            return True

        if not isinstance(supported_currencies, list):
            return False

        return currency.upper() in supported_currencies

    def supports_country(self, country_code: str) -> bool:
        """Return whether the provider supports the supplied country."""
        if not country_code:
            return False

        supported_countries = self.provider.supported_countries

        if not supported_countries:
            return True

        if not isinstance(supported_countries, list):
            return False

        return country_code.upper() in supported_countries

    def supports_capability(self, capability: str) -> bool:
        """Return whether the provider enables a named capability."""
        if not capability:
            return False

        return self.provider.supports_capability(capability)