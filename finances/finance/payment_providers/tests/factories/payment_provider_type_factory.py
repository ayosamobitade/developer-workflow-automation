import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)


class PaymentProviderTypeFactory(DjangoModelFactory):
    """Factory for creating payment provider type records."""

    class Meta:
        model = PaymentProviderType

    code = factory.Sequence(lambda n: f"PROVIDER_TYPE_{n}")
    name = factory.Sequence(lambda n: f"Payment Provider Type {n}")
    description = factory.Faker("paragraph")
    type = factory.Sequence(
        lambda n: PaymentProviderType.TypeChoices.choices[
            n % len(PaymentProviderType.TypeChoices.choices)
        ][0]
    )
    is_active = True
    is_system = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            is_active=False,
        )
        system = factory.Trait(
            is_system=True,
        )
        inactive_system = factory.Trait(
            is_active=False,
            is_system=True,
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "configuration": {"enabled": True},
                }
            ),
        )