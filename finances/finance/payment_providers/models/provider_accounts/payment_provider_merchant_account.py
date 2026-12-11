import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentProviderMerchantAccount(models.Model):
    """
    Represents a merchant identity registered with a payment provider
    through an organization's payment provider account.

    A merchant account represents the merchant or legal/business entity
    recognized by the payment provider. It is distinct from a provider
    sub-account, which represents an operational account or settlement
    destination managed beneath the provider integration.

    The parent PaymentProviderAccount owns the provider integration.
    This model stores merchant identity and provider-assigned identifiers,
    while credentials and secrets remain in the provider credentials domain.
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

    class MerchantType(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        SOLE_PROPRIETOR = "sole_proprietor", "Sole Proprietor"
        COMPANY = "company", "Company"
        PARTNERSHIP = "partnership", "Partnership"
        NON_PROFIT = "non_profit", "Non-profit"
        GOVERNMENT = "government", "Government"
        OTHER = "other", "Other"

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
        help_text="Registered or recognized merchant name.",
    )

    display_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional public-facing merchant or trading name.",
    )

    reference = models.CharField(
        max_length=100,
        help_text=(
            "Organization-defined unique reference for this merchant "
            "under the parent provider account."
        ),
    )

    external_merchant_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Merchant identifier assigned by the external payment provider."
        ),
    )

    merchant_type = models.CharField(
        max_length=30,
        choices=MerchantType.choices,
        default=MerchantType.COMPANY,
        db_index=True,
    )

    # ------------------------------------------------------------------
    # Business registration information
    # ------------------------------------------------------------------

    registration_number = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text="Business or legal entity registration number.",
    )

    tax_identification_number = models.CharField(
        max_length=150,
        blank=True,
        help_text=(
            "Merchant tax identification reference. Store only where "
            "permitted by applicable data protection requirements."
        ),
    )

    registered_country = models.CharField(
        max_length=2,
        blank=True,
        help_text="ISO 3166-1 alpha-2 country code of registration.",
    )

    registered_address = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Structured registered business address. Must be a JSON object."
        ),
    )

    # ------------------------------------------------------------------
    # Contact information
    # ------------------------------------------------------------------

    contact_name = models.CharField(
        max_length=255,
        blank=True,
    )

    contact_email = models.EmailField(
        blank=True,
    )

    contact_phone = models.CharField(
        max_length=50,
        blank=True,
    )

    website_url = models.URLField(
        max_length=500,
        blank=True,
    )

    # ------------------------------------------------------------------
    # Parent provider integration
    # ------------------------------------------------------------------

    payment_provider_account = models.ForeignKey(
        "payment_providers.PaymentProviderAccount",
        on_delete=models.PROTECT,
        related_name="merchant_accounts",
        help_text=(
            "Parent provider integration through which this merchant "
            "is registered and managed."
        ),
    )

    # ------------------------------------------------------------------
    # Lifecycle and verification
    # ------------------------------------------------------------------

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "Whether the merchant is currently enabled for provider operations."
        ),
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time the merchant was verified.",
    )

    last_status_changed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # ------------------------------------------------------------------
    # Operational information
    # ------------------------------------------------------------------

    connection_error = models.TextField(
        blank=True,
        help_text="Most recent provider integration error for this merchant.",
    )

    # ------------------------------------------------------------------
    # Extensible metadata
    # ------------------------------------------------------------------

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive provider-specific merchant attributes. "
            "Do not store credentials, access tokens, API secrets, "
            "or sensitive financial information here."
        ),
    )

    # ------------------------------------------------------------------
    # Audit information
    # ------------------------------------------------------------------

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_payment_provider_merchant_accounts",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_payment_provider_merchant_accounts",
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
        db_table = "payment_provider_merchant_accounts"

        ordering = [
            "name",
            "created_at",
        ]

        indexes = [
            models.Index(
                fields=[
                    "payment_provider_account",
                    "status",
                ],
                name="ppma_account_status_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "is_active",
                ],
                name="ppma_status_active_idx",
            ),
            models.Index(
                fields=[
                    "merchant_type",
                    "status",
                ],
                name="ppma_type_status_idx",
            ),
            models.Index(
                fields=[
                    "registered_country",
                    "status",
                ],
                name="ppma_country_status_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "payment_provider_account",
                    "reference",
                ],
                name="uniq_ppma_account_reference",
            ),
            models.UniqueConstraint(
                fields=[
                    "payment_provider_account",
                    "external_merchant_id",
                ],
                condition=~Q(external_merchant_id=""),
                name="uniq_ppma_account_external_id",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="active")
                    | Q(is_active=True)
                ),
                name="ppma_active_status_requires_active_flag",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="rejected")
                    | Q(is_active=False)
                ),
                name="ppma_rejected_status_requires_inactive_flag",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="verified")
                    | Q(verified_at__isnull=False)
                ),
                name="ppma_verified_status_requires_timestamp",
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
    # Validation helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize_country_code(value):
        return value.strip().upper() if value else ""

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate merchant identity, registration details, lifecycle state,
        metadata, and the parent provider-account relationship.
        """
        super().clean()

        errors = {}

        string_fields = (
            "name",
            "display_name",
            "reference",
            "external_merchant_id",
            "registration_number",
            "tax_identification_number",
            "registered_country",
            "contact_name",
            "contact_email",
            "contact_phone",
            "website_url",
            "connection_error",
        )

        for field_name in string_fields:
            value = getattr(self, field_name)

            if isinstance(value, str):
                setattr(self, field_name, value.strip())

        if not self.name:
            errors["name"] = "Merchant name is required."

        if not self.reference:
            errors["reference"] = "Merchant reference is required."

        self.registered_country = self._normalize_country_code(
            self.registered_country
        )

        if self.registered_country and (
            len(self.registered_country) != 2
            or not self.registered_country.isalpha()
        ):
            errors["registered_country"] = (
                "Registered country must be a valid two-letter "
                "ISO 3166-1 alpha-2 code."
            )

        if self.registered_address is not None and not isinstance(
            self.registered_address,
            dict,
        ):
            errors["registered_address"] = (
                "Registered address must be a JSON object."
            )

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a JSON object."

        if self.status == self.Status.ACTIVE and not self.is_active:
            errors["is_active"] = (
                "An active merchant must have is_active=True."
            )

        if self.status in {
            self.Status.PENDING,
            self.Status.UNDER_REVIEW,
            self.Status.SUSPENDED,
            self.Status.INACTIVE,
            self.Status.REJECTED,
            self.Status.DISCONNECTED,
        } and self.is_active:
            errors["is_active"] = (
                "A merchant in this lifecycle state cannot be active."
            )

        if self.status == self.Status.VERIFIED:
            if self.verified_at is None:
                errors["verified_at"] = (
                    "A verified merchant must have a verification timestamp."
                )

            if self.is_active:
                errors["is_active"] = (
                    "A verified merchant must be activated explicitly "
                    "before provider operations are enabled."
                )

        if self.payment_provider_account_id:
            parent_account = self.payment_provider_account

            if self.is_active and (
                parent_account.status != parent_account.Status.ACTIVE
                or not parent_account.is_active
            ):
                errors["payment_provider_account"] = (
                    "An active merchant requires an active parent "
                    "payment provider account."
                )

            if (
                self.registered_country
                and parent_account.payment_provider_id
            ):
                provider = parent_account.payment_provider

                if not provider.is_active:
                    errors["payment_provider_account"] = (
                        "The merchant's payment provider must be active."
                    )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize merchant data and maintain verification and status
        timestamps.

        Call full_clean() from the service layer before saving so that
        cross-field and parent-account validation is enforced consistently.
        """
        self.name = self.name.strip() if self.name else ""
        self.display_name = (
            self.display_name.strip() if self.display_name else ""
        )
        self.reference = self.reference.strip() if self.reference else ""
        self.external_merchant_id = (
            self.external_merchant_id.strip()
            if self.external_merchant_id
            else ""
        )
        self.registered_country = self._normalize_country_code(
            self.registered_country
        )
        self.registration_number = (
            self.registration_number.strip()
            if self.registration_number
            else ""
        )
        self.tax_identification_number = (
            self.tax_identification_number.strip()
            if self.tax_identification_number
            else ""
        )
        self.contact_name = (
            self.contact_name.strip() if self.contact_name else ""
        )
        self.contact_email = (
            self.contact_email.strip() if self.contact_email else ""
        )
        self.contact_phone = (
            self.contact_phone.strip() if self.contact_phone else ""
        )
        self.website_url = (
            self.website_url.strip() if self.website_url else ""
        )
        self.connection_error = (
            self.connection_error.strip() if self.connection_error else ""
        )

        from django.utils import timezone

        if self.status == self.Status.VERIFIED:
            if self.verified_at is None:
                self.verified_at = timezone.now()
        else:
            self.verified_at = None

        if self.status in {
            self.Status.ACTIVE,
            self.Status.VERIFIED,
            self.Status.SUSPENDED,
            self.Status.INACTIVE,
            self.Status.REJECTED,
            self.Status.DISCONNECTED,
        } and self.last_status_changed_at is None:
            self.last_status_changed_at = timezone.now()

        if self.status != self.Status.ACTIVE:
            self.is_active = False

        super().save(*args, **kwargs)