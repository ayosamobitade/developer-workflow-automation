import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


class PaymentProviderFailoverFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderFailover

    routing_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory,
    )
    fallback_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory,
    )
    priority = 100
    failure_type = PaymentProviderFailover.FailureType.ANY
    is_enabled = True
    max_retry_attempts = 1
    reason = ""
    conditions = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    class Params:
        timeout = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        connection_error = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.CONNECTION_ERROR,
        )
        provider_error = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.PROVIDER_ERROR,
        )
        server_error = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.SERVER_ERROR,
        )
        rate_limit = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
        )
        unavailable = factory.Trait(
            failure_type=PaymentProviderFailover.FailureType.UNAVAILABLE,
        )
        disabled = factory.Trait(
            is_enabled=False,
        )
        with_conditions = factory.Trait(
            conditions=factory.LazyFunction(
                lambda: {
                    "transaction_amount": {
                        "operator": "lte",
                        "value": 500000,
                    },
                    "currency": ["NGN", "USD"],
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "automated_routing",
                    "managed": True,
                }
            ),
        )