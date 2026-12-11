import uuid
from decimal import Decimal

import factory
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink


class PaymentLinkFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLink

    id = factory.LazyFunction(uuid.uuid4)
    public_id = factory.LazyFunction(uuid.uuid4)

    organization_id = factory.LazyFunction(uuid.uuid4)
    context_id = factory.LazyFunction(uuid.uuid4)
    created_by_id = factory.LazyFunction(uuid.uuid4)

    name = factory.Sequence(lambda n: f"Payment Link {n + 1}")
    title = factory.Sequence(lambda n: f"Payment Request {n + 1}")
    description = factory.Faker("paragraph")
    slug = factory.Sequence(lambda n: f"payment-link-{n + 1}")

    link_type = PaymentLink.LinkType.ONE_TIME
    purpose = PaymentLink.Purpose.GENERAL
    amount_type = PaymentLink.AmountType.FIXED

    amount = Decimal("1000.0000")
    minimum_amount = None
    maximum_amount = None

    currency = "NGN"

    status = PaymentLink.Status.DRAFT
    is_active = False
    is_public = True

    requires_authentication = False
    allow_partial_payment = False
    allow_overpayment = False

    max_uses = None
    max_uses_per_customer = None
    usage_count = 0

    starts_at = None
    expires_at = None

    activated_at = None
    completed_at = None
    cancelled_at = None

    metadata = factory.LazyFunction(dict)
    internal_notes = ""

    @factory.lazy_attribute
    def starts_at(self):
        return None

    @factory.lazy_attribute
    def expires_at(self):
        return None

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        return super()._create(model_class, *args, **kwargs)

    class Params:
        active = factory.Trait(
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            activated_at=factory.LazyFunction(timezone.now),
        )

        paused = factory.Trait(
            status=PaymentLink.Status.PAUSED,
            is_active=False,
        )

        expired = factory.Trait(
            status=PaymentLink.Status.EXPIRED,
            is_active=False,
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )

        completed = factory.Trait(
            status=PaymentLink.Status.COMPLETED,
            is_active=False,
            completed_at=factory.LazyFunction(timezone.now),
        )

        cancelled = factory.Trait(
            status=PaymentLink.Status.CANCELLED,
            is_active=False,
            cancelled_at=factory.LazyFunction(timezone.now),
        )

        reusable = factory.Trait(
            link_type=PaymentLink.LinkType.REUSABLE,
        )

        recurring = factory.Trait(
            link_type=PaymentLink.LinkType.RECURRING,
        )

        customer_defined_amount = factory.Trait(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("10000.0000"),
        )

        ranged_amount = factory.Trait(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("500.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        unlimited_usage = factory.Trait(
            max_uses=None,
            max_uses_per_customer=None,
        )

        limited_usage = factory.Trait(
            max_uses=10,
            max_uses_per_customer=2,
        )

        invoice = factory.Trait(
            purpose=PaymentLink.Purpose.INVOICE,
        )

        billing = factory.Trait(
            purpose=PaymentLink.Purpose.BILLING,
        )

        subscription = factory.Trait(
            purpose=PaymentLink.Purpose.SUBSCRIPTION,
            link_type=PaymentLink.LinkType.RECURRING,
        )

        enrollment = factory.Trait(
            purpose=PaymentLink.Purpose.ENROLLMENT,
        )

        examination = factory.Trait(
            purpose=PaymentLink.Purpose.EXAMINATION,
        )

        course = factory.Trait(
            purpose=PaymentLink.Purpose.COURSE,
        )

        donation = factory.Trait(
            purpose=PaymentLink.Purpose.DONATION,
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=None,
            maximum_amount=None,
        )

        private = factory.Trait(
            is_public=False,
            requires_authentication=True,
        )

        partial_payment = factory.Trait(
            allow_partial_payment=True,
        )

        overpayment = factory.Trait(
            allow_overpayment=True,
        )

        scheduled = factory.Trait(
            starts_at=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=1)
            ),
        )

        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )