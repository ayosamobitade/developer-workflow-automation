from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_type_selector import (
    filter_payment_provider_types,
    get_active_payment_provider_types,
    get_all_payment_provider_types,
    get_custom_payment_provider_types,
    get_inactive_payment_provider_types,
    get_payment_provider_type_by_code,
    get_payment_provider_type_by_code_or_name,
    get_payment_provider_type_by_id,
    get_payment_provider_type_by_name,
    get_payment_provider_type_by_value,
    get_payment_provider_type_choices,
    get_payment_provider_type_codes,
    get_payment_provider_type_count,
    get_payment_provider_type_ids,
    get_payment_provider_type_names,
    get_payment_provider_type_queryset,
    get_payment_provider_type_queryset_for_export,
    get_payment_provider_type_statistics,
    get_payment_provider_type_values,
    get_payment_provider_types_by_choice,
    get_payment_provider_types_by_choices,
    get_payment_provider_types_by_display_order_range,
    get_payment_provider_types_created_between,
    get_payment_provider_types_ordered_for_display,
    get_payment_provider_types_updated_since,
    get_system_payment_provider_types,
    payment_provider_type_exists,
    search_payment_provider_types,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderTypeBaseQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_type_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderType

    def test_returns_active_and_inactive_records(self):
        active = PaymentProviderTypeFactory()
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_type_queryset()

        assert active in results
        assert inactive in results

    def test_returns_all_records_without_implicit_filtering(self):
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)
        PaymentProviderTypeFactory(system=True)

        assert get_payment_provider_type_queryset().count() == 3


class TestGetAllPaymentProviderTypes:
    def test_excludes_inactive_records_by_default(self):
        active = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        results = get_all_payment_provider_types()

        assert list(results) == [active]

    def test_includes_inactive_records_when_requested(self):
        active = PaymentProviderTypeFactory()
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_all_payment_provider_types(include_inactive=True)

        assert set(results) == {active, inactive}

    def test_returns_queryset(self):
        assert isinstance(get_all_payment_provider_types(), QuerySet)

    def test_preserves_model_default_ordering(self):
        later = PaymentProviderTypeFactory(
            display_order=20,
            name="Later Provider Type",
        )
        second = PaymentProviderTypeFactory(
            display_order=10,
            name="Second Provider Type",
        )
        first = PaymentProviderTypeFactory(
            display_order=5,
            name="First Provider Type",
        )

        results = list(get_all_payment_provider_types())

        assert results == [first, second, later]


