import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify


class CardIssuer(models.Model):
    """
    Represents a financial institution or organization that issues payment
    cards through a supported card network.

    Issuers are maintained as reusable directory records and are associated
    with the card network through which their cards are issued.
    """

    class IssuerType(models.TextChoices):
        BANK = "BANK", "Bank"
        FINANCIAL_INSTITUTION = (
            "FINANCIAL_INSTITUTION",
            "Financial Institution",
        )
        CREDIT_UNION = "CREDIT_UNION", "Credit Union"
        FINTECH = "FINTECH", "Financial Technology Company"
        GOVERNMENT = "GOVERNMENT", "Government Institution"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    card_network = models.ForeignKey(
        "core_payment_method.CardNetwork",
        on_delete=models.PROTECT,
        related_name="card_issuers",
        help_text="Card network through which this issuer issues cards.",
    )

    name = models.CharField(
        max_length=150,
        help_text="Official name of the card-issuing institution.",
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Optional customer-facing name of the card issuer.",
    )

    slug = models.SlugField(
        max_length=200,
        unique=True,
        blank=True,
        help_text="URL-friendly unique identifier for the card issuer.",
    )

    code = models.CharField(
        max_length=50,
        help_text="Institution-specific identifier for the card issuer.",
    )

    issuer_type = models.CharField(
        max_length=30,
        choices=IssuerType.choices,
        default=IssuerType.BANK,
        db_index=True,
        help_text="Classification of the card-issuing institution.",
    )

    description = models.TextField(
        blank=True,
        help_text="Optional description of the card issuer.",
    )

    country_code = models.CharField(
        max_length=2,
        db_index=True,
        help_text="ISO 3166-1 alpha-2 country code of the issuer.",
    )

    country_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Country in which the issuer is registered or operates.",
    )

    logo_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional URL for the issuer's logo.",
    )

    website_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Official website of the card issuer.",
    )

    supports_credit = models.BooleanField(
        default=True,
        help_text="Whether the issuer provides credit cards.",
    )

    supports_debit = models.BooleanField(
        default=True,
        help_text="Whether the issuer provides debit cards.",
    )

    supports_prepaid = models.BooleanField(
        default=False,
        help_text="Whether the issuer provides prepaid cards.",
    )

    supports_virtual_cards = models.BooleanField(
        default=False,
        help_text="Whether the issuer provides virtual cards.",
    )

    supports_contactless = models.BooleanField(
        default=True,
        help_text="Whether the issuer provides contactless cards.",
    )

    supports_international_cards = models.BooleanField(
        default=True,
        help_text="Whether the issuer provides cards usable internationally.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive card issuer information.",
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Ordering position when displaying card issuers.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this issuer can be selected for new card methods.",
    )

    is_verified = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the issuer's directory information is verified.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_card_issuers"
        verbose_name = "Card Issuer"
        verbose_name_plural = "Card Issuers"
        ordering = ("display_order", "name", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("card_network", "country_code", "code"),
                name="fpmci_network_country_code_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    issuer_type__in=[
                        choice for choice, _label in IssuerType.choices
                    ]
                ),
                name="fpmci_valid_issuer_type",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="fpmci_display_order_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(country_code__regex=r"^[A-Z]{2}$"),
                name="fpmci_valid_country_code",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(supports_credit=True)
                    | models.Q(supports_debit=True)
                    | models.Q(supports_prepaid=True)
                ),
                name="fpmci_supports_card_product",
            ),
        ]
        indexes = [
            models.Index(
                fields=("card_network", "is_active"),
                name="fpmci_network_active_idx",
            ),
            models.Index(
                fields=("country_code", "is_active"),
                name="fpmci_country_active_idx",
            ),
            models.Index(
                fields=("issuer_type", "is_active"),
                name="fpmci_type_active_idx",
            ),
            models.Index(
                fields=("is_active", "is_verified", "display_order"),
                name="fpmci_active_verified_order_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "name",
            "display_name",
            "code",
            "description",
            "country_code",
            "country_name",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.country_code = self.country_code.upper()
        self.code = self.code.upper()

        if not self.name:
            errors["name"] = "Card issuer name is required."

        if not self.code:
            errors["code"] = "Card issuer code is required."

        if (
            len(self.country_code) != 2
            or not self.country_code.isalpha()
        ):
            errors["country_code"] = (
                "Enter a valid ISO 3166-1 alpha-2 country code."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Card issuer metadata must be a dictionary."
            )

        if not any(
            (
                self.supports_credit,
                self.supports_debit,
                self.supports_prepaid,
            )
        ):
            errors["supports_credit"] = (
                "At least one card product type must be supported."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        self.code = (self.code or "").strip().upper()
        self.country_code = (self.country_code or "").strip().upper()

        if self.display_name:
            self.display_name = self.display_name.strip()
        else:
            self.display_name = self.name

        if not self.slug:
            network_code = (
                self.card_network.code if self.card_network_id else ""
            )
            base_slug = slugify(
                f"{self.country_code}-{network_code}-{self.name}-{self.code}"
            )
            candidate = base_slug
            suffix = 1

            queryset = type(self).objects.all()
            if self.pk:
                queryset = queryset.exclude(pk=self.pk)

            while queryset.filter(slug=candidate).exists():
                suffix += 1
                candidate = f"{base_slug}-{suffix}"

            self.slug = candidate

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_available(self):
        """Return whether the issuer and its associated network are usable."""
        return (
            self.is_active
            and self.is_verified
            and self.card_network.is_available
        )

    @property
    def supports_card_products(self):
        """Return whether the issuer supports at least one card product."""
        return (
            self.supports_credit
            or self.supports_debit
            or self.supports_prepaid
        )

    def __str__(self):
        return f"{self.display_name or self.name} ({self.code})"