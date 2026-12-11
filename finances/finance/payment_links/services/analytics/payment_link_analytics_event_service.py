from __future__ import annotations

from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.selectors.analytics.payment_link_analytics_event_selector import (
    PaymentLinkAnalyticsEventSelector,
)


class PaymentLinkAnalyticsEventService:
    """
    Handles payment-link analytics event recording and reporting operations.

    All write operations enforce organization and payment-link ownership.
    Duplicate events are handled through the model's organization-scoped
    deduplication constraint. Read operations delegate to the selector.
    """

    @staticmethod
    def _validate_payment_link(
        organization_id: UUID,
        payment_link_id: UUID,
    ) -> None:
        """
        Ensure the referenced payment link belongs to the supplied organization.

        The payment link is retrieved through the event model's related
        manager so validation does not depend on an additional model import.
        """
        from core.finance.payment_links.models.core.payment_link import (
            PaymentLink,
        )

        if not PaymentLink.objects.filter(
            pk=payment_link_id,
            organization_id=organization_id,
        ).exists():
            raise ValidationError(
                {
                    "payment_link_id": (
                        "The payment link does not exist in this organization."
                    )
                }
            )

    @classmethod
    def create_event(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        event_type: str,
        context_id: UUID | None = None,
        actor_id: UUID | None = None,
        request_id: UUID | None = None,
        event_name: str = "",
        source: str = PaymentLinkAnalyticsEvent.Source.WEB,
        visitor_id: str = "",
        session_key: str = "",
        ip_address: str | None = None,
        user_agent: str = "",
        referrer: str = "",
        request_path: str = "",
        http_method: str = "",
        http_status_code: int | None = None,
        country_code: str = "",
        device_type: str = "",
        device_name: str = "",
        browser_name: str = "",
        browser_version: str = "",
        operating_system: str = "",
        amount: Any | None = None,
        currency: str = "",
        duration_ms: int | None = None,
        is_authenticated: bool = False,
        is_unique_visitor: bool = False,
        is_internal: bool = False,
        deduplication_key: str | None = None,
        metadata: dict[str, Any] | None = None,
        occurred_at: Any | None = None,
    ) -> PaymentLinkAnalyticsEvent:
        """
        Create and validate a payment-link analytics event.

        Raises ValidationError when the payment link is outside the
        organization or the event data violates model validation.
        """
        cls._validate_payment_link(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
        )

        event = PaymentLinkAnalyticsEvent(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            context_id=context_id,
            actor_id=actor_id,
            request_id=request_id,
            event_type=event_type,
            event_name=event_name,
            source=source,
            visitor_id=visitor_id,
            session_key=session_key,
            ip_address=ip_address,
            user_agent=user_agent,
            referrer=referrer,
            request_path=request_path,
            http_method=http_method,
            http_status_code=http_status_code,
            country_code=country_code,
            device_type=device_type,
            device_name=device_name,
            browser_name=browser_name,
            browser_version=browser_version,
            operating_system=operating_system,
            amount=amount,
            currency=currency,
            duration_ms=duration_ms,
            is_authenticated=is_authenticated,
            is_unique_visitor=is_unique_visitor,
            is_internal=is_internal,
            deduplication_key=deduplication_key,
            metadata=metadata if metadata is not None else {},
            occurred_at=occurred_at or timezone.now(),
        )
        event.full_clean()
        event.save()
        return event

    @classmethod
    def record_event(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        event_type: str,
        deduplication_key: str | None = None,
        **event_data: Any,
    ) -> tuple[PaymentLinkAnalyticsEvent, bool]:
        """
        Record an event idempotently when a deduplication key is supplied.

        Returns the event and a boolean indicating whether it was created.
        An existing event is returned only when its payment link matches
        the requested payment link.
        """
        normalized_key = (
            deduplication_key.strip()
            if deduplication_key is not None
            else None
        )

        if normalized_key == "":
            raise ValidationError(
                {
                    "deduplication_key": (
                        "Deduplication key cannot be blank when provided."
                    )
                }
            )

        if normalized_key is not None:
            existing = PaymentLinkAnalyticsEventSelector.get_by_deduplication_key(
                organization_id,
                normalized_key,
            )

            if existing is not None:
                if existing.payment_link_id != payment_link_id:
                    raise ValidationError(
                        {
                            "deduplication_key": (
                                "This deduplication key is already associated "
                                "with another payment link."
                            )
                        }
                    )
                return existing, False

        try:
            with transaction.atomic():
                event = cls.create_event(
                    organization_id=organization_id,
                    payment_link_id=payment_link_id,
                    event_type=event_type,
                    deduplication_key=normalized_key,
                    **event_data,
                )
                return event, True
        except IntegrityError:
            if normalized_key is None:
                raise

            existing = PaymentLinkAnalyticsEventSelector.get_by_deduplication_key(
                organization_id,
                normalized_key,
            )
            if existing is None:
                raise

            if existing.payment_link_id != payment_link_id:
                raise ValidationError(
                    {
                        "deduplication_key": (
                            "This deduplication key is already associated "
                            "with another payment link."
                        )
                    }
                )

            return existing, False

    @classmethod
    def record_view(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        **event_data: Any,
    ) -> tuple[PaymentLinkAnalyticsEvent, bool]:
        """Record a payment-link view event."""
        return cls.record_event(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            **event_data,
        )

    @classmethod
    def record_engagement(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        event_type: str,
        **event_data: Any,
    ) -> tuple[PaymentLinkAnalyticsEvent, bool]:
        """Record a supported visitor engagement event."""
        if event_type not in PaymentLinkAnalyticsEventSelector.ENGAGEMENT_EVENT_TYPES:
            raise ValidationError(
                {"event_type": "The event type is not an engagement event."}
            )

        return cls.record_event(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            **event_data,
        )

    @classmethod
    def record_payment_event(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        event_type: str,
        **event_data: Any,
    ) -> tuple[PaymentLinkAnalyticsEvent, bool]:
        """Record a payment-processing event."""
        if event_type not in PaymentLinkAnalyticsEventSelector.PAYMENT_EVENT_TYPES:
            raise ValidationError(
                {"event_type": "The event type is not a payment event."}
            )

        return cls.record_event(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            **event_data,
        )

    @classmethod
    def record_conversion(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        event_type: str,
        **event_data: Any,
    ) -> tuple[PaymentLinkAnalyticsEvent, bool]:
        """Record a checkout completion or successful payment conversion."""
        if event_type not in PaymentLinkAnalyticsEventSelector.CONVERSION_EVENT_TYPES:
            raise ValidationError(
                {"event_type": "The event type is not a conversion event."}
            )

        return cls.record_event(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            **event_data,
        )

    @classmethod
    def bulk_create_events(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID,
        events: Iterable[dict[str, Any]],
        batch_size: int = 500,
    ) -> list[PaymentLinkAnalyticsEvent]:
        """
        Validate and create multiple events in a single transaction.

        Every event is validated before insertion. Bulk creation does not
        invoke model save methods or model signals.
        """
        cls._validate_payment_link(
            organization_id=organization_id,
            payment_link_id=payment_link_id,
        )

        if batch_size < 1:
            raise ValidationError(
                {"batch_size": "Batch size must be greater than zero."}
            )

        instances: list[PaymentLinkAnalyticsEvent] = []

        for event_data in events:
            payload = dict(event_data)
            payload.pop("organization_id", None)
            payload.pop("payment_link_id", None)

            event = PaymentLinkAnalyticsEvent(
                organization_id=organization_id,
                payment_link_id=payment_link_id,
                **payload,
            )
            event.full_clean()
            instances.append(event)

        if not instances:
            return []

        with transaction.atomic():
            return PaymentLinkAnalyticsEvent.objects.bulk_create(
                instances,
                batch_size=batch_size,
            )

    @classmethod
    def delete_event(
        cls,
        *,
        organization_id: UUID,
        event_id: UUID,
    ) -> bool:
        """Delete an event only when it belongs to the supplied organization."""
        event = PaymentLinkAnalyticsEventSelector.get_by_id(
            organization_id,
            event_id,
        )

        if event is None:
            return False

        event.delete()
        return True

    @classmethod
    def get_event(
        cls,
        *,
        organization_id: UUID,
        event_id: UUID,
    ) -> PaymentLinkAnalyticsEvent | None:
        """Retrieve one event within an organization."""
        return PaymentLinkAnalyticsEventSelector.get_by_id(
            organization_id,
            event_id,
        )

    @classmethod
    def get_event_details(
        cls,
        *,
        organization_id: UUID,
        event_id: UUID,
    ) -> dict[str, Any] | None:
        """Return the safe reporting representation of one event."""
        event = cls.get_event(
            organization_id=organization_id,
            event_id=event_id,
        )
        return event.get_safe_details() if event is not None else None

    @classmethod
    def get_events(
        cls,
        *,
        organization_id: UUID,
        **filters: Any,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return events matching supported selector filters."""
        return PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            **filters,
        )

    @classmethod
    def get_recent_events(
        cls,
        *,
        organization_id: UUID,
        limit: int = 100,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return the most recent events for an organization."""
        if limit < 0:
            raise ValidationError(
                {"limit": "Limit cannot be negative."}
            )

        return PaymentLinkAnalyticsEventSelector.recent(
            organization_id,
            limit=limit,
            payment_link_id=payment_link_id,
            event_types=event_types,
            include_internal=include_internal,
        )

    @classmethod
    def get_event_counts(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        event_type: str | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count events matching the supplied filters."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_events(
            organization_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_event_type_breakdown(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by event type."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_by_event_type(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_source_breakdown(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by event source."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_by_source(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_device_breakdown(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by device type."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_by_device_type(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_country_breakdown(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by country code."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_by_country(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_unique_visitor_count(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count events marked as unique visitors."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.count_unique_visitors(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_distinct_visitor_count(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count distinct non-empty visitor identifiers."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.distinct_visitor_count(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_distinct_session_count(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> int:
        """Count distinct non-empty session identifiers."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.distinct_session_count(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_monetary_totals(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        currency: str | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Return monetary totals grouped by currency.

        Values in different currencies are never combined into one total.
        """
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.monetary_totals(
            organization_id,
            payment_link_id=payment_link_id,
            event_types=event_types,
            currency=currency,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_average_duration(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        event_types: Iterable[str] | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> float | None:
        """Return the average recorded event duration in milliseconds."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.average_duration_ms(
            organization_id,
            payment_link_id=payment_link_id,
            event_types=event_types,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_payment_link_event_counts(
        cls,
        *,
        organization_id: UUID,
        payment_link_ids: Iterable[UUID] | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> list[dict[str, Any]]:
        """Return event counts grouped by payment link."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.payment_link_event_counts(
            organization_id,
            payment_link_ids=payment_link_ids,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_reporting_events(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> QuerySet[PaymentLinkAnalyticsEvent]:
        """Return optimized event records for reporting."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.for_reporting(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @classmethod
    def get_export_values(
        cls,
        *,
        organization_id: UUID,
        payment_link_id: UUID | None = None,
        start: Any | None = None,
        end: Any | None = None,
        include_internal: bool = False,
    ) -> QuerySet:
        """Return lightweight, non-sensitive event values for exports."""
        cls._validate_date_range(start, end)

        return PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id,
            payment_link_id=payment_link_id,
            start=start,
            end=end,
            include_internal=include_internal,
        )

    @staticmethod
    def _validate_date_range(
        start: Any | None,
        end: Any | None,
    ) -> None:
        """Validate inclusive date-range boundaries."""
        if start is not None and end is not None and start > end:
            raise ValidationError(
                {"end": "End date must be greater than or equal to start date."}
            )