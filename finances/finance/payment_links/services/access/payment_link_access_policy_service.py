from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Iterable

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)


class PaymentLinkAccessPolicyService:
    """
    Application service for managing payment link access policies.

    The service coordinates policy creation, retrieval, configuration changes,
    lifecycle transitions, and access-requirement checks.

    Mutating operations use database transactions and row-level locking where
    an existing policy is being changed. Passwords are always passed through
    the model's hashing methods and are never returned by this service.
    """

    CREATE_FIELDS = {
        "name",
        "description",
        "status",
        "access_mode",
        "is_enabled",
        "require_authentication",
        "allow_public_access",
        "allow_embedded_access",
        "allow_api_access",
        "password_required",
        "password_max_attempts",
        "password_lockout_minutes",
        "token_required",
        "allow_multiple_tokens",
        "token_expiration_required",
        "max_active_tokens",
        "restrict_domains",
        "allowed_domains",
        "restrict_ip_addresses",
        "allowed_ip_addresses",
        "enable_rate_limiting",
        "rate_limit_max_attempts",
        "rate_limit_window_seconds",
        "rate_limit_lockout_seconds",
        "enable_suspicious_access_detection",
        "block_suspicious_access",
        "starts_at",
        "expires_at",
        "metadata",
        "internal_notes",
    }

    UPDATABLE_FIELDS = CREATE_FIELDS - {
        "status",
        "is_enabled",
    }

    CONFIGURATION_FIELDS = {
        "access_mode",
        "require_authentication",
        "allow_public_access",
        "allow_embedded_access",
        "allow_api_access",
        "password_required",
        "password_max_attempts",
        "password_lockout_minutes",
        "token_required",
        "allow_multiple_tokens",
        "token_expiration_required",
        "max_active_tokens",
        "restrict_domains",
        "allowed_domains",
        "restrict_ip_addresses",
        "allowed_ip_addresses",
        "enable_rate_limiting",
        "rate_limit_max_attempts",
        "rate_limit_window_seconds",
        "rate_limit_lockout_seconds",
        "enable_suspicious_access_detection",
        "block_suspicious_access",
        "starts_at",
        "expires_at",
        "metadata",
        "internal_notes",
        "name",
        "description",
    }

    @staticmethod
    def _is_valid_uuid(value: Any) -> bool:
        if isinstance(value, uuid.UUID):
            return True

        if not isinstance(value, str):
            return False

        try:
            uuid.UUID(value)
        except (ValueError, TypeError, AttributeError):
            return False

        return True

    @staticmethod
    def _validate_uuid(
        value: uuid.UUID | str,
        *,
        field_name: str,
    ) -> uuid.UUID:
        if isinstance(value, uuid.UUID):
            return value

        if not isinstance(value, str):
            raise ValidationError(
                {field_name: "A valid UUID is required."}
            )

        try:
            return uuid.UUID(value)
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError(
                {field_name: "A valid UUID is required."}
            ) from exc

    @staticmethod
    def _validate_fields(
        data: dict[str, Any],
        *,
        allowed_fields: set[str],
    ) -> None:
        if not isinstance(data, dict):
            raise ValidationError(
                {"__all__": "The supplied data must be a dictionary."}
            )

        unsupported = set(data) - allowed_fields

        if unsupported:
            raise ValidationError(
                {
                    "__all__": (
                        "Unsupported fields: "
                        + ", ".join(sorted(unsupported))
                    )
                }
            )

    @staticmethod
    def _lock_policy(
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        if not PaymentLinkAccessPolicyService._is_valid_uuid(policy_id):
            raise PaymentLinkAccessPolicy.DoesNotExist(
                "The access policy does not exist."
            )

        queryset = PaymentLinkAccessPolicy.objects.select_for_update().select_related(
            "payment_link"
        )

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        policy = queryset.filter(pk=policy_id).first()

        if policy is None:
            raise PaymentLinkAccessPolicy.DoesNotExist(
                "The access policy does not exist."
            )

        return policy

    @staticmethod
    def _get_queryset(
        *,
        include_payment_link: bool = False,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        status: str | None = None,
        access_mode: str | None = None,
        is_enabled: bool | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        queryset = PaymentLinkAccessPolicy.objects.all()

        if include_payment_link:
            queryset = queryset.select_related("payment_link")

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if access_mode is not None:
            queryset = queryset.filter(access_mode=access_mode)

        if is_enabled is not None:
            queryset = queryset.filter(is_enabled=is_enabled)

        return queryset

    @classmethod
    def get_queryset(
        cls,
        *,
        include_payment_link: bool = False,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        status: str | None = None,
        access_mode: str | None = None,
        is_enabled: bool | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        """Return policies matching the supplied optional filters."""
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            status=status,
            access_mode=access_mode,
            is_enabled=is_enabled,
        )

    @classmethod
    def get_by_id(
        cls,
        policy_id: uuid.UUID | str,
        *,
        include_payment_link: bool = True,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(policy_id):
            return None

        return (
            cls._get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
                context_id=context_id,
            )
            .filter(pk=policy_id)
            .first()
        )

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
        organization_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(payment_link_id):
            return None

        return (
            cls._get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
            )
            .filter(payment_link_id=payment_link_id)
            .first()
        )

    @classmethod
    def get_by_payment_link_public_id(
        cls,
        public_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        include_payment_link: bool = True,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(public_id):
            return None

        return (
            cls._get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
            )
            .filter(payment_link__public_id=public_id)
            .first()
        )

    @classmethod
    def get_for_payment_links(
        cls,
        payment_link_ids: Iterable[uuid.UUID | str],
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        valid_ids = [
            value
            for value in payment_link_ids
            if cls._is_valid_uuid(value)
        ]

        if not valid_ids:
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link
        ).filter(payment_link_id__in=valid_ids)

    @classmethod
    def get_for_organization(
        cls,
        organization_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(organization_id):
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
        )

    @classmethod
    def get_for_context(
        cls,
        context_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(context_id):
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            context_id=context_id,
        )

    @classmethod
    def get_for_organization_and_context(
        cls,
        organization_id: uuid.UUID | str,
        context_id: uuid.UUID | str | None,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(organization_id):
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        queryset = cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
        )

        if context_id is None:
            return queryset.filter(context_id__isnull=True)

        if not cls._is_valid_uuid(context_id):
            return queryset.none()

        return queryset.filter(context_id=context_id)

    @classmethod
    def get_active(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        at: datetime | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
        ).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(expires_at__isnull=True) | Q(expires_at__gt=now),
        )

    @classmethod
    def get_effective(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        at: datetime | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        """Return enabled policies currently within their effective date window."""
        now = at or timezone.now()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=True,
        ).filter(
            status=PaymentLinkAccessPolicy.Status.ACTIVE
        ).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(expires_at__isnull=True) | Q(expires_at__gt=now),
        )

    @classmethod
    def get_inactive(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            is_enabled=False,
        )

    @classmethod
    def get_disabled(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.DISABLED,
        )

    @classmethod
    def get_scheduled(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        at: datetime | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(status=PaymentLinkAccessPolicy.Status.SCHEDULED)
            | Q(
                status=PaymentLinkAccessPolicy.Status.ACTIVE,
                starts_at__gt=now,
            )
        )

    @classmethod
    def get_expired(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        at: datetime | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(status=PaymentLinkAccessPolicy.Status.EXPIRED)
            | Q(expires_at__lte=now)
        )

    @classmethod
    def get_expiring(
        cls,
        *,
        within: datetime,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        if within <= now:
            return cls._get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
                context_id=context_id,
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            expires_at__gt=now,
            expires_at__lte=within,
        )

    @classmethod
    def get_by_access_mode(
        cls,
        access_mode: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if access_mode not in PaymentLinkAccessPolicy.AccessMode.values:
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            access_mode=access_mode,
        )

    @classmethod
    def get_public(cls, **filters: Any) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            **filters,
        )

    @classmethod
    def get_token_protected(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.TOKEN,
            **filters,
        )

    @classmethod
    def get_password_protected(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            **filters,
        )

    @classmethod
    def get_authenticated(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
            **filters,
        )

    @classmethod
    def get_restricted(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.RESTRICTED,
            **filters,
        )

    @classmethod
    def get_requiring_authentication(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(require_authentication=True)
            | Q(access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED)
        )

    @classmethod
    def get_requiring_password(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(password_required=True)
            | Q(access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD)
        )

    @classmethod
    def get_requiring_token(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(token_required=True)
            | Q(access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN)
        )

    @classmethod
    def get_domain_restricted(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            restrict_domains=True
        ).exclude(
            allowed_domains=[]
        )

    @classmethod
    def get_ip_restricted(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            restrict_ip_addresses=True
        ).exclude(
            allowed_ip_addresses=[]
        )

    @classmethod
    def get_rate_limited(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(enable_rate_limiting=True)

    @classmethod
    def get_with_suspicious_access_detection(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(enable_suspicious_access_detection=True)

    @classmethod
    def get_blocking_suspicious_access(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(block_suspicious_access=True)

    @classmethod
    def get_with_multiple_tokens(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(allow_multiple_tokens=True)

    @classmethod
    def get_with_token_expiration_required(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(token_expiration_required=True)

    @classmethod
    def get_with_token_limit(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(max_active_tokens__isnull=False)

    @classmethod
    def get_without_token_limit(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(max_active_tokens__isnull=True)

    @classmethod
    def get_allowing_embedded_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(**filters).filter(allow_embedded_access=True)

    @classmethod
    def get_allowing_api_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(**filters).filter(allow_api_access=True)

    @classmethod
    def get_allowing_public_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(**filters).filter(allow_public_access=True)

    @classmethod
    def get_for_date_range(
        cls,
        start: datetime,
        end: datetime,
        *,
        field: str = "created_at",
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        allowed_fields = {
            "created_at",
            "updated_at",
            "starts_at",
            "expires_at",
            "last_activated_at",
        }

        if field not in allowed_fields or start > end:
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            **{
                f"{field}__gte": start,
                f"{field}__lte": end,
            }
        )

    @classmethod
    def get_recent(
        cls,
        *,
        limit: int = 20,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        queryset = cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        )

        if limit <= 0:
            return queryset.none()

        return queryset.order_by("-created_at")[:limit]

    @classmethod
    def search(
        cls,
        query: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        status: str | None = None,
        access_mode: str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        queryset = cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            status=status,
            access_mode=access_mode,
        )

        if not isinstance(query, str) or not query.strip():
            return queryset.none()

        term = query.strip()

        return queryset.filter(
            Q(name__icontains=term)
            | Q(description__icontains=term)
            | Q(internal_notes__icontains=term)
        )

    @classmethod
    def get_with_password_hash(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).exclude(password_hash="")

    @classmethod
    def get_without_password_hash(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(password_hash="")

    @classmethod
    def get_with_metadata(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).exclude(metadata={})

    @classmethod
    def count_for_organization(
        cls,
        organization_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(organization_id):
            return 0

        return PaymentLinkAccessPolicy.objects.filter(
            organization_id=organization_id
        ).count()

    @classmethod
    def count_for_context(
        cls,
        context_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(context_id):
            return 0

        return PaymentLinkAccessPolicy.objects.filter(
            context_id=context_id
        ).count()

    @classmethod
    def count_by_status(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return {
            status: queryset.filter(status=status).count()
            for status in PaymentLinkAccessPolicy.Status.values
        }

    @classmethod
    def count_by_access_mode(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return {
            access_mode: queryset.filter(
                access_mode=access_mode
            ).count()
            for access_mode in PaymentLinkAccessPolicy.AccessMode.values
        }

    @classmethod
    def get_distinct_organization_ids(cls) -> QuerySet:
        return (
            PaymentLinkAccessPolicy.objects.order_by()
            .values_list("organization_id", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_context_ids(cls) -> QuerySet:
        return (
            PaymentLinkAccessPolicy.objects.exclude(context_id__isnull=True)
            .order_by()
            .values_list("context_id", flat=True)
            .distinct()
        )

    @classmethod
    def get_needing_activation(
        cls,
        *,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        return cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            is_enabled=True,
            starts_at__lte=now,
            status__in=[
                PaymentLinkAccessPolicy.Status.SCHEDULED,
                PaymentLinkAccessPolicy.Status.ACTIVE,
            ],
        )

    @classmethod
    def get_needing_expiration(
        cls,
        *,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        return cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).exclude(
            status=PaymentLinkAccessPolicy.Status.EXPIRED
        ).filter(
            expires_at__lte=now
        )

    @classmethod
    def get_needing_activation_or_expiration(
        cls,
        *,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.filter(
            Q(
                is_enabled=True,
                starts_at__lte=now,
                status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            )
            | (
                Q(expires_at__lte=now)
                & ~Q(status=PaymentLinkAccessPolicy.Status.EXPIRED)
            )
        )

    @classmethod
    def get_with_payment_link(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=True,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_for_payment_link_slug(
        cls,
        slug: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        include_payment_link: bool = True,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not isinstance(slug, str) or not slug.strip():
            return cls._get_queryset(
                include_payment_link=include_payment_link
            ).none()

        queryset = cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
        )

        return queryset.filter(payment_link__slug=slug.strip())

    @classmethod
    def get_with_policy_requirements(
        cls,
        *,
        password: bool = False,
        token: bool = False,
        authentication: bool = False,
        domains: bool = False,
        ip_addresses: bool = False,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        queryset = cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        )

        requirements = Q()

        if password:
            requirements |= (
                Q(password_required=True)
                | Q(access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD)
            )

        if token:
            requirements |= (
                Q(token_required=True)
                | Q(access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN)
            )

        if authentication:
            requirements |= (
                Q(require_authentication=True)
                | Q(
                    access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED
                )
            )

        if domains:
            requirements |= Q(restrict_domains=True)

        if ip_addresses:
            requirements |= Q(restrict_ip_addresses=True)

        if not any((password, token, authentication, domains, ip_addresses)):
            return queryset.none()

        return queryset.filter(requirements).distinct()

    @classmethod
    def get_ordered_by_expiration(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).order_by(
            F("expires_at").asc(nulls_last=True),
            "-created_at",
        )

    @classmethod
    def get_ordered_by_activation(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls._get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).order_by(
            F("starts_at").asc(nulls_last=True),
            "-created_at",
        )

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        payment_link_id: uuid.UUID | str,
        organization_id: uuid.UUID | str,
        context_id: uuid.UUID | str | None = None,
        password: str | None = None,
        **data: Any,
    ) -> PaymentLinkAccessPolicy:
        """
        Create and validate the unique access policy for a payment link.

        The payment link is locked while its policy is created to prevent
        concurrent requests from creating competing policies.
        """
        cls._validate_fields(data, allowed_fields=cls.CREATE_FIELDS)

        payment_link_id = cls._validate_uuid(
            payment_link_id,
            field_name="payment_link_id",
        )
        organization_id = cls._validate_uuid(
            organization_id,
            field_name="organization_id",
        )

        if context_id is not None:
            context_id = cls._validate_uuid(
                context_id,
                field_name="context_id",
            )

        from core.finance.payment_links.models.core.payment_link import (
            PaymentLink,
        )

        payment_link = (
            PaymentLink.objects.select_for_update()
            .filter(pk=payment_link_id)
            .first()
        )

        if payment_link is None:
            raise ValidationError(
                {"payment_link_id": "The specified payment link does not exist."}
            )

        if payment_link.organization_id != organization_id:
            raise ValidationError(
                {
                    "organization_id": (
                        "The organization must match the payment link owner."
                    )
                }
            )

        if payment_link.context_id != context_id:
            raise ValidationError(
                {
                    "context_id": (
                        "The context must match the payment link context."
                    )
                }
            )

        if PaymentLinkAccessPolicy.objects.filter(
            payment_link_id=payment_link_id
        ).exists():
            raise ValidationError(
                {
                    "payment_link": (
                        "An access policy already exists for this payment link."
                    )
                }
            )

        policy = PaymentLinkAccessPolicy(
            payment_link=payment_link,
            organization_id=organization_id,
            context_id=context_id,
            **data,
        )

        if password is not None:
            policy.set_password(password)

        policy.full_clean()

        try:
            policy.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_link": (
                        "An access policy already exists for this payment link."
                    )
                }
            ) from exc

        return policy

    @classmethod
    @transaction.atomic
    def update(
        cls,
        policy_id: uuid.UUID | str,
        data: dict[str, Any],
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Update allowed policy configuration fields and validate the result."""
        cls._validate_fields(data, allowed_fields=cls.UPDATABLE_FIELDS)

        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        for field, value in data.items():
            setattr(policy, field, value)

        policy.full_clean()
        policy.save()

        return policy

    @classmethod
    @transaction.atomic
    def activate(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Activate a policy after locking and validating its configuration."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.activate(save=False)
        policy.full_clean()
        policy.save(
            update_fields=[
                "status",
                "is_enabled",
                "last_activated_at",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def disable(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Disable a policy without removing its access configuration."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.disable(save=False)
        policy.save(
            update_fields=[
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def set_password(
        cls,
        policy_id: uuid.UUID | str,
        raw_password: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Set or replace a policy password without persisting plaintext."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.set_password(raw_password)
        policy.full_clean()
        policy.save(
            update_fields=[
                "password_hash",
                "password_required",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def clear_password(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Remove password protection and its stored hash."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.clear_password()
        policy.full_clean()
        policy.save(
            update_fields=[
                "password_hash",
                "password_required",
                "access_mode",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    def verify_password(
        cls,
        policy_id: uuid.UUID | str,
        raw_password: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> bool:
        """
        Verify a password without changing policy state.

        Attempt counting and lockout enforcement belong to the runtime access
        and rate-limiting workflow, not this configuration service.
        """
        policy = cls.get_by_id(
            policy_id,
            include_payment_link=False,
            organization_id=organization_id,
            context_id=context_id,
        )

        if policy is None:
            return False

        return policy.check_password(raw_password)

    @classmethod
    @transaction.atomic
    def set_allowed_domains(
        cls,
        policy_id: uuid.UUID | str,
        domains: list[str],
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Replace the allowed hostname list and enable domain restrictions."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.set_allowed_domains(domains, save=False)
        policy.full_clean()
        policy.save(
            update_fields=[
                "allowed_domains",
                "restrict_domains",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def clear_domain_restrictions(
        cls,
        policy_id: uuid.UUID | str,
        *,
        clear_allowed_domains: bool = True,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Disable domain restrictions, optionally retaining the configured list."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.restrict_domains = False

        if clear_allowed_domains:
            policy.allowed_domains = []

        policy.full_clean()
        policy.save(
            update_fields=[
                "restrict_domains",
                "allowed_domains",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def set_allowed_ip_addresses(
        cls,
        policy_id: uuid.UUID | str,
        addresses: list[str],
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Replace the allowed IP/network list and enable IP restrictions."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.set_allowed_ip_addresses(addresses, save=False)
        policy.full_clean()
        policy.save(
            update_fields=[
                "allowed_ip_addresses",
                "restrict_ip_addresses",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def clear_ip_restrictions(
        cls,
        policy_id: uuid.UUID | str,
        *,
        clear_allowed_ip_addresses: bool = True,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Disable IP restrictions, optionally retaining the configured list."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.restrict_ip_addresses = False

        if clear_allowed_ip_addresses:
            policy.allowed_ip_addresses = []

        policy.full_clean()
        policy.save(
            update_fields=[
                "restrict_ip_addresses",
                "allowed_ip_addresses",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def configure_access(
        cls,
        policy_id: uuid.UUID | str,
        *,
        data: dict[str, Any],
        password: str | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """
        Apply a complete access configuration in one transaction.

        Password values are handled separately from ordinary model fields so
        plaintext credentials cannot accidentally be assigned to the model.
        """
        cls._validate_fields(data, allowed_fields=cls.CONFIGURATION_FIELDS)

        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        for field, value in data.items():
            setattr(policy, field, value)

        if password is not None:
            policy.set_password(password)

        policy.full_clean()
        policy.save()

        return policy

    @classmethod
    @transaction.atomic
    def schedule(
        cls,
        policy_id: uuid.UUID | str,
        *,
        starts_at: datetime,
        expires_at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Schedule a policy for future activation."""
        if not isinstance(starts_at, datetime):
            raise ValidationError(
                {"starts_at": "A valid start date and time is required."}
            )

        if expires_at is not None and not isinstance(expires_at, datetime):
            raise ValidationError(
                {"expires_at": "A valid expiration date and time is required."}
            )

        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.starts_at = starts_at
        policy.expires_at = expires_at
        policy.status = PaymentLinkAccessPolicy.Status.SCHEDULED
        policy.is_enabled = True

        policy.full_clean()
        policy.save(
            update_fields=[
                "starts_at",
                "expires_at",
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def expire(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        at: datetime | None = None,
    ) -> PaymentLinkAccessPolicy:
        """Mark a policy expired and disable it."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        expiration_time = at or timezone.now()

        if policy.expires_at is not None and policy.expires_at > expiration_time:
            raise ValidationError(
                {
                    "expires_at": (
                        "The policy has not reached its expiration time."
                    )
                }
            )

        policy.status = PaymentLinkAccessPolicy.Status.EXPIRED
        policy.is_enabled = False
        policy.save(
            update_fields=[
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        return policy

    @classmethod
    @transaction.atomic
    def process_due_transitions(
        cls,
        *,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        batch_size: int = 100,
    ) -> dict[str, int]:
        """
        Process due policy activations and expirations in bounded batches.

        Expiration takes precedence when a policy's expiration and activation
        timestamps are both due.
        """
        if batch_size <= 0:
            raise ValidationError(
                {"batch_size": "The batch size must be greater than zero."}
            )

        now = at or timezone.now()

        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        due_expirations = list(
            queryset.select_for_update()
            .exclude(status=PaymentLinkAccessPolicy.Status.EXPIRED)
            .filter(expires_at__lte=now)
            .order_by("expires_at")[:batch_size]
        )

        expired_ids = []

        for policy in due_expirations:
            policy.status = PaymentLinkAccessPolicy.Status.EXPIRED
            policy.is_enabled = False
            policy.save(
                update_fields=[
                    "status",
                    "is_enabled",
                    "updated_at",
                ]
            )
            expired_ids.append(policy.pk)

        remaining_capacity = batch_size - len(due_expirations)
        activated_ids = []

        if remaining_capacity > 0:
            due_activations = list(
                queryset.select_for_update()
                .filter(
                    is_enabled=True,
                    starts_at__lte=now,
                    status=PaymentLinkAccessPolicy.Status.SCHEDULED,
                )
                .exclude(pk__in=expired_ids)
                .order_by("starts_at")[:remaining_capacity]
            )

            for policy in due_activations:
                policy.status = PaymentLinkAccessPolicy.Status.ACTIVE
                policy.last_activated_at = now
                policy.save(
                    update_fields=[
                        "status",
                        "last_activated_at",
                        "updated_at",
                    ]
                )
                activated_ids.append(policy.pk)

        return {
            "activated": len(activated_ids),
            "expired": len(expired_ids),
        }

    @classmethod
    @transaction.atomic
    def delete(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> bool:
        """Delete a policy after locking and verifying its tenant scope."""
        policy = cls._lock_policy(
            policy_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        policy.delete()
        return True

    @classmethod
    def allows_domain(
        cls,
        policy_id: uuid.UUID | str,
        domain: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> bool:
        """Check whether a domain is permitted by the selected policy."""
        policy = cls.get_by_id(
            policy_id,
            include_payment_link=False,
            organization_id=organization_id,
            context_id=context_id,
        )

        if policy is None or not policy.is_active:
            return False

        return policy.allows_domain(domain)

    @classmethod
    def allows_ip_address(
        cls,
        policy_id: uuid.UUID | str,
        ip_address: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> bool:
        """Check whether an IP address is permitted by the selected policy."""
        policy = cls.get_by_id(
            policy_id,
            include_payment_link=False,
            organization_id=organization_id,
            context_id=context_id,
        )

        if policy is None or not policy.is_active:
            return False

        return policy.allows_ip_address(ip_address)

    @classmethod
    def get_access_requirements(
        cls,
        policy_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, Any] | None:
        """
        Return the model's non-secret access-requirement summary.

        The password hash, internal notes, and metadata are not included.
        """
        policy = cls.get_by_id(
            policy_id,
            include_payment_link=False,
            organization_id=organization_id,
            context_id=context_id,
        )

        if policy is None:
            return None

        return policy.get_access_requirements()

    @classmethod
    def get_access_requirements_for_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
    ) -> dict[str, Any] | None:
        """Return the access-requirement summary for a payment link."""
        policy = cls.get_by_payment_link(
            payment_link_id,
            include_payment_link=False,
            organization_id=organization_id,
        )

        if policy is None:
            return None

        return policy.get_access_requirements()

    @classmethod
    def is_access_allowed(
        cls,
        policy_id: uuid.UUID | str,
        *,
        domain: str | None = None,
        ip_address: str | None = None,
        is_authenticated: bool = False,
        is_embedded: bool = False,
        is_api: bool = False,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> bool:
        """
        Evaluate configuration-level access conditions.

        This method does not validate passwords or tokens, consume rate-limit
        capacity, or record access attempts. Those operations belong to the
        runtime access workflow.
        """
        policy = cls.get_by_id(
            policy_id,
            include_payment_link=False,
            organization_id=organization_id,
            context_id=context_id,
        )

        if policy is None or not policy.is_active:
            return False

        if is_embedded and not policy.allow_embedded_access:
            return False

        if is_api and not policy.allow_api_access:
            return False

        if not is_authenticated and policy.requires_authentication:
            return False

        if not is_authenticated and not policy.allow_public_access:
            return False

        if policy.requires_password or policy.requires_token:
            return False

        if policy.has_domain_restrictions:
            if domain is None or not policy.allows_domain(domain):
                return False

        if policy.has_ip_restrictions:
            if ip_address is None or not policy.allows_ip_address(ip_address):
                return False

        return True

    @classmethod
    def count_for_organization(
        cls,
        organization_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(organization_id):
            return 0

        return PaymentLinkAccessPolicy.objects.filter(
            organization_id=organization_id
        ).count()

    @classmethod
    def count_for_context(
        cls,
        context_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(context_id):
            return 0

        return PaymentLinkAccessPolicy.objects.filter(
            context_id=context_id
        ).count()

    @classmethod
    def count_by_status(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return {
            status: queryset.filter(status=status).count()
            for status in PaymentLinkAccessPolicy.Status.values
        }

    @classmethod
    def count_by_access_mode(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls._get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return {
            access_mode: queryset.filter(
                access_mode=access_mode
            ).count()
            for access_mode in PaymentLinkAccessPolicy.AccessMode.values
        }