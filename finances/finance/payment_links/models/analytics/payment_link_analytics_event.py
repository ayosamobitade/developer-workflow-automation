from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkAnalyticsEvent(models.Model):
    """
    Records an individual event associated with a payment link.

    Events provide the raw activity data used by payment-link analytics,
    reporting, conversion tracking, and usage analysis.

    Events retain organization and context identifiers for efficient
    tenant-scoped queries. They are associated with a payment link but
    do not represent financial transactions themselves.
    """

    class EventType(models.TextChoices):
        VIEW = "view", "Viewed"
        CLICK = "click", "Clicked"
        SHARE = "share", "Shared"
        COPY = "copy", "Link Copied"
        REDIRECT = "redirect", "Redirected"
        CHECKOUT_STARTED = "checkout_started", "Checkout Started"
        CHECKOUT_COMPLETED = "checkout_completed", "Checkout Completed"
        PAYMENT_INITIATED = "payment_initiated", "Payment Initiated"
        PAYMENT_SUCCEEDED = "payment_succeeded", "Payment Succeeded"
        PAYMENT_FAILED = "payment_failed", "Payment Failed"
        PAYMENT_CANCELLED = "payment_cancelled", "Payment Cancelled"
        DOWNLOAD = "download", "Downloaded"
        OTHER = "other", "Other"

    class Source(models.TextChoices):
        WEB = "web", "Web"
        API = "api", "API"
        EMBED = "embed", "Embedded"
        WEBHOOK = "webhook", "Webhook"
        SYSTEM = "system", "System"
        OTHER = "other", "Other"

    class DeviceType(models.TextChoices):
        DESKTOP = "desktop", "Desktop"
        MOBILE = "mobile", "Mobile"
        TABLET = "tablet", "Tablet"
        BOT = "bot", "Bot"
        OTHER = "other", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="analytics_events",
        help_text="Payment link associated with this analytics event.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns the payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with the payment link.",
    )

    actor_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the authenticated user or actor who triggered the event.",
    )

    request_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional request identifier used to correlate related events.",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        db_index=True,
        help_text="Type of activity recorded for the payment link.",
    )

    event_name = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Optional application-specific name describing the event.",
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.WEB,
        db_index=True,
        help_text="Application channel through which the event was generated.",
    )

    visitor_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        db_index=True,
        help_text="Pseudonymous identifier used to recognize a visitor across events.",
    )

    session_key = models.CharField(
        max_length=128,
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

    referrer = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="URL of the page or source that referred the visitor.",
    )

    request_path = models.CharField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Request path associated with the event.",
    )

    http_method = models.CharField(
        max_length=10,
        blank=True,
        default="",
        help_text="HTTP method associated with the event, when applicable.",
    )

    http_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="HTTP response status associated with the event, when applicable.",
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        default="",
        validators=[
            RegexValidator(
                regex=r"^[A-Z]{2}$",
                message="Country code must contain two uppercase letters.",
            )
        ],
        help_text="ISO 3166-1 alpha-2 country code, when available.",
    )

    device_type = models.CharField(
        max_length=20,
        choices=DeviceType.choices,
        blank=True,
        default="",
        db_index=True,
        help_text="Device category associated with the event.",
    )

    device_name = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Optional device name or model.",
    )

    browser_name = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Browser name associated with the event.",
    )

    browser_version = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Browser version associated with the event.",
    )

    operating_system = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Operating system associated with the event.",
    )

    amount = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0")),
        ],
        help_text="Optional monetary value associated with the event.",
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        default="",
        validators=[
            RegexValidator(
                regex=r"^[A-Z]{3}$",
                message="Currency must be a three-character uppercase currency code.",
            )
        ],
        help_text="ISO currency code associated with the optional event amount.",
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional event duration or elapsed time in milliseconds.",
    )

    is_authenticated = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the event was generated by an authenticated actor.",
    )

    is_unique_visitor = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this event represents a visitor counted as unique.",
    )

    is_internal = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the event originated from an internal organization user or process.",
    )

    deduplication_key = models.CharField(
        max_length=128,
        null=True,
        blank=True,
        help_text="Optional organization-scoped key used to prevent duplicate events.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured, non-sensitive event attributes.",
    )

    occurred_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time when the event actually occurred.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_link_analytics_events"

        verbose_name = "Payment Link Analytics Event"
        verbose_name_plural = "Payment Link Analytics Events"

        ordering = ["-occurred_at", "-created_at"]

        indexes = [
            models.Index(
                fields=["organization_id", "occurred_at"],
                name="plae_org_occurred_idx",
            ),
            models.Index(
                fields=["organization_id", "event_type", "occurred_at"],
                name="plae_org_type_date_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "occurred_at"],
                name="plae_org_ctx_date_idx",
            ),
            models.Index(
                fields=["payment_link", "occurred_at"],
                name="plae_link_occurred_idx",
            ),
            models.Index(
                fields=["payment_link", "event_type", "occurred_at"],
                name="plae_link_type_date_idx",
            ),
            models.Index(
                fields=["organization_id", "visitor_id", "occurred_at"],
                name="plae_org_visitor_idx",
            ),
            models.Index(
                fields=["organization_id", "source", "occurred_at"],
                name="plae_org_source_date_idx",
            ),
            models.Index(
                fields=["event_type", "source", "occurred_at"],
                name="plae_type_source_date_idx",
            ),
            models.Index(
                fields=["session_key", "occurred_at"],
                name="plae_session_date_idx",
            ),
            models.Index(
                fields=["request_id"],
                name="plae_request_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__isnull=True) | Q(amount__gte=0),
                name="plae_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(duration_ms__isnull=True) | Q(duration_ms__gte=0),
                name="plae_duration_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(http_status_code__isnull=True)
                    | Q(http_status_code__gte=100, http_status_code__lte=599)
                ),
                name="plae_http_status_valid",
            ),
            models.UniqueConstraint(
                fields=["organization_id", "deduplication_key"],
                condition=Q(deduplication_key__isnull=False),
                name="plae_org_dedupe_unique",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_event_type_display()} event "
            f"for payment link {self.payment_link_id} "
            f"at {self.occurred_at.isoformat()}"
        )

    def clean(self) -> None:
        super().clean()

        errors: dict[str, str] = {}

        if not self.organization_id:
            errors["organization_id"] = (
                "An analytics event must belong to an organization."
            )

        if self.payment_link_id:
            link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )

            if (
                link_organization_id is not None
                and link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

            link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )

            if link_context_id != self.context_id:
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if self.event_type not in self.EventType.values:
            errors["event_type"] = "Unsupported payment link analytics event type."

        if self.source not in self.Source.values:
            errors["source"] = "Unsupported analytics event source."

        if self.device_type and self.device_type not in self.DeviceType.values:
            errors["device_type"] = "Unsupported analytics event device type."

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Analytics event metadata must be provided as a dictionary."
            )

        if self.amount is not None:
            if not isinstance(self.amount, Decimal):
                errors["amount"] = "Event amount must be a Decimal value."
            elif self.amount < 0:
                errors["amount"] = "Event amount cannot be negative."

        if self.amount is not None and not self.currency:
            errors["currency"] = (
                "A currency code is required when an event amount is provided."
            )

        if self.currency and (
            len(self.currency) != 3 or not self.currency.isalpha()
        ):
            errors["currency"] = (
                "Currency must be a three-character uppercase currency code."
            )
        elif self.currency and self.currency != self.currency.upper():
            errors["currency"] = (
                "Currency must be provided using uppercase characters."
            )

        if self.country_code and (
            len(self.country_code) != 2
            or not self.country_code.isalpha()
            or self.country_code != self.country_code.upper()
        ):
            errors["country_code"] = (
                "Country code must contain two uppercase letters."
            )

        if self.http_method:
            normalized_method = self.http_method.strip().upper()

            if not normalized_method.isalpha():
                errors["http_method"] = (
                    "HTTP method must contain alphabetic characters only."
                )
            else:
                self.http_method = normalized_method

        if self.http_status_code is not None:
            if not 100 <= self.http_status_code <= 599:
                errors["http_status_code"] = (
                    "HTTP status code must be between 100 and 599."
                )

        if self.duration_ms is not None and self.duration_ms < 0:
            errors["duration_ms"] = (
                "Event duration cannot be negative."
            )

        if self.deduplication_key is not None:
            self.deduplication_key = self.deduplication_key.strip()

            if not self.deduplication_key:
                errors["deduplication_key"] = (
                    "Deduplication key cannot be blank when provided."
                )

        if self.visitor_id:
            self.visitor_id = self.visitor_id.strip()

        if self.session_key:
            self.session_key = self.session_key.strip()

        if self.country_code:
            self.country_code = self.country_code.strip().upper()

        if self.currency:
            self.currency = self.currency.strip().upper()

        if errors:
            raise ValidationError(errors)

    @property
    def is_conversion_event(self) -> bool:
        """Return whether this event represents a checkout or payment conversion."""
        return self.event_type in {
            self.EventType.CHECKOUT_COMPLETED,
            self.EventType.PAYMENT_SUCCEEDED,
        }

    @property
    def is_payment_event(self) -> bool:
        """Return whether this event is related to payment processing."""
        return self.event_type in {
            self.EventType.PAYMENT_INITIATED,
            self.EventType.PAYMENT_SUCCEEDED,
            self.EventType.PAYMENT_FAILED,
            self.EventType.PAYMENT_CANCELLED,
        }

    @property
    def is_engagement_event(self) -> bool:
        """Return whether this event represents visitor engagement."""
        return self.event_type in {
            self.EventType.VIEW,
            self.EventType.CLICK,
            self.EventType.SHARE,
            self.EventType.COPY,
            self.EventType.REDIRECT,
            self.EventType.DOWNLOAD,
        }

    @property
    def has_visitor_identifier(self) -> bool:
        """Return whether the event has a visitor identifier."""
        return bool(self.visitor_id)

    @property
    def has_session_identifier(self) -> bool:
        """Return whether the event has a session identifier."""
        return bool(self.session_key)

    @property
    def has_actor(self) -> bool:
        """Return whether the event is associated with an actor."""
        return self.actor_id is not None

    @property
    def has_monetary_value(self) -> bool:
        """Return whether the event records a monetary value."""
        return self.amount is not None

    @property
    def is_anonymous(self) -> bool:
        """Return whether the event was generated without an authenticated actor."""
        return not self.is_authenticated and self.actor_id is None

    @property
    def age_in_seconds(self) -> float:
        """Return the elapsed time since the event occurred."""
        return max(
            (timezone.now() - self.occurred_at).total_seconds(),
            0.0,
        )

    def get_safe_details(self) -> dict[str, object]:
        """
        Return a non-sensitive representation suitable for analytics reporting.

        Raw IP addresses, user-agent strings, request identifiers, session
        identifiers, and arbitrary metadata are excluded.
        """
        return {
            "id": str(self.pk),
            "payment_link_id": str(self.payment_link_id),
            "organization_id": str(self.organization_id),
            "context_id": (
                str(self.context_id)
                if self.context_id is not None
                else None
            ),
            "event_type": self.event_type,
            "event_name": self.event_name,
            "source": self.source,
            "device_type": self.device_type,
            "country_code": self.country_code,
            "amount": (
                str(self.amount)
                if self.amount is not None
                else None
            ),
            "currency": self.currency,
            "duration_ms": self.duration_ms,
            "is_authenticated": self.is_authenticated,
            "is_unique_visitor": self.is_unique_visitor,
            "is_internal": self.is_internal,
            "occurred_at": self.occurred_at,
            "created_at": self.created_at,
        }