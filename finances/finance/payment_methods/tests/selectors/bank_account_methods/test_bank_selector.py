from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.selectors.bank_account_methods.bank_selector import (
    get_active_banks,
    get_available_banks,
    get_bank_by_code,
    get_bank_by_id,
    get_bank_by_slug,
    get_bank_by_swift_code,
    get_bank_count,
    get_bank_queryset,
    get_banks,
    get_banks_by_country,
    get_banks_by_country_and_type,
    get_banks_by_routing_number,
    get_banks_by_type,
    get_banks_created_between,
    get_banks_ordered_for_display,
    get_banks_supporting_international_transfers,
    get_banks_supporting_local_transfers,
    get_banks_supporting_transfers,
    get_banks_updated_between,
    get_banks_without_transfer_support,
    get_inactive_banks,
    get_recent_banks,
    get_unavailable_banks,
    get_unverified_banks,
    get_verified_banks,
)
from core.finance.payment_methods.tests.factories.bank_factory import BankFactory


pytestmark = pytest.mark.django_db


class TestGetBankQueryset:
    def test_returns_all_banks(self):
        banks = BankFactory.create_batch(3)

        results = get_bank_queryset()

        assert set(results) == set(banks)

    def test_filters_by_country_code_case_insensitively(self):
        matching = BankFactory(country_code="NG")
        BankFactory(country_code="GH")

        results = get_bank_queryset(country_code=" ng ")

        assert list(results) == [matching]

    def test_filters_by_country_name(self):
        matching = BankFactory(country_code="NG", country_name="Nigeria")
        BankFactory(country_code="GH", country_name="Ghana")

        assert list(get_bank_queryset(country_name="nig")) == [matching]

    def test_filters_by_single_bank_type(self):
        matching = BankFactory(bank_type=Bank.BankType.DIGITAL)
        BankFactory(bank_type=Bank.BankType.COMMERCIAL)

        assert list(
            get_bank_queryset(bank_type=Bank.BankType.DIGITAL)
        ) == [matching]

    @pytest.mark.parametrize("container_type", [list, tuple, set])
    def test_filters_by_multiple_bank_types(self, container_type):
        digital = BankFactory(bank_type=Bank.BankType.DIGITAL)
        microfinance = BankFactory(bank_type=Bank.BankType.MICROFINANCE)
        BankFactory(bank_type=Bank.BankType.COMMERCIAL)

        bank_types = container_type(
            [Bank.BankType.DIGITAL, Bank.BankType.MICROFINANCE]
        )

        assert set(get_bank_queryset(bank_type=bank_types)) == {
            digital,
            microfinance,
        }

    def test_filters_by_code_case_insensitively(self):
        matching = BankFactory(code="BANK-NG-001")
        BankFactory(code="BANK-NG-002")

        assert list(get_bank_queryset(code=" bank-ng-001 ")) == [matching]

    def test_filters_by_slug_case_insensitively(self):
        matching = BankFactory(name="Distinctive Bank", code="DISTINCTIVE-001")

        assert list(get_bank_queryset(slug=matching.slug.upper())) == [matching]

    def test_filters_by_swift_code_case_insensitively(self):
        matching = BankFactory(swift_code="ABNGNGLA")
        BankFactory(swift_code="GHAN GHAC")

        assert list(get_bank_queryset(swift_code=" abngngla ")) == [matching]

    def test_filters_by_routing_number_case_insensitively(self):
        matching = BankFactory(routing_number="ROUTE-001")
        BankFactory(routing_number="ROUTE-002")

        assert list(
            get_bank_queryset(routing_number=" route-001 ")
        ) == [matching]

    def test_filters_by_active_status(self):
        active = BankFactory(is_active=True)
        BankFactory(is_active=False)

        assert list(get_bank_queryset(is_active=True)) == [active]

    def test_filters_by_verified_status(self):
        verified = BankFactory(is_verified=True)
        BankFactory(is_verified=False)

        assert list(get_bank_queryset(is_verified=True)) == [verified]

    @pytest.mark.parametrize(
        ("is_active", "is_verified", "expected"),
        [
            (True, True, True),
            (True, False, False),
            (False, True, False),
            (False, False, False),
        ],
    )
    def test_filters_by_availability(self, is_active, is_verified, expected):
        bank = BankFactory(
            is_active=is_active,
            is_verified=is_verified,
        )

        results = list(get_bank_queryset(is_available=expected))

        if expected:
            assert results == [bank]
        else:
            assert bank not in results
            assert all(not item.is_available for item in results)

    def test_filters_by_local_transfer_support(self):
        matching = BankFactory(supports_local_transfers=True)
        BankFactory(supports_local_transfers=False)

        assert list(
            get_bank_queryset(supports_local_transfers=True)
        ) == [matching]

    def test_filters_by_international_transfer_support(self):
        matching = BankFactory(supports_international_transfers=True)
        BankFactory(supports_international_transfers=False)

        assert list(
            get_bank_queryset(supports_international_transfers=True)
        ) == [matching]

    def test_filters_banks_supporting_any_transfer_type(self):
        local_only = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )
        international_only = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=True,
        )
        both = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=True,
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )

        assert set(get_bank_queryset(supports_transfers=True)) == {
            local_only,
            international_only,
            both,
        }

    def test_filters_banks_without_transfer_support(self):
        matching = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )
        BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=True,
        )

        assert list(get_bank_queryset(supports_transfers=False)) == [matching]

    def test_combines_transfer_filters(self):
        matching = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=True,
        )
        BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )

        assert list(
            get_bank_queryset(
                supports_transfers=True,
                supports_international_transfers=True,
            )
        ) == [matching]

    def test_filters_by_minimum_display_order(self):
        BankFactory(display_order=1)
        matching = BankFactory(display_order=5)
        BankFactory(display_order=10)

        assert list(get_bank_queryset(display_order_min=5)) == [
            matching,
            *Bank.objects.filter(display_order=10),
        ]

    def test_filters_by_maximum_display_order(self):
        matching = BankFactory(display_order=1)
        BankFactory(display_order=5)
        BankFactory(display_order=10)

        assert list(get_bank_queryset(display_order_max=1)) == [matching]

    def test_filters_by_display_order_range(self):
        BankFactory(display_order=1)
        lower = BankFactory(display_order=3)
        upper = BankFactory(display_order=7)
        BankFactory(display_order=9)

        assert set(
            get_bank_queryset(display_order_min=3, display_order_max=7)
        ) == {lower, upper}

    def test_filters_by_created_after_inclusively(self):
        matching = BankFactory()
        excluded = BankFactory()

        cutoff = timezone.now() + timedelta(seconds=1)
        Bank.objects.filter(pk=matching.pk).update(created_at=cutoff)
        Bank.objects.filter(pk=excluded.pk).update(
            created_at=cutoff - timedelta(days=1)
        )

        assert list(get_bank_queryset(created_after=cutoff)) == [matching]

    def test_filters_by_created_before_inclusively(self):
        matching = BankFactory()
        excluded = BankFactory()

        cutoff = timezone.now()
        Bank.objects.filter(pk=matching.pk).update(
            created_at=cutoff - timedelta(days=1)
        )
        Bank.objects.filter(pk=excluded.pk).update(
            created_at=cutoff + timedelta(days=1)
        )

        assert list(get_bank_queryset(created_before=cutoff)) == [matching]

    def test_filters_by_updated_after_inclusively(self):
        matching = BankFactory()
        excluded = BankFactory()

        cutoff = timezone.now() + timedelta(seconds=1)
        Bank.objects.filter(pk=matching.pk).update(updated_at=cutoff)
        Bank.objects.filter(pk=excluded.pk).update(
            updated_at=cutoff - timedelta(days=1)
        )

        assert list(get_bank_queryset(updated_after=cutoff)) == [matching]

    def test_filters_by_updated_before_inclusively(self):
        matching = BankFactory()
        excluded = BankFactory()

        cutoff = timezone.now()
        Bank.objects.filter(pk=matching.pk).update(
            updated_at=cutoff - timedelta(days=1)
        )
        Bank.objects.filter(pk=excluded.pk).update(
            updated_at=cutoff + timedelta(days=1)
        )

        assert list(get_bank_queryset(updated_before=cutoff)) == [matching]

    def test_filters_by_metadata_dictionary(self):
        matching = BankFactory(
            metadata={"region": "west", "licensed": True}
        )
        BankFactory(metadata={"region": "east", "licensed": True})

        assert list(
            get_bank_queryset(metadata={"region": "west"})
        ) == [matching]

    def test_filters_by_multiple_metadata_values(self):
        matching = BankFactory(
            metadata={"region": "west", "licensed": True}
        )
        BankFactory(metadata={"region": "west", "licensed": False})

        assert list(
            get_bank_queryset(metadata={"region": "west", "licensed": True})
        ) == [matching]

    def test_filters_by_exact_metadata_value(self):
        metadata = {"region": "west", "licensed": True}
        matching = BankFactory(metadata=metadata)
        BankFactory(metadata={"region": "east"})

        assert list(get_bank_queryset(metadata=metadata)) == [matching]

    def test_filters_by_search_across_bank_fields(self):
        matching = BankFactory(
            name="Distinctive Financial",
            display_name="Distinctive",
            code="UNIQUE-001",
            country_code="NG",
            country_name="Nigeria",
            swift_code="DISTNG01",
            routing_number="DIST-ROUTE",
        )
        BankFactory(
            name="Unrelated Financial",
            display_name="Unrelated",
            code="OTHER-001",
            country_code="GH",
            country_name="Ghana",
        )

        searchable_values = [
            "Distinctive",
            "UNIQUE-001",
            "NG",
            "Nigeria",
            "DISTNG01",
            "DIST-ROUTE",
            matching.slug,
        ]

        for search_term in searchable_values:
            assert list(get_bank_queryset(search=search_term)) == [matching]

    def test_ignores_empty_search_term(self):
        banks = BankFactory.create_batch(2)

        assert set(get_bank_queryset(search="   ")) == set(banks)

    def test_combines_multiple_filters(self):
        matching = BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.COMMERCIAL,
            is_active=True,
            is_verified=True,
            supports_local_transfers=True,
        )
        BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.DIGITAL,
            is_active=True,
            is_verified=True,
            supports_local_transfers=True,
        )
        BankFactory(
            country_code="GH",
            bank_type=Bank.BankType.COMMERCIAL,
            is_active=True,
            is_verified=True,
            supports_local_transfers=True,
        )

        results = get_bank_queryset(
            country_code="NG",
            bank_type=Bank.BankType.COMMERCIAL,
            is_active=True,
            is_verified=True,
            supports_local_transfers=True,
        )

        assert list(results) == [matching]

    def test_uses_model_default_ordering_without_explicit_order(self):
        first = BankFactory(name="Alpha Bank", display_order=2)
        second = BankFactory(name="Beta Bank", display_order=1)
        third = BankFactory(name="Gamma Bank", display_order=2)

        assert list(get_bank_queryset()) == [second, first, third]

    def test_orders_by_single_field(self):
        highest = BankFactory(name="Zulu Bank")
        lowest = BankFactory(name="Alpha Bank")
        middle = BankFactory(name="Middle Bank")

        assert list(get_bank_queryset(order_by="name")) == [
            lowest,
            middle,
            highest,
        ]

    def test_orders_by_multiple_fields(self):
        first = BankFactory(
            name="Shared Bank",
            country_code="NG",
            display_order=2,
        )
        second = BankFactory(
            name="Shared Bank",
            country_code="GH",
            display_order=1,
        )
        third = BankFactory(
            name="Another Bank",
            country_code="NG",
            display_order=3,
        )

        assert list(
            get_bank_queryset(order_by=["name", "display_order"])
        ) == [third, second, first]

    def test_supports_descending_ordering(self):
        highest = BankFactory(display_order=10)
        lowest = BankFactory(display_order=1)
        middle = BankFactory(display_order=5)

        assert list(
            get_bank_queryset(order_by="-display_order")
        ) == [highest, middle, lowest]

    def test_ignores_invalid_ordering_fields(self):
        first = BankFactory(name="Alpha Bank")
        second = BankFactory(name="Beta Bank")

        results = get_bank_queryset(
            order_by=["unknown_field", "name"]
        )

        assert list(results) == [first, second]

    def test_ignores_non_string_ordering_entries(self):
        first = BankFactory(name="Alpha Bank")
        second = BankFactory(name="Beta Bank")

        results = get_bank_queryset(
            order_by=["unknown_field", None, "name"]
        )

        assert list(results) == [first, second]

    def test_retains_default_ordering_when_all_ordering_fields_are_invalid(self):
        first = BankFactory(name="Alpha Bank", display_order=1)
        second = BankFactory(name="Beta Bank", display_order=2)

        results = get_bank_queryset(
            order_by=["invalid_field", None]
        )

        assert list(results) == [first, second]