class TestPaymentProviderTypeLookups:
    def test_get_by_id_returns_matching_record(self):
        provider_type = PaymentProviderTypeFactory()

        result = get_payment_provider_type_by_id(provider_type.pk)

        assert result == provider_type

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = get_payment_provider_type_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_get_by_id_excludes_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory(inactive=True)

        assert get_payment_provider_type_by_id(provider_type.pk) is None

    def test_get_by_id_can_include_inactive_record(self):
        provider_type = PaymentProviderTypeFactory(inactive=True)

        result = get_payment_provider_type_by_id(
            provider_type.pk,
            include_inactive=True,
        )

        assert result == provider_type

    def test_get_by_code_is_case_insensitive(self):
        provider_type = PaymentProviderTypeFactory(code="FAST_GATEWAY")

        result = get_payment_provider_type_by_code("fast_gateway")

        assert result == provider_type

    def test_get_by_code_strips_surrounding_whitespace(self):
        provider_type = PaymentProviderTypeFactory(code="FAST_GATEWAY")

        result = get_payment_provider_type_by_code("  FAST_GATEWAY  ")

        assert result == provider_type

    def test_get_by_code_returns_none_for_empty_code(self):
        assert get_payment_provider_type_by_code("") is None
        assert get_payment_provider_type_by_code("   ") is None

    def test_get_by_code_returns_none_for_unknown_code(self):
        assert get_payment_provider_type_by_code("UNKNOWN_CODE") is None

    def test_get_by_code_excludes_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory(
            code="INACTIVE_GATEWAY",
            inactive=True,
        )

        assert get_payment_provider_type_by_code(
            provider_type.code
        ) is None

    def test_get_by_code_can_include_inactive_record(self):
        provider_type = PaymentProviderTypeFactory(
            code="INACTIVE_GATEWAY",
            inactive=True,
        )

        result = get_payment_provider_type_by_code(
            provider_type.code,
            include_inactive=True,
        )

        assert result == provider_type

    def test_get_by_name_is_case_insensitive(self):
        provider_type = PaymentProviderTypeFactory(
            name="Regional Payment Gateway"
        )

        result = get_payment_provider_type_by_name(
            "regional payment gateway"
        )

        assert result == provider_type

    def test_get_by_name_strips_surrounding_whitespace(self):
        provider_type = PaymentProviderTypeFactory(
            name="Regional Payment Gateway"
        )

        result = get_payment_provider_type_by_name(
            "  Regional Payment Gateway  "
        )

        assert result == provider_type

    def test_get_by_name_returns_none_for_empty_name(self):
        assert get_payment_provider_type_by_name("") is None
        assert get_payment_provider_type_by_name("   ") is None

    def test_get_by_name_returns_none_for_unknown_name(self):
        assert get_payment_provider_type_by_name("Unknown Type") is None

    def test_get_by_name_excludes_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory(
            name="Inactive Provider Type",
            inactive=True,
        )

        assert get_payment_provider_type_by_name(provider_type.name) is None

    def test_get_by_name_can_include_inactive_record(self):
        provider_type = PaymentProviderTypeFactory(
            name="Inactive Provider Type",
            inactive=True,
        )

        result = get_payment_provider_type_by_name(
            provider_type.name,
            include_inactive=True,
        )

        assert result == provider_type

    def test_get_by_value_returns_matching_classification(self):
        provider_type = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )

        result = get_payment_provider_type_by_value(
            PaymentProviderType.TypeChoices.BANK
        )

        assert result == provider_type

    def test_get_by_value_returns_none_for_empty_value(self):
        assert get_payment_provider_type_by_value("") is None

    def test_get_by_value_returns_none_for_unknown_value(self):
        assert get_payment_provider_type_by_value("UNKNOWN") is None

    def test_get_by_value_excludes_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        assert get_payment_provider_type_by_value(
            provider_type.type
        ) is None

    def test_get_by_value_can_include_inactive_record(self):
        provider_type = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        result = get_payment_provider_type_by_value(
            provider_type.type,
            include_inactive=True,
        )

        assert result == provider_type

    def test_get_by_code_or_name_prefers_code_match(self):
        provider_type = PaymentProviderTypeFactory(
            code="SHARED_IDENTIFIER",
            name="A Different Name",
        )

        result = get_payment_provider_type_by_code_or_name(
            "SHARED_IDENTIFIER"
        )

        assert result == provider_type

    def test_get_by_code_or_name_falls_back_to_name(self):
        provider_type = PaymentProviderTypeFactory(
            code="UNRELATED_CODE",
            name="Regional Acquirer",
        )

        result = get_payment_provider_type_by_code_or_name(
            "Regional Acquirer"
        )

        assert result == provider_type

    def test_get_by_code_or_name_is_case_insensitive(self):
        provider_type = PaymentProviderTypeFactory(
            code="DIGITAL_WALLET",
            name="Digital Wallet",
        )

        result = get_payment_provider_type_by_code_or_name(
            "digital_wallet"
        )

        assert result == provider_type

    def test_get_by_code_or_name_returns_none_for_empty_identifier(self):
        assert get_payment_provider_type_by_code_or_name("") is None

    def test_get_by_code_or_name_returns_none_for_unknown_identifier(self):
        assert get_payment_provider_type_by_code_or_name(
            "NOT_FOUND"
        ) is None

    def test_get_by_code_or_name_excludes_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory(
            code="INACTIVE_IDENTIFIER",
            inactive=True,
        )

        assert get_payment_provider_type_by_code_or_name(
            provider_type.code
        ) is None

    def test_get_by_code_or_name_can_include_inactive_record(self):
        provider_type = PaymentProviderTypeFactory(
            code="INACTIVE_IDENTIFIER",
            inactive=True,
        )

        result = get_payment_provider_type_by_code_or_name(
            provider_type.code,
            include_inactive=True,
        )

        assert result == provider_type


