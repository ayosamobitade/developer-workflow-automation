import pytest
from datetime import timedelta
from decimal import Decimal

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_currency_selector import (
    filter_payment_provider_currencies,
    get_active_payment_provider_currencies,
    get_available_payment_provider_currencies,
    get_default_payment_provider_currencies,
    get_effective_payment_provider_currencies,
    get_expired_payment_provider_currencies,
    get_future_payment_provider_currencies,
    get_payment_provider_currencies,
    get_payment_provider_currencies_by_code,
    get_payment_provider_currencies_by_decimal_places,
    get_payment_provider_currencies_by_name,
    get_payment_provider_currencies_by_provider,
    get_payment_provider_currencies_by_status,
    get_payment_provider_currencies_by_transaction_amount,
    get_payment_provider_currencies_for_operation,
    get_payment_provider_currencies_supporting_collections,
    get_payment_provider_currencies_supporting_cross_border,
    get_payment_provider_currencies_supporting_payouts,
    get_payment_provider_currencies_supporting_refunds,
    get_payment_provider_currencies_with_complete_transaction_limits,
    get_payment_provider_currencies_with_transaction_limits,
    get_payment_provider_currency_by_code,
    get_payment_provider_currency_by_id,
    get_payment_provider_currency_by_provider_and_code,
    get_payment_provider_currency_count,
    get_payment_provider_currency_count_by_code,
    get_payment_provider_currency_count_by_provider,
    get_payment_provider_currency_count_by_status,
    get_payment_provider_currency_decimal_place_counts,
    get_payment_provider_currency_default_count,
    get_payment_provider_currency_display_list,
    get_payment_provider_currency_display_order,
    get_payment_provider_currency_operation_counts,
    get_payment_provider_currency_status_counts,
    payment_provider_currency_exists,
    payment_provider_currency_is_available,
    payment_provider_currency_queryset,
    search_payment_provider_currencies,
)
from core.finance.payment_providers.tests.factories.payment_provider_currency_factory import (
    PaymentProviderCurrencyFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def create_active_currency(**kwargs):
    """Create a valid active currency configuration."""
    defaults = {
        "is_active": True,
        "status": PaymentProviderCurrency.CurrencyStatus.ACTIVE,
    }
    defaults.update(kwargs)
    return PaymentProviderCurrencyFactory(active=True, **defaults)


class TestPaymentProviderCurrencyQueryset:
    def test_returns_queryset(self):
        queryset = payment_provider_currency_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderCurrency

    def test_selects_provider_and_provider_type_relations(self):
        currency = PaymentProviderCurrencyFactory.create()

        queryset = payment_provider_currency_queryset().filter(
            pk=currency.pk,
        )

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                list(queryset)

        retrieved = queryset.get()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                _ = retrieved.provider.name
                _ = retrieved.provider.provider_type

    def test_get_all_returns_optimized_queryset(self):
        currency = PaymentProviderCurrencyFactory.create()

        queryset = get_payment_provider_currencies()

        assert isinstance(queryset, QuerySet)
        assert currency in queryset


class TestPaymentProviderCurrencyLookupSelectors:
    def test_get_by_id_returns_matching_currency(self):
        currency = PaymentProviderCurrencyFactory.create()

        result = get_payment_provider_currency_by_id(currency.pk)

        assert result == currency

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = get_payment_provider_currency_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_get_by_id_returns_none_for_none(self):
        assert get_payment_provider_currency_by_id(None) is None

    def test_get_by_provider_and_code_returns_matching_currency(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )

        result = get_payment_provider_currency_by_provider_and_code(
            currency.provider_id,
            " usd ",
        )

        assert result == currency

    def test_get_by_provider_and_code_returns_none_for_wrong_provider(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )
        other_provider = PaymentProviderFactory.create()

        result = get_payment_provider_currency_by_provider_and_code(
            other_provider.pk,
            "USD",
        )

        assert result is None

    @pytest.mark.parametrize("currency_code", [None, "", "   "])
    def test_get_by_provider_and_code_returns_none_for_blank_code(
        self,
        currency_code,
    ):
        provider = PaymentProviderFactory.create()

        assert (
            get_payment_provider_currency_by_provider_and_code(
                provider.pk,
                currency_code,
            )
            is None
        )

    def test_get_by_code_returns_matching_currency(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="EUR",
        )

        result = get_payment_provider_currency_by_code(" eur ")

        assert result == currency

    def test_get_by_code_returns_first_currency_in_display_order(self):
        first = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
            display_order=1,
        )
        second = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
            display_order=2,
        )

        result = get_payment_provider_currency_by_code("USD")

        expected = min(
            [first, second],
            key=lambda item: (
                item.provider.name,
                item.display_order,
                item.currency_name,
            ),
        )
        assert result == expected

    @pytest.mark.parametrize("currency_code", [None, "", "   "])
    def test_get_by_code_returns_none_for_blank_code(self, currency_code):
        assert get_payment_provider_currency_by_code(currency_code) is None

    def test_get_by_provider_returns_only_provider_currencies(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        currency = PaymentProviderCurrencyFactory.create(
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
        )

        results = get_payment_provider_currencies_by_provider(
            provider.pk,
        )

        assert list(results) == [currency]

    def test_get_by_status_returns_matching_currencies(self):
        pending = PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )
        PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.SUSPENDED,
        )

        results = get_payment_provider_currencies_by_status(
            PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        assert list(results) == [pending]

    def test_get_by_code_returns_all_matching_currencies(self):
        first_provider = PaymentProviderFactory.create()
        second_provider = PaymentProviderFactory.create()

        first = PaymentProviderCurrencyFactory.create(
            provider=first_provider,
            currency_code="GBP",
        )
        second = PaymentProviderCurrencyFactory.create(
            provider=second_provider,
            currency_code="GBP",
        )
        PaymentProviderCurrencyFactory.create(
            provider=second_provider,
            currency_code="EUR",
        )

        results = get_payment_provider_currencies_by_code(" gbp ")

        assert set(results) == {first, second}

    @pytest.mark.parametrize("currency_code", [None, "", "   "])
    def test_get_by_code_returns_empty_queryset_for_blank_code(
        self,
        currency_code,
    ):
        results = get_payment_provider_currencies_by_code(currency_code)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_get_by_name_performs_case_insensitive_search(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_name="Nigerian Naira",
        )
        PaymentProviderCurrencyFactory.create(
            currency_name="United States Dollar",
        )

        results = get_payment_provider_currencies_by_name("naira")

        assert list(results) == [currency]

    @pytest.mark.parametrize("currency_name", [None, "", "   "])
    def test_get_by_name_returns_empty_queryset_for_blank_name(
        self,
        currency_name,
    ):
        results = get_payment_provider_currencies_by_name(currency_name)

        assert isinstance(results, QuerySet)
        assert not results.exists()


class TestPaymentProviderCurrencyStatusAndAvailabilitySelectors:
    def test_get_active_returns_only_active_records_with_active_status(self):
        active = create_active_currency()
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_active_payment_provider_currencies()

        assert list(results) == [active]

    def test_get_available_returns_currently_available_currencies(self):
        available = create_active_currency()
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_available_payment_provider_currencies()

        assert list(results) == [available]

    def test_available_filters_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = create_active_currency(provider=provider)
        create_active_currency(provider=other_provider)

        results = get_available_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_available_filters_by_normalized_currency_code(self):
        matching = create_active_currency(currency_code="USD")
        create_active_currency(currency_code="EUR")

        results = get_available_payment_provider_currencies(
            currency_code=" usd ",
        )

        assert list(results) == [matching]

    def test_available_filters_by_default_flag(self):
        default_currency = create_active_currency(is_default=True)
        create_active_currency(is_default=False)

        results = get_available_payment_provider_currencies(
            is_default=True,
        )

        assert list(results) == [default_currency]

    @pytest.mark.parametrize(
        ("operation", "field_name"),
        [
            ("collections", "supports_collections"),
            ("payouts", "supports_payouts"),
            ("refunds", "supports_refunds"),
            ("cross_border", "supports_cross_border"),
        ],
    )
    def test_available_filters_by_supported_operation(
        self,
        operation,
        field_name,
    ):
        matching = create_active_currency(**{field_name: True})
        create_active_currency(**{field_name: False})

        results = get_available_payment_provider_currencies(
            operation=operation,
        )

        assert list(results) == [matching]

    def test_available_returns_empty_queryset_for_unsupported_operation(self):
        create_active_currency()

        results = get_available_payment_provider_currencies(
            operation="chargebacks",
        )

        assert not results.exists()

    def test_available_excludes_future_currency(self):
        create_active_currency(
            effective_from=timezone.now() + timedelta(days=1),
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_available_payment_provider_currencies()

        assert not results.exists()

    def test_available_excludes_expired_currency(self):
        create_active_currency(
            effective_until=timezone.now() - timedelta(days=1),
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_available_payment_provider_currencies()

        assert not results.exists()

    def test_available_excludes_inactive_provider(self):
        provider = PaymentProviderFactory.create(inactive=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        results = get_available_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert not results.exists()

    def test_available_excludes_disabled_provider(self):
        provider = PaymentProviderFactory.create(disabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        results = get_available_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert not results.exists()

    def test_get_default_returns_only_default_currencies(self):
        default_currency = PaymentProviderCurrencyFactory.create(
            is_default=True,
        )
        PaymentProviderCurrencyFactory.create(
            is_default=False,
        )

        results = get_default_payment_provider_currencies()

        assert list(results) == [default_currency]

    def test_get_default_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            is_default=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            is_default=True,
        )

        results = get_default_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_get_effective_returns_currently_effective_records(self):
        effective = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = get_effective_payment_provider_currencies()

        assert list(results) == [effective]

    def test_get_effective_does_not_require_active_status(self):
        pending = PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_effective_payment_provider_currencies()

        assert list(results) == [pending]

    def test_get_effective_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
        )

        results = get_effective_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_get_expired_returns_records_with_expired_until(self):
        expired = PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_until=None,
        )

        results = get_expired_payment_provider_currencies()

        assert list(results) == [expired]

    def test_get_expired_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            effective_until=timezone.now() - timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = get_expired_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_get_future_returns_records_with_future_start(self):
        future = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() - timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_from=None,
        )

        results = get_future_payment_provider_currencies()

        assert list(results) == [future]

    def test_get_future_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            effective_from=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            effective_from=timezone.now() + timedelta(days=1),
        )

        results = get_future_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]


