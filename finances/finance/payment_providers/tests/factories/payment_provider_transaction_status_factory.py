import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderTransactionStatusFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderTransactionStatus

    code = factory.Sequence(lambda n: f"transaction-status-{n}")
    name = factory.Sequence(lambda n: f"Transaction Status {n}")
    category = PaymentProviderTransactionStatus.Category.PENDING
    description = factory.Faker("sentence")
    provider = None

    is_initial = True
    is_success = False
    is_failure = False
    is_terminal = False
    is_active = True

    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        platform_wide = factory.Trait(
            provider=None,
        )

        provider_specific = factory.Trait(
            provider=factory.SubFactory(PaymentProviderFactory),
        )

        pending = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_initial=True,
            is_success=False,
            is_failure=False,
            is_terminal=False,
        )

        processing = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.PROCESSING,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=False,
        )

        successful = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_initial=False,
            is_success=True,
            is_failure=False,
            is_terminal=True,
        )

        failed = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_initial=False,
            is_success=False,
            is_failure=True,
            is_terminal=True,
        )

        cancelled = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=True,
        )

        refunded = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.REFUNDED,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=True,
        )

        reversed = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.REVERSED,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=True,
        )

        expired = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.EXPIRED,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=True,
        )

        unknown = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.UNKNOWN,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=False,
        )

        other = factory.Trait(
            category=PaymentProviderTransactionStatus.Category.OTHER,
            is_initial=False,
            is_success=False,
            is_failure=False,
            is_terminal=False,
        )

        inactive = factory.Trait(
            is_active=False,
        )