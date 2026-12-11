import uuid

from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify


class PaymentMethodProvider(models.Model):
    """
    Represents a payment provider through which a payment method can
    be processed.

    This model maintains the relationship between supported payment
    providers and the payment method types they facilitate.

    Provider integration credentials, API communication, transaction
    processing, and gateway-specific operations belong to the
    payment_providers application.
    """

    class ProviderCategory(models.TextChoices):
        PAYMENT_GATEWAY = "PAYMENT_GATEWAY", "Payment Gateway"
        BANK = "BANK", "Bank"
        MOBILE_MONEY_OPERATOR = "MOBILE_MONEY_OPERATOR", "Mobile Money Operator"
        DIGITAL_WALLET = "DIGITAL_WALLET", "Digital Wallet Provider"
        PAYMENT_PROCESSOR = "PAYMENT_PROCESSOR", "Payment Processor"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        SUSPENDED = "SUSPENDED", "Suspended"
        DEPRECATED = "DEPRECATED", "Deprecated"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
    )

    code = models.CharField(
        max_length=50,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[a-z][a-z0-9_]*$",
                message=(
                    "Provider code must start with a lowercase letter "
                    "and contain only lowercase letters, numbers, "
                    "and underscores."
                ),
            )
        ],
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
        blank=True,
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    category = models.CharField(
        max_length=30,
        choices=ProviderCategory.choices,
        default=ProviderCategory.PAYMENT_GATEWAY,
        db_index=True,
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    website_url = models.URLField(
        max_length=500,
        blank=True,
    )

    logo_url = models.URLField(
        max_length=500,
        blank=True,
    )

    supported_payment_method_types = models.ManyToManyField(
        "core_payment_method.PaymentMethodType",
        blank=True,
        related_name="providers",
        help_text=(
            "Payment method types supported by this provider."
        ),
    )

    supported_countries = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "ISO 3166-1 alpha-2 country codes supported by this provider."
        ),
    )

    supported_currencies = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "ISO 4217 currency codes supported by this provider."
        ),
    )

    capabilities = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Provider capabilities relevant to payment method usage, "
            "such as recurring payments, refunds, and tokenization."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive provider metadata. Never store credentials, "
            "API secrets, or payment instrument authentication data here."
        ),
    )

    display_order = models.PositiveSmallIntegerField(
        default=0,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    is_verified = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_providers"
        verbose_name = "Payment Method Provider"
        verbose_name_plural = "Payment Method Providers"
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["category", "status"],
                name="pmp_category_status_idx",
            ),
            models.Index(
                fields=["is_active", "display_order"],
                name="pmp_active_order_idx",
            ),
            models.Index(
                fields=["is_verified", "is_active"],
                name="pmp_verified_active_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "category"],
                name="pmp_name_category_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="pmp_display_order_gte_0",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or self.code
            candidate_slug = base_slug

            queryset = type(self).objects.filter(
                slug=candidate_slug,
            )

            if self.pk:
                queryset = queryset.exclude(pk=self.pk)

            if queryset.exists():
                candidate_slug = f"{base_slug}-{self.code}"

            self.slug = candidate_slug

        if not self.display_name:
            self.display_name = self.name

        super().save(*args, **kwargs)

    @property
    def is_available(self):
        """
        Indicates whether the provider is currently available for use.
        """
        return (
            self.is_active
            and self.status == self.Status.ACTIVE
            and self.is_verified
        )

    def supports_payment_method_type(self, payment_method_type):
        """
        Checks whether this provider supports a given payment method type.
        """
        if not payment_method_type or not self.is_available:
            return False

        return self.supported_payment_method_types.filter(
            pk=payment_method_type.pk,
            is_active=True,
        ).exists()

    def supports_country(self, country_code):
        """
        Checks whether the provider supports a country.

        An empty country list indicates that no country restriction
        has been configured.
        """
        if not country_code:
            return False

        if not self.supported_countries:
            return True

        return country_code.upper() in {
            country.upper()
            for country in self.supported_countries
            if isinstance(country, str)
        }

    def supports_currency(self, currency_code):
        """
        Checks whether the provider supports a currency.

        An empty currency list indicates that no currency restriction
        has been configured.
        """
        if not currency_code:
            return False

        if not self.supported_currencies:
            return True

        return currency_code.upper() in {
            currency.upper()
            for currency in self.supported_currencies
            if isinstance(currency, str)
        }

    def __str__(self):
        return self.display_name or self.name