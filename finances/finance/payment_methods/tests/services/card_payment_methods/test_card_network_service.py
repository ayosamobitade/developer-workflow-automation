import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.services.card_payment_methods.card_network_service import (
    CARD_NETWORK_UPDATE_FIELDS,
    activate_card_network,
    card_network_already_exists,
    change_card_network_status,
    count_card_networks_by_country,
    count_card_networks_by_type,
    count_card_networks_matching,
    create_card_network,
    deactivate_card_network,
    delete_card_network,
    get_card_network,
    get_card_network_by_code_value,
    get_card_network_by_code_value_or_raise,
    get_card_network_by_slug_value,
    get_card_network_by_slug_value_or_raise,
    get_card_network_list_queryset,
    get_card_network_or_raise,
    get_or_create_card_network,
    get_supported_card_network_codes,
    get_supported_card_network_types,
    list_active_card_networks,
    list_available_card_networks,
    list_card_networks,
    list_card_networks_by_country,
    list_card_networks_by_type,
    list_card_networks_for_selection,
    list_card_networks_supporting_card_products,
    list_card_networks_supporting_contactless,
    list_card_networks_supporting_credit_cards,
    list_card_networks_supporting_debit_cards,
    list_card_networks_supporting_international_transactions,
    list_card_networks_supporting_prepaid_cards,
    list_card_networks_supporting_product,
    list_card_networks_supporting_virtual_cards,
    list_domestic_card_networks,
    list_inactive_card_networks,
    list_international_card_networks,
    list_regional_card_networks,
    list_unavailable_card_networks,
    list_unverified_card_networks,
    list_verified_card_networks,
    unverify_card_network,
    update_card_network,
    verify_card_network,
)
from core.finance.payment_methods.tests.factories.card_network_factory import (
    CardNetworkFactory,
)


pytestmark = pytest.mark.django_db


def make_network(**overrides):
    """Create a network with predictable, valid defaults."""
    defaults = {
        "name": "Visa",
        "code": CardNetwork.NetworkCode.VISA,
        "network_type": CardNetwork.NetworkType.INTERNATIONAL,
        "is_active": True,
        "is_verified": True,
    }
    defaults.update(overrides)
    return CardNetworkFactory.create(**defaults)


class TestCreateCardNetwork:
    def test_creates_network_with_supplied_fields(self):
        network = create_card_network(
            name="  Visa  ",
            code="visa",
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            is_verified=True,
            description="  Global card payment network.  ",
        )

        assert network.pk is not None
        assert network.name == "Visa"
        assert network.display_name == "Visa"
        assert network.code == "VISA"
        assert network.description == "Global card payment network."
        assert network.slug == "visa-visa"
        assert CardNetwork.objects.filter(pk=network.pk).exists()

    def test_creates_network_with_optional_country_information(self):
        network = create_card_network(
            name="Verve",
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code=" ng ",
            country_name=" Nigeria ",
            is_verified=True,
        )

        assert network.country_code == "NG"
        assert network.country_name == "Nigeria"

    def test_rejects_invalid_network_data(self):
        with pytest.raises(ValidationError):
            create_card_network(
                name="",
                code=CardNetwork.NetworkCode.VISA,
            )

        assert not CardNetwork.objects.filter(
            code=CardNetwork.NetworkCode.VISA
        ).exists()

    def test_rejects_domestic_network_without_country_code(self):
        with pytest.raises(ValidationError):
            create_card_network(
                name="Verve",
                code=CardNetwork.NetworkCode.VERVE,
                network_type=CardNetwork.NetworkType.DOMESTIC,
            )

    def test_rejects_metadata_that_is_not_a_dictionary(self):
        with pytest.raises(ValidationError):
            create_card_network(
                name="Visa",
                code=CardNetwork.NetworkCode.VISA,
                metadata=["invalid"],
            )

    def test_rejects_network_without_supported_card_product(self):
        with pytest.raises(ValidationError):
            create_card_network(
                name="Visa",
                code=CardNetwork.NetworkCode.VISA,
                supports_credit=False,
                supports_debit=False,
                supports_prepaid=False,
            )

    def test_rejects_duplicate_network_code(self):
        make_network(code=CardNetwork.NetworkCode.VISA)

        with pytest.raises(ValidationError):
            create_card_network(
                name="Another Visa",
                code=CardNetwork.NetworkCode.VISA,
            )


