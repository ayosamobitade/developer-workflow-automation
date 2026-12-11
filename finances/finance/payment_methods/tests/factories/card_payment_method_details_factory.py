import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)
from core.finance.payment_methods.tests.factories.card_payment_method_factory import (
    CardPaymentMethodFactory,
)


class CardPaymentMethodDetailsFactory(DjangoModelFactory):
    """Factory for supplementary card payment method details."""

    class Meta:
        model = CardPaymentMethodDetails

    class Params:
        three_ds_enabled = factory.Trait(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_2,
        )
        frictionless_authentication = factory.Trait(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_2,
            supports_frictionless_authentication=True,
        )
        challenge_authentication = factory.Trait(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_2,
            supports_challenge_authentication=True,
        )
        full_3ds_support = factory.Trait(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_2,
            supports_frictionless_authentication=True,
            supports_challenge_authentication=True,
        )
        network_tokenized = factory.Trait(
            supports_network_tokenization=True,
            token_assurance_level=CardPaymentMethodDetails.TokenAssuranceLevel.HIGH,
            token_requestor_reference="token-requestor-001",
        )
        low_token_assurance = factory.Trait(
            supports_network_tokenization=True,
            token_assurance_level=CardPaymentMethodDetails.TokenAssuranceLevel.LOW,
            token_requestor_reference="token-requestor-002",
        )
        medium_token_assurance = factory.Trait(
            supports_network_tokenization=True,
            token_assurance_level=CardPaymentMethodDetails.TokenAssuranceLevel.MEDIUM,
            token_requestor_reference="token-requestor-003",
        )
        recurring_enabled = factory.Trait(
            supports_recurring_transactions=True,
            supports_stored_credentials=True,
        )
        installment_enabled = factory.Trait(
            supports_installment_transactions=True,
        )
        account_updater_enabled = factory.Trait(
            supports_account_updater=True,
        )
        digital_wallet = factory.Trait(
            digital_wallet_provider="Apple Pay",
            supports_network_tokenization=True,
            token_assurance_level=CardPaymentMethodDetails.TokenAssuranceLevel.HIGH,
        )
        enriched = factory.Trait(
            provider_enrichment_reference="enrichment-reference-001",
            enrichment_source="Card Enrichment Provider",
            enrichment_timestamp=factory.LazyFunction(timezone.now),
        )
        premium = factory.Trait(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            card_product_name="Premium Platinum",
            card_product_code="PREMIUM-PLATINUM",
        )
        business = factory.Trait(
            card_level=CardPaymentMethodDetails.CardLevel.BUSINESS,
            card_product_name="Business Card",
            card_product_code="BUSINESS-CARD",
            issuer_segment="Business",
        )

    card_payment_method = factory.SubFactory(CardPaymentMethodFactory)

    card_product_name = factory.Sequence(
        lambda n: f"Card Product {n}"
    )
    card_product_code = factory.Sequence(
        lambda n: f"CARD-PRODUCT-{n:05d}"
    )
    card_level = CardPaymentMethodDetails.CardLevel.UNKNOWN

    issuer_segment = ""
    issuer_contact_phone = ""
    issuer_website_url = ""

    card_currency_code = "USD"
    card_region = ""

    is_3ds_supported = False
    three_ds_version = ""
    supports_frictionless_authentication = False
    supports_challenge_authentication = False

    supports_recurring_transactions = False
    supports_installment_transactions = False
    supports_stored_credentials = False
    supports_account_updater = False

    supports_network_tokenization = False
    token_assurance_level = (
        CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
    )
    token_requestor_reference = ""

    digital_wallet_provider = ""

    provider_enrichment_reference = ""
    enrichment_source = ""
    enrichment_timestamp = None

    metadata = factory.LazyFunction(dict)