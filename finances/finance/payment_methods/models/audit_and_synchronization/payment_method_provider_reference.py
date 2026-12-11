import uuid

from django.core.exceptions import ValidationError
from django.db import models


class PaymentMethodProviderReference(models.Model):
    """
    Stores the external provider reference associated with a payment method.

    A payment method may have different identifiers across payment providers
    and provider environments. This model preserves those references so
    integrations can reliably locate and synchronize the corresponding
    provider-side resource.

    Provider references are identifiers, not payment credentials. Sensitive
    account information, card data, authentication tokens, passwords, PINs,
    OTPs, and other security secrets must never be stored in this model.
    """

    class Environment(models.TextChoices):
        PRODUCTION = "PRODUCTION", "Production"
        SANDBOX = "SANDBOX", "Sandbox"
        TEST = "TEST", "Test"
        DEVELOPMENT = "DEVELOPMENT", "Development"
        OTHER = "OTHER", "Other"

    class ReferenceType(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        PAYMENT_METHOD = "PAYMENT_METHOD", "Payment Method"
        ACCOUNT = "ACCOUNT", "Account"
        TOKEN = "TOKEN", "Token Reference"
        INSTRUMENT = "INSTRUMENT", "Payment Instrument"
        SUBSCRIPTION = "SUBSCRIPTION", "Subscription"
        MANDATE = "MANDATE", "Mandate"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        PENDING = "PENDING", "Pending"
        EXPIRED = "EXPIRED", "Expired"
        REVOKED = "REVOKED", "Revoked"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="provider_references",
        db_index=True,
        help_text="Payment method associated with this provider reference.",
    )

    provider = models.ForeignKey(
        "core_payment_method.PaymentMethodProvider",
        on_delete=models.PROTECT,
        related_name="payment_method_references",
        db_index=True,
        help_text="Payment provider that issued or owns this reference.",
    )

    provider_name = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Provider name snapshot retained for historical identification."
        ),
    )

    reference_type = models.CharField(
        max_length=30,
        choices=ReferenceType.choices,
        default=ReferenceType.PAYMENT_METHOD,
        db_index=True,
        help_text="Category of resource identified by the provider reference.",
    )

    reference = models.CharField(
        max_length=255,
        help_text="External identifier assigned by the payment provider.",
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.PRODUCTION,
        db_index=True,
        help_text="Provider environment in which this reference is valid.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Current status of the provider-side reference.",
    )

    is_primary = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "Whether this is the preferred provider reference for its "
            "payment method and provider."
        ),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this reference is currently available for use.",
    )

    provider_customer_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Non-sensitive provider-side customer identifier, when available."
        ),
    )

    provider_account_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Non-sensitive provider-side account identifier, when available."
        ),
    )

    provider_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive provider reference information. "
            "Never store credentials, tokens, PINs, OTPs, or financial "
            "account and card data."
        ),
    )

    last_synchronized_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of the last successful provider synchronization.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional expiration timestamp for this provider reference.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_provider_references"
        verbose_name = "Payment Method Provider Reference"
        verbose_name_plural = "Payment Method Provider References"
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_method", "provider"],
                name="fpmpr_method_provider_idx",
            ),
            models.Index(
                fields=["provider", "reference"],
                name="fpmpr_provider_ref_idx",
            ),
            models.Index(
                fields=["provider", "environment", "status"],
                name="fpmpr_provider_env_status_idx",
            ),
            models.Index(
                fields=["payment_method", "is_primary", "is_active"],
                name="fpmpr_method_primary_idx",
            ),
            models.Index(
                fields=["status", "expires_at"],
                name="fpmpr_status_expiry_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "environment", "reference"],
                name="fpmpr_unique_provider_reference",
            ),
            models.UniqueConstraint(
                fields=[
                    "payment_method",
                    "provider",
                    "environment",
                ],
                condition=models.Q(is_primary=True, is_active=True),
                name="fpmpr_unique_active_primary",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    reference_type__in=[
                        choice for choice, _label in ReferenceType.choices
                    ]
                ),
                name="fpmpr_valid_reference_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    environment__in=[
                        choice for choice, _label in Environment.choices
                    ]
                ),
                name="fpmpr_valid_environment",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        choice for choice, _label in Status.choices
                    ]
                ),
                name="fpmpr_valid_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_primary=False)
                    | models.Q(is_active=True)
                ),
                name="fpmpr_primary_must_be_active",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "provider_name",
            "reference",
            "provider_customer_reference",
            "provider_account_reference",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        for field, choices, message in (
            (
                "reference_type",
                self.ReferenceType.values,
                "Select a valid provider reference type.",
            ),
            (
                "environment",
                self.Environment.values,
                "Select a valid provider environment.",
            ),
            (
                "status",
                self.Status.values,
                "Select a valid provider reference status.",
            ),
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                value = value.strip().upper()
                setattr(self, field, value)
                if value not in choices:
                    errors[field] = message

        if not self.reference:
            errors["reference"] = "A provider reference is required."

        if self.is_primary and not self.is_active:
            errors["is_primary"] = (
                "An inactive provider reference cannot be primary."
            )

        if self.status in {
            self.Status.INACTIVE,
            self.Status.EXPIRED,
            self.Status.REVOKED,
            self.Status.FAILED,
        } and self.is_active:
            errors["is_active"] = (
                "References with an inactive status cannot be active."
            )

        if self.status in {
            self.Status.ACTIVE,
            self.Status.PENDING,
        } and not self.is_active:
            errors["is_active"] = (
                "Active or pending references must be marked as active."
            )

        if not isinstance(self.provider_metadata, dict):
            errors["provider_metadata"] = (
                "Provider metadata must be a dictionary."
            )

        if self.expires_at and self.last_synchronized_at:
            if self.last_synchronized_at > self.expires_at:
                errors["last_synchronized_at"] = (
                    "The synchronization timestamp cannot be later "
                    "than the reference expiration timestamp."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        """Indicate whether the reference has passed its expiration time."""
        if self.expires_at is None:
            return False

        from django.utils import timezone

        return self.expires_at <= timezone.now()

    @property
    def is_usable(self):
        """Indicate whether the reference is currently suitable for use."""
        if not self.is_active or self.is_expired:
            return False

        return self.status == self.Status.ACTIVE

    @property
    def has_provider_metadata(self):
        """Indicate whether additional provider metadata is available."""
        return bool(self.provider_metadata)

    def __str__(self):
        provider_reference = self.reference or str(self.pk)
        provider_name = (
            self.provider_name
            or str(self.provider_id or "unknown")
        )

        return (
            f"{provider_name} {self.reference_type} reference "
            f"{provider_reference}"
        )