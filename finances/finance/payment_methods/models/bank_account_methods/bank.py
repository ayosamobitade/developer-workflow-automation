import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify


class Bank(models.Model):
    """
    Represents a financial institution that can be associated with a bank
    account payment method.

    Bank records provide a reusable directory of financial institutions
    across supported countries. Institution identifiers are stored separately
    from account details so that bank information can be safely reused.
    """

    class BankType(models.TextChoices):
        COMMERCIAL = "COMMERCIAL", "Commercial Bank"
        MICROFINANCE = "MICROFINANCE", "Microfinance Bank"
        DIGITAL = "DIGITAL", "Digital Bank"
        INVESTMENT = "INVESTMENT", "Investment Bank"
        COOPERATIVE = "COOPERATIVE", "Cooperative Bank"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
        help_text="Official name of the financial institution.",
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        help_text="Optional customer-facing name of the institution.",
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
        blank=True,
        help_text="URL-friendly unique identifier for the bank.",
    )

    code = models.CharField(
        max_length=50,
        help_text="Institution code assigned by the relevant banking authority or payment network.",
    )

    country_code = models.CharField(
        max_length=2,
        db_index=True,
        help_text="ISO 3166-1 alpha-2 country code.",
    )

    country_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Country in which the institution is registered or operates.",
    )

    bank_type = models.CharField(
        max_length=20,
        choices=BankType.choices,
        default=BankType.COMMERCIAL,
        db_index=True,
    )

    swift_code = models.CharField(
        max_length=11,
        blank=True,
        db_index=True,
        help_text="Optional SWIFT/BIC identifier.",
    )

    routing_number = models.CharField(
        max_length=50,
        blank=True,
        help_text="Optional domestic routing or clearing identifier.",
    )

    supports_local_transfers = models.BooleanField(
        default=True,
        help_text="Whether the institution supports domestic bank transfers.",
    )

    supports_international_transfers = models.BooleanField(
        default=False,
        help_text="Whether the institution supports international bank transfers.",
    )

    logo_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Optional URL for the institution's logo.",
    )

    website_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Official website of the institution.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive institution information.",
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Ordering position when displaying available banks.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this institution can be selected for new bank account methods.",
    )

    is_verified = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the institution's directory information has been verified.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_banks"
        verbose_name = "Bank"
        verbose_name_plural = "Banks"
        ordering = ("display_order", "name", "id")
        constraints = [
            models.UniqueConstraint(
                fields=["country_code", "code"],
                name="fpmb_unique_country_bank_code",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    bank_type__in=[
                        choice for choice, _label in BankType.choices
                    ]
                ),
                name="fpmb_valid_bank_type",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="fpmb_display_order_nonnegative",
            ),
        ]
        indexes = [
            models.Index(
                fields=["country_code", "is_active"],
                name="fpmb_country_active_idx",
            ),
            models.Index(
                fields=["country_code", "bank_type"],
                name="fpmb_country_type_idx",
            ),
            models.Index(
                fields=["is_active", "is_verified", "display_order"],
                name="fpmb_active_verified_order_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "name",
            "display_name",
            "code",
            "country_code",
            "country_name",
            "swift_code",
            "routing_number",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        self.country_code = self.country_code.upper()
        self.swift_code = self.swift_code.upper()

        if len(self.country_code) != 2 or not self.country_code.isalpha():
            errors["country_code"] = (
                "Enter a valid ISO 3166-1 alpha-2 country code."
            )

        if not self.name:
            errors["name"] = "Bank name is required."

        if not self.code:
            errors["code"] = "Bank code is required."

        if self.swift_code and (
            len(self.swift_code) not in {8, 11}
            or not self.swift_code[:4].isalpha()
            or not self.swift_code[4:6].isalpha()
            or not self.swift_code[6:8].isalnum()
            or (
                len(self.swift_code) == 11
                and not self.swift_code[8:11].isalnum()
            )
        ):
            errors["swift_code"] = (
                "Enter a valid 8-character or 11-character SWIFT/BIC code."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Bank metadata must be a dictionary."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        self.code = (self.code or "").strip()
        self.country_code = (self.country_code or "").strip().upper()

        if self.display_name:
            self.display_name = self.display_name.strip()
        else:
            self.display_name = self.name

        if not self.slug:
            base_slug = slugify(
                f"{self.country_code}-{self.name}-{self.code}"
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
        """Return whether the bank can be selected for new payment methods."""
        return self.is_active and self.is_verified

    @property
    def supports_transfers(self):
        """Return whether the bank supports at least one transfer type."""
        return (
            self.supports_local_transfers
            or self.supports_international_transfers
        )

    def __str__(self):
        return f"{self.display_name or self.name} ({self.country_code})"