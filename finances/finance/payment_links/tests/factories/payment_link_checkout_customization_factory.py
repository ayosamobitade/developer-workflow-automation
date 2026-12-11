import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.models.checkout.payment_link_checkout_customization import (
    PaymentLinkCheckoutCustomization,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkCheckoutFactory(DjangoModelFactory):
    """Creates checkout configurations required by customization factories."""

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
    customer_note_required = False
    show_order_summary = True
    show_payment_reference = True
    require_terms_acceptance = False
    require_privacy_policy_acceptance = False
    metadata = factory.LazyFunction(dict)


class PaymentLinkCheckoutCustomizationFactory(DjangoModelFactory):
    """Creates valid payment-link checkout customization records."""

    class Meta:
        model = PaymentLinkCheckoutCustomization

    checkout = factory.SubFactory(PaymentLinkCheckoutFactory)
    organization_id = factory.LazyAttribute(
        lambda obj: obj.checkout.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.checkout.context_id
    )

    is_enabled = True
    theme_mode = PaymentLinkCheckoutCustomization.ThemeMode.LIGHT

    brand_name = factory.Faker("company")
    logo_url = factory.Faker("image_url")
    logo_alt_text = factory.Faker("company")
    logo_position = PaymentLinkCheckoutCustomization.LogoPosition.CENTER
    logo_width = 160

    cover_image_url = ""
    show_brand_name = True
    show_logo = True
    show_cover_image = False

    primary_color = "#2563EB"
    secondary_color = "#475569"
    accent_color = "#0EA5E9"
    page_background_color = "#F8FAFC"
    surface_color = "#FFFFFF"
    heading_color = "#0F172A"
    body_text_color = "#334155"
    muted_text_color = "#64748B"
    border_color = "#E2E8F0"
    button_background_color = "#2563EB"
    button_text_color = "#FFFFFF"

    button_style = PaymentLinkCheckoutCustomization.ButtonStyle.SOLID
    button_border_radius = (
        PaymentLinkCheckoutCustomization.BorderRadius.MEDIUM
    )
    card_border_radius = (
        PaymentLinkCheckoutCustomization.BorderRadius.LARGE
    )
    input_border_radius = (
        PaymentLinkCheckoutCustomization.BorderRadius.MEDIUM
    )

    font_family = PaymentLinkCheckoutCustomization.FontFamily.SYSTEM
    base_font_size = 16
    heading_font_size = 24
    content_width = PaymentLinkCheckoutCustomization.ContentWidth.STANDARD

    show_secure_payment_badge = True
    show_powered_by = True
    custom_footer_text = ""

    custom_css_variables = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    class Params:
        dark_theme = factory.Trait(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.DARK,
            page_background_color="#0F172A",
            surface_color="#1E293B",
            heading_color="#F8FAFC",
            body_text_color="#E2E8F0",
            muted_text_color="#94A3B8",
            border_color="#334155",
        )

        custom_theme = factory.Trait(
            theme_mode=PaymentLinkCheckoutCustomization.ThemeMode.CUSTOM,
        )

        with_cover_image = factory.Trait(
            show_cover_image=True,
            cover_image_url=factory.Faker("image_url"),
        )

        without_logo = factory.Trait(
            show_logo=False,
            logo_url="",
        )

        branded = factory.Trait(
            show_brand_name=True,
            show_logo=True,
        )

        disabled = factory.Trait(
            is_enabled=False,
        )