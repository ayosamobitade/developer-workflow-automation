import uuid

import pytest

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_category_selector import (
    get_active_payment_method_categories,
    get_inactive_payment_method_categories,
    get_payment_method_categories,
    get_payment_method_categories_for_display,
    get_payment_method_category_by_code,
    get_payment_method_category_by_id,
    get_payment_method_category_by_name,
    get_payment_method_category_by_slug,
    get_payment_method_category_codes,
    get_payment_method_category_count,
    get_payment_method_category_display_name,
    get_payment_method_category_queryset,
    payment_method_category_exists,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentMethodCategoryQueryset:
    def test_returns_category_queryset(self):
        queryset = get_payment_method_category_queryset()

        assert queryset.model is PaymentMethodCategory
        assert hasattr(queryset, "filter")

    def test_returns_all_categories(self):
        categories = PaymentMethodCategoryFactory.create_batch(3)

        result = get_payment_method_category_queryset()

        assert result.count() == 3
        assert set(result) == set(categories)

    def test_preserves_model_default_ordering(self):
        zeta = PaymentMethodCategoryFactory(
            name="Zeta",
            code="zeta",
            display_order=2,
        )
        beta = PaymentMethodCategoryFactory(
            name="Beta",
            code="beta",
            display_order=1,
        )
        alpha = PaymentMethodCategoryFactory(
            name="Alpha",
            code="alpha",
            display_order=1,
        )

        assert list(get_payment_method_category_queryset()) == [
            alpha,
            beta,
            zeta,
        ]

    def test_returns_empty_queryset_when_no_categories_exist(self):
        assert get_payment_method_category_queryset().count() == 0


class TestGetPaymentMethodCategoryById:
    def test_returns_category_for_existing_uuid(self):
        category = PaymentMethodCategoryFactory()

        result = get_payment_method_category_by_id(category.pk)

        assert result == category

    def test_accepts_uuid_string(self):
        category = PaymentMethodCategoryFactory()

        result = get_payment_method_category_by_id(str(category.pk))

        assert result == category

    def test_returns_none_for_unknown_uuid(self):
        assert get_payment_method_category_by_id(uuid.uuid4()) is None

    def test_returns_none_for_nonexistent_uuid_string(self):
        assert (
            get_payment_method_category_by_id(
                str(uuid.uuid4()),
            )
            is None
        )


class TestGetPaymentMethodCategoryByCode:
    def test_returns_category_for_existing_code(self):
        category = PaymentMethodCategoryFactory(
            code="bank_transfers",
        )

        assert (
            get_payment_method_category_by_code("bank_transfers")
            == category
        )

    def test_returns_none_for_unknown_code(self):
        assert (
            get_payment_method_category_by_code("unknown_category")
            is None
        )

    def test_lookup_is_case_sensitive(self):
        PaymentMethodCategoryFactory(code="mobile_money")

        assert get_payment_method_category_by_code("MOBILE_MONEY") is None

    def test_lookup_does_not_use_partial_matches(self):
        PaymentMethodCategoryFactory(code="mobile_money")

        assert get_payment_method_category_by_code("mobile") is None


class TestGetPaymentMethodCategoryBySlug:
    def test_returns_category_for_existing_slug(self):
        category = PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        assert (
            get_payment_method_category_by_slug("digital-wallets")
            == category
        )

    def test_returns_none_for_unknown_slug(self):
        assert (
            get_payment_method_category_by_slug("unknown-category")
            is None
        )

    def test_lookup_is_exact(self):
        PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        assert (
            get_payment_method_category_by_slug("digital")
            is None
        )


class TestGetPaymentMethodCategoryByName:
    def test_returns_category_for_existing_name(self):
        category = PaymentMethodCategoryFactory(
            name="Card Payments",
        )

        assert (
            get_payment_method_category_by_name("Card Payments")
            == category
        )

    def test_returns_none_for_unknown_name(self):
        assert (
            get_payment_method_category_by_name("Unknown Category")
            is None
        )

    def test_lookup_is_case_sensitive(self):
        PaymentMethodCategoryFactory(name="Bank Payments")

        assert get_payment_method_category_by_name("bank payments") is None

    def test_lookup_does_not_use_partial_matches(self):
        PaymentMethodCategoryFactory(name="Bank Payments")

        assert get_payment_method_category_by_name("Bank") is None


class TestGetPaymentMethodCategories:
    def test_returns_all_categories_without_filters(self):
        categories = PaymentMethodCategoryFactory.create_batch(3)

        result = get_payment_method_categories()

        assert result.count() == 3
        assert set(result) == set(categories)

    @pytest.mark.parametrize(
        ("active_status", "expected_count"),
        [
            (True, 2),
            (False, 2),
        ],
    )
    def test_filters_by_active_status(
        self,
        active_status,
        expected_count,
    ):
        PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=True,
        )
        PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=False,
        )

        result = get_payment_method_categories(
            is_active=active_status,
        )

        assert result.count() == expected_count
        assert all(
            category.is_active is active_status
            for category in result
        )

    def test_searches_by_name(self):
        matching = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )

        assert list(
            get_payment_method_categories(search="Mobile")
        ) == [matching]

    def test_searches_by_code(self):
        matching = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )

        assert list(
            get_payment_method_categories(
                search="alternative_payments",
            )
        ) == [matching]

    def test_searches_by_slug(self):
        matching = PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )

        assert list(
            get_payment_method_categories(
                search="digital-wallets",
            )
        ) == [matching]

    def test_searches_by_display_name(self):
        matching = PaymentMethodCategoryFactory(
            name="Bank Payments",
            code="bank_payments",
            display_name="Bank Transfer Options",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
            display_name="Cards",
        )

        assert list(
            get_payment_method_categories(
                search="Transfer Options",
            )
        ) == [matching]

    def test_searches_by_description(self):
        matching = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
            description="Cryptocurrency and emerging payment methods.",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
            description="Traditional card processing.",
        )

        assert list(
            get_payment_method_categories(
                search="cryptocurrency",
            )
        ) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
        )

        assert list(
            get_payment_method_categories(search="MOBILE")
        ) == [matching]

    def test_search_strips_surrounding_whitespace(self):
        matching = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
        )

        assert list(
            get_payment_method_categories(search="  Mobile  ")
        ) == [matching]

    def test_whitespace_only_search_returns_all_categories(self):
        categories = PaymentMethodCategoryFactory.create_batch(2)

        result = get_payment_method_categories(search="   ")

        assert result.count() == 2
        assert set(result) == set(categories)

    def test_empty_search_returns_all_categories(self):
        categories = PaymentMethodCategoryFactory.create_batch(2)

        result = get_payment_method_categories(search="")

        assert result.count() == 2
        assert set(result) == set(categories)

    def test_combines_active_filter_and_search(self):
        matching = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
            is_active=True,
        )
        PaymentMethodCategoryFactory(
            name="Mobile Wallets",
            code="mobile_wallets",
            is_active=False,
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
            is_active=True,
        )

        result = get_payment_method_categories(
            is_active=True,
            search="Mobile",
        )

        assert list(result) == [matching]

    def test_returns_results_in_model_ordering(self):
        zeta = PaymentMethodCategoryFactory(
            name="Zeta",
            code="zeta",
            display_order=3,
        )
        beta = PaymentMethodCategoryFactory(
            name="Beta",
            code="beta",
            display_order=1,
        )
        alpha = PaymentMethodCategoryFactory(
            name="Alpha",
            code="alpha",
            display_order=1,
        )

        assert list(get_payment_method_categories()) == [
            alpha,
            beta,
            zeta,
        ]

    def test_returns_empty_queryset_when_no_categories_match(self):
        PaymentMethodCategoryFactory()

        assert (
            get_payment_method_categories(
                search="nonexistent",
            ).count()
            == 0
        )


