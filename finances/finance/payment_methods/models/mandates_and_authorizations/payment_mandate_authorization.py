import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentMandateAuthorization(models.Model):
    """
    Records a customer's authorization decision and consent evidence for a
    payment mandate.

    Authorization attempts are retained independently from the mandate to
    preserve an auditable history of consent, approval, rejection, and
    revocation events. A mandate may have multiple authorization records
    over its lifecycle.

    Store references to consent evidence rather than authentication secrets.
    Never store passwords, PINs, OTP values, CVVs, or payment credentials.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        AUTHORIZED = "AUTHORIZED", "Authorized"
        DECLINED = "DECLINED", "Declined"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"
        FAILED = "FAILED", "Failed"

    class AuthorizationMethod(models.TextChoices):
        OTP = "OTP", "One-Time Password"
        BANK_APPROVAL = "BANK_APPROVAL", "Bank Approval"
        CARD_VERIFICATION = "CARD_VERIFICATION", "Card Verification"
        DIGITAL_SIGNATURE = "DIGITAL_SIGNATURE", "Digital Signature"
        CHECKBOX = "CHECKBOX", "Explicit Checkbox Consent"
        REDIRECT = "REDIRECT", "Provider Redirect"
        USSD = "USSD", "USSD Authorization"
        IN_APP = "IN_APP", "In-App Authorization"
        WRITTEN = "WRITTEN", "Written Authorization"
        OTHER = "OTHER", "Other"

    class Channel(models.TextChoices):
        WEB = "WEB", "Web"
        MOBILE_APP = "MOBILE_APP", "Mobile Application"
        USSD = "USSD", "USSD"
        API = "API", "API"
        BANK_PORTAL = "BANK_PORTAL", "Bank Portal"
        PROVIDER_PORTAL = "PROVIDER_PORTAL", "Provider Portal"
        CUSTOMER_SUPPORT = "CUSTOMER_SUPPORT", "Customer Support"
        OFFLINE = "OFFLINE", "Offline"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    mandate = models.ForeignKey(
        "mandates_and_authorizations.PaymentMandate",
        on_delete=models.PROTECT,
        related_name="authorizations",
        help_text="Payment mandate covered by this authorization record.",
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        help_text="Unique application reference for this authorization attempt.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Authorization reference returned by the external provider, "
            "when applicable."
        ),
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    authorization_method = models.CharField(
        max_length=25,
        choices=AuthorizationMethod.choices,
        default=AuthorizationMethod.OTHER,
        db_index=True,
    )

    channel = models.CharField(
        max_length=20,
        choices=Channel.choices,
        default=Channel.OTHER,
        db_index=True,
    )

    consent_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Reference to separately stored consent evidence. "
            "Do not store authentication credentials or secrets."
        ),
    )

    consent_version = models.CharField(
        max_length=50,
        blank=True,
        help_text="Version of the terms accepted by the customer.",
    )

    consent_text_hash = models.CharField(
        max_length=128,
        blank=True,
        help_text=(
            "Optional cryptographic hash identifying the exact consent text "
            "presented to the customer."
        ),
    )

    authorized_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    declined_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    expired_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Deadline for completing this authorization attempt.",
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address recorded when consent was submitted.",
    )

    user_agent = models.TextField(
        blank=True,
        help_text="Client user-agent information recorded for audit purposes.",
    )

    device_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Non-sensitive reference identifying the originating device.",
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
    )

    failure_reason = models.TextField(
        blank=True,
    )

    decline_reason = models.TextField(
        blank=True,
    )

    revocation_reason = models.TextField(
        blank=True,
    )

    provider_response_code = models.CharField(
        max_length=100,
        blank=True,
    )

    provider_response_message = models.TextField(
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive authorization and provider metadata. "
            "Never store passwords, PINs, OTP values, CVVs, or credentials."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_mandate_authorizations"
        verbose_name = "Payment Mandate Authorization"
        verbose_name_plural = "Payment Mandate Authorizations"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["mandate", "status"],
                name="pma_mandate_status_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="pma_status_created_idx",
            ),
            models.Index(
                fields=["authorization_method", "status"],
                name="pma_method_status_idx",
            ),
            models.Index(
                fields=["channel", "created_at"],
                name="pma_channel_created_idx",
            ),
            models.Index(
                fields=["external_reference"],
                name="pma_external_ref_idx",
            ),
            models.Index(
                fields=["expires_at", "status"],
                name="pma_expires_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status="AUTHORIZED", authorized_at__isnull=False)
                    | ~Q(status="AUTHORIZED")
                ),
                name="pma_authorized_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="DECLINED", declined_at__isnull=False)
                    | ~Q(status="DECLINED")
                ),
                name="pma_declined_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="REVOKED", revoked_at__isnull=False)
                    | ~Q(status="REVOKED")
                ),
                name="pma_revoked_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="EXPIRED", expired_at__isnull=False)
                    | ~Q(status="EXPIRED")
                ),
                name="pma_expired_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="FAILED", failed_at__isnull=False)
                    | ~Q(status="FAILED")
                ),
                name="pma_failed_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(expires_at__isnull=True)
                    | Q(expires_at__gt=models.F("created_at"))
                ),
                name="pma_expiry_after_creation",
            ),
        ]

    def clean(self):
        super().clean()

        self.reference = (self.reference or "").strip()
        self.external_reference = (self.external_reference or "").strip()
        self.consent_reference = (self.consent_reference or "").strip()
        self.consent_version = (self.consent_version or "").strip()
        self.consent_text_hash = (self.consent_text_hash or "").strip()
        self.device_reference = (self.device_reference or "").strip()
        self.failure_code = (self.failure_code or "").strip()
        self.failure_reason = (self.failure_reason or "").strip()
        self.decline_reason = (self.decline_reason or "").strip()
        self.revocation_reason = (self.revocation_reason or "").strip()
        self.provider_response_code = (
            self.provider_response_code or ""
        ).strip()
        self.provider_response_message = (
            self.provider_response_message or ""
        ).strip()

        if not isinstance(self.metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

        if self.expires_at and self.created_at:
            if self.expires_at <= self.created_at:
                raise ValidationError(
                    {
                        "expires_at": (
                            "Authorization expiry must be later than creation."
                        )
                    }
                )

        outcome_timestamps = {
            "authorized_at": self.authorized_at,
            "declined_at": self.declined_at,
            "revoked_at": self.revoked_at,
            "expired_at": self.expired_at,
            "failed_at": self.failed_at,
        }

        expected_timestamp = {
            self.Status.AUTHORIZED: "authorized_at",
            self.Status.DECLINED: "declined_at",
            self.Status.REVOKED: "revoked_at",
            self.Status.EXPIRED: "expired_at",
            self.Status.FAILED: "failed_at",
        }.get(self.status)

        if self.status == self.Status.PENDING:
            if any(outcome_timestamps.values()):
                raise ValidationError(
                    {
                        "status": (
                            "A pending authorization cannot have a completed "
                            "or terminal outcome timestamp."
                        )
                    }
                )
        else:
            for field_name, timestamp in outcome_timestamps.items():
                if field_name == expected_timestamp:
                    if not timestamp:
                        raise ValidationError(
                            {
                                field_name: (
                                    "The timestamp corresponding to the "
                                    "authorization status is required."
                                )
                            }
                        )
                elif timestamp:
                    raise ValidationError(
                        {
                            field_name: (
                                "An authorization record cannot have outcome "
                                "timestamps belonging to another status."
                            )
                        }
                    )

        if self.status == self.Status.AUTHORIZED:
            if not self.consent_reference:
                raise ValidationError(
                    {
                        "consent_reference": (
                            "A consent evidence reference is required for "
                            "an authorized mandate."
                        )
                    }
                )

        if self.status == self.Status.DECLINED and not self.decline_reason:
            raise ValidationError(
                {
                    "decline_reason": (
                        "A reason is required for a declined authorization."
                    )
                }
            )

        if self.status == self.Status.REVOKED and not self.revocation_reason:
            raise ValidationError(
                {
                    "revocation_reason": (
                        "A reason is required for a revoked authorization."
                    )
                }
            )

        if self.status == self.Status.FAILED and not self.failure_reason:
            raise ValidationError(
                {
                    "failure_reason": (
                        "A failure reason is required for a failed authorization."
                    )
                }
            )

        if self.mandate_id:
            if self.status == self.Status.AUTHORIZED:
                if self.mandate.status in (
                    self.mandate.Status.REVOKED,
                    self.mandate.Status.EXPIRED,
                    self.mandate.Status.FAILED,
                ):
                    raise ValidationError(
                        {
                            "mandate": (
                                "Authorization cannot be granted for a "
                                "mandate that is already revoked, expired, "
                                "or failed."
                            )
                        }
                    )

            if (
                self.mandate.ends_at
                and self.authorized_at
                and self.authorized_at >= self.mandate.ends_at
            ):
                raise ValidationError(
                    {
                        "authorized_at": (
                            "Authorization cannot occur at or after the "
                            "mandate's end date."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        self.reference = (self.reference or "").strip()
        self.external_reference = (self.external_reference or "").strip()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_authorized(self):
        """Indicates whether this authorization was successfully granted."""
        return self.status == self.Status.AUTHORIZED

    @property
    def is_terminal(self):
        """Indicates whether this authorization attempt has ended."""
        return self.status in (
            self.Status.DECLINED,
            self.Status.REVOKED,
            self.Status.EXPIRED,
            self.Status.FAILED,
        )

    @property
    def is_expired(self):
        """Indicates whether the authorization has expired by status or time."""
        if self.status == self.Status.EXPIRED:
            return True

        return (
            self.status == self.Status.PENDING
            and self.expires_at is not None
            and self.expires_at <= timezone.now()
        )

    @property
    def is_valid(self):
        """
        Indicates whether this authorization is currently valid.

        The mandate's own status and validity period are checked separately
        so that an authorization record cannot independently make an
        inactive mandate usable.
        """
        now = timezone.now()

        return (
            self.status == self.Status.AUTHORIZED
            and self.authorized_at is not None
            and self.authorized_at <= now
            and (self.expires_at is None or self.expires_at > now)
            and self.mandate.status == self.mandate.Status.ACTIVE
            and self.mandate.is_active
        )

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()})"