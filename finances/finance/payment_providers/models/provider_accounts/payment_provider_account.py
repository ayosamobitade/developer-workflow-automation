import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentProviderAccount(models.Model):
    """
    Represents an organization's account or integration relationship with
    an external payment provider.

    A provider account stores the organizational and provider-specific
    identity of an integration. Sensitive credentials and tokens are
    managed separately by the provider credentials domain.

    Account lifecycle changes can be recorded through
    PaymentProviderAccountStatusHistory.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        UNDER_REVIEW = "under_review", "Under Review"
        VERIFIED = "verified", "Verified"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        INACTIVE = "inactive", "Inactive"
        REJECTED = "rejected", "Rejected"
        DISCONNECTED = "disconnected", "Disconnected"

    class Environment(models.TextChoices):
        TEST = "test", "Test"
        LIVE = "live", "Live"

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    account_name = models.CharField(
        max_length=255,
        help_text="Human-readable name for this provider account.",
    )

    account_reference = models.CharField(
        max_length=100,
        help_text=(
            "Organization-defined reference used to identify this account "
            "within the payment provider."
        ),
    )

    external_account_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Account identifier assigned by the external payment provider."
        ),
    )

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    organization = models.ForeignKey(
        "core_organizations.Organization",
        on_delete=models.PROTECT,
        related_name="payment_provider_accounts",
        help_text="Organization that owns or manages this provider account.",
    )

    payment_provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="provider_accounts",
        help_text="Payment provider associated with this account.",
    )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current lifecycle status of this provider account.",
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.TEST,
        db_index=True,
        help_text="Provider environment used by this account.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this account is available for operational use.",
    )

    is_default = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "Whether this is the organization's default account for this "
            "payment provider and environment."
        ),
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time this provider account was verified.",
    )

    last_status_changed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the account's status last changed.",
    )

    # ------------------------------------------------------------------
    # Operational information
    # ------------------------------------------------------------------

    last_connected_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Most recent successful connection to the provider.",
    )

    last_successful_transaction_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Most recent successful transaction through this account.",
    )

    connection_error = models.TextField(
        blank=True,
        help_text="Most recent connection error, when applicable.",
    )

    # ------------------------------------------------------------------
    # Audit information
    # ------------------------------------------------------------------

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_payment_provider_accounts",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_payment_provider_accounts",
    )

    # ------------------------------------------------------------------
    # Extensible metadata
    # ------------------------------------------------------------------

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive provider-account configuration and supplementary "
            "information. Do not store API secrets, access tokens, or "
            "credentials in this field."
        ),
    )

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------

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
        db_table = "payment_provider_accounts"

        ordering = [
            "organization__name",
            "payment_provider__name",
            "account_name",
        ]

        indexes = [
            models.Index(
                fields=[
                    "organization",
                    "status",
                ],
                name="ppa_org_status_idx",
            ),
            models.Index(
                fields=[
                    "payment_provider",
                    "status",
                ],
                name="ppa_provider_status_idx",
            ),
            models.Index(
                fields=[
                    "organization",
                    "payment_provider",
                    "environment",
                ],
                name="ppa_org_provider_env_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "is_active",
                ],
                name="ppa_status_active_idx",
            ),
            models.Index(
                fields=[
                    "environment",
                    "is_active",
                ],
                name="ppa_env_active_idx",
            ),
            models.Index(
                fields=[
                    "organization",
                    "is_default",
                ],
                name="ppa_org_default_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "payment_provider",
                    "account_reference",
                ],
                name="uniq_ppa_org_provider_reference",
            ),
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "payment_provider",
                    "environment",
                ],
                condition=Q(is_default=True),
                name="uniq_ppa_default_org_provider_env",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="active")
                    | Q(is_active=True)
                ),
                name="ppa_active_status_requires_active_flag",
            ),
        ]

    # ------------------------------------------------------------------
    # Representation
    # ------------------------------------------------------------------

    def __str__(self):
        return (
            f"{self.account_name} - "
            f"{self.payment_provider.name} "
            f"({self.organization.name})"
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate provider-account lifecycle and relationship invariants.
        """
        super().clean()

        errors = {}

        if self.account_name:
            self.account_name = self.account_name.strip()

            if not self.account_name:
                errors["account_name"] = (
                    "Account name cannot contain only whitespace."
                )

        if self.account_reference:
            self.account_reference = self.account_reference.strip()

            if not self.account_reference:
                errors["account_reference"] = (
                    "Account reference cannot contain only whitespace."
                )

        if self.external_account_id:
            self.external_account_id = self.external_account_id.strip()

        if self.connection_error:
            self.connection_error = self.connection_error.strip()

        if self.is_default and not self.is_active:
            errors["is_default"] = (
                "An inactive provider account cannot be the default account."
            )

        if self.is_default and self.status != self.Status.ACTIVE:
            errors["status"] = (
                "A default provider account must have an active status."
            )

        if self.status == self.Status.ACTIVE and not self.is_active:
            errors["is_active"] = (
                "An account with active status must have is_active=True."
            )

        if self.status == self.Status.VERIFIED and not self.verified_at:
            errors["verified_at"] = (
                "A verified account must have a verification timestamp."
            )

        if self.status == self.Status.REJECTED and self.is_active:
            errors["is_active"] = (
                "A rejected provider account cannot be operationally active."
            )

        if self.status in {
            self.Status.SUSPENDED,
            self.Status.INACTIVE,
            self.Status.REJECTED,
            self.Status.DISCONNECTED,
        } and self.is_default:
            errors["is_default"] = (
                "An account in this status cannot be the default account."
            )

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.payment_provider_id:
            provider = self.payment_provider

            if not provider.is_active:
                errors["payment_provider"] = (
                    "The selected payment provider is inactive."
                )

            if not provider.is_enabled and self.status == self.Status.ACTIVE:
                errors["payment_provider"] = (
                    "An account cannot be active when its payment provider "
                    "is disabled."
                )

            if (
                self.environment == self.Environment.TEST
                and not provider.is_test_mode_supported
            ):
                errors["environment"] = (
                    "The selected payment provider does not support test mode."
                )

            if (
                self.environment == self.Environment.LIVE
                and not provider.is_live_mode_supported
            ):
                errors["environment"] = (
                    "The selected payment provider does not support live mode."
                )

        if self.organization_id:
            organization = self.organization

            if organization.status != "active":
                errors["organization"] = (
                    "The organization must be active to manage a payment "
                    "provider account."
                )

            if organization.is_rejected:
                errors["organization"] = (
                    "A rejected organization cannot own a payment provider "
                    "account."
                )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize account identifiers and maintain lifecycle timestamps.

        Status history records are maintained by the status-history
        lifecycle service rather than being created implicitly here.
        """
        if self.account_name:
            self.account_name = self.account_name.strip()

        if self.account_reference:
            self.account_reference = self.account_reference.strip()

        if self.external_account_id:
            self.external_account_id = self.external_account_id.strip()

        if self.connection_error:
            self.connection_error = self.connection_error.strip()

        if self.status == self.Status.VERIFIED and not self.verified_at:
            self.verified_at = timezone.now()

        if self.status != self.Status.VERIFIED:
            self.verified_at = None

        if self.status in {
            self.Status.ACTIVE,
            self.Status.SUSPENDED,
            self.Status.INACTIVE,
            self.Status.REJECTED,
            self.Status.DISCONNECTED,
        } and not self.last_status_changed_at:
            self.last_status_changed_at = timezone.now()

        if self.status != self.Status.ACTIVE and self.is_default:
            self.is_default = False

        super().save(*args, **kwargs)