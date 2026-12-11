import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify


class CardNetwork(models.Model):
    """
    Represents a card payment network or card scheme.

    Card networks define the payment schemes through which card transactions
    are processed. Their reusable directory records can be referenced by card
    issuers and card payment method details.
    """

    class NetworkType(models.TextChoices):
        INTERNATIONAL = "INTERNATIONAL", "International"
        REGIONAL = "REGIONAL", "Regional"
        DOMESTIC = "DOMESTIC", "Domestic"
        OTHER = "OTHER", "Other"

    class NetworkCode(models.TextChoices):
        VISA = "VISA", "Visa"
        MASTERCARD = "MASTERCARD", "Mastercard"
        AMEX = "AMEX", "American Express"
        DISCOVER = "DISCOVER", "Discover"
        UNIONPAY = "UNIONPAY", "UnionPay"
        JCB = "JCB", "JCB"
        DINERS_CLUB = "DINERS_CLUB", "Diners Club"
        VERVE = "VERVE", "Verve"
        RUPAY = "RUPAY", "RuPay"
        MIR = "MIR", "Mir"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
        help_text="Official name of the card payment network.",
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Optional customer-facing name of the card network.",
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
        blank=True,
        help_text="URL-friendly unique identifier for the card network.",
    )

    code = models.CharField(
        max_length=30,
        choices=NetworkCode.choices,
        unique=True,
        help_text="Canonical code identifying the card network.",
    )

    network_type = models.CharField(
        max_length=20,
        choices=NetworkType.choices,
        default=NetworkType.INTERNATIONAL,
        db_index=True,
        help_text="Geographic or operational classification of the network.",
    )

    description = models.TextField(
        blank=True,
        help_text="Optional description of the card payment network.",
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        db_index=True,
        help_text="ISO 3166-1 alpha-2 country code for a domestic network.",
    )

    country_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Country associated with a domestic card network.",
    )

    logo_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional URL for the card network's logo.",
    )

    website_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Official website of the card network.",
    )

    supports_credit = models.BooleanField(
        default=True,
        help_text="Whether the network supports credit cards.",
    )

    supports_debit = models.BooleanField(
        default=True,
        help_text="Whether the network supports debit cards.",
    )

    supports_prepaid = models.BooleanField(
        default=True,
        help_text="Whether the network supports prepaid cards.",
    )

    supports_virtual_cards = models.BooleanField(
        default=True,
        help_text="Whether the network supports virtual cards.",
    )

    supports_contactless = models.BooleanField(
        default=True,
        help_text="Whether the network supports contactless card payments.",
    )

    supports_international_transactions = models.BooleanField(
        default=True,
        help_text="Whether the network supports cross-border transactions.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive card network information.",
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Ordering position when displaying card networks.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this network can be selected for new card methods.",
    )

    is_verified = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the network's directory information is verified.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_card_networks"
        verbose_name = "Card Network"
        verbose_name_plural = "Card Networks"
        ordering = ("display_order", "name", "id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    network_type__in=[
                        choice for choice, _label in NetworkType.choices
                    ]
                ),
                name="fpmcn_valid_network_type",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="fpmcn_display_order_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(country_code="")
                    | (
                        models.Q(country_code__regex=r"^[A-Z]{2}$")
                    )
                ),
                name="fpmcn_valid_country_code",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(supports_credit=True)
                    | models.Q(supports_debit=True)
                    | models.Q(supports_prepaid=True)
                ),
                name="fpmcn_supports_card_product",
            ),
        ]
        indexes = [
            models.Index(
                fields=["network_type", "is_active"],
                name="fpmcn_type_active_idx",
            ),
            models.Index(
                fields=["is_active", "is_verified", "display_order"],
                name="fpmcn_active_verified_order_idx",
            ),
            models.Index(
                fields=["country_code", "is_active"],
                name="fpmcn_country_active_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "name",
            "display_name",
            "description",
            "country_code",
            "country_name",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.country_code = self.country_code.upper()

        if not self.name:
            errors["name"] = "Card network name is required."

        if self.network_type == self.NetworkType.DOMESTIC:
            if not self.country_code:
                errors["country_code"] = (
                    "A country code is required for domestic networks."
                )
            elif (
                len(self.country_code) != 2
                or not self.country_code.isalpha()
            ):
                errors["country_code"] = (
                    "Enter a valid ISO 3166-1 alpha-2 country code."
                )
        elif self.country_code and (
            len(self.country_code) != 2
            or not self.country_code.isalpha()
        ):
            errors["country_code"] = (
                "Enter a valid ISO 3166-1 alpha-2 country code."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Card network metadata must be a dictionary."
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
            base_slug = slugify(f"{self.name}-{self.code}")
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
        """Return whether the network can be selected for new card methods."""
        return self.is_active and self.is_verified

    @property
    def supports_card_products(self):
        """Return whether the network supports at least one card product."""
        return (
            self.supports_credit
            or self.supports_debit
            or self.supports_prepaid
        )

    def __str__(self):
        return f"{self.display_name or self.name} ({self.code})"