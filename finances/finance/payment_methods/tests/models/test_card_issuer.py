import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)
from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.tests.factories.card_issuer_factory import (
    CardIssuerFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def card_network():
    return CardNetwork.objects.create(
        name="Visa",
        display_name="Visa",
        code=CardNetwork.NetworkCode.VISA,
        network_type=CardNetwork.NetworkType.INTERNATIONAL,
        supports_credit=True,
        supports_debit=True,
        supports_prepaid=True,
        supports_virtual_cards=True,
        supports_contactless=True,
        supports_international_transactions=True,
        is_active=True,
        is_verified=True,
    )


@pytest.fixture
def card_issuer(card_network):
    return CardIssuerFactory.create(card_network=card_network)


class TestCardIssuerCreation:
    def test_factory_creates_valid_card_issuer(self, card_issuer):
        assert isinstance(card_issuer, CardIssuer)
        assert card_issuer.pk is not None
        assert isinstance(card_issuer.pk, uuid.UUID)

    def test_factory_persists_card_issuer(self, card_issuer):
        assert CardIssuer.objects.filter(pk=card_issuer.pk).exists()

    def test_card_issuer_has_card_network(self, card_issuer, card_network):
        assert card_issuer.card_network == card_network
        assert card_issuer in card_network.card_issuers.all()

    def test_default_issuer_type_is_bank(self, card_issuer):
        assert card_issuer.issuer_type == CardIssuer.IssuerType.BANK

    def test_default_display_name_is_name(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="Example Bank",
            code="EXAMPLE",
            country_code="NG",
        )

        assert issuer.display_name == "Example Bank"

    def test_default_slug_is_generated(self, card_issuer):
        assert card_issuer.slug
        assert card_issuer.slug.startswith("ng-visa-")

    def test_default_metadata_is_dictionary(self, card_issuer):
        assert isinstance(card_issuer.metadata, dict)

    def test_timestamps_are_populated(self, card_issuer):
        assert card_issuer.created_at is not None
        assert card_issuer.updated_at is not None

    def test_factory_generates_unique_codes(self, card_network):
        first = CardIssuerFactory.create(card_network=card_network)
        second = CardIssuerFactory.create(card_network=card_network)

        assert first.code != second.code

    def test_factory_generates_unique_slugs(self, card_network):
        first = CardIssuerFactory.create(card_network=card_network)
        second = CardIssuerFactory.create(card_network=card_network)

        assert first.slug != second.slug


class TestCardIssuerFields:
    def test_name_is_stored(self, card_issuer):
        assert card_issuer.name.startswith("Test Card Issuer")

    def test_display_name_is_stored(self, card_issuer):
        assert card_issuer.display_name == card_issuer.name

    def test_code_is_normalized_to_uppercase(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="Example Bank",
            code="example01",
            country_code="ng",
        )

        assert issuer.code == "EXAMPLE01"

    def test_country_code_is_normalized_to_uppercase(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="Example Bank",
            code="EXAMPLE02",
            country_code="ng",
        )

        assert issuer.country_code == "NG"

    def test_text_fields_are_stripped(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="  Example Bank  ",
            display_name="  Example Display  ",
            code="  EXAMPLE03  ",
            country_code=" NG ",
            country_name="  Nigeria  ",
            description="  Example description  ",
        )

        assert issuer.name == "Example Bank"
        assert issuer.display_name == "Example Display"
        assert issuer.code == "EXAMPLE03"
        assert issuer.country_code == "NG"
        assert issuer.country_name == "Nigeria"
        assert issuer.description == "Example description"

    def test_optional_fields_can_be_blank(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="Minimal Bank",
            code="MINIMAL",
            country_code="NG",
        )

        assert issuer.description == ""
        assert issuer.country_name == ""
        assert issuer.logo_url == ""
        assert issuer.website_url == ""

    def test_metadata_can_store_nested_data(self, card_network):
        metadata = {
            "provider": "example",
            "features": {
                "instant_issuance": True,
                "supported_currencies": ["NGN", "USD"],
            },
        }

        issuer = CardIssuerFactory.create(
            card_network=card_network,
            metadata=metadata,
        )

        assert issuer.metadata == metadata

    def test_boolean_capabilities_are_persisted(self, card_network):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=True,
            supports_virtual_cards=True,
            supports_contactless=False,
            supports_international_cards=False,
        )

        issuer.refresh_from_db()

        assert issuer.supports_credit is False
        assert issuer.supports_debit is True
        assert issuer.supports_prepaid is True
        assert issuer.supports_virtual_cards is True
        assert issuer.supports_contactless is False
        assert issuer.supports_international_cards is False


