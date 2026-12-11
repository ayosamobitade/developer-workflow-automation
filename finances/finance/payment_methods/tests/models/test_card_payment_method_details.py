import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)
from core.finance.payment_methods.tests.factories.card_payment_method_details_factory import (
    CardPaymentMethodDetailsFactory,
)


pytestmark = pytest.mark.django_db


class TestCardPaymentMethodDetailsCreation:
    def test_factory_creates_valid_details(self):
        details = CardPaymentMethodDetailsFactory()

        assert isinstance(details, CardPaymentMethodDetails)
        assert details.pk is not None
        assert isinstance(details.pk, uuid.UUID)
        assert details.card_payment_method_id is not None

    def test_card_payment_method_relationship_is_one_to_one(self):
        details = CardPaymentMethodDetailsFactory()

        assert details.card_payment_method.details == details

    def test_default_values_are_applied(self):
        details = CardPaymentMethodDetailsFactory()

        assert details.card_level == CardPaymentMethodDetails.CardLevel.UNKNOWN
        assert details.is_3ds_supported is False
        assert details.three_ds_version == ""
        assert details.supports_frictionless_authentication is False
        assert details.supports_challenge_authentication is False
        assert details.supports_recurring_transactions is False
        assert details.supports_installment_transactions is False
        assert details.supports_stored_credentials is False
        assert details.supports_account_updater is False
        assert details.supports_network_tokenization is False
        assert (
            details.token_assurance_level
            == CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
        )
        assert details.metadata == {}

    def test_created_and_updated_timestamps_are_populated(self):
        details = CardPaymentMethodDetailsFactory()

        assert details.created_at is not None
        assert details.updated_at is not None
        assert details.created_at <= timezone.now()
        assert details.updated_at <= timezone.now()

    def test_metadata_is_independent_between_instances(self):
        first = CardPaymentMethodDetailsFactory()
        second = CardPaymentMethodDetailsFactory()

        first.metadata["source"] = "first"

        assert second.metadata == {}


class TestCardPaymentMethodDetailsNormalization:
    def test_currency_code_is_normalized_to_uppercase(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="ngn")

        assert details.card_currency_code == "NGN"

    def test_text_fields_are_stripped_on_save(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="  Premium Card  ",
            card_product_code="  PREMIUM-001  ",
            issuer_segment="  Retail Banking  ",
            issuer_contact_phone="  +2348000000000  ",
            issuer_website_url="  https://issuer.example.com  ",
            card_currency_code=" usd ",
            card_region="  West Africa  ",
            token_requestor_reference="  requestor-001  ",
            digital_wallet_provider="  Apple Pay  ",
            provider_enrichment_reference="  enrichment-001  ",
            enrichment_source="  Provider  ",
        )

        assert details.card_product_name == "Premium Card"
        assert details.card_product_code == "PREMIUM-001"
        assert details.issuer_segment == "Retail Banking"
        assert details.issuer_contact_phone == "+2348000000000"
        assert details.issuer_website_url == "https://issuer.example.com"
        assert details.card_currency_code == "USD"
        assert details.card_region == "West Africa"
        assert details.token_requestor_reference == "requestor-001"
        assert details.digital_wallet_provider == "Apple Pay"
        assert details.provider_enrichment_reference == "enrichment-001"
        assert details.enrichment_source == "Provider"

    def test_normalized_values_are_persisted(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="eur")
        details.refresh_from_db()

        assert details.card_currency_code == "EUR"


class TestCardPaymentMethodDetailsValidation:
    def test_valid_three_letter_currency_code_is_accepted(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="GBP")

        details.full_clean()

        assert details.card_currency_code == "GBP"

    @pytest.mark.parametrize(
        "currency_code",
        [
            "US",
            "USDD",
            "12A",
            "U$D",
            "U D",
        ],
    )
    def test_invalid_currency_code_is_rejected(self, currency_code):
        details = CardPaymentMethodDetailsFactory()
        details.card_currency_code = currency_code

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "card_currency_code" in exc_info.value.message_dict

    def test_non_dictionary_metadata_is_rejected(self):
        details = CardPaymentMethodDetailsFactory()
        details.metadata = ["not", "a", "dictionary"]

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_three_ds_version_requires_three_ds_support(self):
        details = CardPaymentMethodDetailsFactory()
        details.is_3ds_supported = False
        details.three_ds_version = CardPaymentMethodDetails.ThreeDSVersion.V2_2

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "three_ds_version" in exc_info.value.message_dict

    def test_frictionless_authentication_requires_three_ds_support(self):
        details = CardPaymentMethodDetailsFactory()
        details.is_3ds_supported = False
        details.supports_frictionless_authentication = True

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "is_3ds_supported" in exc_info.value.message_dict

    def test_challenge_authentication_requires_three_ds_support(self):
        details = CardPaymentMethodDetailsFactory()
        details.is_3ds_supported = False
        details.supports_challenge_authentication = True

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "is_3ds_supported" in exc_info.value.message_dict

    def test_token_assurance_requires_network_tokenization(self):
        details = CardPaymentMethodDetailsFactory()
        details.supports_network_tokenization = False
        details.token_assurance_level = (
            CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
        )

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "token_assurance_level" in exc_info.value.message_dict

    def test_unknown_token_assurance_does_not_require_tokenization(self):
        details = CardPaymentMethodDetailsFactory(
            supports_network_tokenization=False,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
            ),
        )

        details.full_clean()

    def test_valid_three_ds_configuration_passes_validation(self):
        details = CardPaymentMethodDetailsFactory(full_3ds_support=True)

        details.full_clean()

        assert details.is_3ds_supported is True

    def test_valid_network_token_assurance_passes_validation(self):
        details = CardPaymentMethodDetailsFactory(network_tokenized=True)

        details.full_clean()

        assert details.has_network_token_assurance is True

    def test_invalid_card_level_choice_is_rejected(self):
        details = CardPaymentMethodDetailsFactory()
        details.card_level = "INVALID_LEVEL"

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "card_level" in exc_info.value.message_dict

    def test_invalid_three_ds_version_choice_is_rejected(self):
        details = CardPaymentMethodDetailsFactory(is_3ds_supported=True)
        details.three_ds_version = "9.9"

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "three_ds_version" in exc_info.value.message_dict

    def test_invalid_token_assurance_choice_is_rejected(self):
        details = CardPaymentMethodDetailsFactory(
            supports_network_tokenization=True
        )
        details.token_assurance_level = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "token_assurance_level" in exc_info.value.message_dict


class TestCardPaymentMethodDetailsProperties:
    def test_supports_3ds_authentication_when_version_is_set(self):
        details = CardPaymentMethodDetailsFactory(
            three_ds_enabled=True,
        )

        assert details.supports_3ds_authentication is True

    def test_supports_3ds_authentication_when_frictionless_is_enabled(self):
        details = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            supports_frictionless_authentication=True,
        )

        assert details.supports_3ds_authentication is True

    def test_supports_3ds_authentication_when_challenge_is_enabled(self):
        details = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            supports_challenge_authentication=True,
        )

        assert details.supports_3ds_authentication is True

    def test_supports_3ds_authentication_is_false_without_features(self):
        details = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            three_ds_version="",
            supports_frictionless_authentication=False,
            supports_challenge_authentication=False,
        )

        assert details.supports_3ds_authentication is False

    def test_supports_3ds_authentication_is_false_when_not_supported(self):
        details = CardPaymentMethodDetailsFactory()

        assert details.supports_3ds_authentication is False

    def test_has_network_token_assurance_when_assurance_is_known(self):
        details = CardPaymentMethodDetailsFactory(network_tokenized=True)

        assert details.has_network_token_assurance is True

    def test_has_network_token_assurance_is_false_when_assurance_is_unknown(self):
        details = CardPaymentMethodDetailsFactory(
            supports_network_tokenization=True,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
            ),
        )

        assert details.has_network_token_assurance is False

    def test_has_network_token_assurance_is_false_without_tokenization(self):
        details = CardPaymentMethodDetailsFactory()

        assert details.has_network_token_assurance is False

    def test_has_enrichment_data_when_source_is_present(self):
        details = CardPaymentMethodDetailsFactory(enrichment_source="Provider")

        assert details.has_enrichment_data is True

    def test_has_enrichment_data_when_reference_is_present(self):
        details = CardPaymentMethodDetailsFactory(
            provider_enrichment_reference="provider-reference"
        )

        assert details.has_enrichment_data is True

    def test_has_enrichment_data_when_timestamp_is_present(self):
        details = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=timezone.now()
        )

        assert details.has_enrichment_data is True

    def test_has_enrichment_data_is_false_without_enrichment_values(self):
        details = CardPaymentMethodDetailsFactory(
            enrichment_source="",
            provider_enrichment_reference="",
            enrichment_timestamp=None,
        )

        assert details.has_enrichment_data is False


