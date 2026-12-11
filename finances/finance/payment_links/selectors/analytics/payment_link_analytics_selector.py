from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics import (
    PaymentLinkAnalytics,
)


class PaymentLinkAnalyticsSelector:
    """Database query operations for aggregated payment-link analytics."""

    DEFAULT_ORDERING = ("-updated_at",)
    DEFAULT_STALE_AFTER_SECONDS = 3600

    @staticmethod
    def base_queryset(*, optimize: bool = True) -> QuerySet:
        """Return the base analytics queryset with optional relation loading."""
        queryset = PaymentLinkAnalytics.objects.all()

        if optimize:
            queryset = queryset.select_related("payment_link")

        return queryset

    @classmethod
    def get_by_id(
        cls,
        analytics_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics | None:
        queryset = cls.base_queryset()

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.filter(pk=analytics_id).first()

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: Any,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics | None:
        queryset = cls.base_queryset().filter(
            payment_link_id=payment_link_id
        )

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.first()

    @classmethod
    def get_for_payment_links(
        cls,
        payment_link_ids: list[Any] | tuple[Any, ...],
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.base_queryset().filter(
            organization_id=organization_id,
            payment_link_id__in=payment_link_ids,
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_organization(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        optimize: bool = True,
    ) -> QuerySet:
        queryset = cls.base_queryset(optimize=optimize).filter(
            organization_id=organization_id
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_context(
        cls,
        organization_id: Any,
        context_id: Any,
        *,
        optimize: bool = True,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=optimize,
        )

    @classmethod
    def get_all(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        optimize: bool = True,
    ) -> QuerySet:
        queryset = cls.base_queryset(optimize=optimize)

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def filter_analytics(
        cls,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
        payment_link_ids: list[Any] | tuple[Any, ...] | None = None,
        currency: str | None = None,
        has_activity: bool | None = None,
        has_monetary_activity: bool | None = None,
        is_stale: bool | None = None,
        first_event_from: datetime | None = None,
        first_event_to: datetime | None = None,
        last_event_from: datetime | None = None,
        last_event_to: datetime | None = None,
        last_payment_from: datetime | None = None,
        last_payment_to: datetime | None = None,
        aggregated_from: datetime | None = None,
        aggregated_to: datetime | None = None,
        minimum_views: int | None = None,
        minimum_unique_visitors: int | None = None,
        minimum_amount: Decimal | None = None,
        optimize: bool = True,
    ) -> QuerySet:
        queryset = cls.base_queryset(optimize=optimize)

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if payment_link_ids is not None:
            queryset = queryset.filter(
                payment_link_id__in=payment_link_ids
            )

        if currency is not None:
            queryset = queryset.filter(currency=currency.strip().upper())

        if has_activity is not None:
            if has_activity:
                queryset = queryset.exclude(
                    total_views=0,
                    total_clicks=0,
                    total_shares=0,
                    total_copies=0,
                    total_redirects=0,
                    total_checkout_starts=0,
                    total_checkout_completions=0,
                    total_payment_attempts=0,
                    total_successful_payments=0,
                    total_failed_payments=0,
                    total_cancelled_payments=0,
                    total_downloads=0,
                )
            else:
                queryset = queryset.filter(
                    total_views=0,
                    total_clicks=0,
                    total_shares=0,
                    total_copies=0,
                    total_redirects=0,
                    total_checkout_starts=0,
                    total_checkout_completions=0,
                    total_payment_attempts=0,
                    total_successful_payments=0,
                    total_failed_payments=0,
                    total_cancelled_payments=0,
                    total_downloads=0,
                )

        if has_monetary_activity is not None:
            if has_monetary_activity:
                queryset = queryset.filter(total_amount__gt=0)
            else:
                queryset = queryset.filter(total_amount=0)

        if is_stale is not None:
            if is_stale:
                queryset = queryset.filter(last_aggregated_at__isnull=True)
            else:
                queryset = queryset.filter(
                    last_aggregated_at__isnull=False
                )

        if first_event_from is not None:
            queryset = queryset.filter(
                first_event_at__gte=first_event_from
            )

        if first_event_to is not None:
            queryset = queryset.filter(
                first_event_at__lte=first_event_to
            )

        if last_event_from is not None:
            queryset = queryset.filter(
                last_event_at__gte=last_event_from
            )

        if last_event_to is not None:
            queryset = queryset.filter(
                last_event_at__lte=last_event_to
            )

        if last_payment_from is not None:
            queryset = queryset.filter(
                last_payment_at__gte=last_payment_from
            )

        if last_payment_to is not None:
            queryset = queryset.filter(
                last_payment_at__lte=last_payment_to
            )

        if aggregated_from is not None:
            queryset = queryset.filter(
                last_aggregated_at__gte=aggregated_from
            )

        if aggregated_to is not None:
            queryset = queryset.filter(
                last_aggregated_at__lte=aggregated_to
            )

        if minimum_views is not None:
            queryset = queryset.filter(total_views__gte=minimum_views)

        if minimum_unique_visitors is not None:
            queryset = queryset.filter(
                total_unique_visitors__gte=minimum_unique_visitors
            )

        if minimum_amount is not None:
            queryset = queryset.filter(total_amount__gte=minimum_amount)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_active_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        """Return analytics records with at least one categorized event."""
        return cls.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            has_activity=True,
        )

    @classmethod
    def get_inactive_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        """Return analytics records without categorized event activity."""
        return cls.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            has_activity=False,
        )

    @classmethod
    def get_with_monetary_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ) -> QuerySet:
        return cls.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            currency=currency,
            has_monetary_activity=True,
        )

    @classmethod
    def get_stale_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            is_stale=True,
        )

    @classmethod
    def get_recently_aggregated(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(last_aggregated_at__isnull=False)

        if since is not None:
            queryset = queryset.filter(last_aggregated_at__gte=since)

        return queryset.order_by("-last_aggregated_at", "-updated_at")

    @classmethod
    def get_never_aggregated(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(last_aggregated_at__isnull=True)

    @classmethod
    def get_recent_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(last_event_at__isnull=False)

        if since is not None:
            queryset = queryset.filter(last_event_at__gte=since)

        queryset = queryset.order_by("-last_event_at", "-updated_at")

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit cannot be negative.")
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_recent_payments(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(last_payment_at__isnull=False)

        if since is not None:
            queryset = queryset.filter(last_payment_at__gte=since)

        queryset = queryset.order_by("-last_payment_at", "-updated_at")

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit cannot be negative.")
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_top_by_metric(
        cls,
        organization_id: Any,
        metric: str,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ) -> QuerySet:
        allowed_metrics = {
            "total_views",
            "unique_views",
            "total_clicks",
            "total_shares",
            "total_copies",
            "total_redirects",
            "total_checkout_starts",
            "total_checkout_completions",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
            "total_downloads",
            "total_unique_visitors",
            "total_sessions",
            "total_authenticated_events",
            "total_internal_events",
            "total_event_duration_ms",
            "events_with_duration",
            "total_amount",
        }

        if metric not in allowed_metrics:
            raise ValueError(f"Unsupported analytics metric: {metric}")

        if limit < 0:
            raise ValueError("Limit cannot be negative.")

        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).order_by(f"-{metric}", "-updated_at")

        return queryset[:limit]

    @classmethod
    def get_top_by_views(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ) -> QuerySet:
        return cls.get_top_by_metric(
            organization_id,
            "total_views",
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_top_by_unique_visitors(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ) -> QuerySet:
        return cls.get_top_by_metric(
            organization_id,
            "total_unique_visitors",
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_top_by_successful_payments(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ) -> QuerySet:
        return cls.get_top_by_metric(
            organization_id,
            "total_successful_payments",
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_top_by_revenue(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
        limit: int = 10,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(total_amount__gt=0)

        if currency is not None:
            queryset = queryset.filter(
                currency=currency.strip().upper()
            )

        if limit < 0:
            raise ValueError("Limit cannot be negative.")

        return queryset.order_by("-total_amount", "-updated_at")[:limit]

    @classmethod
    def get_by_aggregation_version(
        cls,
        organization_id: Any,
        aggregation_version: int,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(aggregation_version=aggregation_version)

    @classmethod
    def get_outdated_aggregation_versions(
        cls,
        organization_id: Any,
        current_version: int,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(aggregation_version__lt=current_version)

    @classmethod
    def get_aggregation_candidates(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        stale_before: datetime | None = None,
        current_version: int | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        )

        if stale_before is not None:
            queryset = queryset.filter(
                last_aggregated_at__lt=stale_before
            ) | queryset.filter(last_aggregated_at__isnull=True)

        if current_version is not None:
            queryset = queryset.filter(
                aggregation_version__lt=current_version
            )

        queryset = queryset.order_by("last_aggregated_at", "updated_at")

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit cannot be negative.")
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_unaggregated_or_stale(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        stale_after_seconds: int = DEFAULT_STALE_AFTER_SECONDS,
        now: datetime | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        if stale_after_seconds < 0:
            raise ValueError("Stale interval cannot be negative.")

        reference_time = now or timezone.now()
        stale_before = reference_time - timezone.timedelta(
            seconds=stale_after_seconds
        )

        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).filter(
            models.Q(last_aggregated_at__isnull=True)
            | models.Q(last_aggregated_at__lt=stale_before)
        )

        queryset = queryset.order_by("last_aggregated_at", "updated_at")

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit cannot be negative.")
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_payment_links_with_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
        ).select_related("payment_link")

    @classmethod
    def get_summary_values(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        """Return compact values suitable for aggregate reporting."""
        fields = (
            "payment_link_id",
            "organization_id",
            "context_id",
            "total_views",
            "unique_views",
            "total_clicks",
            "total_shares",
            "total_copies",
            "total_redirects",
            "total_checkout_starts",
            "total_checkout_completions",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
            "total_downloads",
            "total_unique_visitors",
            "total_sessions",
            "total_amount",
            "currency",
            "total_event_duration_ms",
            "events_with_duration",
            "first_event_at",
            "last_event_at",
            "last_viewed_at",
            "last_checkout_at",
            "last_payment_at",
            "last_aggregated_at",
            "aggregation_version",
            "updated_at",
        )

        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).values(*fields)

    @classmethod
    def get_analytics_for_reporting(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
        last_event_from: datetime | None = None,
        last_event_to: datetime | None = None,
    ) -> QuerySet:
        return cls.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            currency=currency,
            last_event_from=last_event_from,
            last_event_to=last_event_to,
        )

    @classmethod
    def get_currency_totals(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        """Return analytics values grouped by their maintained currency."""
        from django.db.models import Sum

        return (
            cls.get_by_organization(
                organization_id,
                context_id=context_id,
                optimize=False,
            )
            .values("currency")
            .annotate(total_amount=Sum("total_amount"))
            .order_by("currency")
        )

    @classmethod
    def get_aggregate_totals(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> dict[str, Any]:
        """Return summed counters and amounts without mixing currencies."""
        from django.db.models import Sum

        fields = (
            "total_views",
            "unique_views",
            "total_clicks",
            "total_shares",
            "total_copies",
            "total_redirects",
            "total_checkout_starts",
            "total_checkout_completions",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
            "total_downloads",
            "total_unique_visitors",
            "total_sessions",
            "total_authenticated_events",
            "total_internal_events",
            "total_event_duration_ms",
            "events_with_duration",
            "total_amount",
        )

        aggregations = {
            f"{field_name}__sum": Sum(field_name)
            for field_name in fields
        }

        result = cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).aggregate(**aggregations)

        return {
            field_name: result[f"{field_name}__sum"] or (
                Decimal("0") if field_name == "total_amount" else 0
            )
            for field_name in fields
        }

    @classmethod
    def get_count(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).count()

    @classmethod
    def get_count_with_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.get_active_analytics(
            organization_id,
            context_id=context_id,
        ).count()

    @classmethod
    def get_count_stale(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.get_stale_analytics(
            organization_id,
            context_id=context_id,
        ).count()

    @classmethod
    def exists_for_payment_link(
        cls,
        payment_link_id: Any,
        *,
        organization_id: Any | None = None,
    ) -> bool:
        queryset = PaymentLinkAnalytics.objects.filter(
            payment_link_id=payment_link_id
        )

        if organization_id is not None:
            queryset = queryset.filter(organization_id=organization_id)

        return queryset.exists()

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        )

        if currency is not None:
            queryset = queryset.filter(
                currency=currency.strip().upper()
            )

        return queryset.order_by("-last_event_at", "-updated_at")

    @classmethod
    def get_for_reaggregation(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        current_version: int | None = None,
        stale_before: datetime | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
        )

        if current_version is not None:
            queryset = queryset.filter(
                aggregation_version__lt=current_version
            )

        if stale_before is not None:
            queryset = queryset.filter(
                last_aggregated_at__lt=stale_before
            ) | queryset.filter(last_aggregated_at__isnull=True)

        queryset = queryset.order_by("last_aggregated_at", "updated_at")

        if limit is not None:
            if limit < 0:
                raise ValueError("Limit cannot be negative.")
            queryset = queryset[:limit]

        return queryset

    @classmethod
    def get_latest_event_timestamps(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).exclude(last_event_at__isnull=True).values(
            "payment_link_id",
            "first_event_at",
            "last_event_at",
            "last_viewed_at",
            "last_checkout_at",
            "last_payment_at",
        )

    @classmethod
    def get_payment_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        )

        if currency is not None:
            queryset = queryset.filter(
                currency=currency.strip().upper()
            )

        return queryset.values(
            "payment_link_id",
            "currency",
            "total_amount",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
            "last_payment_at",
        )

    @classmethod
    def get_engagement_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).values(
            "payment_link_id",
            "total_views",
            "unique_views",
            "total_clicks",
            "total_shares",
            "total_copies",
            "total_redirects",
            "total_downloads",
            "total_unique_visitors",
            "total_sessions",
        )

    @classmethod
    def get_conversion_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> QuerySet:
        return cls.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=False,
        ).values(
            "payment_link_id",
            "total_views",
            "total_checkout_starts",
            "total_checkout_completions",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
        )