class TestActivePaymentMethodCategories:
    def test_returns_only_active_categories(self):
        active_categories = PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=True,
        )
        PaymentMethodCategoryFactory(is_active=False)

        result = get_active_payment_method_categories()

        assert set(result) == set(active_categories)
        assert all(category.is_active for category in result)

    def test_returns_empty_queryset_when_no_active_categories_exist(self):
        PaymentMethodCategoryFactory(is_active=False)

        assert get_active_payment_method_categories().count() == 0

    def test_preserves_category_ordering(self):
        later = PaymentMethodCategoryFactory(
            name="Later",
            code="later",
            display_order=2,
            is_active=True,
        )
        earlier = PaymentMethodCategoryFactory(
            name="Earlier",
            code="earlier",
            display_order=1,
            is_active=True,
        )

        assert list(get_active_payment_method_categories()) == [
            earlier,
            later,
        ]


class TestInactivePaymentMethodCategories:
    def test_returns_only_inactive_categories(self):
        inactive_categories = PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=False,
        )
        PaymentMethodCategoryFactory(is_active=True)

        result = get_inactive_payment_method_categories()

        assert set(result) == set(inactive_categories)
        assert all(not category.is_active for category in result)

    def test_returns_empty_queryset_when_no_inactive_categories_exist(self):
        PaymentMethodCategoryFactory(is_active=True)

        assert get_inactive_payment_method_categories().count() == 0

    def test_preserves_category_ordering(self):
        later = PaymentMethodCategoryFactory(
            name="Later",
            code="later",
            display_order=2,
            is_active=False,
        )
        earlier = PaymentMethodCategoryFactory(
            name="Earlier",
            code="earlier",
            display_order=1,
            is_active=False,
        )

        assert list(get_inactive_payment_method_categories()) == [
            earlier,
            later,
        ]


