import uuid

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentMethodOwner(models.Model):
    """
    Associates a payment method with the user or organization that owns it.

    Ownership is represented through Django's content type framework so
    that existing identity and organization models can be referenced
    without duplicating their records or introducing dependencies on
    specific identity model implementations.

    A payment method may have multiple ownership records when ownership
    is shared, transferred, or otherwise governed by the application's
    ownership policies. Access permissions and authorization rules are
    managed separately.
    """

    class OwnershipType(models.TextChoices):
        PERSONAL = "PERSONAL", "Personal"
        ORGANIZATIONAL = "ORGANIZATIONAL", "Organizational"
        SHARED = "SHARED", "Shared"
        DELEGATED = "DELEGATED", "Delegated"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PENDING = "PENDING", "Pending"
        REVOKED = "REVOKED", "Revoked"
        TRANSFERRED = "TRANSFERRED", "Transferred"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="ownership_records",
    )

    owner_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name="payment_method_ownerships",
    )

    owner_object_id = models.CharField(
        max_length=255,
        db_index=True,
    )

    owner = GenericForeignKey(
        "owner_content_type",
        "owner_object_id",
    )

    ownership_type = models.CharField(
        max_length=20,
        choices=OwnershipType.choices,
        default=OwnershipType.PERSONAL,
        db_index=True,
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    is_primary = models.BooleanField(
        default=False,
        help_text=(
            "Indicates whether this is the primary owner of the payment "
            "method."
        ),
    )

    ownership_start = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this ownership relationship became effective.",
    )

    ownership_end = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this ownership relationship ceased to be effective.",
    )

    notes = models.TextField(
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata associated with this ownership record."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_owners"
        verbose_name = "Payment Method Owner"
        verbose_name_plural = "Payment Method Owners"
        ordering = ("-is_primary", "created_at")
        indexes = [
            models.Index(
                fields=["payment_method", "status"],
                name="pmowner_method_status_idx",
            ),
            models.Index(
                fields=["owner_content_type", "owner_object_id"],
                name="pmowner_owner_object_idx",
            ),
            models.Index(
                fields=["payment_method", "is_primary"],
                name="pmowner_method_primary_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "payment_method",
                    "owner_content_type",
                    "owner_object_id",
                ],
                name="pmowner_method_owner_unique",
            ),
            models.UniqueConstraint(
                fields=["payment_method"],
                condition=Q(is_primary=True, status="ACTIVE"),
                name="pmowner_one_active_primary",
            ),
            models.CheckConstraint(
                condition=(
                    Q(ownership_end__isnull=True)
                    | Q(ownership_start__isnull=True)
                    | Q(ownership_end__gte=models.F("ownership_start"))
                ),
                name="pmowner_valid_ownership_period",
            ),
        ]

    def clean(self):
        super().clean()

        if not self.owner_content_type_id:
            raise ValidationError(
                {"owner_content_type": "An owner content type is required."}
            )

        if not self.owner_object_id:
            raise ValidationError(
                {"owner_object_id": "An owner object ID is required."}
            )

        if self.ownership_start and self.ownership_end:
            if self.ownership_end < self.ownership_start:
                raise ValidationError(
                    {
                        "ownership_end": (
                            "Ownership end cannot be earlier than "
                            "ownership start."
                        )
                    }
                )

        if self.is_primary and self.status != self.Status.ACTIVE:
            raise ValidationError(
                {
                    "is_primary": (
                        "Only an active ownership record can be primary."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_current(self):
        """
        Indicates whether this ownership relationship is currently active.
        """
        return self.status == self.Status.ACTIVE

    def __str__(self):
        owner_label = str(self.owner) if self.owner is not None else (
            f"{self.owner_content_type_id}:{self.owner_object_id}"
        )
        return f"{owner_label} owns {self.payment_method_id}"