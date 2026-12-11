import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_issuer_selector import (
    CARD_ISSUER_ORDERING_FIELDS,
    _get_ordering,
    card_issuer_exists,
    get_active_card_issuers,
    get_available_card_issuers,
    get_card_issuer_by_code,
    get_card_issuer_by_id,
    get_card_issuer_by_id_or_raise,
    get_card_issuer_by_network_country_code,
    get_card_issuer_by_slug,
    get_card_issuer_by_slug_or_raise,
    get_card_issuer_count,
    get_card_issuer_queryset,
    get_card_issuers,
    get_card_issuers_by_type,
    get_card_issuers_for_country,
    get_card_issuers_for_network,
    get_card_issuers_supporting_contactless,
    get_card_issuers_supporting_international_cards,
    get_card_issuers_supporting_product,
    get_card_issuers_supporting_virtual_cards,
    get_card_issuer_types,
    get_verified_card_issuers,
)
from core.finance.payment_methods.tests.factories.card_issuer_factory import (
    CardIssuerFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def card_issuer():
    return CardIssuerFactory.create(
        name="Example Bank",
        code="EXAMPLE",
        country_code="NG",
        is_active=True,
        is_verified=True,
    )


@pytest.fixture
def second_card_issuer():
    return CardIssuerFactory.create(
        name="Another Bank",
        code="ANOTHER",
        country_code="GH",
        is_active=True,
        is_verified=False,
    )


@pytest.fixture
def inactive_card_issuer():
    return CardIssuerFactory.create(
        name="Inactive Bank",
        code="INACTIVE",
        country_code="KE",
        is_active=False,
        is_verified=True,
    )


class TestCardIssuerOrdering:
    def test_default_ordering_is_preserved(self):
        first = CardIssuerFactory.create(
            name="Zulu Bank",
            code="ZULU",
            country_code="NG",
            display_order=2,
        )
        second = CardIssuerFactory.create(
            name="Alpha Bank",
            code="ALPHA",
            country_code="NG",
            display_order=1,
        )
        third = CardIssuerFactory.create(
            name="Beta Bank",
            code="BETA",
            country_code="NG",
            display_order=1,
        )

        result = list(get_card_issuer_queryset())

        assert result.index(second) < result.index(third)
        assert result.index(third) < result.index(first)

    def test_ordering_accepts_a_single_field(self):
        assert _get_ordering("name") == ("name",)

    def test_ordering_accepts_multiple_fields(self):
        assert _get_ordering(("name", "-created_at")) == (
            "name",
            "-created_at",
        )

    def test_ordering_returns_none_for_empty_value(self):
        assert _get_ordering(None) is None
        assert _get_ordering("") is None
        assert _get_ordering(()) is None

    def test_ordering_rejects_unsupported_field(self):
        with pytest.raises(ValueError, match="Unsupported CardIssuer"):
            _get_ordering("unknown_field")

    def test_ordering_rejects_unsupported_related_field(self):
        with pytest.raises(ValueError, match="Unsupported CardIssuer"):
            _get_ordering("card_network__name")

    def test_all_supported_ordering_fields_are_model_fields(self):
        model_fields = {
            field.name
            for field in CardIssuer._meta.get_fields()
            if getattr(field, "concrete", False)
        }

        assert CARD_ISSUER_ORDERING_FIELDS <= model_fields

    def test_queryset_applies_ascending_ordering(self):
        CardIssuerFactory.create(
            name="Zulu Bank",
            code="ZULU_ORDER",
            country_code="NG",
        )
        CardIssuerFactory.create(
            name="Alpha Bank",
            code="ALPHA_ORDER",
            country_code="NG",
        )

        result = list(get_card_issuer_queryset(order_by="name"))

        assert [issuer.name for issuer in result] == sorted(
            issuer.name for issuer in result
        )

    def test_queryset_applies_descending_ordering(self):
        CardIssuerFactory.create(
            name="Alpha Bank",
            code="ALPHA_DESC",
            country_code="NG",
        )
        CardIssuerFactory.create(
            name="Zulu Bank",
            code="ZULU_DESC",
            country_code="NG",
        )

        result = list(get_card_issuer_queryset(order_by="-name"))

        assert [issuer.name for issuer in result] == sorted(
            (issuer.name for issuer in result),
            reverse=True,
        )


class TestCardIssuerQueryset:
    def test_returns_queryset(self):
        queryset = get_card_issuer_queryset()

        assert hasattr(queryset, "filter")
        assert queryset.model is CardIssuer

    def test_selects_related_card_network(self, card_issuer, django_assert_num_queries):
        queryset = get_card_issuer_queryset()

        with django_assert_num_queries(1):
            issuer = queryset.get(pk=card_issuer.pk)
            network_code = issuer.card_network.code
            assert network_code

    def test_filters_by_network(self, card_issuer, second_card_issuer):
        result = get_card_issuer_queryset(
            card_network_id=card_issuer.card_network_id
        )

        assert card_issuer in result
        assert second_card_issuer in result

    def test_filters_by_country_case_insensitively(self):
        issuer = CardIssuerFactory.create(
            name="Nigerian Bank",
            code="NG_FILTER",
            country_code="NG",
        )

        result = get_card_issuer_queryset(country_code="ng")

        assert list(result) == [issuer]

    def test_filters_by_issuer_type(self):
        bank = CardIssuerFactory.create(
            name="Commercial Bank",
            code="BANK_FILTER",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
        )
        fintech = CardIssuerFactory.create(
            name="Digital Finance",
            code="FINTECH_FILTER",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
        )

        result = get_card_issuer_queryset(
            issuer_type=CardIssuer.IssuerType.FINTECH
        )

        assert fintech in result
        assert bank not in result

    @pytest.mark.parametrize(
        ("field_name", "field_value"),
        [
            ("is_active", True),
            ("is_active", False),
            ("is_verified", True),
            ("is_verified", False),
            ("supports_credit", True),
            ("supports_credit", False),
            ("supports_debit", True),
            ("supports_debit", False),
            ("supports_prepaid", True),
            ("supports_prepaid", False),
            ("supports_virtual_cards", True),
            ("supports_virtual_cards", False),
            ("supports_contactless", True),
            ("supports_contactless", False),
            ("supports_international_cards", True),
            ("supports_international_cards", False),
        ],
    )
    def test_filters_boolean_fields(self, field_name, field_value):
        issuer = CardIssuerFactory.create(
            name=f"Filtered {field_name} {field_value}",
            code=f"{field_name}_{field_value}".upper(),
            country_code="NG",
            **{field_name: field_value},
        )

        result = get_card_issuer_queryset(
            **{field_name: field_value}
        )

        assert issuer in result
        assert all(
            getattr(item, field_name) is field_value
            for item in result
        )

    def test_search_matches_name(self):
        issuer = CardIssuerFactory.create(
            name="Distinctive Search Bank",
            code="SEARCH_NAME",
            country_code="NG",
        )

        assert issuer in get_card_issuer_queryset(
            search="Distinctive Search"
        )

    def test_search_matches_display_name(self):
        issuer = CardIssuerFactory.create(
            name="Legal Institution Name",
            display_name="Customer Facing Search Name",
            code="SEARCH_DISPLAY",
            country_code="NG",
        )

        assert issuer in get_card_issuer_queryset(
            search="Customer Facing"
        )

    def test_search_matches_code(self):
        issuer = CardIssuerFactory.create(
            name="Code Search Bank",
            code="SPECIALCODE",
            country_code="NG",
        )

        assert issuer in get_card_issuer_queryset(search="specialcode")

    def test_search_matches_slug(self):
        issuer = CardIssuerFactory.create(
            name="Slug Search Bank",
            code="SLUG_SEARCH",
            country_code="NG",
        )

        assert issuer in get_card_issuer_queryset(
            search=issuer.slug.upper()
        )

    def test_search_matches_description(self):
        issuer = CardIssuerFactory.create(
            name="Description Search Bank",
            code="SEARCH_DESCRIPTION",
            country_code="NG",
            description="Specialized international banking services",
        )

        assert issuer in get_card_issuer_queryset(
            search="international banking"
        )

    def test_search_matches_country_code(self):
        issuer = CardIssuerFactory.create(
            name="Country Search Bank",
            code="SEARCH_COUNTRY",
            country_code="GH",
        )

        assert issuer in get_card_issuer_queryset(search="GH")

    def test_search_matches_country_name(self):
        issuer = CardIssuerFactory.create(
            name="Country Name Search Bank",
            code="SEARCH_COUNTRY_NAME",
            country_code="NG",
            country_name="Nigeria",
        )

        assert issuer in get_card_issuer_queryset(search="nigeria")

    def test_search_matches_card_network_fields(self, card_issuer):
        network = card_issuer.card_network

        assert card_issuer in get_card_issuer_queryset(
            search=network.name
        )

        if network.display_name:
            assert card_issuer in get_card_issuer_queryset(
                search=network.display_name
            )

        assert card_issuer in get_card_issuer_queryset(
            search=network.code
        )

    def test_blank_search_does_not_filter_results(self):
        issuer = CardIssuerFactory.create(
            name="Blank Search Bank",
            code="BLANK_SEARCH",
            country_code="NG",
        )

        assert issuer in get_card_issuer_queryset(search=" ")
        assert issuer in get_card_issuer_queryset(search="")

    def test_combines_multiple_filters(self):
        issuer = CardIssuerFactory.create(
            name="Combined Filter Bank",
            code="COMBINED",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
            is_active=True,
            is_verified=True,
            supports_credit=True,
            supports_debit=False,
        )
        CardIssuerFactory.create(
            name="Different Combined Bank",
            code="DIFFERENT_COMBINED",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=True,
            is_verified=True,
        )

        result = get_card_issuer_queryset(
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
            is_active=True,
            is_verified=True,
            supports_credit=True,
            supports_debit=False,
            search="Combined Filter",
        )

        assert list(result) == [issuer]


class TestGetCardIssuers:
    def test_returns_filtered_card_issuers(self, card_issuer):
        result = get_card_issuers(
            country_code="NG",
            is_active=True,
            is_verified=True,
        )

        assert card_issuer in result

    def test_forwards_all_filter_arguments(self):
        issuer = CardIssuerFactory.create(
            name="Forwarded Filter Bank",
            code="FORWARDED",
            country_code="NG",
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=True,
            supports_virtual_cards=True,
            supports_contactless=False,
            supports_international_cards=False,
        )

        result = get_card_issuers(
            country_code="NG",
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=True,
            supports_virtual_cards=True,
            supports_contactless=False,
            supports_international_cards=False,
        )

        assert list(result) == [issuer]

    def test_forwards_ordering(self):
        first = CardIssuerFactory.create(
            name="A Forwarded Bank",
            code="FORWARD_A",
            country_code="NG",
        )
        second = CardIssuerFactory.create(
            name="Z Forwarded Bank",
            code="FORWARD_Z",
            country_code="NG",
        )

        result = list(get_card_issuers(order_by="-name"))

        assert result.index(second) < result.index(first)


class TestCardIssuerLookups:
    def test_get_by_id_returns_issuer(self, card_issuer):
        result = get_card_issuer_by_id(card_issuer.pk)

        assert result == card_issuer

    def test_get_by_id_returns_none_for_missing_id(self):
        assert get_card_issuer_by_id(None) is None
        assert get_card_issuer_by_id("") is None

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert get_card_issuer_by_id(
            "00000000-0000-0000-0000-000000000001"
        ) is None

    def test_get_by_id_or_raise_returns_issuer(self, card_issuer):
        assert get_card_issuer_by_id_or_raise(card_issuer.pk) == card_issuer

    def test_get_by_id_or_raise_raises_for_unknown_id(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            get_card_issuer_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_get_by_slug_returns_issuer(self, card_issuer):
        result = get_card_issuer_by_slug(card_issuer.slug)

        assert result == card_issuer

    def test_get_by_slug_strips_whitespace(self, card_issuer):
        assert get_card_issuer_by_slug(
            f"  {card_issuer.slug}  "
        ) == card_issuer

    def test_get_by_slug_returns_none_for_missing_slug(self):
        assert get_card_issuer_by_slug(None) is None
        assert get_card_issuer_by_slug("") is None

    def test_get_by_slug_returns_none_for_unknown_slug(self):
        assert get_card_issuer_by_slug("unknown-card-issuer") is None

    def test_get_by_slug_or_raise_returns_issuer(self, card_issuer):
        assert get_card_issuer_by_slug_or_raise(
            card_issuer.slug
        ) == card_issuer

    def test_get_by_slug_or_raise_raises_for_unknown_slug(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            get_card_issuer_by_slug_or_raise("unknown-card-issuer")

    def test_get_by_network_country_code_returns_issuer(self, card_issuer):
        result = get_card_issuer_by_network_country_code(
            card_network_id=card_issuer.card_network_id,
            country_code="NG",
            code="EXAMPLE",
        )

        assert result == card_issuer

    def test_get_by_network_country_code_is_case_insensitive(
        self,
        card_issuer,
    ):
        result = get_card_issuer_by_network_country_code(
            card_network_id=card_issuer.card_network_id,
            country_code="ng",
            code="example",
        )

        assert result == card_issuer

    def test_get_by_network_country_code_returns_none_for_missing_values(self):
        assert get_card_issuer_by_network_country_code(
            card_network_id=None,
            country_code="NG",
            code="EXAMPLE",
        ) is None

        assert get_card_issuer_by_network_country_code(
            card_network_id="",
            country_code="NG",
            code="EXAMPLE",
        ) is None

        assert get_card_issuer_by_network_country_code(
            card_network_id="network-id",
            country_code="",
            code="EXAMPLE",
        ) is None

        assert get_card_issuer_by_network_country_code(
            card_network_id="network-id",
            country_code="NG",
            code="",
        ) is None

    def test_get_by_code_returns_issuer(self, card_issuer):
        result = get_card_issuer_by_code(
            "EXAMPLE",
            country_code="NG",
            card_network_id=card_issuer.card_network_id,
        )

        assert result == card_issuer

    def test_get_by_code_is_case_insensitive(self, card_issuer):
        result = get_card_issuer_by_code(
            "example",
            country_code="ng",
            card_network_id=card_issuer.card_network_id,
        )

        assert result == card_issuer

    def test_get_by_code_can_filter_by_network(self, card_issuer):
        result = get_card_issuer_by_code(
            "EXAMPLE",
            country_code="NG",
            card_network_id=card_issuer.card_network_id,
        )

        assert result == card_issuer

    def test_get_by_code_returns_none_for_missing_values(self):
        assert get_card_issuer_by_code(
            "",
            country_code="NG",
        ) is None

        assert get_card_issuer_by_code(
            "EXAMPLE",
            country_code="",
        ) is None

    def test_get_by_code_returns_none_for_unknown_issuer(self):
        assert get_card_issuer_by_code(
            "UNKNOWN",
            country_code="NG",
        ) is None


class TestCardIssuerStatusSelectors:
    def test_get_active_card_issuers_returns_active_only(
        self,
        card_issuer,
        inactive_card_issuer,
    ):
        result = get_active_card_issuers()

        assert card_issuer in result
        assert inactive_card_issuer not in result
        assert all(issuer.is_active for issuer in result)

    def test_get_active_card_issuers_supports_filters(self, card_issuer):
        result = get_active_card_issuers(
            country_code="NG",
            card_network_id=card_issuer.card_network_id,
            issuer_type=CardIssuer.IssuerType.BANK,
        )

        assert card_issuer in result

    def test_get_verified_card_issuers_returns_verified_only(
        self,
        card_issuer,
        second_card_issuer,
    ):
        result = get_verified_card_issuers()

        assert card_issuer in result
        assert second_card_issuer not in result
        assert all(issuer.is_verified for issuer in result)

    def test_get_verified_card_issuers_supports_filters(self, card_issuer):
        result = get_verified_card_issuers(
            country_code="NG",
            card_network_id=card_issuer.card_network_id,
            issuer_type=CardIssuer.IssuerType.BANK,
        )

        assert card_issuer in result

    def test_get_available_card_issuers_returns_usable_issuers(
        self,
        card_issuer,
        second_card_issuer,
        inactive_card_issuer,
    ):
        result = get_available_card_issuers()

        assert card_issuer in result
        assert second_card_issuer not in result
        assert inactive_card_issuer not in result

    def test_get_available_card_issuers_excludes_unavailable_network(
        self,
        card_issuer,
    ):
        network = card_issuer.card_network
        network.is_active = False
        network.save()

        result = get_available_card_issuers()

        assert card_issuer not in result

    def test_get_available_card_issuers_excludes_unverified_network(
        self,
        card_issuer,
    ):
        network = card_issuer.card_network
        network.is_verified = False
        network.save()

        result = get_available_card_issuers()

        assert card_issuer not in result

    def test_get_available_card_issuers_supports_filters(self, card_issuer):
        result = get_available_card_issuers(
            card_network_id=card_issuer.card_network_id,
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
        )

        assert card_issuer in result


class TestCardIssuerRelationshipSelectors:
    def test_get_card_issuers_for_network_returns_matching_issuers(
        self,
        card_issuer,
        second_card_issuer,
    ):
        result = get_card_issuers_for_network(
            card_issuer.card_network_id
        )

        assert card_issuer in result
        assert second_card_issuer in result
        assert all(
            issuer.card_network_id == card_issuer.card_network_id
            for issuer in result
        )

    def test_get_card_issuers_for_network_filters_country(
        self,
        card_issuer,
        second_card_issuer,
    ):
        result = get_card_issuers_for_network(
            card_issuer.card_network_id,
            country_code="NG",
        )

        assert card_issuer in result
        assert second_card_issuer not in result

    def test_get_card_issuers_for_network_active_only(
        self,
        card_issuer,
        inactive_card_issuer,
    ):
        result = get_card_issuers_for_network(
            card_issuer.card_network_id,
            active_only=True,
        )

        assert card_issuer in result
        assert inactive_card_issuer not in result

    def test_get_card_issuers_for_network_verified_only(
        self,
        card_issuer,
        second_card_issuer,
    ):
        result = get_card_issuers_for_network(
            card_issuer.card_network_id,
            verified_only=True,
        )

        assert card_issuer in result
        assert second_card_issuer not in result

    def test_get_card_issuers_for_country_returns_matching_issuers(
        self,
        card_issuer,
        second_card_issuer,
    ):
        result = get_card_issuers_for_country("NG")

        assert card_issuer in result
        assert second_card_issuer not in result
        assert all(issuer.country_code == "NG" for issuer in result)

    def test_get_card_issuers_for_country_filters_network(
        self,
        card_issuer,
    ):
        result = get_card_issuers_for_country(
            "NG",
            card_network_id=card_issuer.card_network_id,
        )

        assert card_issuer in result

    def test_get_card_issuers_for_country_active_and_verified_filters(
        self,
        card_issuer,
        second_card_issuer,
        inactive_card_issuer,
    ):
        result = get_card_issuers_for_country(
            "NG",
            active_only=True,
            verified_only=True,
        )

        assert card_issuer in result
        assert second_card_issuer not in result
        assert inactive_card_issuer not in result

    def test_get_card_issuers_by_type_returns_matching_type(self):
        bank = CardIssuerFactory.create(
            name="Type Bank",
            code="TYPE_BANK",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
        )
        fintech = CardIssuerFactory.create(
            name="Type Fintech",
            code="TYPE_FINTECH",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
        )

        result = get_card_issuers_by_type(
            CardIssuer.IssuerType.FINTECH
        )

        assert fintech in result
        assert bank not in result

    def test_get_card_issuers_by_type_supports_additional_filters(self):
        issuer = CardIssuerFactory.create(
            name="Active Verified Fintech",
            code="ACTIVE_VERIFIED_FINTECH",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=True,
            is_verified=True,
        )

        result = get_card_issuers_by_type(
            CardIssuer.IssuerType.FINTECH,
            country_code="NG",
            active_only=True,
            verified_only=True,
        )

        assert issuer in result


class TestCardIssuerProductSelectors:
    @pytest.mark.parametrize(
        ("product_type", "factory_options"),
        [
            ("credit", {"supports_credit": True}),
            ("debit", {"supports_debit": True}),
            ("prepaid", {"supports_prepaid": True}),
        ],
    )
    def test_get_card_issuers_supporting_product(
        self,
        product_type,
        factory_options,
    ):
        issuer = CardIssuerFactory.create(
            name=f"{product_type.title()} Product Bank",
            code=f"{product_type.upper()}_PRODUCT",
            country_code="NG",
            **factory_options,
        )

        result = get_card_issuers_supporting_product(product_type)

        assert issuer in result
        assert all(
            getattr(item, f"supports_{product_type}")
            for item in result
        )

    @pytest.mark.parametrize(
        "product_type",
        ["CREDIT", "Debit", " prepaid "],
    )
    def test_product_type_is_normalized(self, product_type):
        normalized_type = product_type.strip().lower()
        field_name = f"supports_{normalized_type}"

        issuer = CardIssuerFactory.create(
            name=f"Normalized {normalized_type} Bank",
            code=f"NORMALIZED_{normalized_type.upper()}",
            country_code="NG",
            **{field_name: True},
        )

        result = get_card_issuers_supporting_product(product_type)

        assert issuer in result

    @pytest.mark.parametrize(
        "product_type",
        ["", "charge", "virtual", "unknown", None, 123],
    )
    def test_invalid_product_type_raises_value_error(self, product_type):
        with pytest.raises(ValueError):
            get_card_issuers_supporting_product(product_type)

    def test_product_selector_filters_by_network_and_country(self):
        issuer = CardIssuerFactory.create(
            name="Filtered Debit Bank",
            code="FILTERED_DEBIT",
            country_code="NG",
            supports_debit=True,
        )

        result = get_card_issuers_supporting_product(
            "debit",
            card_network_id=issuer.card_network_id,
            country_code="NG",
        )

        assert issuer in result

    def test_product_selector_available_only(self):
        available_issuer = CardIssuerFactory.create(
            name="Available Credit Bank",
            code="AVAILABLE_CREDIT",
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        unavailable_issuer = CardIssuerFactory.create(
            name="Unavailable Credit Bank",
            code="UNAVAILABLE_CREDIT",
            country_code="NG",
            is_active=False,
            is_verified=True,
        )

        result = get_card_issuers_supporting_product(
            "credit",
            available_only=True,
        )

        assert available_issuer in result
        assert unavailable_issuer not in result

    def test_product_selector_available_only_checks_network(self):
        issuer = CardIssuerFactory.create(
            name="Network Unavailable Credit Bank",
            code="NETWORK_UNAVAILABLE_CREDIT",
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        network = issuer.card_network
        network.is_active = False
        network.save()

        result = get_card_issuers_supporting_product(
            "credit",
            available_only=True,
        )

        assert issuer not in result

    def test_virtual_card_selector_returns_supporting_issuers(self):
        issuer = CardIssuerFactory.create(
            name="Virtual Card Bank",
            code="VIRTUAL_CARD",
            country_code="NG",
            supports_virtual_cards=True,
        )
        non_supporting = CardIssuerFactory.create(
            name="Non Virtual Card Bank",
            code="NON_VIRTUAL_CARD",
            country_code="NG",
            supports_virtual_cards=False,
        )

        result = get_card_issuers_supporting_virtual_cards()

        assert issuer in result
        assert non_supporting not in result

    def test_virtual_card_selector_supports_filters(self):
        issuer = CardIssuerFactory.create(
            name="Filtered Virtual Bank",
            code="FILTERED_VIRTUAL",
            country_code="GH",
            supports_virtual_cards=True,
        )

        result = get_card_issuers_supporting_virtual_cards(
            country_code="GH",
            card_network_id=issuer.card_network_id,
        )

        assert issuer in result

    def test_virtual_card_selector_available_only(self):
        issuer = CardIssuerFactory.create(
            name="Unavailable Virtual Bank",
            code="UNAVAILABLE_VIRTUAL",
            country_code="NG",
            supports_virtual_cards=True,
            is_active=False,
            is_verified=True,
        )

        result = get_card_issuers_supporting_virtual_cards(
            available_only=True
        )

        assert issuer not in result

    def test_contactless_selector_returns_supporting_issuers(self):
        issuer = CardIssuerFactory.create(
            name="Contactless Bank",
            code="CONTACTLESS",
            country_code="NG",
            supports_contactless=True,
        )
        non_supporting = CardIssuerFactory.create(
            name="Non Contactless Bank",
            code="NON_CONTACTLESS",
            country_code="NG",
            supports_contactless=False,
        )

        result = get_card_issuers_supporting_contactless()

        assert issuer in result
        assert non_supporting not in result

    def test_contactless_selector_supports_filters(self):
        issuer = CardIssuerFactory.create(
            name="Filtered Contactless Bank",
            code="FILTERED_CONTACTLESS",
            country_code="GH",
            supports_contactless=True,
        )

        result = get_card_issuers_supporting_contactless(
            country_code="GH",
            card_network_id=issuer.card_network_id,
        )

        assert issuer in result

    def test_contactless_selector_available_only(self):
        issuer = CardIssuerFactory.create(
            name="Inactive Contactless Bank",
            code="INACTIVE_CONTACTLESS",
            country_code="NG",
            supports_contactless=True,
            is_active=False,
        )

        result = get_card_issuers_supporting_contactless(
            available_only=True
        )

        assert issuer not in result

    def test_international_card_selector_returns_supporting_issuers(self):
        issuer = CardIssuerFactory.create(
            name="International Bank",
            code="INTERNATIONAL",
            country_code="NG",
            supports_international_cards=True,
        )
        non_supporting = CardIssuerFactory.create(
            name="Domestic Only Bank",
            code="DOMESTIC_ONLY",
            country_code="NG",
            supports_international_cards=False,
        )

        result = get_card_issuers_supporting_international_cards()

        assert issuer in result
        assert non_supporting not in result

    def test_international_card_selector_supports_filters(self):
        issuer = CardIssuerFactory.create(
            name="Filtered International Bank",
            code="FILTERED_INTERNATIONAL",
            country_code="GH",
            supports_international_cards=True,
        )

        result = get_card_issuers_supporting_international_cards(
            country_code="GH",
            card_network_id=issuer.card_network_id,
        )

        assert issuer in result

    def test_international_card_selector_available_only(self):
        issuer = CardIssuerFactory.create(
            name="Unverified International Bank",
            code="UNVERIFIED_INTERNATIONAL",
            country_code="NG",
            supports_international_cards=True,
            is_active=True,
            is_verified=False,
        )

        result = get_card_issuers_supporting_international_cards(
            available_only=True
        )

        assert issuer not in result


class TestCardIssuerAggregateAndExistenceSelectors:
    def test_count_returns_all_issuers(self, card_issuer):
        assert get_card_issuer_count() >= 1

    def test_count_filters_by_network(self, card_issuer):
        expected = CardIssuer.objects.filter(
            card_network_id=card_issuer.card_network_id
        ).count()

        assert get_card_issuer_count(
            card_network_id=card_issuer.card_network_id
        ) == expected

    def test_count_filters_by_country(self, card_issuer):
        expected = CardIssuer.objects.filter(country_code="NG").count()

        assert get_card_issuer_count(country_code="ng") == expected

    def test_count_filters_by_issuer_type(self, card_issuer):
        expected = CardIssuer.objects.filter(
            issuer_type=card_issuer.issuer_type
        ).count()

        assert get_card_issuer_count(
            issuer_type=card_issuer.issuer_type
        ) == expected

    def test_count_filters_by_active_status(self, card_issuer):
        expected = CardIssuer.objects.filter(is_active=True).count()

        assert get_card_issuer_count(is_active=True) == expected

    def test_count_filters_by_verified_status(self, card_issuer):
        expected = CardIssuer.objects.filter(is_verified=True).count()

        assert get_card_issuer_count(is_verified=True) == expected

    def test_count_combines_filters(self, card_issuer):
        expected = CardIssuer.objects.filter(
            card_network_id=card_issuer.card_network_id,
            country_code="NG",
            issuer_type=card_issuer.issuer_type,
            is_active=True,
            is_verified=True,
        ).count()

        assert get_card_issuer_count(
            card_network_id=card_issuer.card_network_id,
            country_code="NG",
            issuer_type=card_issuer.issuer_type,
            is_active=True,
            is_verified=True,
        ) == expected

    def test_card_issuer_exists_returns_true_for_existing_record(
        self,
        card_issuer,
    ):
        assert card_issuer_exists(
            code=card_issuer.code,
            country_code=card_issuer.country_code,
            card_network_id=card_issuer.card_network_id,
        ) is True

    def test_card_issuer_exists_is_case_insensitive(self, card_issuer):
        assert card_issuer_exists(
            code=card_issuer.code.lower(),
            country_code=card_issuer.country_code.lower(),
            card_network_id=card_issuer.card_network_id,
        ) is True

    def test_card_issuer_exists_returns_false_for_unknown_record(
        self,
        card_issuer,
    ):
        assert card_issuer_exists(
            code="UNKNOWN",
            country_code="NG",
            card_network_id=card_issuer.card_network_id,
        ) is False

    def test_card_issuer_exists_returns_false_for_missing_values(self):
        assert card_issuer_exists(
            code="EXAMPLE",
            country_code="NG",
            card_network_id=None,
        ) is False

        assert card_issuer_exists(
            code="",
            country_code="NG",
            card_network_id="network-id",
        ) is False

        assert card_issuer_exists(
            code="EXAMPLE",
            country_code="",
            card_network_id="network-id",
        ) is False

    def test_card_issuer_exists_can_exclude_current_record(
        self,
        card_issuer,
    ):
        assert card_issuer_exists(
            code=card_issuer.code,
            country_code=card_issuer.country_code,
            card_network_id=card_issuer.card_network_id,
            exclude_id=card_issuer.pk,
        ) is False

    def test_card_issuer_exists_does_not_exclude_other_records(
        self,
        card_issuer,
        second_card_issuer,
    ):
        assert card_issuer_exists(
            code=card_issuer.code,
            country_code=card_issuer.country_code,
            card_network_id=card_issuer.card_network_id,
            exclude_id=second_card_issuer.pk,
        ) is True


class TestCardIssuerTypeChoices:
    def test_returns_model_issuer_type_choices(self):
        assert get_card_issuer_types() == CardIssuer.IssuerType.choices

    def test_all_defined_issuer_types_are_available(self):
        returned_values = {
            value for value, _label in get_card_issuer_types()
        }
        expected_values = {
            CardIssuer.IssuerType.BANK,
            CardIssuer.IssuerType.FINANCIAL_INSTITUTION,
            CardIssuer.IssuerType.CREDIT_UNION,
            CardIssuer.IssuerType.FINTECH,
            CardIssuer.IssuerType.GOVERNMENT,
            CardIssuer.IssuerType.OTHER,
        }

        assert returned_values == expected_values


class TestCardIssuerSelectorQueryOptimization:
    def test_queryset_preloads_network_for_multiple_issuers(
        self,
        django_assert_num_queries,
    ):
        first = CardIssuerFactory.create(
            name="Query Optimized Bank One",
            code="QUERY_OPT_ONE",
            country_code="NG",
        )
        second = CardIssuerFactory.create(
            name="Query Optimized Bank Two",
            code="QUERY_OPT_TWO",
            country_code="GH",
        )

        with django_assert_num_queries(1):
            issuers = list(get_card_issuer_queryset())

            network_codes = [
                issuer.card_network.code
                for issuer in issuers
                if issuer.pk in {first.pk, second.pk}
            ]

            assert len(network_codes) == 2

    def test_lookup_preloads_network(self, card_issuer, django_assert_num_queries):
        with django_assert_num_queries(1):
            issuer = get_card_issuer_by_id(card_issuer.pk)
            assert issuer.card_network.code

    def test_filtered_selector_preloads_network(
        self,
        card_issuer,
        django_assert_num_queries,
    ):
        with django_assert_num_queries(1):
            issuer = get_available_card_issuers().get(
                pk=card_issuer.pk
            )
            assert issuer.card_network.code

    def test_count_does_not_require_related_network_loading(
        self,
        card_issuer,
        django_assert_num_queries,
    ):
        with django_assert_num_queries(1):
            count = get_card_issuer_count(
                card_network_id=card_issuer.card_network_id
            )

        assert count >= 1