class TestGetBanks:
    def test_returns_filtered_banks(self):
        matching = BankFactory(country_code="NG")
        BankFactory(country_code="GH")

        assert list(get_banks(country_code="NG")) == [matching]

    def test_forwards_all_supported_filters(self):
        matching = BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.DIGITAL,
            is_active=True,
            is_verified=True,
            supports_international_transfers=True,
            metadata={"region": "west"},
        )
        BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.COMMERCIAL,
            is_active=True,
            is_verified=True,
            supports_international_transfers=True,
            metadata={"region": "west"},
        )

        results = get_banks(
            country_code="NG",
            bank_type=[Bank.BankType.DIGITAL],
            is_active=True,
            is_verified=True,
            supports_international_transfers=True,
            metadata={"region": "west"},
        )

        assert list(results) == [matching]


class TestSingleBankSelectors:
    def test_get_bank_by_id_returns_matching_bank(self):
        bank = BankFactory()

        assert get_bank_by_id(bank.id) == bank

    def test_get_bank_by_id_returns_none_for_unknown_id(self):
        assert get_bank_by_id(None) is None

    def test_get_bank_by_slug_returns_matching_bank_case_insensitively(self):
        bank = BankFactory()

        assert get_bank_by_slug(bank.slug.upper()) == bank

    def test_get_bank_by_slug_strips_whitespace(self):
        bank = BankFactory()

        assert get_bank_by_slug(f" {bank.slug} ") == bank

    @pytest.mark.parametrize("slug", ["", None])
    def test_get_bank_by_slug_returns_none_for_empty_input(self, slug):
        assert get_bank_by_slug(slug) is None

    def test_get_bank_by_code_returns_matching_bank(self):
        bank = BankFactory(country_code="NG", code="BANK-001")

        assert get_bank_by_code("NG", "BANK-001") == bank

    def test_get_bank_by_code_is_case_insensitive(self):
        bank = BankFactory(country_code="NG", code="BANK-001")

        assert get_bank_by_code("ng", "bank-001") == bank

    def test_get_bank_by_code_strips_whitespace(self):
        bank = BankFactory(country_code="NG", code="BANK-001")

        assert get_bank_by_code(" NG ", " BANK-001 ") == bank

    @pytest.mark.parametrize(
        ("country_code", "code"),
        [
            ("", "BANK-001"),
            ("NG", ""),
            (None, "BANK-001"),
            ("NG", None),
        ],
    )
    def test_get_bank_by_code_returns_none_for_empty_inputs(
        self,
        country_code,
        code,
    ):
        assert get_bank_by_code(country_code, code) is None

    def test_get_bank_by_swift_code_returns_matching_bank(self):
        bank = BankFactory(swift_code="ABNGNGLA")

        assert get_bank_by_swift_code("ABNGNGLA") == bank

    def test_get_bank_by_swift_code_is_case_insensitive(self):
        bank = BankFactory(swift_code="ABNGNGLA")

        assert get_bank_by_swift_code("abngngla") == bank

    def test_get_bank_by_swift_code_strips_whitespace(self):
        bank = BankFactory(swift_code="ABNGNGLA")

        assert get_bank_by_swift_code(" ABNGNGLA ") == bank

    @pytest.mark.parametrize("swift_code", ["", None])
    def test_get_bank_by_swift_code_returns_none_for_empty_input(
        self,
        swift_code,
    ):
        assert get_bank_by_swift_code(swift_code) is None

    def test_single_record_selectors_return_none_for_unknown_values(self):
        assert get_bank_by_slug("missing-bank") is None
        assert get_bank_by_code("NG", "MISSING") is None
        assert get_bank_by_swift_code("MISSING01") is None


