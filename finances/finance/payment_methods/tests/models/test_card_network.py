import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.tests.factories.card_network_factory import (
    CardNetworkFactory,
)


pytestmark = pytest.mark.django_db


class TestCardNetworkCreation:
    def test_factory_creates_valid_card_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert isinstance(network, CardNetwork)
        assert network.pk is not None
        assert network.name
        assert network.display_name
        assert network.slug
        assert network.code == CardNetwork.NetworkCode.VISA
        assert network.is_active is True
        assert network.is_verified is True

    def test_primary_key_is_uuid(self):
        network = CardNetworkFactory.create()

        assert isinstance(network.pk, uuid.UUID)

    def test_default_values_are_applied(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert network.network_type == CardNetwork.NetworkType.INTERNATIONAL
        assert network.supports_credit is True
        assert network.supports_debit is True
        assert network.supports_prepaid is True
        assert network.supports_virtual_cards is True
        assert network.supports_contactless is True
        assert network.supports_international_transactions is True
        assert network.metadata == {}
        assert network.display_order >= 0
        assert network.is_active is True
        assert network.is_verified is True

    def test_factory_can_create_domestic_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            domestic=True,
        )

        assert network.network_type == CardNetwork.NetworkType.DOMESTIC
        assert network.country_code == "NG"
        assert network.country_name == "Nigeria"

    def test_factory_can_create_inactive_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            inactive=True,
        )

        assert network.is_active is False

    def test_factory_can_create_unverified_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            unverified=True,
        )

        assert network.is_verified is False


class TestCardNetworkNormalization:
    def test_save_normalizes_name_and_code(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="  Visa Payment Network  ",
            display_name="  Visa  ",
        )

        network.save()

        network.refresh_from_db()

        assert network.name == "Visa Payment Network"
        assert network.display_name == "Visa"
        assert network.code == "VISA"

    def test_save_normalizes_country_code(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code=" ng ",
            country_name=" Nigeria ",
        )

        network.save()

        network.refresh_from_db()

        assert network.country_code == "NG"
        assert network.country_name == "Nigeria"

    def test_blank_display_name_defaults_to_name(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
            display_name="",
        )

        network.save()

        assert network.display_name == "Visa Network"

    def test_save_generates_slug(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Payment Network",
            slug="",
        )

        assert network.slug == "visa-payment-network-visa"

    def test_save_generates_unique_slug_for_duplicate_base_slug(self):
        first = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
            slug="",
        )
        second = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            name="Visa Network",
            slug="",
        )

        assert first.slug == "visa-network-visa"
        assert second.slug == "visa-network-mastercard"

    def test_save_generates_slug_suffix_when_base_slug_is_taken(self):
        first = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Shared Network",
            slug="shared-network-visa",
        )
        second = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            name="Shared Network",
            slug="",
        )

        assert first.slug == "shared-network-visa"
        assert second.slug == "shared-network-mastercard"

    def test_save_does_not_change_existing_slug(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            slug="custom-visa-network",
        )

        network.name = "Updated Visa Network"
        network.save()

        network.refresh_from_db()

        assert network.slug == "custom-visa-network"


class TestCardNetworkValidation:
    def test_name_is_required(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="",
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_domestic_network_requires_country_code(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="",
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "country_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "country_code",
        ["N", "NGA", "12", "N1", "U@", "NGH"],
    )
    def test_invalid_domestic_country_code_is_rejected(self, country_code):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "country_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "country_code",
        ["N", "NGA", "12", "N1"],
    )
    def test_invalid_optional_country_code_is_rejected(self, country_code):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_valid_domestic_country_code_is_accepted(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        network.full_clean()

        assert network.country_code == "NG"

    def test_metadata_must_be_a_dictionary(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_metadata_dictionary_is_accepted(self):
        metadata = {
            "region": "global",
            "settlement_currencies": ["USD", "EUR"],
        }
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            metadata=metadata,
        )

        network.full_clean()

        assert network.metadata == metadata

    def test_at_least_one_card_product_must_be_supported(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "supports_credit" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "product_fields",
        [
            {
                "supports_credit": True,
                "supports_debit": False,
                "supports_prepaid": False,
            },
            {
                "supports_credit": False,
                "supports_debit": True,
                "supports_prepaid": False,
            },
            {
                "supports_credit": False,
                "supports_debit": False,
                "supports_prepaid": True,
            },
        ],
    )
    def test_any_single_supported_card_product_is_valid(self, product_fields):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            **product_fields,
        )

        network.full_clean()

    def test_invalid_network_type_is_rejected(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            network_type="INVALID",
        )

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "network_type" in exc_info.value.message_dict

    def test_invalid_network_code_is_rejected(self):
        network = CardNetworkFactory.build(code="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            network.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_duplicate_network_code_is_rejected(self):
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.VISA)

        duplicate = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_blank_name_is_rejected_on_save(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="",
        )

        with pytest.raises(ValidationError):
            network.save()


