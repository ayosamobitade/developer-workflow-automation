import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)


class PaymentMethodProviderFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodProvider
        django_get_or_create = ("code",)

    name = factory.Sequence(lambda n: f"Payment Provider {n}")
    code = factory.Sequence(lambda n: f"payment_provider_{n}")
    display_name = ""
    description = factory.Faker("sentence", nb_words=12)
    category = PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
    status = PaymentMethodProvider.Status.ACTIVE
    website_url = factory.LazyAttribute(
        lambda obj: f"https://{obj.code}.example.com"
    )
    logo_url = ""
    supported_countries = factory.LazyFunction(list)
    supported_currencies = factory.LazyFunction(list)
    capabilities = factory.LazyFunction(list)
    metadata = factory.LazyFunction(dict)
    display_order = factory.Sequence(lambda n: n)
    is_active = True
    is_verified = False