class TestPaymentProviderTypeActiveAndClassificationSelectors:
    def test_get_active_returns_only_active_records(self):
        active = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        results = get_active_payment_provider_types()

        assert list(results) == [active]

    def test_get_inactive_returns_only_inactive_records(self):
        inactive = PaymentProviderTypeFactory(inactive=True)
        PaymentProviderTypeFactory()

        results = get_inactive_payment_provider_types()

        assert list(results) == [inactive]

    def test_get_system_returns_active_system_records_by_default(self):
        system = PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory(inactive_system=True)
        PaymentProviderTypeFactory()

        results = get_system_payment_provider_types()

        assert list(results) == [system]

    def test_get_system_can_include_inactive_records(self):
        active_system = PaymentProviderTypeFactory(system=True)
        inactive_system = PaymentProviderTypeFactory(inactive_system=True)
        PaymentProviderTypeFactory()

        results = get_system_payment_provider_types(
            include_inactive=True
        )

        assert set(results) == {active_system, inactive_system}

    def test_get_custom_returns_active_custom_records_by_default(self):
        custom = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory(inactive=True)

        results = get_custom_payment_provider_types()

        assert list(results) == [custom]

    def test_get_custom_can_include_inactive_records(self):
        active_custom = PaymentProviderTypeFactory()
        inactive_custom = PaymentProviderTypeFactory(inactive=True)
        PaymentProviderTypeFactory(system=True)

        results = get_custom_payment_provider_types(
            include_inactive=True
        )

        assert set(results) == {active_custom, inactive_custom}

    def test_active_selector_returns_queryset(self):
        assert isinstance(get_active_payment_provider_types(), QuerySet)

    def test_inactive_selector_returns_queryset(self):
        assert isinstance(get_inactive_payment_provider_types(), QuerySet)


class TestSearchPaymentProviderTypes:
    def test_search_matches_code(self):
        matching = PaymentProviderTypeFactory(
            code="GLOBAL_GATEWAY",
            name="Unrelated Name",
        )
        PaymentProviderTypeFactory(
            code="LOCAL_BANK",
            name="Local Bank",
        )

        results = search_payment_provider_types("GLOBAL_GATEWAY")

        assert list(results) == [matching]

    def test_search_matches_name(self):
        matching = PaymentProviderTypeFactory(
            name="International Wallet"
        )
        PaymentProviderTypeFactory(name="Local Acquirer")

        results = search_payment_provider_types("International")

        assert list(results) == [matching]

    def test_search_matches_description(self):
        matching = PaymentProviderTypeFactory(
            description="Supports cross-border settlement services."
        )
        PaymentProviderTypeFactory(
            description="Domestic banking services."
        )

        results = search_payment_provider_types("cross-border")

        assert list(results) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentProviderTypeFactory(
            name="International Payment Gateway"
        )

        results = search_payment_provider_types("INTERNATIONAL PAYMENT")

        assert list(results) == [matching]

    def test_search_strips_search_term_whitespace(self):
        matching = PaymentProviderTypeFactory(
            name="International Payment Gateway"
        )

        results = search_payment_provider_types("  International  ")

        assert list(results) == [matching]

    @pytest.mark.parametrize("search_term", ["", " ", "   "])
    def test_empty_search_term_returns_empty_queryset(self, search_term):
        PaymentProviderTypeFactory()

        results = search_payment_provider_types(search_term)

        assert results.count() == 0

    def test_search_excludes_inactive_records_by_default(self):
        PaymentProviderTypeFactory(
            name="Inactive International Gateway",
            inactive=True,
        )

        results = search_payment_provider_types("International")

        assert results.count() == 0

    def test_search_can_include_inactive_records(self):
        inactive = PaymentProviderTypeFactory(
            name="Inactive International Gateway",
            inactive=True,
        )

        results = search_payment_provider_types(
            "International",
            include_inactive=True,
        )

        assert list(results) == [inactive]

    def test_search_can_filter_system_records(self):
        system = PaymentProviderTypeFactory(
            name="System International Gateway",
            system=True,
        )
        PaymentProviderTypeFactory(
            name="Custom International Gateway",
            is_system=False,
        )

        results = search_payment_provider_types(
            "International",
            is_system=True,
        )

        assert list(results) == [system]

    def test_search_can_filter_custom_records(self):
        custom = PaymentProviderTypeFactory(
            name="Custom International Gateway",
            is_system=False,
        )
        PaymentProviderTypeFactory(
            name="System International Gateway",
            system=True,
        )

        results = search_payment_provider_types(
            "International",
            is_system=False,
        )

        assert list(results) == [custom]

    def test_search_can_combine_inactive_and_system_filters(self):
        inactive_system = PaymentProviderTypeFactory(
            name="Inactive System Gateway",
            inactive_system=True,
        )
        PaymentProviderTypeFactory(
            name="Active System Gateway",
            system=True,
        )

        results = search_payment_provider_types(
            "System Gateway",
            include_inactive=True,
            is_system=True,
        )

        assert set(results) == {
            inactive_system,
            PaymentProviderType.objects.get(
                name="Active System Gateway"
            ),
        }