class TestCardIssuerValidation:
    def test_rejects_empty_name(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="",
            code="EMPTYNAME",
            country_code="NG",
        )

        with pytest.raises(ValidationError) as exc_info:
            issuer.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_empty_code(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code="",
            country_code="NG",
        )

        with pytest.raises(ValidationError) as exc_info:
            issuer.full_clean()

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "country_code",
        ["", "N", "NGA", "123", "N1", "USA"],
    )
    def test_rejects_invalid_country_code(self, card_network, country_code):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code=f"INVALID{len(country_code)}",
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            issuer.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_normalizes_country_code_during_clean(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code="NORMALIZE",
            country_code="ng",
        )

        issuer.clean()

        assert issuer.country_code == "NG"

    def test_normalizes_code_during_clean(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code="example",
            country_code="NG",
        )

        issuer.clean()

        assert issuer.code == "EXAMPLE"

    def test_rejects_non_dictionary_metadata(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code="BADMETA",
            country_code="NG",
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            issuer.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_issuer_without_supported_card_product(
        self,
        card_network,
    ):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Bank",
            code="NOPRODUCT",
            country_code="NG",
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            issuer.clean()

        assert "supports_credit" in exc_info.value.message_dict

    def test_accepts_issuer_with_only_credit_support(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Credit Bank",
            code="CREDITONLY",
            country_code="NG",
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )

        issuer.full_clean()

    def test_accepts_issuer_with_only_debit_support(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Debit Bank",
            code="DEBITONLY",
            country_code="NG",
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )

        issuer.full_clean()

    def test_accepts_issuer_with_only_prepaid_support(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Prepaid Bank",
            code="PREPAIDONLY",
            country_code="NG",
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
        )

        issuer.full_clean()

    @pytest.mark.parametrize(
        "issuer_type",
        CardIssuer.IssuerType.values,
    )
    def test_accepts_valid_issuer_types(
        self,
        card_network,
        issuer_type,
    ):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Institution",
            code=f"TYPE{issuer_type[:10]}",
            country_code="NG",
            issuer_type=issuer_type,
        )

        issuer.full_clean()

    def test_rejects_invalid_issuer_type(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Example Institution",
            code="INVALIDTYPE",
            country_code="NG",
            issuer_type="INVALID",
        )

        with pytest.raises(ValidationError):
            issuer.full_clean()


class TestCardIssuerSlug:
    def test_slug_contains_country_network_name_and_code(self, card_network):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            name="Example Bank",
            code="EXAMPLE",
            country_code="NG",
        )

        assert issuer.slug == "ng-visa-example-bank-example"

    def test_slug_is_generated_when_blank(self, card_network):
        issuer = CardIssuer.objects.create(
            card_network=card_network,
            name="Generated Slug Bank",
            code="GENERATED",
            country_code="NG",
            slug="",
        )

        assert issuer.slug == "ng-visa-generated-slug-bank-generated"

    def test_slug_collision_gets_numeric_suffix(self, card_network):
        first = CardIssuerFactory.create(
            card_network=card_network,
            name="Example Bank",
            code="EXAMPLE1",
            country_code="NG",
        )

        second = CardIssuerFactory.create(
            card_network=card_network,
            name="Example Bank",
            code="EXAMPLE2",
            country_code="NG",
            slug=first.slug,
        )

        assert second.slug == f"{first.slug}-2"

    def test_existing_slug_is_preserved(self, card_network):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            slug="custom-issuer-slug",
        )

        assert issuer.slug == "custom-issuer-slug"


