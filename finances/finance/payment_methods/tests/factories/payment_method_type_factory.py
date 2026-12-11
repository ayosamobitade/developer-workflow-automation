import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)


class PaymentMethodTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodType
        django_get_or_create = ("category", "code")

    category = factory.SubFactory(PaymentMethodCategoryFactory)
    name = factory.Sequence(lambda n: f"Payment Method Type {n}")
    code = factory.Sequence(lambda n: f"payment_method_type_{n}")
    slug = ""
    display_name = ""
    description = factory.Faker("sentence", nb_words=12)
    display_order = factory.Sequence(lambda n: n)
    is_active = True