class TestGetOrCreateCardNetwork:
    def test_creates_network_when_code_does_not_exist(self):
        network, created = get_or_create_card_network(
            " visa ",
            defaults={
                "name": "Visa",
                "is_verified": True,
            },
        )

        assert created is True
        assert network.code == CardNetwork.NetworkCode.VISA
        assert network.name == "Visa"

    def test_returns_existing_network_without_overwriting_it(self):
        existing = make_network(
            name="Existing Visa",
            code=CardNetwork.NetworkCode.VISA,
        )

        network, created = get_or_create_card_network(
            "visa",
            defaults={"name": "Replacement Visa"},
        )

        assert created is False
        assert network.pk == existing.pk
        assert network.name == "Existing Visa"

    def test_normalizes_lookup_code(self):
        network, created = get_or_create_card_network(
            "  mastercard ",
            defaults={"name": "Mastercard"},
        )

        assert created is True
        assert network.code == CardNetwork.NetworkCode.MASTERCARD

    def test_rejects_empty_code(self):
        with pytest.raises(ValidationError):
            get_or_create_card_network(" ")

    @pytest.mark.parametrize("code", [None, "", "   "])
    def test_rejects_missing_code(self, code):
        with pytest.raises(ValidationError):
            get_or_create_card_network(code)

    def test_rejects_non_dictionary_defaults(self):
        with pytest.raises(ValidationError):
            get_or_create_card_network(
                "VISA",
                defaults=["invalid"],
            )

    def test_rejects_defaults_with_a_different_code(self):
        with pytest.raises(ValidationError):
            get_or_create_card_network(
                "VISA",
                defaults={
                    "code": "MASTERCARD",
                    "name": "Mastercard",
                },
            )

    def test_allows_defaults_with_matching_normalized_code(self):
        network, created = get_or_create_card_network(
            "VISA",
            defaults={
                "code": " visa ",
                "name": "Visa",
            },
        )

        assert created is True
        assert network.code == CardNetwork.NetworkCode.VISA

    def test_propagates_integrity_error_when_race_has_no_existing_record(
        self,
        monkeypatch,
    ):
        def raise_integrity_error(*args, **kwargs):
            raise IntegrityError("database integrity failure")

        monkeypatch.setattr(
            CardNetwork.objects,
            "get_or_create",
            raise_integrity_error,
        )

        with pytest.raises(IntegrityError):
            get_or_create_card_network("VISA")


class TestUpdateCardNetwork:
    def test_updates_multiple_allowed_fields(self):
        network = make_network()

        updated = update_card_network(
            network.pk,
            {
                "name": "Updated Visa",
                "display_name": "Visa Cards",
                "description": "Updated description",
                "is_verified": False,
                "display_order": 5,
            },
        )

        network.refresh_from_db()

        assert updated.pk == network.pk
        assert network.name == "Updated Visa"
        assert network.display_name == "Visa Cards"
        assert network.description == "Updated description"
        assert network.is_verified is False
        assert network.display_order == 5

    def test_normalizes_values_through_model_save(self):
        network = make_network()

        updated = update_card_network(
            network.pk,
            {
                "name": "  Updated Visa  ",
                "country_code": " ng ",
            },
        )

        assert updated.name == "Updated Visa"
        assert updated.country_code == "NG"

    def test_returns_none_for_missing_network(self):
        assert update_card_network(
            "00000000-0000-0000-0000-000000000000",
            {"name": "Updated"},
        ) is None

    def test_rejects_non_dictionary_updates(self):
        network = make_network()

        with pytest.raises(ValidationError):
            update_card_network(network.pk, ["name", "Updated"])

    def test_rejects_empty_updates(self):
        network = make_network()

        with pytest.raises(ValidationError):
            update_card_network(network.pk, {})

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "pk",
            "slug",
            "created_at",
            "updated_at",
            "unknown_field",
        ],
    )
    def test_rejects_fields_outside_update_allowlist(self, field):
        network = make_network()

        with pytest.raises(ValidationError):
            update_card_network(
                network.pk,
                {field: "invalid"},
            )

    def test_rejects_invalid_updated_model_data(self):
        network = make_network()

        with pytest.raises(ValidationError):
            update_card_network(
                network.pk,
                {
                    "supports_credit": False,
                    "supports_debit": False,
                    "supports_prepaid": False,
                },
            )

        network.refresh_from_db()
        assert network.supports_credit is True
        assert network.supports_debit is True
        assert network.supports_prepaid is True

    def test_update_allowlist_contains_mutable_model_fields(self):
        assert "name" in CARD_NETWORK_UPDATE_FIELDS
        assert "code" in CARD_NETWORK_UPDATE_FIELDS
        assert "is_active" in CARD_NETWORK_UPDATE_FIELDS
        assert "is_verified" in CARD_NETWORK_UPDATE_FIELDS
        assert "slug" not in CARD_NETWORK_UPDATE_FIELDS
        assert "id" not in CARD_NETWORK_UPDATE_FIELDS
        assert "created_at" not in CARD_NETWORK_UPDATE_FIELDS


