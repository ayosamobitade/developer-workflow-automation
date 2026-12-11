from __future__ import annotations

import re
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentLinkProvider(models.Model):
    """
    Represents a payment provider available to payment links.

    This model stores provider identity, availability, supported payment
    capabilities, and non-sensitive integration metadata. Provider secrets,
    API keys, access tokens, private keys, and authentication credentials
    must be stored in a dedicated secure credentials facility and must never
    be persisted in this model.
    """

    class ProviderType(models.TextChoices):
        PAYMENT_GATEWAY = "payment_gateway", "Payment Gateway"
        BANK = "bank", "Bank"
        MOBILE_MONEY = "mobile_money", "Mobile Money"
        DIGITAL_WALLET = "digital_wallet", "Digital Wallet"
        OTHER = "other", "Other"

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

    code = models.SlugField(
        max_length=100,
        unique=True,
        help_text="Stable unique identifier used internally to reference this provider.",
    )

    name = models.CharField(
        max_length=150,
        help_text="Canonical name of the payment provider.",
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Human-readable provider name displayed to administrators and customers.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Description of the provider and its payment services.",
    )

    provider_type = models.CharField(
        max_length=30,
        choices=ProviderType.choices,
        default=ProviderType.PAYMENT_GATEWAY,
        db_index=True,
        help_text="Category of payment provider.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Current operational availability of this provider.",
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.BOTH,
        help_text="Environments supported by this provider integration.",
    )

    website_url = models.URLField(
        blank=True,
        default="",
        help_text="Official website of the payment provider.",
    )

    documentation_url = models.URLField(
        blank=True,
        default="",
        help_text="Provider integration or API documentation URL.",
    )

    logo_reference = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="Reference to the provider logo stored outside this model.",
    )

    supported_currencies = models.JSONField(
        default=list,
        blank=True,
        help_text="ISO 4217 currency codes supported by this provider.",
    )

    supported_countries = models.JSONField(
        default=list,
        blank=True,
        help_text="ISO 3166-1 alpha-2 country codes supported by this provider.",
    )

    supported_payment_methods = models.JSONField(
        default=list,
        blank=True,
        help_text="Payment method codes supported by this provider.",
    )

    capabilities = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive capability flags describing provider features, "
            "such as refunds, recurring payments, and transaction verification."
        ),
    )

    configuration_schema = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive schema describing configuration options required "
            "to set up this provider integration. Must not contain credentials."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive provider metadata.",
    )

    is_featured = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this provider should receive featured placement.",
    )

    is_test_mode_supported = models.BooleanField(
        default=True,
        help_text="Whether the provider supports test or sandbox transactions.",
    )

    is_live_mode_supported = models.BooleanField(
        default=True,
        help_text="Whether the provider supports production transactions.",
    )

    priority = models.PositiveSmallIntegerField(
        default=100,
        db_index=True,
        help_text="Display and selection priority; lower values appear first.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_providers"

        verbose_name = "Payment Link Provider"
        verbose_name_plural = "Payment Link Providers"

        ordering = ["priority", "name"]

        indexes = [
            models.Index(
                fields=["status", "provider_type"],
                name="plp_status_type_idx",
            ),
            models.Index(
                fields=["status", "priority"],
                name="plp_status_priority_idx",
            ),
            models.Index(
                fields=["provider_type", "priority"],
                name="plp_type_priority_idx",
            ),
            models.Index(
                fields=["is_featured", "status"],
                name="plp_featured_status_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(priority__gte=0),
                name="plp_priority_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return self.display_name or self.name

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.code or not re.fullmatch(
            r"[a-z0-9]+(?:-[a-z0-9]+)*",
            self.code,
        ):
            errors["code"] = (
                "Provider code must contain lowercase letters, numbers, "
                "and single hyphens between segments."
            )

        if not self.name or not self.name.strip():
            errors["name"] = "Provider name is required."

        if self.provider_type not in self.ProviderType.values:
            errors["provider_type"] = "Unsupported payment provider type."

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment provider status."

        if self.environment not in self.Environment.values:
            errors["environment"] = "Unsupported provider environment."

        if not isinstance(self.supported_currencies, list):
            errors["supported_currencies"] = (
                "Supported currencies must be provided as a list."
            )
        else:
            invalid_currencies = [
                currency
                for currency in self.supported_currencies
                if not isinstance(currency, str)
                or not re.fullmatch(r"[A-Z]{3}", currency)
            ]
            if invalid_currencies:
                errors["supported_currencies"] = (
                    "Supported currencies must contain valid three-letter "
                    "uppercase ISO 4217 currency codes."
                )

        if not isinstance(self.supported_countries, list):
            errors["supported_countries"] = (
                "Supported countries must be provided as a list."
            )
        else:
            invalid_countries = [
                country
                for country in self.supported_countries
                if not isinstance(country, str)
                or not re.fullmatch(r"[A-Z]{2}", country)
            ]
            if invalid_countries:
                errors["supported_countries"] = (
                    "Supported countries must contain valid two-letter "
                    "uppercase ISO 3166-1 alpha-2 country codes."
                )

        if not isinstance(self.supported_payment_methods, list):
            errors["supported_payment_methods"] = (
                "Supported payment methods must be provided as a list."
            )
        elif any(
            not isinstance(method, str) or not method.strip()
            for method in self.supported_payment_methods
        ):
            errors["supported_payment_methods"] = (
                "Supported payment methods must contain non-empty strings."
            )

        if not isinstance(self.capabilities, dict):
            errors["capabilities"] = (
                "Provider capabilities must be provided as a dictionary."
            )

        if not isinstance(self.configuration_schema, dict):
            errors["configuration_schema"] = (
                "Provider configuration schema must be provided as a dictionary."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Provider metadata must be provided as a dictionary."
            )

        if self.environment == self.Environment.SANDBOX:
            if self.is_live_mode_supported:
                errors["is_live_mode_supported"] = (
                    "A sandbox-only provider cannot support production mode."
                )

        elif self.environment == self.Environment.PRODUCTION:
            if self.is_test_mode_supported:
                errors["is_test_mode_supported"] = (
                    "A production-only provider cannot support test mode."
                )

        if (
            not self.is_test_mode_supported
            and not self.is_live_mode_supported
        ):
            errors["is_live_mode_supported"] = (
                "A provider must support at least one transaction environment."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def is_available(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def is_maintenance(self) -> bool:
        return self.status == self.Status.MAINTENANCE

    @property
    def is_deprecated(self) -> bool:
        return self.status == self.Status.DEPRECATED

    @property
    def supports_sandbox(self) -> bool:
        return (
            self.environment in {
                self.Environment.SANDBOX,
                self.Environment.BOTH,
            }
            and self.is_test_mode_supported
        )

    @property
    def supports_production(self) -> bool:
        return (
            self.environment in {
                self.Environment.PRODUCTION,
                self.Environment.BOTH,
            }
            and self.is_live_mode_supported
        )

    def supports_currency(self, currency: str) -> bool:
        """Return whether this provider supports the supplied currency."""
        if not currency:
            return False

        return currency.upper() in self.supported_currencies

    def supports_country(self, country_code: str) -> bool:
        """Return whether this provider supports the supplied country."""
        if not country_code:
            return False

        return country_code.upper() in self.supported_countries

    def supports_payment_method(self, method_code: str) -> bool:
        """Return whether this provider supports the supplied payment method."""
        if not method_code:
            return False

        return method_code in self.supported_payment_methods

    def supports_capability(self, capability: str) -> bool:
        """Return whether a named provider capability is enabled."""
        if not capability:
            return False

        return self.capabilities.get(capability) is True