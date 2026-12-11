import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider_category import (
    PaymentProviderCategory,
)
from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)


class PaymentProviderTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderType

    code = factory.Sequence(lambda n: f"payment-gateway-{n}")
    name = factory.Sequence(lambda n: f"Payment Gateway {n}")
    description = factory.Faker("sentence")
    type = PaymentProviderType.TypeChoices.PAYMENT_GATEWAY
    is_active = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProvider

    code = factory.Sequence(lambda n: f"payment-provider-{n}")
    name = factory.Sequence(lambda n: f"Payment Provider {n}")
    legal_name = factory.LazyAttribute(lambda obj: f"{obj.name} Limited")
    description = factory.Faker("sentence")
    provider_type = factory.SubFactory(PaymentProviderTypeFactory)
    integration_mode = PaymentProvider.IntegrationMode.API
    website_url = factory.Sequence(
        lambda n: f"https://provider-{n}.example.com"
    )
    documentation_url = factory.Sequence(
        lambda n: f"https://provider-{n}.example.com/docs"
    )
    support_email = factory.Sequence(
        lambda n: f"support{n}@example.com"
    )
    support_phone = "+2348000000000"
    logo_url = ""
    is_active = True
    is_enabled = True
    is_test_mode_supported = True
    is_live_mode_supported = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderCategoryFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderCategory

    code = factory.Sequence(lambda n: f"provider-category-{n}")
    name = factory.Sequence(lambda n: f"Provider Category {n}")
    description = factory.Faker("paragraph")
    is_active = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)

    @factory.post_generation
    def providers(self, create, extracted, **kwargs):
        if not create or not extracted:
            return

        self.providers.add(*extracted)