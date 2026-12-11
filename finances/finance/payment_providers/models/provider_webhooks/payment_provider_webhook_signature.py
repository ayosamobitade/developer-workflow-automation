import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderWebhookSignature(models.Model):
    """
    Stores signature verification records for payment provider webhooks.

    A signature record captures the algorithm, signature metadata, payload
    fingerprint, verification outcome, and associated endpoint or webhook
    event. Raw signing secrets and raw signature values must never be stored
    in this model.
    """

    class Algorithm(models.TextChoices):
        HMAC_SHA256 = "HMAC_SHA256", _("HMAC-SHA256")
        HMAC_SHA384 = "HMAC_SHA384", _("HMAC-SHA384")
        HMAC_SHA512 = "HMAC_SHA512", _("HMAC-SHA512")
        RSA_SHA256 = "RSA_SHA256", _("RSA-SHA256")
        RSA_SHA384 = "RSA_SHA384", _("RSA-SHA384")
        RSA_SHA512 = "RSA_SHA512", _("RSA-SHA512")
        ECDSA_SHA256 = "ECDSA_SHA256", _("ECDSA-SHA256")
        ECDSA_SHA384 = "ECDSA_SHA384", _("ECDSA-SHA384")
        ECDSA_SHA512 = "ECDSA_SHA512", _("ECDSA-SHA512")
        UNKNOWN = "UNKNOWN", _("Unknown")

    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        VERIFIED = "VERIFIED", _("Verified")
        FAILED = "FAILED", _("Failed")
        SKIPPED = "SKIPPED", _("Skipped")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    endpoint = models.ForeignKey(
        "payment_providers.PaymentProviderWebhookEndpoint",
        on_delete=models.PROTECT,
        related_name="signatures",
    )

    event = models.ForeignKey(
        "payment_providers.PaymentProviderWebhookEvent",
        on_delete=models.SET_NULL,
        related_name="signatures",
        null=True,
        blank=True,
    )

    algorithm = models.CharField(
        max_length=20,
        choices=Algorithm.choices,
        default=Algorithm.HMAC_SHA256,
        db_index=True,
    )

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )

    signature_header = models.CharField(
        max_length=150,
        blank=True,
        help_text=_(
            "HTTP header from which the supplied signature was extracted."
        ),
    )

    signature_value_hash = models.CharField(
        max_length=128,
        blank=True,
        help_text=_(
            "Hash of the supplied signature value. Never store the raw "
            "signature value."
        ),
    )

    payload_hash = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text=_(
            "SHA-256 fingerprint of the payload used for verification."
        ),
    )

    signed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_(
            "Timestamp associated with the supplied signature, when available."
        ),
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    verification_error_code = models.CharField(
        max_length=100,
        blank=True,
    )

    verification_error_message = models.TextField(
        blank=True,
    )

    key_identifier = models.CharField(
        max_length=150,
        blank=True,
        help_text=_(
            "Non-secret identifier of the signing key or key version."
        ),
    )

    verification_duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Signature verification duration in milliseconds."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive signature verification metadata."),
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
        db_table = "payment_provider_webhook_signatures"
        verbose_name = _("Payment Provider Webhook Signature")
        verbose_name_plural = _("Payment Provider Webhook Signatures")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=("endpoint", "verification_status", "created_at"),
                name="ppwh_sig_ep_status_idx",
            ),
            models.Index(
                fields=("event", "verification_status"),
                name="ppwh_sig_event_status_idx",
            ),
            models.Index(
                fields=("algorithm", "created_at"),
                name="ppwh_sig_algorithm_idx",
            ),
            models.Index(
                fields=("is_active", "verification_status"),
                name="ppwh_sig_active_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(verification_status="VERIFIED")
                    & models.Q(verified_at__isnull=False)
                    | ~models.Q(verification_status="VERIFIED")
                ),
                name="ppwh_sig_verified_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(verification_status="PENDING")
                    & models.Q(verified_at__isnull=True)
                    | ~models.Q(verification_status="PENDING")
                ),
                name="ppwh_sig_pending_no_timestamp",
            ),
        ]

    def __str__(self):
        return (
            f"{self.endpoint.name} - "
            f"{self.algorithm} ({self.verification_status})"
        )

    def clean(self):
        super().clean()
        errors = {}

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = _("Metadata must be a JSON object.")

        if self.signature_header and not self.signature_header.strip():
            errors["signature_header"] = _(
                "Signature header must not contain only whitespace."
            )

        if self.signature_value_hash and not self.signature_value_hash.strip():
            errors["signature_value_hash"] = _(
                "Signature value hash must not contain only whitespace."
            )

        if self.payload_hash and not self.payload_hash.strip():
            errors["payload_hash"] = _(
                "Payload hash must not contain only whitespace."
            )

        if self.key_identifier and not self.key_identifier.strip():
            errors["key_identifier"] = _(
                "Key identifier must not contain only whitespace."
            )

        if self.verification_status == self.VerificationStatus.VERIFIED:
            if self.verified_at is None:
                errors["verified_at"] = _(
                    "A verified signature must have a verification timestamp."
                )

            if self.verification_error_code or self.verification_error_message:
                errors["verification_error_message"] = _(
                    "A verified signature cannot contain verification errors."
                )

        elif self.verification_status == self.VerificationStatus.FAILED:
            if not (
                self.verification_error_code
                or self.verification_error_message
            ):
                errors["verification_error_message"] = _(
                    "A failed signature must include verification error details."
                )

            if self.verified_at is not None:
                errors["verified_at"] = _(
                    "A failed signature cannot have a verification timestamp."
                )

        elif self.verification_status in {
            self.VerificationStatus.PENDING,
            self.VerificationStatus.SKIPPED,
        }:
            if self.verified_at is not None:
                errors["verified_at"] = _(
                    "A pending or skipped signature cannot have a "
                    "verification timestamp."
                )

            if (
                self.verification_status == self.VerificationStatus.PENDING
                and (
                    self.verification_error_code
                    or self.verification_error_message
                )
            ):
                errors["verification_error_message"] = _(
                    "A pending signature cannot contain verification errors."
                )

        if self.endpoint_id and self.event_id:
            if self.endpoint.provider_id != self.event.provider_id:
                errors["event"] = _(
                    "The webhook event must belong to the endpoint's provider."
                )

            endpoint_account_id = self.endpoint.provider_account_id
            event_account_id = self.event.provider_account_id

            if (
                endpoint_account_id
                and event_account_id
                and endpoint_account_id != event_account_id
            ):
                errors["event"] = _(
                    "The webhook event and endpoint must belong to "
                    "the same provider account."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_verified(self):
        return self.verification_status == self.VerificationStatus.VERIFIED

    @property
    def is_failed(self):
        return self.verification_status == self.VerificationStatus.FAILED

    @property
    def is_pending(self):
        return self.verification_status == self.VerificationStatus.PENDING

    @property
    def is_skipped(self):
        return self.verification_status == self.VerificationStatus.SKIPPED

    @property
    def is_terminal(self):
        return self.verification_status in {
            self.VerificationStatus.VERIFIED,
            self.VerificationStatus.FAILED,
            self.VerificationStatus.SKIPPED,
        }

    def mark_verified(self, *, verified_at=None, save=True):
        """Record successful signature verification."""
        self.verification_status = self.VerificationStatus.VERIFIED
        self.verified_at = verified_at or timezone.now()
        self.verification_error_code = ""
        self.verification_error_message = ""

        if save:
            self.save()

    def mark_failed(
        self,
        *,
        error_code="",
        error_message="",
        save=True,
    ):
        """Record unsuccessful signature verification."""
        if not error_code and not error_message:
            raise ValidationError(
                _(
                    "At least one verification error detail must be provided."
                )
            )

        self.verification_status = self.VerificationStatus.FAILED
        self.verified_at = None
        self.verification_error_code = error_code or ""
        self.verification_error_message = error_message or ""

        if save:
            self.save()

    def mark_skipped(self, *, save=True):
        """Record that signature verification was intentionally skipped."""
        self.verification_status = self.VerificationStatus.SKIPPED
        self.verified_at = None
        self.verification_error_code = ""
        self.verification_error_message = ""

        if save:
            self.save()

    def reset_verification(self, *, save=True):
        """Reset the record to pending verification."""
        self.verification_status = self.VerificationStatus.PENDING
        self.verified_at = None
        self.verification_error_code = ""
        self.verification_error_message = ""

        if save:
            self.save()

    def deactivate(self, *, save=True):
        """Deactivate this signature verification record."""
        self.is_active = False

        if save:
            self.save()

    def reactivate(self, *, save=True):
        """Reactivate this signature verification record."""
        self.is_active = True

        if save:
            self.save()