import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.finance.payment_providers.models.core_provider.payment_provider_category import (
    PaymentProviderCategory,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_category_selector import (
    filter_payment_provider_categories,
    get_active_payment_provider_categories,
    get_active_payment_provider_category_provider_count,
    get_all_payment_provider_categories,
    get_custom_payment_provider_categories,
    get_inactive_payment_provider_categories,
    get_payment_provider_categories_for_provider,
    get_payment_provider_categories_with_active_providers,
    get_payment_provider_categories_with_providers,
    get_payment_provider_categories_without_active_providers,
    get_payment_provider_categories_without_providers,
    get_payment_provider_category_by_code,
    get_payment_provider_category_by_id,
    get_payment_provider_category_by_name,
    get_payment_provider_category_codes,
    get_payment_provider_category_count,
    get_payment_provider_category_names,
    get_payment_provider_category_provider_count,
    get_payment_provider_category_queryset,
    get_payment_provider_category_queryset_for_export,
    get_system_payment_provider_categories,
    payment_provider_category_exists,
    payment_provider_category_has_active_providers,
    payment_provider_category_has_providers,
    search_payment_provider_categories,
)
from core.finance.payment_providers.tests.factories.payment_provider_category_factory import (
    PaymentProviderCategoryFactory,
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderCategoryQueryset:
    def test_returns_category_queryset(self):
        queryset = get_payment_provider_category_queryset()

        assert queryset.model is PaymentProviderCategory

    def test_returns_all_categories(self):
        categories = PaymentProviderCategoryFactory.create_batch(3)

        result = get_payment_provider_category_queryset()

        assert set(result) == set(categories)

    def test_does_not_prefetch_providers_by_default(self):
        queryset = get_payment_provider_category_queryset()

        assert not queryset._prefetch_related_lookups

    def test_prefetches_providers_when_requested(self):
        queryset = get_payment_provider_category_queryset(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_does_not_annotate_provider_counts_by_default(self):
        category = PaymentProviderCategoryFactory()

        result = get_payment_provider_category_queryset().get(pk=category.pk)

        assert not hasattr(result, "annotated_provider_count")
        assert not hasattr(result, "annotated_active_provider_count")

    def test_annotates_provider_counts_when_requested(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
            PaymentProviderFactory(is_active=False, is_enabled=True),
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        result = get_payment_provider_category_queryset(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 3
        assert result.annotated_active_provider_count == 1

    def test_count_annotations_are_zero_for_category_without_providers(self):
        category = PaymentProviderCategoryFactory()

        result = get_payment_provider_category_queryset(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 0
        assert result.annotated_active_provider_count == 0

    def test_combines_provider_prefetch_and_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_payment_provider_category_queryset(
            include_providers=True,
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert "providers" in result._prefetched_objects_cache
        assert result.annotated_provider_count == 1


class TestGetAllPaymentProviderCategories:
    def test_returns_only_active_categories_by_default(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        result = get_all_payment_provider_categories()

        assert list(result) == [active]

    def test_includes_inactive_categories_when_requested(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        inactive = PaymentProviderCategoryFactory(is_active=False)

        result = get_all_payment_provider_categories(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_supports_provider_prefetch(self):
        queryset = get_all_payment_provider_categories(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_supports_provider_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_all_payment_provider_categories(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 1


class TestPaymentProviderCategoryLookups:
    def test_gets_category_by_id(self):
        category = PaymentProviderCategoryFactory()

        result = get_payment_provider_category_by_id(category.pk)

        assert result == category

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_category_by_id(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_gets_category_by_code(self):
        category = PaymentProviderCategoryFactory(code="mobile-money")

        result = get_payment_provider_category_by_code("mobile-money")

        assert result == category

    def test_code_lookup_is_case_insensitive(self):
        category = PaymentProviderCategoryFactory(code="mobile-money")

        result = get_payment_provider_category_by_code("MOBILE-MONEY")

        assert result == category

    def test_code_lookup_strips_surrounding_whitespace(self):
        category = PaymentProviderCategoryFactory(code="mobile-money")

        result = get_payment_provider_category_by_code("  mobile-money  ")

        assert result == category

    def test_code_lookup_excludes_inactive_categories_by_default(self):
        category = PaymentProviderCategoryFactory(
            code="inactive-category",
            is_active=False,
        )

        result = get_payment_provider_category_by_code(category.code)

        assert result is None

    def test_code_lookup_can_include_inactive_categories(self):
        category = PaymentProviderCategoryFactory(
            code="inactive-category",
            is_active=False,
        )

        result = get_payment_provider_category_by_code(
            category.code,
            include_inactive=True,
        )

        assert result == category

    def test_returns_none_for_unknown_code(self):
        assert get_payment_provider_category_by_code("unknown-code") is None

    def test_gets_category_by_name(self):
        category = PaymentProviderCategoryFactory(name="Mobile Money")

        result = get_payment_provider_category_by_name("Mobile Money")

        assert result == category

    def test_name_lookup_is_case_insensitive(self):
        category = PaymentProviderCategoryFactory(name="Mobile Money")

        result = get_payment_provider_category_by_name("MOBILE MONEY")

        assert result == category

    def test_name_lookup_strips_surrounding_whitespace(self):
        category = PaymentProviderCategoryFactory(name="Mobile Money")

        result = get_payment_provider_category_by_name("  Mobile Money  ")

        assert result == category

    def test_name_lookup_excludes_inactive_categories_by_default(self):
        category = PaymentProviderCategoryFactory(
            name="Inactive Category",
            is_active=False,
        )

        result = get_payment_provider_category_by_name(category.name)

        assert result is None

    def test_name_lookup_can_include_inactive_categories(self):
        category = PaymentProviderCategoryFactory(
            name="Inactive Category",
            is_active=False,
        )

        result = get_payment_provider_category_by_name(
            category.name,
            include_inactive=True,
        )

        assert result == category

    def test_returns_none_for_unknown_name(self):
        assert get_payment_provider_category_by_name("Unknown Category") is None

    def test_id_lookup_can_prefetch_providers(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_payment_provider_category_by_id(
            category.pk,
            include_providers=True,
        )

        assert "providers" in result._prefetched_objects_cache

        with CaptureQueriesContext(connection) as queries:
            providers = list(result.providers.all())

        assert len(queries) == 0
        assert len(providers) == 1

    def test_code_lookup_can_prefetch_providers(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_payment_provider_category_by_code(
            category.code,
            include_providers=True,
        )

        assert "providers" in result._prefetched_objects_cache

    def test_name_lookup_can_prefetch_providers(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_payment_provider_category_by_name(
            category.name,
            include_providers=True,
        )

        assert "providers" in result._prefetched_objects_cache


class TestPaymentProviderCategoryStatusSelectors:
    def test_gets_active_categories(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        result = get_active_payment_provider_categories()

        assert list(result) == [active]

    def test_gets_inactive_categories(self):
        inactive = PaymentProviderCategoryFactory(is_active=False)
        PaymentProviderCategoryFactory(is_active=True)

        result = get_inactive_payment_provider_categories()

        assert list(result) == [inactive]

    def test_active_categories_support_provider_prefetch(self):
        queryset = get_active_payment_provider_categories(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_active_categories_support_provider_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = get_active_payment_provider_categories(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 1

    def test_gets_active_system_categories(self):
        system = PaymentProviderCategoryFactory(
            is_system=True,
            is_active=True,
        )
        PaymentProviderCategoryFactory(
            is_system=True,
            is_active=False,
        )
        PaymentProviderCategoryFactory(
            is_system=False,
            is_active=True,
        )

        result = get_system_payment_provider_categories()

        assert list(result) == [system]

    def test_system_categories_can_include_inactive(self):
        active = PaymentProviderCategoryFactory(
            is_system=True,
            is_active=True,
        )
        inactive = PaymentProviderCategoryFactory(
            is_system=True,
            is_active=False,
        )
        PaymentProviderCategoryFactory(
            is_system=False,
            is_active=True,
        )

        result = get_system_payment_provider_categories(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_system_categories_support_provider_prefetch(self):
        queryset = get_system_payment_provider_categories(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_gets_active_custom_categories(self):
        custom = PaymentProviderCategoryFactory(
            is_system=False,
            is_active=True,
        )
        PaymentProviderCategoryFactory(
            is_system=False,
            is_active=False,
        )
        PaymentProviderCategoryFactory(
            is_system=True,
            is_active=True,
        )

        result = get_custom_payment_provider_categories()

        assert list(result) == [custom]

    def test_custom_categories_can_include_inactive(self):
        active = PaymentProviderCategoryFactory(
            is_system=False,
            is_active=True,
        )
        inactive = PaymentProviderCategoryFactory(
            is_system=False,
            is_active=False,
        )

        result = get_custom_payment_provider_categories(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_custom_categories_support_provider_prefetch(self):
        queryset = get_custom_payment_provider_categories(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups


class TestSearchPaymentProviderCategories:
    def test_searches_by_code(self):
        matching = PaymentProviderCategoryFactory(code="mobile-money")
        PaymentProviderCategoryFactory(code="bank-transfer")

        result = search_payment_provider_categories("mobile")

        assert list(result) == [matching]

    def test_searches_by_name(self):
        matching = PaymentProviderCategoryFactory(name="Mobile Money")
        PaymentProviderCategoryFactory(name="Bank Transfer")

        result = search_payment_provider_categories("mobile")

        assert list(result) == [matching]

    def test_searches_by_description(self):
        matching = PaymentProviderCategoryFactory(
            description="Supports mobile wallet payments.",
        )
        PaymentProviderCategoryFactory(
            description="Supports bank settlement.",
        )

        result = search_payment_provider_categories("wallet")

        assert list(result) == [matching]

    def test_search_is_case_insensitive(self):
        category = PaymentProviderCategoryFactory(name="Mobile Money")

        result = search_payment_provider_categories("MOBILE")

        assert list(result) == [category]

    def test_search_strips_surrounding_whitespace(self):
        category = PaymentProviderCategoryFactory(name="Mobile Money")

        result = search_payment_provider_categories("  mobile  ")

        assert list(result) == [category]

    def test_empty_search_returns_all_active_categories(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        result = search_payment_provider_categories("")

        assert list(result) == [active]

    def test_none_search_term_returns_all_active_categories(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        result = search_payment_provider_categories(None)

        assert list(result) == [active]

    def test_search_can_include_inactive_categories(self):
        inactive = PaymentProviderCategoryFactory(
            name="Inactive Mobile Category",
            is_active=False,
        )

        result = search_payment_provider_categories(
            "mobile",
            include_inactive=True,
        )

        assert list(result) == [inactive]

    @pytest.mark.parametrize("is_system", [True, False])
    def test_search_can_filter_system_status(self, is_system):
        matching = PaymentProviderCategoryFactory(
            name="Mobile Category",
            is_system=is_system,
        )
        PaymentProviderCategoryFactory(
            name="Mobile Other",
            is_system=not is_system,
        )

        result = search_payment_provider_categories(
            "mobile",
            is_system=is_system,
        )

        assert list(result) == [matching]

    def test_search_can_prefetch_providers(self):
        queryset = search_payment_provider_categories(
            "mobile",
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups


class TestPaymentProviderCategoryProviderRelationships:
    def test_gets_categories_for_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(provider)
        PaymentProviderCategoryFactory()

        result = get_payment_provider_categories_for_provider(provider)

        assert list(result) == [matching]

    def test_provider_lookup_excludes_inactive_categories_by_default(self):
        provider = PaymentProviderFactory()
        inactive = PaymentProviderCategoryFactory(is_active=False)
        inactive.providers.add(provider)

        result = get_payment_provider_categories_for_provider(provider)

        assert list(result) == []

    def test_provider_lookup_can_include_inactive_categories(self):
        provider = PaymentProviderFactory()
        inactive = PaymentProviderCategoryFactory(is_active=False)
        inactive.providers.add(provider)

        result = get_payment_provider_categories_for_provider(
            provider,
            include_inactive=True,
        )

        assert list(result) == [inactive]

    def test_provider_lookup_does_not_duplicate_categories(self):
        provider = PaymentProviderFactory()
        category = PaymentProviderCategoryFactory()
        category.providers.add(provider)

        result = get_payment_provider_categories_for_provider(provider)

        assert list(result) == [category]

    def test_gets_categories_with_providers(self):
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(PaymentProviderFactory())
        PaymentProviderCategoryFactory()

        result = get_payment_provider_categories_with_providers()

        assert list(result) == [matching]

    def test_categories_with_providers_can_include_inactive(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        active.providers.add(PaymentProviderFactory())
        inactive = PaymentProviderCategoryFactory(is_active=False)
        inactive.providers.add(PaymentProviderFactory())

        result = get_payment_provider_categories_with_providers(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_categories_with_providers_prefetches_providers(self):
        queryset = get_payment_provider_categories_with_providers()

        assert "providers" in queryset._prefetch_related_lookups

    def test_categories_with_providers_support_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(*PaymentProviderFactory.create_batch(2))

        result = get_payment_provider_categories_with_providers(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 2

    def test_gets_categories_without_providers(self):
        without_providers = PaymentProviderCategoryFactory()
        with_providers = PaymentProviderCategoryFactory()
        with_providers.providers.add(PaymentProviderFactory())

        result = get_payment_provider_categories_without_providers()

        assert list(result) == [without_providers]

    def test_categories_without_providers_can_include_inactive(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        inactive = PaymentProviderCategoryFactory(is_active=False)

        result = get_payment_provider_categories_without_providers(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_gets_categories_with_active_and_enabled_providers(self):
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )

        inactive_provider_category = PaymentProviderCategoryFactory()
        inactive_provider_category.providers.add(
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        disabled_provider_category = PaymentProviderCategoryFactory()
        disabled_provider_category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        result = get_payment_provider_categories_with_active_providers()

        assert list(result) == [matching]
        assert inactive_provider_category not in result
        assert disabled_provider_category not in result

    def test_active_provider_categories_can_include_inactive_categories(self):
        category = PaymentProviderCategoryFactory(is_active=False)
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )

        result = get_payment_provider_categories_with_active_providers(
            include_inactive=True,
        )

        assert list(result) == [category]

    def test_active_provider_categories_support_provider_prefetch(self):
        queryset = get_payment_provider_categories_with_active_providers(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_active_provider_categories_support_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        result = get_payment_provider_categories_with_active_providers(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 2
        assert result.annotated_active_provider_count == 1

    def test_gets_categories_without_active_and_enabled_providers(self):
        no_providers = PaymentProviderCategoryFactory()

        inactive_provider_category = PaymentProviderCategoryFactory()
        inactive_provider_category.providers.add(
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        disabled_provider_category = PaymentProviderCategoryFactory()
        disabled_provider_category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        active_provider_category = PaymentProviderCategoryFactory()
        active_provider_category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )

        result = get_payment_provider_categories_without_active_providers()

        assert no_providers in result
        assert inactive_provider_category in result
        assert disabled_provider_category in result
        assert active_provider_category not in result

    def test_categories_without_active_providers_can_include_inactive(self):
        inactive_category = PaymentProviderCategoryFactory(is_active=False)

        result = get_payment_provider_categories_without_active_providers(
            include_inactive=True,
        )

        assert list(result) == [inactive_category]


class TestFilterPaymentProviderCategories:
    def test_filters_by_code_case_insensitively(self):
        matching = PaymentProviderCategoryFactory(code="mobile-money")
        PaymentProviderCategoryFactory(code="bank-transfer")

        result = filter_payment_provider_categories(code="MOBILE-MONEY")

        assert list(result) == [matching]

    def test_strips_code_filter_whitespace(self):
        matching = PaymentProviderCategoryFactory(code="mobile-money")

        result = filter_payment_provider_categories(code="  mobile-money  ")

        assert list(result) == [matching]

    def test_filters_by_partial_name(self):
        matching = PaymentProviderCategoryFactory(name="Mobile Money")
        PaymentProviderCategoryFactory(name="Bank Transfer")

        result = filter_payment_provider_categories(name="mobile")

        assert list(result) == [matching]

    def test_strips_name_filter_whitespace(self):
        matching = PaymentProviderCategoryFactory(name="Mobile Money")

        result = filter_payment_provider_categories(name="  mobile  ")

        assert list(result) == [matching]

    def test_filters_by_search_term(self):
        matching = PaymentProviderCategoryFactory(
            description="Mobile wallet processing.",
        )
        PaymentProviderCategoryFactory(
            description="Bank settlement.",
        )

        result = filter_payment_provider_categories(search="wallet")

        assert list(result) == [matching]

    def test_search_filter_matches_code_name_or_description(self):
        by_code = PaymentProviderCategoryFactory(code="wallet-category")
        by_name = PaymentProviderCategoryFactory(name="Wallet Services")
        by_description = PaymentProviderCategoryFactory(
            description="Supports wallet payments.",
        )

        result = filter_payment_provider_categories(search="wallet")

        assert set(result) == {by_code, by_name, by_description}

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_status(self, is_active):
        matching = PaymentProviderCategoryFactory(is_active=is_active)
        PaymentProviderCategoryFactory(is_active=not is_active)

        result = filter_payment_provider_categories(is_active=is_active)

        assert list(result) == [matching]

    @pytest.mark.parametrize("is_system", [True, False])
    def test_filters_by_system_status(self, is_system):
        matching = PaymentProviderCategoryFactory(is_system=is_system)
        PaymentProviderCategoryFactory(is_system=not is_system)

        result = filter_payment_provider_categories(is_system=is_system)

        assert list(result) == [matching]

    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(provider)
        PaymentProviderCategoryFactory()

        result = filter_payment_provider_categories(provider=provider)

        assert list(result) == [matching]

    def test_filters_categories_with_providers(self):
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(PaymentProviderFactory())
        PaymentProviderCategoryFactory()

        result = filter_payment_provider_categories(has_providers=True)

        assert list(result) == [matching]

    def test_filters_categories_without_providers(self):
        matching = PaymentProviderCategoryFactory()
        other = PaymentProviderCategoryFactory()
        other.providers.add(PaymentProviderFactory())

        result = filter_payment_provider_categories(has_providers=False)

        assert list(result) == [matching]

    def test_filters_categories_with_active_providers(self):
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )
        PaymentProviderCategoryFactory()

        result = filter_payment_provider_categories(
            has_active_providers=True,
        )

        assert list(result) == [matching]

    def test_filters_categories_without_active_providers(self):
        matching = PaymentProviderCategoryFactory()
        matching.providers.add(
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        active = PaymentProviderCategoryFactory()
        active.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )

        result = filter_payment_provider_categories(
            has_active_providers=False,
        )

        assert matching in result
        assert active not in result

    def test_combines_multiple_filters(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderCategoryFactory(
            code="mobile-money",
            name="Mobile Money",
            is_active=True,
            is_system=False,
        )
        matching.providers.add(provider)

        PaymentProviderCategoryFactory(
            code="mobile-bank",
            name="Mobile Bank",
            is_active=True,
            is_system=True,
        )

        result = filter_payment_provider_categories(
            search="mobile",
            is_active=True,
            is_system=False,
            provider=provider,
            has_providers=True,
        )

        assert list(result) == [matching]

    def test_returns_distinct_categories_when_multiple_providers_match(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(*PaymentProviderFactory.create_batch(3))

        result = filter_payment_provider_categories(
            has_providers=True,
        )

        assert list(result) == [category]

    def test_supports_provider_prefetch(self):
        queryset = filter_payment_provider_categories(
            include_providers=True,
        )

        assert "providers" in queryset._prefetch_related_lookups

    def test_supports_provider_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        result = filter_payment_provider_categories(
            include_provider_counts=True,
        ).get(pk=category.pk)

        assert result.annotated_provider_count == 1


class TestPaymentProviderCategoryCounts:
    def test_counts_active_categories_by_default(self):
        PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        assert get_payment_provider_category_count() == 2

    def test_count_can_include_inactive_categories(self):
        PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        assert get_payment_provider_category_count(
            include_inactive=True,
        ) == 2

    @pytest.mark.parametrize("is_system", [True, False])
    def test_count_can_filter_by_system_status(self, is_system):
        PaymentProviderCategoryFactory(
            is_system=is_system,
            is_active=True,
        )
        PaymentProviderCategoryFactory(
            is_system=not is_system,
            is_active=True,
        )
        PaymentProviderCategoryFactory(
            is_system=is_system,
            is_active=False,
        )

        assert get_payment_provider_category_count(
            is_system=is_system,
        ) == 1

    def test_count_can_combine_inactive_and_system_filters(self):
        PaymentProviderCategoryFactory(is_active=True, is_system=True)
        PaymentProviderCategoryFactory(is_active=False, is_system=True)
        PaymentProviderCategoryFactory(is_active=False, is_system=False)

        assert get_payment_provider_category_count(
            include_inactive=True,
            is_system=True,
        ) == 2

    def test_gets_total_provider_count_for_category(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(*PaymentProviderFactory.create_batch(3))

        assert get_payment_provider_category_provider_count(category) == 3

    def test_provider_count_is_zero_for_empty_category(self):
        category = PaymentProviderCategoryFactory()

        assert get_payment_provider_category_provider_count(category) == 0

    def test_gets_active_provider_count_for_category(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
            PaymentProviderFactory(is_active=False, is_enabled=True),
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        assert (
            get_active_payment_provider_category_provider_count(category)
            == 1
        )

    def test_active_provider_count_is_zero_without_active_providers(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=False, is_enabled=True),
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        assert (
            get_active_payment_provider_category_provider_count(category)
            == 0
        )


class TestPaymentProviderCategoryExistence:
    def test_exists_by_category_id(self):
        category = PaymentProviderCategoryFactory()

        assert payment_provider_category_exists(category_id=category.pk) is True

    def test_returns_false_for_unknown_category_id(self):
        assert payment_provider_category_exists(
            category_id="00000000-0000-0000-0000-000000000001",
        ) is False

    def test_exists_by_code_case_insensitively(self):
        PaymentProviderCategoryFactory(code="mobile-money")

        assert payment_provider_category_exists(code="MOBILE-MONEY") is True

    def test_exists_by_name_case_insensitively(self):
        PaymentProviderCategoryFactory(name="Mobile Money")

        assert payment_provider_category_exists(name="MOBILE MONEY") is True

    def test_exists_strips_code_whitespace(self):
        PaymentProviderCategoryFactory(code="mobile-money")

        assert payment_provider_category_exists(
            code="  mobile-money  ",
        ) is True

    def test_exists_strips_name_whitespace(self):
        PaymentProviderCategoryFactory(name="Mobile Money")

        assert payment_provider_category_exists(
            name="  Mobile Money  ",
        ) is True

    def test_returns_false_for_unknown_code(self):
        assert payment_provider_category_exists(code="unknown-code") is False

    def test_returns_false_for_unknown_name(self):
        assert payment_provider_category_exists(name="Unknown Category") is False

    def test_returns_false_without_lookup_arguments(self):
        PaymentProviderCategoryFactory()

        assert payment_provider_category_exists() is False

    def test_combines_all_supplied_lookup_arguments(self):
        category = PaymentProviderCategoryFactory(
            code="mobile-money",
            name="Mobile Money",
        )

        assert payment_provider_category_exists(
            category_id=category.pk,
            code=category.code,
            name=category.name,
        ) is True

    def test_returns_false_when_combined_lookup_arguments_do_not_match(self):
        category = PaymentProviderCategoryFactory(
            code="mobile-money",
            name="Mobile Money",
        )

        assert payment_provider_category_exists(
            category_id=category.pk,
            code="different-code",
        ) is False


class TestPaymentProviderCategoryBooleanHelpers:
    def test_has_providers_returns_true_when_providers_exist(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        assert payment_provider_category_has_providers(category) is True

    def test_has_providers_returns_false_when_category_is_empty(self):
        category = PaymentProviderCategoryFactory()

        assert payment_provider_category_has_providers(category) is False

    def test_has_active_providers_returns_true_for_active_enabled_provider(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
        )

        assert payment_provider_category_has_active_providers(category) is True

    def test_has_active_providers_returns_false_for_inactive_provider(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        assert payment_provider_category_has_active_providers(category) is False

    def test_has_active_providers_returns_false_for_disabled_provider(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        assert payment_provider_category_has_active_providers(category) is False


class TestPaymentProviderCategoryValueSelectors:
    def test_gets_active_category_codes(self):
        active = PaymentProviderCategoryFactory(code="active-category")
        PaymentProviderCategoryFactory(
            code="inactive-category",
            is_active=False,
        )

        result = get_payment_provider_category_codes()

        assert list(result) == [active.code]

    def test_category_codes_can_include_inactive_categories(self):
        active = PaymentProviderCategoryFactory(code="active-category")
        inactive = PaymentProviderCategoryFactory(
            code="inactive-category",
            is_active=False,
        )

        result = set(
            get_payment_provider_category_codes(include_inactive=True)
        )

        assert result == {active.code, inactive.code}

    def test_gets_active_category_names(self):
        active = PaymentProviderCategoryFactory(name="Active Category")
        PaymentProviderCategoryFactory(
            name="Inactive Category",
            is_active=False,
        )

        result = get_payment_provider_category_names()

        assert list(result) == [active.name]

    def test_category_names_can_include_inactive_categories(self):
        active = PaymentProviderCategoryFactory(name="Active Category")
        inactive = PaymentProviderCategoryFactory(
            name="Inactive Category",
            is_active=False,
        )

        result = set(
            get_payment_provider_category_names(include_inactive=True)
        )

        assert result == {active.name, inactive.name}


class TestPaymentProviderCategoryExportSelector:
    def test_returns_active_categories_by_default(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        PaymentProviderCategoryFactory(is_active=False)

        result = get_payment_provider_category_queryset_for_export()

        assert list(result) == [active]

    def test_can_include_inactive_categories(self):
        active = PaymentProviderCategoryFactory(is_active=True)
        inactive = PaymentProviderCategoryFactory(is_active=False)

        result = get_payment_provider_category_queryset_for_export(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_includes_provider_count_annotations(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
            PaymentProviderFactory(is_active=False, is_enabled=True),
            PaymentProviderFactory(is_active=True, is_enabled=False),
        )

        result = get_payment_provider_category_queryset_for_export().get(
            pk=category.pk,
        )

        assert result.annotated_provider_count == 3
        assert result.annotated_active_provider_count == 1

    def test_orders_by_display_order_then_name(self):
        later = PaymentProviderCategoryFactory(
            display_order=2,
            name="Later",
        )
        second = PaymentProviderCategoryFactory(
            display_order=1,
            name="Zulu",
        )
        first = PaymentProviderCategoryFactory(
            display_order=1,
            name="Alpha",
        )

        result = list(
            get_payment_provider_category_queryset_for_export(
                include_inactive=True,
            )
        )

        assert result == [first, second, later]


class TestPaymentProviderCategoryQueryOptimization:
    def test_prefetching_providers_uses_two_queries_for_nonempty_queryset(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(*PaymentProviderFactory.create_batch(3))

        queryset = get_payment_provider_category_queryset(
            include_providers=True,
        )

        with CaptureQueriesContext(connection) as queries:
            result = list(queryset)

        assert len(queries) == 2
        assert len(result) == 1
        assert len(result[0].providers.all()) == 3

    def test_prefetched_provider_access_does_not_issue_additional_queries(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(*PaymentProviderFactory.create_batch(2))

        result = list(
            get_payment_provider_category_queryset(
                include_providers=True,
            )
        )

        with CaptureQueriesContext(connection) as queries:
            providers = list(result[0].providers.all())

        assert len(queries) == 0
        assert len(providers) == 2

    def test_annotated_counts_require_only_one_query(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(
            PaymentProviderFactory(is_active=True, is_enabled=True),
            PaymentProviderFactory(is_active=False, is_enabled=True),
        )

        queryset = get_payment_provider_category_queryset(
            include_provider_counts=True,
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=category.pk)
            provider_count = result.annotated_provider_count
            active_count = result.annotated_active_provider_count

        assert len(queries) == 1
        assert provider_count == 2
        assert active_count == 1