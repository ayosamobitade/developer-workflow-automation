Pythonimport factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_delivery import (
    PaymentProviderWebhookDelivery,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_endpoint_factory import (
    PaymentProviderWebhookEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_event_factory import (
    PaymentProviderWebhookEventFactory,
)


class PaymentProviderWebhookDeliveryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderWebhookDelivery

    endpoint = factory.SubFactory(PaymentProviderWebhookEndpointFactory)
    event = factory.SubFactory(PaymentProviderWebhookEventFactory)

    delivery_reference = factory.Sequence(
        lambda n: f"webhook-delivery-{n:08d}"
    )
    status = PaymentProviderWebhookDelivery.Status.PENDING

    payload = factory.LazyFunction(dict)
    payload_hash = factory.Faker("sha256")

    event_type = factory.Faker("word")
    event_reference = factory.Sequence(
        lambda n: f"webhook-event-{n:08d}"
    )

    http_method = "POST"
    request_headers = factory.LazyFunction(
        lambda: {"Content-Type": "application/json"}
    )

    response_status_code = None
    response_headers = factory.LazyFunction(dict)
    response_body = ""
    response_received_at = None

    attempt_count = 0
    maximum_attempts = 5

    next_attempt_at = None
    scheduled_at = factory.LazyFunction(timezone.now)
    started_at = None
    delivered_at = None
    failed_at = None
    cancelled_at = None

    last_error_code = ""
    last_error_message = ""

    is_active = True
    metadata = factory.LazyFunction(dict)

    class Params:
        processing = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.PROCESSING,
            started_at=factory.LazyFunction(timezone.now),
            is_active=True,
        )

        delivered = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.DELIVERED,
            delivered_at=factory.LazyFunction(timezone.now),
            response_status_code=200,
            response_received_at=factory.LazyFunction(timezone.now),
            is_active=False,
        )

        failed = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            last_error_code="DELIVERY_FAILED",
            last_error_message="Webhook delivery failed.",
            is_active=True,
        )

        retrying = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.RETRYING,
            attempt_count=1,
            next_attempt_at=factory.LazyFunction(timezone.now),
            last_error_code="TEMPORARY_FAILURE",
            last_error_message="A temporary delivery failure occurred.",
            is_active=True,
        )

        cancelled = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.CANCELLED,
            cancelled_at=factory.LazyFunction(timezone.now),
            is_active=False,
        )

        exhausted = factory.Trait(
            status=PaymentProviderWebhookDelivery.Status.EXHAUSTED,
            attempt_count=5,
            maximum_attempts=5,
            failed_at=factory.LazyFunction(timezone.now),
            last_error_code="MAX_ATTEMPTS_REACHED",
            last_error_message="The maximum number of delivery attempts was reached.",
            is_active=False,
        )