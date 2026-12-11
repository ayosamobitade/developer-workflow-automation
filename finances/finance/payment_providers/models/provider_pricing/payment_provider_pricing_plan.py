import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderPricingPlan(models.Model):
    """
    Groups provider fees into a named pricing plan.

    A pricing plan belongs to one payment provider and can include multiple
    provider fees. Every fee assigned to a plan must belong to the same
    provider as the plan.

    The plan represents the provider's pricing arrangement; it does not
    define customer-facing platform fees or accounting transactions.
    """

    class PlanType(models.TextChoices):
        STANDARD = "STANDARD", _("Standard")
        CUSTOM = "CUSTOM", _("Custom")
        ENTERPRISE = "ENTERPRISE", _("Enterprise")
        VOLUME_BASED = "VOLUME_BASED", _("Volume Based")
        NEGOTIATED = "NEGOTIATED", _("Negotiated")
        PROMOTIONAL = "PROMOTIONAL", _("Promotional")
        OTHER = "OTHER", _("Other")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        ACTIVE = "ACTIVE", _("Active")
        INACTIVE = "INACTIVE", _("Inactive")
        ARCHIVED = "ARCHIVED", _("Archived")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="pricing_plans",
        help_text=_("Payment provider that owns this pricing plan."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying the pricing plan."),
    )

    code = models.SlugField(
        max_length=100,
        help_text=_(
            "Provider-specific unique identifier for the pricing plan."
        ),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional description of the pricing arrangement."),
    )

    plan_type = models.CharField(
        max_length=20,
        choices=PlanType.choices,
        default=PlanType.STANDARD,
        db_index=True,
        help_text=_("Category of the provider pricing plan."),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        help_text=_("Current lifecycle status of the pricing plan."),
    )

    fees = models.ManyToManyField(
        "payment_providers.PaymentProviderFee",
        related_name="pricing_plans",
        blank=True,
        help_text=_(
            "Provider fees included in this pricing plan. All assigned fees "
            "must belong to the same provider as the plan."
        ),
    )

    is_default = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether this is the provider's default pricing plan."
        ),
    )

    priority = models.PositiveSmallIntegerField(
        default=100,
        db_index=True,
        help_text=_(
            "Relative selection priority when multiple pricing plans qualify. "
            "Lower values indicate higher priority."
        ),
    )

    effective_from = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time from which this pricing plan becomes effective."),
    )

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time after which this pricing plan expires."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive provider pricing plan configuration."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Pricing Plan")
        verbose_name_plural = _("Payment Provider Pricing Plans")
        ordering = (
            "provider",
            "priority",
            "name",
        )
        indexes = [
            models.Index(
                fields=["provider", "status"],
                name="pppp_provider_status_idx",
            ),
            models.Index(
                fields=["provider", "plan_type"],
                name="pppp_provider_type_idx",
            ),
            models.Index(
                fields=["provider", "is_default"],
                name="pppp_provider_default_idx",
            ),
            models.Index(
                fields=["status", "effective_from", "effective_until"],
                name="pppp_status_effective_idx",
            ),
            models.Index(
                fields=["provider", "priority"],
                name="pppp_provider_priority_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "name"],
                name="pppp_provider_name_unique",
            ),
            models.UniqueConstraint(
                fields=["provider", "code"],
                name="pppp_provider_code_unique",
            ),
            models.UniqueConstraint(
                fields=["provider"],
                condition=Q(is_default=True, status="ACTIVE"),
                name="pppp_one_active_default_per_provider",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_from__isnull=True)
                    | Q(effective_until__isnull=True)
                    | Q(effective_until__gte=F("effective_from"))
                ),
                name="pppp_effective_dates_valid",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.name}"

    @property
    def is_currently_effective(self):
        """
        Return whether the plan is active and within its effective period.

        A missing start or end date represents an open-ended boundary.
        """
        if self.status != self.Status.ACTIVE:
            return False

        now = timezone.now()

        if self.effective_from and now < self.effective_from:
            return False

        if self.effective_until and now > self.effective_until:
            return False

        return True

    def clean(self):
        super().clean()

        errors = {}

        if self.plan_type and self.plan_type not in self.PlanType.values:
            errors["plan_type"] = _("Invalid payment provider pricing plan type.")

        if self.status and self.status not in self.Status.values:
            errors["status"] = _("Invalid payment provider pricing plan status.")

        if self.name is not None:
            self.name = self.name.strip()

            if not self.name:
                errors["name"] = _("Pricing plan name cannot be empty.")

        if self.code is not None:
            self.code = self.code.strip().lower()

            if not self.code:
                errors["code"] = _("Pricing plan code cannot be empty.")

        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until < self.effective_from
        ):
            errors["effective_until"] = _(
                "Effective end date cannot be earlier than effective start date."
            )

        if self.is_default and self.status != self.Status.ACTIVE:
            errors["is_default"] = _(
                "Only an active pricing plan can be the provider's default plan."
            )

        if self.status == self.Status.ACTIVE:
            now = timezone.now()

            if self.effective_until is not None and self.effective_until < now:
                errors["status"] = _(
                    "An expired pricing plan cannot be activated."
                )

        if self.metadata is None:
            self.metadata = {}
        elif not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Payment provider pricing plan metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def clean_fees(self):
        """
        Validate the provider ownership of fees assigned to this plan.

        This method must be called after the pricing plan has been saved
        because its many-to-many relationship is not available beforehand.
        """
        if not self.pk:
            raise ValidationError(
                _("Save the pricing plan before validating its assigned fees.")
            )

        if not self.provider_id:
            raise ValidationError(
                {"provider": _("A provider is required to validate assigned fees.")}
            )

        invalid_fee_ids = self.fees.exclude(
            provider_id=self.provider_id
        ).values_list("pk", flat=True)

        invalid_fee_ids = list(invalid_fee_ids)

        if invalid_fee_ids:
            raise ValidationError(
                {
                    "fees": _(
                        "Every fee assigned to a pricing plan must belong "
                        "to the same payment provider as the plan. "
                        "Invalid fee IDs: %(fee_ids)s"
                    )
                    % {"fee_ids": ", ".join(str(fee_id) for fee_id in invalid_fee_ids)}
                }
            )

    def add_fee(self, fee):
        """
        Add a provider fee after validating provider ownership.
        """
        if not self.pk:
            raise ValidationError(
                _("Save the pricing plan before assigning fees.")
            )

        if fee.provider_id != self.provider_id:
            raise ValidationError(
                {
                    "fees": _(
                        "A fee can only be assigned to a pricing plan "
                        "belonging to the same payment provider."
                    )
                }
            )

        self.fees.add(fee)

    def remove_fee(self, fee):
        """
        Remove a fee from this pricing plan.
        """
        if not self.pk:
            raise ValidationError(
                _("Save the pricing plan before modifying its fees.")
            )

        self.fees.remove(fee)