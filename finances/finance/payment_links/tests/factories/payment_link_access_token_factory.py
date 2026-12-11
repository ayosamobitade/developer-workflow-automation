Pythonimport factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)
from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)


class PaymentLinkAccessTokenFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkAccessToken
        django_get_or_create = ("token_hash",)

    class Params:
        raw_token = factory.LazyFunction(
            PaymentLinkAccessToken.generate_token
        )

    access_policy = factory.SubFactory(
        PaymentLinkAccessPolicyFactory,
        access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
        token_required=True,
    )

    payment_link = factory.SelfAttribute("access_policy.payment_link")
    organization_id = factory.SelfAttribute(
        "access_policy.organization_id"
    )
    context_id = factory.SelfAttribute("access_policy.context_id")

    created_by_id = factory.LazyFunction(
        __import__("uuid").uuid4
    )

    name = factory.Sequence(
        lambda n: f"Payment link access token {n + 1}"
    )
    description = factory.Faker("sentence")

    token_hash = factory.LazyAttribute(
        lambda obj: PaymentLinkAccessToken.hash_token(obj.raw_token)
    )
    token_prefix = factory.LazyAttribute(
        lambda obj: obj.raw_token[:16]
    )

    status = PaymentLinkAccessToken.Status.ACTIVE
    is_enabled = True

    expires_at = None
    max_uses = None
    usage_count = 0
    last_used_at = None
    revoked_at = None

    metadata = factory.LazyFunction(dict)
    internal_notes = ""