import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderCommissionFactory(DjangoModelFactory):
    """Factory for creating payment provider commission records."""

    class Meta:
        model = PaymentProviderCommission

    provider = factory.SubFactory(PaymentProviderFactory)
    name = factory.Sequence(lambda n: f"Payment Provider Commission {n}")
    code = factory.Sequence(lambda n: f"payment-provider-commission-{n}")
    description = factory.Faker("sentence")
    commission_type = PaymentProviderCommission.CommissionType.TRANSACTION
    direction = PaymentProviderCommission.Direction.EARNED
    calculation_type = PaymentProviderCommission.CalculationType.FIXED
    application_type = PaymentProviderCommission.ApplicationType.ALL
    fixed_amount = "100.0000"
    percentage = "0.000000"
    currency = "NGN"
    minimum_commission = None
    maximum_commission = None
    minimum_transaction_amount = None
    maximum_transaction_amount = None
    country_code = ""
    payment_method_code = ""
    is_active = True
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            is_active=False,
        )

        charged = factory.Trait(
            direction=PaymentProviderCommission.Direction.CHARGED,
        )

        shared = factory.Trait(
            direction=PaymentProviderCommission.Direction.SHARED,
        )

        referral = factory.Trait(
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
        )

        partner = factory.Trait(
            commission_type=PaymentProviderCommission.CommissionType.PARTNER,
        )

        affiliate = factory.Trait(
            commission_type=PaymentProviderCommission.CommissionType.AFFILIATE,
        )

        settlement = factory.Trait(
            commission_type=PaymentProviderCommission.CommissionType.SETTLEMENT,
        )

        processing = factory.Trait(
            commission_type=PaymentProviderCommission.CommissionType.PROCESSING,
        )

        percentage_based = factory.Trait(
            calculation_type=PaymentProviderCommission.CalculationType.PERCENTAGE,
            fixed_amount="0.0000",
            percentage="1.500000",
            currency="",
        )

        combined = factory.Trait(
            calculation_type=(
                PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
            ),
            fixed_amount="50.0000",
            percentage="1.500000",
            currency="NGN",
        )

        domestic = factory.Trait(
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
        )

        international = factory.Trait(
            application_type=(
                PaymentProviderCommission.ApplicationType.INTERNATIONAL
            ),
        )

        incoming = factory.Trait(
            application_type=PaymentProviderCommission.ApplicationType.INCOMING,
        )

        outgoing = factory.Trait(
            application_type=PaymentProviderCommission.ApplicationType.OUTGOING,
        )

        country_restricted = factory.Trait(
            country_code="NG",
        )

        payment_method_restricted = factory.Trait(
            payment_method_code="card",
        )

        transaction_range = factory.Trait(
            minimum_transaction_amount="1000.0000",
            maximum_transaction_amount="1000000.0000",
        )

        commission_range = factory.Trait(
            minimum_commission="10.0000",
            maximum_commission="5000.0000",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "configuration": {
                        "enabled": True,
                        "environment": "test",
                    },
                }
            ),
        )