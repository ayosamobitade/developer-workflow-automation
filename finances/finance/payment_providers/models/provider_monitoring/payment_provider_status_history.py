import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderStatusHistory(models.Model):
    """
    Records historical changes to a payment provider's operational status.

    Status definitions are referenced through protected foreign keys, while
    their codes and names are stored as snapshots to preserve the historical
    representation if a status definition is later renamed.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="status_history",
        help_text=_("Payment provider whose status changed."),
    )

    previous_status = models.ForeignKey(
        "core_provider.PaymentProviderStatus",
        on_delete=models.PROTECT,
        related_name="previous_status_history",
        null=True,
        blank=True,
        help_text=_("Provider status before the change, if applicable."),
    )

    new_status = models.ForeignKey(
        "core_provider.PaymentProviderStatus",
        on_delete=models.PROTECT,
        related_name="new_status_history",
        help_text=_("Provider status after the change."),
    )

    previous_status_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Snapshot of the previous status code."),
    )

    previous_status_name = models.CharField(
        max_length=150,
        blank=True,
        help_text=_("Snapshot of the previous status name."),
    )

    new_status_code = models.CharField(
        max_length=100,
        help_text=_("Snapshot of the new status code."),
    )

    new_status_name = models.CharField(
        max_length=150,
        help_text=_("Snapshot of the new status name."),
    )

    reason = models.TextField(
        blank=True,
        help_text=_("Reason or explanation for the provider status change."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_(
            "Origin of the status change, such as an administrator, "
            "automated monitor, integration, or system process."
        ),
    )

    changed_by = models.ForeignKey(
        "core_accounts.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_provider_status_changes",
        help_text=_("User who initiated the status change, when applicable."),
    )

    changed_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time when the status change occurred."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive information about the status change."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Status History")
        verbose_name_plural = _("Payment Provider Status Histories")
        ordering = ("-changed_at", "-created_at")
        indexes = [
            models.Index(
                fields=["provider", "-changed_at"],
                name="ppsh_provider_changed_idx",
            ),
            models.Index(
                fields=["provider", "new_status", "-changed_at"],
                name="ppsh_provider_status_idx",
            ),
            models.Index(
                fields=["new_status", "-changed_at"],
                name="ppsh_status_changed_idx",
            ),
            models.Index(
                fields=["source", "-changed_at"],
                name="ppsh_source_changed_idx",
            ),
            models.Index(
                fields=["changed_by", "-changed_at"],
                name="ppsh_user_changed_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(new_status_code=""),
                name="ppsh_new_status_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(new_status_name=""),
                name="ppsh_new_status_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=True)
                    | ~models.Q(previous_status=models.F("new_status"))
                ),
                name="ppsh_status_must_change",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=False)
                    | models.Q(previous_status_code="")
                ),
                name="ppsh_initial_previous_code_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=False)
                    | models.Q(previous_status_name="")
                ),
                name="ppsh_initial_previous_name_empty",
            ),
        ]

    def __str__(self):
        if self.previous_status_id:
            transition = (
                f"{self.previous_status_name or self.previous_status} "
                f"→ {self.new_status_name or self.new_status}"
            )
        else:
            transition = (
                f"Initial status: {self.new_status_name or self.new_status}"
            )

        return f"{self.provider} ({transition})"

    def clean(self):
        super().clean()

        errors = {}

        if self.source:
            self.source = self.source.strip().lower()

        if self.metadata is None:
            self.metadata = {}

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Status history metadata must be a dictionary."
            )

        if (
            self.previous_status_id
            and self.new_status_id
            and self.previous_status_id == self.new_status_id
        ):
            errors["new_status"] = _(
                "The new status must differ from the previous status."
            )

        if not self.previous_status_id:
            if self.previous_status_code or self.previous_status_name:
                errors["previous_status"] = _(
                    "Previous status snapshots cannot be provided without "
                    "a previous status."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.source:
            self.source = self.source.strip().lower()

        if self.previous_status_id:
            if not self.previous_status_code:
                self.previous_status_code = self.previous_status.code

            if not self.previous_status_name:
                self.previous_status_name = self.previous_status.name

        if self.new_status_id:
            if not self.new_status_code:
                self.new_status_code = self.new_status.code

            if not self.new_status_name:
                self.new_status_name = self.new_status.name

        self.full_clean()
        super().save(*args, **kwargs)