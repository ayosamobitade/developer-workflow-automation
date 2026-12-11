from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkOwner(models.Model):
    """
    Represents a user assigned ownership of a payment link.

    Ownership is maintained independently from the user who originally
    created the payment link. A payment link may have multiple active
    owners, but only one active primary owner.

    User references are stored as UUIDs to remain compatible with the
    platform's identity architecture without coupling this model to
    a specific user model implementation.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="owners",
        help_text="Payment link associated with this ownership assignment.",
    )

    owner_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the user assigned ownership of this payment link.",
    )

    assigned_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who created this ownership assignment.",
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this user is the primary owner of the payment link.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this ownership assignment is currently active.",
    )

    assigned_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time when ownership was assigned.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when ownership was revoked.",
    )

    notes = models.TextField(
        blank=True,
        default="",
        help_text="Optional internal notes about this ownership assignment.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured information about the ownership assignment.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_owners"

        verbose_name = "Payment Link Owner"
        verbose_name_plural = "Payment Link Owners"

        ordering = [
            "-is_primary",
            "assigned_at",
            "pk",
        ]

        indexes = [
            models.Index(
                fields=["payment_link", "is_active"],
                name="plo_link_active_idx",
            ),
            models.Index(
                fields=["payment_link", "is_primary"],
                name="plo_link_primary_idx",
            ),
            models.Index(
                fields=["owner_id", "is_active"],
                name="plo_owner_active_idx",
            ),
            models.Index(
                fields=["assigned_by_id", "assigned_at"],
                name="plo_assigner_date_idx",
            ),
            models.Index(
                fields=["is_active", "assigned_at"],
                name="plo_active_date_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_link", "owner_id"],
                condition=Q(is_active=True),
                name="plo_unique_active_owner",
            ),
            models.UniqueConstraint(
                fields=["payment_link"],
                condition=Q(is_active=True, is_primary=True),
                name="plo_unique_primary_owner",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_primary=False)
                    | Q(is_active=True)
                ),
                name="plo_primary_must_be_active",
            ),
            models.CheckConstraint(
                condition=(
                    Q(revoked_at__isnull=True)
                    | Q(is_active=False)
                ),
                name="plo_revoked_owner_inactive",
            ),
        ]

    def __str__(self) -> str:
        ownership_type = "Primary owner" if self.is_primary else "Owner"
        status = "Active" if self.is_active else "Inactive"

        return (
            f"{ownership_type} {self.owner_id} "
            f"for payment link {self.payment_link_id} ({status})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.is_primary and not self.is_active:
            errors["is_primary"] = (
                "An inactive ownership assignment cannot be a primary owner."
            )

        if self.revoked_at is not None and self.is_active:
            errors["is_active"] = (
                "A revoked ownership assignment cannot remain active."
            )

        if (
            self.revoked_at is not None
            and self.assigned_at is not None
            and self.revoked_at < self.assigned_at
        ):
            errors["revoked_at"] = (
                "Ownership cannot be revoked before it was assigned."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Ownership metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    def revoke(self, revoked_at=None, save: bool = True) -> None:
        """
        Revoke this ownership assignment.

        Revocation is idempotent: an already inactive assignment is not
        assigned a new revocation timestamp.
        """
        if not self.is_active:
            return

        revoked_at = revoked_at or timezone.now()

        if self.assigned_at and revoked_at < self.assigned_at:
            raise ValidationError(
                {
                    "revoked_at": (
                        "Ownership cannot be revoked before it was assigned."
                    )
                }
            )

        self.is_active = False
        self.is_primary = False
        self.revoked_at = revoked_at

        if save:
            self.save(
                update_fields=[
                    "is_active",
                    "is_primary",
                    "revoked_at",
                    "updated_at",
                ]
            )

    def activate(self, save: bool = True) -> None:
        """
        Reactivate this ownership assignment.

        The database uniqueness constraints prevent duplicate active
        ownership assignments for the same payment link and user.
        """
        if self.is_active:
            return

        self.is_active = True
        self.revoked_at = None

        if save:
            self.save(
                update_fields=[
                    "is_active",
                    "revoked_at",
                    "updated_at",
                ]
            )

    def set_primary(self, save: bool = True) -> None:
        """
        Mark this assignment as the primary owner.

        The assignment must be active. The database constraint ensures
        that a payment link cannot have multiple active primary owners.
        """
        if not self.is_active:
            raise ValidationError(
                {
                    "is_active": (
                        "Only an active ownership assignment can be primary."
                    )
                }
            )

        if self.is_primary:
            return

        self.is_primary = True

        if save:
            self.save(
                update_fields=[
                    "is_primary",
                    "updated_at",
                ]
            )

    @property
    def is_revoked(self) -> bool:
        return not self.is_active

    @property
    def duration(self):
        """
        Return the duration of this ownership assignment.

        Active assignments are measured up to the current time.
        """
        end_time = self.revoked_at or timezone.now()

        if self.assigned_at is None:
            return None

        return end_time - self.assigned_at