class TestCardNetworkStatusServices:
    def test_change_status_updates_both_values(self):
        network = make_network(
            is_active=False,
            is_verified=False,
        )

        updated = change_card_network_status(
            network.pk,
            is_active=True,
            is_verified=True,
        )

        assert updated.is_active is True
        assert updated.is_verified is True

    def test_change_status_updates_only_active_value(self):
        network = make_network(
            is_active=False,
            is_verified=False,
        )

        updated = change_card_network_status(
            network.pk,
            is_active=True,
        )

        assert updated.is_active is True
        assert updated.is_verified is False

    def test_change_status_updates_only_verified_value(self):
        network = make_network(
            is_active=True,
            is_verified=False,
        )

        updated = change_card_network_status(
            network.pk,
            is_verified=True,
        )

        assert updated.is_active is True
        assert updated.is_verified is True

    def test_change_status_requires_at_least_one_value(self):
        network = make_network()

        with pytest.raises(ValidationError):
            change_card_network_status(network.pk)

    def test_change_status_returns_none_for_missing_network(self):
        assert change_card_network_status(
            "00000000-0000-0000-0000-000000000000",
            is_active=True,
        ) is None

    def test_activate_network(self):
        network = make_network(
            is_active=False,
            is_verified=True,
        )

        updated = activate_card_network(network.pk)

        assert updated.is_active is True
        assert updated.is_verified is True

    def test_deactivate_network(self):
        network = make_network(
            is_active=True,
            is_verified=True,
        )

        updated = deactivate_card_network(network.pk)

        assert updated.is_active is False
        assert updated.is_verified is True

    def test_verify_network(self):
        network = make_network(
            is_active=True,
            is_verified=False,
        )

        updated = verify_card_network(network.pk)

        assert updated.is_active is True
        assert updated.is_verified is True

    def test_unverify_network(self):
        network = make_network(
            is_active=True,
            is_verified=True,
        )

        updated = unverify_card_network(network.pk)

        assert updated.is_active is True
        assert updated.is_verified is False

    def test_status_services_return_none_for_missing_network(self):
        missing_id = "00000000-0000-0000-0000-000000000000"

        assert activate_card_network(missing_id) is None
        assert deactivate_card_network(missing_id) is None
        assert verify_card_network(missing_id) is None
        assert unverify_card_network(missing_id) is None


class TestDeleteCardNetwork:
    def test_deletes_existing_network(self):
        network = make_network()

        result = delete_card_network(network.pk)

        assert result[0] == 1
        assert not CardNetwork.objects.filter(pk=network.pk).exists()

    def test_returns_none_for_missing_network(self):
        assert delete_card_network(
            "00000000-0000-0000-0000-000000000000"
        ) is None


