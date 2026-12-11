import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkRedemptionFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkRedemption

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: getattr(obj.payment_link, "context_id", None)
    )

    reference = factory.Sequence(
        lambda n: f"PLR-{n:012d}"
    )
    external_reference = ""
    idempotency_key = ""

    status = PaymentLinkRedemption.Status.PENDING
    amount = factory.LazyFunction(lambda: 1000.00)
    currency = "NGN"

    redeemed_by = factory.Faker("name")
    beneficiary_reference = ""
    beneficiary_name = ""
    customer_email = factory.Faker("email")
    customer_phone = factory.Faker("phone_number")

    quantity = 1
    description = factory.Faker("sentence")
    failure_code = ""
    failure_message = ""

    redeemed_at = None
    failed_at = None
    reversed_at = None
    cancelled_at = None

    metadata = factory.LazyFunction(dict)

    class Params:
        redeemed = factory.Trait(
            status=PaymentLinkRedemption.Status.REDEEMED,
            redeemed_at=factory.LazyFunction(timezone.now),
        )
        failed = factory.Trait(
            status=PaymentLinkRedemption.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            failure_code="PAYMENT_FAILED",
            failure_message="The associated payment could not be completed.",
        )
        reversed = factory.Trait(
            status=PaymentLinkRedemption.Status.REVERSED,
            reversed_at=factory.LazyFunction(timezone.now),
        )
        cancelled = factory.Trait(
            status=PaymentLinkRedemption.Status.CANCELLED,
            cancelled_at=factory.LazyFunction(timezone.now),
        )
        with_external_reference = factory.Trait(
            external_reference=factory.Sequence(
                lambda n: f"EXT-REDEMPTION-{n:010d}"
            )
        )
        with_idempotency_key = factory.Trait(
            idempotency_key=factory.Sequence(
                lambda n: f"redemption-idempotency-{n:010d}"
            )
        )
        with_beneficiary = factory.Trait(
            beneficiary_reference=factory.Sequence(
                lambda n: f"BEN-{n:010d}"
            ),
            beneficiary_name=factory.Faker("name"),
        )
        with_customer_details = factory.Trait(
            customer_email=factory.Faker("email"),
            customer_phone=factory.Faker("phone_number"),
        )
        without_customer_details = factory.Trait(
            customer_email="",
            customer_phone="",
        )
        without_optional_details = factory.Trait(
            redeemed_by="",
            beneficiary_reference="",
            beneficiary_name="",
            customer_email="",
            customer_phone="",
            description="",
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "checkout",
                    "campaign": "test-campaign",
                }
            )
        )
        multiple_quantity = factory.Trait(
            quantity=3,
        )