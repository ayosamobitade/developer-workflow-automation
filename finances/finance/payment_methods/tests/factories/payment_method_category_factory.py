import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)


class PaymentMethodCategoryFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodCategory
        django_get_or_create = ("code",)

    name = factory.Sequence(lambda n: f"Payment Method Category {n}")
    code = factory.Sequence(lambda n: f"payment_category_{n}")
    description = factory.Faker("sentence", nb_words=12)
    display_name = ""
    display_order = factory.Sequence(lambda n: n)
    is_active = True