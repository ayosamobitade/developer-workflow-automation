import uuid

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentMethodDefault(models.Model):
    """
    Stores the default payment method selected by a user or organization.

    The generic owner reference identifies the user or organization for
    whom the default is configured. The associated ownership record
    establishes that the selected payment method belongs to that owner.

    A single active default is permitted for each owner. Inactive records
    are retained so that default selections can be changed without losing
    the previous configuration.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    owner_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name="payment_method_defaults",
    )

    owner_object_id = models.CharField(
        max_length=255,
        db_index=True,
    )

    owner = GenericForeignKey(
        "owner_content_type",
        "owner_object_id",
    )

    payment_method_owner = models.ForeignKey(
        "ownership_and_access.PaymentMethodOwner",
        on_delete=models.PROTECT,
        related_name="default_selections",
        help_text=(
            "Ownership record establishing the owner's relationship "
            "with the selected payment method."
        ),
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.PROTECT,
        related_name="default_selections",
        help_text="Payment method selected as the owner's default.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "Indicates whether this is the currently configured default "
            "payment method for the owner."
        ),
    )

    notes = models.TextField(
        blank=True,
        help_text="Optional internal notes about this default selection.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive metadata associated with the default "
            "payment method selection."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_defaults"
        verbose_name = "Payment Method Default"
        verbose_name_plural = "Payment Method Defaults"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["owner_content_type", "owner_object_id"],
                name="pmdefault_owner_object_idx",
            ),
            models.Index(
                fields=["payment_method", "is_active"],
                name="pmdefault_method_active_idx",
            ),
            models.Index(
                fields=["is_active", "created_at"],
                name="pmdefault_active_created_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "owner_content_type",
                    "owner_object_id",
                ],
                condition=Q(is_active=True),
                name="pmdefault_one_active_per_owner",
            ),
            models.CheckConstraint(
                condition=~Q(owner_object_id=""),
                name="pmdefault_owner_object_required",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.owner_content_type_id:
            errors["owner_content_type"] = (
                "An owner content type is required."
            )

        if not self.owner_object_id:
            errors["owner_object_id"] = (
                "An owner object ID is required."
            )

        if (
            self.payment_method_owner_id
            and self.payment_method_id
        ):
            ownership = self.payment_method_owner

            if ownership.payment_method_id != self.payment_method_id:
                errors["payment_method"] = (
                    "The selected payment method must match the "
                    "payment method in the ownership record."
                )

            if (
                self.owner_content_type_id
                and self.owner_object_id
                and (
                    ownership.owner_content_type_id
                    != self.owner_content_type_id
                    or ownership.owner_object_id
                    != self.owner_object_id
                )
            ):
                errors["payment_method_owner"] = (
                    "The ownership record must belong to the "
                    "same owner as this default selection."
                )

            if ownership.status != ownership.Status.ACTIVE:
                errors["payment_method_owner"] = (
                    "Only an active ownership record can be used "
                    "for a default payment method."
                )

            if self.is_active and not ownership.is_current:
                errors["is_active"] = (
                    "An active default requires a current ownership "
                    "relationship."
                )

        if self.payment_method_id and self.is_active:
            if not self.payment_method.is_available:
                errors["payment_method"] = (
                    "An active default must reference an available "
                    "payment method."
                )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Default payment method metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_available(self):
        """
        Indicates whether this default can currently be used for payments.

        Availability is evaluated against both the default configuration
        and the current state of its payment method and ownership record.
        """
        if not self.is_active:
            return False

        if not self.payment_method_id or not self.payment_method_owner_id:
            return False

        return (
            self.payment_method.is_available
            and self.payment_method_owner.is_current
            and self.payment_method_owner.payment_method_id
            == self.payment_method_id
        )

    def deactivate(self):
        """
        Deactivate this default selection while retaining its record.
        """
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])

    def __str__(self):
        owner_label = (
            str(self.owner)
            if self.owner is not None
            else (
                f"{self.owner_content_type_id}:"
                f"{self.owner_object_id}"
            )
        )

        return (
            f"Default payment method for {owner_label}: "
            f"{self.payment_method_id}"
        )