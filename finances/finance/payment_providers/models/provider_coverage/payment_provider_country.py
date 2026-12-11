Pythonimport uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderCountry(models.Model):
    """
    Represents a country in which a payment provider offers payment services.

    Country identifiers use ISO 3166-1 standards. A provider can have only
    one country coverage record for each country code. Availability and
    supported operations can be controlled independently for collections,
    payouts, and refunds.
    """

    class CoverageStatus(models.TextChoices):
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
        related_name="supported_countries",
        help_text=_("Payment provider offering services in this country."),
    )

    country_code = models.CharField(
        max_length=2,
        help_text=_(
            "ISO 3166-1 alpha-2 country code, for example NG or US."
        ),
    )

    country_name = models.CharField(
        max_length=150,
        help_text=_("Official or commonly recognized country name."),
    )

    alpha3_code = models.CharField(
        max_length=3,
        blank=True,
        help_text=_("Optional ISO 3166-1 alpha-3 country code."),
    )

    numeric_code = models.CharField(
        max_length=3,
        blank=True,
        help_text=_("Optional ISO 3166-1 numeric country code."),
    )

    status = models.CharField(
        max_length=20,
        choices=CoverageStatus.choices,
        default=CoverageStatus.PENDING,
        db_index=True,
        help_text=_("Current country coverage status for this provider."),
    )

    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether payment services are currently available."),
    )

    supports_collections = models.BooleanField(
        default=True,
        help_text=_("Whether the provider supports collecting payments."),
    )

    supports_payouts = models.BooleanField(
        default=False,
        help_text=_("Whether the provider supports payouts."),
    )

    supports_refunds = models.BooleanField(
        default=True,
        help_text=_("Whether the provider supports payment refunds."),
    )

    supports_cross_border = models.BooleanField(
        default=False,
        help_text=_(
            "Whether the provider supports cross-border transactions "
            "involving this country."
        ),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing supported countries."),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time from which this coverage becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Optional date and time when this coverage expires."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive country coverage information."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Country")
        verbose_name_plural = _("Payment Provider Countries")
        ordering = (
            "provider__name",
            "display_order",
            "country_name",
        )
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="ppc_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="ppc_provider_status_idx",
            ),
            models.Index(
                fields=["country_code", "is_active"],
                name="ppc_country_active_idx",
            ),
            models.Index(
                fields=["provider", "display_order"],
                name="ppc_provider_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "country_code"],
                name="ppc_provider_country_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(country_code=""),
                name="ppc_country_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(country_name=""),
                name="ppc_country_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_from__isnull=True)
                    | models.Q(effective_until__gt=models.F("effective_from"))
                ),
                name="ppc_valid_effective_period",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.country_name} ({self.country_code})"

    def clean(self):
        super().clean()

        if self.country_code:
            self.country_code = self.country_code.strip().upper()

        if self.country_name:
            self.country_name = self.country_name.strip()

        if self.alpha3_code:
            self.alpha3_code = self.alpha3_code.strip().upper()

        if self.numeric_code:
            self.numeric_code = self.numeric_code.strip()

        if self.country_code and (
            len(self.country_code) != 2
            or not self.country_code.isalpha()
        ):
            raise ValidationError({
                "country_code": _(
                    "Country code must be a valid two-letter ISO-style code."
                )
            })

        if self.alpha3_code and (
            len(self.alpha3_code) != 3
            or not self.alpha3_code.isalpha()
        ):
            raise ValidationError({
                "alpha3_code": _(
                    "Alpha-3 country code must contain exactly three letters."
                )
            })

        if self.numeric_code and (
            len(self.numeric_code) != 3
            or not self.numeric_code.isdigit()
        ):
            raise ValidationError({
                "numeric_code": _(
                    "Numeric country code must contain exactly three digits."
                )
            })

        if not self.country_name:
            raise ValidationError({
                "country_name": _("Country name cannot be empty.")
            })

        if self.status not in self.CoverageStatus.values:
            raise ValidationError({
                "status": _("Invalid payment provider country coverage status.")
            })

        if not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Country coverage metadata must be a JSON object.")
            })

        if self.effective_from and self.effective_until:
            if self.effective_until <= self.effective_from:
                raise ValidationError({
                    "effective_until": _(
                        "Coverage expiration must be later than its start date."
                    )
                })

        if self.is_active:
            if self.status != self.CoverageStatus.ACTIVE:
                raise ValidationError({
                    "status": _(
                        "Active country coverage must have an ACTIVE status."
                    )
                })

            if self.effective_until and self.effective_until <= timezone.now():
                raise ValidationError({
                    "is_active": _(
                        "Expired country coverage cannot be active."
                    )
                })

            if self.effective_from and self.effective_from > timezone.now():
                raise ValidationError({
                    "is_active": _(
                        "Country coverage cannot be active before its "
                        "effective start date."
                    )
                })

            if self.provider_id:
                if not self.provider.is_active:
                    raise ValidationError({
                        "is_active": _(
                            "Active country coverage cannot belong to an "
                            "inactive payment provider."
                        )
                    })

                if not self.provider.is_enabled:
                    raise ValidationError({
                        "is_active": _(
                            "Country coverage cannot be active for a provider "
                            "that has not been enabled for processing."
                        )
                    })

    def save(self, *args, **kwargs):
        if self.country_code:
            self.country_code = self.country_code.strip().upper()

        if self.country_name:
            self.country_name = self.country_name.strip()

        if self.alpha3_code:
            self.alpha3_code = self.alpha3_code.strip().upper()

        if self.numeric_code:
            self.numeric_code = self.numeric_code.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_currently_effective(self):
        """
        Return whether this coverage record is within its effective period.
        """
        now = timezone.now()

        if self.effective_from and self.effective_from > now:
            return False

        if self.effective_until and self.effective_until <= now:
            return False

        return True

    @property
    def is_available(self):
        """
        Return whether this country is currently available for payment use.
        """
        return (
            self.is_active
            and self.status == self.CoverageStatus.ACTIVE
            and self.is_currently_effective
        )