import pytest
from django.db.models import QuerySet

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_type_selector import (
    get_active_payment_method_types,
    get_active_payment_method_types_by_category,
    get_inactive_payment_method_types,
    get_payment_method_type_by_code,
    get_payment_method_type_by_id,
    get_payment_method_type_by_slug,
    get_payment_method_type_count,
    get_payment_method_type_queryset,
    get_payment_method_types,
    get_payment_method_types_by_category,
    get_payment_method_types_by_code,
    payment_method_type_exists,
    search_payment_method_types,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentMethodTypeQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_method_type_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentMethodType

    def test_selects_category_relationship(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(2):
                result = get_payment_method_type_queryset().get(
                    pk=payment_method_type.pk
                )
                result.category.name

    def test_category_can_be_accessed_without_additional_query(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(1):
                result = get_payment_method_type_queryset().get(
                    pk=payment_method_type.pk
                )
                result.category.name

    def test_returns_all_payment_method_types(self):
        first = PaymentMethodTypeFactory()
        second = PaymentMethodTypeFactory()

        results = get_payment_method_type_queryset()

        assert first in results
        assert second in results


class TestGetPaymentMethodTypeById:
    def test_returns_matching_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        result = get_payment_method_type_by_id(payment_method_type.pk)

        assert result == payment_method_type

    def test_returns_none_for_unknown_id(self):
        result = get_payment_method_type_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_accepts_uuid_primary_key(self):
        payment_method_type = PaymentMethodTypeFactory()

        result = get_payment_method_type_by_id(payment_method_type.id)

        assert result.pk == payment_method_type.pk

    def test_selects_category_relationship(self):
        payment_method_type = PaymentMethodTypeFactory()

        result = get_payment_method_type_by_id(payment_method_type.pk)

        assert result.category_id == payment_method_type.category_id


class TestGetPaymentMethodTypeByCode:
    def test_returns_matching_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory(
            code="bank_transfer"
        )

        result = get_payment_method_type_by_code("bank_transfer")

        assert result == payment_method_type

    def test_returns_none_for_unknown_code(self):
        result = get_payment_method_type_by_code("unknown_payment_type")

        assert result is None

    def test_scopes_lookup_to_category(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first = PaymentMethodTypeFactory(
            category=first_category,
            code="bank_transfer",
        )
        second = PaymentMethodTypeFactory(
            category=second_category,
            code="bank_transfer",
        )

        result = get_payment_method_type_by_code(
            "bank_transfer",
            category_id=second_category.pk,
        )

        assert result == second
        assert result != first

    def test_returns_none_when_code_exists_only_in_another_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        PaymentMethodTypeFactory(
            category=other_category,
            code="mobile_money",
        )

        result = get_payment_method_type_by_code(
            "mobile_money",
            category_id=category.pk,
        )

        assert result is None

    def test_category_filter_is_optional(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first = PaymentMethodTypeFactory(
            category=first_category,
            code="virtual_account",
        )
        PaymentMethodTypeFactory(
            category=second_category,
            code="virtual_account",
        )

        result = get_payment_method_type_by_code("virtual_account")

        assert result in (first,)


class TestGetPaymentMethodTypeBySlug:
    def test_returns_matching_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory(
            slug="bank-transfer-type"
        )

        result = get_payment_method_type_by_slug("bank-transfer-type")

        assert result == payment_method_type

    def test_returns_none_for_unknown_slug(self):
        result = get_payment_method_type_by_slug("unknown-payment-type")

        assert result is None

    def test_returns_type_with_category_selected(self):
        payment_method_type = PaymentMethodTypeFactory(
            slug="selected-category-type"
        )

        result = get_payment_method_type_by_slug(
            "selected-category-type"
        )

        assert result.category_id == payment_method_type.category_id


class TestGetPaymentMethodTypes:
    def test_returns_queryset(self):
        result = get_payment_method_types()

        assert isinstance(result, QuerySet)

    def test_returns_all_types_without_filters(self):
        first = PaymentMethodTypeFactory()
        second = PaymentMethodTypeFactory()

        results = get_payment_method_types()

        assert first in results
        assert second in results

    def test_filters_by_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(category=category)
        PaymentMethodTypeFactory(category=other_category)

        results = get_payment_method_types(category_id=category.pk)

        assert list(results) == [matching]

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_status(self, is_active):
        matching = PaymentMethodTypeFactory(is_active=is_active)
        PaymentMethodTypeFactory(is_active=not is_active)

        results = get_payment_method_types(is_active=is_active)

        assert list(results) == [matching]

    def test_combines_category_and_active_filters(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            is_active=True,
        )

        results = get_payment_method_types(
            category_id=category.pk,
            is_active=True,
        )

        assert list(results) == [matching]

    def test_false_active_filter_is_not_ignored(self):
        inactive = PaymentMethodTypeFactory(is_active=False)
        PaymentMethodTypeFactory(is_active=True)

        results = get_payment_method_types(is_active=False)

        assert list(results) == [inactive]

    def test_uses_model_default_ordering(self):
        category = PaymentMethodCategoryFactory()

        later = PaymentMethodTypeFactory(
            category=category,
            name="Later Type",
            code="later_type",
            display_order=10,
        )
        earlier = PaymentMethodTypeFactory(
            category=category,
            name="Earlier Type",
            code="earlier_type",
            display_order=1,
        )

        results = list(
            get_payment_method_types(category_id=category.pk)
        )

        assert results.index(earlier) < results.index(later)


class TestGetActivePaymentMethodTypes:
    def test_returns_only_active_types(self):
        active = PaymentMethodTypeFactory(is_active=True)
        PaymentMethodTypeFactory(is_active=False)

        results = get_active_payment_method_types()

        assert list(results) == [active]

    def test_can_filter_by_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            is_active=True,
        )

        results = get_active_payment_method_types(
            category_id=category.pk
        )

        assert list(results) == [matching]

    def test_returns_empty_queryset_when_no_active_types_exist(self):
        PaymentMethodTypeFactory(is_active=False)

        assert not get_active_payment_method_types().exists()


class TestGetInactivePaymentMethodTypes:
    def test_returns_only_inactive_types(self):
        inactive = PaymentMethodTypeFactory(is_active=False)
        PaymentMethodTypeFactory(is_active=True)

        results = get_inactive_payment_method_types()

        assert list(results) == [inactive]

    def test_can_filter_by_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            is_active=False,
        )

        results = get_inactive_payment_method_types(
            category_id=category.pk
        )

        assert list(results) == [matching]

    def test_returns_empty_queryset_when_no_inactive_types_exist(self):
        PaymentMethodTypeFactory(is_active=True)

        assert not get_inactive_payment_method_types().exists()


class TestGetPaymentMethodTypesByCategory:
    def test_returns_types_for_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        first = PaymentMethodTypeFactory(category=category)
        second = PaymentMethodTypeFactory(category=category)
        PaymentMethodTypeFactory(category=other_category)

        results = get_payment_method_types_by_category(category.pk)

        assert set(results) == {first, second}

    def test_includes_active_and_inactive_types(self):
        category = PaymentMethodCategoryFactory()

        active = PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        inactive = PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )

        results = get_payment_method_types_by_category(category.pk)

        assert set(results) == {active, inactive}

    def test_returns_empty_queryset_for_unknown_category(self):
        results = get_payment_method_types_by_category(
            "00000000-0000-0000-0000-000000000001"
        )

        assert not results.exists()


class TestGetActivePaymentMethodTypesByCategory:
    def test_returns_only_active_types_in_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        active = PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            is_active=True,
        )

        results = get_active_payment_method_types_by_category(
            category.pk
        )

        assert list(results) == [active]

    def test_returns_empty_queryset_when_category_has_no_active_types(self):
        category = PaymentMethodCategoryFactory()
        PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )

        results = get_active_payment_method_types_by_category(
            category.pk
        )

        assert not results.exists()


