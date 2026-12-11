import factory
from factory.django import DjangoModelFactory
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderWebhookEventFactory(DjangoModelFactory):
    """Factory for creating payment provider webhook events."""

    class Meta:
        model = PaymentProviderWebhookEvent

    provider = factory.SubFactory(PaymentProviderFactory)
    event_type = factory.Sequence(
        lambda n: f"payment.succeeded.{n}",
    )
    event_reference = factory.Sequence(
        lambda n: f"webhook-event-{n}",
    )
    idempotency_key = factory.Sequence(
        lambda n: f"webhook-idempotency-{n}",
    )
    status = PaymentProviderWebhookEvent.Status.PENDING
    payload = factory.LazyFunction(
        lambda: {
            "data": {
                "transaction_reference": "txn_test_123",
                "amount": 15000,
                "currency": "NGN",
                "status": "succeeded",
            },
            "event": "payment.succeeded",
        }
    )
    payload_hash = ""
    source = "payment_processing"
    occurred_at = factory.LazyFunction(timezone.now)
    processed_at = None
    failed_at = None
    cancelled_at = None
    last_error_code = ""
    last_error_message = ""
    is_active = True
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "environment": "test",
        }
    )

    class Params:
        pending = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.PENDING,
            processed_at=None,
            failed_at=None,
            cancelled_at=None,
            is_active=True,
        )
        processing = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.PROCESSING,
            processed_at=None,
            failed_at=None,
            cancelled_at=None,
            is_active=True,
        )
        processed = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.PROCESSED,
            processed_at=factory.LazyFunction(timezone.now),
            failed_at=None,
            cancelled_at=None,
            is_active=False,
        )
        failed = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.FAILED,
            processed_at=None,
            failed_at=factory.LazyFunction(timezone.now),
            cancelled_at=None,
            is_active=True,
            last_error_code="PROCESSING_ERROR",
            last_error_message="Webhook event processing failed.",
        )
        cancelled = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.CANCELLED,
            processed_at=None,
            failed_at=None,
            cancelled_at=factory.LazyFunction(timezone.now),
            is_active=False,
        )
        without_idempotency_key = factory.Trait(
            idempotency_key="",
        )
        without_payload = factory.Trait(
            payload=factory.LazyFunction(dict),
        )
        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )
        with_error = factory.Trait(
            status=PaymentProviderWebhookEvent.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            last_error_code="WEBHOOK_PROCESSING_ERROR",
            last_error_message="The event could not be processed.",
            is_active=True,
        )
        with_nested_payload = factory.Trait(
            payload=factory.LazyFunction(
                lambda: {
                    "event": "payment.succeeded",
                    "data": {
                        "transaction": {
                            "reference": "txn_nested_123",
                            "amount": 25000,
                            "currency": "NGN",
                        },
                        "customer": {
                            "reference": "customer_123",
                        },
                    },
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "payment_service",
                    "correlation_id": "correlation-123",
                    "environment": "test",
                }
            ),
        )