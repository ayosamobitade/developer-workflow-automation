import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentMethod(models.Model):
    """
    Represents a saved payment instrument available for use by an owner.

    PaymentMethod is the central record connecting a payment instrument
    to its classification, optional processing provider, and ownership
    records.

    Instrument-specific information belongs in the corresponding
    specialized models, such as card, bank account, mobile money, and
    alternative payment method details.

    Provider-specific tokens and external references belong in the
    payment method provider reference model. Raw card numbers, CVVs,
    PINs, passwords, bank credentials, and other authentication secrets
    must never be stored in this model.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        SUSPENDED = "SUSPENDED", "Suspended"
        EXPIRED = "EXPIRED", "Expired"
        REMOVED = "REMOVED", "Removed"

    class VerificationStatus(models.TextChoices):
        NOT_REQUIRED = "NOT_REQUIRED", "Not Required"
        PENDING = "PENDING", "Pending"
        VERIFIED = "VERIFIED", "Verified"
        FAILED = "FAILED", "Failed"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method_type = models.ForeignKey(
        "core_payment_method.PaymentMethodType",
        on_delete=models.PROTECT,
        related_name="payment_methods",
        help_text="Instrument type represented by this payment method.",
    )

    provider = models.ForeignKey(
        "core_payment_method.PaymentMethodProvider",
        on_delete=models.PROTECT,
        related_name="payment_methods",
        null=True,
        blank=True,
        help_text=(
            "Preferred provider associated with this payment method, "
            "when applicable."
        ),
    )

    display_name = models.CharField(
        max_length=150,
        blank=True,
        help_text=(
            "User-facing name for this payment method, such as "
            "'Personal Visa' or 'Business Bank Account'."
        ),
    )

    nickname = models.CharField(
        max_length=100,
        blank=True,
        help_text="Optional name assigned to this payment method by its owner.",
    )

    description = models.TextField(
        blank=True,
    )

    masked_identifier = models.CharField(
        max_length=100,
        blank=True,
        help_text=(
            "Non-sensitive masked identifier for display, such as "
            "the last four digits of a card or account number. "
            "Never store the complete underlying identifier here."
        ),
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    verification_status = models.CharField(
        max_length=15,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NOT_REQUIRED,
        db_index=True,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    is_verified = models.BooleanField(
        default=False,
        db_index=True,
    )

    is_reusable = models.BooleanField(
        default=True,
        help_text=(
            "Indicates whether this payment method may be reused for "
            "subsequent eligible payment operations."
        ),
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive application metadata. Do not store payment "
            "credentials, provider secrets, raw instrument numbers, "
            "CVVs, PINs, or authentication data."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_methods"
        verbose_name = "Payment Method"
        verbose_name_plural = "Payment Methods"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["payment_method_type", "status"],
                name="pm_type_status_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="pm_provider_status_idx",
            ),
            models.Index(
                fields=["is_active", "is_verified"],
                name="pm_active_verified_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="pm_status_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(is_verified=False)
                    | Q(verification_status="VERIFIED")
                ),
                name="pm_verified_status_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="ACTIVE", is_active=True)
                    | Q(status__in=[
                        "PENDING",
                        "INACTIVE",
                        "SUSPENDED",
                        "EXPIRED",
                        "REMOVED",
                    ])
                ),
                name="pm_active_status_consistent",
            ),
        ]

    def clean(self):
        super().clean()

        if self.provider_id and self.payment_method_type_id:
            if not self.provider.supported_payment_method_types.filter(
                pk=self.payment_method_type_id,
            ).exists():
                raise ValidationError(
                    {
                        "provider": (
                            "The selected provider does not support "
                            "this payment method type."
                        )
                    }
                )

        if self.is_verified:
            if self.verification_status != self.VerificationStatus.VERIFIED:
                raise ValidationError(
                    {
                        "verification_status": (
                            "A verified payment method must have "
                            "verification status VERIFIED."
                        )
                    }
                )

        if self.status == self.Status.ACTIVE and not self.is_active:
            raise ValidationError(
                {
                    "is_active": (
                        "An active payment method must have is_active=True."
                    )
                }
            )

        if self.status != self.Status.ACTIVE and self.is_active:
            raise ValidationError(
                {
                    "is_active": (
                        "Only a payment method with ACTIVE status can "
                        "have is_active=True."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def category(self):
        """
        Returns the category inherited from the payment method type.
        """
        if not self.payment_method_type_id:
            return None

        return self.payment_method_type.category

    @property
    def is_available(self):
        """
        Indicates whether the payment method is currently available
        for eligible payment operations.
        """
        return (
            self.is_active
            and self.status == self.Status.ACTIVE
            and (
                self.verification_status
                in (
                    self.VerificationStatus.NOT_REQUIRED,
                    self.VerificationStatus.VERIFIED,
                )
            )
        )

    @property
    def primary_owner(self):
        """
        Returns the active primary ownership record, if one exists.
        """
        return self.ownership_records.filter(
            is_primary=True,
            status="ACTIVE",
        ).first()

    def supports_reuse(self):
        """
        Indicates whether this payment method is eligible for reuse.
        """
        return self.is_available and self.is_reusable

    def __str__(self):
        label = self.display_name or self.nickname

        if not label:
            label = self.payment_method_type.display_name or (
                self.payment_method_type.name
            )

        return f"{label} ({self.pk})"