class TestCardNetworkPersistence:
    def test_network_is_persisted(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert CardNetwork.objects.filter(pk=network.pk).exists()

    def test_network_can_be_retrieved_from_database(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
        )

        retrieved = CardNetwork.objects.get(pk=network.pk)

        assert retrieved.name == "Visa Network"
        assert retrieved.code == CardNetwork.NetworkCode.VISA

    def test_updated_fields_are_persisted(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        network.name = "Updated Visa Network"
        network.description = "Updated network description."
        network.save()

        network.refresh_from_db()

        assert network.name == "Updated Visa Network"
        assert network.description == "Updated network description."

    def test_updated_at_changes_after_save(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )
        original_updated_at = network.updated_at

        network.name = "Updated Visa Network"
        network.save()

        network.refresh_from_db()

        assert network.updated_at >= original_updated_at

    def test_metadata_is_persisted(self):
        metadata = {
            "settlement_currencies": ["NGN", "USD"],
            "supports_tokenization": True,
        }
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            metadata=metadata,
        )

        network.refresh_from_db()

        assert network.metadata == metadata

    def test_network_code_must_be_unique(self):
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.VISA)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                CardNetwork.objects.create(
                    name="Duplicate Visa",
                    display_name="Duplicate Visa",
                    code=CardNetwork.NetworkCode.VISA,
                )

    def test_slug_must_be_unique(self):
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            slug="shared-network-slug",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                CardNetwork.objects.create(
                    name="Another Network",
                    display_name="Another Network",
                    code=CardNetwork.NetworkCode.MASTERCARD,
                    slug="shared-network-slug",
                )


class TestCardNetworkProperties:
    @pytest.mark.parametrize(
        ("is_active", "is_verified", "expected"),
        [
            (True, True, True),
            (True, False, False),
            (False, True, False),
            (False, False, False),
        ],
    )
    def test_is_available(self, is_active, is_verified, expected):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            is_active=is_active,
            is_verified=is_verified,
        )

        assert network.is_available is expected

    @pytest.mark.parametrize(
        ("supports_credit", "supports_debit", "supports_prepaid", "expected"),
        [
            (True, False, False, True),
            (False, True, False, True),
            (False, False, True, True),
            (True, True, True, True),
            (False, False, False, False),
        ],
    )
    def test_supports_card_products(
        self,
        supports_credit,
        supports_debit,
        supports_prepaid,
        expected,
    ):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=supports_credit,
            supports_debit=supports_debit,
            supports_prepaid=supports_prepaid,
        )

        assert network.supports_card_products is expected

    def test_string_representation_uses_display_name_and_code(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
            display_name="Visa",
        )

        assert str(network) == "Visa (VISA)"

    def test_string_representation_falls_back_to_name(self):
        network = CardNetworkFactory.build(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
            display_name="",
        )

        assert str(network) == "Visa Network (VISA)"


class TestCardNetworkModelMetadata:
    def test_model_uses_expected_database_table(self):
        assert CardNetwork._meta.db_table == (
            "finance_payment_method_card_networks"
        )

    def test_model_verbose_names(self):
        assert CardNetwork._meta.verbose_name == "Card Network"
        assert CardNetwork._meta.verbose_name_plural == "Card Networks"

    def test_model_default_ordering(self):
        assert CardNetwork._meta.ordering == ("display_order", "name", "id")

    def test_model_has_expected_network_type_choices(self):
        assert set(CardNetwork.NetworkType.values) == {
            "INTERNATIONAL",
            "REGIONAL",
            "DOMESTIC",
            "OTHER",
        }

    def test_model_has_expected_network_code_choices(self):
        assert set(CardNetwork.NetworkCode.values) == {
            "VISA",
            "MASTERCARD",
            "AMEX",
            "DISCOVER",
            "UNIONPAY",
            "JCB",
            "DINERS_CLUB",
            "VERVE",
            "RUPAY",
            "MIR",
            "OTHER",
        }

    def test_model_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in CardNetwork._meta.constraints
        }

        assert constraint_names == {
            "fpmcn_valid_network_type",
            "fpmcn_display_order_nonnegative",
            "fpmcn_valid_country_code",
            "fpmcn_supports_card_product",
        }

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name
            for index in CardNetwork._meta.indexes
        }

        assert index_names == {
            "fpmcn_type_active_idx",
            "fpmcn_active_verified_order_idx",
            "fpmcn_country_active_idx",
        }

    def test_created_at_is_set_when_network_is_created(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert network.created_at is not None

    def test_network_id_is_not_editable(self):
        field = CardNetwork._meta.get_field("id")

        assert field.primary_key is True
        assert field.editable is False