class TestFilterPaymentProviderTypes:
    def test_filter_by_code_is_case_insensitive(self):
        matching = PaymentProviderTypeFactory(code="FILTER_GATEWAY")
        PaymentProviderTypeFactory(code="OTHER_GATEWAY")

        results = filter_payment_provider_types(code="filter_gateway")

        assert list(results) == [matching]

    def test_filter_by_code_strips_whitespace(self):
        matching = PaymentProviderTypeFactory(code="FILTER_GATEWAY")

        results = filter_payment_provider_types(code=" FILTER_GATEWAY ")

        assert list(results) == [matching]

    def test_filter_by_name_uses_partial_matching(self):
        matching = PaymentProviderTypeFactory(
            name="International Payment Gateway"
        )
        PaymentProviderTypeFactory(name="Domestic Acquirer")

        results = filter_payment_provider_types(name="Payment Gateway")

        assert list(results) == [matching]

    def test_filter_by_type(self):
        matching = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER
        )

        results = filter_payment_provider_types(
            type=PaymentProviderType.TypeChoices.BANK
        )

        assert list(results) == [matching]

    def test_filter_by_search_matches_supported_text_fields(self):
        matching = PaymentProviderTypeFactory(
            name="Cross Border Gateway",
            description="Processes international payments.",
        )
        PaymentProviderTypeFactory(name="Domestic Bank")

        results = filter_payment_provider_types(search="international")

        assert list(results) == [matching]

    def test_filter_by_active_state(self):
        active = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        results = filter_payment_provider_types(is_active=True)

        assert list(results) == [active]

    def test_filter_by_inactive_state(self):
        inactive = PaymentProviderTypeFactory(inactive=True)
        PaymentProviderTypeFactory()

        results = filter_payment_provider_types(is_active=False)

        assert list(results) == [inactive]

    def test_filter_by_system_state(self):
        system = PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory()

        results = filter_payment_provider_types(is_system=True)

        assert list(results) == [system]

    def test_filter_by_custom_state(self):
        custom = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(system=True)

        results = filter_payment_provider_types(is_system=False)

        assert list(results) == [custom]

    def test_filter_by_exact_display_order(self):
        matching = PaymentProviderTypeFactory(display_order=10)
        PaymentProviderTypeFactory(display_order=20)

        results = filter_payment_provider_types(display_order=10)

        assert list(results) == [matching]

    def test_filter_by_minimum_display_order(self):
        matching = PaymentProviderTypeFactory(display_order=20)
        PaymentProviderTypeFactory(display_order=5)

        results = filter_payment_provider_types(display_order_min=10)

        assert list(results) == [matching]

    def test_filter_by_maximum_display_order(self):
        matching = PaymentProviderTypeFactory(display_order=5)
        PaymentProviderTypeFactory(display_order=20)

        results = filter_payment_provider_types(display_order_max=10)

        assert list(results) == [matching]

    def test_filter_by_display_order_range(self):
        lower = PaymentProviderTypeFactory(display_order=10)
        middle = PaymentProviderTypeFactory(display_order=15)
        PaymentProviderTypeFactory(display_order=25)

        results = filter_payment_provider_types(
            display_order_min=10,
            display_order_max=20,
        )

        assert set(results) == {lower, middle}

    def test_filter_by_created_after(self):
        earlier = PaymentProviderTypeFactory()
        later = PaymentProviderTypeFactory()

        results = filter_payment_provider_types(
            created_after=later.created_at,
        )

        assert later in results
        assert earlier not in results

    def test_filter_by_created_before(self):
        earlier = PaymentProviderTypeFactory()
        later = PaymentProviderTypeFactory()

        results = filter_payment_provider_types(
            created_before=earlier.created_at,
        )

        assert earlier in results
        assert later not in results

    def test_filter_by_updated_after(self):
        earlier = PaymentProviderTypeFactory()
        later = PaymentProviderTypeFactory()

        results = filter_payment_provider_types(
            updated_after=later.updated_at,
        )

        assert later in results
        assert earlier not in results

    def test_filter_by_updated_before(self):
        earlier = PaymentProviderTypeFactory()
        later = PaymentProviderTypeFactory()

        results = filter_payment_provider_types(
            updated_before=earlier.updated_at,
        )

        assert earlier in results
        assert later not in results

    def test_multiple_filters_are_combined(self):
        matching = PaymentProviderTypeFactory(
            code="MATCHING_GATEWAY",
            name="Matching Gateway",
            is_active=True,
            is_system=True,
            display_order=10,
        )
        PaymentProviderTypeFactory(
            code="OTHER_GATEWAY",
            name="Matching Gateway Alternative",
            is_active=True,
            is_system=True,
            display_order=20,
        )
        PaymentProviderTypeFactory(
            code="INACTIVE_GATEWAY",
            name="Matching Gateway Inactive",
            inactive_system=True,
            display_order=10,
        )

        results = filter_payment_provider_types(
            search="Matching",
            is_active=True,
            is_system=True,
            display_order=10,
        )

        assert list(results) == [matching]

    def test_empty_filters_return_all_records(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory(inactive=True)

        results = filter_payment_provider_types()

        assert set(results) == {first, second}

    def test_filter_returns_queryset(self):
        assert isinstance(filter_payment_provider_types(), QuerySet)


class TestPaymentProviderTypeChoiceSelectors:
    def test_get_by_choice_returns_matching_active_record(self):
        provider_type = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )

        results = get_payment_provider_types_by_choice(
            PaymentProviderType.TypeChoices.BANK
        )

        assert list(results) == [provider_type]

    def test_get_by_choice_excludes_inactive_by_default(self):
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        results = get_payment_provider_types_by_choice(
            PaymentProviderType.TypeChoices.BANK
        )

        assert results.count() == 0

    def test_get_by_choice_can_include_inactive_records(self):
        inactive = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        results = get_payment_provider_types_by_choice(
            PaymentProviderType.TypeChoices.BANK,
            include_inactive=True,
        )

        assert list(results) == [inactive]

    def test_get_by_choice_returns_empty_queryset_for_empty_value(self):
        results = get_payment_provider_types_by_choice("")

        assert isinstance(results, QuerySet)
        assert results.count() == 0

    def test_get_by_choices_returns_all_matching_active_records(self):
        bank = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )
        acquirer = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER
        )
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.DIGITAL_WALLET
        )

        results = get_payment_provider_types_by_choices(
            [
                PaymentProviderType.TypeChoices.BANK,
                PaymentProviderType.TypeChoices.ACQUIRER,
            ]
        )

        assert set(results) == {bank, acquirer}

    def test_get_by_choices_excludes_inactive_by_default(self):
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        results = get_payment_provider_types_by_choices(
            [PaymentProviderType.TypeChoices.BANK]
        )

        assert results.count() == 0

    def test_get_by_choices_can_include_inactive_records(self):
        inactive = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            inactive=True,
        )

        results = get_payment_provider_types_by_choices(
            [PaymentProviderType.TypeChoices.BANK],
            include_inactive=True,
        )

        assert list(results) == [inactive]

    def test_get_by_choices_returns_empty_queryset_for_empty_values(self):
        results = get_payment_provider_types_by_choices([])

        assert isinstance(results, QuerySet)
        assert results.count() == 0

    def test_get_by_choices_returns_empty_queryset_for_none(self):
        results = get_payment_provider_types_by_choices(None)

        assert results.count() == 0


