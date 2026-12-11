import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderRegion(models.Model):
    """
    Represents a geographic region in which a payment provider offers
    payment services.

    Region identifiers are provider-specific. A provider can have only one
    coverage record for each region code. Availability and supported payment
    operations can be controlled independently.
    """

    class CoverageStatus(models.TextChoices):
        ACTIVE = "ACTIVE", _("Active")
        INACTIVE = "INACTIVE", _("Inactive")
        PENDING = "PENDING", _("Pending")
        SUSPENDED = "SUSPENDED", _("Suspended")
        RESTRICTED = "RESTRICTED", _("Restricted")

    class RegionType(models.TextChoices):
        CONTINENT = "CONTINENT", _("Continent")
        SUBCONTINENT = "SUBCONTINENT", _("Subcontinent")
        ECONOMIC_ZONE = "ECONOMIC_ZONE", _("Economic zone")
        TRADE_BLOC = "TRADE_BLOC", _("Trade bloc")
        GEOGRAPHIC_ZONE = "GEOGRAPHIC_ZONE", _("Geographic zone")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="supported_regions",
        help_text=_("Payment provider offering services in this region."),
    )

    region_code = models.CharField(
        max_length=50,
        help_text=_(
            "Unique provider-specific identifier for the geographic region."
        ),
    )

    region_name = models.CharField(
        max_length=150,
        help_text=_("Official or commonly recognized region name."),
    )

    region_type = models.CharField(
        max_length=20,
        choices=RegionType.choices,
        default=RegionType.OTHER,
        help_text=_("Geographic or administrative classification of the region."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the region covered by the provider."),
    )

    status = models.CharField(
        max_length=20,
        choices=CoverageStatus.choices,
        default=CoverageStatus.PENDING,
        db_index=True,
        help_text=_("Current region coverage status for this provider."),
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
            "involving this region."
        ),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing supported regions."),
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
        help_text=_("Additional non-sensitive region coverage information."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Region")
        verbose_name_plural = _("Payment Provider Regions")
        ordering = (
            "provider__name",
            "display_order",
            "region_name",
        )
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="ppr_provider_active_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="ppr_provider_status_idx",
            ),
            models.Index(
                fields=["region_code", "is_active"],
                name="ppr_region_active_idx",
            ),
            models.Index(
                fields=["provider", "display_order"],
                name="ppr_provider_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "region_code"],
                name="ppr_provider_region_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(region_code=""),
                name="ppr_region_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(region_name=""),
                name="ppr_region_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True)
                    | models.Q(effective_from__isnull=True)
                    | models.Q(effective_until__gt=models.F("effective_from"))
                ),
                name="ppr_valid_effective_period",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.region_name} ({self.region_code})"

    def clean(self):
        super().clean()

        if self.region_code:
            self.region_code = self.region_code.strip().upper()

        if self.region_name:
            self.region_name = self.region_name.strip()

        if self.region_type not in self.RegionType.values:
            raise ValidationError(
                {
                    "region_type": _(
                        "Invalid payment provider region type."
                    )
                }
            )

        if not self.region_code:
            raise ValidationError(
                {"region_code": _("Region code cannot be empty.")}
            )

        if not self.region_name:
            raise ValidationError(
                {"region_name": _("Region name cannot be empty.")}
            )

        if self.status not in self.CoverageStatus.values:
            raise ValidationError(
                {
                    "status": _(
                        "Invalid payment provider region coverage status."
                    )
                }
            )

        if not isinstance(self.metadata, dict):
            raise ValidationError(
                {
                    "metadata": _(
                        "Region coverage metadata must be a JSON object."
                    )
                }
            )

        if self.effective_from and self.effective_until:
            if self.effective_until <= self.effective_from:
                raise ValidationError(
                    {
                        "effective_until": _(
                            "Coverage expiration must be later than its start date."
                        )
                    }
                )

        if self.is_active:
            if self.status != self.CoverageStatus.ACTIVE:
                raise ValidationError(
                    {
                        "status": _(
                            "Active region coverage must have an ACTIVE status."
                        )
                    }
                )

            now = timezone.now()

            if self.effective_until and self.effective_until <= now:
                raise ValidationError(
                    {
                        "is_active": _(
                            "Expired region coverage cannot be active."
                        )
                    }
                )

            if self.effective_from and self.effective_from > now:
                raise ValidationError(
                    {
                        "is_active": _(
                            "Region coverage cannot be active before its "
                            "effective start date."
                        )
                    }
                )

            if self.provider_id:
                if not self.provider.is_active:
                    raise ValidationError(
                        {
                            "is_active": _(
                                "Active region coverage cannot belong to an "
                                "inactive payment provider."
                            )
                        }
                    )

                if not self.provider.is_enabled:
                    raise ValidationError(
                        {
                            "is_active": _(
                                "Region coverage cannot be active for a provider "
                                "that has not been enabled for processing."
                            )
                        }
                    )

    def save(self, *args, **kwargs):
        if self.region_code:
            self.region_code = self.region_code.strip().upper()

        if self.region_name:
            self.region_name = self.region_name.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_currently_effective(self):
        """Return whether this coverage record is within its effective period."""
        now = timezone.now()

        if self.effective_from and self.effective_from > now:
            return False

        if self.effective_until and self.effective_until <= now:
            return False

        return True

    @property
    def is_available(self):
        """Return whether this region is currently available for payment use."""
        return (
            self.is_active
            and self.status == self.CoverageStatus.ACTIVE
            and self.is_currently_effective
        )