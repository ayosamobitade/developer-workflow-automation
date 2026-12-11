from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)
from core.finance.payment_links.selectors.distribution.payment_link_share_tracking_selector import (
    PaymentLinkShareTrackingSelector,
)


class PaymentLinkShareTrackingServiceError(Exception):
    """Base exception for payment link share tracking service operations."""


class PaymentLinkShareTrackingService:
    """
    Coordinate payment link share tracking operations.

    Read operations delegate to PaymentLinkShareTrackingSelector. Mutations
    are performed transactionally, validate model data before persistence,
    and lock existing records before updating or deleting them.

    Tracking records are event records. Their share association and identity
    are immutable after creation; supported updates are limited to correcting
    event details and associated tracking metadata.
    """

    MODEL = PaymentLinkShareTracking
    SELECTOR = PaymentLinkShareTrackingSelector

    UPDATABLE_FIELDS = frozenset(
        {
            "event_type",
            "tracked_at",
            "visitor_id",
            "session_id",
            "ip_address",
            "user_agent",
            "device_type",
            "browser",
            "operating_system",
            "referrer_url",
            "destination_url",
            "country_code",
            "region",
            "city",
            "metadata",
        }
    )

    @classmethod
    @transaction.atomic
    def create_tracking(
        cls,
        *,
        share: Any,
        event_type: str,
        tracked_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        **event_data: Any,
    ) -> PaymentLinkShareTracking:
        """
        Create and validate a tracking event for a payment link share.

        The model's record_event method performs model validation and
        persistence. The surrounding transaction ensures the operation
        remains atomic when used as part of a larger workflow.
        """
        return cls.MODEL.record_event(
            share=share,
            event_type=event_type,
            tracked_at=tracked_at,
            metadata=metadata,
            **event_data,
        )

    @classmethod
    @transaction.atomic
    def record_event(
        cls,
        *,
        share: Any,
        event_type: str,
        tracked_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        **event_data: Any,
    ) -> PaymentLinkShareTracking:
        """Record an event using the model's validated event creation API."""
        return cls.create_tracking(
            share=share,
            event_type=event_type,
            tracked_at=tracked_at,
            metadata=metadata,
            **event_data,
        )

    @classmethod
    def get_tracking(
        cls,
        tracking_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Retrieve a tracking record by its primary key."""
        return cls.SELECTOR.get_tracking(
            tracking_id,
            optimize=optimize,
        )

    @classmethod
    def get_tracking_or_raise(
        cls,
        tracking_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking:
        """Retrieve a tracking record or raise its model DoesNotExist error."""
        return cls.SELECTOR.get_tracking_or_raise(
            tracking_id,
            optimize=optimize,
        )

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
        """List tracking records matching the supplied filters."""
        return cls.SELECTOR.list_tracking_records(
            share_id=share_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            event_types=event_types,
            device_type=device_type,
            visitor_id=visitor_id,
            session_id=session_id,
            ip_address=ip_address,
            browser=browser,
            operating_system=operating_system,
            country_code=country_code,
            region=region,
            city=city,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            created_from=created_from,
            created_to=created_to,
            is_engagement_event=is_engagement_event,
            is_conversion_event=is_conversion_event,
            is_lifecycle_event=is_lifecycle_event,
            search=search,
            optimize=optimize,
            ordering=ordering,
        )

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
        """List tracking records associated with one share."""
        return cls.SELECTOR.list_tracking_for_share(
            share_id,
            event_type=event_type,
            device_type=device_type,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List tracking records across all shares of a payment link."""
        return cls.SELECTOR.list_tracking_for_payment_link(
            payment_link_id,
            event_type=event_type,
            device_type=device_type,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List tracking history associated with an anonymous visitor."""
        return cls.SELECTOR.list_tracking_for_visitor(
            visitor_id,
            share_id=share_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            optimize=optimize,
        )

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
        """List tracking history associated with a session identifier."""
        return cls.SELECTOR.list_tracking_for_session(
            session_id,
            share_id=share_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            optimize=optimize,
        )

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
        """List view, click, open, copy, and download events."""
        return cls.SELECTOR.list_engagement_events(
            share_id=share_id,
            payment_link_id=payment_link_id,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List conversion events for shares or a payment link."""
        return cls.SELECTOR.list_conversion_events(
            share_id=share_id,
            payment_link_id=payment_link_id,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List creation, sharing, expiration, and revocation events."""
        return cls.SELECTOR.list_lifecycle_events(
            share_id=share_id,
            payment_link_id=payment_link_id,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List tracking records for a device category."""
        return cls.SELECTOR.list_tracking_by_device(
            device_type,
            share_id=share_id,
            payment_link_id=payment_link_id,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=optimize,
        )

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
        """List tracking records matching geographic criteria."""
        return cls.SELECTOR.list_tracking_by_location(
            country_code=country_code,
            region=region,
            city=city,
            share_id=share_id,
            payment_link_id=payment_link_id,
            optimize=optimize,
        )

    @classmethod
    def get_latest_tracking_for_share(
        cls,
        share_id: UUID | str,
        *,
        event_type: str | None = None,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Retrieve the most recent tracking event for a share."""
        return cls.SELECTOR.get_latest_tracking_for_share(
            share_id,
            event_type=event_type,
            optimize=optimize,
        )

    @classmethod
    def get_latest_tracking_for_visitor(
        cls,
        visitor_id: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Retrieve the most recent tracking event for a visitor."""
        return cls.SELECTOR.get_latest_tracking_for_visitor(
            visitor_id,
            optimize=optimize,
        )

    @classmethod
    def get_latest_tracking_for_session(
        cls,
        session_id: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShareTracking | None:
        """Retrieve the most recent tracking event for a session."""
        return cls.SELECTOR.get_latest_tracking_for_session(
            session_id,
            optimize=optimize,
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
        """Count tracking records matching the supplied filters."""
        return cls.SELECTOR.count_tracking_records(
            share_id=share_id,
            payment_link_id=payment_link_id,
            event_type=event_type,
            device_type=device_type,
            visitor_id=visitor_id,
            session_id=session_id,
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            **filters,
        )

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
        """Check whether a tracking record matches the supplied criteria."""
        return cls.SELECTOR.tracking_exists(
            tracking_id=tracking_id,
            share_id=share_id,
            event_type=event_type,
            visitor_id=visitor_id,
            session_id=session_id,
        )

    @classmethod
    def get_tracking_queryset(
        cls,
        *,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """Expose the selector's base queryset for composed read operations."""
        return cls.SELECTOR.get_tracking_queryset(
            optimize=optimize,
        )

    @classmethod
    def get_tracking_queryset_for_update(
        cls,
        *,
        tracking_id: UUID | str | None = None,
        share_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkShareTracking]:
        """
        Return a queryset for row locking.

        The queryset must be evaluated inside transaction.atomic().
        """
        return cls.SELECTOR.get_tracking_queryset_for_update(
            tracking_id=tracking_id,
            share_id=share_id,
        )

    @classmethod
    @transaction.atomic
    def update_tracking(
        cls,
        tracking_id: UUID | str,
        *,
        updates: dict[str, Any] | None = None,
        **fields: Any,
    ) -> PaymentLinkShareTracking:
        """
        Update permitted tracking event fields.

        The record is locked before modification. The share relationship,
        primary key, and timestamp fields managed by Django cannot be
        changed through this operation.
        """
        changes = dict(updates or {})

        overlapping_fields = changes.keys() & fields.keys()
        if overlapping_fields:
            raise ValidationError(
                {
                    field: "The field was supplied more than once."
                    for field in overlapping_fields
                }
            )

        changes.update(fields)

        if not changes:
            raise ValidationError(
                "At least one tracking field must be supplied for update."
            )

        invalid_fields = set(changes) - cls.UPDATABLE_FIELDS
        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This field cannot be updated through the "
                        "tracking service."
                    )
                    for field in sorted(invalid_fields)
                }
            )

        tracking = (
            cls.SELECTOR.get_tracking_queryset_for_update(
                tracking_id=tracking_id,
            )
            .first()
        )

        if tracking is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShareTracking matching '{tracking_id}' does not exist."
            )

        for field, value in changes.items():
            setattr(tracking, field, value)

        tracking.full_clean()
        tracking.save(update_fields=[*changes.keys(), "updated_at"])

        return tracking

    @classmethod
    @transaction.atomic
    def delete_tracking(
        cls,
        tracking_id: UUID | str,
    ) -> tuple[int, dict[str, int]]:
        """
        Delete a tracking record after acquiring a row lock.

        Returns Django's standard deletion result tuple.
        """
        tracking = (
            cls.SELECTOR.get_tracking_queryset_for_update(
                tracking_id=tracking_id,
            )
            .first()
        )

        if tracking is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShareTracking matching '{tracking_id}' does not exist."
            )

        return tracking.delete()

    @classmethod
    @transaction.atomic
    def delete_tracking_for_share(
        cls,
        share_id: UUID | str,
    ) -> tuple[int, dict[str, int]]:
        """
        Delete all tracking records associated with a share.

        The matching records are locked before deletion.
        """
        tracking_records = cls.SELECTOR.get_tracking_queryset_for_update(
            share_id=share_id,
        )

        list(tracking_records.values_list("pk", flat=True))
        return tracking_records.delete()