class TestCardPaymentMethodDetailsPersistence:
    def test_record_can_be_retrieved_from_database(self):
        details = CardPaymentMethodDetailsFactory()

        retrieved = CardPaymentMethodDetails.objects.get(pk=details.pk)

        assert retrieved == details

    def test_one_to_one_relationship_prevents_duplicate_details(self):
        details = CardPaymentMethodDetailsFactory()

        duplicate = CardPaymentMethodDetails(
            card_payment_method=details.card_payment_method,
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_saving_updates_updated_at(self):
        details = CardPaymentMethodDetailsFactory()
        original_updated_at = details.updated_at

        details.card_product_name = "Updated Card Product"
        details.save()
        details.refresh_from_db()

        assert details.updated_at >= original_updated_at
        assert details.card_product_name == "Updated Card Product"

    def test_deleting_card_payment_method_cascades_to_details(self):
        details = CardPaymentMethodDetailsFactory()
        details_id = details.pk
        card_payment_method = details.card_payment_method

        card_payment_method.delete()

        assert not CardPaymentMethodDetails.objects.filter(
            pk=details_id
        ).exists()

    def test_string_representation_includes_details_label(self):
        details = CardPaymentMethodDetailsFactory()

        assert str(details).endswith(" details")

    def test_string_representation_uses_card_label_when_number_is_unavailable(self):
        details = CardPaymentMethodDetailsFactory()
        details.card_payment_method.last_four = ""
        details.card_payment_method.save()

        details.refresh_from_db()

        assert str(details) == "Card details"


class TestCardPaymentMethodDetailsMetadata:
    def test_metadata_accepts_nested_non_sensitive_values(self):
        metadata = {
            "product": {
                "category": "premium",
                "benefits": ["travel", "purchase-protection"],
            },
            "provider": "issuer-service",
            "verified": True,
        }

        details = CardPaymentMethodDetailsFactory(metadata=metadata)

        assert details.metadata == metadata

    def test_metadata_is_persisted(self):
        metadata = {
            "product_category": "premium",
            "issuer_region": "West Africa",
        }
        details = CardPaymentMethodDetailsFactory(metadata=metadata)

        details.refresh_from_db()

        assert details.metadata == metadata


class TestCardPaymentMethodDetailsFactoryTraits:
    def test_three_ds_enabled_trait(self):
        details = CardPaymentMethodDetailsFactory(three_ds_enabled=True)

        assert details.is_3ds_supported is True
        assert details.three_ds_version == (
            CardPaymentMethodDetails.ThreeDSVersion.V2_2
        )

    def test_frictionless_authentication_trait(self):
        details = CardPaymentMethodDetailsFactory(
            frictionless_authentication=True
        )

        assert details.is_3ds_supported is True
        assert details.supports_frictionless_authentication is True

    def test_challenge_authentication_trait(self):
        details = CardPaymentMethodDetailsFactory(
            challenge_authentication=True
        )

        assert details.is_3ds_supported is True
        assert details.supports_challenge_authentication is True

    def test_full_3ds_support_trait(self):
        details = CardPaymentMethodDetailsFactory(full_3ds_support=True)

        assert details.supports_3ds_authentication is True
        assert details.supports_frictionless_authentication is True
        assert details.supports_challenge_authentication is True

    def test_network_tokenized_trait(self):
        details = CardPaymentMethodDetailsFactory(network_tokenized=True)

        assert details.supports_network_tokenization is True
        assert details.token_assurance_level == (
            CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
        )
        assert details.has_network_token_assurance is True

    def test_recurring_enabled_trait(self):
        details = CardPaymentMethodDetailsFactory(recurring_enabled=True)

        assert details.supports_recurring_transactions is True
        assert details.supports_stored_credentials is True

    def test_installment_enabled_trait(self):
        details = CardPaymentMethodDetailsFactory(installment_enabled=True)

        assert details.supports_installment_transactions is True

    def test_account_updater_enabled_trait(self):
        details = CardPaymentMethodDetailsFactory(
            account_updater_enabled=True
        )

        assert details.supports_account_updater is True

    def test_digital_wallet_trait(self):
        details = CardPaymentMethodDetailsFactory(digital_wallet=True)

        assert details.digital_wallet_provider == "Apple Pay"
        assert details.supports_network_tokenization is True

    def test_enriched_trait(self):
        details = CardPaymentMethodDetailsFactory(enriched=True)

        assert details.provider_enrichment_reference
        assert details.enrichment_source
        assert details.enrichment_timestamp is not None
        assert details.has_enrichment_data is True

    def test_premium_trait(self):
        details = CardPaymentMethodDetailsFactory(premium=True)

        assert details.card_level == CardPaymentMethodDetails.CardLevel.PLATINUM
        assert details.card_product_name == "Premium Platinum"

    def test_business_trait(self):
        details = CardPaymentMethodDetailsFactory(business=True)

        assert details.card_level == CardPaymentMethodDetails.CardLevel.BUSINESS
        assert details.issuer_segment == "Business"