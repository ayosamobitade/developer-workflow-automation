import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)


class PaymentProviderStatusFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderStatus
        django_get_or_create = ("status",)

    code = factory.Sequence(lambda n: f"provider-status-{n}")
    name = factory.Sequence(lambda n: f"Provider Status {n}")
    status = factory.Sequence(
        lambda n: PaymentProviderStatus.StatusChoices.choices[
            n % len(PaymentProviderStatus.StatusChoices.choices)
        ][0]
    )
    description = factory.Faker("sentence")
    is_active = True
    is_system = False
    is_available = False
    is_terminal = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        system = factory.Trait(
            is_system=True,
        )
        inactive = factory.Trait(
            is_active=False,
        )
        available = factory.Trait(
            is_available=True,
            is_terminal=False,
        )
        terminal = factory.Trait(
            is_terminal=True,
            is_available=False,
        )