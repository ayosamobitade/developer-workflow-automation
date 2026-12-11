from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Iterable

from django.db.models import F, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)


class PaymentLinkAccessPolicySelector:
    """
    Read-oriented query interface for payment link access policies.

    Centralizes policy retrieval, tenant scoping, effective-date filtering,
    access-mode filtering, and configuration searches.
    """

    @staticmethod
    def get_queryset(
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
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if access_mode is not None:
            queryset = queryset.filter(access_mode=access_mode)

        if is_enabled is not None:
            queryset = queryset.filter(is_enabled=is_enabled)

        return queryset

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

    @classmethod
    def get_by_id(
        cls,
        policy_id: uuid.UUID | str,
        *,
        include_payment_link: bool = True,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(policy_id):
            return None

        return (
            cls.get_queryset(include_payment_link=include_payment_link)
            .filter(pk=policy_id)
            .first()
        )

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(payment_link_id):
            return None

        return (
            cls.get_queryset(include_payment_link=include_payment_link)
            .filter(payment_link_id=payment_link_id)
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
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(payment_link_id__in=valid_ids)

    @classmethod
    def get_for_organization(
        cls,
        organization_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(organization_id):
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(organization_id=organization_id)

    @classmethod
    def get_for_context(
        cls,
        context_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(context_id):
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(context_id=context_id)

    @classmethod
    def get_for_organization_and_context(
        cls,
        organization_id: uuid.UUID | str,
        context_id: uuid.UUID | str | None,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        if not cls._is_valid_uuid(organization_id):
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(organization_id=organization_id)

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

        return (
            cls.get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
                context_id=context_id,
                status=PaymentLinkAccessPolicy.Status.ACTIVE,
                is_enabled=True,
            )
            .filter(
                Q(starts_at__isnull=True) | Q(starts_at__lte=now),
                Q(expires_at__isnull=True) | Q(expires_at__gt=now),
            )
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
        """Return enabled policies that are currently within their date window."""
        now = at or timezone.now()

        return (
            cls.get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
                context_id=context_id,
                is_enabled=True,
            )
            .filter(
                status=PaymentLinkAccessPolicy.Status.ACTIVE,
                Q(starts_at__isnull=True) | Q(starts_at__lte=now),
                Q(expires_at__isnull=True) | Q(expires_at__gt=now),
            )
        )

    @classmethod
    def get_inactive(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(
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
        return cls.get_queryset(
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

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.filter(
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

        return cls.get_queryset(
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
            return cls.get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
                context_id=context_id,
            ).none()

        return cls.get_queryset(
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
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
            access_mode=access_mode,
        )

    @classmethod
    def get_public(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            restrict_domains=True,
        ).exclude(allowed_domains=[])

    @classmethod
    def get_ip_restricted(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            restrict_ip_addresses=True,
        ).exclude(allowed_ip_addresses=[])

    @classmethod
    def get_rate_limited(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(max_active_tokens__isnull=True)

    @classmethod
    def get_allowing_embedded_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(**filters).filter(allow_embedded_access=True)

    @classmethod
    def get_allowing_api_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(**filters).filter(allow_api_access=True)

    @classmethod
    def get_allowing_public_access(
        cls,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(**filters).filter(allow_public_access=True)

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
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        return cls.get_queryset(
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
        queryset = cls.get_queryset(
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
        queryset = cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
        return cls.get_queryset(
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
            organization_id=organization_id,
        ).count()

    @classmethod
    def count_for_context(
        cls,
        context_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(context_id):
            return 0

        return PaymentLinkAccessPolicy.objects.filter(
            context_id=context_id,
        ).count()

    @classmethod
    def count_by_status(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls.get_queryset(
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
        queryset = cls.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return {
            access_mode: queryset.filter(
                access_mode=access_mode,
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

        return cls.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            is_enabled=True,
            starts_at__lte=now,
        ).filter(
            Q(status=PaymentLinkAccessPolicy.Status.SCHEDULED)
            | Q(status=PaymentLinkAccessPolicy.Status.ACTIVE)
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

        return cls.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        ).exclude(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
        ).filter(expires_at__lte=now)

    @classmethod
    def get_needing_activation_or_expiration(
        cls,
        *,
        at: datetime | None = None,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        now = at or timezone.now()

        queryset = cls.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.filter(
            Q(
                is_enabled=True,
                starts_at__lte=now,
                status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            )
            | Q(
                expires_at__lte=now,
            ).exclude(status=PaymentLinkAccessPolicy.Status.EXPIRED)
        )

    @classmethod
    def get_with_payment_link(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        context_id: uuid.UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessPolicy]:
        return cls.get_queryset(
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
            return cls.get_queryset(
                include_payment_link=include_payment_link,
            ).none()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
        )

        return queryset.filter(payment_link__slug=slug.strip())

    @classmethod
    def get_for_payment_link_public_id(
        cls,
        public_id: uuid.UUID | str,
        *,
        organization_id: uuid.UUID | str | None = None,
        include_payment_link: bool = True,
    ) -> PaymentLinkAccessPolicy | None:
        if not cls._is_valid_uuid(public_id):
            return None

        return (
            cls.get_queryset(
                include_payment_link=include_payment_link,
                organization_id=organization_id,
            )
            .filter(payment_link__public_id=public_id)
            .first()
        )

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
        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        )

        requirements = Q()

        if password:
            requirements |= Q(password_required=True) | Q(
                access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            )

        if token:
            requirements |= Q(token_required=True) | Q(
                access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            )

        if authentication:
            requirements |= Q(require_authentication=True) | Q(
                access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
            )

        if domains:
            requirements |= Q(restrict_domains=True)

        if ip_addresses:
            requirements |= Q(restrict_ip_addresses=True)

        if not any(
            (password, token, authentication, domains, ip_addresses)
        ):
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
        return cls.get_queryset(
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
        return cls.get_queryset(
            include_payment_link=include_payment_link,
            organization_id=organization_id,
            context_id=context_id,
        ).order_by(
            F("starts_at").asc(nulls_last=True),
            "-created_at",
        )