class TestCountryAndTypeSelectors:
    def test_get_banks_by_country(self):
        matching = BankFactory(country_code="NG")
        BankFactory(country_code="GH")

        assert list(get_banks_by_country("NG")) == [matching]

    def test_get_banks_by_country_is_case_insensitive(self):
        bank = BankFactory(country_code="NG")

        assert list(get_banks_by_country("ng")) == [bank]

    def test_get_banks_by_type(self):
        matching = BankFactory(bank_type=Bank.BankType.MICROFINANCE)
        BankFactory(bank_type=Bank.BankType.COMMERCIAL)

        assert list(
            get_banks_by_type(Bank.BankType.MICROFINANCE)
        ) == [matching]

    def test_get_banks_by_type_can_filter_by_country(self):
        matching = BankFactory(
            bank_type=Bank.BankType.DIGITAL,
            country_code="NG",
        )
        BankFactory(
            bank_type=Bank.BankType.DIGITAL,
            country_code="GH",
        )

        assert list(
            get_banks_by_type(
                Bank.BankType.DIGITAL,
                country_code="NG",
            )
        ) == [matching]

    def test_get_banks_by_country_and_type(self):
        matching = BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.INVESTMENT,
        )
        BankFactory(
            country_code="NG",
            bank_type=Bank.BankType.COMMERCIAL,
        )
        BankFactory(
            country_code="GH",
            bank_type=Bank.BankType.INVESTMENT,
        )

        assert list(
            get_banks_by_country_and_type(
                "NG",
                Bank.BankType.INVESTMENT,
            )
        ) == [matching]


