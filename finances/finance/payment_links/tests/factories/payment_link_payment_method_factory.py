Pythonimport uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)
from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)


class PaymentLinkFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLink

    organization_id = factory.LazyFunction(uuid.uuid4)
    created_by_id = factory.LazyFunction(uuid.uuid4)
    name = factory.Sequence(lambda n: f"Test Payment Link {n}")
    title = factory.Sequence(lambda n: f"Test Payment Link Title {n}")
    slug = factory.Sequence(lambda n: f"test-payment-link-{n}")
    currency = "NGN"


class PaymentLinkProviderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkProvider

    code = factory.Sequence(lambda n: f"test-provider-{n}")
    name = factory.Sequence(lambda n: f"Test Provider {n}")
    display_name = factory.Sequence(lambda n: f"Test Payment Provider {n}")
    provider_type = PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
    status = PaymentLinkProvider.Status.ACTIVE
    environment = PaymentLinkProvider.Environment.BOTH
    supported_currencies = factory.LazyFunction(lambda: ["NGN"])
    supported_countries = factory.LazyFunction(lambda: ["NG"])
    supported_payment_methods = factory.LazyFunction(lambda: ["card"])
    capabilities = factory.LazyFunction(dict)
    configuration_schema = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)
    is_test_mode_supported = True
    is_live_mode_supported = True


class PaymentLinkPaymentMethodFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkPaymentMethod

    payment_link = factory.SubFactory(PaymentLinkFactory)
    provider = factory.SubFactory(PaymentLinkProviderFactory)

    method_code = "card"
    name = "Card Payment"
    display_name = "Pay with Card"
    description = "Pay securely using a debit or credit card."

    status = PaymentLinkPaymentMethod.Status.ACTIVE
    environment = PaymentLinkPaymentMethod.Environment.BOTH

    is_default = False
    is_featured = False
    requires_customer_action = False
    supports_refunds = True
    supports_recurring = False

    minimum_amount = None
    maximum_amount = None

    configuration = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    priority = 100
    activated_at = factory.LazyFunction(timezone.now)
    deactivated_at = None