class TestPaymentProviderTypeCountsAndStatistics:
    def test_count_excludes_inactive_by_default(self):
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        assert get_payment_provider_type_count() == 2

    def test_count_can_include_inactive_records(self):
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        assert get_payment_provider_type_count(
            include_inactive=True
        ) == 2

    def test_count_can_filter_system_records(self):
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive_system=True)

        assert get_payment_provider_type_count(is_system=True) == 1

    def test_count_can_filter_custom_records(self):
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        assert get_payment_provider_type_count(is_system=False) == 1

    def test_count_can_include_inactive_system_records(self):
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory(inactive_system=True)

        assert get_payment_provider_type_count(
            include_inactive=True,
            is_system=True,
        ) == 2

    def test_count_returns_zero_when_no_records_match(self):
        assert get_payment_provider_type_count() == 0

    def test_statistics_exclude_inactive_records_by_default(self):
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        statistics = get_payment_provider_type_statistics()

        assert statistics == {
            "total": 2,
            "active": 2,
            "inactive": 0,
            "system": 1,
            "custom": 1,
        }

    def test_statistics_can_include_inactive_records(self):
        PaymentProviderTypeFactory(system=True)
        PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)
        PaymentProviderTypeFactory(inactive_system=True)

        statistics = get_payment_provider_type_statistics(
            include_inactive=True
        )

        assert statistics == {
            "total": 4,
            "active": 2,
            "inactive": 2,
            "system": 2,
            "custom": 2,
        }

    def test_statistics_for_empty_queryset(self):
        statistics = get_payment_provider_type_statistics()

        assert statistics == {
            "total": 0,
            "active": 0,
            "inactive": 0,
            "system": 0,
            "custom": 0,
        }