class TestGetPaymentMethodCategoryCount:
    def test_counts_all_categories(self):
        PaymentMethodCategoryFactory.create_batch(3)

        assert get_payment_method_category_count() == 3

    def test_counts_active_categories(self):
        PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=True,
        )
        PaymentMethodCategoryFactory(is_active=False)

        assert get_payment_method_category_count(is_active=True) == 2

    def test_counts_inactive_categories(self):
        PaymentMethodCategoryFactory.create_batch(
            2,
            is_active=False,
        )
        PaymentMethodCategoryFactory(is_active=True)

        assert get_payment_method_category_count(is_active=False) == 2

    def test_counts_categories_matching_search(self):
        PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
        )
        PaymentMethodCategoryFactory(
            name="Mobile Wallets",
            code="mobile_wallets",
        )
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )

        assert (
            get_payment_method_category_count(search="Mobile")
            == 2
        )

    def test_combines_active_filter_and_search(self):
        PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
            is_active=True,
        )
        PaymentMethodCategoryFactory(
            name="Mobile Wallets",
            code="mobile_wallets",
            is_active=False,
        )

        assert get_payment_method_category_count(
            is_active=True,
            search="Mobile",
        ) == 1

    def test_returns_zero_when_no_categories_match(self):
        PaymentMethodCategoryFactory()

        assert (
            get_payment_method_category_count(
                search="not-a-category",
            )
            == 0
        )


class TestPaymentMethodCategoryExists:
    def test_returns_true_for_existing_primary_key(self):
        category = PaymentMethodCategoryFactory()

        assert payment_method_category_exists(
            category_id=category.pk,
        ) is True

    def test_accepts_uuid_string_for_primary_key(self):
        category = PaymentMethodCategoryFactory()

        assert payment_method_category_exists(
            category_id=str(category.pk),
        ) is True

    def test_returns_true_for_existing_code(self):
        PaymentMethodCategoryFactory(code="bank_payments")

        assert payment_method_category_exists(
            code="bank_payments",
        ) is True

    def test_returns_true_for_existing_slug(self):
        PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        assert payment_method_category_exists(
            slug="digital-wallets",
        ) is True

    def test_returns_true_for_existing_name(self):
        PaymentMethodCategoryFactory(name="Card Payments")

        assert payment_method_category_exists(
            name="Card Payments",
        ) is True

    def test_combines_identifiers_using_or(self):
        first = PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )
        second = PaymentMethodCategoryFactory(
            name="Bank Payments",
            code="bank_payments",
        )

        assert payment_method_category_exists(
            category_id=first.pk,
            code=second.code,
        ) is True

    def test_returns_true_when_one_of_multiple_identifiers_matches(self):
        category = PaymentMethodCategoryFactory()

        assert payment_method_category_exists(
            code="missing_code",
            name=category.name,
        ) is True

    def test_returns_false_when_no_identifier_matches(self):
        PaymentMethodCategoryFactory()

        assert payment_method_category_exists(
            code="missing_code",
            name="Missing Category",
        ) is False

    def test_returns_false_when_no_identifiers_are_supplied(self):
        PaymentMethodCategoryFactory()

        assert payment_method_category_exists() is False

    def test_returns_false_when_database_is_empty(self):
        assert payment_method_category_exists(
            code="missing_category",
        ) is False


