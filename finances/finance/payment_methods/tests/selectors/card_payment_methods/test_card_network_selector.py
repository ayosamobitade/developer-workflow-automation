import pytest
from django.core.exceptions import FieldError

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_network_selector import (
    CARD_NETWORK_ORDERING_FIELDS,
    _get_ordering,
    card_network_exists,
    count_card_networks,
    get_active_card_networks,
    get_available_card_networks,
    get_card_network_by_code,
    get_card_network_by_code_or_raise,
    get_card_network_by_id,
    get_card_network_by_id_or_raise,
    get_card_network_by_slug,
    get_card_network_by_slug_or_raise,
    get_card_network_count_by_country,
    get_card_network_count_by_type,
    get_card_network_queryset,
    get_card_network_queryset_for_selection,
    get_card_networks,
    get_card_networks_by_country,
    get_card_networks_by_type,
    get_card_networks_supporting_card_products,
    get_card_networks_supporting_contactless,
    get_card_networks_supporting_credit_cards,
    get_card_networks_supporting_debit_cards,
    get_card_networks_supporting_international_transactions,
    get_card_networks_supporting_prepaid_cards,
    get_card_networks_supporting_product,
    get_card_networks_supporting_virtual_cards,
    get_domestic_card_networks,
    get_inactive_card_networks,
    get_international_card_networks,
    get_regional_card_networks,
    get_supported_card_network_codes,
    get_supported_card_network_types,
    get_unavailable_card_networks,
    get_unverified_card_networks,
    get_verified_card_networks,
)
from core.finance.payment_methods.tests.factories.card_network_factory import (
    CardNetworkFactory,
)


pytestmark = pytest.mark.django_db