class TestPaymentProviderTypeExistence:
    def test_exists_by_primary_key(self):
        provider_type = PaymentProviderTypeFactory()

        assert payment_provider_type_exists(
            type_id=provider_type.pk
        ) is True

    def test_exists_by_code_is_case_insensitive(self):
        provider_type = PaymentProviderTypeFactory(code="EXISTING_GATEWAY")

        assert payment_provider_type_exists(
            code="existing_gateway"
        ) is True

    def test_exists_by_name_is_case_insensitive(self):
        provider_type = PaymentProviderTypeFactory(
            name="Existing Provider Type"
        )

        assert payment_provider_type_exists(
            name="existing provider type"
        ) is True

    def test_exists_by_classification_value(self):
        provider_type = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )

        assert payment_provider_type_exists(
            type=provider_type.type
        ) is True

    def test_returns_false_for_unknown_identifier(self):
        assert payment_provider_type_exists(
            code="UNKNOWN_CODE"
        ) is False

    def test_returns_false_when_no_identifiers_are_supplied(self):
        assert payment_provider_type_exists() is False

    def test_multiple_identifiers_are_combined_with_and(self):
        provider_type = PaymentProviderTypeFactory(
            code="COMBINED_IDENTIFIER",
            name="Combined Provider",
        )

        assert payment_provider_type_exists(
            code=provider_type.code,
            name=provider_type.name,
        ) is True

        assert payment_provider_type_exists(
            code=provider_type.code,
            name="Different Name",
        ) is False

    def test_inactive_records_are_included_in_existence_checks(self):
        provider_type = PaymentProviderTypeFactory(
            code="INACTIVE_EXISTING",
            inactive=True,
        )

        assert payment_provider_type_exists(
            code=provider_type.code
        ) is True


class TestPaymentProviderTypeValueSelectors:
    def test_get_codes_returns_active_codes_sorted_alphabetically(self):
        second = PaymentProviderTypeFactory(code="ZULU_CODE")
        first = PaymentProviderTypeFactory(code="ALPHA_CODE")
        PaymentProviderTypeFactory(code="INACTIVE_CODE", inactive=True)

        results = get_payment_provider_type_codes()

        assert results == [first.code, second.code]

    def test_get_codes_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(code="ACTIVE_CODE")
        inactive = PaymentProviderTypeFactory(
            code="INACTIVE_CODE",
            inactive=True,
        )

        results = get_payment_provider_type_codes(include_inactive=True)

        assert set(results) == {active.code, inactive.code}

    def test_get_names_returns_active_names_sorted_alphabetically(self):
        second = PaymentProviderTypeFactory(name="Zulu Provider")
        first = PaymentProviderTypeFactory(name="Alpha Provider")
        PaymentProviderTypeFactory(
            name="Inactive Provider",
            inactive=True,
        )

        results = get_payment_provider_type_names()

        assert results == [first.name, second.name]

    def test_get_names_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(name="Active Provider")
        inactive = PaymentProviderTypeFactory(
            name="Inactive Provider",
            inactive=True,
        )

        results = get_payment_provider_type_names(include_inactive=True)

        assert set(results) == {active.name, inactive.name}

    def test_get_values_returns_active_classification_values(self):
        bank = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )
        acquirer = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER
        )
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.DIGITAL_WALLET,
            inactive=True,
        )

        results = get_payment_provider_type_values()

        assert results == sorted([bank.type, acquirer.type])

    def test_get_values_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK
        )
        inactive = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER,
            inactive=True,
        )

        results = get_payment_provider_type_values(
            include_inactive=True
        )

        assert set(results) == {active.type, inactive.type}

    def test_get_codes_returns_empty_list_when_no_records_exist(self):
        assert get_payment_provider_type_codes() == []

    def test_get_names_returns_empty_list_when_no_records_exist(self):
        assert get_payment_provider_type_names() == []

    def test_get_values_returns_empty_list_when_no_records_exist(self):
        assert get_payment_provider_type_values() == []