class TestCardIssuerAvailability:
    def test_active_verified_issuer_with_available_network_is_available(
        self,
        card_issuer,
    ):
        assert card_issuer.is_available is True

    def test_inactive_issuer_is_unavailable(self, card_network):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            is_active=False,
            is_verified=True,
        )

        assert issuer.is_available is False

    def test_unverified_issuer_is_unavailable(self, card_network):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            is_active=True,
            is_verified=False,
        )

        assert issuer.is_available is False

    def test_issuer_is_unavailable_when_network_is_inactive(
        self,
        card_network,
    ):
        card_network.is_active = False
        card_network.save()

        issuer = CardIssuerFactory.create(
            card_network=card_network,
            is_active=True,
            is_verified=True,
        )

        assert issuer.is_available is False

    def test_issuer_is_unavailable_when_network_is_unverified(
        self,
        card_network,
    ):
        card_network.is_verified = False
        card_network.save()

        issuer = CardIssuerFactory.create(
            card_network=card_network,
            is_active=True,
            is_verified=True,
        )

        assert issuer.is_available is False

    def test_issuer_is_unavailable_when_network_is_inactive_and_unverified(
        self,
        card_network,
    ):
        card_network.is_active = False
        card_network.is_verified = False
        card_network.save()

        issuer = CardIssuerFactory.create(
            card_network=card_network,
            is_active=True,
            is_verified=True,
        )

        assert issuer.is_available is False

    def test_availability_updates_when_network_changes(
        self,
        card_issuer,
        card_network,
    ):
        assert card_issuer.is_available is True

        card_network.is_active = False
        card_network.save()

        card_issuer.refresh_from_db()

        assert card_issuer.is_available is False


class TestCardIssuerCardProducts:
    def test_supports_card_products_when_credit_is_supported(
        self,
        card_network,
    ):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )

        assert issuer.supports_card_products is True

    def test_supports_card_products_when_debit_is_supported(
        self,
        card_network,
    ):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )

        assert issuer.supports_card_products is True

    def test_supports_card_products_when_prepaid_is_supported(
        self,
        card_network,
    ):
        issuer = CardIssuerFactory.create(
            card_network=card_network,
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
        )

        assert issuer.supports_card_products is True

    def test_supports_card_products_is_false_without_products(self):
        issuer = CardIssuer(
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=False,
        )

        assert issuer.supports_card_products is False


class TestCardIssuerPersistence:
    def test_update_persists_changes(self, card_issuer):
        card_issuer.name = "Updated Bank"
        card_issuer.display_name = "Updated Display"
        card_issuer.description = "Updated description"
        card_issuer.save()

        refreshed = CardIssuer.objects.get(pk=card_issuer.pk)

        assert refreshed.name == "Updated Bank"
        assert refreshed.display_name == "Updated Display"
        assert refreshed.description == "Updated description"

    def test_updated_at_changes_after_save(self, card_issuer):
        original_updated_at = card_issuer.updated_at

        card_issuer.name = "Timestamp Updated Bank"
        card_issuer.save()

        card_issuer.refresh_from_db()

        assert card_issuer.updated_at >= original_updated_at

    def test_delete_removes_issuer(self, card_issuer):
        issuer_id = card_issuer.pk

        card_issuer.delete()

        assert not CardIssuer.objects.filter(pk=issuer_id).exists()

    def test_network_protects_associated_issuers(
        self,
        card_network,
        card_issuer,
    ):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                card_network.delete()

        assert CardNetwork.objects.filter(pk=card_network.pk).exists()
        assert CardIssuer.objects.filter(pk=card_issuer.pk).exists()


