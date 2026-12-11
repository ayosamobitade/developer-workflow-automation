from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_configuration import (
    PaymentLinkNotificationConfiguration,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkNotificationConfigurationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkNotificationConfiguration

    payment_link = factory.SubFactory(PaymentLinkFactory)
    name = factory.Sequence(
        lambda n: f"Payment link notification configuration {n + 1}"
    )
    channel = PaymentLinkNotificationConfiguration.NotificationChannel.EMAIL
    status = PaymentLinkNotificationConfiguration.Status.ACTIVE
    event_types = factory.LazyFunction(
        lambda: [
            PaymentLinkNotificationConfiguration.EventType.PAYMENT_SUCCESSFUL,
            PaymentLinkNotificationConfiguration.EventType.PAYMENT_FAILED,
        ]
    )
    is_enabled = True
    recipient = factory.Faker("email")
    recipient_reference = ""
    template_reference = "templates/payment-link-notification"
    provider = "default"
    provider_configuration_reference = "secrets/payment-notifications/default"
    locale = "en"
    timezone_name = "Africa/Lagos"
    settings = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)
    max_retries = 3
    retry_interval_seconds = 60
    last_triggered_at = None
    last_success_at = None
    last_failure_at = None
    last_error = ""
    success_count = 0
    failure_count = 0
    starts_at = None
    expires_at = None
    activated_at = factory.LazyFunction(timezone.now)
    revoked_at = None
    created_by_id = factory.LazyFunction(__import__("uuid").uuid4)
    updated_by_id = None

    class Params:
        active = factory.Trait(
            status=PaymentLinkNotificationConfiguration.Status.ACTIVE,
            is_enabled=True,
            activated_at=factory.LazyFunction(timezone.now),
            revoked_at=None,
        )
        inactive = factory.Trait(
            status=PaymentLinkNotificationConfiguration.Status.INACTIVE,
            is_enabled=False,
            activated_at=None,
            revoked_at=None,
        )
        paused = factory.Trait(
            status=PaymentLinkNotificationConfiguration.Status.PAUSED,
            is_enabled=False,
            activated_at=None,
            revoked_at=None,
        )
        revoked = factory.Trait(
            status=PaymentLinkNotificationConfiguration.Status.REVOKED,
            is_enabled=False,
            revoked_at=factory.LazyFunction(timezone.now),
        )
        disabled = factory.Trait(is_enabled=False)
        expired = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timedelta(days=1)
            )
        )
        scheduled = factory.Trait(
            starts_at=factory.LazyFunction(
                lambda: timezone.now() + timedelta(days=1)
            )
        )
        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() + timedelta(days=30)
            )
        )
        with_recipient_reference = factory.Trait(
            recipient="",
            recipient_reference="recipients/payment-link-owner",
        )
        with_subscriptions = factory.Trait(
            event_types=factory.LazyFunction(
                lambda: [
                    PaymentLinkNotificationConfiguration.EventType.PAYMENT_CREATED,
                    PaymentLinkNotificationConfiguration.EventType.PAYMENT_SUCCESSFUL,
                ]
            )
        )
        without_subscriptions = factory.Trait(
            event_types=factory.LazyFunction(list)
        )
        with_delivery_history = factory.Trait(
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_success_at=factory.LazyFunction(timezone.now),
            last_failure_at=factory.LazyFunction(
                lambda: timezone.now() - timedelta(minutes=1)
            ),
            success_count=5,
            failure_count=2,
            last_error="",
        )
        with_recent_failure = factory.Trait(
            status=PaymentLinkNotificationConfiguration.Status.INACTIVE,
            is_enabled=False,
            activated_at=None,
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_failure_at=factory.LazyFunction(timezone.now),
            last_error="Notification delivery failed.",
            failure_count=1,
        )
        email = factory.Trait(
            channel=PaymentLinkNotificationConfiguration.NotificationChannel.EMAIL,
            recipient=factory.Faker("email"),
        )
        sms = factory.Trait(
            channel=PaymentLinkNotificationConfiguration.NotificationChannel.SMS,
            recipient="+2348012345678",
        )
        whatsapp = factory.Trait(
            channel=PaymentLinkNotificationConfiguration.NotificationChannel.WHATSAPP,
            recipient="+2348012345678",
        )
        webhook = factory.Trait(
            channel=PaymentLinkNotificationConfiguration.NotificationChannel.WEBHOOK,
            recipient="https://example.com/webhooks/payment-notifications",
        )