import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAccessLogFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkAccessLog

    class Params:
        denied = factory.Trait(
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Access denied by access policy.",
            http_status_code=403,
        )
        challenged = factory.Trait(
            result=PaymentLinkAccessLog.Result.CHALLENGED,
            failure_reason="Authentication is required.",
            http_status_code=401,
        )
        failed = factory.Trait(
            result=PaymentLinkAccessLog.Result.FAILED,
            failure_reason="The access request could not be processed.",
            http_status_code=500,
        )
        authenticated = factory.Trait(
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
            actor_id=factory.LazyFunction(uuid.uuid4),
        )
        api_access = factory.Trait(
            access_type=PaymentLinkAccessLog.AccessType.API,
            access_method=PaymentLinkAccessLog.AccessMethod.API,
            http_method="POST",
        )
        embedded_access = factory.Trait(
            access_method=PaymentLinkAccessLog.AccessMethod.EMBEDDED,
        )

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    actor_id = None
    request_id = factory.LazyFunction(uuid.uuid4)

    access_type = PaymentLinkAccessLog.AccessType.VIEW
    access_method = PaymentLinkAccessLog.AccessMethod.PUBLIC
    result = PaymentLinkAccessLog.Result.ALLOWED

    is_authenticated = False

    visitor_id = factory.Sequence(
        lambda number: f"visitor-{number}"
    )
    session_key = factory.Sequence(
        lambda number: f"session-{number}"
    )

    ip_address = factory.Faker("ipv4")
    user_agent = factory.Faker("user_agent")
    referrer_url = factory.Faker("url")
    request_path = factory.LazyAttribute(
        lambda obj: f"/payment-links/{obj.payment_link.public_id}/"
    )
    http_method = "GET"
    http_status_code = 200

    country_code = "NG"
    failure_reason = ""

    duration_ms = factory.Faker(
        "random_int",
        min=1,
        max=5000,
    )

    metadata = factory.LazyFunction(
        lambda: {
            "source": "web",
            "device_type": "desktop",
        }
    )

    accessed_at = factory.LazyFunction(timezone.now)