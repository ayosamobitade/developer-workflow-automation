import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderFeatureFactory(DjangoModelFactory):
    """Factory for creating payment provider feature records."""

    class Meta:
        model = PaymentProviderFeature

    provider = factory.SubFactory(PaymentProviderFactory)
    code = factory.Sequence(lambda n: f"provider-feature-{n}")
    name = factory.Sequence(lambda n: f"Provider Feature {n}")
    feature_type = PaymentProviderFeature.FeatureType.OTHER
    description = factory.Faker("paragraph")
    is_supported = True
    is_enabled = False
    is_test_supported = True
    is_live_supported = True
    is_system = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        payment_method = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
        )
        transaction = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.TRANSACTION,
        )
        refund = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.REFUND,
        )
        payout = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.PAYOUT,
        )
        subscription = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.SUBSCRIPTION,
        )
        installment = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.INSTALLMENT,
        )
        tokenization = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.TOKENIZATION,
        )
        fraud_prevention = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.FRAUD_PREVENTION,
        )
        dispute = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.DISPUTE,
        )
        recurring_payment = factory.Trait(
            feature_type=PaymentProviderFeature.FeatureType.RECURRING_PAYMENT,
        )
        supported = factory.Trait(
            is_supported=True,
            is_enabled=False,
        )
        enabled = factory.Trait(
            is_supported=True,
            is_enabled=True,
        )
        unsupported = factory.Trait(
            is_supported=False,
            is_enabled=False,
        )
        test_only = factory.Trait(
            is_test_supported=True,
            is_live_supported=False,
        )
        live_only = factory.Trait(
            is_test_supported=False,
            is_live_supported=True,
        )
        system = factory.Trait(
            is_system=True,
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