from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any, Iterable

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)


class PaymentLinkAuditLogSelector:
    """Read-only query operations for payment link audit records."""

    @staticmethod
    def base_queryset() -> QuerySet[PaymentLinkAuditLog]:
        return PaymentLinkAuditLog.objects.select_related("payment_link")

    @staticmethod
    def _scope_queryset(
        queryset: QuerySet[PaymentLinkAuditLog],
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset

    @staticmethod
    def _normalize_limit(limit: int) -> int:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("Limit must be a non-negative integer.")
        return limit

    @staticmethod
    def _normalize_values(
        values: Iterable[str] | None,
    ) -> tuple[str, ...]:
        if values is None:
            return ()
        return tuple(value for value in values if value)

    @classmethod
    def get_by_id(
        cls,
        audit_log_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> PaymentLinkAuditLog | None:
        queryset = cls._scope_queryset(
            cls.base_queryset().filter(pk=audit_log_id),
            organization_id=organization_id,
            context_id=context_id,
        )
        return queryset.first()

    @classmethod
    def get_all(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls._scope_queryset(
            cls.base_queryset(),
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_organization(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_context(
        cls,
        organization_id: Any,
        context_id: Any,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.base_queryset().filter(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_without_context(
        cls,
        organization_id: Any,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.base_queryset().filter(
            organization_id=organization_id,
            context_id__isnull=True,
        )

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(
            payment_link_id=payment_link_id,
        )
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_actor(
        cls,
        actor_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(actor_id=actor_id)
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_action(
        cls,
        action: str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(action=action)
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_actions(
        cls,
        actions: Iterable[str],
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        action_values = cls._normalize_values(actions)
        queryset = cls.base_queryset().filter(action__in=action_values)
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_source(
        cls,
        source: str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(source=source)
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_actor_type(
        cls,
        actor_type: str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(actor_type=actor_type)
        return cls._scope_queryset(
            queryset,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_request_id(
        cls,
        request_id: Any,
        *,
        organization_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(request_id=request_id)
        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)
        return queryset

    @classmethod
    def get_by_correlation_id(
        cls,
        correlation_id: Any,
        *,
        organization_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.base_queryset().filter(
            correlation_id=correlation_id,
        )
        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)
        return queryset

    @classmethod
    def filter_audit_logs(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        payment_link_id: Any | None = None,
        actor_id: Any | None = None,
        actor_type: str | None = None,
        action: str | None = None,
        actions: Iterable[str] | None = None,
        source: str | None = None,
        sources: Iterable[str] | None = None,
        object_type: str | None = None,
        object_id: str | None = None,
        request_id: Any | None = None,
        correlation_id: Any | None = None,
        is_system_generated: bool | None = None,
        is_sensitive: bool | None = None,
        has_actor: bool | None = None,
        has_changes: bool | None = None,
        has_state_snapshot: bool | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        http_method: str | None = None,
        http_status_code: int | None = None,
        search: str | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if actor_id is not None:
            queryset = queryset.filter(actor_id=actor_id)

        if actor_type:
            queryset = queryset.filter(actor_type=actor_type)

        if action:
            queryset = queryset.filter(action=action)

        action_values = cls._normalize_values(actions)
        if action_values:
            queryset = queryset.filter(action__in=action_values)

        if source:
            queryset = queryset.filter(source=source)

        source_values = cls._normalize_values(sources)
        if source_values:
            queryset = queryset.filter(source__in=source_values)

        if object_type:
            queryset = queryset.filter(object_type=object_type)

        if object_id:
            queryset = queryset.filter(object_id=object_id)

        if request_id is not None:
            queryset = queryset.filter(request_id=request_id)

        if correlation_id is not None:
            queryset = queryset.filter(correlation_id=correlation_id)

        if is_system_generated is not None:
            queryset = queryset.filter(
                is_system_generated=is_system_generated,
            )

        if is_sensitive is not None:
            queryset = queryset.filter(is_sensitive=is_sensitive)

        if has_actor is True:
            queryset = queryset.filter(actor_id__isnull=False)
        elif has_actor is False:
            queryset = queryset.filter(actor_id__isnull=True)

        if has_changes is True:
            queryset = queryset.exclude(changes={})
        elif has_changes is False:
            queryset = queryset.filter(changes={})

        if has_state_snapshot is True:
            queryset = queryset.filter(
                Q(before_state__isnull=False)
                | Q(after_state__isnull=False)
            )
        elif has_state_snapshot is False:
            queryset = queryset.filter(
                before_state__isnull=True,
                after_state__isnull=True,
            )

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        if http_method:
            queryset = queryset.filter(http_method=http_method.strip().upper())

        if http_status_code is not None:
            queryset = queryset.filter(http_status_code=http_status_code)

        if search:
            search_term = search.strip()
            if search_term:
                queryset = queryset.filter(
                    Q(actor_label__icontains=search_term)
                    | Q(action_label__icontains=search_term)
                    | Q(description__icontains=search_term)
                    | Q(object_type__icontains=search_term)
                    | Q(object_id__icontains=search_term)
                    | Q(request_path__icontains=search_term)
                )

        return queryset

    @classmethod
    def get_recent(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        limit: int = 20,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )[: cls._normalize_limit(limit)]

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        limit: int = 20,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_by_payment_link(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )[: cls._normalize_limit(limit)]

    @classmethod
    def get_recent_for_actor(
        cls,
        actor_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        limit: int = 20,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_by_actor(
            actor_id,
            organization_id=organization_id,
            context_id=context_id,
        )[: cls._normalize_limit(limit)]

    @classmethod
    def get_sensitive(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(is_sensitive=True)

    @classmethod
    def get_non_sensitive(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(is_sensitive=False)

    @classmethod
    def get_system_generated(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            Q(is_system_generated=True)
            | Q(
                actor_type__in=(
                    PaymentLinkAuditLog.ActorType.SYSTEM,
                    PaymentLinkAuditLog.ActorType.WEBHOOK,
                )
            )
        )

    @classmethod
    def get_manual_actions(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            is_system_generated=False,
        ).exclude(
            actor_type__in=(
                PaymentLinkAuditLog.ActorType.SYSTEM,
                PaymentLinkAuditLog.ActorType.WEBHOOK,
            )
        )

    @classmethod
    def get_api_actions(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(source=PaymentLinkAuditLog.Source.API)

    @classmethod
    def get_actions_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        if start > end:
            raise ValueError("The start datetime must not be after the end.")

        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            occurred_at__gte=start,
            occurred_at__lte=end,
        )

    @classmethod
    def get_actions_on_date(
        cls,
        target_date: date,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        current_timezone = timezone.get_current_timezone()
        start = timezone.make_aware(
            datetime.combine(target_date, time.min),
            current_timezone,
        )
        end = start + timedelta(days=1)

        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            occurred_at__gte=start,
            occurred_at__lt=end,
        )

    @classmethod
    def get_actions_today(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_actions_on_date(
            timezone.localdate(),
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_actions_for_object(
        cls,
        object_type: str,
        object_id: str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            object_type=object_type,
            object_id=object_id,
        )

    @classmethod
    def get_actions_for_request(
        cls,
        request_id: Any,
        *,
        organization_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_by_request_id(
            request_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_actions_for_correlation(
        cls,
        correlation_id: Any,
        *,
        organization_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_by_correlation_id(
            correlation_id,
            organization_id=organization_id,
        )

    @classmethod
    def count_by_action(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[dict[str, Any]]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values("action")
            .annotate(total=Count("id"))
            .order_by("-total", "action")
        )

    @classmethod
    def count_by_actor(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[dict[str, Any]]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values("actor_id", "actor_type", "actor_label")
            .annotate(total=Count("id"))
            .order_by("-total", "actor_id")
        )

    @classmethod
    def count_by_source(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[dict[str, Any]]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values("source")
            .annotate(total=Count("id"))
            .order_by("-total", "source")
        )

    @classmethod
    def count_by_payment_link(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[dict[str, Any]]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values("payment_link_id")
            .annotate(total=Count("id"))
            .order_by("-total", "payment_link_id")
        )

    @classmethod
    def get_distinct_actions(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[str]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values_list("action", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_sources(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[str]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values_list("source", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_actor_types(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> list[str]:
        return list(
            cls.get_all(
                organization_id=organization_id,
                context_id=context_id,
            )
            .order_by()
            .values_list("actor_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_latest_for_payment_links(
        cls,
        payment_link_ids: Iterable[Any],
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(payment_link_id__in=payment_link_ids)

        return queryset.order_by(
            "payment_link_id",
            "-occurred_at",
            "-created_at",
        ).distinct("payment_link_id")

    @classmethod
    def get_queryset_for_export(
        cls,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
        actions: Iterable[str] | None = None,
        include_sensitive: bool = False,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        action_values = cls._normalize_values(actions)
        if action_values:
            queryset = queryset.filter(action__in=action_values)

        if not include_sensitive:
            queryset = queryset.filter(is_sensitive=False)

        return queryset

    @classmethod
    def get_activity_summary(
        cls,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
    ) -> dict[str, int]:
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        result = queryset.aggregate(
            total=Count("id"),
            sensitive=Count("id", filter=Q(is_sensitive=True)),
            system_generated=Count(
                "id",
                filter=Q(is_system_generated=True),
            ),
            unique_payment_links=Count("payment_link_id", distinct=True),
            unique_actors=Count("actor_id", distinct=True),
        )

        return {
            key: value or 0
            for key, value in result.items()
        }

    @classmethod
    def get_for_payment_link_ids(
        cls,
        payment_link_ids: Iterable[Any],
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        return cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(payment_link_id__in=payment_link_ids)

    @classmethod
    def get_queryset_for_sensitive_review(
        cls,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.get_all(
            organization_id=organization_id,
            context_id=context_id,
        ).filter(is_sensitive=True)

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        return queryset

    @classmethod
    def get_queryset_for_actor_activity(
        cls,
        actor_id: Any,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
    ) -> QuerySet[PaymentLinkAuditLog]:
        queryset = cls.get_by_actor(
            actor_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        return queryset