from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)


class PaymentLinkAccessTokenSelector:
    """
    Query and retrieve payment-link access tokens.

    The selector centralizes tenant-scoped filtering, token lifecycle queries,
    usage analysis, and optimized retrieval of related payment-link and
    access-policy records. It does not expose token digests in lookup APIs.
    """

    @staticmethod
    def get_queryset(
        *,
        select_related: bool = True,
        prefetch_related: bool = False,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = PaymentLinkAccessToken.objects.all()

        if select_related:
            queryset = queryset.select_related(
                "payment_link",
                "access_policy",
            )

        if prefetch_related:
            queryset = queryset.prefetch_related(
                "payment_link__access_tokens",
                "access_policy__access_tokens",
            )

        return queryset

    @classmethod
    def get_by_id(
        cls,
        token_id: UUID | str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken | None:
        queryset = cls.get_queryset()

        filters: dict[str, Any] = {"pk": token_id}

        if organization_id is not None:
            filters["organization_id"] = organization_id

        if context_id is not None:
            filters["context_id"] = context_id

        return queryset.filter(**filters).first()

    @classmethod
    def get_by_token_hash(
        cls,
        token_hash: str,
        *,
        organization_id: UUID | str | None = None,
    ) -> PaymentLinkAccessToken | None:
        """
        Retrieve a token by its stored digest.

        Callers should hash the supplied plaintext token before invoking this
        method. Plaintext tokens are never accepted as query parameters here.
        """
        if not token_hash:
            return None

        filters: dict[str, Any] = {"token_hash": token_hash}

        if organization_id is not None:
            filters["organization_id"] = organization_id

        return cls.get_queryset().filter(**filters).first()

    @classmethod
    def get_by_prefix(
        cls,
        token_prefix: str,
        *,
        organization_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        filters: dict[str, Any] = {"token_prefix": token_prefix}

        if organization_id is not None:
            filters["organization_id"] = organization_id

        return cls.get_queryset().filter(**filters)

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: UUID | str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            payment_link_id=payment_link_id,
        )

    @classmethod
    def get_by_access_policy(
        cls,
        access_policy_id: UUID | str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            access_policy_id=access_policy_id,
        )

    @classmethod
    def get_by_organization(
        cls,
        organization_id: UUID | str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            organization_id=organization_id,
        )

    @classmethod
    def get_by_context(
        cls,
        context_id: UUID | str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            context_id=context_id,
        )

    @classmethod
    def get_by_organization_and_context(
        cls,
        organization_id: UUID | str,
        context_id: UUID | str | None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_creator(
        cls,
        created_by_id: UUID | str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset().filter(
            created_by_id=created_by_id,
        )

    @classmethod
    def get_active(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        now: Any = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        current_time = now or timezone.now()

        queryset = cls.get_queryset().filter(
            status=PaymentLinkAccessToken.Status.ACTIVE,
            is_enabled=True,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=current_time)
        ).filter(
            Q(max_uses__isnull=True)
            | Q(usage_count__lt=models_f_expression("max_uses"))
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_valid(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        now: Any = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_active(
            organization_id=organization_id,
            context_id=context_id,
            now=now,
        )

    @classmethod
    def get_disabled(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(is_enabled=False)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_revoked(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(
            status=PaymentLinkAccessToken.Status.REVOKED,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_expired(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        now: Any = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        current_time = now or timezone.now()

        queryset = cls.get_queryset().filter(
            Q(status=PaymentLinkAccessToken.Status.EXPIRED)
            | Q(expires_at__lte=current_time)
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_not_expired(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
        now: Any = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        current_time = now or timezone.now()

        queryset = cls.get_queryset().exclude(
            status=PaymentLinkAccessToken.Status.EXPIRED,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=current_time)
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_exhausted(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(
            Q(status=PaymentLinkAccessToken.Status.EXHAUSTED)
            | (
                Q(max_uses__isnull=False)
                & Q(usage_count__gte=models_f_expression("max_uses"))
            )
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_unlimited(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(max_uses__isnull=True)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_usage_limit(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(max_uses__isnull=False)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_near_usage_limit(
        cls,
        *,
        minimum_remaining_uses: int = 1,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if minimum_remaining_uses < 0:
            raise ValueError("Minimum remaining uses cannot be negative.")

        queryset = cls.get_queryset().filter(
            max_uses__isnull=False,
            usage_count__gte=(
                models_f_expression("max_uses") - minimum_remaining_uses
            ),
            usage_count__lt=models_f_expression("max_uses"),
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_expiring(
        cls,
        *,
        within: timedelta = timedelta(days=7),
        now: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if within.total_seconds() < 0:
            raise ValueError("Expiration window cannot be negative.")

        current_time = now or timezone.now()

        queryset = cls.get_queryset().filter(
            status=PaymentLinkAccessToken.Status.ACTIVE,
            is_enabled=True,
            expires_at__gt=current_time,
            expires_at__lte=current_time + within,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_without_expiration(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(expires_at__isnull=True)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_recently_used(
        cls,
        *,
        since: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        start_time = since or timezone.now() - timedelta(days=30)

        queryset = cls.get_queryset().filter(
            last_used_at__isnull=False,
            last_used_at__gte=start_time,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_never_used(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(
            usage_count=0,
            last_used_at__isnull=True,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_used(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(
            Q(usage_count__gt=0) | Q(last_used_at__isnull=False)
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_created_between(
        cls,
        start: Any,
        end: Any,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        cls._validate_date_range(start, end)

        queryset = cls.get_queryset().filter(
            created_at__gte=start,
            created_at__lte=end,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_last_used_between(
        cls,
        start: Any,
        end: Any,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        cls._validate_date_range(start, end)

        queryset = cls.get_queryset().filter(
            last_used_at__gte=start,
            last_used_at__lte=end,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_updated_between(
        cls,
        start: Any,
        end: Any,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        cls._validate_date_range(start, end)

        queryset = cls.get_queryset().filter(
            updated_at__gte=start,
            updated_at__lte=end,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def search(
        cls,
        term: str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset()

        if term and term.strip():
            search_term = term.strip()

            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(token_prefix__icontains=search_term)
                | Q(internal_notes__icontains=search_term)
            )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_by_status(
        cls,
        status: str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if status not in PaymentLinkAccessToken.Status.values:
            raise ValueError(f"Unsupported access token status: {status}")

        queryset = cls.get_queryset().filter(status=status)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_by_enabled(
        cls,
        enabled: bool = True,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(is_enabled=enabled)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_by_usage_range(
        cls,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if minimum is not None and minimum < 0:
            raise ValueError("Minimum usage cannot be negative.")

        if maximum is not None and maximum < 0:
            raise ValueError("Maximum usage cannot be negative.")

        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Minimum usage cannot exceed maximum usage.")

        filters: dict[str, Any] = {}

        if minimum is not None:
            filters["usage_count__gte"] = minimum

        if maximum is not None:
            filters["usage_count__lte"] = maximum

        queryset = cls.get_queryset().filter(**filters)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_by_expiration_range(
        cls,
        *,
        start: Any = None,
        end: Any = None,
        include_non_expiring: bool = False,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if start is not None and end is not None:
            cls._validate_date_range(start, end)

        queryset = cls.get_queryset()

        if start is not None:
            queryset = queryset.filter(expires_at__gte=start)

        if end is not None:
            queryset = queryset.filter(expires_at__lte=end)

        if include_non_expiring:
            queryset = queryset.filter(
                Q(expires_at__isnull=True)
                | (
                    Q(expires_at__gte=start)
                    if start is not None
                    else Q()
                )
            )

            if end is not None:
                queryset = queryset.filter(
                    Q(expires_at__isnull=True) | Q(expires_at__lte=end)
                )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_by_metadata(
        cls,
        metadata: dict[str, Any],
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if not isinstance(metadata, dict):
            raise TypeError("Metadata filters must be provided as a dictionary.")

        queryset = cls.get_queryset().filter(metadata__contains=metadata)

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_metadata_key(
        cls,
        key: str,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if not key or not key.strip():
            raise ValueError("Metadata key cannot be empty.")

        queryset = cls.get_queryset().filter(
            metadata__has_key=key.strip(),
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_payment_link_and_status(
        cls,
        payment_link_id: UUID | str,
        status: str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if status not in PaymentLinkAccessToken.Status.values:
            raise ValueError(f"Unsupported access token status: {status}")

        return cls.get_queryset().filter(
            payment_link_id=payment_link_id,
            status=status,
        )

    @classmethod
    def get_by_policy_and_status(
        cls,
        access_policy_id: UUID | str,
        status: str,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if status not in PaymentLinkAccessToken.Status.values:
            raise ValueError(f"Unsupported access token status: {status}")

        return cls.get_queryset().filter(
            access_policy_id=access_policy_id,
            status=status,
        )

    @classmethod
    def get_with_payment_link(
        cls,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset(select_related=True)

    @classmethod
    def get_with_access_policy(
        cls,
    ) -> QuerySet[PaymentLinkAccessToken]:
        return cls.get_queryset(select_related=True)

    @classmethod
    def get_with_related_records(
        cls,
        *,
        organization_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset(
            select_related=True,
            prefetch_related=True,
        )

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        return queryset

    @classmethod
    def get_for_validation(
        cls,
        token_hash: str,
        *,
        organization_id: UUID | str | None = None,
        now: Any = None,
    ) -> PaymentLinkAccessToken | None:
        """
        Retrieve a potentially valid token for application-level verification.

        The caller must still invoke ``verify_token`` with the plaintext
        credential and enforce any additional access-policy restrictions.
        """
        current_time = now or timezone.now()

        filters: dict[str, Any] = {
            "token_hash": token_hash,
            "status": PaymentLinkAccessToken.Status.ACTIVE,
            "is_enabled": True,
        }

        if organization_id is not None:
            filters["organization_id"] = organization_id

        return (
            cls.get_queryset()
            .filter(**filters)
            .filter(
                Q(expires_at__isnull=True)
                | Q(expires_at__gt=current_time)
            )
            .filter(
                Q(max_uses__isnull=True)
                | Q(usage_count__lt=models_f_expression("max_uses"))
            )
            .first()
        )

    @classmethod
    def get_usage_statistics(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
            context_id=context_id,
        )

        counts = queryset.aggregate(
            total=Count("id"),
            active=Count(
                "id",
                filter=Q(
                    status=PaymentLinkAccessToken.Status.ACTIVE,
                    is_enabled=True,
                ),
            ),
            revoked=Count(
                "id",
                filter=Q(status=PaymentLinkAccessToken.Status.REVOKED),
            ),
            expired=Count(
                "id",
                filter=Q(status=PaymentLinkAccessToken.Status.EXPIRED),
            ),
            exhausted=Count(
                "id",
                filter=Q(status=PaymentLinkAccessToken.Status.EXHAUSTED),
            ),
            disabled=Count("id", filter=Q(is_enabled=False)),
            used=Count("id", filter=Q(usage_count__gt=0)),
            never_used=Count("id", filter=Q(usage_count=0)),
            unlimited=Count("id", filter=Q(max_uses__isnull=True)),
            limited=Count("id", filter=Q(max_uses__isnull=False)),
        )

        return {
            key: int(value or 0)
            for key, value in counts.items()
        }

    @classmethod
    def get_usage_totals_by_payment_link(
        cls,
        *,
        organization_id: UUID | str | None = None,
    ) -> QuerySet:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
        )

        return queryset.values(
            "payment_link_id",
        ).annotate(
            token_count=Count("id"),
            total_usage=Count("id", filter=Q(usage_count__gt=0)),
        ).order_by("-token_count")

    @classmethod
    def get_counts_by_status(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.values("status").annotate(
            total=Count("id"),
        ).order_by("status")

    @classmethod
    def get_distinct_payment_link_ids(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.order_by().values_list(
            "payment_link_id",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_access_policy_ids(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.order_by().values_list(
            "access_policy_id",
            flat=True,
        ).distinct()

    @classmethod
    def get_distinct_creator_ids(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet:
        queryset = cls._apply_scope(
            PaymentLinkAccessToken.objects.all(),
            organization_id=organization_id,
            context_id=context_id,
        )

        return queryset.exclude(
            created_by_id__isnull=True,
        ).order_by().values_list(
            "created_by_id",
            flat=True,
        ).distinct()

    @classmethod
    def get_requiring_expiration(
        cls,
        *,
        now: Any = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        current_time = now or timezone.now()

        queryset = cls.get_queryset().filter(
            status=PaymentLinkAccessToken.Status.ACTIVE,
            is_enabled=True,
            expires_at__lte=current_time,
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_requiring_exhaustion_update(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().filter(
            status=PaymentLinkAccessToken.Status.ACTIVE,
            is_enabled=True,
            max_uses__isnull=False,
            usage_count__gte=models_f_expression("max_uses"),
        )

        return cls._apply_scope(
            queryset,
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
        queryset = cls.get_queryset().filter(
            Q(status=PaymentLinkAccessToken.Status.REVOKED)
            | Q(revoked_at__isnull=False)
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_ordered_by_expiration(
        cls,
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        queryset = cls.get_queryset().order_by(
            models_nulls_last("expires_at"),
            "-created_at",
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_ordered_by_usage(
        cls,
        *,
        descending: bool = True,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        ordering = "-usage_count" if descending else "usage_count"

        queryset = cls.get_queryset().order_by(
            ordering,
            "-created_at",
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_ordered_by_last_used(
        cls,
        *,
        descending: bool = True,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        ordering = "-last_used_at" if descending else "last_used_at"

        queryset = cls.get_queryset().order_by(
            models_nulls_last(ordering),
            "-created_at",
        )

        return cls._apply_scope(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @staticmethod
    def _apply_scope(
        queryset: QuerySet[PaymentLinkAccessToken],
        *,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkAccessToken]:
        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(
                context_id=context_id,
            )

        return queryset

    @staticmethod
    def _validate_date_range(start: Any, end: Any) -> None:
        if start is None or end is None:
            raise ValueError("Both start and end dates are required.")

        if start > end:
            raise ValueError("Start date cannot be later than end date.")


def models_f_expression(field_name: str):
    """Return an F expression without exposing model implementation details."""
    from django.db.models import F

    return F(field_name)


def models_nulls_last(field_name: str):
    """Return an explicit nulls-last ordering expression."""
    from django.db.models import F

    if field_name.startswith("-"):
        return F(field_name[1:]).desc(nulls_last=True)

    return F(field_name).asc(nulls_last=True)