import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_api.payment_provider_api_endpoint import (
    PaymentProviderAPIEndpoint,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderAPIEndpointFactory(DjangoModelFactory):
    """Factory for creating payment provider API endpoint records."""

    class Meta:
        model = PaymentProviderAPIEndpoint

    payment_provider = factory.SubFactory(PaymentProviderFactory)
    code = factory.Sequence(lambda n: f"api-endpoint-{n}")
    name = factory.Sequence(lambda n: f"Payment API Endpoint {n}")
    description = factory.Faker("paragraph")
    endpoint_url = factory.Sequence(
        lambda n: f"https://api.example.com/v1/endpoint/{n}"
    )
    http_method = PaymentProviderAPIEndpoint.HTTPMethod.POST
    environment = PaymentProviderAPIEndpoint.Environment.TEST
    api_version = "v1"
    timeout_seconds = 30
    retry_attempts = 2
    retry_delay_seconds = 1
    default_headers = factory.LazyFunction(
        lambda: {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
    )
    default_query_params = factory.LazyFunction(dict)
    is_active = True
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            is_active=False,
        )
        active = factory.Trait(
            is_active=True,
        )
        live = factory.Trait(
            environment=PaymentProviderAPIEndpoint.Environment.LIVE,
        )
        test = factory.Trait(
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
        )
        get_request = factory.Trait(
            http_method=PaymentProviderAPIEndpoint.HTTPMethod.GET,
        )
        post_request = factory.Trait(
            http_method=PaymentProviderAPIEndpoint.HTTPMethod.POST,
        )
        put_request = factory.Trait(
            http_method=PaymentProviderAPIEndpoint.HTTPMethod.PUT,
        )
        patch_request = factory.Trait(
            http_method=PaymentProviderAPIEndpoint.HTTPMethod.PATCH,
        )
        delete_request = factory.Trait(
            http_method=PaymentProviderAPIEndpoint.HTTPMethod.DELETE,
        )
        with_headers = factory.Trait(
            default_headers=factory.LazyFunction(
                lambda: {
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "X-Client-Version": "1.0",
                }
            ),
        )
        with_query_params = factory.Trait(
            default_query_params=factory.LazyFunction(
                lambda: {
                    "format": "json",
                    "include": "status",
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "configuration": {
                        "connection_type": "rest",
                        "version": "v1",
                    },
                }
            ),
        )
        high_timeout = factory.Trait(
            timeout_seconds=120,
        )
        no_retries = factory.Trait(
            retry_attempts=0,
            retry_delay_seconds=0,
        )