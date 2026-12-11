from __future__ import annotations

from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.tests.factories.payment_link_share_tracking_factory import (
    PaymentLinkForShareTrackingFactory,
)


class PaymentLinkShareFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkShare

    payment_link = factory.SubFactory(PaymentLinkForShareTrackingFactory)
    created_by_id = factory.Faker("uuid4")
    channel = PaymentLinkShare.Channel.DIRECT
    status = PaymentLinkShare.Status.CREATED
    share_token = factory.LazyFunction(PaymentLinkShare.generate_share_token)
    recipient_name = ""
    recipient_email = ""
    recipient_phone = ""
    recipient_identifier = ""
    share_url = factory.LazyAttribute(
        lambda obj: f"https://payments.example.com/share/{obj.share_token}"
    )
    message = ""
    reference = factory.Sequence(lambda n: f"share-reference-{n}")
    shared_at = None
    revoked_at = None
    expires_at = None
    metadata = factory.LazyFunction(dict)

    class Params:
        shared = factory.Trait(
            status=PaymentLinkShare.Status.SHARED,
            shared_at=factory.LazyFunction(timezone.now),
        )
        revoked = factory.Trait(
            status=PaymentLinkShare.Status.REVOKED,
            revoked_at=factory.LazyFunction(timezone.now),
        )
        expired = factory.Trait(
            status=PaymentLinkShare.Status.EXPIRED,
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timedelta(days=1)
            ),
        )
        with_recipient_email = factory.Trait(
            recipient_email=factory.Sequence(
                lambda n: f"recipient-{n}@example.com"
            ),
        )
        with_recipient_phone = factory.Trait(
            recipient_phone=factory.Sequence(
                lambda n: f"+1555000{n:04d}"
            ),
        )
        with_recipient_identifier = factory.Trait(
            recipient_identifier=factory.Sequence(
                lambda n: f"recipient-{n}"
            ),
        )
        with_message = factory.Trait(
            message=factory.Faker("text", max_nb_chars=250),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "campaign": "payment-link-sharing",
                }
            ),
        )
        email_channel = factory.Trait(
            channel=PaymentLinkShare.Channel.EMAIL,
        )
        sms_channel = factory.Trait(
            channel=PaymentLinkShare.Channel.SMS,
        )
        whatsapp_channel = factory.Trait(
            channel=PaymentLinkShare.Channel.WHATSAPP,
        )
        social_channel = factory.Trait(
            channel=PaymentLinkShare.Channel.FACEBOOK,
        )