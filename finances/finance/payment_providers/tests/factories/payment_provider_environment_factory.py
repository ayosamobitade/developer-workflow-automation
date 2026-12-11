import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)


class PaymentProviderEnvironmentFactory(DjangoModelFactory):
    """Factory for creating valid payment provider environments."""

    class Meta:
        model = PaymentProviderEnvironment

    class Params:
        production = factory.Trait(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        development = factory.Trait(
            environment_type=PaymentProviderEnvironment.EnvironmentType.DEVELOPMENT,
            is_test=True,
            is_live=False,
        )

        test = factory.Trait(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        sandbox = factory.Trait(
            environment_type=PaymentProviderEnvironment.EnvironmentType.SANDBOX,
            is_test=True,
            is_live=False,
        )

        staging = factory.Trait(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_test=True,
            is_live=False,
        )

    code = factory.Sequence(lambda n: f"payment-environment-{n}")
    name = factory.Sequence(lambda n: f"Payment Environment {n}")
    environment_type = PaymentProviderEnvironment.EnvironmentType.TEST
    description = factory.Faker("sentence")
    is_test = True
    is_live = False
    is_active = True
    is_system = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)