from __future__ import annotations

import hashlib
import json

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.finance.payment_links.models.core.payment_link import PaymentLink


class PaymentLinkVersion(models.Model):
    """
    Immutable snapshot of a payment link's configuration at a specific
    point in its lifecycle.

    Each version belongs to one payment link and is identified by a
    sequential version number within that payment link. The snapshot
    preserves the configuration independently of subsequent changes
    to the live PaymentLink record.
    """

    id = models.BigAutoField(
        primary_key=True,
    )

    payment_link = models.ForeignKey(
        PaymentLink,
        on_delete=models.CASCADE,
        related_name="versions",
        db_index=True,
        help_text="Payment link whose configuration is represented by this version.",
    )

    version_number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Sequential version number within the payment link.",
    )

    snapshot = models.JSONField(
        default=dict,
        help_text=(
            "Complete configuration snapshot captured when this version "
            "was created."
        ),
    )

    changed_fields = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Names of configuration fields changed to produce this version."
        ),
    )

    change_summary = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Short human-readable summary of the changes in this version.",
    )

    change_reason = models.TextField(
        blank=True,
        default="",
        help_text="Optional explanation for creating this version.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user or system actor that created this version.",
    )

    checksum = models.CharField(
        max_length=64,
        editable=False,
        db_index=True,
        help_text="SHA-256 checksum of the serialized configuration snapshot.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_link_versions"

        verbose_name = "Payment Link Version"
        verbose_name_plural = "Payment Link Versions"

        ordering = ["-version_number"]

        indexes = [
            models.Index(
                fields=["payment_link", "-version_number"],
                name="pl_version_link_num_idx",
            ),
            models.Index(
                fields=["payment_link", "-created_at"],
                name="pl_version_link_date_idx",
            ),
            models.Index(
                fields=["created_by_id", "-created_at"],
                name="pl_version_creator_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link", "version_number"],
                name="pl_version_link_number_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(version_number__gte=1),
                name="pl_version_number_positive",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.payment_link.name} "
            f"(Version {self.version_number})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.payment_link_id:
            errors["payment_link"] = (
                "A payment link is required for a version."
            )

        if self.version_number is None or self.version_number < 1:
            errors["version_number"] = (
                "Version number must be greater than zero."
            )

        if not isinstance(self.snapshot, dict):
            errors["snapshot"] = (
                "The version snapshot must be a JSON object."
            )

        if not isinstance(self.changed_fields, list):
            errors["changed_fields"] = (
                "Changed fields must be provided as a list."
            )
        elif any(
            not isinstance(field, str) or not field
            for field in self.changed_fields
        ):
            errors["changed_fields"] = (
                "Every changed field must be a non-empty string."
            )

        if errors:
            raise ValidationError(errors)

    def calculate_checksum(self) -> str:
        """
        Return the SHA-256 checksum of the normalized snapshot.

        Sorted keys and compact separators ensure equivalent JSON
        objects produce the same checksum regardless of key order
        or whitespace.
        """
        serialized_snapshot = json.dumps(
            self.snapshot,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        return hashlib.sha256(
            serialized_snapshot.encode("utf-8")
        ).hexdigest()

    def save(self, *args, **kwargs):
        """
        Calculate the snapshot checksum before persisting the version.

        Existing versions are immutable. A new version must be created
        to represent any subsequent configuration change.
        """
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Payment link versions are immutable. "
                "Create a new version instead of modifying an existing one."
            )

        self.checksum = self.calculate_checksum()

        super().save(*args, **kwargs)