class TestCardNetworkOrdering:
    def test_default_ordering_is_model_display_order_name_and_id(self):
        assert _get_ordering() == ("display_order", "name", "id")

    def test_empty_ordering_uses_default(self):
        assert _get_ordering([]) == ("display_order", "name", "id")

    def test_string_ordering_is_normalized_to_tuple(self):
        assert _get_ordering("name") == ("name",)

    def test_valid_ordering_fields_are_preserved(self):
        ordering = ("-created_at", "name", "-display_order")

        assert _get_ordering(ordering) == ordering

    def test_invalid_ordering_fields_are_ignored(self):
        assert _get_ordering(("invalid", "name", "unknown")) == ("name",)

    def test_all_invalid_ordering_uses_default(self):
        assert _get_ordering(("invalid", "-unknown")) == (
            "display_order",
            "name",
            "id",
        )

    def test_supported_ordering_fields_are_explicit(self):
        assert CARD_NETWORK_ORDERING_FIELDS == {
            "name",
            "-name",
            "display_name",
            "-display_name",
            "code",
            "-code",
            "network_type",
            "-network_type",
            "country_code",
            "-country_code",
            "display_order",
            "-display_order",
            "created_at",
            "-created_at",
            "updated_at",
            "-updated_at",
        }

    def test_queryset_uses_requested_ordering(self):
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Zulu Network",
            display_order=2,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            name="Alpha Network",
            display_order=1,
        )

        networks = list(get_card_network_queryset(ordering="name"))

        assert [network.name for network in networks] == [
            "Alpha Network",
            "Zulu Network",
        ]

    def test_queryset_ignores_invalid_ordering_fields(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        queryset = get_card_network_queryset(
            ordering=("not_a_field",)
        )

        assert list(queryset) == [network]


class TestCardNetworkQueryset:
    def test_returns_queryset(self):
        queryset = get_card_network_queryset()

        assert hasattr(queryset, "filter")
        assert queryset.model is CardNetwork

    def test_returns_all_networks_by_default(self):
        first = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )
        second = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD
        )

        assert set(get_card_network_queryset()) == {first, second}

    def test_applies_arbitrary_filters(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            country_code="US",
        )

        results = get_card_network_queryset(
            filters={"country_code": "NG"}
        )

        assert list(results) == [matching]

    def test_filters_by_network_type(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )

        assert list(
            get_card_network_queryset(
                network_type=CardNetwork.NetworkType.DOMESTIC
            )
        ) == [matching]

    def test_filters_country_code_case_insensitively(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        assert list(
            get_card_network_queryset(country_code="ng")
        ) == [matching]

    @pytest.mark.parametrize(
        ("field_name", "filter_value", "matching_value"),
        [
            ("is_active", True, True),
            ("is_verified", True, True),
            ("supports_credit", True, True),
            ("supports_debit", True, True),
            ("supports_prepaid", True, True),
            ("supports_virtual_cards", True, True),
            ("supports_contactless", True, True),
            ("supports_international_transactions", True, True),
        ],
    )
    def test_applies_boolean_filters(
        self,
        field_name,
        filter_value,
        matching_value,
    ):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            **{field_name: matching_value},
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            **{field_name: not matching_value},
        )

        assert list(
            get_card_network_queryset(**{field_name: filter_value})
        ) == [matching]

    def test_is_available_true_requires_active_and_verified(self):
        available = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
            is_verified=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=False,
            is_verified=True,
        )

        assert list(
            get_card_network_queryset(is_available=True)
        ) == [available]

    def test_is_available_false_matches_inactive_or_unverified(self):
        inactive = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=False,
            is_verified=True,
        )
        unverified = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
            is_verified=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=True,
            is_verified=True,
        )

        assert set(
            get_card_network_queryset(is_available=False)
        ) == {inactive, unverified}

    def test_combines_availability_with_explicit_boolean_filters(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
            is_verified=True,
        )

        assert list(
            get_card_network_queryset(
                is_available=True,
                is_active=True,
            )
        ) == [matching]

    def test_search_matches_name(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Example Payment Network",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            name="Another Network",
        )

        assert list(
            get_card_network_queryset(search="example payment")
        ) == [matching]

    def test_search_matches_display_name(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            display_name="Customer Visa",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            display_name="Other Scheme",
        )

        assert list(
            get_card_network_queryset(search="customer visa")
        ) == [matching]

    def test_search_matches_code(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD
        )

        assert list(
            get_card_network_queryset(search="VISA")
        ) == [matching]

    def test_search_matches_slug(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            slug="special-visa-network",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD
        )

        assert list(
            get_card_network_queryset(search="special-visa")
        ) == [matching]

    def test_search_matches_description(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            description="Supports secure international settlements.",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            description="Domestic payment processing.",
        )

        assert list(
            get_card_network_queryset(search="international settlements")
        ) == [matching]

    def test_search_matches_country_code_and_country_name(self):
        matching_code = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            country_name="Nigeria",
        )
        matching_name = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="GH",
            country_name="Ghana",
        )

        assert set(
            get_card_network_queryset(search="NG")
        ) == {matching_code}
        assert list(
            get_card_network_queryset(search="Ghana")
        ) == [matching_name]

    def test_search_with_whitespace_is_trimmed(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Payment Network",
        )

        assert list(
            get_card_network_queryset(search="  Visa Payment  ")
        ) == [matching]

    def test_blank_search_does_not_filter_results(self):
        first = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )
        second = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD
        )

        assert set(
            get_card_network_queryset(search="   ")
        ) == {first, second}

    def test_combines_search_and_field_filters(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            name="Visa Network",
            is_active=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            name="Visa Alternative",
            is_active=False,
        )

        assert list(
            get_card_network_queryset(
                search="Visa",
                is_active=True,
            )
        ) == [matching]

    def test_get_card_networks_delegates_to_queryset(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert list(get_card_networks(is_active=True)) == [network]


class TestCardNetworkSingleObjectSelectors:
    def test_get_by_id_returns_matching_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert get_card_network_by_id(network.pk) == network

    def test_get_by_id_returns_none_for_missing_network(self):
        assert get_card_network_by_id(None) is None

    def test_get_by_id_returns_none_for_unknown_uuid(self):
        assert get_card_network_by_id(
            "00000000-0000-0000-0000-000000000001"
        ) is None

    def test_get_by_id_or_raise_returns_matching_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert get_card_network_by_id_or_raise(network.pk) == network

    def test_get_by_id_or_raise_raises_for_missing_network(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_get_by_slug_returns_matching_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            slug="visa-network",
        )

        assert get_card_network_by_slug("visa-network") == network

    def test_get_by_slug_returns_none_for_blank_slug(self):
        assert get_card_network_by_slug("") is None

    def test_get_by_slug_returns_none_for_unknown_slug(self):
        assert get_card_network_by_slug("missing-network") is None

    def test_get_by_slug_or_raise_returns_matching_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            slug="visa-network",
        )

        assert get_card_network_by_slug_or_raise("visa-network") == network

    def test_get_by_slug_or_raise_raises_for_unknown_slug(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_by_slug_or_raise("missing-network")

    def test_get_by_code_is_case_insensitive(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert get_card_network_by_code("visa") == network

    def test_get_by_code_returns_none_for_blank_code(self):
        assert get_card_network_by_code("") is None

    def test_get_by_code_returns_none_for_unknown_code(self):
        assert get_card_network_by_code("UNKNOWN") is None

    def test_get_by_code_or_raise_returns_matching_network(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA
        )

        assert get_card_network_by_code_or_raise("visa") == network

    def test_get_by_code_or_raise_raises_for_unknown_code(self):
        with pytest.raises(CardNetwork.DoesNotExist):
            get_card_network_by_code_or_raise("UNKNOWN")


class TestCardNetworkStatusSelectors:
    def test_get_active_networks(self):
        active = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
        )

        assert list(get_active_card_networks()) == [active]

    def test_get_inactive_networks(self):
        inactive = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
        )

        assert list(get_inactive_card_networks()) == [inactive]

    def test_get_verified_networks(self):
        verified = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_verified=False,
        )

        assert list(get_verified_card_networks()) == [verified]

    def test_get_unverified_networks(self):
        unverified = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_verified=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_verified=True,
        )

        assert list(get_unverified_card_networks()) == [unverified]

    def test_get_available_networks_requires_active_and_verified(self):
        available = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
            is_verified=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=False,
            is_verified=True,
        )

        assert list(get_available_card_networks()) == [available]

    def test_get_unavailable_networks_includes_inactive_or_unverified(self):
        inactive = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=False,
            is_verified=True,
        )
        unverified = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
            is_verified=False,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=True,
            is_verified=True,
        )

        assert set(get_unavailable_card_networks()) == {
            inactive,
            unverified,
        }


