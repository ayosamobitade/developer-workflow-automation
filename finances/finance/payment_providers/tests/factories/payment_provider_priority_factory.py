import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)
from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.provider_configuration.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


class PaymentProviderRoutingRuleFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderRoutingRule

    routing_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory
    )
    name = factory.Sequence(lambda n: f"Routing Rule {n}")
    description = factory.Faker("sentence")
    rule_type = PaymentProviderRoutingRule.RuleType.COUNTRY
    field_name = ""
    operator = PaymentProviderRoutingRule.Operator.EQUALS
    value = factory.LazyFunction(dict)
    is_enabled = True
    is_required = True
    priority = 100

    class Params:
        disabled = factory.Trait(
            is_enabled=False,
        )
        optional = factory.Trait(
            is_required=False,
        )
        high_priority = factory.Trait(
            priority=10,
        )
        currency_rule = factory.Trait(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )
        payment_method_rule = factory.Trait(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_METHOD,
        )
        custom_rule = factory.Trait(
            rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
            field_name="customer_segment",
        )
        between_amount = factory.Trait(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=PaymentProviderRoutingRule.Operator.BETWEEN,
            value=factory.LazyFunction(lambda: [100, 1000]),
        )


class PaymentProviderPriorityFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderPriority

    routing_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory
    )
    routing_rule = factory.SubFactory(
        PaymentProviderRoutingRuleFactory,
        routing_configuration=factory.SelfAttribute(
            "..routing_configuration"
        ),
    )
    priority = 100
    is_enabled = True
    effective_from = None
    effective_until = None
    reason = factory.Faker("sentence")
    metadata = factory.LazyFunction(dict)

    class Params:
        disabled = factory.Trait(
            is_enabled=False,
        )
        high_priority = factory.Trait(
            priority=10,
        )
        low_priority = factory.Trait(
            priority=500,
        )
        scheduled = factory.Trait(
            effective_from=factory.Faker(
                "future_datetime",
                end_date="+30d",
            ),
            effective_until=None,
        )
        expiring = factory.Trait(
            effective_from=factory.Faker(
                "past_datetime",
                start_date="-30d",
            ),
            effective_until=factory.Faker(
                "future_datetime",
                end_date="+30d",
            ),
        )
        no_reason = factory.Trait(
            reason="",
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "automated",
                    "campaign": "priority-routing",
                }
            ),
        )