class TestCardIssuerDatabaseConstraints:
    def test_network_country_code_combination_must_be_unique(
        self,
        card_network,
    ):
        CardIssuerFactory.create(
            card_network=card_network,
            country_code="NG",
            code="DUPLICATE",
        )

        duplicate = CardIssuer(
            card_network=card_network,
            name="Duplicate Issuer",
            code="DUPLICATE",
            country_code="NG",
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_same_code_can_be_used_for_different_countries(
        self,
        card_network,
    ):
        first = CardIssuerFactory.create(
            card_network=card_network,
            country_code="NG",
            code="SHARED",
        )

        second = CardIssuerFactory.create(
            card_network=card_network,
            country_code="GH",
            code="SHARED",
        )

        assert first.pk != second.pk

    def test_same_code_can_be_used_for_different_networks(
        self,
        card_network,
    ):
        other_network = CardNetwork.objects.create(
            name="Mastercard",
            display_name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            is_active=True,
            is_verified=True,
        )

        first = CardIssuerFactory.create(
            card_network=card_network,
            country_code="NG",
            code="SHARED",
        )

        second = CardIssuerFactory.create(
            card_network=other_network,
            country_code="NG",
            code="SHARED",
        )

        assert first.pk != second.pk

    def test_slug_must_be_unique(self, card_network):
        first = CardIssuerFactory.create(
            card_network=card_network,
            slug="unique-card-issuer",
        )

        duplicate = CardIssuer(
            card_network=card_network,
            name="Another Issuer",
            code="ANOTHER",
            country_code="NG",
            slug=first.slug,
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_ordering_uses_display_order_then_name(self, card_network):
        third = CardIssuerFactory.create(
            card_network=card_network,
            name="Zulu Bank",
            code="ZULU",
            display_order=2,
        )
        second = CardIssuerFactory.create(
            card_network=card_network,
            name="Beta Bank",
            code="BETA",
            display_order=1,
        )
        first = CardIssuerFactory.create(
            card_network=card_network,
            name="Alpha Bank",
            code="ALPHA",
            display_order=1,
        )

        results = list(CardIssuer.objects.all())

        assert results.index(first) < results.index(second)
        assert results.index(second) < results.index(third)


class TestCardIssuerRepresentation:
    def test_string_representation_uses_display_name_and_code(
        self,
        card_issuer,
    ):
        assert str(card_issuer) == (
            f"{card_issuer.display_name} ({card_issuer.code})"
        )

    def test_string_representation_falls_back_to_name(self, card_network):
        issuer = CardIssuer(
            card_network=card_network,
            name="Fallback Bank",
            display_name="",
            code="FALLBACK",
            country_code="NG",
        )

        assert str(issuer) == "Fallback Bank (FALLBACK)"


class TestCardIssuerFactoryTraits:
    def test_factory_can_create_inactive_issuer(self, card_network):
        issuer = CardIssuerFactory.inactive(card_network=card_network)

        assert issuer.is_active is False

    def test_factory_can_create_unverified_issuer(self, card_network):
        issuer = CardIssuerFactory.unverified(card_network=card_network)

        assert issuer.is_verified is False

    def test_factory_can_create_unavailable_issuer(self, card_network):
        issuer = CardIssuerFactory.unavailable(card_network=card_network)

        assert issuer.is_active is False
        assert issuer.is_verified is False

    def test_factory_can_create_credit_only_issuer(self, card_network):
        issuer = CardIssuerFactory.credit_only(card_network=card_network)

        assert issuer.supports_credit is True
        assert issuer.supports_debit is False
        assert issuer.supports_prepaid is False

    def test_factory_can_create_debit_only_issuer(self, card_network):
        issuer = CardIssuerFactory.debit_only(card_network=card_network)

        assert issuer.supports_credit is False
        assert issuer.supports_debit is True
        assert issuer.supports_prepaid is False

    def test_factory_can_create_prepaid_only_issuer(self, card_network):
        issuer = CardIssuerFactory.prepaid_only(card_network=card_network)

        assert issuer.supports_credit is False
        assert issuer.supports_debit is False
        assert issuer.supports_prepaid is True

    def test_factory_can_create_fintech_issuer(self, card_network):
        issuer = CardIssuerFactory.fintech(card_network=card_network)

        assert issuer.issuer_type == CardIssuer.IssuerType.FINTECH

    def test_factory_can_create_issuer_for_country(self, card_network):
        issuer = CardIssuerFactory.for_country(
            card_network=card_network,
            country_code="GH",
            country_name="Ghana",
        )

        assert issuer.country_code == "GH"
        assert issuer.country_name == "Ghana"

    def test_factory_can_use_specific_network(self, card_network):
        issuer = CardIssuerFactory.for_network(
            card_network=card_network,
        )

        assert issuer.card_network == card_network