from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentLinkDestination(models.Model):
    """
    Defines a destination associated with a payment link.

    A destination can point to an external URL or identify an internal
    application resource. Payment processing and checkout outcome
    redirects remain the responsibility of their respective components.
    """

    class DestinationType(models.TextChoices):
        WEBSITE = "website", "Website"
        PRODUCT = "product", "Product"
        COURSE = "course", "Course"
        EXAMINATION = "examination", "Examination"
        ENROLLMENT = "enrollment", "Enrollment"
        INVOICE = "invoice", "Invoice"
        DOCUMENT = "document", "Document"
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
        related_name="destinations",
        help_text="Payment link associated with this destination.",
    )

    name = models.CharField(
        max_length=255,
        help_text="Internal name used to identify this destination.",
    )

    destination_type = models.CharField(
        max_length=20,
        choices=DestinationType.choices,
        default=DestinationType.WEBSITE,
        db_index=True,
        help_text="Category of the destination.",
    )

    url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="External URL for this destination, when applicable.",
    )

    resource_type = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Application resource type for an internal destination.",
    )

    resource_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Identifier of the internal application resource.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Description of the destination.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    is_default = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this is the default destination for its payment link.",
    )

    open_in_new_tab = models.BooleanField(
        default=False,
        help_text="Whether an external destination should open in a new tab.",
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text="Ordering position among destinations for the payment link.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured destination-specific information.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_destinations"

        verbose_name = "Payment Link Destination"
        verbose_name_plural = "Payment Link Destinations"

        ordering = ["display_order", "created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="pld_link_status_idx",
            ),
            models.Index(
                fields=["payment_link", "display_order"],
                name="pld_link_order_idx",
            ),
            models.Index(
                fields=["destination_type", "status"],
                name="pld_type_status_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link"],
                condition=Q(is_default=True),
                name="pld_one_default_per_link",
            ),
            models.CheckConstraint(
                condition=Q(display_order__gte=0),
                name="pld_order_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.destination_type})"

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.destination_type == self.DestinationType.WEBSITE:
            if not self.url:
                errors["url"] = (
                    "A URL is required for website destinations."
                )

        elif self.destination_type in {
            self.DestinationType.PRODUCT,
            self.DestinationType.COURSE,
            self.DestinationType.EXAMINATION,
            self.DestinationType.ENROLLMENT,
            self.DestinationType.INVOICE,
            self.DestinationType.DOCUMENT,
        }:
            if not self.resource_id:
                errors["resource_id"] = (
                    "A resource identifier is required for this destination type."
                )

        elif self.destination_type == self.DestinationType.CUSTOM:
            has_external_target = bool(self.url)
            has_internal_target = bool(
                self.resource_type and self.resource_id
            )

            if not has_external_target and not has_internal_target:
                errors["url"] = (
                    "A custom destination must provide a URL or an internal resource."
                )

        if self.resource_type and not self.resource_id:
            errors["resource_id"] = (
                "A resource identifier is required when a resource type is provided."
            )

        if self.resource_id and not self.resource_type:
            errors["resource_type"] = (
                "A resource type is required when a resource identifier is provided."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Destination metadata must be a dictionary."
            )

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
        return bool(self.url)

    @property
    def has_valid_target(self) -> bool:
        if self.destination_type == self.DestinationType.WEBSITE:
            return bool(self.url)

        if self.destination_type == self.DestinationType.CUSTOM:
            return bool(
                self.url
                or (self.resource_type and self.resource_id)
            )

        return bool(self.resource_type and self.resource_id)

    def get_target(self) -> str | None:
        """
        Return the external URL or internal resource identifier.

        External URLs take precedence when both target types are configured.
        """
        if self.url:
            return self.url

        if self.resource_type and self.resource_id:
            return self.resource_id

        return None