class TestCardNetworkTypeAndCountrySelectors:
    def test_get_networks_by_type(self):
        domestic = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )

        assert list(
            get_card_networks_by_type(CardNetwork.NetworkType.DOMESTIC)
        ) == [domestic]

    def test_get_networks_by_empty_type_returns_empty_queryset(self):
        assert not get_card_networks_by_type("").exists()
        assert not get_card_networks_by_type(None).exists()

    def test_get_networks_by_country_is_case_insensitive(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="GH",
        )

        assert list(get_card_networks_by_country("ng")) == [network]

    def test_get_networks_by_empty_country_returns_empty_queryset(self):
        assert not get_card_networks_by_country("").exists()
        assert not get_card_networks_by_country(None).exists()

    def test_get_domestic_networks(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )

        assert list(get_domestic_card_networks()) == [network]

    def test_get_international_networks(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        assert list(get_international_card_networks()) == [network]

    def test_get_regional_networks(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.UNIONPAY,
            network_type=CardNetwork.NetworkType.REGIONAL,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )

        assert list(get_regional_card_networks()) == [network]


class TestCardNetworkProductCapabilitySelectors:
    @pytest.mark.parametrize(
        ("product_type", "network_code", "expected_field"),
        [
            ("credit", CardNetwork.NetworkCode.VISA, "supports_credit"),
            ("debit", CardNetwork.NetworkCode.MASTERCARD, "supports_debit"),
            ("prepaid", CardNetwork.NetworkCode.AMEX, "supports_prepaid"),
        ],
    )
    def test_get_networks_supporting_product(
        self,
        product_type,
        network_code,
        expected_field,
    ):
        matching = CardNetworkFactory.create(
            code=network_code,
            **{expected_field: True},
        )

        assert list(
            get_card_networks_supporting_product(product_type)
        ) == [matching]

    def test_product_selector_is_case_insensitive(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=True,
        )

        assert list(
            get_card_networks_supporting_product("CREDIT")
        ) == [network]

    @pytest.mark.parametrize(
        "product_type",
        ["", "invalid", None, 123],
    )
    def test_invalid_product_type_returns_empty_queryset(self, product_type):
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.VISA)

        assert not get_card_networks_supporting_product(
            product_type
        ).exists()

    @pytest.mark.parametrize(
        ("selector", "field_name", "code"),
        [
            (
                get_card_networks_supporting_credit_cards,
                "supports_credit",
                CardNetwork.NetworkCode.VISA,
            ),
            (
                get_card_networks_supporting_debit_cards,
                "supports_debit",
                CardNetwork.NetworkCode.MASTERCARD,
            ),
            (
                get_card_networks_supporting_prepaid_cards,
                "supports_prepaid",
                CardNetwork.NetworkCode.AMEX,
            ),
            (
                get_card_networks_supporting_virtual_cards,
                "supports_virtual_cards",
                CardNetwork.NetworkCode.DISCOVER,
            ),
            (
                get_card_networks_supporting_contactless,
                "supports_contactless",
                CardNetwork.NetworkCode.UNIONPAY,
            ),
            (
                get_card_networks_supporting_international_transactions,
                "supports_international_transactions",
                CardNetwork.NetworkCode.JCB,
            ),
        ],
    )
    def test_capability_selector_filters_matching_networks(
        self,
        selector,
        field_name,
        code,
    ):
        matching = CardNetworkFactory.create(
            code=code,
            **{field_name: True},
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.OTHER,
            **{field_name: False},
        )

        assert list(selector()) == [matching]

    def test_supporting_card_products_returns_networks_with_any_product(self):
        credit = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )
        debit = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )
        prepaid = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
        )

        assert set(get_card_networks_supporting_card_products()) == {
            credit,
            debit,
            prepaid,
        }


