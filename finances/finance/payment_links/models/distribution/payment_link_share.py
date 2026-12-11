from __future__ import annotations

import secrets
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkShare(models.Model):
    """
    Records an individual sharing action for a payment link.

    A share represents a payment link shared through a particular channel
    or with a particular recipient. Distribution and delivery tracking are
    handled separately, allowing a share to have multiple distribution
    records.
    """

    class Channel(models.TextChoices):
        DIRECT = "direct", "Direct"
        EMAIL = "email", "Email"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        FACEBOOK = "facebook", "Facebook"
        INSTAGRAM = "instagram", "Instagram"
        X = "x", "X"
        LINKEDIN = "linkedin", "LinkedIn"
        TELEGRAM = "telegram", "Telegram"
        QR_CODE = "qr_code", "QR Code"
        WEBSITE = "website", "Website"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        CREATED = "created", "Created"
        SHARED = "shared", "Shared"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="shares",
        help_text="Payment link associated with this share.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user who created or initiated the share.",
    )

    channel = models.CharField(
        max_length=20,
        choices=Channel.choices,
        default=Channel.DIRECT,
        db_index=True,
        help_text="Channel through which the payment link is shared.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
        db_index=True,
        help_text="Current lifecycle status of the share.",
    )

    share_token = models.CharField(
        max_length=128,
        unique=True,
        editable=False,
        db_index=True,
        help_text="Unique token identifying this individual share.",
    )

    recipient_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Name of the intended recipient, when applicable.",
    )

    recipient_email = models.EmailField(
        blank=True,
        default="",
        db_index=True,
        help_text="Email address of the intended recipient, when applicable.",
    )

    recipient_phone = models.CharField(
        max_length=32,
        blank=True,
        default="",
        db_index=True,
        help_text="Phone number of the intended recipient, when applicable.",
    )

    recipient_identifier = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="External recipient identifier supplied by the sharing channel.",
    )

    share_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="URL used for this individual sharing action.",
    )

    message = models.TextField(
        blank=True,
        default="",
        help_text="Optional message accompanying the shared payment link.",
    )

    reference = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional external or application reference for this share.",
    )

    shared_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time when the payment link was shared.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this share was revoked.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional expiration date and time for this share.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured information about the share.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_shares"

        verbose_name = "Payment Link Share"
        verbose_name_plural = "Payment Link Shares"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "status"],
                name="pls_link_status_idx",
            ),
            models.Index(
                fields=["payment_link", "channel"],
                name="pls_link_channel_idx",
            ),
            models.Index(
                fields=["payment_link", "shared_at"],
                name="pls_link_shared_idx",
            ),
            models.Index(
                fields=["channel", "status"],
                name="pls_channel_status_idx",
            ),
            models.Index(
                fields=["created_by_id", "created_at"],
                name="pls_creator_created_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(expires_at__isnull=True)
                    | Q(shared_at__isnull=True)
                    | Q(expires_at__gt=models.F("shared_at"))
                ),
                name="pls_expiry_after_shared",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="shared", shared_at__isnull=False)
                    | ~Q(status="shared")
                ),
                name="pls_shared_requires_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="revoked", revoked_at__isnull=False)
                    | ~Q(status="revoked")
                ),
                name="pls_revoked_requires_timestamp",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.payment_link.name} - "
            f"{self.get_channel_display()} ({self.share_token})"
        )

    def save(self, *args, **kwargs):
        if not self.share_token:
            self.share_token = self.generate_share_token()

        super().save(*args, **kwargs)

    @staticmethod
    def generate_share_token() -> str:
        """Generate a cryptographically secure token for an individual share."""
        return secrets.token_urlsafe(32)

    def clean(self) -> None:
        super().clean()

        errors = {}

        if (
            self.expires_at is not None
            and self.shared_at is not None
            and self.expires_at <= self.shared_at
        ):
            errors["expires_at"] = (
                "Share expiration must occur after the share date."
            )

        if self.status == self.Status.SHARED and self.shared_at is None:
            errors["shared_at"] = (
                "A shared payment link must have a sharing timestamp."
            )

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = (
                "A revoked share must have a revocation timestamp."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Share metadata must be a dictionary."

        if errors:
            raise ValidationError(errors)

    @property
    def is_shared(self) -> bool:
        return self.status == self.Status.SHARED

    @property
    def is_revoked(self) -> bool:
        return self.status == self.Status.REVOKED

    @property
    def is_expired(self) -> bool:
        if self.status == self.Status.EXPIRED:
            return True

        return (
            self.expires_at is not None
            and timezone.now() >= self.expires_at
        )

    @property
    def is_active(self) -> bool:
        return (
            self.status == self.Status.SHARED
            and not self.is_revoked
            and not self.is_expired
        )

    @property
    def has_recipient(self) -> bool:
        return bool(
            self.recipient_email
            or self.recipient_phone
            or self.recipient_identifier
        )

    def mark_as_shared(
        self,
        *,
        shared_at=None,
        save: bool = True,
    ) -> None:
        """Mark this share as successfully shared."""
        self.status = self.Status.SHARED
        self.shared_at = shared_at or timezone.now()
        self.revoked_at = None

        if save:
            self.save(
                update_fields=[
                    "status",
                    "shared_at",
                    "revoked_at",
                    "updated_at",
                ]
            )

    def revoke(
        self,
        *,
        revoked_at=None,
        save: bool = True,
    ) -> None:
        """Revoke this individual share."""
        self.status = self.Status.REVOKED
        self.revoked_at = revoked_at or timezone.now()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "revoked_at",
                    "updated_at",
                ]
            )