import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .payment_provider_account import PaymentProviderAccount


class PaymentProviderAccountStatusHistory(models.Model):
    """
    Maintains an immutable audit trail of payment provider account status
    transitions.

    Each record represents a status change from a previous status to a
    new status. The history belongs to a specific payment provider account
    and can optionally identify the user or system responsible for the
    transition.

    This model records lifecycle history independently of the current
    status stored on PaymentProviderAccount.

    Status transitions should be created by the account lifecycle service.
    Historical records should not be modified to represent subsequent
    transitions.
    """

    class ChangeSource(models.TextChoices):
        USER = "user", "User"
        ADMIN = "admin", "Administrator"
        SYSTEM = "system", "System"
        PROVIDER_WEBHOOK = "provider_webhook", "Provider Webhook"
        PROVIDER_API = "provider_api", "Provider API"
        VERIFICATION = "verification", "Verification"
        AUTOMATION = "automation", "Automation"
        MIGRATION = "migration", "Data Migration"

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # ------------------------------------------------------------------
    # Account relationship
    # ------------------------------------------------------------------

    payment_provider_account = models.ForeignKey(
        PaymentProviderAccount,
        on_delete=models.CASCADE,
        related_name="status_history",
        help_text="Provider account whose status transition is recorded.",
    )

    # ------------------------------------------------------------------
    # Status transition
    # ------------------------------------------------------------------

    previous_status = models.CharField(
        max_length=30,
        choices=PaymentProviderAccount.Status.choices,
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Status before the transition. Null indicates the initial "
            "status recorded when the account entered the lifecycle."
        ),
    )

    new_status = models.CharField(
        max_length=30,
        choices=PaymentProviderAccount.Status.choices,
        db_index=True,
        help_text="Status assigned to the account by this transition.",
    )

    # ------------------------------------------------------------------
    # Transition details
    # ------------------------------------------------------------------

    change_reason = models.TextField(
        blank=True,
        help_text="Human-readable explanation for the status transition.",
    )

    change_source = models.CharField(
        max_length=30,
        choices=ChangeSource.choices,
        default=ChangeSource.SYSTEM,
        db_index=True,
        help_text="Origin of the status transition.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Optional external event, request, verification, or webhook "
            "reference associated with the transition."
        ),
    )

    # ------------------------------------------------------------------
    # Actor and audit information
    # ------------------------------------------------------------------

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="payment_provider_account_status_changes",
        help_text=(
            "User responsible for the transition. Null for transitions "
            "performed without an identifiable user."
        ),
    )

    is_system_generated = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the transition was generated automatically.",
    )

    # ------------------------------------------------------------------
    # Extensible metadata
    # ------------------------------------------------------------------

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Supplementary non-sensitive information about the transition. "
            "Do not store credentials, access tokens, or API secrets here."
        ),
    )

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------

    changed_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time the status transition occurred.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="Date and time this history record was created.",
    )

    # ------------------------------------------------------------------
    # Model configuration
    # ------------------------------------------------------------------

    class Meta:
        db_table = "payment_provider_account_status_history"

        ordering = [
            "-changed_at",
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "payment_provider_account",
                    "-changed_at",
                ],
                name="ppash_account_changed_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider_account",
                    "new_status",
                ],
                name="ppash_account_new_status_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider_account",
                    "previous_status",
                ],
                name="ppash_account_prev_status_idx",
            ),
            models.Index(
                fields=[
                    "change_source",
                    "changed_at",
                ],
                name="ppash_source_changed_idx",
            ),
            models.Index(
                fields=[
                    "changed_by",
                    "-changed_at",
                ],
                name="ppash_actor_changed_idx",
            ),
            models.Index(
                fields=[
                    "new_status",
                    "-changed_at",
                ],
                name="ppash_status_changed_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(previous_status__isnull=True)
                    | ~Q(previous_status=models.F("new_status"))
                ),
                name="ppash_status_must_change",
            ),
            models.CheckConstraint(
                condition=~Q(new_status=""),
                name="ppash_new_status_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    Q(previous_status__isnull=True)
                    | ~Q(previous_status="")
                ),
                name="ppash_previous_status_not_empty",
            ),
        ]

        verbose_name = "Payment Provider Account Status History"
        verbose_name_plural = "Payment Provider Account Status Histories"

    # ------------------------------------------------------------------
    # Representation
    # ------------------------------------------------------------------

    def __str__(self):
        previous = self.previous_status or "initial"

        return (
            f"{self.payment_provider_account.account_name}: "
            f"{previous} -> {self.new_status} "
            f"at {self.changed_at:%Y-%m-%d %H:%M:%S}"
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate status transition and audit information.

        The account's current status is deliberately not required to match
        new_status because historical records may be created after later
        transitions or imported during data migration.
        """
        super().clean()

        errors = {}

        valid_statuses = {
            value
            for value, _label in PaymentProviderAccount.Status.choices
        }

        if self.previous_status and self.previous_status not in valid_statuses:
            errors["previous_status"] = (
                "The previous status is not a valid payment provider "
                "account status."
            )

        if self.new_status and self.new_status not in valid_statuses:
            errors["new_status"] = (
                "The new status is not a valid payment provider account status."
            )

        if (
            self.previous_status
            and self.new_status
            and self.previous_status == self.new_status
        ):
            errors["new_status"] = (
                "The new status must differ from the previous status."
            )

        if self.change_source and self.change_source not in self.ChangeSource.values:
            errors["change_source"] = (
                "The selected change source is invalid."
            )

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self.change_reason:
            self.change_reason = self.change_reason.strip()

        if self.is_system_generated and self.changed_by_id:
            errors["changed_by"] = (
                "System-generated transitions should not identify a user "
                "as their direct actor."
            )

        if self.changed_at and self.changed_at > timezone.now():
            errors["changed_at"] = (
                "The status transition timestamp cannot be in the future."
            )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize transition details before persistence.

        Existing history records are immutable. Updates to an existing
        record are rejected to preserve the integrity of the audit trail.
        """
        if self.change_reason:
            self.change_reason = self.change_reason.strip()

        if self.external_reference:
            self.external_reference = self.external_reference.strip()

        if self._state.adding:
            self.full_clean()
        else:
            if not self.pk or not type(self).objects.filter(pk=self.pk).exists():
                raise ValidationError(
                    "An existing status history record cannot be recreated "
                    "through an update operation."
                )

            raise ValidationError(
                "Payment provider account status history records are "
                "immutable and cannot be updated."
            )

        super().save(*args, **kwargs)

    # ------------------------------------------------------------------
    # Deletion protection
    # ------------------------------------------------------------------

    def delete(self, *args, **kwargs):
        """
        Prevent individual deletion of audit history records.

        Account deletion follows the configured foreign-key cascade policy.
        """
        raise ValidationError(
            "Payment provider account status history records cannot be "
            "deleted individually."
        )