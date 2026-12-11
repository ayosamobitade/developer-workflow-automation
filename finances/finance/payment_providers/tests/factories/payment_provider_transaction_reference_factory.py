import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


class PaymentProviderTransactionReferenceFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderTransactionReference
        django_get_or_create = ()

    transaction = factory.SubFactory(PaymentProviderTransactionFactory)
    reference_type = PaymentProviderTransactionReference.ReferenceType.PROVIDER
    value = factory.Sequence(lambda n: f"provider-reference-{n}")
    source = factory.Faker("company")
    description = factory.Faker("sentence")
    is_primary = False
    metadata = factory.LazyFunction(dict)