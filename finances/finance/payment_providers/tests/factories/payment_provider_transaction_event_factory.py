import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_status_factory import (
    PaymentProviderTransactionStatusFactory,
)


class PaymentProviderTransactionEventFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderTransactionEvent

    transaction = factory.SubFactory(PaymentProviderTransactionFactory)

    event_type = PaymentProviderTransactionEvent.EventType.CREATED
    severity = PaymentProviderTransactionEvent.Severity.INFO
    source = PaymentProviderTransactionEvent.Source.PLATFORM

    name = factory.Faker("sentence", nb_words=4)
    description = factory.Faker("sentence")

    previous_status = None
    new_status = None

    external_event_id = factory.Sequence(
        lambda n: f"provider-event-{n}"
    )
    correlation_id = factory.Sequence(
        lambda n: f"transaction-correlation-{n}"
    )
    idempotency_key = factory.Sequence(
        lambda n: f"transaction-event-idempotency-{n}"
    )

    occurred_at = factory.LazyFunction(timezone.now)
    metadata = factory.LazyFunction(dict)

    @factory.post_generation
    def with_previous_status(self, create, extracted, **kwargs):
        if not extracted:
            return

        if extracted is True:
            self.previous_status = PaymentProviderTransactionStatusFactory(
                provider=self.transaction.provider,
            )
        else:
            self.previous_status = extracted

        if create:
            self.save()

    @factory.post_generation
    def with_new_status(self, create, extracted, **kwargs):
        if not extracted:
            return

        if extracted is True:
            self.new_status = PaymentProviderTransactionStatusFactory(
                provider=self.transaction.provider,
            )
        else:
            self.new_status = extracted

        if create:
            self.save()