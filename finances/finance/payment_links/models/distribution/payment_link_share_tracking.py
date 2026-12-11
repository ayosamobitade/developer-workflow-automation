from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkShareTracking(models.Model):
    """
    Records engagement and activity associated with an individual payment
    link share.

    Each tracking record represents a single event in the lifecycle of a
    shared payment link, such as a view, click, copy, or conversion. Multiple
    tracking records may belong to the same share.
    """

    class EventType(models.TextChoices):
        CREATED = "created", "Created"
        SHARED = "shared", "Shared"
        VIEWED = "viewed", "Viewed"
        CLICKED = "clicked", "Clicked"
        OPENED = "opened", "Opened"
        COPIED = "copied", "Copied"
        DOWNLOADED = "downloaded", "Downloaded"
        CONVERTED = "converted", "Converted"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"
        OTHER = "other", "Other"

    class DeviceType(models.TextChoices):
        DESKTOP = "desktop", "Desktop"
        MOBILE = "mobile", "Mobile"
        TABLET = "tablet", "Tablet"
        BOT = "bot", "Bot"
        UNKNOWN = "unknown", "Unknown"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    share = models.ForeignKey(
        "payment_links.PaymentLinkShare",
        on_delete=models.CASCADE,
        related_name="tracking_records",
        help_text="Individual payment link share associated with this event.",
    )

    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices,
        db_index=True,
        help_text="Type of activity recorded for this payment link share.",
    )

    tracked_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time when the tracking event occurred.",
    )

    visitor_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional anonymous identifier for the visitor.",
    )

    session_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional session identifier associated with the event.",
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address associated with the event, when available.",
    )

    user_agent = models.TextField(
        blank=True,
        default="",
        help_text="Browser or client user-agent string.",
    )

    device_type = models.CharField(
        max_length=20,
        choices=DeviceType.choices,
        default=DeviceType.UNKNOWN,
        db_index=True,
        help_text="Device category associated with the event.",
    )

    browser = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Browser name or identifier, when available.",
    )

    operating_system = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Operating system name or identifier, when available.",
    )

    referrer_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="URL of the page that referred the visitor.",
    )

    destination_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Destination URL associated with the tracking event.",
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="Two-character country code, when available.",
    )

    region = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Geographic region associated with the visitor, when available.",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="City associated with the visitor, when available.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured information about the tracking event.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_share_tracking"

        verbose_name = "Payment Link Share Tracking"
        verbose_name_plural = "Payment Link Share Tracking Records"

        ordering = ["-tracked_at", "-created_at"]

        indexes = [
            models.Index(
                fields=["share", "event_type"],
                name="plst_share_event_idx",
            ),
            models.Index(
                fields=["share", "tracked_at"],
                name="plst_share_tracked_idx",
            ),
            models.Index(
                fields=["event_type", "tracked_at"],
                name="plst_event_tracked_idx",
            ),
            models.Index(
                fields=["visitor_id", "tracked_at"],
                name="plst_visitor_tracked_idx",
            ),
            models.Index(
                fields=["session_id", "tracked_at"],
                name="plst_session_tracked_idx",
            ),
            models.Index(
                fields=["device_type", "tracked_at"],
                name="plst_device_tracked_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(country_code="")
                    | Q(country_code__regex=r"^[A-Za-z]{2}$")
                ),
                name="plst_valid_country_code",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_event_type_display()} - "
            f"{self.share.share_token} ({self.tracked_at.isoformat()})"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Tracking metadata must be a dictionary."
            )

        if self.country_code and (
            len(self.country_code) != 2
            or not self.country_code.isalpha()
        ):
            errors["country_code"] = (
                "Country code must contain exactly two alphabetic characters."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_engagement_event(self) -> bool:
        return self.event_type in {
            self.EventType.VIEWED,
            self.EventType.CLICKED,
            self.EventType.OPENED,
            self.EventType.COPIED,
            self.EventType.DOWNLOADED,
        }

    @property
    def is_conversion_event(self) -> bool:
        return self.event_type == self.EventType.CONVERTED

    @property
    def is_lifecycle_event(self) -> bool:
        return self.event_type in {
            self.EventType.CREATED,
            self.EventType.SHARED,
            self.EventType.EXPIRED,
            self.EventType.REVOKED,
        }

    @classmethod
    def record_event(
        cls,
        *,
        share,
        event_type: str,
        tracked_at=None,
        metadata: dict | None = None,
        **event_data,
    ) -> PaymentLinkShareTracking:
        """
        Create a tracking record for a payment link share event.

        The method validates the supplied event data before persisting it.
        """
        tracking = cls(
            share=share,
            event_type=event_type,
            tracked_at=tracked_at or timezone.now(),
            metadata=metadata if metadata is not None else {},
            **event_data,
        )

        tracking.full_clean()
        tracking.save()

        return tracking