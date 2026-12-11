from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentLinkReference(models.Model):
    """
    Stores resource and external references associated with a payment link.

    A reference provides a stable identifier for associating a payment link
    with an application resource, customer record, or external system.
    """

    class ReferenceType(models.TextChoices):
        GENERAL = "general", "General"
        PRODUCT = "product", "Product"
        COURSE = "course", "Course"
        EXAMINATION = "examination", "Examination"
        ENROLLMENT = "enrollment", "Enrollment"
        INVOICE = "invoice", "Invoice"
        DOCUMENT = "document", "Document"
        CUSTOMER = "customer", "Customer"
        EXTERNAL = "external", "External"
        CUSTOM = "custom", "Custom"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="references",
        help_text="Payment link associated with this reference.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Internal name used to identify this reference.",
    )

    reference_type = models.CharField(
        max_length=20,
        choices=ReferenceType.choices,
        default=ReferenceType.GENERAL,
        db_index=True,
        help_text="Category of the referenced resource.",
    )

    reference_code = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Unique reference code within the associated payment link.",
    )

    resource_type = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Application resource type for an internal resource reference.",
    )

    resource_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Identifier of the referenced application resource.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Reference identifier supplied by an external system.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Description of the reference.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this is the primary reference for its payment link.",
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Ordering position among references for the payment link.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured reference-specific information.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_references"

        verbose_name = "Payment Link Reference"
        verbose_name_plural = "Payment Link References"

        ordering = ["display_order", "created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="plr_link_status_idx",
            ),
            models.Index(
                fields=["payment_link", "display_order"],
                name="plr_link_order_idx",
            ),
            models.Index(
                fields=["reference_type", "status"],
                name="plr_type_status_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link"],
                condition=Q(is_primary=True),
                name="plr_one_primary_per_link",
            ),
            models.UniqueConstraint(
                fields=["payment_link", "reference_code"],
                name="plr_link_ref_code_uniq",
            ),
            models.CheckConstraint(
                condition=Q(display_order__gte=0),
                name="plr_order_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.reference_code})"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.reference_code:
            errors["reference_code"] = "A reference code is required."

        if self.resource_type and not self.resource_id:
            errors["resource_id"] = (
                "A resource identifier is required when a resource type is provided."
            )

        if self.resource_id and not self.resource_type:
            errors["resource_type"] = (
                "A resource type is required when a resource identifier is provided."
            )

        if self.reference_type == self.ReferenceType.EXTERNAL:
            if not self.external_reference:
                errors["external_reference"] = (
                    "An external reference is required for external references."
                )

        resource_reference_types = {
            self.ReferenceType.PRODUCT,
            self.ReferenceType.COURSE,
            self.ReferenceType.EXAMINATION,
            self.ReferenceType.ENROLLMENT,
            self.ReferenceType.INVOICE,
            self.ReferenceType.DOCUMENT,
        }

        if self.reference_type in resource_reference_types:
            if not self.resource_id:
                errors["resource_id"] = (
                    "A resource identifier is required for this reference type."
                )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Reference metadata must be a dictionary."

        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def is_internal(self) -> bool:
        return bool(self.resource_type and self.resource_id)

    @property
    def is_external(self) -> bool:
        return bool(self.external_reference)

    @property
    def has_valid_target(self) -> bool:
        if self.reference_type == self.ReferenceType.EXTERNAL:
            return self.is_external

        if self.reference_type in {
            self.ReferenceType.PRODUCT,
            self.ReferenceType.COURSE,
            self.ReferenceType.EXAMINATION,
            self.ReferenceType.ENROLLMENT,
            self.ReferenceType.INVOICE,
            self.ReferenceType.DOCUMENT,
        }:
            return self.is_internal

        return bool(
            self.reference_code
            or self.external_reference
            or self.is_internal
        )

    def get_target(self) -> str | None:
        """
        Return the identifier for the referenced target.

        Internal resource identifiers take precedence over external
        references. The reference code is used as a fallback.
        """
        if self.is_internal:
            return self.resource_id

        if self.external_reference:
            return self.external_reference

        if self.reference_code:
            return self.reference_code

        return None