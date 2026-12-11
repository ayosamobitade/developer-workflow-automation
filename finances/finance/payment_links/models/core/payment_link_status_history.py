from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink


class PaymentLinkStatusHistory(models.Model):
    """
    Immutable record of a payment link status transition.

    Each record captures the previous and new status, the actor
    responsible for the transition, its source, and optional context.
    """

    class ChangeSource(models.TextChoices):
        USER = "user", "User"
        SYSTEM = "system", "System"
        AUTOMATION = "automation", "Automation"
        PAYMENT = "payment", "Payment"
        API = "api", "API"
        ADMIN = "admin", "Administration"

    id = models.BigAutoField(
        primary_key=True,
    )

    payment_link = models.ForeignKey(
        PaymentLink,
        on_delete=models.CASCADE,
        related_name="status_history",
        db_index=True,
        help_text="Payment link whose status transition is recorded.",
    )

    previous_status = models.CharField(
        max_length=20,
        choices=PaymentLink.Status.choices,
        null=True,
        blank=True,
        help_text="Status before the transition. Null for the initial status.",
    )

    new_status = models.CharField(
        max_length=20,
        choices=PaymentLink.Status.choices,
        help_text="Status assigned by this transition.",
    )

    changed_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user or system actor responsible for the transition.",
    )

    change_source = models.CharField(
        max_length=20,
        choices=ChangeSource.choices,
        default=ChangeSource.USER,
        db_index=True,
        help_text="Origin of the status transition.",
    )

    reason = models.TextField(
        blank=True,
        default="",
        help_text="Explanation for the status transition.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured information about the transition.",
    )

    changed_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time when the status transition occurred.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_link_status_history"

        verbose_name = "Payment Link Status History"
        verbose_name_plural = "Payment Link Status History"

        ordering = ["-changed_at", "-pk"]

        indexes = [
            models.Index(
                fields=["payment_link", "-changed_at"],
                name="pl_status_hist_link_date_idx",
            ),
            models.Index(
                fields=["payment_link", "new_status", "-changed_at"],
                name="pl_status_hist_status_idx",
            ),
            models.Index(
                fields=["changed_by_id", "-changed_at"],
                name="pl_status_hist_actor_idx",
            ),
            models.Index(
                fields=["change_source", "-changed_at"],
                name="pl_status_hist_source_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=True)
                    | models.Q(
                        previous_status__in=[
                            status.value for status in PaymentLink.Status
                        ]
                    )
                ),
                name="pl_status_hist_prev_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    new_status__in=[
                        status.value for status in PaymentLink.Status
                    ]
                ),
                name="pl_status_hist_new_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=True)
                    | ~models.Q(previous_status=models.F("new_status"))
                ),
                name="pl_status_hist_transition_diff",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    change_source__in=[
                        source.value for source in ChangeSource
                    ]
                ),
                name="pl_status_hist_source_valid",
            ),
        ]

    def __str__(self) -> str:
        previous = self.previous_status or "initial"
        return (
            f"{self.payment_link.name}: "
            f"{previous} → {self.new_status}"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not self.payment_link_id:
            errors["payment_link"] = (
                "A payment link is required for status history."
            )

        valid_statuses = {
            status.value for status in PaymentLink.Status
        }

        if (
            self.previous_status is not None
            and self.previous_status not in valid_statuses
        ):
            errors["previous_status"] = (
                "Previous status must be a valid payment link status."
            )

        if self.new_status not in valid_statuses:
            errors["new_status"] = (
                "New status must be a valid payment link status."
            )

        if (
            self.previous_status is not None
            and self.previous_status == self.new_status
        ):
            errors["new_status"] = (
                "A status transition must change the current status."
            )

        valid_sources = {
            source.value for source in self.ChangeSource
        }

        if self.change_source not in valid_sources:
            errors["change_source"] = (
                "Change source must be a valid status history source."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Status history metadata must be a JSON object."
            )

        if self.changed_at is None:
            errors["changed_at"] = (
                "The status transition date and time are required."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_initial_status(self) -> bool:
        return self.previous_status is None

    @property
    def is_status_change(self) -> bool:
        return (
            self.previous_status is not None
            and self.previous_status != self.new_status
        )

    @property
    def duration_since_transition(self):
        return timezone.now() - self.changed_at

    @classmethod
    def record_transition(
        cls,
        *,
        payment_link: PaymentLink,
        new_status: str,
        changed_by_id: uuid.UUID | None = None,
        change_source: str = ChangeSource.USER,
        reason: str = "",
        metadata: dict | None = None,
        changed_at=None,
    ) -> PaymentLinkStatusHistory:
        """
        Construct an unsaved status history record.

        Persistence and synchronization with the PaymentLink status
        are handled by the calling service layer.
        """
        return cls(
            payment_link=payment_link,
            previous_status=payment_link.status,
            new_status=new_status,
            changed_by_id=changed_by_id,
            change_source=change_source,
            reason=reason,
            metadata=metadata if metadata is not None else {},
            changed_at=changed_at if changed_at is not None else timezone.now(),
        )