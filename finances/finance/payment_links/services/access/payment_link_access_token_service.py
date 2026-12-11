from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)
from core.finance.payment_links.selectors.access.payment_link_access_token_selector import (
    PaymentLinkAccessTokenSelector,
)


class PaymentLinkAccessTokenService:
    """
    Manage payment-link access token issuance, validation, lifecycle,
    usage tracking, and administrative operations.

    Plaintext credentials are returned only when a token is issued or
    rotated. Only their SHA-256 digests are persisted. Callers are
    responsible for securely delivering and handling plaintext tokens.
    """

    DEFAULT_TOKEN_LENGTH = 32
    MIN_TOKEN_LENGTH = 16
    MAX_TOKEN_LENGTH = 128

    @classmethod
    @transaction.atomic
    def issue_token(
        cls,
        *,
        payment_link: Any,
        access_policy: Any,
        organization_id: UUID | str,
        context_id: UUID | str | None = None,
        created_by_id: UUID | str | None = None,
        name: str = "",
        description: str = "",
        expires_at: Any = None,
        max_uses: int | None = None,
        metadata: dict[str, Any] | None = None,
        internal_notes: str = "",
        raw_token: str | None = None,
        token_length: int = DEFAULT_TOKEN_LENGTH,
    ) -> tuple[PaymentLinkAccessToken, str]:
        """
        Issue and persist a new access token.

        Returns the persisted token and its plaintext credential. The
        plaintext value is not stored and cannot be recovered later.
        """
        if payment_link is None or getattr(payment_link, "pk", None) is None:
            raise ValidationError(
                {"payment_link": "A saved payment link is required."}
            )

        if access_policy is None or getattr(access_policy, "pk", None) is None:
            raise ValidationError(
                {"access_policy": "A saved access policy is required."}
            )

        if access_policy.payment_link_id != payment_link.pk:
            raise ValidationError(
                {
                    "access_policy": (
                        "The access policy must belong to the selected payment link."
                    )
                }
            )

        link_organization_id = getattr(payment_link, "organization_id", None)
        if (
            link_organization_id is not None
            and str(link_organization_id) != str(organization_id)
        ):
            raise ValidationError(
                {"organization_id": "The organization must own the payment link."}
            )

        link_context_id = getattr(payment_link, "context_id", None)
        if str(link_context_id) if link_context_id is not None else None != (
            str(context_id) if context_id is not None else None
        ):
            raise ValidationError(
                {"context_id": "The context must match the payment link context."}
            )

        policy_organization_id = getattr(access_policy, "organization_id", None)
        if (
            policy_organization_id is not None
            and str(policy_organization_id) != str(organization_id)
        ):
            raise ValidationError(
                {"organization_id": "The organization must own the access policy."}
            )

        policy_context_id = getattr(access_policy, "context_id", None)
        if str(policy_context_id) if policy_context_id is not None else None != (
            str(context_id) if context_id is not None else None
        ):
            raise ValidationError(
                {"context_id": "The context must match the access policy context."}
            )

        token_required = getattr(access_policy, "token_required", False)
        access_mode = getattr(access_policy, "access_mode", None)
        token_access_mode = getattr(
            getattr(access_policy, "AccessMode", None),
            "TOKEN",
            "token",
        )

        if not token_required and access_mode != token_access_mode:
            raise ValidationError(
                {
                    "access_policy": (
                        "The access policy must require token-based access."
                    )
                }
            )

        if metadata is not None and not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Token metadata must be provided as a dictionary."}
            )

        if max_uses is not None:
            if isinstance(max_uses, bool) or not isinstance(max_uses, int):
                raise ValidationError(
                    {"max_uses": "The maximum number of uses must be an integer."}
                )
            if max_uses < 1:
                raise ValidationError(
                    {"max_uses": "The maximum number of uses must be positive."}
                )

        if expires_at is not None and expires_at <= timezone.now():
            raise ValidationError(
                {"expires_at": "The expiration date must be in the future."}
            )

        plaintext_token = (
            raw_token
            if raw_token is not None
            else PaymentLinkAccessToken.generate_token(length=token_length)
        )

        if not isinstance(plaintext_token, str) or not plaintext_token:
            raise ValidationError(
                {"token": "A non-empty plaintext token is required."}
            )

        token = PaymentLinkAccessToken(
            payment_link=payment_link,
            access_policy=access_policy,
            organization_id=organization_id,
            context_id=context_id,
            created_by_id=created_by_id,
            name=name,
            description=description,
            expires_at=expires_at,
            max_uses=max_uses,
            metadata=metadata or {},
            internal_notes=internal_notes,
        )
        token.set_token(plaintext_token)
        token.full_clean()

        try:
            token.save()
        except IntegrityError:
            raise

        return token, plaintext_token

    @classmethod
    def create_token(cls, **kwargs: Any) -> tuple[PaymentLinkAccessToken, str]:
        """Convenience alias for issuing a token."""
        return cls.issue_token(**kwargs)

    @classmethod
    def get_by_id(
        cls,
        token_id: UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken | None:
        return PaymentLinkAccessTokenSelector.get_by_id(
            token_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_hash(
        cls,
        token_hash: str,
        *,
        organization_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken | None:
        """Retrieve a token by its SHA-256 digest, never by plaintext."""
        if not token_hash:
            return None

        return PaymentLinkAccessTokenSelector.get_by_token_hash(
            token_hash,
            organization_id=organization_id,
        )

    @classmethod
    def get_by_prefix(
        cls,
        token_prefix: str,
        *,
        organization_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return PaymentLinkAccessTokenSelector.get_by_prefix(
            token_prefix,
            organization_id=organization_id,
        )

    @classmethod
    def get_for_validation(
        cls,
        raw_token: str,
        *,
        organization_id: UUID | str | None = None,
        now: Any = None,
    ) -> PaymentLinkAccessToken | None:
        """
        Retrieve a currently eligible token and verify its plaintext value.

        Invalid, expired, disabled, revoked, and exhausted tokens return None.
        """
        if not isinstance(raw_token, str) or not raw_token:
            return None

        token_hash = PaymentLinkAccessToken.hash_token(raw_token)
        token = PaymentLinkAccessTokenSelector.get_for_validation(
            token_hash,
            organization_id=organization_id,
            now=now,
        )

        if token is None or not token.verify_token(raw_token):
            return None

        return token

    @classmethod
    def validate_token(
        cls,
        raw_token: str,
        *,
        organization_id: UUID | str | None = None,
        now: Any = None,
    ) -> dict[str, Any]:
        """
        Validate a plaintext credential without exposing its stored digest.

        The returned token is suitable for subsequent policy checks and
        usage recording. This method does not increment the usage count.
        """
        token = cls.get_for_validation(
            raw_token,
            organization_id=organization_id,
            now=now,
        )

        if token is None:
            return {
                "valid": False,
                "token": None,
                "reason": "invalid_or_unavailable",
            }

        return {
            "valid": True,
            "token": token,
            "reason": None,
        }

    @classmethod
    def list_tokens(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        access_policy_id: UUID | str | None = None,
        status: str | None = None,
        enabled: bool | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        """Return tokens filtered by the supplied administrative scope."""
        queryset = PaymentLinkAccessTokenSelector.get_queryset()

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if access_policy_id is not None:
            queryset = queryset.filter(access_policy_id=access_policy_id)

        if status is not None:
            if status not in PaymentLinkAccessToken.Status.values:
                raise ValueError(f"Unsupported access token status: {status}")
            queryset = queryset.filter(status=status)

        if enabled is not None:
            queryset = queryset.filter(is_enabled=enabled)

        return queryset

    @classmethod
    def search(
        cls,
        term: str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return PaymentLinkAccessTokenSelector.search(
            term,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_active_tokens(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        now: Any = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return PaymentLinkAccessTokenSelector.get_active(
            organization_id=organization_id,
            context_id=context_id,
            now=now,
        )

    @classmethod
    def get_usage_statistics(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> dict[str, int]:
        return PaymentLinkAccessTokenSelector.get_usage_statistics(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def record_use(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        at: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        """Record a successful use using the model's row-locking operation."""
        if isinstance(token, PaymentLinkAccessToken):
            token_id = token.pk
        else:
            token_id = token

        current = PaymentLinkAccessTokenSelector.get_by_id(
            token_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current is None:
            raise PaymentLinkAccessToken.DoesNotExist(
                "The requested payment link access token does not exist."
            )

        current.mark_used(at=at, save=True)
        current.refresh_from_db()
        return current

    @classmethod
    @transaction.atomic
    def revoke_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current.status == PaymentLinkAccessToken.Status.REVOKED:
            return current

        current.revoke(save=True)
        current.refresh_from_db()
        return current

    @classmethod
    @transaction.atomic
    def enable_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        current.enable(save=True)
        current.refresh_from_db()
        return current

    @classmethod
    @transaction.atomic
    def disable_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current.status in {
            PaymentLinkAccessToken.Status.REVOKED,
            PaymentLinkAccessToken.Status.EXPIRED,
            PaymentLinkAccessToken.Status.EXHAUSTED,
        }:
            raise ValidationError(
                {"status": "A terminal access token cannot be disabled this way."}
            )

        current.is_enabled = False
        current.save(update_fields=["is_enabled", "updated_at"])
        return current

    @classmethod
    @transaction.atomic
    def expire_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current.status != PaymentLinkAccessToken.Status.EXPIRED:
            current.expire(save=True)

        current.refresh_from_db()
        return current

    @classmethod
    @transaction.atomic
    def update_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        name: str | None = None,
        description: str | None = None,
        expires_at: Any = None,
        update_expiration: bool = False,
        max_uses: int | None = None,
        update_max_uses: bool = False,
        metadata: dict[str, Any] | None = None,
        internal_notes: str | None = None,
    ) -> PaymentLinkAccessToken:
        """Update editable administrative fields without changing credentials."""
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        if name is not None:
            current.name = name

        if description is not None:
            current.description = description

        if update_expiration:
            current.expires_at = expires_at

        if update_max_uses:
            current.max_uses = max_uses

        if metadata is not None:
            if not isinstance(metadata, dict):
                raise ValidationError(
                    {"metadata": "Token metadata must be a dictionary."}
                )
            current.metadata = metadata

        if internal_notes is not None:
            current.internal_notes = internal_notes

        current.full_clean()
        current.save()
        return current

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        metadata: dict[str, Any],
        *,
        merge: bool = False,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Token metadata must be a dictionary."}
            )

        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        current.metadata = (
            {**current.metadata, **metadata}
            if merge
            else metadata
        )
        current.full_clean()
        current.save(update_fields=["metadata", "updated_at"])
        return current

    @classmethod
    @transaction.atomic
    def rotate_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        raw_token: str | None = None,
        token_length: int = DEFAULT_TOKEN_LENGTH,
        name: str | None = None,
        expires_at: Any = None,
        update_expiration: bool = False,
        max_uses: int | None = None,
        update_max_uses: bool = False,
    ) -> tuple[PaymentLinkAccessToken, str]:
        """
        Revoke an existing credential and issue its replacement atomically.

        The replacement retains the original payment link, policy, tenant
        scope, creator, and administrative metadata unless overridden.
        """
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current.is_revoked:
            raise ValidationError(
                {"status": "A revoked token cannot be rotated."}
            )

        if current.is_expired or current.is_exhausted:
            raise ValidationError(
                {"status": "An expired or exhausted token cannot be rotated."}
            )

        replacement_expiration = (
            expires_at if update_expiration else current.expires_at
        )
        replacement_max_uses = (
            max_uses if update_max_uses else current.max_uses
        )

        current.revoke(save=True)

        replacement, plaintext = cls.issue_token(
            payment_link=current.payment_link,
            access_policy=current.access_policy,
            organization_id=current.organization_id,
            context_id=current.context_id,
            created_by_id=current.created_by_id,
            name=name if name is not None else current.name,
            description=current.description,
            expires_at=replacement_expiration,
            max_uses=replacement_max_uses,
            metadata=current.metadata,
            internal_notes=current.internal_notes,
            raw_token=raw_token,
            token_length=token_length,
        )

        return replacement, plaintext

    @classmethod
    @transaction.atomic
    def bulk_expire_due_tokens(
        cls,
        *,
        now: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> int:
        """Mark all currently enabled tokens past their expiration date."""
        current_time = now or timezone.now()
        queryset = PaymentLinkAccessTokenSelector.get_requiring_expiration(
            now=current_time,
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.update(
            status=PaymentLinkAccessToken.Status.EXPIRED,
            is_enabled=False,
            updated_at=current_time,
        )

    @classmethod
    @transaction.atomic
    def bulk_mark_exhausted_tokens(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> int:
        """Synchronize status for active tokens that have reached their limit."""
        queryset = (
            PaymentLinkAccessTokenSelector.get_requiring_exhaustion_update(
                organization_id=organization_id,
                context_id=context_id,
            )
        )

        return queryset.update(
            status=PaymentLinkAccessToken.Status.EXHAUSTED,
            is_enabled=False,
            updated_at=timezone.now(),
        )

    @classmethod
    def get_expiring_tokens(
        cls,
        *,
        within: timedelta = timedelta(days=7),
        now: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return PaymentLinkAccessTokenSelector.get_expiring(
            within=within,
            now=now,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_requiring_revocation_review(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return PaymentLinkAccessTokenSelector.get_requiring_revocation_review(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_safe_details(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> dict[str, Any]:
        current = cls._get_required_token(
            token,
            organization_id=organization_id,
            context_id=context_id,
        )
        return current.get_safe_details()

    @classmethod
    def _get_required_token(
        cls,
        token: PaymentLinkAccessToken | UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken:
        if isinstance(token, PaymentLinkAccessToken):
            token_id = token.pk
        else:
            token_id = token

        current = PaymentLinkAccessTokenSelector.get_by_id(
            token_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if current is None:
            raise PaymentLinkAccessToken.DoesNotExist(
                "The requested payment link access token does not exist."
            )

        return current