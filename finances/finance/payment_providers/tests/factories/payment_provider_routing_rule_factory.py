import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


class PaymentProviderRoutingRuleFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderRoutingRule

    routing_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory
    )
    name = factory.Sequence(lambda n: f"Routing Rule {n + 1}")
    description = factory.Faker("sentence")
    rule_type = PaymentProviderRoutingRule.RuleType.COUNTRY
    field_name = ""
    operator = PaymentProviderRoutingRule.Operator.EQUALS
    value = "US"
    is_enabled = True
    is_required = True
    priority = factory.Sequence(lambda n: n + 1)