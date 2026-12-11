import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentProviderSubAccount(models.Model):
    """
    Represents a sub-account registered under an organization's
    payment provider account.

    Sub-accounts allow a payment provider integration to manage multiple
    merchant, business-unit, or settlement identities through one parent
    provider account.

    Provider credentials and authentication data remain managed by the
    provider credentials domain. The parent PaymentProviderAccount owns
    the provider integration and determines the provider and environment
    used by this sub-account.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        INACTIVE = "inactive", "Inactive"
        REJECTED = "rejected", "Rejected"
        DISCONNECTED = "disconnected", "Disconnected"

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=255,
        help_text="Human-readable name of the provider sub-account.",
    )

    reference = models.CharField(
        max_length=100,
        help_text=(
            "Organization-defined reference used to identify this "
            "sub-account under its parent provider account."
        ),
    )

    external_sub_account_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Sub-account identifier assigned by the external payment provider."
        ),
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    payment_provider_account = models.ForeignKey(
        "payment_providers.PaymentProviderAccount",
        on_delete=models.PROTECT,
        related_name="sub_accounts",
        help_text="Parent payment provider account managing this sub-account.",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_payment_provider_sub_accounts",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_payment_provider_sub_accounts",
    )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current lifecycle status of this sub-account.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this sub-account is available for operational use.",
    )

    # ------------------------------------------------------------------
    # Operational information
    # ------------------------------------------------------------------

    connection_error = models.TextField(
        blank=True,
        help_text="Most recent operational error associated with this sub-account.",
    )

    # ------------------------------------------------------------------
    # Extensible metadata
    # ------------------------------------------------------------------

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive supplementary sub-account information. "
            "Do not store API secrets, access tokens, credentials, or "
            "sensitive financial information in this field."
        ),
    )

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------

    last_status_changed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the sub-account status last changed.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ------------------------------------------------------------------
    # Model configuration
    # ------------------------------------------------------------------

    class Meta:
        db_table = "payment_provider_sub_accounts"

        ordering = [
            "payment_provider_account__account_name",
            "name",
        ]

        indexes = [
            models.Index(
                fields=[
                    "payment_provider_account",
                    "status",
                ],
                name="ppsa_account_status_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "is_active",
                ],
                name="ppsa_status_active_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider_account",
                    "is_active",
                ],
                name="ppsa_account_active_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "payment_provider_account",
                    "reference",
                ],
                name="uniq_ppsa_account_reference",
            ),
            models.UniqueConstraint(
                fields=[
                    "payment_provider_account",
                    "external_sub_account_id",
                ],
                condition=~Q(external_sub_account_id=""),
                name="uniq_ppsa_account_external_id",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="active")
                    | Q(is_active=True)
                ),
                name="ppsa_active_status_requires_active_flag",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="rejected")
                    | Q(is_active=False)
                ),
                name="ppsa_rejected_status_requires_inactive_flag",
            ),
        ]

    # ------------------------------------------------------------------
    # Representation
    # ------------------------------------------------------------------

    def __str__(self):
        return (
            f"{self.name} - "
            f"{self.payment_provider_account.account_name}"
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate sub-account identity, lifecycle, metadata, and parent
        provider-account relationship.
        """
        super().clean()

        errors = {}

        if self.name:
            self.name = self.name.strip()

            if not self.name:
                errors["name"] = (
                    "Sub-account name cannot contain only whitespace."
                )

        if self.reference:
            self.reference = self.reference.strip()

            if not self.reference:
                errors["reference"] = (
                    "Sub-account reference cannot contain only whitespace."
                )

        if self.external_sub_account_id:
            self.external_sub_account_id = (
                self.external_sub_account_id.strip()
            )

        if self.connection_error:
            self.connection_error = self.connection_error.strip()

        if self.status == self.Status.ACTIVE and not self.is_active:
            errors["is_active"] = (
                "An active sub-account must have is_active=True."
            )

        if self.status == self.Status.REJECTED and self.is_active:
            errors["is_active"] = (
                "A rejected sub-account cannot be operationally active."
            )

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.payment_provider_account_id:
            parent_account = self.payment_provider_account

            if self.is_active:
                if (
                    parent_account.status
                    != parent_account.Status.ACTIVE
                    or not parent_account.is_active
                ):
                    errors["payment_provider_account"] = (
                        "An operationally active sub-account requires "
                        "an active parent payment provider account."
                    )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize sub-account identifiers and maintain lifecycle timestamps.

        Full model validation is intentionally left to callers and services,
        since Django does not invoke full_clean() automatically during save().
        """
        if self.name:
            self.name = self.name.strip()

        if self.reference:
            self.reference = self.reference.strip()

        if self.external_sub_account_id:
            self.external_sub_account_id = (
                self.external_sub_account_id.strip()
            )

        if self.connection_error:
            self.connection_error = self.connection_error.strip()

        if self.status in {
            self.Status.ACTIVE,
            self.Status.SUSPENDED,
            self.Status.INACTIVE,
            self.Status.REJECTED,
            self.Status.DISCONNECTED,
        } and not self.last_status_changed_at:
            from django.utils import timezone

            self.last_status_changed_at = timezone.now()

        super().save(*args, **kwargs)