class TestCardNetworkCountsAndExistence:
    def test_count_card_networks_returns_total(self):
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.VISA)
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.MASTERCARD)

        assert count_card_networks() == 2

    def test_count_card_networks_applies_filters(self):
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
        )

        assert count_card_networks(is_active=True) == 1

    def test_card_network_exists_returns_true_for_match(self):
        CardNetworkFactory.create(code=CardNetwork.NetworkCode.VISA)

        assert card_network_exists(code=CardNetwork.NetworkCode.VISA) is True

    def test_card_network_exists_returns_false_for_no_match(self):
        assert card_network_exists(code=CardNetwork.NetworkCode.VISA) is False

    def test_count_networks_by_type(self):
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )

        assert get_card_network_count_by_type(
            CardNetwork.NetworkType.INTERNATIONAL
        ) == 2

    def test_count_networks_by_empty_type_returns_zero(self):
        assert get_card_network_count_by_type("") == 0
        assert get_card_network_count_by_type(None) == 0

    def test_count_networks_by_country_is_case_insensitive(self):
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="GH",
        )

        assert get_card_network_count_by_country("ng") == 1

    def test_count_networks_by_empty_country_returns_zero(self):
        assert get_card_network_count_by_country("") == 0
        assert get_card_network_count_by_country(None) == 0


class TestCardNetworkSelectionAndChoices:
    def test_supported_network_types_match_model_choices(self):
        assert get_supported_card_network_types() == (
            CardNetwork.NetworkType.choices
        )

    def test_supported_network_codes_match_model_choices(self):
        assert get_supported_card_network_codes() == (
            CardNetwork.NetworkCode.choices
        )

    def test_selection_queryset_returns_only_available_networks(self):
        available = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=False,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=True,
            is_verified=False,
        )

        assert list(get_card_network_queryset_for_selection()) == [
            available
        ]

    def test_selection_queryset_includes_matching_domestic_network(self):
        domestic = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.RUPAY,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="IN",
            is_active=True,
            is_verified=True,
        )

        assert list(
            get_card_network_queryset_for_selection(country_code="NG")
        ) == [domestic]

    def test_selection_queryset_includes_global_networks(self):
        international = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            country_code="",
            is_active=True,
            is_verified=True,
        )
        regional = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.REGIONAL,
            country_code="",
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VERVE,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            is_active=True,
            is_verified=True,
        )

        assert set(
            get_card_network_queryset_for_selection(country_code="US")
        ) == {international, regional}

    def test_selection_queryset_includes_blank_country_networks(self):
        network = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            country_code="",
            is_active=True,
            is_verified=True,
        )

        assert list(
            get_card_network_queryset_for_selection(country_code="NG")
        ) == [network]

    def test_selection_queryset_without_country_returns_all_available(self):
        first = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            is_active=True,
            is_verified=True,
        )
        second = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            is_active=True,
            is_verified=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            is_active=False,
            is_verified=True,
        )

        assert set(get_card_network_queryset_for_selection()) == {
            first,
            second,
        }


class TestCardNetworkSelectorEdgeCases:
    def test_invalid_filter_field_raises_field_error(self):
        with pytest.raises(FieldError):
            list(
                get_card_network_queryset(
                    filters={"unknown_field": "value"}
                )
            )

    def test_multiple_filters_can_be_combined(self):
        matching = CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.VISA,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            is_active=True,
            is_verified=True,
            supports_contactless=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.MASTERCARD,
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            is_active=False,
            is_verified=True,
            supports_contactless=True,
        )
        CardNetworkFactory.create(
            code=CardNetwork.NetworkCode.AMEX,
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            country_code="",
            is_active=True,
            is_verified=True,
            supports_contactless=True,
        )

        results = get_card_network_queryset(
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            is_active=True,
            is_verified=True,
            supports_contactless=True,
        )

        assert list(results) == [matching]