class TestPaymentProviderCurrencyOperationSelectors:
    @pytest.mark.parametrize(
        ("selector", "field_name"),
        [
            (
                get_payment_provider_currencies_supporting_collections,
                "supports_collections",
            ),
            (
                get_payment_provider_currencies_supporting_payouts,
                "supports_payouts",
            ),
            (
                get_payment_provider_currencies_supporting_refunds,
                "supports_refunds",
            ),
            (
                get_payment_provider_currencies_supporting_cross_border,
                "supports_cross_border",
            ),
        ],
    )
    def test_operation_selectors_return_matching_records(
        self,
        selector,
        field_name,
    ):
        matching = PaymentProviderCurrencyFactory.create(
            **{field_name: True},
        )
        PaymentProviderCurrencyFactory.create(
            **{field_name: False},
        )

        assert list(selector()) == [matching]

    @pytest.mark.parametrize(
        ("selector", "field_name"),
        [
            (
                get_payment_provider_currencies_supporting_collections,
                "supports_collections",
            ),
            (
                get_payment_provider_currencies_supporting_payouts,
                "supports_payouts",
            ),
            (
                get_payment_provider_currencies_supporting_refunds,
                "supports_refunds",
            ),
            (
                get_payment_provider_currencies_supporting_cross_border,
                "supports_cross_border",
            ),
        ],
    )
    def test_operation_selectors_can_filter_by_provider(
        self,
        selector,
        field_name,
    ):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            **{field_name: True},
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            **{field_name: True},
        )

        assert list(selector(provider_id=provider.pk)) == [matching]

    @pytest.mark.parametrize(
        ("operation", "field_name"),
        [
            ("collections", "supports_collections"),
            ("payouts", "supports_payouts"),
            ("refunds", "supports_refunds"),
            ("cross_border", "supports_cross_border"),
        ],
    )
    def test_get_for_operation_returns_matching_records(
        self,
        operation,
        field_name,
    ):
        matching = PaymentProviderCurrencyFactory.create(
            **{field_name: True},
        )
        PaymentProviderCurrencyFactory.create(
            **{field_name: False},
        )

        results = get_payment_provider_currencies_for_operation(operation)

        assert list(results) == [matching]

    def test_get_for_operation_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            supports_payouts=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            supports_payouts=True,
        )

        results = get_payment_provider_currencies_for_operation(
            "payouts",
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_get_for_operation_returns_empty_queryset_for_unknown_operation(self):
        PaymentProviderCurrencyFactory.create()

        results = get_payment_provider_currencies_for_operation(
            "chargebacks",
        )

        assert not results.exists()

    def test_get_for_operation_can_require_availability(self):
        available = create_active_currency(
            supports_payouts=True,
        )
        PaymentProviderCurrencyFactory.create(
            supports_payouts=True,
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_payment_provider_currencies_for_operation(
            "payouts",
            available_only=True,
        )

        assert list(results) == [available]

    def test_get_for_operation_available_only_respects_provider_filter(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = create_active_currency(
            provider=provider,
            supports_collections=True,
        )
        create_active_currency(
            provider=other_provider,
            supports_collections=True,
        )

        results = get_payment_provider_currencies_for_operation(
            "collections",
            provider_id=provider.pk,
            available_only=True,
        )

        assert list(results) == [matching]


class TestPaymentProviderCurrencySearchAndFiltering:
    def test_search_matches_currency_code(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            currency_code="EUR",
        )

        assert list(search_payment_provider_currencies("USD")) == [matching]

    def test_search_matches_currency_name(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_name="Nigerian Naira",
        )
        PaymentProviderCurrencyFactory.create(
            currency_name="Euro",
        )

        assert list(search_payment_provider_currencies("naira")) == [matching]

    def test_search_matches_currency_symbol(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_symbol="₦",
        )
        PaymentProviderCurrencyFactory.create(
            currency_symbol="€",
        )

        assert list(search_payment_provider_currencies("₦")) == [matching]

    def test_search_matches_status(self):
        matching = PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.SUSPENDED,
        )
        PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        assert list(search_payment_provider_currencies("suspended")) == [
            matching
        ]

    def test_search_matches_provider_name(self):
        provider = PaymentProviderFactory.create(
            name="Distinctive Provider",
        )
        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create()

        assert list(search_payment_provider_currencies("Distinctive Provider")) == [
            matching
        ]

    def test_search_matches_provider_code(self):
        provider = PaymentProviderFactory.create(
            code="unique-provider-code",
        )
        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create()

        assert list(search_payment_provider_currencies("unique-provider-code")) == [
            matching
        ]

    @pytest.mark.parametrize("search_term", [None, "", "   "])
    def test_search_returns_empty_queryset_for_blank_term(self, search_term):
        PaymentProviderCurrencyFactory.create()

        results = search_payment_provider_currencies(search_term)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_filter_uses_optimized_queryset_by_default(self):
        currency = PaymentProviderCurrencyFactory.create()

        results = filter_payment_provider_currencies()

        assert currency in results

    def test_filter_accepts_custom_queryset(self):
        first = PaymentProviderCurrencyFactory.create()
        second = PaymentProviderCurrencyFactory.create()

        custom_queryset = PaymentProviderCurrency.objects.filter(
            pk=first.pk,
        )

        results = filter_payment_provider_currencies(
            queryset=custom_queryset,
        )

        assert list(results) == [first]
        assert second not in results

    def test_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
        )

        results = filter_payment_provider_currencies(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_filter_by_normalized_currency_code(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            currency_code="EUR",
        )

        results = filter_payment_provider_currencies(
            currency_code=" usd ",
        )

        assert list(results) == [matching]

    def test_filter_by_currency_name(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_name="Nigerian Naira",
        )
        PaymentProviderCurrencyFactory.create(
            currency_name="Euro",
        )

        results = filter_payment_provider_currencies(
            currency_name="naira",
        )

        assert list(results) == [matching]

    def test_filter_by_currency_symbol(self):
        matching = PaymentProviderCurrencyFactory.create(
            currency_symbol="$",
        )
        PaymentProviderCurrencyFactory.create(
            currency_symbol="€",
        )

        results = filter_payment_provider_currencies(
            currency_symbol="$",
        )

        assert list(results) == [matching]

    def test_filter_by_status(self):
        matching = PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.RESTRICTED,
        )
        PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = filter_payment_provider_currencies(
            status=PaymentProviderCurrency.CurrencyStatus.RESTRICTED,
        )

        assert list(results) == [matching]

    def test_filter_by_boolean_fields_preserves_false_values(self):
        matching = PaymentProviderCurrencyFactory.create(
            is_active=False,
            supports_payouts=False,
        )
        PaymentProviderCurrencyFactory.create(
            is_active=True,
            supports_payouts=True,
        )

        results = filter_payment_provider_currencies(
            is_active=False,
            supports_payouts=False,
        )

        assert list(results) == [matching]

    def test_filter_by_default_flag(self):
        matching = PaymentProviderCurrencyFactory.create(
            is_default=True,
        )
        PaymentProviderCurrencyFactory.create(
            is_default=False,
        )

        results = filter_payment_provider_currencies(
            is_default=True,
        )

        assert list(results) == [matching]

    def test_filter_by_decimal_places(self):
        matching = PaymentProviderCurrencyFactory.create(
            decimal_places=0,
        )
        PaymentProviderCurrencyFactory.create(
            decimal_places=2,
        )

        results = filter_payment_provider_currencies(
            decimal_places=0,
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("field_name", "filter_name"),
        [
            ("supports_collections", "supports_collections"),
            ("supports_payouts", "supports_payouts"),
            ("supports_refunds", "supports_refunds"),
            ("supports_cross_border", "supports_cross_border"),
        ],
    )
    def test_filter_by_operation_support(
        self,
        field_name,
        filter_name,
    ):
        matching = PaymentProviderCurrencyFactory.create(
            **{field_name: True},
        )
        PaymentProviderCurrencyFactory.create(
            **{field_name: False},
        )

        results = filter_payment_provider_currencies(
            **{filter_name: True},
        )

        assert list(results) == [matching]

    def test_filter_effective_only(self):
        effective = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = filter_payment_provider_currencies(
            effective_only=True,
        )

        assert list(results) == [effective]

    def test_filter_available_only(self):
        available = create_active_currency()
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = filter_payment_provider_currencies(
            available_only=True,
        )

        assert list(results) == [available]

    @pytest.mark.parametrize(
        ("operation", "field_name"),
        [
            ("collections", "supports_collections"),
            ("payouts", "supports_payouts"),
            ("refunds", "supports_refunds"),
            ("cross_border", "supports_cross_border"),
        ],
    )
    def test_filter_by_operation_name(self, operation, field_name):
        matching = PaymentProviderCurrencyFactory.create(
            **{field_name: True},
        )
        PaymentProviderCurrencyFactory.create(
            **{field_name: False},
        )

        results = filter_payment_provider_currencies(
            operation=operation,
        )

        assert list(results) == [matching]

    def test_filter_unknown_operation_returns_empty_queryset(self):
        PaymentProviderCurrencyFactory.create()

        results = filter_payment_provider_currencies(
            operation="chargebacks",
        )

        assert not results.exists()

    def test_filter_combines_multiple_conditions(self):
        provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
            currency_name="United States Dollar",
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            is_active=True,
            decimal_places=2,
            supports_collections=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
            currency_name="Euro",
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            is_active=True,
            decimal_places=2,
            supports_collections=True,
        )

        results = filter_payment_provider_currencies(
            provider_id=provider.pk,
            currency_code="USD",
            currency_name="Dollar",
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            is_active=True,
            decimal_places=2,
            supports_collections=True,
        )

        assert list(results) == [matching]


