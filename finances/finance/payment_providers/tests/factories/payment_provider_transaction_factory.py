import uuid
from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


def _create_pending_status():
    unique_suffix = uuid.uuid4().hex

    return PaymentProviderTransactionStatus.objects.create(
        code=f"pending-{unique_suffix}",
        name=f"Pending {unique_suffix[:8]}",
        category=PaymentProviderTransactionStatus.Category.PENDING,
        is_initial=True,
        is_active=True,
        is_success=False,
        is_failure=False,
        is_terminal=False,
        metadata={},
    )


class PaymentProviderTransactionFactory(DjangoModelFactory):
    """Factory for creating valid payment provider transactions."""

    class Meta:
        model = PaymentProviderTransaction

    reference = factory.Sequence(lambda n: f"TXN-{n:010d}")
    external_transaction_id = ""
    idempotency_key = ""

    provider = factory.SubFactory(PaymentProviderFactory)
    status = factory.LazyFunction(_create_pending_status)
    provider_account = None

    transaction_type = PaymentProviderTransaction.TransactionType.PAYMENT
    environment = PaymentProviderTransaction.Environment.TEST

    amount = Decimal("1500.000000")
    currency = "NGN"
    exchange_rate = None
    settlement_amount = None
    settlement_currency = ""

    customer_reference = factory.Sequence(
        lambda n: f"CUSTOMER-{n:08d}"
    )
    description = factory.Faker("sentence")
    payment_method = "card"

    initiated_at = factory.LazyFunction(timezone.now)
    processing_started_at = None
    completed_at = None
    failed_at = None
    cancelled_at = None
    expired_at = None

    failure_code = ""
    failure_message = ""

    provider_response_code = ""
    provider_response_message = ""

    metadata = factory.LazyFunction(dict)

    class Params:
        with_external_transaction_id = factory.Trait(
            external_transaction_id=factory.Sequence(
                lambda n: f"EXT-TXN-{n:010d}"
            ),
        )

        with_idempotency_key = factory.Trait(
            idempotency_key=factory.Sequence(
                lambda n: f"IDEMPOTENCY-{n:010d}"
            ),
        )

        with_settlement = factory.Trait(
            settlement_amount=Decimal("1500.000000"),
            settlement_currency="NGN",
        )

        with_exchange_rate = factory.Trait(
            exchange_rate=Decimal("1.0000000000"),
            settlement_amount=Decimal("1500.000000"),
            settlement_currency="NGN",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "channel": "web",
                    "details": {
                        "initiated_by": "customer",
                        "test_transaction": True,
                    },
                }
            ),
        )

        live = factory.Trait(
            environment=PaymentProviderTransaction.Environment.LIVE,
        )

        refund = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.REFUND,
        )

        payout = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.PAYOUT,
        )

        transfer = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.TRANSFER,
        )

        charge = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.CHARGE,
        )

        chargeback = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.CHARGEBACK,
        )

        reversal = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.REVERSAL,
        )

        verification = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.VERIFICATION,
        )

        other = factory.Trait(
            transaction_type=PaymentProviderTransaction.TransactionType.OTHER,
        )

        processing = factory.Trait(
            processing_started_at=factory.LazyAttribute(
                lambda obj: obj.initiated_at
            ),
        )

        successful = factory.Trait(
            completed_at=factory.LazyAttribute(
                lambda obj: obj.initiated_at
            ),
        )

        failed = factory.Trait(
            failed_at=factory.LazyAttribute(
                lambda obj: obj.initiated_at
            ),
            failure_code="PROVIDER_ERROR",
            failure_message="The provider could not process the transaction.",
        )

        cancelled = factory.Trait(
            cancelled_at=factory.LazyAttribute(
                lambda obj: obj.initiated_at
            ),
        )

        expired = factory.Trait(
            expired_at=factory.LazyAttribute(
                lambda obj: obj.initiated_at
            ),
        )