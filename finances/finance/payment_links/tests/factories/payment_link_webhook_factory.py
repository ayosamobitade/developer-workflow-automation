from __future__ import annotations

import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)


class PaymentLinkWebhookFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkWebhook

    id = factory.LazyFunction(uuid.uuid4)
    integration = factory.SubFactory(PaymentLinkIntegrationFactory)

    name = factory.Sequence(lambda n: f"Payment Link Webhook {n + 1}")
    endpoint_url = factory.Sequence(
        lambda n: f"https://example.com/webhooks/payment-links/{n + 1}"
    )

    status = PaymentLinkWebhook.Status.PENDING
    event_types = factory.LazyFunction(
        lambda: [
            PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
            PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ]
    )
    is_enabled = True

    signing_secret_reference = "secrets/payment-links/webhooks/test-signing-key"
    headers = factory.LazyFunction(
        lambda: {
            "Content-Type": "application/json",
            "X-Webhook-Source": "payment-links",
        }
    )

    timeout_seconds = 10
    max_retries = 5
    retry_interval_seconds = 60

    last_triggered_at = None
    last_success_at = None
    last_failure_at = None
    last_http_status_code = None
    last_error = ""

    failure_count = 0
    success_count = 0

    expires_at = None
    activated_at = None
    revoked_at = None

    created_by_id = factory.LazyFunction(uuid.uuid4)
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=factory.LazyFunction(timezone.now),
            is_enabled=True,
            integration=factory.SubFactory(
                PaymentLinkIntegrationFactory,
                active=True,
            ),
        )

        inactive = factory.Trait(
            status=PaymentLinkWebhook.Status.INACTIVE,
            is_enabled=False,
        )

        disabled = factory.Trait(
            is_enabled=False,
        )

        failed = factory.Trait(
            status=PaymentLinkWebhook.Status.FAILED,
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_failure_at=factory.LazyAttribute(
                lambda webhook: webhook.last_triggered_at
            ),
            last_http_status_code=500,
            last_error="Webhook delivery failed.",
            failure_count=1,
        )

        revoked = factory.Trait(
            status=PaymentLinkWebhook.Status.REVOKED,
            revoked_at=factory.LazyFunction(timezone.now),
            is_enabled=False,
        )

        expired = factory.Trait(
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
            integration=factory.SubFactory(
                PaymentLinkIntegrationFactory,
                active=True,
            ),
        )

        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )

        without_subscriptions = factory.Trait(
            event_types=factory.LazyFunction(list),
        )

        custom_events = factory.Trait(
            event_types=factory.LazyFunction(
                lambda: [PaymentLinkWebhook.EventType.CUSTOM]
            ),
        )

        without_signing_secret_reference = factory.Trait(
            signing_secret_reference="",
        )

        without_headers = factory.Trait(
            headers=factory.LazyFunction(dict),
        )

        with_recent_success = factory.Trait(
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_success_at=factory.LazyFunction(timezone.now),
            last_failure_at=None,
            last_http_status_code=200,
            last_error="",
            success_count=1,
        )

        with_recent_failure = factory.Trait(
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_failure_at=factory.LazyFunction(timezone.now),
            last_success_at=None,
            last_http_status_code=500,
            last_error="Webhook delivery failed.",
            failure_count=1,
        )

        with_delivery_history = factory.Trait(
            last_triggered_at=factory.LazyFunction(timezone.now),
            last_success_at=factory.LazyFunction(timezone.now),
            last_failure_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
            last_http_status_code=200,
            success_count=5,
            failure_count=2,
        )

        high_retry_configuration = factory.Trait(
            timeout_seconds=30,
            max_retries=10,
            retry_interval_seconds=300,
        )

        created_by_system = factory.Trait(
            created_by_id=None,
        )