class TestStatusSelectors:
    def test_get_active_banks(self):
        active = BankFactory(is_active=True)
        BankFactory(is_active=False)

        assert list(get_active_banks()) == [active]

    def test_get_active_banks_can_filter_by_country(self):
        matching = BankFactory(is_active=True, country_code="NG")
        BankFactory(is_active=True, country_code="GH")
        BankFactory(is_active=False, country_code="NG")

        assert list(get_active_banks(country_code="NG")) == [matching]

    def test_get_inactive_banks(self):
        inactive = BankFactory(is_active=False)
        BankFactory(is_active=True)

        assert list(get_inactive_banks()) == [inactive]

    def test_get_inactive_banks_can_filter_by_country(self):
        matching = BankFactory(is_active=False, country_code="NG")
        BankFactory(is_active=False, country_code="GH")

        assert list(get_inactive_banks(country_code="NG")) == [matching]

    def test_get_verified_banks(self):
        verified = BankFactory(is_verified=True)
        BankFactory(is_verified=False)

        assert list(get_verified_banks()) == [verified]

    def test_get_verified_banks_can_filter_by_country(self):
        matching = BankFactory(is_verified=True, country_code="NG")
        BankFactory(is_verified=True, country_code="GH")

        assert list(get_verified_banks(country_code="NG")) == [matching]

    def test_get_unverified_banks(self):
        unverified = BankFactory(is_verified=False)
        BankFactory(is_verified=True)

        assert list(get_unverified_banks()) == [unverified]

    def test_get_unverified_banks_can_filter_by_country(self):
        matching = BankFactory(is_verified=False, country_code="NG")
        BankFactory(is_verified=False, country_code="GH")

        assert list(get_unverified_banks(country_code="NG")) == [matching]

    def test_get_available_banks(self):
        available = BankFactory(is_active=True, is_verified=True)
        BankFactory(is_active=True, is_verified=False)
        BankFactory(is_active=False, is_verified=True)
        BankFactory(is_active=False, is_verified=False)

        assert list(get_available_banks()) == [available]

    def test_get_available_banks_can_filter_by_country(self):
        matching = BankFactory(
            is_active=True,
            is_verified=True,
            country_code="NG",
        )
        BankFactory(
            is_active=True,
            is_verified=True,
            country_code="GH",
        )

        assert list(get_available_banks(country_code="NG")) == [matching]

    def test_get_unavailable_banks(self):
        unavailable_unverified = BankFactory(
            is_active=True,
            is_verified=False,
        )
        unavailable_inactive = BankFactory(
            is_active=False,
            is_verified=True,
        )
        unavailable_both = BankFactory(
            is_active=False,
            is_verified=False,
        )
        BankFactory(is_active=True, is_verified=True)

        assert set(get_unavailable_banks()) == {
            unavailable_unverified,
            unavailable_inactive,
            unavailable_both,
        }

    def test_get_unavailable_banks_can_filter_by_country(self):
        matching = BankFactory(
            is_active=False,
            is_verified=True,
            country_code="NG",
        )
        BankFactory(
            is_active=False,
            is_verified=True,
            country_code="GH",
        )

        assert list(
            get_unavailable_banks(country_code="NG")
        ) == [matching]


