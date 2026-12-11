from datetime import date

import pytest
from django.db.models import QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_payment_method import (
    CardPaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_payment_method_selector import (
    card_payment_method_exists,
    filter_card_payment_methods,
    get_available_card_payment_methods,
    get_card_payment_method_by_card_token,
    get_card_payment_method_by_id,
    get_card_payment_method_by_payment_method_id,
    get_card_payment_method_by_provider_reference,
    get_card_payment_method_queryset,
    get_card_payment_methods_by_card_type,
    get_card_payment_methods_by_country,
    get_card_payment_methods_by_funding_type,
    get_card_payment_methods_by_issuer,
    get_card_payment_methods_by_network,
    get_card_payment_methods_by_payment_method_ids,
    get_card_payment_methods_by_payment_method_status,
    get_card_payment_methods_by_verification_status,
    get_card_payment_methods_expiring_in_month,
    get_card_payment_methods_queryset_for_payment_method,
    get_card_payment_methods_with_known_expiry,
    get_card_payment_methods_with_unknown_expiry,
    get_commercial_card_payment_methods,
    get_contactless_card_payment_methods,
    get_expired_card_payment_methods,
    get_latest_card_payment_methods,
    get_network_tokenized_card_payment_methods,
    get_non_tokenized_card_payment_methods,
    get_ordered_card_payment_methods,
    get_physical_card_payment_methods,
    get_tokenized_card_payment_methods,
    get_unavailable_card_payment_methods,
    get_unexpired_card_payment_methods,
    get_unverified_card_payment_methods,
    get_verified_card_payment_methods,
    get_virtual_card_payment_methods,
    search_card_payment_methods,
)
from core.finance.payment_methods.tests.factories.card_payment_method_factory import (
    CardNetworkFactory,
    CardPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


class TestGetCardPaymentMethodQueryset:
    def test_returns_queryset(self):
        queryset = get_card_payment_method_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is CardPaymentMethod

    def test_returns_all_card_payment_methods(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()

        results = get_card_payment_method_queryset()

        assert set(results) == {first, second}

    def test_uses_default_ordering(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()

        results = list(get_card_payment_method_queryset())

        assert results == sorted(
            [first, second],
            key=lambda item: (-item.created_at.timestamp(), str(item.pk)),
        )

    def test_can_disable_related_object_optimization(self):
        queryset = get_card_payment_method_queryset(optimize=False)

        assert isinstance(queryset, QuerySet)
        assert queryset.model is CardPaymentMethod

    def test_eagerly_loads_related_objects_when_optimized(self):
        card_payment_method = CardPaymentMethodFactory.create()

        result = get_card_payment_method_queryset().get(
            pk=card_payment_method.pk,
        )

        assert result.payment_method_id == card_payment_method.payment_method_id
        assert result.card_network_id == card_payment_method.card_network_id


class TestGetCardPaymentMethodByIdentifiers:
    def test_gets_card_payment_method_by_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        result = get_card_payment_method_by_id(card_payment_method.pk)

        assert result == card_payment_method

    def test_returns_none_for_unknown_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        result = get_card_payment_method_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None
        assert card_payment_method.pk is not None

    def test_gets_card_payment_method_by_payment_method_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        result = get_card_payment_method_by_payment_method_id(
            card_payment_method.payment_method_id,
        )

        assert result == card_payment_method

    def test_returns_none_for_unknown_payment_method_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        result = get_card_payment_method_by_payment_method_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None
        assert card_payment_method.pk is not None

    def test_gets_card_payment_method_by_card_token(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="provider-token-123",
        )

        result = get_card_payment_method_by_card_token(
            "provider-token-123",
        )

        assert result == card_payment_method

    @pytest.mark.parametrize("value", ["", " ", None])
    def test_card_token_lookup_returns_none_for_empty_input(self, value):
        assert get_card_payment_method_by_card_token(value) is None

    def test_card_token_lookup_strips_input(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="provider-token-456",
        )

        result = get_card_payment_method_by_card_token(
            "  provider-token-456  ",
        )

        assert result == card_payment_method

    def test_gets_card_payment_method_by_provider_reference(self):
        card_payment_method = CardPaymentMethodFactory.create(
            provider_payment_method_reference="provider-method-123",
        )

        result = get_card_payment_method_by_provider_reference(
            "provider-method-123",
        )

        assert result == card_payment_method

    @pytest.mark.parametrize("value", ["", " ", None])
    def test_provider_reference_lookup_returns_none_for_empty_input(self, value):
        assert get_card_payment_method_by_provider_reference(value) is None

    def test_provider_reference_lookup_strips_input(self):
        card_payment_method = CardPaymentMethodFactory.create(
            provider_payment_method_reference="provider-method-456",
        )

        result = get_card_payment_method_by_provider_reference(
            "  provider-method-456  ",
        )

        assert result == card_payment_method

    def test_lookup_functions_support_optimize_false(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="unoptimized-token",
        )

        assert get_card_payment_method_by_id(
            card_payment_method.pk,
            optimize=False,
        ) == card_payment_method
        assert get_card_payment_method_by_payment_method_id(
            card_payment_method.payment_method_id,
            optimize=False,
        ) == card_payment_method
        assert get_card_payment_method_by_card_token(
            "unoptimized-token",
            optimize=False,
        ) == card_payment_method
        assert get_card_payment_method_by_provider_reference(
            card_payment_method.provider_payment_method_reference,
            optimize=False,
        ) is None


class TestGetCardPaymentMethodsByPaymentMethodIds:
    def test_returns_records_for_supplied_payment_method_ids(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        results = get_card_payment_methods_by_payment_method_ids(
            [
                first.payment_method_id,
                second.payment_method_id,
            ],
        )

        assert set(results) == {first, second}

    def test_returns_empty_queryset_for_empty_ids(self):
        CardPaymentMethodFactory.create()

        results = get_card_payment_methods_by_payment_method_ids([])

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_supports_optimize_false(self):
        card_payment_method = CardPaymentMethodFactory.create()

        results = get_card_payment_methods_by_payment_method_ids(
            [card_payment_method.payment_method_id],
            optimize=False,
        )

        assert list(results) == [card_payment_method]


class TestFilterCardPaymentMethods:
    def test_returns_all_records_when_no_filters_are_supplied(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()

        assert set(filter_card_payment_methods()) == {first, second}

    def test_can_filter_using_a_supplied_queryset(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()

        results = filter_card_payment_methods(
            queryset=CardPaymentMethod.objects.filter(pk=first.pk),
        )

        assert list(results) == [first]
        assert second not in results

    def test_filters_by_payment_method_id(self):
        first = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        results = filter_card_payment_methods(
            payment_method_id=first.payment_method_id,
        )

        assert list(results) == [first]

    def test_filters_by_card_network_id(self):
        network = CardNetworkFactory.create()
        expected = CardPaymentMethodFactory.create(card_network=network)
        CardPaymentMethodFactory.create()

        results = filter_card_payment_methods(
            card_network_id=network.pk,
        )

        assert list(results) == [expected]

    def test_filters_by_card_issuer_id_when_supplied(self):
        card_payment_method = CardPaymentMethodFactory.create()

        results = filter_card_payment_methods(
            card_issuer_id=card_payment_method.card_issuer_id,
        )

        assert not results.exists()

    def test_filters_by_card_type(self):
        expected = CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.DEBIT,
        )
        CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.CREDIT,
        )

        results = filter_card_payment_methods(
            card_type=CardPaymentMethod.CardType.DEBIT,
        )

        assert list(results) == [expected]

    def test_filters_by_funding_type(self):
        expected = CardPaymentMethodFactory.create(
            funding_type=CardPaymentMethod.FundingType.PREPAID,
        )
        CardPaymentMethodFactory.create(
            funding_type=CardPaymentMethod.FundingType.CREDIT,
        )

        results = filter_card_payment_methods(
            funding_type=CardPaymentMethod.FundingType.PREPAID,
        )

        assert list(results) == [expected]

    def test_filters_by_entry_mode(self):
        expected = CardPaymentMethodFactory.create(
            entry_mode=CardPaymentMethod.EntryMode.CONTACTLESS,
        )
        CardPaymentMethodFactory.create(
            entry_mode=CardPaymentMethod.EntryMode.CHIP,
        )

        results = filter_card_payment_methods(
            entry_mode=CardPaymentMethod.EntryMode.CONTACTLESS,
        )

        assert list(results) == [expected]

    def test_filters_by_country_and_normalizes_input(self):
        expected = CardPaymentMethodFactory.create(
            issuing_country_code="GB",
        )
        CardPaymentMethodFactory.create(
            issuing_country_code="US",
        )

        results = filter_card_payment_methods(
            issuing_country_code=" gb ",
        )

        assert list(results) == [expected]

    def test_filters_by_last_four_and_strips_input(self):
        expected = CardPaymentMethodFactory.create(last_four="1234")
        CardPaymentMethodFactory.create(last_four="5678")

        results = filter_card_payment_methods(last_four=" 1234 ")

        assert list(results) == [expected]

    def test_filters_by_first_six_and_strips_input(self):
        expected = CardPaymentMethodFactory.create(first_six="123456")
        CardPaymentMethodFactory.create(first_six="654321")

        results = filter_card_payment_methods(first_six=" 123456 ")

        assert list(results) == [expected]

    def test_filters_by_card_token_and_strips_input(self):
        expected = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="token-one",
        )
        CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="token-two",
        )

        results = filter_card_payment_methods(
            card_token=" token-one ",
        )

        assert list(results) == [expected]

    @pytest.mark.parametrize(
        ("field", "filter_name"),
        [
            ("is_tokenized", "is_tokenized"),
            ("is_virtual", "is_virtual"),
            ("is_commercial", "is_commercial"),
            ("is_contactless", "is_contactless"),
            ("is_network_tokenized", "is_network_tokenized"),
        ],
    )
    def test_filters_boolean_card_attributes(self, field, filter_name):
        expected = CardPaymentMethodFactory.create(**{field: True})
        CardPaymentMethodFactory.create(**{field: False})

        results = filter_card_payment_methods(**{filter_name: True})

        assert list(results) == [expected]

    def test_can_combine_multiple_filters(self):
        expected = CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.DEBIT,
            funding_type=CardPaymentMethod.FundingType.DEBIT,
            issuing_country_code="NG",
            is_virtual=True,
        )
        CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.DEBIT,
            funding_type=CardPaymentMethod.FundingType.DEBIT,
            issuing_country_code="US",
            is_virtual=True,
        )
        CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.CREDIT,
            funding_type=CardPaymentMethod.FundingType.CREDIT,
            issuing_country_code="NG",
            is_virtual=True,
        )

        results = filter_card_payment_methods(
            card_type=CardPaymentMethod.CardType.DEBIT,
            funding_type=CardPaymentMethod.FundingType.DEBIT,
            issuing_country_code="ng",
            is_virtual=True,
        )

        assert list(results) == [expected]

    def test_filters_by_related_payment_method_active_flag(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(is_active=False)

        results = filter_card_payment_methods(
            payment_method_is_active=False,
        )

        assert list(results) == [expected]

    def test_filters_by_related_payment_method_status(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(status="INACTIVE", is_active=False)

        results = filter_card_payment_methods(
            payment_method_status="INACTIVE",
        )

        assert list(results) == [expected]

    def test_filters_by_related_verification_status(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(verification_status="NOT_REQUIRED")

        results = filter_card_payment_methods(
            payment_method_verification_status="NOT_REQUIRED",
        )

        assert set(results) == {expected}

    def test_filter_can_disable_optimization(self):
        card_payment_method = CardPaymentMethodFactory.create()

        results = filter_card_payment_methods(
            card_type=card_payment_method.card_type,
            optimize=False,
        )

        assert card_payment_method in results


class TestGetCardPaymentMethodsByNetworkAndClassification:
    def test_gets_card_payment_methods_by_network(self):
        network = CardNetworkFactory.create()
        expected = CardPaymentMethodFactory.create(card_network=network)
        CardPaymentMethodFactory.create()

        results = get_card_payment_methods_by_network(network.pk)

        assert list(results) == [expected]

    def test_network_lookup_returns_empty_for_none(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_network(None).exists()

    def test_gets_card_payment_methods_by_issuer(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_issuer(None).exists()

    def test_gets_card_payment_methods_by_card_type(self):
        expected = CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.PREPAID,
        )
        CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.CREDIT,
        )

        results = get_card_payment_methods_by_card_type(
            CardPaymentMethod.CardType.PREPAID,
        )

        assert list(results) == [expected]

    def test_card_type_lookup_returns_empty_for_empty_value(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_card_type("").exists()

    def test_gets_card_payment_methods_by_funding_type(self):
        expected = CardPaymentMethodFactory.create(
            funding_type=CardPaymentMethod.FundingType.DEFERRED_DEBIT,
        )
        CardPaymentMethodFactory.create(
            funding_type=CardPaymentMethod.FundingType.CREDIT,
        )

        results = get_card_payment_methods_by_funding_type(
            CardPaymentMethod.FundingType.DEFERRED_DEBIT,
        )

        assert list(results) == [expected]

    def test_funding_type_lookup_returns_empty_for_empty_value(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_funding_type("").exists()

    def test_gets_card_payment_methods_by_country(self):
        expected = CardPaymentMethodFactory.create(
            issuing_country_code="NG",
        )
        CardPaymentMethodFactory.create(
            issuing_country_code="US",
        )

        results = get_card_payment_methods_by_country(" ng ")

        assert list(results) == [expected]

    @pytest.mark.parametrize("country_code", ["", " ", None])
    def test_country_lookup_returns_empty_for_empty_value(self, country_code):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_country(country_code).exists()


class TestCardPaymentMethodFeatureSelectors:
    def test_gets_tokenized_cards(self):
        expected = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="tokenized-card",
        )
        CardPaymentMethodFactory.create(is_tokenized=False)

        assert list(get_tokenized_card_payment_methods()) == [expected]

    def test_gets_non_tokenized_cards(self):
        expected = CardPaymentMethodFactory.create(is_tokenized=False)
        CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="tokenized-card",
        )

        assert list(get_non_tokenized_card_payment_methods()) == [expected]

    def test_gets_virtual_cards(self):
        expected = CardPaymentMethodFactory.create(is_virtual=True)
        CardPaymentMethodFactory.create(is_virtual=False)

        assert list(get_virtual_card_payment_methods()) == [expected]

    def test_gets_physical_cards(self):
        expected = CardPaymentMethodFactory.create(is_virtual=False)
        CardPaymentMethodFactory.create(is_virtual=True)

        assert list(get_physical_card_payment_methods()) == [expected]

    def test_gets_commercial_cards(self):
        expected = CardPaymentMethodFactory.create(is_commercial=True)
        CardPaymentMethodFactory.create(is_commercial=False)

        assert list(get_commercial_card_payment_methods()) == [expected]

    def test_gets_contactless_cards(self):
        expected = CardPaymentMethodFactory.create(is_contactless=True)
        CardPaymentMethodFactory.create(is_contactless=False)

        assert list(get_contactless_card_payment_methods()) == [expected]

    def test_gets_network_tokenized_cards(self):
        expected = CardPaymentMethodFactory.create(
            is_network_tokenized=True,
        )
        CardPaymentMethodFactory.create(
            is_network_tokenized=False,
        )

        assert list(
            get_network_tokenized_card_payment_methods()
        ) == [expected]


class TestCardPaymentMethodExpirySelectors:
    def test_gets_cards_with_known_expiry(self):
        expected = CardPaymentMethodFactory.create(
            expiry_month=5,
            expiry_year=2030,
        )
        CardPaymentMethodFactory.create(
            expiry_month=None,
            expiry_year=None,
        )

        assert list(get_card_payment_methods_with_known_expiry()) == [expected]

    def test_gets_cards_with_unknown_expiry(self):
        expected = CardPaymentMethodFactory.create(
            expiry_month=None,
            expiry_year=None,
        )
        CardPaymentMethodFactory.create(
            expiry_month=5,
            expiry_year=2030,
        )

        assert list(
            get_card_payment_methods_with_unknown_expiry()
        ) == [expected]

    def test_gets_expired_cards_before_as_of_month(self):
        expired = CardPaymentMethodFactory.create(
            expiry_month=4,
            expiry_year=2030,
        )
        CardPaymentMethodFactory.create(
            expiry_month=5,
            expiry_year=2030,
        )
        CardPaymentMethodFactory.create(
            expiry_month=None,
            expiry_year=None,
        )

        results = get_expired_card_payment_methods(
            as_of=date(2030, 5, 1),
        )

        assert list(results) == [expired]

    def test_expiration_month_is_not_expired_during_that_month(self):
        current_month = CardPaymentMethodFactory.create(
            expiry_month=5,
            expiry_year=2030,
        )

        results = get_expired_card_payment_methods(
            as_of=date(2030, 5, 31),
        )

        assert current_month not in results

    def test_gets_cards_with_future_expiry(self):
        future = CardPaymentMethodFactory.create(
            expiry_month=6,
            expiry_year=2030,
        )
        CardPaymentMethodFactory.create(
            expiry_month=4,
            expiry_year=2030,
        )

        results = get_unexpired_card_payment_methods(
            as_of=date(2030, 5, 1),
        )

        assert future in results
        assert results.count() == 2

    def test_unexpired_selector_includes_unknown_expiry(self):
        unknown = CardPaymentMethodFactory.create(
            expiry_month=None,
            expiry_year=None,
        )
        expired = CardPaymentMethodFactory.create(
            expiry_month=4,
            expiry_year=2030,
        )

        results = get_unexpired_card_payment_methods(
            as_of=date(2030, 5, 1),
        )

        assert unknown in results
        assert expired not in results

    def test_gets_cards_expiring_in_requested_month(self):
        expected = CardPaymentMethodFactory.create(
            expiry_month=8,
            expiry_year=2031,
        )
        CardPaymentMethodFactory.create(
            expiry_month=9,
            expiry_year=2031,
        )
        CardPaymentMethodFactory.create(
            expiry_month=8,
            expiry_year=2030,
        )

        results = get_card_payment_methods_expiring_in_month(
            8,
            2031,
        )

        assert list(results) == [expected]

    @pytest.mark.parametrize(
        ("month", "year"),
        [
            (0, 2030),
            (13, 2030),
            (1, 1999),
            (12, 1900),
        ],
    )
    def test_invalid_expiry_month_or_year_returns_empty_queryset(
        self,
        month,
        year,
    ):
        CardPaymentMethodFactory.create(
            expiry_month=month if 1 <= month <= 12 else 1,
            expiry_year=2030,
        )

        assert not get_card_payment_methods_expiring_in_month(
            month,
            year,
        ).exists()


class TestSearchCardPaymentMethods:
    def test_searches_by_cardholder_name(self):
        expected = CardPaymentMethodFactory.create(
            cardholder_name="Ada Lovelace",
        )
        CardPaymentMethodFactory.create(
            cardholder_name="Grace Hopper",
        )

        results = search_card_payment_methods("Ada")

        assert list(results) == [expected]

    def test_searches_by_last_four(self):
        expected = CardPaymentMethodFactory.create(last_four="9876")
        CardPaymentMethodFactory.create(last_four="1234")

        results = search_card_payment_methods("9876")

        assert list(results) == [expected]

    def test_searches_by_first_six(self):
        expected = CardPaymentMethodFactory.create(first_six="654321")
        CardPaymentMethodFactory.create(first_six="123456")

        results = search_card_payment_methods("654321")

        assert list(results) == [expected]

    def test_searches_by_issuing_country_code(self):
        expected = CardPaymentMethodFactory.create(
            issuing_country_code="NG",
        )
        CardPaymentMethodFactory.create(
            issuing_country_code="US",
        )

        results = search_card_payment_methods("NG")

        assert list(results) == [expected]

    def test_searches_by_issuing_country_name(self):
        expected = CardPaymentMethodFactory.create(
            issuing_country_name="United Kingdom",
        )
        CardPaymentMethodFactory.create(
            issuing_country_name="United States",
        )

        results = search_card_payment_methods("Kingdom")

        assert list(results) == [expected]

    def test_searches_by_card_network_name(self):
        network = CardNetworkFactory.create(
            name="Distinctive Network",
            display_name="Distinctive Cards",
        )
        expected = CardPaymentMethodFactory.create(card_network=network)
        CardPaymentMethodFactory.create()

        results = search_card_payment_methods("Distinctive Network")

        assert list(results) == [expected]

    def test_searches_by_card_network_display_name(self):
        network = CardNetworkFactory.create(
            name="Another Network",
            display_name="Distinctive Display",
        )
        expected = CardPaymentMethodFactory.create(card_network=network)
        CardPaymentMethodFactory.create()

        results = search_card_payment_methods("Distinctive Display")

        assert list(results) == [expected]

    def test_searches_by_related_payment_method_display_name(self):
        expected = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(display_name="Unique Payment Display")
        CardPaymentMethodFactory.create()

        results = search_card_payment_methods("Unique Payment Display")

        assert list(results) == [expected]

    def test_searches_by_related_payment_method_nickname(self):
        expected = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(nickname="Primary Wallet Card")
        CardPaymentMethodFactory.create()

        results = search_card_payment_methods("Primary Wallet Card")

        assert list(results) == [expected]

    def test_searches_by_provider_payment_method_reference(self):
        expected = CardPaymentMethodFactory.create(
            provider_payment_method_reference="unique-method-reference",
        )
        CardPaymentMethodFactory.create(
            provider_payment_method_reference="other-method-reference",
        )

        results = search_card_payment_methods("unique-method-reference")

        assert list(results) == [expected]

    def test_searches_by_provider_customer_reference(self):
        expected = CardPaymentMethodFactory.create(
            provider_customer_reference="unique-customer-reference",
        )
        CardPaymentMethodFactory.create(
            provider_customer_reference="other-customer-reference",
        )

        results = search_card_payment_methods("unique-customer-reference")

        assert list(results) == [expected]

    @pytest.mark.parametrize("search_term", ["", " ", None])
    def test_empty_search_term_returns_empty_queryset(self, search_term):
        CardPaymentMethodFactory.create()

        results = search_card_payment_methods(search_term)

        assert isinstance(results, QuerySet)
        assert not results.exists()

    def test_search_results_are_distinct(self):
        network = CardNetworkFactory.create(
            name="Matching Network",
            display_name="Matching Display",
        )
        expected = CardPaymentMethodFactory.create(
            card_network=network,
            cardholder_name="Matching Cardholder",
        )

        results = search_card_payment_methods("Matching")

        assert list(results) == [expected]


class TestPaymentMethodStateSelectors:
    def test_gets_available_card_payment_methods(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(status="ACTIVE", is_active=True)

        results = get_available_card_payment_methods()

        assert list(results) == [expected]

    def test_available_selector_excludes_inactive_payment_methods(self):
        inactive = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=inactive.payment_method_id,
        ).update(status="INACTIVE", is_active=False)

        assert inactive not in get_available_card_payment_methods()

    def test_gets_unavailable_card_payment_methods(self):
        expected = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(status="INACTIVE", is_active=False)

        results = get_unavailable_card_payment_methods()

        assert list(results) == [expected]

    def test_unavailable_selector_includes_non_active_status(self):
        card_payment_method = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=card_payment_method.payment_method_id,
        ).update(status="PENDING", is_active=False)

        assert card_payment_method in get_unavailable_card_payment_methods()

    def test_gets_unverified_card_payment_methods(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        results = get_unverified_card_payment_methods()

        assert expected in results

    def test_gets_verified_card_payment_methods(self):
        card_payment_method = CardPaymentMethodFactory.create()
        PaymentMethod.objects.filter(
            pk=card_payment_method.payment_method_id,
        ).update(is_verified=True)

        results = get_verified_card_payment_methods()

        assert card_payment_method in results


class TestRelatedPaymentMethodStatusSelectors:
    def test_filters_by_payment_method_status(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(status="INACTIVE", is_active=False)

        results = get_card_payment_methods_by_payment_method_status(
            "INACTIVE",
        )

        assert list(results) == [expected]

    def test_empty_payment_method_status_returns_empty_queryset(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_payment_method_status(
            "",
        ).exists()

    def test_filters_by_verification_status(self):
        expected = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        PaymentMethod.objects.filter(
            pk=expected.payment_method_id,
        ).update(verification_status="NOT_REQUIRED")

        results = get_card_payment_methods_by_verification_status(
            "NOT_REQUIRED",
        )

        assert expected in results

    def test_empty_verification_status_returns_empty_queryset(self):
        CardPaymentMethodFactory.create()

        assert not get_card_payment_methods_by_verification_status(
            "",
        ).exists()


class TestLatestAndOrderedCardPaymentMethods:
    def test_gets_latest_card_payment_methods_with_limit(self):
        records = [
            CardPaymentMethodFactory.create()
            for _ in range(4)
        ]

        results = list(get_latest_card_payment_methods(limit=2))

        expected = sorted(
            records,
            key=lambda item: (-item.created_at.timestamp(), str(item.pk)),
        )[:2]

        assert results == expected

    def test_latest_selector_uses_descending_primary_key_tiebreaker(self):
        records = [
            CardPaymentMethodFactory.create()
            for _ in range(3)
        ]

        CardPaymentMethod.objects.filter(
            pk__in=[record.pk for record in records],
        ).update(created_at=records[0].created_at)

        results = list(get_latest_card_payment_methods(limit=3))

        assert results == sorted(
            records,
            key=lambda item: str(item.pk),
            reverse=True,
        )

    @pytest.mark.parametrize("limit", [0, -1])
    def test_non_positive_latest_limit_returns_empty_queryset(self, limit):
        CardPaymentMethodFactory.create()

        assert not get_latest_card_payment_methods(limit=limit).exists()

    def test_default_latest_limit_is_ten(self):
        for _ in range(12):
            CardPaymentMethodFactory.create()

        assert get_latest_card_payment_methods().count() == 10

    def test_gets_records_using_custom_ordering(self):
        first = CardPaymentMethodFactory.create(last_four="1111")
        second = CardPaymentMethodFactory.create(last_four="2222")
        third = CardPaymentMethodFactory.create(last_four="3333")

        results = list(
            get_ordered_card_payment_methods(
                ordering=("last_four",),
            ),
        )

        assert results == sorted(
            [first, second, third],
            key=lambda item: item.last_four,
        )

    def test_ordered_selector_supports_multiple_fields(self):
        first = CardPaymentMethodFactory.create(
            issuing_country_code="US",
            last_four="1111",
        )
        second = CardPaymentMethodFactory.create(
            issuing_country_code="GB",
            last_four="2222",
        )
        third = CardPaymentMethodFactory.create(
            issuing_country_code="US",
            last_four="3333",
        )

        results = list(
            get_ordered_card_payment_methods(
                ordering=("issuing_country_code", "last_four"),
            ),
        )

        assert results == [second, first, third]


class TestCardPaymentMethodExists:
    def test_exists_by_card_payment_method_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        assert card_payment_method_exists(
            card_payment_method_id=card_payment_method.pk,
        ) is True

    def test_exists_by_payment_method_id(self):
        card_payment_method = CardPaymentMethodFactory.create()

        assert card_payment_method_exists(
            payment_method_id=card_payment_method.payment_method_id,
        ) is True

    def test_exists_by_card_token(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="exists-token",
        )

        assert card_payment_method_exists(
            card_token="exists-token",
        ) is True

    def test_exists_by_provider_payment_method_reference(self):
        card_payment_method = CardPaymentMethodFactory.create(
            provider_payment_method_reference="exists-reference",
        )

        assert card_payment_method_exists(
            provider_payment_method_reference="exists-reference",
        ) is True

    def test_identifier_lookup_strips_string_inputs(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="trimmed-token",
            provider_payment_method_reference="trimmed-reference",
        )

        assert card_payment_method_exists(
            card_token=" trimmed-token ",
        ) is True
        assert card_payment_method_exists(
            provider_payment_method_reference=" trimmed-reference ",
        ) is True

    def test_returns_false_when_no_identifier_is_supplied(self):
        CardPaymentMethodFactory.create()

        assert card_payment_method_exists() is False

    def test_returns_false_for_unknown_identifiers(self):
        assert card_payment_method_exists(
            card_payment_method_id="00000000-0000-0000-0000-000000000000",
        ) is False
        assert card_payment_method_exists(
            card_token="unknown-token",
        ) is False
        assert card_payment_method_exists(
            provider_payment_method_reference="unknown-reference",
        ) is False

    def test_returns_true_when_any_supplied_identifier_matches(self):
        card_payment_method = CardPaymentMethodFactory.create(
            is_tokenized=True,
            card_token="matching-token",
        )

        assert card_payment_method_exists(
            card_payment_method_id="00000000-0000-0000-0000-000000000000",
            card_token="matching-token",
        ) is True


class TestCardPaymentMethodsForPaymentMethodQueryset:
    def test_restricts_cards_to_supplied_payment_method_queryset(self):
        first = CardPaymentMethodFactory.create()
        second = CardPaymentMethodFactory.create()
        CardPaymentMethodFactory.create()

        payment_method_queryset = PaymentMethod.objects.filter(
            pk__in=[
                first.payment_method_id,
                second.payment_method_id,
            ],
        )

        results = get_card_payment_methods_queryset_for_payment_method(
            payment_method_queryset,
        )

        assert set(results) == {first, second}

    def test_returns_empty_when_payment_method_queryset_is_empty(self):
        CardPaymentMethodFactory.create()

        results = get_card_payment_methods_queryset_for_payment_method(
            PaymentMethod.objects.none(),
        )

        assert not results.exists()

    def test_supports_queryset_composition(self):
        first = CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.CREDIT,
        )
        second = CardPaymentMethodFactory.create(
            card_type=CardPaymentMethod.CardType.DEBIT,
        )

        payment_method_queryset = PaymentMethod.objects.filter(
            pk=first.payment_method_id,
        )

        results = get_card_payment_methods_queryset_for_payment_method(
            payment_method_queryset,
        ).filter(
            card_type=CardPaymentMethod.CardType.CREDIT,
        )

        assert list(results) == [first]
        assert second not in results

    def test_supports_optimize_false(self):
        card_payment_method = CardPaymentMethodFactory.create()

        results = get_card_payment_methods_queryset_for_payment_method(
            PaymentMethod.objects.filter(
                pk=card_payment_method.payment_method_id,
            ),
            optimize=False,
        )

        assert list(results) == [card_payment_method]