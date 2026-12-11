import uuid
from decimal import Decimal

import factory
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAnalyticsEventFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkAnalyticsEvent

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    actor_id = None
    request_id = factory.LazyFunction(uuid.uuid4)

    event_type = PaymentLinkAnalyticsEvent.EventType.VIEW
    event_name = factory.LazyAttribute(
        lambda obj: obj.event_type.replace("_", " ").title()
    )
    source = PaymentLinkAnalyticsEvent.Source.WEB

    visitor_id = factory.Sequence(
        lambda n: f"visitor-{n:08d}"
    )
    session_key = factory.Sequence(
        lambda n: f"session-{n:08d}"
    )

    ip_address = "192.0.2.10"
    user_agent = (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    )
    referrer = "https://example.com/"
    request_path = "/payments/example-link/"
    http_method = "GET"
    http_status_code = 200

    country_code = "NG"
    device_type = PaymentLinkAnalyticsEvent.DeviceType.DESKTOP
    device_name = "Desktop"
    browser_name = "Chrome"
    browser_version = "120.0"
    operating_system = "Linux"

    amount = None
    currency = ""
    duration_ms = 1250

    is_authenticated = False
    is_unique_visitor = True
    is_internal = False

    deduplication_key = factory.Sequence(
        lambda n: f"payment-link-event-{n:08d}"
    )

    metadata = factory.LazyFunction(
        lambda: {
            "campaign": "default",
            "source_detail": "direct",
        }
    )

    occurred_at = factory.LazyFunction(timezone.now)

    @factory.post_generation
    def authenticated(self, create, extracted, **kwargs):
        if extracted:
            self.is_authenticated = True
            if self.actor_id is None:
                self.actor_id = uuid.uuid4()

            if create:
                self.save(update_fields=["is_authenticated", "actor_id"])

    @factory.post_generation
    def anonymous(self, create, extracted, **kwargs):
        if extracted:
            self.is_authenticated = False
            self.actor_id = None

            if create:
                self.save(update_fields=["is_authenticated", "actor_id"])

    @classmethod
    def create_for_event_type(cls, event_type, **kwargs):
        return cls.create(
            event_type=event_type,
            event_name=event_type.replace("_", " ").title(),
            **kwargs,
        )

    @classmethod
    def create_payment_event(cls, **kwargs):
        return cls.create(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            amount=Decimal("1500.00"),
            currency="NGN",
            **kwargs,
        )

    @classmethod
    def create_conversion_event(cls, **kwargs):
        return cls.create(
            event_type=PaymentLinkAnalyticsEvent.EventType.CHECKOUT_COMPLETED,
            **kwargs,
        )

    @classmethod
    def create_authenticated_event(cls, **kwargs):
        return cls.create(
            is_authenticated=True,
            actor_id=kwargs.pop("actor_id", uuid.uuid4()),
            **kwargs,
        )

    @classmethod
    def create_anonymous_event(cls, **kwargs):
        return cls.create(
            is_authenticated=False,
            actor_id=None,
            **kwargs,
        )