class TestTransferCapabilitySelectors:
    def test_get_banks_supporting_local_transfers(self):
        matching = BankFactory(supports_local_transfers=True)
        BankFactory(supports_local_transfers=False)

        assert list(get_banks_supporting_local_transfers()) == [matching]

    def test_local_transfer_selector_can_filter_by_country(self):
        matching = BankFactory(
            supports_local_transfers=True,
            country_code="NG",
        )
        BankFactory(
            supports_local_transfers=True,
            country_code="GH",
        )

        assert list(
            get_banks_supporting_local_transfers(country_code="NG")
        ) == [matching]

    def test_get_banks_supporting_international_transfers(self):
        matching = BankFactory(supports_international_transfers=True)
        BankFactory(supports_international_transfers=False)

        assert list(
            get_banks_supporting_international_transfers()
        ) == [matching]

    def test_international_transfer_selector_can_filter_by_country(self):
        matching = BankFactory(
            supports_international_transfers=True,
            country_code="NG",
        )
        BankFactory(
            supports_international_transfers=True,
            country_code="GH",
        )

        assert list(
            get_banks_supporting_international_transfers(
                country_code="NG"
            )
        ) == [matching]

    def test_get_banks_supporting_transfers_includes_either_capability(self):
        local_only = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )
        international_only = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=True,
        )
        both = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=True,
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )

        assert set(get_banks_supporting_transfers()) == {
            local_only,
            international_only,
            both,
        }

    def test_transfer_selector_can_filter_by_country(self):
        matching = BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
            country_code="NG",
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=True,
            country_code="GH",
        )

        assert list(
            get_banks_supporting_transfers(country_code="NG")
        ) == [matching]

    def test_get_banks_without_transfer_support(self):
        matching = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )
        BankFactory(
            supports_local_transfers=True,
            supports_international_transfers=False,
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=True,
        )

        assert list(get_banks_without_transfer_support()) == [matching]

    def test_without_transfer_selector_can_filter_by_country(self):
        matching = BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
            country_code="NG",
        )
        BankFactory(
            supports_local_transfers=False,
            supports_international_transfers=False,
            country_code="GH",
        )

        assert list(
            get_banks_without_transfer_support(country_code="NG")
        ) == [matching]

    def test_get_banks_by_routing_number(self):
        matching = BankFactory(routing_number="ROUTING-001")
        BankFactory(routing_number="ROUTING-002")

        assert list(
            get_banks_by_routing_number("ROUTING-001")
        ) == [matching]

    def test_get_banks_by_routing_number_is_case_insensitive(self):
        matching = BankFactory(routing_number="ROUTING-001")

        assert list(
            get_banks_by_routing_number("routing-001")
        ) == [matching]

    @pytest.mark.parametrize("routing_number", ["", None])
    def test_get_banks_by_routing_number_returns_empty_for_empty_input(
        self,
        routing_number,
    ):
        BankFactory(routing_number="ROUTING-001")

        assert not get_banks_by_routing_number(routing_number).exists()


