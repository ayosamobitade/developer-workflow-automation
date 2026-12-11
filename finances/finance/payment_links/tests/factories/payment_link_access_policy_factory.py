import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAccessPolicyFactory(DjangoModelFactory):
    """Factory for creating valid payment link access policies."""

    class Meta:
        model = PaymentLinkAccessPolicy

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    name = factory.Sequence(
        lambda n: f"Payment Link Access Policy {n + 1}"
    )
    description = factory.Faker("sentence")

    status = PaymentLinkAccessPolicy.Status.ACTIVE
    access_mode = PaymentLinkAccessPolicy.AccessMode.PUBLIC

    is_enabled = True
    require_authentication = False
    allow_public_access = True
    allow_embedded_access = False
    allow_api_access = False

    password_hash = ""
    password_required = False
    password_max_attempts = 5
    password_lockout_minutes = 15

    token_required = False
    allow_multiple_tokens = True
    token_expiration_required = False
    max_active_tokens = None

    restrict_domains = False
    allowed_domains = factory.LazyFunction(list)

    restrict_ip_addresses = False
    allowed_ip_addresses = factory.LazyFunction(list)

    enable_rate_limiting = True
    rate_limit_max_attempts = 60
    rate_limit_window_seconds = 60
    rate_limit_lockout_seconds = 300

    enable_suspicious_access_detection = True
    block_suspicious_access = False

    starts_at = None
    expires_at = None
    last_activated_at = None

    metadata = factory.LazyFunction(dict)
    internal_notes = ""

    class Params:
        password_protected = factory.Trait(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            password_required=True,
            password_hash=factory.LazyFunction(
                lambda: PaymentLinkAccessPolicyFactory._make_password_hash(
                    "test-password"
                )
            ),
        )

        token_protected = factory.Trait(
            access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            token_required=True,
        )

        authenticated = factory.Trait(
            access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
            require_authentication=True,
            allow_public_access=False,
        )

        domain_restricted = factory.Trait(
            access_mode=PaymentLinkAccessPolicy.AccessMode.RESTRICTED,
            restrict_domains=True,
            allowed_domains=factory.LazyFunction(
                lambda: ["example.com", "payments.example.org"]
            ),
            allow_public_access=False,
        )

        ip_restricted = factory.Trait(
            access_mode=PaymentLinkAccessPolicy.AccessMode.RESTRICTED,
            restrict_ip_addresses=True,
            allowed_ip_addresses=factory.LazyFunction(
                lambda: ["192.0.2.0/24", "2001:db8::/32"]
            ),
            allow_public_access=False,
        )

        disabled = factory.Trait(
            status=PaymentLinkAccessPolicy.Status.DISABLED,
            is_enabled=False,
        )

        scheduled = factory.Trait(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            starts_at=factory.LazyFunction(
                lambda: __import__("django.utils.timezone", fromlist=["now"]).now()
                + __import__("datetime").timedelta(days=1)
            ),
        )

        expired = factory.Trait(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
            is_enabled=False,
            expires_at=factory.LazyFunction(
                lambda: __import__("django.utils.timezone", fromlist=["now"]).now()
                - __import__("datetime").timedelta(days=1)
            ),
        )

    @staticmethod
    def _make_password_hash(raw_password):
        from django.contrib.auth.hashers import make_password

        return make_password(raw_password)

    @factory.post_generation
    def validate_policy(self, create, extracted, **kwargs):
        if create:
            self.full_clean()