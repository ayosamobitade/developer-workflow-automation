from decimal import Decimal
from uuid import uuid4

import factory
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)
from core.finance.payment_links.tests.factories.payment_link_payment_factory import (
    PaymentLinkPaymentFactory,
)


class PaymentLinkPaymentAllocationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkPaymentAllocation

    payment = factory.SubFactory(
        PaymentLinkPaymentFactory,
        status="succeeded",
        amount=Decimal("1000.00"),
        provider_fee=Decimal("0.00"),
        platform_fee=Decimal("0.00"),
        total_fee=Decimal("0.00"),
        net_amount=Decimal("1000.00"),
        refunded_amount=Decimal("0.00"),
        currency="NGN",
        paid_at=factory.LazyFunction(timezone.now),
    )

    reference = factory.Sequence(
        lambda n: f"ALLOC-{n:010d}"
    )
    allocation_type = PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY
    beneficiary_reference = factory.Sequence(
        lambda n: f"beneficiary-{n:010d}"
    )
    beneficiary_name = factory.Faker("name")
    destination_reference = factory.Sequence(
        lambda n: f"destination-{n:010d}"
    )
    amount = Decimal("100.00")
    currency = "NGN"
    status = PaymentLinkPaymentAllocation.Status.PENDING
    idempotency_key = factory.Sequence(
        lambda n: f"allocation-idempotency-{n:010d}"
    )
    description = factory.Faker("sentence")
    failure_code = ""
    failure_message = ""
    external_reference = factory.Sequence(
        lambda n: f"EXT-ALLOC-{n:010d}"
    )
    allocated_at = None
    settled_at = None
    failed_at = None
    cancelled_at = None
    reversed_at = None
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "allocation_batch": str(uuid4()),
        }
    )

    class Params:
        allocated = factory.Trait(
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=factory.LazyFunction(timezone.now),
        )

        settled = factory.Trait(
            status=PaymentLinkPaymentAllocation.Status.SETTLED,
            allocated_at=factory.LazyFunction(timezone.now),
            settled_at=factory.LazyFunction(timezone.now),
        )

        failed = factory.Trait(
            status=PaymentLinkPaymentAllocation.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            failure_code="ALLOCATION_FAILED",
            failure_message="Allocation processing failed.",
        )

        cancelled = factory.Trait(
            status=PaymentLinkPaymentAllocation.Status.CANCELLED,
            cancelled_at=factory.LazyFunction(timezone.now),
        )

        reversed = factory.Trait(
            status=PaymentLinkPaymentAllocation.Status.REVERSED,
            reversed_at=factory.LazyFunction(timezone.now),
        )

        organization_allocation = factory.Trait(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.ORGANIZATION,
        )

        platform_allocation = factory.Trait(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.PLATFORM,
        )

        account_allocation = factory.Trait(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.ACCOUNT,
        )

        settlement_allocation = factory.Trait(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.SETTLEMENT,
        )

        other_allocation = factory.Trait(
            allocation_type=PaymentLinkPaymentAllocation.AllocationType.OTHER,
        )

        without_idempotency_key = factory.Trait(
            idempotency_key="",
        )

        without_optional_references = factory.Trait(
            destination_reference="",
            external_reference="",
        )

        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )