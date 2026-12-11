import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    PaymentProviderFeeFactory,
)


class PaymentProviderFeeRuleFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderFeeRule

    fee = factory.SubFactory(PaymentProviderFeeFactory)
    name = factory.Sequence(lambda n: f"Provider Fee Rule {n}")
    code = factory.Sequence(lambda n: f"provider-fee-rule-{n}")
    description = factory.Faker("sentence")
    rule_type = PaymentProviderFeeRule.RuleType.CONDITIONAL
    action_type = PaymentProviderFeeRule.ActionType.OVERRIDE
    calculation_type = PaymentProviderFeeRule.CalculationType.FIXED
    fixed_amount = factory.LazyFunction(lambda: "5.0000")
    percentage = factory.LazyFunction(lambda: "0.000000")
    minimum_fee = None
    maximum_fee = None
    minimum_transaction_amount = None
    maximum_transaction_amount = None
    currency = "NGN"
    country_code = ""
    payment_method_code = ""
    application_type = "ALL"
    conditions = factory.LazyFunction(dict)
    priority = 100
    is_active = True
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(dict)


class PercentagePaymentProviderFeeRuleFactory(PaymentProviderFeeRuleFactory):
    calculation_type = PaymentProviderFeeRule.CalculationType.PERCENTAGE
    fixed_amount = factory.LazyFunction(lambda: "0.0000")
    percentage = factory.LazyFunction(lambda: "1.500000")


class CombinedPaymentProviderFeeRuleFactory(PaymentProviderFeeRuleFactory):
    calculation_type = PaymentProviderFeeRule.CalculationType.FIXED_AND_PERCENTAGE
    fixed_amount = factory.LazyFunction(lambda: "5.0000")
    percentage = factory.LazyFunction(lambda: "1.500000")