class TestOrderingAndDateSelectors:
    def test_get_banks_ordered_for_display(self):
        first = BankFactory(name="Alpha Bank", display_order=1)
        second = BankFactory(name="Beta Bank", display_order=1)
        third = BankFactory(name="Gamma Bank", display_order=2)

        assert list(get_banks_ordered_for_display()) == [
            first,
            second,
            third,
        ]

    def test_get_banks_ordered_for_display_can_filter_by_country(self):
        matching = BankFactory(
            country_code="NG",
            display_order=1,
        )
        BankFactory(
            country_code="GH",
            display_order=0,
        )

        assert list(
            get_banks_ordered_for_display(country_code="NG")
        ) == [matching]

    def test_get_recent_banks_returns_recent_records(self):
        recent = BankFactory()
        old = BankFactory()

        Bank.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=45)
        )

        assert list(get_recent_banks(days=30)) == [recent]

    def test_get_recent_banks_can_filter_by_country(self):
        matching = BankFactory(country_code="NG")
        BankFactory(country_code="GH")

        assert list(
            get_recent_banks(days=30, country_code="NG")
        ) == [matching]

    def test_get_recent_banks_accepts_zero_days(self):
        bank = BankFactory()
        Bank.objects.filter(pk=bank.pk).update(
            created_at=timezone.now() + timedelta(seconds=1)
        )

        assert list(get_recent_banks(days=0)) == [bank]

    def test_get_recent_banks_rejects_negative_days(self):
        with pytest.raises(ValueError, match="days must be greater than or equal to zero"):
            get_recent_banks(days=-1)

    def test_get_banks_created_between_includes_range_boundaries(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=2)

        first = BankFactory()
        second = BankFactory()

        Bank.objects.filter(pk=first.pk).update(created_at=start)
        Bank.objects.filter(pk=second.pk).update(created_at=end)

        assert set(get_banks_created_between(start, end)) == {
            first,
            second,
        }

    def test_get_banks_created_between_excludes_outside_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=2)

        included = BankFactory()
        excluded_before = BankFactory()
        excluded_after = BankFactory()

        Bank.objects.filter(pk=included.pk).update(
            created_at=start + timedelta(hours=1)
        )
        Bank.objects.filter(pk=excluded_before.pk).update(
            created_at=start - timedelta(seconds=1)
        )
        Bank.objects.filter(pk=excluded_after.pk).update(
            created_at=end + timedelta(seconds=1)
        )

        assert list(get_banks_created_between(start, end)) == [included]

    def test_get_banks_created_between_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        with pytest.raises(ValueError, match="start must not be later than end"):
            get_banks_created_between(start, end)

    def test_get_banks_updated_between_includes_range_boundaries(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=2)

        first = BankFactory()
        second = BankFactory()

        Bank.objects.filter(pk=first.pk).update(updated_at=start)
        Bank.objects.filter(pk=second.pk).update(updated_at=end)

        assert set(get_banks_updated_between(start, end)) == {
            first,
            second,
        }

    def test_get_banks_updated_between_excludes_outside_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=2)

        included = BankFactory()
        excluded_before = BankFactory()
        excluded_after = BankFactory()

        Bank.objects.filter(pk=included.pk).update(
            updated_at=start + timedelta(hours=1)
        )
        Bank.objects.filter(pk=excluded_before.pk).update(
            updated_at=start - timedelta(seconds=1)
        )
        Bank.objects.filter(pk=excluded_after.pk).update(
            updated_at=end + timedelta(seconds=1)
        )

        assert list(get_banks_updated_between(start, end)) == [included]

    def test_get_banks_updated_between_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        with pytest.raises(ValueError, match="start must not be later than end"):
            get_banks_updated_between(start, end)


