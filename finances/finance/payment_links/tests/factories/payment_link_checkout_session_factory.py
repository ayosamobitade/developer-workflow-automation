import uuid
from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_session import (
    PaymentLinkCheckoutSession,
)


class PaymentLinkCheckoutSessionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkCheckoutSession
        django_get_or_create = ("session_key",)

    checkout = factory.SubFactory(
        "core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory.PaymentLinkCheckoutFactory"
    )

    session_key = factory.Sequence(
        lambda n: f"checkout-session-{n}-{uuid.uuid4().hex[:12]}"
    )

    idempotency_key = factory.Sequence(
        lambda n: f"checkout-idempotency-{n}"
    )

    customer_type = PaymentLinkCheckoutSession.CustomerType.GUEST
    customer_id = None

    status = PaymentLinkCheckoutSession.Status.CREATED
    current_step = PaymentLinkCheckoutSession.Step.CUSTOMER_INFORMATION

    customer_email = factory.Faker("email")
    customer_name = factory.Faker("name")
    customer_phone = factory.Faker("phone_number")
    customer_note = ""

    customer_information = factory.LazyFunction(dict)
    billing_address = factory.LazyFunction(dict)
    shipping_address = factory.LazyFunction(dict)
    form_data = factory.LazyFunction(dict)
    acceptance_records = factory.LazyFunction(dict)

    terms_accepted_at = None
    privacy_policy_accepted_at = None

    amount = factory.Faker(
        "pydecimal",
        left_digits=5,
        right_digits=4,
        positive=True,
    )
    currency = "NGN"

    payment_reference = ""
    payment_id = None

    failure_code = ""
    failure_message = ""

    expires_at = factory.LazyFunction(
        lambda: timezone.now() + timedelta(minutes=30)
    )

    started_at = None
    completed_at = None
    cancelled_at = None
    last_activity_at = None

    metadata = factory.LazyFunction(dict)

    class Params:
        registered_customer = factory.Trait(
            customer_type=PaymentLinkCheckoutSession.CustomerType.REGISTERED,
            customer_id=factory.LazyFunction(uuid.uuid4),
        )

        in_progress = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.IN_PROGRESS,
            current_step=PaymentLinkCheckoutSession.Step.REVIEW,
            started_at=factory.LazyFunction(timezone.now),
            last_activity_at=factory.LazyFunction(timezone.now),
        )

        pending_payment = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.PENDING_PAYMENT,
            current_step=PaymentLinkCheckoutSession.Step.PAYMENT,
            started_at=factory.LazyFunction(timezone.now),
            last_activity_at=factory.LazyFunction(timezone.now),
            payment_reference=factory.Sequence(
                lambda n: f"payment-reference-{n}"
            ),
        )

        completed = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.COMPLETED,
            current_step=PaymentLinkCheckoutSession.Step.COMPLETED,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timedelta(minutes=5)
            ),
            completed_at=factory.LazyFunction(timezone.now),
            last_activity_at=factory.LazyFunction(timezone.now),
        )

        failed = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.FAILED,
            failure_code="PAYMENT_FAILED",
            failure_message="The payment could not be completed.",
            last_activity_at=factory.LazyFunction(timezone.now),
        )

        cancelled = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.CANCELLED,
            cancelled_at=factory.LazyFunction(timezone.now),
            last_activity_at=factory.LazyFunction(timezone.now),
        )

        expired = factory.Trait(
            status=PaymentLinkCheckoutSession.Status.EXPIRED,
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timedelta(minutes=5)
            ),
            last_activity_at=factory.LazyFunction(timezone.now),
        )

        terms_accepted = factory.Trait(
            terms_accepted_at=factory.LazyFunction(timezone.now),
            acceptance_records=factory.LazyFunction(
                lambda: {
                    "terms": {
                        "accepted": True,
                        "accepted_at": timezone.now().isoformat(),
                    }
                }
            ),
        )

        privacy_policy_accepted = factory.Trait(
            privacy_policy_accepted_at=factory.LazyFunction(timezone.now),
            acceptance_records=factory.LazyFunction(
                lambda: {
                    "privacy_policy": {
                        "accepted": True,
                        "accepted_at": timezone.now().isoformat(),
                    }
                }
            ),
        )