import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.core_payment_method.payment_method_capability import (
    PaymentMethodCapability,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


class PaymentMethodCapabilityFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodCapability
        django_get_or_create = ("payment_method_type", "code")

    payment_method_type = factory.SubFactory(PaymentMethodTypeFactory)

    name = factory.Sequence(
        lambda n: f"Payment Capability {n}",
    )

    code = factory.Sequence(
        lambda n: f"payment_capability_{n}",
    )

    description = factory.Faker(
        "sentence",
        nb_words=12,
    )

    is_supported = True
    is_required = False

    configuration = factory.LazyFunction(dict)

    display_order = factory.Sequence(
        lambda n: n,
    )