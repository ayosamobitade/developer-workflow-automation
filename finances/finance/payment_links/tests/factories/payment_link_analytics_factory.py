import factory
from decimal import Decimal
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics import (
    PaymentLinkAnalytics,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAnalyticsFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkAnalytics

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    total_views = 100
    unique_views = 75
    total_clicks = 30
    total_shares = 10
    total_copies = 5
    total_redirects = 8
    total_checkout_starts = 20
    total_checkout_completions = 12
    total_payment_attempts = 12
    total_successful_payments = 10
    total_failed_payments = 1
    total_cancelled_payments = 1
    total_downloads = 3

    total_unique_visitors = 75
    total_sessions = 90
    total_authenticated_events = 15
    total_internal_events = 2

    total_event_duration_ms = 150000
    events_with_duration = 50

    total_amount = Decimal("125000.0000")
    currency = "NGN"

    first_event_at = factory.LazyFunction(
        lambda: timezone.now() - timezone.timedelta(days=7)
    )
    last_event_at = factory.LazyFunction(timezone.now)
    last_viewed_at = factory.LazyAttribute(
        lambda obj: obj.last_event_at - timezone.timedelta(minutes=10)
    )
    last_checkout_at = factory.LazyAttribute(
        lambda obj: obj.last_event_at - timezone.timedelta(minutes=5)
    )
    last_payment_at = factory.LazyAttribute(
        lambda obj: obj.last_event_at - timezone.timedelta(minutes=2)
    )
    last_aggregated_at = factory.LazyFunction(timezone.now)

    aggregation_version = 1
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "aggregation": "test",
        }
    )