class TestPaymentProviderCurrencyAggregationSelectors:
    def test_count_returns_total_records(self):
        PaymentProviderCurrencyFactory.create_batch(3)

        assert get_payment_provider_currency_count() == 3

    def test_count_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create_batch(
            2,
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
        )

        assert get_payment_provider_currency_count(provider.pk) == 2

    def test_count_by_status_returns_grouped_counts(self):
        PaymentProviderCurrencyFactory.create_batch(
            2,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )
        PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        results = get_payment_provider_currency_count_by_status()

        assert results == {
            PaymentProviderCurrency.CurrencyStatus.PENDING: 2,
            PaymentProviderCurrency.CurrencyStatus.ACTIVE: 1,
        }

    def test_count_by_status_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create_batch(
            2,
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        results = get_payment_provider_currency_count_by_status(
            provider_id=provider.pk,
        )

        assert results == {
            PaymentProviderCurrency.CurrencyStatus.PENDING: 2,
        }

    def test_count_by_code_returns_grouped_counts(self):
        first_provider = PaymentProviderFactory.create()
        second_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create(
            provider=first_provider,
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            provider=second_provider,
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            currency_code="EUR",
        )

        results = get_payment_provider_currency_count_by_code()

        assert results == {
            "USD": 2,
            "EUR": 1,
        }

    def test_count_by_code_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            currency_code="USD",
        )

        results = get_payment_provider_currency_count_by_code(
            provider_id=provider.pk,
        )

        assert results == {
            "USD": 1,
            "EUR": 1,
        }

    def test_count_by_provider_returns_provider_groupings(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create_batch(
            2,
            provider=provider,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
        )

        results = list(get_payment_provider_currency_count_by_provider())

        counts = {
            item["provider_id"]: item["count"]
            for item in results
        }

        assert counts == {
            provider.pk: 2,
            other_provider.pk: 1,
        }

    def test_status_counts_includes_all_supported_statuses(self):
        PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )
        PaymentProviderCurrencyFactory.create_batch(
            2,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_payment_provider_currency_status_counts()

        assert results == {
            PaymentProviderCurrency.CurrencyStatus.ACTIVE: 1,
            PaymentProviderCurrency.CurrencyStatus.INACTIVE: 0,
            PaymentProviderCurrency.CurrencyStatus.PENDING: 2,
            PaymentProviderCurrency.CurrencyStatus.SUSPENDED: 0,
            PaymentProviderCurrency.CurrencyStatus.RESTRICTED: 0,
        }

    def test_status_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create(
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_payment_provider_currency_status_counts(
            provider_id=provider.pk,
        )

        assert results == {
            PaymentProviderCurrency.CurrencyStatus.ACTIVE: 1,
            PaymentProviderCurrency.CurrencyStatus.INACTIVE: 0,
            PaymentProviderCurrency.CurrencyStatus.PENDING: 0,
            PaymentProviderCurrency.CurrencyStatus.SUSPENDED: 0,
            PaymentProviderCurrency.CurrencyStatus.RESTRICTED: 0,
        }

    def test_operation_counts_returns_counts_for_each_operation(self):
        PaymentProviderCurrencyFactory.create(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=True,
            supports_cross_border=False,
        )
        PaymentProviderCurrencyFactory.create(
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )

        results = get_payment_provider_currency_operation_counts()

        assert results == {
            "collections": 1,
            "payouts": 1,
            "refunds": 1,
            "cross_border": 1,
        }

    def test_operation_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create(
            provider=provider,
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=True,
            supports_cross_border=False,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )

        results = get_payment_provider_currency_operation_counts(
            provider_id=provider.pk,
        )

        assert results == {
            "collections": 1,
            "payouts": 0,
            "refunds": 1,
            "cross_border": 0,
        }

    def test_default_count_returns_number_of_default_currencies(self):
        PaymentProviderCurrencyFactory.create_batch(
            2,
            is_default=True,
        )
        PaymentProviderCurrencyFactory.create(
            is_default=False,
        )

        assert get_payment_provider_currency_default_count() == 2

    def test_default_count_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create(
            provider=provider,
            is_default=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            is_default=True,
        )

        assert get_payment_provider_currency_default_count(
            provider_id=provider.pk,
        ) == 1

    def test_decimal_place_counts_returns_grouped_counts(self):
        PaymentProviderCurrencyFactory.create_batch(
            2,
            decimal_places=2,
        )
        PaymentProviderCurrencyFactory.create(
            decimal_places=0,
        )
        PaymentProviderCurrencyFactory.create(
            decimal_places=3,
        )

        results = get_payment_provider_currency_decimal_place_counts()

        assert results == {
            0: 1,
            2: 2,
            3: 1,
        }

    def test_decimal_place_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        PaymentProviderCurrencyFactory.create_batch(
            2,
            provider=provider,
            decimal_places=2,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            decimal_places=0,
        )

        results = get_payment_provider_currency_decimal_place_counts(
            provider_id=provider.pk,
        )

        assert results == {2: 2}


class TestPaymentProviderCurrencyExistenceAndAvailability:
    def test_exists_returns_true_for_existing_provider_currency(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )

        assert payment_provider_currency_exists(
            currency.provider_id,
            " usd ",
        )

    def test_exists_returns_false_for_missing_currency(self):
        provider = PaymentProviderFactory.create()

        assert not payment_provider_currency_exists(
            provider.pk,
            "USD",
        )

    @pytest.mark.parametrize("currency_code", [None, "", "   "])
    def test_exists_returns_false_for_blank_code(self, currency_code):
        provider = PaymentProviderFactory.create()

        assert not payment_provider_currency_exists(
            provider.pk,
            currency_code,
        )

    def test_is_available_returns_true_for_available_currency(self):
        currency = create_active_currency(
            currency_code="USD",
        )

        assert payment_provider_currency_is_available(
            currency.provider_id,
            " usd ",
        )

    def test_is_available_returns_false_for_inactive_currency(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        assert not payment_provider_currency_is_available(
            currency.provider_id,
            "USD",
        )

    def test_is_available_returns_false_for_unknown_currency(self):
        provider = PaymentProviderFactory.create()

        assert not payment_provider_currency_is_available(
            provider.pk,
            "USD",
        )

    @pytest.mark.parametrize(
        ("operation", "field_name"),
        [
            ("collections", "supports_collections"),
            ("payouts", "supports_payouts"),
            ("refunds", "supports_refunds"),
            ("cross_border", "supports_cross_border"),
        ],
    )
    def test_is_available_checks_requested_operation(
        self,
        operation,
        field_name,
    ):
        currency = create_active_currency(
            currency_code="USD",
            **{field_name: True},
        )

        assert payment_provider_currency_is_available(
            currency.provider_id,
            "USD",
            operation=operation,
        )

    def test_is_available_returns_false_when_operation_is_unsupported(self):
        currency = create_active_currency(
            currency_code="USD",
            supports_payouts=False,
        )

        assert not payment_provider_currency_is_available(
            currency.provider_id,
            "USD",
            operation="payouts",
        )

    def test_is_available_returns_false_for_unknown_operation(self):
        currency = create_active_currency(
            currency_code="USD",
        )

        assert not payment_provider_currency_is_available(
            currency.provider_id,
            "USD",
            operation="chargebacks",
        )

    @pytest.mark.parametrize("currency_code", [None, "", "   "])
    def test_is_available_returns_false_for_blank_code(self, currency_code):
        provider = PaymentProviderFactory.create()

        assert not payment_provider_currency_is_available(
            provider.pk,
            currency_code,
        )


class TestPaymentProviderCurrencyDisplaySelectors:
    def test_display_list_orders_by_provider_display_order_and_name(self):
        provider = PaymentProviderFactory.create()

        later = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_name="Zeta Currency",
            display_order=2,
        )
        earlier = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_name="Alpha Currency",
            display_order=1,
        )

        results = list(
            get_payment_provider_currency_display_list(
                provider_id=provider.pk,
            )
        )

        assert results == [earlier, later]

    def test_display_list_can_filter_active_only(self):
        active = create_active_currency()
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_payment_provider_currency_display_list(
            active_only=True,
        )

        assert list(results) == [active]

    def test_display_list_can_filter_available_only(self):
        available = create_active_currency()
        PaymentProviderCurrencyFactory.create(
            is_active=False,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = get_payment_provider_currency_display_list(
            available_only=True,
        )

        assert list(results) == [available]

    def test_display_list_can_combine_provider_and_availability_filters(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = create_active_currency(provider=provider)
        create_active_currency(provider=other_provider)

        results = get_payment_provider_currency_display_list(
            provider_id=provider.pk,
            active_only=True,
            available_only=True,
        )

        assert list(results) == [matching]

    def test_display_order_returns_provider_currencies_in_configured_order(self):
        provider = PaymentProviderFactory.create()

        second = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_name="Second Currency",
            display_order=2,
        )
        first = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_name="First Currency",
            display_order=1,
        )

        results = get_payment_provider_currency_display_order(provider.pk)

        assert list(results) == [first, second]


class TestPaymentProviderCurrencyTransactionLimitSelectors:
    def test_with_transaction_limits_returns_records_with_either_limit(self):
        minimum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=None,
        )
        maximum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=None,
            maximum_transaction_amount=Decimal("100.00"),
        )
        PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=None,
            maximum_transaction_amount=None,
        )

        results = get_payment_provider_currencies_with_transaction_limits()

        assert set(results) == {minimum_only, maximum_only}

    def test_with_transaction_limits_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            minimum_transaction_amount=Decimal("10.00"),
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            maximum_transaction_amount=Decimal("100.00"),
        )

        results = get_payment_provider_currencies_with_transaction_limits(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_with_complete_limits_requires_both_limits(self):
        complete = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )
        PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=None,
        )
        PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=None,
            maximum_transaction_amount=Decimal("100.00"),
        )

        results = get_payment_provider_currencies_with_complete_transaction_limits()

        assert list(results) == [complete]

    def test_with_complete_limits_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )

        results = get_payment_provider_currencies_with_complete_transaction_limits(
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_by_transaction_amount_includes_amount_within_limits(self):
        matching = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )
        PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("101.00"),
            maximum_transaction_amount=Decimal("200.00"),
        )

        results = get_payment_provider_currencies_by_transaction_amount(
            Decimal("50.00"),
        )

        assert list(results) == [matching]

    def test_by_transaction_amount_includes_boundary_values(self):
        minimum_boundary = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("20.00"),
        )
        maximum_boundary = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("20.00"),
            maximum_transaction_amount=Decimal("30.00"),
        )

        results = get_payment_provider_currencies_by_transaction_amount(
            Decimal("20.00"),
        )

        assert set(results) == {minimum_boundary, maximum_boundary}

    def test_by_transaction_amount_treats_missing_limits_as_unbounded(self):
        no_limits = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=None,
            maximum_transaction_amount=None,
        )
        minimum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=None,
        )
        maximum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=None,
            maximum_transaction_amount=Decimal("100.00"),
        )

        results = get_payment_provider_currencies_by_transaction_amount(
            Decimal("50.00"),
        )

        assert set(results) == {no_limits, minimum_only, maximum_only}

    def test_by_transaction_amount_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            minimum_transaction_amount=Decimal("10.00"),
            maximum_transaction_amount=Decimal("100.00"),
        )

        results = get_payment_provider_currencies_by_transaction_amount(
            Decimal("50.00"),
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_by_transaction_amount_returns_empty_queryset_for_none(self):
        PaymentProviderCurrencyFactory.create()

        results = get_payment_provider_currencies_by_transaction_amount(None)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_by_decimal_places_returns_matching_records(self):
        matching = PaymentProviderCurrencyFactory.create(
            decimal_places=0,
        )
        PaymentProviderCurrencyFactory.create(
            decimal_places=2,
        )

        results = get_payment_provider_currencies_by_decimal_places(0)

        assert list(results) == [matching]

    def test_by_decimal_places_can_filter_by_provider(self):
        provider = PaymentProviderFactory.create()
        other_provider = PaymentProviderFactory.create()

        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            decimal_places=3,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            decimal_places=3,
        )

        results = get_payment_provider_currencies_by_decimal_places(
            3,
            provider_id=provider.pk,
        )

        assert list(results) == [matching]