class TestPaymentProviderTypeExportAndDisplaySelectors:
    def test_export_queryset_excludes_inactive_by_default(self):
        active = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_type_queryset_for_export()

        assert list(results) == [active]

    def test_export_queryset_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory()
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_type_queryset_for_export(
            include_inactive=True
        )

        assert set(results) == {active, inactive}

    def test_export_queryset_is_ordered_by_display_order_and_name(self):
        later = PaymentProviderTypeFactory(
            display_order=10,
            name="Later Provider",
        )
        second = PaymentProviderTypeFactory(
            display_order=5,
            name="Zulu Provider",
        )
        first = PaymentProviderTypeFactory(
            display_order=5,
            name="Alpha Provider",
        )

        results = list(get_payment_provider_type_queryset_for_export())

        assert results == [first, second, later]

    def test_export_queryset_returns_queryset(self):
        assert isinstance(
            get_payment_provider_type_queryset_for_export(),
            QuerySet,
        )

    def test_ordered_for_display_uses_display_order_and_name(self):
        later = PaymentProviderTypeFactory(
            display_order=20,
            name="Later Provider",
        )
        second = PaymentProviderTypeFactory(
            display_order=10,
            name="Zulu Provider",
        )
        first = PaymentProviderTypeFactory(
            display_order=10,
            name="Alpha Provider",
        )

        results = list(get_payment_provider_types_ordered_for_display())

        assert results == [first, second, later]

    def test_ordered_for_display_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(display_order=1)
        inactive = PaymentProviderTypeFactory(
            display_order=2,
            inactive=True,
        )

        results = get_payment_provider_types_ordered_for_display(
            include_inactive=True
        )

        assert list(results) == [active, inactive]

    def test_display_order_range_includes_both_boundaries(self):
        lower = PaymentProviderTypeFactory(display_order=10)
        middle = PaymentProviderTypeFactory(display_order=15)
        upper = PaymentProviderTypeFactory(display_order=20)
        PaymentProviderTypeFactory(display_order=21)

        results = get_payment_provider_types_by_display_order_range(
            minimum=10,
            maximum=20,
        )

        assert set(results) == {lower, middle, upper}

    def test_display_order_range_excludes_inactive_by_default(self):
        PaymentProviderTypeFactory(
            display_order=10,
            inactive=True,
        )

        results = get_payment_provider_types_by_display_order_range(
            minimum=0,
            maximum=20,
        )

        assert results.count() == 0

    def test_display_order_range_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(display_order=10)
        inactive = PaymentProviderTypeFactory(
            display_order=15,
            inactive=True,
        )

        results = get_payment_provider_types_by_display_order_range(
            minimum=0,
            maximum=20,
            include_inactive=True,
        )

        assert set(results) == {active, inactive}

    def test_display_order_range_returns_empty_queryset_when_no_match(self):
        PaymentProviderTypeFactory(display_order=50)

        results = get_payment_provider_types_by_display_order_range(
            minimum=0,
            maximum=10,
        )

        assert results.count() == 0