class TestCardNetworkRetrievalServices:
    def test_get_card_network_returns_existing_record(self):
        network = make_network()

        assert get_card_network(network.pk) == network

    def test_get_card_network_returns_none_when_missing(self):
        assert get_card_network(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_get_card_network_or_raise_returns_existing_record(self):
        network = make_network()

        assert get_card_network_or_raise(network.pk) == network

    def test_get_card_network_or_raise_raises_when_missing(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_by_slug_returns_existing_record(self):
        network = make_network()

        assert get_card_network_by_slug_value(network.slug) == network

    def test_get_by_slug_returns_none_when_missing(self):
        assert get_card_network_by_slug_value("missing-network") is None

    def test_get_by_slug_or_raise_raises_when_missing(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_by_slug_value_or_raise("missing-network")

    def test_get_by_slug_or_raise_returns_existing_record(self):
        network = make_network()

        assert (
            get_card_network_by_slug_value_or_raise(network.slug)
            == network
        )

    def test_get_by_code_returns_existing_record_case_insensitively(self):
        network = make_network()

        assert get_card_network_by_code_value("visa") == network

    def test_get_by_code_returns_none_when_missing(self):
        assert get_card_network_by_code_value("UNKNOWN") is None

    def test_get_by_code_or_raise_returns_existing_record(self):
        network = make_network()

        assert get_card_network_by_code_value_or_raise("visa") == network

    def test_get_by_code_or_raise_raises_when_missing(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_by_code_value_or_raise("UNKNOWN")


class TestCardNetworkListingServices:
    def test_list_card_networks_applies_selector_filters(self):
        active = make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
        )

        results = list_card_networks(is_active=True)

        assert list(results) == [active]

    def test_list_card_networks_supports_search(self):
        visa = make_network(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa",
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
        )

        assert list(list_card_networks(search="Visa")) == [visa]

    def test_get_card_network_list_queryset_returns_queryset(self):
        network = make_network()

        queryset = get_card_network_list_queryset(
            code=network.code,
        )

        assert queryset.model is CardNetwork
        assert list(queryset) == [network]

    def test_list_active_and_inactive_networks(self):
        active = make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
        )
        inactive = make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
        )

        assert active in list_active_card_networks()
        assert inactive in list_inactive_card_networks()
        assert inactive not in list_active_card_networks()
        assert active not in list_inactive_card_networks()

    def test_list_verified_and_unverified_networks(self):
        verified = make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_verified=True,
        )
        unverified = make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_verified=False,
        )

        assert verified in list_verified_card_networks()
        assert unverified in list_unverified_card_networks()
        assert unverified not in list_verified_card_networks()
        assert verified not in list_unverified_card_networks()

    def test_list_available_and_unavailable_networks(self):
        available = make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        inactive = make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
            is_verified=True,
        )
        unverified = make_network(
            name="American Express",
            code=CardNetwork.NetworkCode.AMEX,
            is_active=True,
            is_verified=False,
        )

        assert list(list_available_card_networks()) == [available]
        unavailable = list(list_unavailable_card_networks())
        assert inactive in unavailable
        assert unverified in unavailable
        assert available not in unavailable

    def test_list_by_type(self):
        domestic = make_network(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        international = make_network(
            name="Visa",
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )

        assert list(
            list_card_networks_by_type(
                CardNetwork.NetworkType.DOMESTIC
            )
        ) == [domestic]
        assert international in list_card_networks_by_type(
            CardNetwork.NetworkType.INTERNATIONAL
        )

    def test_list_by_country_is_case_insensitive(self):
        network = make_network(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        assert list(list_card_networks_by_country("ng")) == [network]

    def test_list_by_type_returns_empty_for_missing_type(self):
        assert list(list_card_networks_by_type("")) == []

    def test_list_by_country_returns_empty_for_missing_country(self):
        assert list(list_card_networks_by_country("")) == []

    def test_list_domestic_international_and_regional_networks(self):
        domestic = make_network(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        international = make_network(
            name="Visa",
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        regional = make_network(
            name="UnionPay",
            code=CardNetwork.NetworkCode.UNIONPAY,
            network_type=CardNetwork.NetworkType.REGIONAL,
        )

        assert domestic in list_domestic_card_networks()
        assert international in list_international_card_networks()
        assert regional in list_regional_card_networks()


class TestCardNetworkCapabilityServices:
    def test_list_supporting_credit_cards(self):
        credit = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_credit=False,
        )

        assert list(list_card_networks_supporting_credit_cards()) == [
            credit
        ]

    def test_list_supporting_debit_cards(self):
        debit = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_debit=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_debit=False,
        )

        assert list(list_card_networks_supporting_debit_cards()) == [
            debit
        ]

    def test_list_supporting_prepaid_cards(self):
        prepaid = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_prepaid=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_prepaid=False,
        )

        assert list(list_card_networks_supporting_prepaid_cards()) == [
            prepaid
        ]

    def test_list_supporting_product_by_product_type(self):
        credit = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )
        debit = make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )

        assert list(
            list_card_networks_supporting_product("credit")
        ) == [credit]
        assert list(
            list_card_networks_supporting_product("DEBIT")
        ) == [debit]
        assert list(
            list_card_networks_supporting_product("unsupported")
        ) == []

    def test_list_supporting_virtual_cards(self):
        supported = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_virtual_cards=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_virtual_cards=False,
        )

        assert list(
            list_card_networks_supporting_virtual_cards()
        ) == [supported]

    def test_list_supporting_contactless(self):
        supported = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_contactless=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_contactless=False,
        )

        assert list(
            list_card_networks_supporting_contactless()
        ) == [supported]

    def test_list_supporting_international_transactions(self):
        supported = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_international_transactions=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_international_transactions=False,
        )

        assert list(
            list_card_networks_supporting_international_transactions()
        ) == [supported]

    def test_list_supporting_any_card_product(self):
        credit = make_network(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )
        debit = make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )
        prepaid = make_network(
            name="American Express",
            code=CardNetwork.NetworkCode.AMEX,
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
        )

        results = list(list_card_networks_supporting_card_products())

        assert credit in results
        assert debit in results
        assert prepaid in results


