import factory
from datetime import timedelta
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_api.payment_provider_api_request import (
    PaymentProviderAPIRequest,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_endpoint_factory import (
    PaymentProviderAPIEndpointFactory,
)


class PaymentProviderAPIRequestFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderAPIRequest

    payment_provider = factory.SubFactory(PaymentProviderFactory)
    api_endpoint = None

    reference = factory.Sequence(
        lambda n: f"provider-api-request-{n}"
    )
    external_reference = ""
    idempotency_key = ""
    environment = "TEST"
    http_method = PaymentProviderAPIRequest.HTTPMethod.POST
    request_url = factory.Sequence(
        lambda n: f"https://api.example.com/v1/requests/{n}"
    )

    request_headers = factory.LazyFunction(
        lambda: {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
    )
    request_query_params = factory.LazyFunction(dict)
    request_payload = factory.LazyFunction(
        lambda: {"amount": 1000, "currency": "NGN"}
    )

    status = PaymentProviderAPIRequest.Status.PENDING
    attempt_number = 1
    timeout_seconds = 30
    started_at = None
    completed_at = None
    duration_ms = None
    retryable = False
    retry_count = 0
    correlation_id = factory.Sequence(
        lambda n: f"correlation-{n}"
    )
    metadata = factory.LazyFunction(dict)

    class Params:
        processing = factory.Trait(
            status=PaymentProviderAPIRequest.Status.PROCESSING,
            started_at=factory.LazyFunction(timezone.now),
        )
        succeeded = factory.Trait(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timedelta(seconds=2)
            ),
            duration_ms=2000,
        )
        failed = factory.Trait(
            status=PaymentProviderAPIRequest.Status.FAILED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timedelta(seconds=1)
            ),
            duration_ms=1000,
        )
        timed_out = factory.Trait(
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timedelta(seconds=30)
            ),
            duration_ms=30000,
        )
        cancelled = factory.Trait(
            status=PaymentProviderAPIRequest.Status.CANCELLED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timedelta(seconds=1)
            ),
            duration_ms=1000,
        )
        live = factory.Trait(
            environment="LIVE",
        )
        get = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.GET,
        )
        post = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.POST,
        )
        put = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.PUT,
        )
        patch = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.PATCH,
        )
        delete = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.DELETE,
        )
        head = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.HEAD,
        )
        options = factory.Trait(
            http_method=PaymentProviderAPIRequest.HTTPMethod.OPTIONS,
        )
        retryable = factory.Trait(
            retryable=True,
        )
        retried = factory.Trait(
            retryable=True,
            retry_count=1,
            attempt_number=2,
        )
        with_endpoint = factory.Trait(
            api_endpoint=factory.SubFactory(
                PaymentProviderAPIEndpointFactory,
                payment_provider=factory.SelfAttribute("..payment_provider"),
                environment=factory.SelfAttribute("..environment"),
                http_method=factory.SelfAttribute("..http_method"),
            ),
        )
        with_external_reference = factory.Trait(
            external_reference=factory.Sequence(
                lambda n: f"external-request-{n}"
            ),
        )
        with_idempotency_key = factory.Trait(
            idempotency_key=factory.Sequence(
                lambda n: f"idempotency-key-{n}"
            ),
        )
        with_payload = factory.Trait(
            request_payload=factory.LazyFunction(
                lambda: {
                    "transaction_reference": "TXN-123",
                    "amount": 2500,
                    "currency": "NGN",
                }
            ),
        )
        with_query_params = factory.Trait(
            request_query_params=factory.LazyFunction(
                lambda: {"page": 1, "limit": 20}
            ),
        )
        with_headers = factory.Trait(
            request_headers=factory.LazyFunction(
                lambda: {
                    "Accept": "application/json",
                    "X-Request-Source": "payment-service",
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {"source": "payment-service"}
            ),
        )
        with_timing = factory.Trait(
            started_at=factory.LazyFunction(timezone.now),
        )