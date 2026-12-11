Pythonimport factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkCheckoutFactory(DjangoModelFactory):
    """Factory for payment link checkout configurations."""

    class Meta:
        model = PaymentLinkCheckout

    payment_link = factory.SubFactory(PaymentLinkFactory)

    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    is_enabled = True
    layout = PaymentLinkCheckout.Layout.STANDARD
    customer_account_mode = PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY

    collect_customer_name = True
    collect_customer_email = True
    phone_collection_mode = PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL

    billing_address_collection = (
        PaymentLinkCheckout.AddressCollectionMode.DISABLED
    )
    shipping_address_collection = (
        PaymentLinkCheckout.AddressCollectionMode.DISABLED
    )

    allow_save_payment_method = False
    allow_customer_note = False
    customer_note_label = ""
    customer_note_required = False

    show_order_summary = True
    show_payment_reference = True

    require_terms_acceptance = False
    terms_url = ""
    require_privacy_policy_acceptance = False
    privacy_policy_url = ""
    terms_acceptance_label = ""
    privacy_acceptance_label = ""

    success_redirect_url = ""
    cancel_redirect_url = ""
    success_message = ""
    failure_message = ""

    checkout_expiration_minutes = None
    locale = ""
    metadata = factory.LazyFunction(dict)