class TestGetPaymentMethodCategoryDisplayName:
    def test_returns_display_name_for_existing_category(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            display_name="Bank Transfers",
        )

        assert (
            get_payment_method_category_display_name(category.pk)
            == "Bank Transfers"
        )

    def test_accepts_uuid_string(self):
        category = PaymentMethodCategoryFactory(
            display_name="Mobile Money",
        )

        assert (
            get_payment_method_category_display_name(
                str(category.pk),
            )
            == "Mobile Money"
        )

    def test_returns_none_for_unknown_category(self):
        assert (
            get_payment_method_category_display_name(uuid.uuid4())
            is None
        )


class TestGetPaymentMethodCategoryCodes:
    def test_returns_all_codes_in_display_order(self):
        PaymentMethodCategoryFactory(
            name="Zeta",
            code="zeta",
            display_order=2,
        )
        PaymentMethodCategoryFactory(
            name="Beta",
            code="beta",
            display_order=1,
        )
        PaymentMethodCategoryFactory(
            name="Alpha",
            code="alpha",
            display_order=1,
        )

        assert get_payment_method_category_codes() == [
            "alpha",
            "beta",
            "zeta",
        ]

    def test_filters_codes_to_active_categories(self):
        PaymentMethodCategoryFactory(
            name="Active Category",
            code="active_category",
            display_order=1,
            is_active=True,
        )
        PaymentMethodCategoryFactory(
            name="Inactive Category",
            code="inactive_category",
            display_order=2,
            is_active=False,
        )

        assert get_payment_method_category_codes(
            is_active=True,
        ) == ["active_category"]

    def test_returns_codes_for_inactive_categories(self):
        PaymentMethodCategoryFactory(
            name="Active Category",
            code="active_category",
            is_active=True,
        )
        PaymentMethodCategoryFactory(
            name="Inactive Category",
            code="inactive_category",
            is_active=False,
        )

        assert get_payment_method_category_codes(
            is_active=False,
        ) == ["inactive_category"]

    def test_returns_empty_list_when_no_categories_match(self):
        PaymentMethodCategoryFactory(is_active=False)

        assert get_payment_method_category_codes(
            is_active=True,
        ) == []

    def test_returns_empty_list_when_no_categories_exist(self):
        assert get_payment_method_category_codes() == []


class TestGetPaymentMethodCategoriesForDisplay:
    def test_returns_only_active_categories_by_default(self):
        active = PaymentMethodCategoryFactory(is_active=True)
        PaymentMethodCategoryFactory(is_active=False)

        assert list(get_payment_method_categories_for_display()) == [
            active,
        ]

    def test_can_include_inactive_categories(self):
        active = PaymentMethodCategoryFactory(is_active=True)
        inactive = PaymentMethodCategoryFactory(is_active=False)

        result = get_payment_method_categories_for_display(
            active_only=False,
        )

        assert set(result) == {active, inactive}

    def test_returns_categories_in_display_order(self):
        later = PaymentMethodCategoryFactory(
            name="Zeta",
            code="zeta",
            display_order=2,
        )
        beta = PaymentMethodCategoryFactory(
            name="Beta",
            code="beta",
            display_order=1,
        )
        alpha = PaymentMethodCategoryFactory(
            name="Alpha",
            code="alpha",
            display_order=1,
        )

        result = list(
            get_payment_method_categories_for_display(
                active_only=False,
            )
        )

        assert result == [alpha, beta, later]

    def test_returns_a_queryset(self):
        result = get_payment_method_categories_for_display()

        assert result.model is PaymentMethodCategory
        assert hasattr(result, "only")

    def test_defers_fields_outside_display_projection(self):
        category = PaymentMethodCategoryFactory()

        result = get_payment_method_categories_for_display().get(
            pk=category.pk,
        )

        assert "created_at" in result.get_deferred_fields()
        assert "updated_at" in result.get_deferred_fields()

    def test_includes_all_display_projection_fields(self):
        category = PaymentMethodCategoryFactory(
            description="Payment category description.",
        )

        result = get_payment_method_categories_for_display().get(
            pk=category.pk,
        )

        assert result.id == category.id
        assert result.name == category.name
        assert result.code == category.code
        assert result.slug == category.slug
        assert result.display_name == category.display_name
        assert result.description == category.description
        assert result.display_order == category.display_order
        assert result.is_active == category.is_active

    def test_returns_empty_queryset_when_no_active_categories_exist(self):
        PaymentMethodCategoryFactory(is_active=False)

        assert get_payment_method_categories_for_display().count() == 0

    def test_can_return_empty_queryset_when_database_is_empty(self):
        assert (
            get_payment_method_categories_for_display(
                active_only=False,
            ).count()
            == 0
        )