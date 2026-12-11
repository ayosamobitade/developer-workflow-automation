import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderFeeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderFee

    provider = factory.SubFactory(PaymentProviderFactory)
    name = factory.Sequence(lambda n: f"Provider Fee {n}")
    description = factory.Faker("sentence")
    fee_type = PaymentProviderFee.FeeType.TRANSACTION
    calculation_type = PaymentProviderFee.CalculationType.FIXED
    application_type = PaymentProviderFee.ApplicationType.ALL
    fixed_amount = factory.LazyFunction(lambda: "10.0000")
    percentage = factory.LazyFunction(lambda: "0.000000")
    currency = "NGN"
    minimum_fee = None
    maximum_fee = None
    is_active = True
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(dict)


class PercentagePaymentProviderFeeFactory(PaymentProviderFeeFactory):
    calculation_type = PaymentProviderFee.CalculationType.PERCENTAGE
    fixed_amount = factory.LazyFunction(lambda: "0.0000")
    percentage = factory.LazyFunction(lambda: "1.500000")
    currency = ""


class CombinedPaymentProviderFeeFactory(PaymentProviderFeeFactory):
    calculation_type = PaymentProviderFee.CalculationType.FIXED_AND_PERCENTAGE
    fixed_amount = factory.LazyFunction(lambda: "10.0000")
    percentage = factory.LazyFunction(lambda: "1.500000")
    currency = "NGN"