class TestPaymentProviderTypeDateSelectors:
    def test_created_between_includes_records_within_range(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory()
        outside = PaymentProviderTypeFactory()

        start = first.created_at - timedelta(seconds=1)
        end = second.created_at + timedelta(seconds=1)

        results = get_payment_provider_types_created_between(start, end)

        assert first in results
        assert second in results
        assert outside in results

    def test_created_between_excludes_inactive_by_default(self):
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_types_created_between(
            inactive.created_at - timedelta(seconds=1),
            inactive.created_at + timedelta(seconds=1),
        )

        assert inactive not in results

    def test_created_between_can_include_inactive_records(self):
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_types_created_between(
            inactive.created_at - timedelta(seconds=1),
            inactive.created_at + timedelta(seconds=1),
            include_inactive=True,
        )

        assert list(results) == [inactive]

    def test_created_between_returns_empty_queryset_for_unmatched_range(self):
        provider_type = PaymentProviderTypeFactory()
        future = timezone.now() + timedelta(days=10)

        results = get_payment_provider_types_created_between(
            future,
            future + timedelta(days=1),
        )

        assert provider_type not in results

    def test_updated_since_returns_recently_updated_active_records(self):
        provider_type = PaymentProviderTypeFactory()
        timestamp = provider_type.updated_at - timedelta(seconds=1)

        results = get_payment_provider_types_updated_since(timestamp)

        assert provider_type in results

    def test_updated_since_excludes_records_older_than_timestamp(self):
        provider_type = PaymentProviderTypeFactory()
        timestamp = provider_type.updated_at + timedelta(days=1)

        results = get_payment_provider_types_updated_since(timestamp)

        assert provider_type not in results

    def test_updated_since_uses_current_time_when_timestamp_is_none(self):
        provider_type = PaymentProviderTypeFactory()

        results = get_payment_provider_types_updated_since()

        assert provider_type not in results

    def test_updated_since_can_include_inactive_records(self):
        inactive = PaymentProviderTypeFactory(inactive=True)
        timestamp = inactive.updated_at - timedelta(seconds=1)

        results = get_payment_provider_types_updated_since(
            timestamp,
            include_inactive=True,
        )

        assert inactive in results

    def test_updated_since_excludes_inactive_records_by_default(self):
        inactive = PaymentProviderTypeFactory(inactive=True)
        timestamp = inactive.updated_at - timedelta(seconds=1)

        results = get_payment_provider_types_updated_since(timestamp)

        assert inactive not in results


class TestPaymentProviderTypeSelectorQuerysets:
    def test_selectors_are_lazy_until_evaluated(self):
        queryset = get_all_payment_provider_types()

        assert isinstance(queryset, QuerySet)

    def test_search_returns_queryset(self):
        assert isinstance(search_payment_provider_types("gateway"), QuerySet)

    def test_filter_returns_queryset(self):
        assert isinstance(filter_payment_provider_types(), QuerySet)

    def test_choice_selector_returns_queryset(self):
        assert isinstance(
            get_payment_provider_types_by_choice(
                PaymentProviderType.TypeChoices.BANK
            ),
            QuerySet,
        )

    def test_multiple_choice_selector_returns_queryset(self):
        assert isinstance(
            get_payment_provider_types_by_choices(
                [PaymentProviderType.TypeChoices.BANK]
            ),
            QuerySet,
        )

    def test_display_order_range_selector_returns_queryset(self):
        assert isinstance(
            get_payment_provider_types_by_display_order_range(0, 10),
            QuerySet,
        )

    def test_created_between_selector_returns_queryset(self):
        now = timezone.now()

        assert isinstance(
            get_payment_provider_types_created_between(
                now - timedelta(days=1),
                now + timedelta(days=1),
            ),
            QuerySet,
        )

    def test_updated_since_selector_returns_queryset(self):
        assert isinstance(
            get_payment_provider_types_updated_since(),
            QuerySet,
        )


class TestPaymentProviderTypeChoiceAndIdentifierLists:
    def test_get_choices_returns_type_and_name_pairs(self):
        bank = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            name="Banking Institution",
            display_order=1,
        )
        acquirer = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER,
            name="Acquiring Institution",
            display_order=2,
        )

        results = get_payment_provider_type_choices()

        assert results == [
            (bank.type, bank.name),
            (acquirer.type, acquirer.name),
        ]

    def test_get_choices_excludes_inactive_records_by_default(self):
        active = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            name="Active Bank",
        )
        PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER,
            name="Inactive Acquirer",
            inactive=True,
        )

        results = get_payment_provider_type_choices()

        assert results == [(active.type, active.name)]

    def test_get_choices_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.BANK,
            name="Active Bank",
        )
        inactive = PaymentProviderTypeFactory(
            type=PaymentProviderType.TypeChoices.ACQUIRER,
            name="Inactive Acquirer",
            inactive=True,
        )

        results = get_payment_provider_type_choices(
            include_inactive=True
        )

        assert set(results) == {
            (active.type, active.name),
            (inactive.type, inactive.name),
        }

    def test_get_choices_returns_empty_list_when_no_records_exist(self):
        assert get_payment_provider_type_choices() == []

    def test_get_ids_returns_active_primary_keys(self):
        first = PaymentProviderTypeFactory()
        second = PaymentProviderTypeFactory()
        PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_type_ids()

        assert set(results) == {first.pk, second.pk}

    def test_get_ids_can_include_inactive_records(self):
        active = PaymentProviderTypeFactory()
        inactive = PaymentProviderTypeFactory(inactive=True)

        results = get_payment_provider_type_ids(include_inactive=True)

        assert set(results) == {active.pk, inactive.pk}

    def test_get_ids_returns_empty_list_when_no_records_exist(self):
        assert get_payment_provider_type_ids() == []