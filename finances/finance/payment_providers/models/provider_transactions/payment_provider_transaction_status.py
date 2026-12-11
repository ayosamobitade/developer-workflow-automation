import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderTransactionStatus(models.Model):
    """
    Defines a lifecycle status that can be assigned to a payment provider
    transaction.

    Status records provide a configurable and reusable way to represent
    transaction states across different payment providers.
    """

    class Category(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        PROCESSING = "PROCESSING", _("Processing")
        SUCCESS = "SUCCESS", _("Successful")
        FAILURE = "FAILURE", _("Failed")
        CANCELLED = "CANCELLED", _("Cancelled")
        REFUNDED = "REFUNDED", _("Refunded")
        REVERSED = "REVERSED", _("Reversed")
        EXPIRED = "EXPIRED", _("Expired")
        UNKNOWN = "UNKNOWN", _("Unknown")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.SlugField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text=_("Unique machine-readable transaction status identifier."),
    )

    name = models.CharField(
        max_length=100,
        db_index=True,
        help_text=_("Human-readable transaction status name."),
    )

    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.PENDING,
        db_index=True,
        help_text=_("General lifecycle category represented by this status."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of the transaction status."),
    )

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.CASCADE,
        related_name="transaction_statuses",
        null=True,
        blank=True,
        help_text=_(
            "Payment provider this status belongs to. "
            "A null value indicates a platform-wide status."
        ),
    )

    is_initial = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this status can be used as an initial transaction status."),
    )

    is_success = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this status represents a successful transaction."),
    )

    is_failure = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this status represents a failed transaction."),
    )

    is_terminal = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether a transaction in this status has reached a terminal state."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this status is available for transaction processing."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing transaction statuses."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive status metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_transaction_statuses"
        verbose_name = _("Payment Provider Transaction Status")
        verbose_name_plural = _("Payment Provider Transaction Statuses")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="pp_tx_status_provider_active_idx",
            ),
            models.Index(
                fields=["category", "is_active"],
                name="pp_tx_status_category_active_idx",
            ),
            models.Index(
                fields=["is_terminal", "is_active"],
                name="pp_tx_status_terminal_active_idx",
            ),
            models.Index(
                fields=["provider", "category"],
                name="pp_tx_status_provider_category_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_tx_status_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_tx_status_name_not_empty",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_success=False)
                    | models.Q(category=Category.SUCCESS)
                ),
                name="pp_tx_status_success_category",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_failure=False)
                    | models.Q(category=Category.FAILURE)
                ),
                name="pp_tx_status_failure_category",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_success=False)
                    | models.Q(is_failure=False)
                ),
                name="pp_tx_status_not_success_failure",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_initial=False)
                    | models.Q(is_terminal=False)
                ),
                name="pp_tx_status_initial_not_terminal",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        if self.metadata is None or not isinstance(self.metadata, dict):
            raise ValidationError({
                "metadata": _("Status metadata must be a dictionary.")
            })

        if self.is_success and self.category != self.Category.SUCCESS:
            raise ValidationError({
                "category": _("A successful status must use the SUCCESS category.")
            })

        if self.is_failure and self.category != self.Category.FAILURE:
            raise ValidationError({
                "category": _("A failure status must use the FAILURE category.")
            })

        if self.is_success and self.is_failure:
            raise ValidationError(
                _("A transaction status cannot represent both success and failure.")
            )

        if self.is_initial and self.is_terminal:
            raise ValidationError({
                "is_terminal": _("An initial transaction status cannot be terminal.")
            })

        if self.category == self.Category.SUCCESS and not self.is_success:
            raise ValidationError({
                "is_success": _(
                    "A status in the SUCCESS category must be marked as successful."
                )
            })

        if self.category == self.Category.FAILURE and not self.is_failure:
            raise ValidationError({
                "is_failure": _(
                    "A status in the FAILURE category must be marked as a failure."
                )
            })

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return self.category == self.Category.PENDING

    @property
    def is_processing(self):
        return self.category == self.Category.PROCESSING

    @property
    def is_cancelled(self):
        return self.category == self.Category.CANCELLED

    @property
    def is_refunded(self):
        return self.category == self.Category.REFUNDED

    @property
    def is_reversed(self):
        return self.category == self.Category.REVERSED

    @property
    def is_expired(self):
        return self.category == self.Category.EXPIRED

    @property
    def is_unknown(self):
        return self.category == self.Category.UNKNOWN

    def activate(self):
        self.is_active = True
        self.save(update_fields=["is_active", "updated_at"])

    def deactivate(self):
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])