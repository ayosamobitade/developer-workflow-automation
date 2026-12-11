import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderTransactionReference(models.Model):
    """
    Stores additional identifiers associated with a payment provider
    transaction.

    A transaction can have multiple references assigned by payment providers,
    merchants, customers, or other integrated systems. These references
    complement the platform-generated transaction reference rather than
    replacing it.
    """

    class ReferenceType(models.TextChoices):
        PROVIDER = "PROVIDER", _("Provider")
        MERCHANT = "MERCHANT", _("Merchant")
        CUSTOMER = "CUSTOMER", _("Customer")
        PARENT = "PARENT", _("Parent transaction")
        ORIGINAL = "ORIGINAL", _("Original transaction")
        REFUND = "REFUND", _("Refund transaction")
        REVERSAL = "REVERSAL", _("Reversal transaction")
        IDEMPOTENCY = "IDEMPOTENCY", _("Idempotency")
        SETTLEMENT = "SETTLEMENT", _("Settlement")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    transaction = models.ForeignKey(
        "payment_providers.PaymentProviderTransaction",
        on_delete=models.CASCADE,
        related_name="references",
        help_text=_("Transaction associated with this reference."),
    )

    reference_type = models.CharField(
        max_length=20,
        choices=ReferenceType.choices,
        default=ReferenceType.PROVIDER,
        db_index=True,
        help_text=_("Purpose or origin of the transaction reference."),
    )

    value = models.CharField(
        max_length=255,
        help_text=_("Reference value assigned by the originating system."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text=_(
            "Optional name of the system or integration that supplied "
            "this reference."
        ),
    )

    description = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Optional description of this transaction reference."),
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether this is the primary reference for its type "
            "within the transaction."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive reference information. "
            "Do not store credentials, access tokens, or payment secrets."
        ),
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
        db_table = "payment_provider_transaction_references"
        verbose_name = _("Payment Provider Transaction Reference")
        verbose_name_plural = _("Payment Provider Transaction References")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["transaction", "reference_type"],
                name="pp_tx_ref_transaction_type_idx",
            ),
            models.Index(
                fields=["reference_type", "value"],
                name="pp_tx_ref_type_value_idx",
            ),
            models.Index(
                fields=["transaction", "is_primary"],
                name="pp_tx_ref_transaction_primary_idx",
            ),
            models.Index(
                fields=["source", "created_at"],
                name="pp_tx_ref_source_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(value=""),
                name="pp_tx_ref_value_not_empty",
            ),
            models.UniqueConstraint(
                fields=["transaction", "reference_type", "value"],
                name="uniq_pp_tx_reference_value",
            ),
            models.UniqueConstraint(
                fields=["transaction", "reference_type"],
                condition=Q(is_primary=True),
                name="uniq_pp_tx_primary_reference_type",
            ),
        ]

    def __str__(self):
        return (
            f"{self.transaction.reference} - "
            f"{self.reference_type}: {self.value}"
        )

    def clean(self):
        """
        Validate and normalize transaction reference information.
        """
        super().clean()

        errors = {}

        if self.value:
            self.value = self.value.strip()

            if not self.value:
                errors["value"] = _(
                    "Transaction reference value cannot contain only whitespace."
                )

        if self.source:
            self.source = self.source.strip()

        if self.description:
            self.description = self.description.strip()

        if self.metadata is None or not isinstance(self.metadata, dict):
            errors["metadata"] = _(
                "Transaction reference metadata must be a JSON object."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize and validate reference data before persistence.
        """
        if self.value:
            self.value = self.value.strip()

        if self.source:
            self.source = self.source.strip()

        if self.description:
            self.description = self.description.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_provider_reference(self):
        return self.reference_type == self.ReferenceType.PROVIDER

    @property
    def is_merchant_reference(self):
        return self.reference_type == self.ReferenceType.MERCHANT

    @property
    def is_customer_reference(self):
        return self.reference_type == self.ReferenceType.CUSTOMER

    @property
    def is_idempotency_reference(self):
        return self.reference_type == self.ReferenceType.IDEMPOTENCY