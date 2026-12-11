import factory
from factory.django import DjangoModelFactory
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)


class PaymentProviderAPIResponseFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderAPIResponse

    api_request = factory.SubFactory(PaymentProviderAPIRequestFactory)

    status = PaymentProviderAPIResponse.Status.RECEIVED
    http_status_code = 200

    response_headers = factory.LazyFunction(
        lambda: {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
    )
    response_body = factory.LazyFunction(
        lambda: '{"status": "success", "message": "Request completed"}'
    )
    response_payload = factory.LazyFunction(
        lambda: {
            "status": "success",
            "message": "Request completed",
        }
    )

    content_type = "application/json"
    content_length = factory.LazyAttribute(
        lambda obj: len(obj.response_body.encode("utf-8"))
    )

    received_at = factory.LazyFunction(timezone.now)
    duration_ms = None
    is_successful = True
    metadata = factory.LazyFunction(dict)

    class Params:
        successful = factory.Trait(
            status=PaymentProviderAPIResponse.Status.RECEIVED,
            http_status_code=200,
            is_successful=True,
        )
        created = factory.Trait(
            http_status_code=201,
            is_successful=True,
        )
        no_content = factory.Trait(
            http_status_code=204,
            is_successful=True,
            response_body="",
            response_payload=None,
            content_length=0,
        )
        client_error = factory.Trait(
            http_status_code=400,
            is_successful=False,
            response_body='{"error": "Invalid request"}',
            response_payload=factory.LazyFunction(
                lambda: {"error": "Invalid request"}
            ),
        )
        unauthorized = factory.Trait(
            http_status_code=401,
            is_successful=False,
            response_body='{"error": "Unauthorized"}',
            response_payload=factory.LazyFunction(
                lambda: {"error": "Unauthorized"}
            ),
        )
        not_found = factory.Trait(
            http_status_code=404,
            is_successful=False,
            response_body='{"error": "Not found"}',
            response_payload=factory.LazyFunction(
                lambda: {"error": "Not found"}
            ),
        )
        server_error = factory.Trait(
            http_status_code=500,
            is_successful=False,
            response_body='{"error": "Internal server error"}',
            response_payload=factory.LazyFunction(
                lambda: {"error": "Internal server error"}
            ),
        )
        empty = factory.Trait(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            http_status_code=204,
            is_successful=True,
            response_headers=factory.LazyFunction(dict),
            response_body="",
            response_payload=None,
            content_length=0,
        )
        invalid = factory.Trait(
            status=PaymentProviderAPIResponse.Status.INVALID,
            http_status_code=502,
            is_successful=False,
            response_body="<html>Invalid provider response</html>",
            response_payload=None,
            content_type="text/html",
        )
        without_http_status = factory.Trait(
            http_status_code=None,
            is_successful=None,
        )
        without_body = factory.Trait(
            response_body="",
            response_payload=None,
            content_length=0,
        )
        without_payload = factory.Trait(
            response_payload=None,
        )
        with_duration = factory.Trait(
            api_request=factory.SubFactory(
                PaymentProviderAPIRequestFactory,
                processing=True,
            ),
            received_at=factory.LazyAttribute(
                lambda obj: obj.api_request.started_at
                + timezone.timedelta(seconds=2)
            ),
            duration_ms=2000,
        )
        with_headers = factory.Trait(
            response_headers=factory.LazyFunction(
                lambda: {
                    "Content-Type": "application/json",
                    "X-Provider-Request-ID": "provider-request-123",
                    "Cache-Control": "no-cache",
                }
            ),
        )
        with_payload = factory.Trait(
            response_payload=factory.LazyFunction(
                lambda: {
                    "transaction_reference": "TXN-123",
                    "status": "successful",
                    "amount": 2500,
                    "currency": "NGN",
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "payment-service",
                    "provider": "test-provider",
                }
            ),
        )
        without_content_length = factory.Trait(
            content_length=None,
        )
        without_duration = factory.Trait(
            duration_ms=None,
        )