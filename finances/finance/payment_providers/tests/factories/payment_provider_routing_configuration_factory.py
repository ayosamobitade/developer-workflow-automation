import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderRoutingConfigurationFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderRoutingConfiguration

    provider = factory.SubFactory(PaymentProviderFactory)
    environment = PaymentProviderRoutingConfiguration.Environment.LIVE
    routing_strategy = PaymentProviderRoutingConfiguration.RoutingStrategy.PRIORITY
    is_enabled = True
    priority = 100
    weight = 1
    request_timeout_seconds = 30
    max_retry_attempts = 2
    retry_delay_seconds = 1
    is_failover_enabled = True
    min_health_score = 0
    metadata = factory.LazyFunction(dict)

    class Params:
        test_environment = factory.Trait(
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )
        live_environment = factory.Trait(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )
        weighted = factory.Trait(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            weight=10,
        )
        round_robin = factory.Trait(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.ROUND_ROBIN,
        )
        least_cost = factory.Trait(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.LEAST_COST,
        )
        health_based = factory.Trait(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.HEALTH_BASED,
            min_health_score=80,
        )
        disabled = factory.Trait(
            is_enabled=False,
        )
        failover_disabled = factory.Trait(
            is_failover_enabled=False,
        )