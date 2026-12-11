from __future__ import annotations

import uuid
from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)


class PaymentLinkForShareTrackingFactory(DjangoModelFactory):
    """Supporting factory for payment links used by tracking tests."""

    class Meta:
        model = PaymentLink

    organization_id = factory.LazyFunction(uuid.uuid4)
    context_id = None
    created_by_id = None
    name = factory.Sequence(lambda n: f"Tracking Payment Link {n}")
    title = factory.Sequence(lambda n: f"Tracking Payment {n}")
    description = ""
    slug = factory.Sequence(lambda n: f"tracking-payment-link-{n}")
    link_type = PaymentLink.LinkType.ONE_TIME
    purpose = PaymentLink.Purpose.GENERAL
    amount_type = PaymentLink.AmountType.FIXED
    amount = Decimal("1500.0000")
    currency = "NGN"
    status = PaymentLink.Status.ACTIVE
    is_active = True
    is_public = True
    requires_authentication = False
    allow_partial_payment = False
    allow_overpayment = False
    max_uses = None
    max_uses_per_customer = None
    usage_count = 0
    starts_at = None
    expires_at = None
    activated_at = factory.LazyFunction(timezone.now)
    completed_at = None
    cancelled_at = None
    metadata = factory.LazyFunction(dict)
    internal_notes = ""


class PaymentLinkShareForTrackingFactory(DjangoModelFactory):
    """Supporting factory for payment link shares used by tracking tests."""

    class Meta:
        model = PaymentLinkShare

    payment_link = factory.SubFactory(PaymentLinkForShareTrackingFactory)
    created_by_id = None
    channel = PaymentLinkShare.Channel.DIRECT
    status = PaymentLinkShare.Status.SHARED
    recipient_name = ""
    recipient_email = ""
    recipient_phone = ""
    recipient_identifier = ""
    share_url = factory.LazyAttribute(
        lambda obj: (
            f"https://example.com/pay/{obj.payment_link.public_token}"
        )
    )
    message = ""
    reference = ""
    shared_at = factory.LazyFunction(timezone.now)
    revoked_at = None
    expires_at = None
    metadata = factory.LazyFunction(dict)


class PaymentLinkShareTrackingFactory(DjangoModelFactory):
    """Factory for PaymentLinkShareTracking model instances."""

    class Meta:
        model = PaymentLinkShareTracking

    share = factory.SubFactory(PaymentLinkShareForTrackingFactory)
    event_type = PaymentLinkShareTracking.EventType.VIEWED
    tracked_at = factory.LazyFunction(timezone.now)
    visitor_id = factory.Sequence(lambda n: f"visitor-{n}")
    session_id = factory.Sequence(lambda n: f"session-{n}")
    ip_address = factory.Faker("ipv4")
    user_agent = factory.Faker("user_agent")
    device_type = PaymentLinkShareTracking.DeviceType.DESKTOP
    browser = "Firefox"
    operating_system = "Linux"
    referrer_url = "https://example.com/"
    destination_url = factory.LazyAttribute(
        lambda obj: obj.share.share_url
    )
    country_code = "NG"
    region = "Lagos"
    city = "Lagos"
    metadata = factory.LazyFunction(dict)