class TestGetPaymentMethodTypesByCode:
    def test_returns_all_types_with_matching_code(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first = PaymentMethodTypeFactory(
            category=first_category,
            code="bank_transfer",
        )
        second = PaymentMethodTypeFactory(
            category=second_category,
            code="bank_transfer",
        )
        PaymentMethodTypeFactory(code="credit_card")

        results = get_payment_method_types_by_code("bank_transfer")

        assert set(results) == {first, second}

    def test_returns_queryset(self):
        result = get_payment_method_types_by_code("bank_transfer")

        assert isinstance(result, QuerySet)

    def test_returns_empty_queryset_for_unknown_code(self):
        results = get_payment_method_types_by_code("unknown_code")

        assert not results.exists()


class TestSearchPaymentMethodTypes:
    def test_searches_by_name(self):
        matching = PaymentMethodTypeFactory(name="Bank Transfer")
        PaymentMethodTypeFactory(name="Credit Card")

        results = search_payment_method_types("Bank Transfer")

        assert list(results) == [matching]

    def test_searches_by_display_name(self):
        matching = PaymentMethodTypeFactory(
            name="Card",
            display_name="Premium Debit Payment",
        )
        PaymentMethodTypeFactory(
            name="Transfer",
            display_name="Bank Payment",
        )

        results = search_payment_method_types("Premium Debit")

        assert list(results) == [matching]

    def test_searches_by_code(self):
        matching = PaymentMethodTypeFactory(code="mobile_money")
        PaymentMethodTypeFactory(code="bank_transfer")

        results = search_payment_method_types("mobile_money")

        assert list(results) == [matching]

    def test_searches_by_slug(self):
        matching = PaymentMethodTypeFactory(
            slug="virtual-account-payment"
        )
        PaymentMethodTypeFactory(slug="bank-transfer-payment")

        results = search_payment_method_types("virtual-account")

        assert list(results) == [matching]

    def test_searches_by_description(self):
        matching = PaymentMethodTypeFactory(
            description="Payments made through a linked bank account."
        )
        PaymentMethodTypeFactory(
            description="Payments made with a physical card."
        )

        results = search_payment_method_types("linked bank account")

        assert list(results) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentMethodTypeFactory(name="Mobile Money")

        results = search_payment_method_types("MOBILE MONEY")

        assert list(results) == [matching]

    def test_search_matches_partial_terms(self):
        matching = PaymentMethodTypeFactory(name="Direct Debit Payment")

        results = search_payment_method_types("Debit")

        assert list(results) == [matching]

    def test_empty_search_term_returns_empty_queryset(self):
        PaymentMethodTypeFactory()

        results = search_payment_method_types("")

        assert not results.exists()

    def test_none_search_term_returns_empty_queryset(self):
        PaymentMethodTypeFactory()

        results = search_payment_method_types(None)

        assert not results.exists()

    def test_search_can_be_filtered_by_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(
            category=category,
            name="Bank Transfer",
        )
        PaymentMethodTypeFactory(
            category=other_category,
            name="Bank Transfer",
        )

        results = search_payment_method_types(
            "Bank Transfer",
            category_id=category.pk,
        )

        assert list(results) == [matching]

    def test_search_can_be_filtered_by_active_status(self):
        active = PaymentMethodTypeFactory(
            name="Mobile Money",
            is_active=True,
        )
        PaymentMethodTypeFactory(
            name="Mobile Money",
            is_active=False,
        )

        results = search_payment_method_types(
            "Mobile Money",
            is_active=True,
        )

        assert list(results) == [active]

    def test_search_can_combine_all_filters(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        matching = PaymentMethodTypeFactory(
            category=category,
            name="Virtual Account",
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            name="Virtual Account",
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            name="Virtual Account",
            is_active=True,
        )

        results = search_payment_method_types(
            "Virtual",
            category_id=category.pk,
            is_active=True,
        )

        assert list(results) == [matching]

    def test_search_returns_empty_queryset_when_no_match_exists(self):
        PaymentMethodTypeFactory()

        results = search_payment_method_types("nonexistent-search-term")

        assert not results.exists()

    def test_search_results_are_distinct(self):
        matching = PaymentMethodTypeFactory(
            name="Wallet",
            display_name="Wallet Payment",
            code="wallet_payment",
            description="Wallet payment method",
        )

        results = search_payment_method_types("wallet")

        assert list(results) == [matching]


class TestGetPaymentMethodTypeCount:
    def test_returns_total_count(self):
        PaymentMethodTypeFactory()
        PaymentMethodTypeFactory()
        PaymentMethodTypeFactory()

        assert get_payment_method_type_count() == 3

    def test_returns_zero_when_no_types_exist(self):
        assert get_payment_method_type_count() == 0

    def test_filters_count_by_category(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        PaymentMethodTypeFactory(category=category)
        PaymentMethodTypeFactory(category=category)
        PaymentMethodTypeFactory(category=other_category)

        assert get_payment_method_type_count(
            category_id=category.pk
        ) == 2

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_count_by_active_status(self, is_active):
        PaymentMethodTypeFactory(is_active=is_active)
        PaymentMethodTypeFactory(is_active=is_active)
        PaymentMethodTypeFactory(is_active=not is_active)

        assert get_payment_method_type_count(
            is_active=is_active
        ) == 2

    def test_combines_category_and_active_count_filters(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=True,
        )
        PaymentMethodTypeFactory(
            category=category,
            is_active=False,
        )
        PaymentMethodTypeFactory(
            category=other_category,
            is_active=True,
        )

        assert get_payment_method_type_count(
            category_id=category.pk,
            is_active=True,
        ) == 2


class TestPaymentMethodTypeExists:
    def test_returns_true_for_existing_primary_key(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type_exists(
            payment_method_type_id=payment_method_type.pk
        ) is True

    def test_returns_false_for_unknown_primary_key(self):
        assert payment_method_type_exists(
            payment_method_type_id="00000000-0000-0000-0000-000000000001"
        ) is False

    def test_returns_true_for_existing_category(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type_exists(
            category_id=payment_method_type.category_id
        ) is True

    def test_returns_false_for_unknown_category(self):
        assert payment_method_type_exists(
            category_id="00000000-0000-0000-0000-000000000001"
        ) is False

    def test_returns_true_for_existing_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Bank Transfer"
        )

        assert payment_method_type_exists(name="Bank Transfer") is True

    def test_returns_false_for_unknown_name(self):
        assert payment_method_type_exists(
            name="Unknown Payment Type"
        ) is False

    def test_returns_true_for_existing_code(self):
        PaymentMethodTypeFactory(code="bank_transfer")

        assert payment_method_type_exists(code="bank_transfer") is True

    def test_returns_false_for_unknown_code(self):
        assert payment_method_type_exists(code="unknown_code") is False

    def test_returns_true_for_existing_slug(self):
        PaymentMethodTypeFactory(slug="bank-transfer-type")

        assert payment_method_type_exists(
            slug="bank-transfer-type"
        ) is True

    def test_returns_false_for_unknown_slug(self):
        assert payment_method_type_exists(
            slug="unknown-payment-type"
        ) is False

    def test_returns_false_when_no_lookup_values_are_supplied(self):
        assert payment_method_type_exists() is False

    def test_combines_multiple_lookup_conditions(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type_exists(
            payment_method_type_id=payment_method_type.pk,
            category_id=payment_method_type.category_id,
            name=payment_method_type.name,
            code=payment_method_type.code,
            slug=payment_method_type.slug,
        ) is True

    def test_returns_false_when_any_combined_condition_does_not_match(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type_exists(
            payment_method_type_id=payment_method_type.pk,
            code="different_code",
        ) is False

    def test_conditions_must_match_the_same_record(self):
        first = PaymentMethodTypeFactory()
        second = PaymentMethodTypeFactory()

        assert payment_method_type_exists(
            payment_method_type_id=first.pk,
            code=second.code,
        ) is False

    def test_category_and_name_must_match_same_record(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        PaymentMethodTypeFactory(
            category=first_category,
            name="Bank Transfer",
        )
        PaymentMethodTypeFactory(
            category=second_category,
            name="Mobile Money",
        )

        assert payment_method_type_exists(
            category_id=first_category.pk,
            name="Mobile Money",
        ) is False

    def test_can_check_inactive_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        assert payment_method_type_exists(
            payment_method_type_id=payment_method_type.pk
        ) is True


class TestPaymentMethodTypeSelectorQueryOptimization:
    def test_by_id_lookup_uses_one_query_including_category(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.django_assert_num_queries(1):
            result = get_payment_method_type_by_id(payment_method_type.pk)
            category_name = result.category.name

        assert category_name == payment_method_type.category.name

    def test_filtered_queryset_uses_one_query_including_category(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.django_assert_num_queries(1):
            results = list(
                get_payment_method_types(
                    category_id=payment_method_type.category_id
                )
            )
            category_names = [item.category.name for item in results]

        assert category_names == [payment_method_type.category.name]

    def test_search_queryset_uses_one_query_including_category(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Optimized Bank Transfer"
        )

        with pytest.django_assert_num_queries(1):
            results = list(
                search_payment_method_types("Optimized Bank Transfer")
            )
            category_names = [item.category.name for item in results]

        assert category_names == [payment_method_type.category.name]