class TestBankCountSelector:
    def test_get_bank_count_returns_total_number_of_banks(self):
        BankFactory.create_batch(3)

        assert get_bank_count() == 3

    def test_get_bank_count_filters_by_country(self):
        BankFactory.create_batch(2, country_code="NG")
        BankFactory(country_code="GH")

        assert get_bank_count(country_code="NG") == 2

    def test_get_bank_count_filters_by_active_status(self):
        BankFactory.create_batch(2, is_active=True)
        BankFactory(is_active=False)

        assert get_bank_count(is_active=True) == 2

    def test_get_bank_count_filters_by_verified_status(self):
        BankFactory.create_batch(2, is_verified=True)
        BankFactory(is_verified=False)

        assert get_bank_count(is_verified=True) == 2

    def test_get_bank_count_combines_filters(self):
        BankFactory(
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        BankFactory(
            country_code="NG",
            is_active=True,
            is_verified=False,
        )
        BankFactory(
            country_code="NG",
            is_active=False,
            is_verified=True,
        )
        BankFactory(
            country_code="GH",
            is_active=True,
            is_verified=True,
        )

        assert get_bank_count(
            country_code="NG",
            is_active=True,
            is_verified=True,
        ) == 1

    def test_get_bank_count_treats_false_as_a_valid_filter(self):
        BankFactory(is_active=True)
        BankFactory(is_active=False)

        assert get_bank_count(is_active=False) == 1