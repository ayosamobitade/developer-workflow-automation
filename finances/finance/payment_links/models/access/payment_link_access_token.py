from __future__ import annotations

import hashlib
import secrets
import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone


class PaymentLinkAccessToken(models.Model):
    """
    Stores an individually managed access credential for a payment link.

    Only a cryptographic digest of each token is persisted. The plaintext
    token is generated or supplied by the issuing application and must be
    delivered securely to its intended recipient.

    Tokens belong to an access policy and payment link. Their organization
    and context identifiers are retained for efficient tenant-scoped queries.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"
        EXHAUSTED = "exhausted", "Usage Limit Reached"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="access_tokens",
        help_text="Payment link for which this token grants access.",
    )

    access_policy = models.ForeignKey(
        "payment_links.PaymentLinkAccessPolicy",
        on_delete=models.CASCADE,
        related_name="access_tokens",
        help_text="Access policy governing this token.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns the payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with the payment link.",
    )

    created_by_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user or service that issued this token.",
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Optional administrative name identifying the token.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Internal description of the token's intended use.",
    )

    token_hash = models.CharField(
        max_length=64,
        unique=True,
        editable=False,
        help_text="SHA-256 digest of the plaintext access token.",
    )

    token_prefix = models.CharField(
        max_length=16,
        db_index=True,
        help_text="Non-secret token prefix used for administrative identification.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
        help_text="Current lifecycle status of the access token.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this token is administratively enabled.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date and time after which the token can no longer be used.",
    )

    max_uses = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum permitted successful uses. Null means unlimited.",
    )

    usage_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of successful uses recorded for this token.",
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this token was most recently used.",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Date and time when this token was revoked.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive token configuration.",
    )

    internal_notes = models.TextField(
        blank=True,
        default="",
        help_text="Internal administrative notes not exposed to token holders.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_access_tokens"

        verbose_name = "Payment Link Access Token"
        verbose_name_plural = "Payment Link Access Tokens"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["organization_id", "status"],
                name="platoken_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="platoken_org_created_idx",
            ),
            models.Index(
                fields=["context_id", "status"],
                name="platoken_ctx_status_idx",
            ),
            models.Index(
                fields=["payment_link", "status"],
                name="platoken_link_status_idx",
            ),
            models.Index(
                fields=["access_policy", "status"],
                name="platoken_policy_status_idx",
            ),
            models.Index(
                fields=["status", "expires_at"],
                name="platoken_status_expiry_idx",
            ),
            models.Index(
                fields=["token_prefix"],
                name="platoken_prefix_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(usage_count__gte=0),
                name="platoken_usage_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(max_uses__isnull=True) | Q(max_uses__gte=1),
                name="platoken_max_uses_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(max_uses__isnull=True)
                    | Q(usage_count__lte=models.F("max_uses"))
                ),
                name="platoken_usage_within_limit",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="revoked", revoked_at__isnull=False)
                    | ~Q(status="revoked")
                ),
                name="platoken_revoked_timestamp",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Access token {self.token_prefix} "
            f"for payment link {self.payment_link_id} ({self.status})"
        )

    def clean(self) -> None:
        super().clean()

        errors: dict[str, str] = {}

        if self.payment_link_id and self.access_policy_id:
            policy = self.access_policy

            if policy.payment_link_id != self.payment_link_id:
                errors["access_policy"] = (
                    "The access policy must belong to the selected payment link."
                )

            if (
                policy.organization_id is not None
                and policy.organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the access policy owner."
                )

            if policy.context_id != self.context_id:
                errors["context_id"] = (
                    "The context must match the access policy context."
                )

            if not policy.token_required and (
                policy.access_mode != policy.AccessMode.TOKEN
            ):
                errors["access_policy"] = (
                    "The access policy must require token-based access."
                )

        if self.payment_link_id:
            link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )

            if (
                link_organization_id is not None
                and link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

            link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )

            if link_context_id != self.context_id:
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if self.status not in self.Status.values:
            errors["status"] = "Unsupported payment link access token status."

        if not self.token_hash:
            errors["token_hash"] = "A token digest is required."

        if self.token_hash and len(self.token_hash) != 64:
            errors["token_hash"] = (
                "The token digest must be a 64-character SHA-256 hexadecimal value."
            )
        elif self.token_hash:
            try:
                int(self.token_hash, 16)
            except ValueError:
                errors["token_hash"] = (
                    "The token digest must contain valid hexadecimal characters."
                )

        if not self.token_prefix or not self.token_prefix.strip():
            errors["token_prefix"] = "A token prefix is required."

        if self.max_uses is not None:
            if self.max_uses < 1:
                errors["max_uses"] = "The maximum number of uses must be positive."

            if self.usage_count > self.max_uses:
                errors["usage_count"] = (
                    "Token usage cannot exceed its maximum permitted uses."
                )

        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = (
                "A revoked token must have a revocation timestamp."
            )

        if self.status != self.Status.REVOKED and self.revoked_at is not None:
            errors["revoked_at"] = (
                "Only revoked tokens may have a revocation timestamp."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Access token metadata must be provided as a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @staticmethod
    def hash_token(raw_token: str) -> str:
        """
        Return the SHA-256 digest of a plaintext access token.

        Access tokens must be generated with sufficient cryptographic
        randomness. Plaintext tokens must never be persisted.
        """
        if not isinstance(raw_token, str):
            raise TypeError("The access token must be a string.")

        if not raw_token:
            raise ValueError("The access token cannot be empty.")

        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def generate_token(cls, *, length: int = 32) -> str:
        """
        Generate a cryptographically secure URL-safe access token.

        The returned plaintext value should be delivered to the intended
        recipient and must not be stored in the database.
        """
        if not isinstance(length, int) or isinstance(length, bool):
            raise TypeError("Token length must be an integer.")

        if length < 16 or length > 128:
            raise ValueError("Token length must be between 16 and 128 bytes.")

        return secrets.token_urlsafe(length)

    def set_token(self, raw_token: str) -> None:
        """Hash and assign a plaintext token without storing the raw value."""
        if not isinstance(raw_token, str):
            raise TypeError("The access token must be a string.")

        if not raw_token:
            raise ValueError("The access token cannot be empty.")

        self.token_hash = self.hash_token(raw_token)
        self.token_prefix = raw_token[:16]

    def verify_token(self, raw_token: str) -> bool:
        """Verify a supplied plaintext token against its stored digest."""
        if not isinstance(raw_token, str) or not raw_token:
            return False

        if not self.token_hash:
            return False

        candidate_hash = self.hash_token(raw_token)

        return secrets.compare_digest(candidate_hash, self.token_hash)

    @property
    def is_expired(self) -> bool:
        """Return whether the token has passed its expiration date."""
        return (
            self.expires_at is not None
            and self.expires_at <= timezone.now()
        ) or self.status == self.Status.EXPIRED

    @property
    def is_exhausted(self) -> bool:
        """Return whether the token has reached its permitted usage count."""
        return (
            self.max_uses is not None
            and self.usage_count >= self.max_uses
        ) or self.status == self.Status.EXHAUSTED

    @property
    def is_revoked(self) -> bool:
        """Return whether the token has been revoked."""
        return self.status == self.Status.REVOKED

    @property
    def is_valid(self) -> bool:
        """Return whether the token is currently eligible for use."""
        return (
            self.is_enabled
            and self.status == self.Status.ACTIVE
            and not self.is_expired
            and not self.is_exhausted
        )

    @property
    def remaining_uses(self) -> int | None:
        """Return the number of remaining uses, or None for unlimited use."""
        if self.max_uses is None:
            return None

        return max(self.max_uses - self.usage_count, 0)

    def revoke(self, *, save: bool = True) -> None:
        """Revoke the token without deleting its audit-relevant record."""
        self.status = self.Status.REVOKED
        self.is_enabled = False
        self.revoked_at = timezone.now()

        if save:
            self.save(
                update_fields=[
                    "status",
                    "is_enabled",
                    "revoked_at",
                    "updated_at",
                ]
            )

    def enable(self, *, save: bool = True) -> None:
        """Enable a token that has not been revoked, expired, or exhausted."""
        if self.is_revoked:
            raise ValidationError(
                {"status": "A revoked token cannot be re-enabled."}
            )

        if self.is_expired:
            raise ValidationError(
                {"status": "An expired token cannot be re-enabled."}
            )

        if self.is_exhausted:
            raise ValidationError(
                {"status": "An exhausted token cannot be re-enabled."}
            )

        self.status = self.Status.ACTIVE
        self.is_enabled = True

        if save:
            self.full_clean()
            self.save(update_fields=["status", "is_enabled", "updated_at"])

    def mark_used(
        self,
        *,
        at: Any = None,
        save: bool = True,
    ) -> None:
        """
        Record a successful token use.

        The database row is locked when persisting the usage update to reduce
        the risk of concurrent requests exceeding the configured use limit.
        """
        if not self.is_valid:
            raise ValidationError(
                {"status": "This access token is not currently valid."}
            )

        used_at = at or timezone.now()

        if not save:
            if self.max_uses is not None and self.usage_count >= self.max_uses:
                raise ValidationError(
                    {"usage_count": "The token has reached its usage limit."}
                )

            self.usage_count += 1
            self.last_used_at = used_at

            if self.max_uses is not None and self.usage_count >= self.max_uses:
                self.status = self.Status.EXHAUSTED
                self.is_enabled = False

            return

        with transaction.atomic():
            locked = type(self).objects.select_for_update().get(pk=self.pk)

            if not locked.is_valid:
                raise ValidationError(
                    {"status": "This access token is not currently valid."}
                )

            locked.usage_count += 1
            locked.last_used_at = used_at

            if (
                locked.max_uses is not None
                and locked.usage_count >= locked.max_uses
            ):
                locked.status = self.Status.EXHAUSTED
                locked.is_enabled = False

            locked.save(
                update_fields=[
                    "usage_count",
                    "last_used_at",
                    "status",
                    "is_enabled",
                    "updated_at",
                ]
            )

            self.usage_count = locked.usage_count
            self.last_used_at = locked.last_used_at
            self.status = locked.status
            self.is_enabled = locked.is_enabled
            self.updated_at = locked.updated_at

    def expire(self, *, save: bool = True) -> None:
        """Mark the token as expired and disable further use."""
        self.status = self.Status.EXPIRED
        self.is_enabled = False

        if save:
            self.save(update_fields=["status", "is_enabled", "updated_at"])

    def get_safe_details(self) -> dict[str, Any]:
        """
        Return a non-secret representation suitable for administrative use.

        The token digest is deliberately excluded.
        """
        return {
            "id": str(self.pk),
            "payment_link_id": str(self.payment_link_id),
            "access_policy_id": str(self.access_policy_id),
            "name": self.name,
            "token_prefix": self.token_prefix,
            "status": self.status,
            "is_enabled": self.is_enabled,
            "is_valid": self.is_valid,
            "is_expired": self.is_expired,
            "is_exhausted": self.is_exhausted,
            "expires_at": self.expires_at,
            "max_uses": self.max_uses,
            "usage_count": self.usage_count,
            "remaining_uses": self.remaining_uses,
            "last_used_at": self.last_used_at,
            "revoked_at": self.revoked_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }