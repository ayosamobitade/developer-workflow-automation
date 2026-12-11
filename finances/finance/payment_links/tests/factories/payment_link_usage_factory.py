from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkUsageFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkUsage

    payment_link = factory.SubFactory(PaymentLinkFactory)
    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    scope = PaymentLinkUsage.Scope.GLOBAL
    scope_reference = ""
    status = PaymentLinkUsage.Status.ACTIVE
    currency = "NGN"

    usage_count = 0
    used_quantity = 0
    used_amount = Decimal("0.00")

    usage_limit = None
    quantity_limit = None
    amount_limit = None

    period_start = None
    period_end = None
    first_used_at = None
    last_used_at = None
    exhausted_at = None

    metadata = factory.LazyFunction(dict)

    class Params:
        customer_scope = factory.Trait(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference=factory.Sequence(
                lambda n: f"customer-{n}"
            ),
        )
        beneficiary_scope = factory.Trait(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference=factory.Sequence(
                lambda n: f"beneficiary-{n}"
            ),
        )
        active = factory.Trait(
            status=PaymentLinkUsage.Status.ACTIVE,
            exhausted_at=None,
        )
        exhausted = factory.Trait(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            exhausted_at=factory.LazyFunction(timezone.now),
        )
        inactive = factory.Trait(
            status=PaymentLinkUsage.Status.INACTIVE,
            exhausted_at=None,
        )
        with_usage = factory.Trait(
            usage_count=1,
            used_quantity=1,
            used_amount=Decimal("100.00"),
            first_used_at=factory.LazyFunction(timezone.now),
            last_used_at=factory.LazyFunction(timezone.now),
        )
        with_usage_limit = factory.Trait(
            usage_limit=10,
        )
        with_quantity_limit = factory.Trait(
            quantity_limit=20,
        )
        with_amount_limit = factory.Trait(
            amount_limit=Decimal("1000.00"),
        )
        usage_limit_reached = factory.Trait(
            usage_count=5,
            usage_limit=5,
            first_used_at=factory.LazyFunction(timezone.now),
            last_used_at=factory.LazyFunction(timezone.now),
        )
        quantity_limit_reached = factory.Trait(
            used_quantity=10,
            quantity_limit=10,
            usage_count=1,
            first_used_at=factory.LazyFunction(timezone.now),
            last_used_at=factory.LazyFunction(timezone.now),
        )
        amount_limit_reached = factory.Trait(
            used_amount=Decimal("500.00"),
            amount_limit=Decimal("500.00"),
            usage_count=1,
            first_used_at=factory.LazyFunction(timezone.now),
            last_used_at=factory.LazyFunction(timezone.now),
        )
        with_period = factory.Trait(
            period_start=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
            period_end=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )
        expired_period = factory.Trait(
            period_start=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            period_end=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )
        future_period = factory.Trait(
            period_start=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=1)
            ),
            period_end=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {"source": "factory", "campaign": "test"}
            ),
        )
        usd = factory.Trait(currency="USD")
        eur = factory.Trait(currency="EUR")