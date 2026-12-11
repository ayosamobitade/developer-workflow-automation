from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable
from uuid import UUID

from django.db.models import Count, QuerySet, Sum
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)


class PaymentLinkAnalyticsEventSelector:
    """
    Provides optimized, tenant-scoped queries for payment-link analytics events.

    Selector methods return querysets or aggregated data without modifying
    records. Organization scoping is explicit to prevent cross-tenant access.
    """

    DEFAULT_ORDERING = ("-occurred_at", "-created_at")
    CONVERSION_EVENT_TYPES = (
        PaymentLinkAnalyticsEvent.EventType.CHECKOUT_COMPLETED,
        PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
    )
    PAYMENT_EVENT_TYPES = (
        PaymentLinkAnalyticsEvent.EventType.PAYMENT_INITIATED,
        PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
        PaymentLinkAnalyticsEvent.EventType.PAYMENT_CANCELLED,
    )
    ENGAGEMENT_EVENT_TYPES = (
        PaymentLinkAnalyticsEvent.EventType.VIEW,
        PaymentLinkAnalyticsEvent.EventType.CLICK,
        PaymentLinkAnalyticsEvent.EventType.SHARE,
        PaymentLinkAnalyticsEvent.EventType.COPY,
        PaymentLinkAnalyticsEvent.EventType.REDIRECT,
        PaymentLinkAnalyticsEvent.EventType.DOWNLOAD,
    )

    @classmethod
    def base_queryset(cls) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return the default event queryset."""
        return PaymentLinkAnalyticsEvent.objects.all()

    @classmethod
    def optimized_queryset(cls) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """
        Return events with their payment link loaded to avoid N+1 queries.

        The related payment link is selected because event consumers commonly
        need its identifiers and descriptive fields.
        """
        return cls.base_queryset().select_related("payment_link")

    @classmethod
    def for_organization(
        cls,
        organization_id: UUID,
        *,
        include_internal: bool = True,
        include_related: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events belonging to one organization."""
        queryset = (
            cls.optimized_queryset()
            if include_related
            else cls.base_queryset()
        )
        queryset = queryset.filter(organization_id=organization_id)

        if not include_internal:
            queryset = queryset.filter(is_internal=False)

        return queryset

    @classmethod
    def for_context(
        cls,
        organization_id: UUID,
        context_id: UUID | None,
        *,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events for an organization and its specified context."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )
        return queryset.filter(context_id=context_id)

    @classmethod
    def for_payment_link(
        cls,
        organization_id: UUID,
        payment_link_id: UUID,
        *,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a payment link in an organization."""
        return cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(payment_link_id=payment_link_id)

    @classmethod
    def get_by_id(
        cls,
        organization_id: UUID,
        event_id: UUID,
    ) -> PaymentLinkAnalyticsEvent | None:
        """Retrieve one event by ID within an organization."""
        return (
            cls.optimized_queryset()
            .filter(
                organization_id=organization_id,
                pk=event_id,
            )
            .first()
        )

    @classmethod
    def get_by_deduplication_key(
        cls,
        organization_id: UUID,
        deduplication_key: str,
    ) -> PaymentLinkAnalyticsEvent | None:
        """Retrieve an event using its organization-scoped deduplication key."""
        return (
            cls.optimized_queryset()
            .filter(
                organization_id=organization_id,
                deduplication_key=deduplication_key,
            )
            .first()
        )

    @classmethod
    def get_by_request_id(
        cls,
        organization_id: UUID,
        request_id: UUID,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a request identifier."""
        return cls.for_organization(organization_id).filter(
            request_id=request_id
        )

    @classmethod
    def filter_events(
        cls,
        organization_id: UUID,
        *,
        context_id: UUID | None = None,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        sources: Iterable[str] | None = None,
        device_types: Iterable[str] | None = None,
        actor_id: UUID | None = None,
        visitor_id: str | None = None,
        session_key: str | None = None,
        request_id: UUID | None = None,
        country_code: str | None = None,
        browser_name: str | None = None,
        operating_system: str | None = None,
        is_authenticated: bool | None = None,
        is_unique_visitor: bool | None = None,
        is_internal: bool | None = None,
        has_monetary_value: bool | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        minimum_amount: Decimal | None = None,
        maximum_amount: Decimal | None = None,
        ordering: Iterable[str] | None = None,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """
        Apply supported filters to an organization-scoped event queryset.

        Optional filters are applied only when supplied. Date and amount
        boundaries are inclusive.
        """
        queryset = cls.for_organization(organization_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if event_types is not None:
            event_types = tuple(event_types)
            if event_types:
                queryset = queryset.filter(event_type__in=event_types)
            else:
                return queryset.none()

        if sources is not None:
            sources = tuple(sources)
            if sources:
                queryset = queryset.filter(source__in=sources)
            else:
                return queryset.none()

        if device_types is not None:
            device_types = tuple(device_types)
            if device_types:
                queryset = queryset.filter(device_type__in=device_types)
            else:
                return queryset.none()

        if actor_id is not None:
            queryset = queryset.filter(actor_id=actor_id)

        if visitor_id is not None:
            queryset = queryset.filter(visitor_id=visitor_id)

        if session_key is not None:
            queryset = queryset.filter(session_key=session_key)

        if request_id is not None:
            queryset = queryset.filter(request_id=request_id)

        if country_code is not None:
            queryset = queryset.filter(country_code=country_code.upper())

        if browser_name is not None:
            queryset = queryset.filter(
                browser_name__iexact=browser_name.strip()
            )

        if operating_system is not None:
            queryset = queryset.filter(
                operating_system__iexact=operating_system.strip()
            )

        if is_authenticated is not None:
            queryset = queryset.filter(is_authenticated=is_authenticated)

        if is_unique_visitor is not None:
            queryset = queryset.filter(is_unique_visitor=is_unique_visitor)

        if is_internal is not None:
            queryset = queryset.filter(is_internal=is_internal)

        if has_monetary_value is True:
            queryset = queryset.filter(amount__isnull=False)
        elif has_monetary_value is False:
            queryset = queryset.filter(amount__isnull=True)

        if occurred_after is not None:
            queryset = queryset.filter(occurred_at__gte=occurred_after)

        if occurred_before is not None:
            queryset = queryset.filter(occurred_at__lte=occurred_before)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        if minimum_amount is not None:
            queryset = queryset.filter(amount__gte=minimum_amount)

        if maximum_amount is not None:
            queryset = queryset.filter(amount__lte=maximum_amount)

        return queryset.order_by(
            *(ordering or cls.DEFAULT_ORDERING)
        )

    @classmethod
    def in_date_range(
        cls,
        organization_id: UUID,
        start: datetime,
        end: datetime,
        *,
        payment_link_id: UUID | None = None,
        context_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events occurring within an inclusive date range."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(
            occurred_at__gte=start,
            occurred_at__lte=end,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def today(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events occurring today in the active Django timezone."""
        now = timezone.localtime()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

        return cls.in_date_range(
            organization_id,
            start,
            end,
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def recent(
        cls,
        organization_id: UUID,
        *,
        limit: int = 100,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return the most recent events, optionally limited to a payment link."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if event_types is not None:
            event_types = tuple(event_types)
            if not event_types:
                return queryset.none()
            queryset = queryset.filter(event_type__in=event_types)

        return queryset.order_by(*cls.DEFAULT_ORDERING)[:max(limit, 0)]

    @classmethod
    def views(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return view events."""
        return cls._events_of_types(
            organization_id,
            (PaymentLinkAnalyticsEvent.EventType.VIEW,),
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def engagement_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return visitor engagement events."""
        return cls._events_of_types(
            organization_id,
            cls.ENGAGEMENT_EVENT_TYPES,
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def conversion_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return checkout completion and successful payment events."""
        return cls._events_of_types(
            organization_id,
            cls.CONVERSION_EVENT_TYPES,
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def payment_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return payment processing events."""
        return cls._events_of_types(
            organization_id,
            cls.PAYMENT_EVENT_TYPES,
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def successful_payments(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return successful payment events."""
        return cls._events_of_types(
            organization_id,
            (PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,),
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def failed_payments(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return failed payment events."""
        return cls._events_of_types(
            organization_id,
            (PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,),
            payment_link_id=payment_link_id,
            include_internal=include_internal,
        )

    @classmethod
    def anonymous_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events without an authenticated actor."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(
            is_authenticated=False,
            actor_id__isnull=True,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def authenticated_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events generated by authenticated actors."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(is_authenticated=True)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def unique_visitor_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events marked as representing unique visitors."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(is_unique_visitor=True)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_for_visitor(
        cls,
        organization_id: UUID,
        visitor_id: str,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a visitor identifier."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(visitor_id=visitor_id)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_for_session(
        cls,
        organization_id: UUID,
        session_key: str,
        *,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a session identifier."""
        return cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(
            session_key=session_key
        ).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_for_actor(
        cls,
        organization_id: UUID,
        actor_id: UUID,
        *,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with an authenticated actor identifier."""
        return cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(
            actor_id=actor_id
        ).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_from_source(
        cls,
        organization_id: UUID,
        source: str,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = True,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events generated through a particular source."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(source=source)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_from_device(
        cls,
        organization_id: UUID,
        device_type: str,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a particular device category."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(device_type=device_type)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_from_country(
        cls,
        organization_id: UUID,
        country_code: str,
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events associated with a country code."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(country_code=country_code.upper())

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_with_monetary_value(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        currency: str | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events that record a monetary amount."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(amount__isnull=False)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if currency is not None:
            queryset = queryset.filter(currency=currency.upper())

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def events_with_duration(
        cls,
        organization_id: UUID,
        *,
        minimum_duration_ms: int | None = None,
        maximum_duration_ms: int | None = None,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events with recorded durations and optional duration bounds."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(duration_ms__isnull=False)

        if minimum_duration_ms is not None:
            queryset = queryset.filter(
                duration_ms__gte=minimum_duration_ms
            )

        if maximum_duration_ms is not None:
            queryset = queryset.filter(
                duration_ms__lte=maximum_duration_ms
            )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def _events_of_types(
        cls,
        organization_id: UUID,
        event_types: Iterable[str],
        *,
        payment_link_id: UUID | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Build a scoped queryset for a fixed collection of event types."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(event_type__in=tuple(event_types))

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def count_events(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        event_type: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count events matching the supplied organization-scoped filters."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if event_type is not None:
            queryset = queryset.filter(event_type=event_type)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.count()

    @classmethod
    def count_by_event_type(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by event type."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("event_type")
            .annotate(event_count=Count("id"))
            .order_by("-event_count", "event_type")
        )

    @classmethod
    def count_by_source(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by source."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("source")
            .annotate(event_count=Count("id"))
            .order_by("-event_count", "source")
        )

    @classmethod
    def count_by_device_type(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by device type."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("device_type")
            .annotate(event_count=Count("id"))
            .order_by("-event_count", "device_type")
        )

    @classmethod
    def count_by_country(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by country code."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).exclude(country_code="")

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("country_code")
            .annotate(event_count=Count("id"))
            .order_by("-event_count", "country_code")
        )

    @classmethod
    def count_unique_visitors(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count events marked as unique visitors."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(is_unique_visitor=True)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.count()

    @classmethod
    def distinct_visitor_count(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count distinct non-empty visitor identifiers."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).exclude(visitor_id="")

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.values("visitor_id").distinct().count()

    @classmethod
    def distinct_session_count(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count distinct non-empty session identifiers."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).exclude(session_key="")

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.values("session_key").distinct().count()

    @classmethod
    def monetary_totals(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        currency: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Return monetary totals grouped by currency.

        Grouping by currency avoids adding unlike currencies into one total.
        """
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(amount__isnull=False)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if event_types is not None:
            event_types = tuple(event_types)
            if not event_types:
                return []
            queryset = queryset.filter(event_type__in=event_types)

        if currency is not None:
            queryset = queryset.filter(currency=currency.upper())

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("currency")
            .annotate(
                total_amount=Sum("amount"),
                event_count=Count("id"),
            )
            .order_by("currency")
        )

    @classmethod
    def average_duration_ms(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> float | None:
        """Return the average recorded duration for matching events."""
        from django.db.models import Avg

        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).filter(duration_ms__isnull=False)

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if event_types is not None:
            event_types = tuple(event_types)
            if not event_types:
                return None
            queryset = queryset.filter(event_type__in=event_types)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.aggregate(average=Avg("duration_ms"))["average"]

    @classmethod
    def payment_link_event_counts(
        cls,
        organization_id: UUID,
        *,
        payment_link_ids: Iterable[UUID] | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by payment link."""
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        )

        if payment_link_ids is not None:
            payment_link_ids = tuple(payment_link_ids)
            if not payment_link_ids:
                return []
            queryset = queryset.filter(payment_link_id__in=payment_link_ids)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return list(
            queryset.values("payment_link_id")
            .annotate(event_count=Count("id"))
            .order_by("-event_count", "payment_link_id")
        )

    @classmethod
    def lightweight_values(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> QuerySet:
        """
        Return a lightweight values queryset for reporting and exports.

        Sensitive request details, raw IP addresses, user-agent strings,
        session keys, and arbitrary metadata are deliberately excluded.
        """
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
            include_related=False,
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.values(
            "id",
            "payment_link_id",
            "organization_id",
            "context_id",
            "event_type",
            "event_name",
            "source",
            "visitor_id",
            "country_code",
            "device_type",
            "browser_name",
            "operating_system",
            "amount",
            "currency",
            "duration_ms",
            "is_authenticated",
            "is_unique_visitor",
            "is_internal",
            "occurred_at",
            "created_at",
        ).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def for_reporting(
        cls,
        organization_id: UUID,
        *,
        payment_link_id: UUID | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """
        Return events optimized for reporting without loading sensitive fields.

        Related payment-link access remains optimized through select_related.
        """
        queryset = cls.for_organization(
            organization_id,
            include_internal=include_internal,
        ).defer(
            "ip_address",
            "user_agent",
            "referrer",
            "request_path",
            "http_method",
            "http_status_code",
            "session_key",
            "request_id",
            "deduplication_key",
            "metadata",
        )

        if payment_link_id is not None:
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        return queryset.order_by(*cls.DEFAULT_ORDERING)