import uuid
from decimal import Decimal

import factory
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkPaymentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkPayment
        django_get_or_create = ("reference",)

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: getattr(obj.payment_link, "context_id", None)
    )

    reference = factory.Sequence(
        lambda n: f"PAY-{n:010d}-{uuid.uuid4().hex[:6].upper()}"
    )
    provider_reference = factory.LazyAttribute(
        lambda obj: f"PROV-{obj.reference}"
    )
    idempotency_key = ""

    status = PaymentLinkPayment.Status.PENDING
    payment_channel = PaymentLinkPayment.PaymentChannel.ONLINE

    amount = Decimal("1000.00")
    currency = "NGN"

    provider_fee = Decimal("0.00")
    platform_fee = Decimal("0.00")
    total_fee = Decimal("0.00")
    net_amount = Decimal("1000.00")
    refunded_amount = Decimal("0.00")

    customer_name = factory.Faker("name")
    customer_email = factory.Sequence(
        lambda n: f"customer{n}@example.com"
    )
    customer_phone = factory.Sequence(
        lambda n: f"+234800{n:07d}"
    )

    description = factory.Faker("sentence")
    failure_code = ""
    failure_message = ""
    provider_response_code = ""
    provider_response_message = ""

    paid_at = None
    failed_at = None
    cancelled_at = None
    expires_at = None

    metadata = factory.LazyFunction(dict)

    class Params:
        processing = factory.Trait(
            status=PaymentLinkPayment.Status.PROCESSING,
        )

        succeeded = factory.Trait(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=factory.LazyFunction(timezone.now),
        )

        failed = factory.Trait(
            status=PaymentLinkPayment.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            failure_code="PAYMENT_FAILED",
            failure_message="The payment could not be processed.",
        )

        cancelled = factory.Trait(
            status=PaymentLinkPayment.Status.CANCELLED,
            cancelled_at=factory.LazyFunction(timezone.now),
        )

        expired = factory.Trait(
            status=PaymentLinkPayment.Status.EXPIRED,
        )

        partially_refunded = factory.Trait(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=factory.LazyFunction(timezone.now),
            refunded_amount=Decimal("250.00"),
        )

        refunded = factory.Trait(
            status=PaymentLinkPayment.Status.REFUNDED,
            paid_at=factory.LazyFunction(timezone.now),
            refunded_amount=Decimal("1000.00"),
        )

        manual = factory.Trait(
            payment_channel=PaymentLinkPayment.PaymentChannel.MANUAL,
        )

        api = factory.Trait(
            payment_channel=PaymentLinkPayment.PaymentChannel.API,
        )

        other_channel = factory.Trait(
            payment_channel=PaymentLinkPayment.PaymentChannel.OTHER,
        )

        with_provider_reference = factory.Trait(
            provider_reference=factory.Sequence(
                lambda n: f"EXTERNAL-PAY-{n:08d}"
            ),
        )

        with_idempotency_key = factory.Trait(
            idempotency_key=factory.Sequence(
                lambda n: f"payment-idempotency-{n:08d}"
            ),
        )

        without_customer_details = factory.Trait(
            customer_name="",
            customer_email="",
            customer_phone="",
        )

        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(timezone.now),
        )

        with_fees = factory.Trait(
            amount=Decimal("1000.00"),
            provider_fee=Decimal("20.00"),
            platform_fee=Decimal("10.00"),
            total_fee=Decimal("30.00"),
            net_amount=Decimal("970.00"),
        )

        fully_refunded = factory.Trait(
            status=PaymentLinkPayment.Status.REFUNDED,
            paid_at=factory.LazyFunction(timezone.now),
            refunded_amount=Decimal("1000.00"),
        )

        partially_refunded_payment = factory.Trait(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=factory.LazyFunction(timezone.now),
            refunded_amount=Decimal("500.00"),
        )