class TestCardNetworkSelectionServices:
    def test_selection_returns_only_active_verified_networks(self):
        available = make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
            is_verified=True,
        )
        make_network(
            name="American Express",
            code=CardNetwork.NetworkCode.AMEX,
            is_active=True,
            is_verified=False,
        )

        assert list(list_card_networks_for_selection()) == [available]

    def test_selection_filters_by_country_and_global_network_types(self):
        domestic = make_network(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        global_network = make_network(
            name="Visa",
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        regional = make_network(
            name="UnionPay",
            code=CardNetwork.NetworkCode.UNIONPAY,
            network_type=CardNetwork.NetworkType.REGIONAL,
            country_code="CN",
        )
        unrelated_domestic = make_network(
            name="Other Domestic Network",
            code=CardNetwork.NetworkCode.OTHER,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="GH",
        )

        results = list(
            list_card_networks_for_selection(country_code="NG")
        )

        assert domestic in results
        assert global_network in results
        assert regional in results
        assert unrelated_domestic not in results


class TestCardNetworkCountsAndExistence:
    def test_count_card_networks_matching_filters(self):
        make_network(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
        )
        make_network(
            name="American Express",
            code=CardNetwork.NetworkCode.AMEX,
            is_active=False,
        )

        assert count_card_networks_matching(is_active=True) == 2
        assert count_card_networks_matching(is_active=False) == 1

    def test_card_network_already_exists_returns_true_for_match(self):
        network = make_network()

        assert card_network_already_exists(code=network.code) is True

    def test_card_network_already_exists_returns_false_without_match(self):
        assert card_network_already_exists(
            code=CardNetwork.NetworkCode.VISA
        ) is False

    def test_count_card_networks_by_type(self):
        make_network(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        make_network(
            name="Mastercard",
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        make_network(
            name="Verve",
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        assert count_card_networks_by_type(
            CardNetwork.NetworkType.INTERNATIONAL
        ) == 2
        assert count_card_networks_by_type(
            CardNetwork.NetworkType.DOMESTIC
        ) == 1
        assert count_card_networks_by_type("") == 0

    def test_count_card_networks_by_country(self):
        make_network(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        make_network(
            name="Other Nigerian Network",
            code=CardNetwork.NetworkCode.OTHER,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        make_network(
            name="Other Ghanaian Network",
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="GH",
        )

        assert count_card_networks_by_country("ng") == 2
        assert count_card_networks_by_country("GH") == 1
        assert count_card_networks_by_country("") == 0


class TestSupportedCardNetworkChoices:
    def test_supported_network_types_match_model_choices(self):
        assert get_supported_card_network_types() == (
            CardNetwork.NetworkType.choices
        )

    def test_supported_network_codes_match_model_choices(self):
        assert get_supported_card_network_codes() == (
            CardNetwork.NetworkCode.choices
        )