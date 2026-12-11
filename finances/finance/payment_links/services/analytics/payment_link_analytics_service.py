from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Min, Q, Sum
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics import (
    PaymentLinkAnalytics,
)
from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.selectors.analytics.payment_link_analytics_selector import (
    PaymentLinkAnalyticsSelector,
)


class PaymentLinkAnalyticsService:
    """
    Business operations for aggregated payment-link analytics.

    This service owns analytics-record lifecycle operations, aggregate
    recalculation, reporting access, and synchronization with the underlying
    PaymentLinkAnalyticsEvent records.

    Analytics aggregates are reporting data, not financial transaction
    records. Monetary totals are therefore maintained separately by currency
    and must not be treated as authoritative payment or accounting balances.
    """

    MODEL = PaymentLinkAnalytics
    SELECTOR = PaymentLinkAnalyticsSelector

    COUNTER_FIELDS = (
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
    )

    EVENT_COUNTER_MAP = {
        "view": "total_views",
        "click": "total_clicks",
        "share": "total_shares",
        "copy": "total_copies",
        "redirect": "total_redirects",
        "checkout_started": "total_checkout_starts",
        "checkout_completed": "total_checkout_completions",
        "payment_initiated": "total_payment_attempts",
        "payment_succeeded": "total_successful_payments",
        "payment_failed": "total_failed_payments",
        "payment_cancelled": "total_cancelled_payments",
        "download": "total_downloads",
    }

    EVENT_TIMESTAMP_MAP = {
        "view": "last_viewed_at",
        "checkout_completed": "last_checkout_at",
        "payment_succeeded": "last_payment_at",
    }

    DEFAULT_STALE_AFTER_SECONDS = (
        PaymentLinkAnalyticsSelector.DEFAULT_STALE_AFTER_SECONDS
    )

    @staticmethod
    def _normalize_currency(currency: str | None) -> str | None:
        if currency is None:
            return None

        if not isinstance(currency, str):
            raise ValidationError(
                {"currency": "Currency must be a string."}
            )

        normalized = currency.strip().upper()

        if normalized and (
            len(normalized) != 3 or not normalized.isalpha()
        ):
            raise ValidationError(
                {
                    "currency": (
                        "Currency must be a three-character alphabetic "
                        "currency code."
                    )
                }
            )

        return normalized

    @staticmethod
    def _validate_limit(limit: int | None) -> None:
        if limit is not None and (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 0
        ):
            raise ValidationError(
                {"limit": "Limit must be a nonnegative integer."}
            )

    @staticmethod
    def _validate_organization_context(
        payment_link: Any,
        organization_id: Any,
        context_id: Any | None,
    ) -> None:
        if payment_link is None:
            raise ValidationError(
                {"payment_link": "A payment link is required."}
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

    @staticmethod
    def _validate_datetime_range(
        *,
        start: datetime | None,
        end: datetime | None,
        start_field: str,
        end_field: str,
    ) -> None:
        if start is not None and end is not None and start > end:
            raise ValidationError(
                {
                    end_field: (
                        f"{end_field} cannot precede {start_field}."
                    )
                }
            )

    @classmethod
    def get_by_id(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics | None:
        return cls.SELECTOR.get_by_id(
            analytics_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any | None = None,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics | None:
        return cls.SELECTOR.get_by_payment_link(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_or_create_for_payment_link(
        cls,
        payment_link: Any,
    ) -> tuple[PaymentLinkAnalytics, bool]:
        """
        Return the analytics record for a payment link, creating it if absent.

        The payment link supplies the authoritative organization and context
        identifiers. The database uniqueness constraint on payment_link
        protects against concurrent creation attempts.
        """
        if payment_link is None or not getattr(payment_link, "pk", None):
            raise ValidationError(
                {"payment_link": "A saved payment link is required."}
            )

        organization_id = payment_link.organization_id
        context_id = payment_link.context_id

        with transaction.atomic():
            analytics, created = cls.MODEL.objects.get_or_create(
                payment_link=payment_link,
                defaults={
                    "organization_id": organization_id,
                    "context_id": context_id,
                },
            )

            if not created and (
                analytics.organization_id != organization_id
                or analytics.context_id != context_id
            ):
                analytics.organization_id = organization_id
                analytics.context_id = context_id
                analytics.full_clean(
                    exclude=("payment_link",),
                )
                analytics.save(
                    update_fields=[
                        "organization_id",
                        "context_id",
                        "updated_at",
                    ]
                )

            return analytics, created

    @classmethod
    def create_for_payment_link(
        cls,
        payment_link: Any,
        *,
        metadata: dict[str, Any] | None = None,
        aggregation_version: int = 1,
    ) -> PaymentLinkAnalytics:
        """Create an empty analytics record for a saved payment link."""
        if payment_link is None or not getattr(payment_link, "pk", None):
            raise ValidationError(
                {"payment_link": "A saved payment link is required."}
            )

        analytics = cls.MODEL(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            metadata={} if metadata is None else metadata,
            aggregation_version=aggregation_version,
        )
        analytics.full_clean()
        analytics.save()
        return analytics

    @classmethod
    def update_metadata(
        cls,
        analytics_id: UUID | str,
        metadata: dict[str, Any],
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics:
        """Replace the non-sensitive metadata on an analytics record."""
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Analytics metadata must be a dictionary."}
            )

        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.metadata = metadata
            analytics.full_clean()
            analytics.save(update_fields=["metadata", "updated_at"])
            return analytics

    @classmethod
    def delete_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> bool:
        """Delete an analytics summary without deleting its source events."""
        with transaction.atomic():
            analytics = cls.SELECTOR.get_by_payment_link(
                payment_link_id,
                organization_id=organization_id,
                context_id=context_id,
            )

            if analytics is None:
                return False

            analytics.delete()
            return True

    @classmethod
    def _get_locked(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics:
        queryset = cls.MODEL.objects.select_for_update().select_related(
            "payment_link"
        ).filter(
            pk=analytics_id,
            organization_id=organization_id,
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        analytics = queryset.first()

        if analytics is None:
            raise cls.MODEL.DoesNotExist(
                "Payment-link analytics were not found in the requested scope."
            )

        return analytics

    @classmethod
    def _get_locked_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics:
        queryset = cls.MODEL.objects.select_for_update().select_related(
            "payment_link"
        ).filter(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        analytics = queryset.first()

        if analytics is None:
            raise cls.MODEL.DoesNotExist(
                "Payment-link analytics were not found in the requested scope."
            )

        return analytics

    @classmethod
    def replace_event_counts(
        cls,
        analytics_id: UUID | str,
        counts: dict[str, int],
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics:
        """Replace aggregate counters with a validated count mapping."""
        if not isinstance(counts, dict):
            raise ValidationError(
                {"counts": "Event counts must be provided as a dictionary."}
            )

        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.apply_event_counts(counts)
            analytics.full_clean()
            analytics.save(
                update_fields=[
                    *[
                        field_name
                        for field_name in cls.COUNTER_FIELDS
                        if field_name in counts
                    ],
                    "updated_at",
                ]
            )
            return analytics

    @classmethod
    def replace_monetary_total(
        cls,
        analytics_id: UUID | str,
        amount: Decimal,
        currency: str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> PaymentLinkAnalytics:
        """Replace the monetary summary for one currency."""
        normalized_currency = cls._normalize_currency(currency)

        if not normalized_currency:
            raise ValidationError(
                {"currency": "A currency code is required."}
            )

        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.apply_monetary_total(amount, normalized_currency)
            analytics.full_clean()
            analytics.save(
                update_fields=[
                    "total_amount",
                    "currency",
                    "updated_at",
                ]
            )
            return analytics

    @classmethod
    def update_event_timestamps(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        first_event_at: datetime | None = None,
        last_event_at: datetime | None = None,
        last_viewed_at: datetime | None = None,
        last_checkout_at: datetime | None = None,
        last_payment_at: datetime | None = None,
    ) -> PaymentLinkAnalytics:
        """Update source-event timestamps while preserving chronological order."""
        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.update_event_timestamps(
                first_event_at=first_event_at,
                last_event_at=last_event_at,
                last_viewed_at=last_viewed_at,
                last_checkout_at=last_checkout_at,
                last_payment_at=last_payment_at,
            )
            analytics.full_clean()
            analytics.save(
                update_fields=[
                    "first_event_at",
                    "last_event_at",
                    "last_viewed_at",
                    "last_checkout_at",
                    "last_payment_at",
                    "updated_at",
                ]
            )
            return analytics

    @classmethod
    def mark_aggregated(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        at: datetime | None = None,
    ) -> PaymentLinkAnalytics:
        """Record when an analytics summary was last recalculated."""
        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.mark_aggregated(at=at)
            analytics.save(
                update_fields=["last_aggregated_at", "updated_at"]
            )
            return analytics

    @classmethod
    def reset_aggregates(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        mark_aggregated: bool = False,
    ) -> PaymentLinkAnalytics:
        """
        Reset aggregate counters and source-event timestamps.

        Source analytics events are retained. By default the reset record is
        considered stale so that it can be selected for recalculation.
        """
        with transaction.atomic():
            analytics = cls._get_locked(
                analytics_id,
                organization_id=organization_id,
                context_id=context_id,
            )
            analytics.reset_aggregates()

            if mark_aggregated:
                analytics.mark_aggregated()

            analytics.full_clean()
            update_fields = [
                *cls.COUNTER_FIELDS,
                "total_amount",
                "first_event_at",
                "last_event_at",
                "last_viewed_at",
                "last_checkout_at",
                "last_payment_at",
                "last_aggregated_at",
                "updated_at",
            ]
            analytics.save(update_fields=update_fields)
            return analytics

    @classmethod
    def _event_queryset(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ):
        queryset = PaymentLinkAnalyticsEvent.objects.filter(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if since is not None:
            queryset = queryset.filter(occurred_at__gte=since)

        if until is not None:
            queryset = queryset.filter(occurred_at__lte=until)

        return queryset

    @classmethod
    def calculate_event_aggregates(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """
        Calculate aggregate values directly from source analytics events.

        The returned values are suitable for replacing the corresponding
        fields on PaymentLinkAnalytics. Monetary totals include only
        successful payment events and are calculated for one currency.
        """
        cls._validate_datetime_range(
            start=since,
            end=until,
            start_field="since",
            end_field="until",
        )
        normalized_currency = cls._normalize_currency(currency)

        events = cls._event_queryset(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            since=since,
            until=until,
        )

        counts = {
            field_name: 0 for field_name in cls.COUNTER_FIELDS
        }

        for event_type, field_name in cls.EVENT_COUNTER_MAP.items():
            counts[field_name] = events.filter(
                event_type=event_type
            ).count()

        counts["unique_views"] = (
            events.filter(
                event_type="view",
                is_unique_visitor=True,
            ).count()
        )

        counts["total_unique_visitors"] = (
            events.exclude(visitor_id__isnull=True)
            .exclude(visitor_id="")
            .values("visitor_id")
            .distinct()
            .count()
        )

        counts["total_sessions"] = (
            events.exclude(session_key__isnull=True)
            .exclude(session_key="")
            .values("session_key")
            .distinct()
            .count()
        )

        counts["total_authenticated_events"] = events.filter(
            is_authenticated=True
        ).count()

        counts["total_internal_events"] = events.filter(
            is_internal=True
        ).count()

        duration_summary = events.filter(
            duration_ms__isnull=False
        ).aggregate(
            total_duration=Sum("duration_ms"),
            duration_count=Count("id"),
        )
        counts["total_event_duration_ms"] = (
            duration_summary["total_duration"] or 0
        )
        counts["events_with_duration"] = (
            duration_summary["duration_count"] or 0
        )

        timestamp_summary = events.aggregate(
            first_event_at=Min("occurred_at"),
            last_event_at=Max("occurred_at"),
        )

        event_timestamps = {
            field_name: None for field_name in cls.EVENT_TIMESTAMP_MAP.values()
        }

        for event_type, field_name in cls.EVENT_TIMESTAMP_MAP.items():
            event_timestamps[field_name] = events.filter(
                event_type=event_type
            ).aggregate(
                latest=Max("occurred_at")
            )["latest"]

        monetary_events = events.filter(
            event_type="payment_succeeded",
            amount__isnull=False,
        )

        if normalized_currency:
            monetary_events = monetary_events.filter(
                currency=normalized_currency
            )

        monetary_summary = monetary_events.aggregate(
            total=Sum("amount"),
            currencies=Count("currency", distinct=True),
        )

        monetary_total = monetary_summary["total"] or Decimal("0")

        if normalized_currency:
            result_currency = normalized_currency
        else:
            currency_values = list(
                monetary_events.exclude(currency="")
                .values_list("currency", flat=True)
                .distinct()[:2]
            )

            if len(currency_values) > 1:
                monetary_total = Decimal("0")
                result_currency = ""
            elif currency_values:
                result_currency = currency_values[0]
            else:
                result_currency = ""

        return {
            **counts,
            "total_amount": monetary_total,
            "currency": result_currency,
            "first_event_at": timestamp_summary["first_event_at"],
            "last_event_at": timestamp_summary["last_event_at"],
            **event_timestamps,
        }

    @classmethod
    def reaggregate(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
        currency: str | None = None,
        aggregation_version: int | None = None,
        at: datetime | None = None,
    ) -> PaymentLinkAnalytics:
        """
        Recalculate an analytics summary from its underlying event records.

        The summary row is locked for the duration of the operation to avoid
        concurrent aggregate replacements. When currency is omitted and
        successful payment events contain multiple currencies, the monetary
        total is reset to zero and its currency is left blank rather than
        combining unlike currencies.
        """
        normalized_currency = cls._normalize_currency(currency)

        with transaction.atomic():
            analytics = cls._get_locked_for_payment_link(
                payment_link_id,
                organization_id=organization_id,
                context_id=context_id,
            )

            calculated = cls.calculate_event_aggregates(
                payment_link_id,
                organization_id=organization_id,
                context_id=analytics.context_id,
                currency=normalized_currency,
            )

            analytics.apply_event_counts(
                {
                    field_name: calculated[field_name]
                    for field_name in cls.COUNTER_FIELDS
                }
            )

            analytics.total_amount = calculated["total_amount"]
            analytics.currency = calculated["currency"]
            analytics.update_event_timestamps(
                first_event_at=calculated["first_event_at"],
                last_event_at=calculated["last_event_at"],
                last_viewed_at=calculated["last_viewed_at"],
                last_checkout_at=calculated["last_checkout_at"],
                last_payment_at=calculated["last_payment_at"],
            )

            if aggregation_version is not None:
                if (
                    isinstance(aggregation_version, bool)
                    or not isinstance(aggregation_version, int)
                    or aggregation_version < 1
                ):
                    raise ValidationError(
                        {
                            "aggregation_version": (
                                "Aggregation version must be a positive integer."
                            )
                        }
                    )
                analytics.aggregation_version = aggregation_version

            analytics.mark_aggregated(at=at)
            analytics.full_clean()
            analytics.save(
                update_fields=[
                    *cls.COUNTER_FIELDS,
                    "total_amount",
                    "currency",
                    "first_event_at",
                    "last_event_at",
                    "last_viewed_at",
                    "last_checkout_at",
                    "last_payment_at",
                    "last_aggregated_at",
                    "aggregation_version",
                    "updated_at",
                ]
            )

            return analytics

    @classmethod
    def reaggregate_many(
        cls,
        payment_link_ids: Iterable[UUID | str],
        *,
        organization_id: Any,
        context_id: Any | None = None,
        currency: str | None = None,
        aggregation_version: int | None = None,
    ) -> list[PaymentLinkAnalytics]:
        """Recalculate multiple payment-link summaries independently."""
        normalized_currency = cls._normalize_currency(currency)
        results = []

        for payment_link_id in dict.fromkeys(payment_link_ids):
            results.append(
                cls.reaggregate(
                    payment_link_id,
                    organization_id=organization_id,
                    context_id=context_id,
                    currency=normalized_currency,
                    aggregation_version=aggregation_version,
                )
            )

        return results

    @classmethod
    def get_aggregation_candidates(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        stale_before: datetime | None = None,
        current_version: int | None = None,
        limit: int | None = None,
    ):
        cls._validate_limit(limit)

        if current_version is not None and (
            isinstance(current_version, bool)
            or not isinstance(current_version, int)
            or current_version < 1
        ):
            raise ValidationError(
                {
                    "current_version": (
                        "Current aggregation version must be a positive integer."
                    )
                }
            )

        return cls.SELECTOR.get_aggregation_candidates(
            organization_id,
            context_id=context_id,
            stale_before=stale_before,
            current_version=current_version,
            limit=limit,
        )

    @classmethod
    def get_unaggregated_or_stale(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        stale_after_seconds: int = DEFAULT_STALE_AFTER_SECONDS,
        now: datetime | None = None,
        limit: int | None = None,
    ):
        cls._validate_limit(limit)

        if (
            isinstance(stale_after_seconds, bool)
            or not isinstance(stale_after_seconds, int)
            or stale_after_seconds < 0
        ):
            raise ValidationError(
                {
                    "stale_after_seconds": (
                        "Stale interval must be a nonnegative integer."
                    )
                }
            )

        return cls.SELECTOR.get_unaggregated_or_stale(
            organization_id,
            context_id=context_id,
            stale_after_seconds=stale_after_seconds,
            now=now,
            limit=limit,
        )

    @classmethod
    def reaggregate_stale(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        stale_after_seconds: int = DEFAULT_STALE_AFTER_SECONDS,
        now: datetime | None = None,
        limit: int | None = None,
        aggregation_version: int | None = None,
    ) -> list[PaymentLinkAnalytics]:
        """Recalculate all currently unaggregated or stale summaries in scope."""
        candidates = cls.get_unaggregated_or_stale(
            organization_id,
            context_id=context_id,
            stale_after_seconds=stale_after_seconds,
            now=now,
            limit=limit,
        )

        payment_link_ids = list(
            candidates.values_list("payment_link_id", flat=True)
        )

        return cls.reaggregate_many(
            payment_link_ids,
            organization_id=organization_id,
            context_id=context_id,
            aggregation_version=aggregation_version,
        )

    @classmethod
    def get_summary(
        cls,
        analytics_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> dict[str, Any]:
        """Return the model's compact, non-sensitive summary."""
        analytics = cls.get_by_id(
            analytics_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if analytics is None:
            raise cls.MODEL.DoesNotExist(
                "Payment-link analytics were not found in the requested scope."
            )

        return analytics.to_summary()

    @classmethod
    def get_summary_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ) -> dict[str, Any] | None:
        analytics = cls.get_by_payment_link(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        return analytics.to_summary() if analytics is not None else None

    @classmethod
    def get_by_organization(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        optimize: bool = True,
    ):
        return cls.SELECTOR.get_by_organization(
            organization_id,
            context_id=context_id,
            optimize=optimize,
        )

    @classmethod
    def get_by_context(
        cls,
        organization_id: Any,
        context_id: Any,
        *,
        optimize: bool = True,
    ):
        return cls.SELECTOR.get_by_context(
            organization_id,
            context_id,
            optimize=optimize,
        )

    @classmethod
    def get_for_payment_links(
        cls,
        payment_link_ids: list[Any] | tuple[Any, ...],
        *,
        organization_id: Any,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_for_payment_links(
            payment_link_ids,
            organization_id=organization_id,
            context_id=context_id,
        )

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
    ):
        cls._validate_datetime_range(
            start=first_event_from,
            end=first_event_to,
            start_field="first_event_from",
            end_field="first_event_to",
        )
        cls._validate_datetime_range(
            start=last_event_from,
            end=last_event_to,
            start_field="last_event_from",
            end_field="last_event_to",
        )
        cls._validate_datetime_range(
            start=last_payment_from,
            end=last_payment_to,
            start_field="last_payment_from",
            end_field="last_payment_to",
        )
        cls._validate_datetime_range(
            start=aggregated_from,
            end=aggregated_to,
            start_field="aggregated_from",
            end_field="aggregated_to",
        )

        for field_name, value in (
            ("minimum_views", minimum_views),
            ("minimum_unique_visitors", minimum_unique_visitors),
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 0
            ):
                raise ValidationError(
                    {field_name: "Value must be a nonnegative integer."}
                )

        if minimum_amount is not None:
            if not isinstance(minimum_amount, Decimal):
                raise ValidationError(
                    {"minimum_amount": "Minimum amount must be a Decimal."}
                )
            if minimum_amount < 0:
                raise ValidationError(
                    {"minimum_amount": "Minimum amount cannot be negative."}
                )

        return cls.SELECTOR.filter_analytics(
            organization_id=organization_id,
            context_id=context_id,
            payment_link_ids=payment_link_ids,
            currency=cls._normalize_currency(currency),
            has_activity=has_activity,
            has_monetary_activity=has_monetary_activity,
            is_stale=is_stale,
            first_event_from=first_event_from,
            first_event_to=first_event_to,
            last_event_from=last_event_from,
            last_event_to=last_event_to,
            last_payment_from=last_payment_from,
            last_payment_to=last_payment_to,
            aggregated_from=aggregated_from,
            aggregated_to=aggregated_to,
            minimum_views=minimum_views,
            minimum_unique_visitors=minimum_unique_visitors,
            minimum_amount=minimum_amount,
            optimize=optimize,
        )

    @classmethod
    def get_active_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_active_analytics(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_inactive_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_inactive_analytics(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_with_monetary_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ):
        return cls.SELECTOR.get_with_monetary_activity(
            organization_id,
            context_id=context_id,
            currency=cls._normalize_currency(currency),
        )

    @classmethod
    def get_stale_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_stale_analytics(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_recently_aggregated(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
    ):
        return cls.SELECTOR.get_recently_aggregated(
            organization_id,
            context_id=context_id,
            since=since,
        )

    @classmethod
    def get_never_aggregated(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_never_aggregated(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_recent_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
        limit: int | None = None,
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_recent_activity(
            organization_id,
            context_id=context_id,
            since=since,
            limit=limit,
        )

    @classmethod
    def get_recent_payments(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        since: datetime | None = None,
        limit: int | None = None,
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_recent_payments(
            organization_id,
            context_id=context_id,
            since=since,
            limit=limit,
        )

    @classmethod
    def get_top_by_metric(
        cls,
        organization_id: Any,
        metric: str,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_top_by_metric(
            organization_id,
            metric,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_top_by_views(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        limit: int = 10,
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_top_by_views(
            organization_id,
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
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_top_by_unique_visitors(
            organization_id,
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
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_top_by_successful_payments(
            organization_id,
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
    ):
        cls._validate_limit(limit)
        return cls.SELECTOR.get_top_by_revenue(
            organization_id,
            context_id=context_id,
            currency=cls._normalize_currency(currency),
            limit=limit,
        )

    @classmethod
    def get_by_aggregation_version(
        cls,
        organization_id: Any,
        aggregation_version: int,
        *,
        context_id: Any | None = None,
    ):
        if (
            isinstance(aggregation_version, bool)
            or not isinstance(aggregation_version, int)
            or aggregation_version < 1
        ):
            raise ValidationError(
                {
                    "aggregation_version": (
                        "Aggregation version must be a positive integer."
                    )
                }
            )

        return cls.SELECTOR.get_by_aggregation_version(
            organization_id,
            aggregation_version,
            context_id=context_id,
        )

    @classmethod
    def get_outdated_aggregation_versions(
        cls,
        organization_id: Any,
        current_version: int,
        *,
        context_id: Any | None = None,
    ):
        if (
            isinstance(current_version, bool)
            or not isinstance(current_version, int)
            or current_version < 1
        ):
            raise ValidationError(
                {
                    "current_version": (
                        "Current aggregation version must be a positive integer."
                    )
                }
            )

        return cls.SELECTOR.get_outdated_aggregation_versions(
            organization_id,
            current_version,
            context_id=context_id,
        )

    @classmethod
    def get_payment_links_with_analytics(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_payment_links_with_analytics(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_summary_values(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_summary_values(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_analytics_for_reporting(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
        last_event_from: datetime | None = None,
        last_event_to: datetime | None = None,
    ):
        return cls.SELECTOR.get_analytics_for_reporting(
            organization_id,
            context_id=context_id,
            currency=cls._normalize_currency(currency),
            last_event_from=last_event_from,
            last_event_to=last_event_to,
        )

    @classmethod
    def get_currency_totals(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_currency_totals(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_aggregate_totals(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> dict[str, Any]:
        return cls.SELECTOR.get_aggregate_totals(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_count(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.SELECTOR.get_count(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_count_with_activity(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.SELECTOR.get_count_with_activity(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_count_stale(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ) -> int:
        return cls.SELECTOR.get_count_stale(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def exists_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        organization_id: Any | None = None,
    ) -> bool:
        return cls.SELECTOR.exists_for_payment_link(
            payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ):
        return cls.SELECTOR.get_queryset_for_export(
            organization_id,
            context_id=context_id,
            currency=cls._normalize_currency(currency),
        )

    @classmethod
    def get_for_reaggregation(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        current_version: int | None = None,
        stale_before: datetime | None = None,
        limit: int | None = None,
    ):
        cls._validate_limit(limit)

        if current_version is not None and (
            isinstance(current_version, bool)
            or not isinstance(current_version, int)
            or current_version < 1
        ):
            raise ValidationError(
                {
                    "current_version": (
                        "Current aggregation version must be a positive integer."
                    )
                }
            )

        return cls.SELECTOR.get_for_reaggregation(
            organization_id,
            context_id=context_id,
            current_version=current_version,
            stale_before=stale_before,
            limit=limit,
        )

    @classmethod
    def get_latest_event_timestamps(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_latest_event_timestamps(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_payment_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
        currency: str | None = None,
    ):
        return cls.SELECTOR.get_payment_performance(
            organization_id,
            context_id=context_id,
            currency=cls._normalize_currency(currency),
        )

    @classmethod
    def get_engagement_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_engagement_performance(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_conversion_performance(
        cls,
        organization_id: Any,
        *,
        context_id: Any | None = None,
    ):
        return cls.SELECTOR.get_conversion_performance(
            organization_id,
            context_id=context_id,
        )