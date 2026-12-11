from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)


class PaymentLinkShareTrackingSelector:
    """
    Query and retrieve payment link share tracking records.

    Provides optimized read operations for individual tracking events,
    share activity, visitor and session histories, event categories,
    geographic information, and engagement analysis.
    """

    ENGAGEMENT_EVENT_TYPES = (
        PaymentLinkShareTracking.EventType.VIEWED,
        PaymentLinkShareTracking.EventType.CLICKED,
        PaymentLinkShareTracking.EventType.OPENED,
        PaymentLinkShareTracking.EventType.COPIED,
        PaymentLinkShareTracking.EventType.DOWNLOADED,
    )

    CONVERSION_EVENT_TYPES = (
        PaymentLinkShareTracking.EventType.CONVERTED,
    )

    LIFECYCLE_EVENT_TYPES = (
        PaymentLinkShareTracking.EventType.CREATED,
        PaymentLinkShareTracking.EventType.SHARED,
        PaymentLinkShareTracking.EventType.EXPIRED,
        PaymentLinkShareTracking.EventType.REVOKED,
    )

    @staticmethod
    def get_queryset(
        *,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """
        Return the base queryset for payment link share tracking records.

        The related share and payment link are selected eagerly because
        tracking records are commonly displayed with their share and
        associated payment link information.
        """
        queryset = PaymentLinkShareTracking.objects.all()

        if optimize:
            queryset = queryset.select_related(
                "share",
                "share__payment_link",
            )

        return queryset

    @classmethod
    def get_tracking(
        cls,
        tracking_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Return a tracking record by primary key, or None if absent."""
        return (
            cls.get_queryset(optimize=optimize)
            .filter(pk=tracking_id)
            .first()
        )

    @classmethod
    def get_tracking_or_raise(
        cls,
        tracking_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking:
        """Return a tracking record by primary key or raise DoesNotExist."""
        return cls.get_queryset(optimize=optimize).get(pk=tracking_id)

    @classmethod
    def list_tracking_records(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        event_type: str | None = None,
        event_types: tuple[str, ...] | list[str] | None = None,
        device_type: str | None = None,
        visitor_id: str | None = None,
        session_id: str | None = None,
        ip_address: str | None = None,
        browser: str | None = None,
        operating_system: str | None = None,
        country_code: str | None = None,
        region: str | None = None,
        city: str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        is_engagement_event: bool | None = None,
        is_conversion_event: bool | None = None,
        is_lifecycle_event: bool | None = None,
        search: str | None = None,
        optimize: bool = True,
        ordering: tuple[str, ...] | list[str] | None = None,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """
        Return tracking records filtered by the supplied criteria.

        All filters are optional. Multiple supplied filters are combined
        using AND semantics. Search matches any supported text field.
        """
        queryset = cls.get_queryset(optimize=optimize)

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        if event_types is not None:
            if event_types:
                queryset = queryset.filter(event_type__in=event_types)
            else:
                return queryset.none()

        if device_type:
            queryset = queryset.filter(device_type=device_type)

        if visitor_id:
            queryset = queryset.filter(
                visitor_id=visitor_id.strip()
            )

        if session_id:
            queryset = queryset.filter(
                session_id=session_id.strip()
            )

        if ip_address:
            queryset = queryset.filter(ip_address=ip_address)

        if browser:
            queryset = queryset.filter(
                browser__icontains=browser.strip()
            )

        if operating_system:
            queryset = queryset.filter(
                operating_system__icontains=operating_system.strip()
            )

        if country_code:
            queryset = queryset.filter(
                country_code__iexact=country_code.strip()
            )

        if region:
            queryset = queryset.filter(
                region__icontains=region.strip()
            )

        if city:
            queryset = queryset.filter(
                city__icontains=city.strip()
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        if created_from is not None:
            queryset = queryset.filter(
                created_at__gte=created_from
            )

        if created_to is not None:
            queryset = queryset.filter(
                created_at__lte=created_to
            )

        if is_engagement_event is True:
            queryset = queryset.filter(
                event_type__in=cls.ENGAGEMENT_EVENT_TYPES
            )
        elif is_engagement_event is False:
            queryset = queryset.exclude(
                event_type__in=cls.ENGAGEMENT_EVENT_TYPES
            )

        if is_conversion_event is True:
            queryset = queryset.filter(
                event_type__in=cls.CONVERSION_EVENT_TYPES
            )
        elif is_conversion_event is False:
            queryset = queryset.exclude(
                event_type__in=cls.CONVERSION_EVENT_TYPES
            )

        if is_lifecycle_event is True:
            queryset = queryset.filter(
                event_type__in=cls.LIFECYCLE_EVENT_TYPES
            )
        elif is_lifecycle_event is False:
            queryset = queryset.exclude(
                event_type__in=cls.LIFECYCLE_EVENT_TYPES
            )

        if search:
            search_term = search.strip()

            if search_term:
                queryset = queryset.filter(
                    Q(visitor_id__icontains=search_term)
                    | Q(session_id__icontains=search_term)
                    | Q(ip_address__icontains=search_term)
                    | Q(user_agent__icontains=search_term)
                    | Q(browser__icontains=search_term)
                    | Q(operating_system__icontains=search_term)
                    | Q(referrer_url__icontains=search_term)
                    | Q(destination_url__icontains=search_term)
                    | Q(country_code__icontains=search_term)
                    | Q(region__icontains=search_term)
                    | Q(city__icontains=search_term)
                    | Q(share__share_token__icontains=search_term)
                    | Q(share__reference__icontains=search_term)
                    | Q(share__recipient_name__icontains=search_term)
                    | Q(share__recipient_email__icontains=search_term)
                    | Q(
                        share__payment_link__name__icontains=search_term
                    )
                    | Q(
                        share__payment_link__title__icontains=search_term
                    )
                )

        if ordering:
            queryset = queryset.order_by(*ordering)

        return queryset.distinct()

    @classmethod
    def list_tracking_for_share(
        cls,
        share_id: UUID | str,
        *,
        event_type: str | None = None,
        device_type: str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking records associated with an individual share."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            share_id=share_id
        )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        if device_type:
            queryset = queryset.filter(device_type=device_type)

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_tracking_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        event_type: str | None = None,
        device_type: str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking records across all shares of a payment link."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            share__payment_link_id=payment_link_id
        )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        if device_type:
            queryset = queryset.filter(device_type=device_type)

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_tracking_for_visitor(
        cls,
        visitor_id: str,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        event_type: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking history associated with an anonymous visitor."""
        if not visitor_id or not visitor_id.strip():
            return cls.get_queryset(optimize=optimize).none()

        queryset = cls.get_queryset(optimize=optimize).filter(
            visitor_id=visitor_id.strip()
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        return queryset

    @classmethod
    def list_tracking_for_session(
        cls,
        session_id: str,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        event_type: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking history associated with a session identifier."""
        if not session_id or not session_id.strip():
            return cls.get_queryset(optimize=optimize).none()

        queryset = cls.get_queryset(optimize=optimize).filter(
            session_id=session_id.strip()
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        return queryset

    @classmethod
    def list_engagement_events(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return view, click, open, copy, and download events."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            event_type__in=cls.ENGAGEMENT_EVENT_TYPES
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_conversion_events(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return payment link share conversion events."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_lifecycle_events(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return creation, sharing, expiration, and revocation events."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            event_type__in=cls.LIFECYCLE_EVENT_TYPES
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_tracking_by_device(
        cls,
        device_type: str,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking records associated with a device category."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            device_type=device_type
        )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        return queryset

    @classmethod
    def list_tracking_by_location(
        cls,
        *,
        country_code: str | None = None,
        region: str | None = None,
        city: str | None = None,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Return tracking records matching geographic criteria."""
        queryset = cls.get_queryset(optimize=optimize)

        if country_code:
            queryset = queryset.filter(
                country_code__iexact=country_code.strip()
            )

        if region:
            queryset = queryset.filter(
                region__icontains=region.strip()
            )

        if city:
            queryset = queryset.filter(
                city__icontains=city.strip()
            )

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        return queryset

    @classmethod
    def get_latest_tracking_for_share(
        cls,
        share_id: UUID | str,
        *,
        event_type: str | None = None,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Return the most recent tracking event for a share."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            share_id=share_id
        )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        return queryset.order_by("-tracked_at", "-created_at").first()

    @classmethod
    def get_latest_tracking_for_visitor(
        cls,
        visitor_id: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Return the most recent tracking event for a visitor."""
        if not visitor_id or not visitor_id.strip():
            return None

        return (
            cls.get_queryset(optimize=optimize)
            .filter(visitor_id=visitor_id.strip())
            .order_by("-tracked_at", "-created_at")
            .first()
        )

    @classmethod
    def get_latest_tracking_for_session(
        cls,
        session_id: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Return the most recent tracking event for a session."""
        if not session_id or not session_id.strip():
            return None

        return (
            cls.get_queryset(optimize=optimize)
            .filter(session_id=session_id.strip())
            .order_by("-tracked_at", "-created_at")
            .first()
        )

    @classmethod
    def count_tracking_records(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
        event_type: str | None = None,
        device_type: str | None = None,
        visitor_id: str | None = None,
        session_id: str | None = None,
        tracked_from: datetime | None = None,
        tracked_to: datetime | None = None,
        **filters: Any,
    ) -> int:
        """Return the number of tracking records matching supplied filters."""
        queryset = cls.get_queryset(optimize=False)

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                share__payment_link_id=payment_link_id
            )

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        if device_type:
            queryset = queryset.filter(device_type=device_type)

        if visitor_id:
            queryset = queryset.filter(
                visitor_id=visitor_id.strip()
            )

        if session_id:
            queryset = queryset.filter(
                session_id=session_id.strip()
            )

        if tracked_from is not None:
            queryset = queryset.filter(
                tracked_at__gte=tracked_from
            )

        if tracked_to is not None:
            queryset = queryset.filter(
                tracked_at__lte=tracked_to
            )

        allowed_filters = {
            "ip_address",
            "browser",
            "operating_system",
            "country_code",
            "region",
            "city",
        }

        for field, value in filters.items():
            if field in allowed_filters and value is not None:
                queryset = queryset.filter(**{field: value})

        return queryset.count()

    @classmethod
    def tracking_exists(
        cls,
        *,
        tracking_id: UUID | str | None = None,
        share_id: UUID | str | None = None,
        event_type: str | None = None,
        visitor_id: str | None = None,
        session_id: str | None = None,
    ) -> bool:
        """Check whether a tracking record matching the criteria exists."""
        queryset = PaymentLinkShareTracking.objects.all()

        if tracking_id is not None:
            queryset = queryset.filter(pk=tracking_id)

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        if event_type:
            queryset = queryset.filter(event_type=event_type)

        if visitor_id:
            queryset = queryset.filter(
                visitor_id=visitor_id.strip()
            )

        if session_id:
            queryset = queryset.filter(
                session_id=session_id.strip()
            )

        if (
            tracking_id is None
            and share_id is None
            and not event_type
            and not visitor_id
            and not session_id
        ):
            return False

        return queryset.exists()

    @classmethod
    def get_tracking_queryset_for_update(
        cls,
        *,
        tracking_id: UUID | str | None = None,
        share_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """
        Return a tracking queryset suitable for transactional row locking.

        Evaluate this queryset inside transaction.atomic() when a tracking
        record must be locked before a concurrent update.
        """
        queryset = PaymentLinkShareTracking.objects.select_for_update()

        if tracking_id is not None:
            queryset = queryset.filter(pk=tracking_id)

        if share_id is not None:
            queryset = queryset.filter(share_id=share_id)

        return queryset

    @classmethod
    def get_tracking_queryset(
        cls,
        *,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Expose the base tracking queryset for composing custom queries."""
        return cls.get_queryset(optimize=optimize)