from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.direct_debit_payment_method_selector import (
    DirectDebitPaymentMethodSelector,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.direct_debit_payment_method_factory import (
    DirectDebitPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db

Model = DirectDebitPaymentMethod
Selector = DirectDebitPaymentMethodSelector
DebitScheme = Model.DebitScheme
AccountType = Model.AccountType
AccountHolderType = Model.AccountHolderType


class TestDirectDebitPaymentMethodSelectorBase:
    def test_get_queryset_returns_queryset(self):
        queryset = Selector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is Model

    def test_get_queryset_selects_related_payment_method(self):
        queryset = Selector.get_queryset()

        assert "payment_method" in queryset.query.select_related

    def test_get_queryset_selects_related_payment_method_type(self):
        queryset = Selector.get_queryset()

        assert (
            "payment_method__payment_method_type"
            in queryset.query.select_related["payment_method"]
        )

    def test_get_queryset_selects_related_provider(self):
        queryset = Selector.get_queryset()

        assert (
            "payment_method__provider"
            in queryset.query.select_related["payment_method"]
        )

    def test_all_returns_all_records(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        results = Selector.all()

        assert results.count() == 2
        assert set(results) == {first, second}

    def test_get_queryset_does_not_modify_database(self):
        DirectDebitPaymentMethodFactory()

        Selector.get_queryset()

        assert Model.objects.count() == 1


class TestDirectDebitPaymentMethodSelectorRetrieval:
    def test_get_by_id_returns_matching_record(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        result = Selector.get_by_id(direct_debit.pk)

        assert result.count() == 1
        assert result.get() == direct_debit

    def test_get_by_id_returns_empty_queryset_for_unknown_id(self):
        result = Selector.get_by_id("00000000-0000-0000-0000-000000000001")

        assert not result.exists()

    def test_get_by_payment_method_id_returns_matching_record(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        result = Selector.get_by_payment_method_id(
            direct_debit.payment_method_id,
        )

        assert list(result) == [direct_debit]

    def test_get_by_payment_method_accepts_model_instance(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        result = Selector.get_by_payment_method(
            direct_debit.payment_method,
        )

        assert list(result) == [direct_debit]

    def test_get_by_payment_method_accepts_primary_key(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        result = Selector.get_by_payment_method(
            direct_debit.payment_method_id,
        )

        assert list(result) == [direct_debit]

    def test_get_by_payment_method_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_by_payment_method(None).exists()

    def test_get_by_payment_method_id_returns_empty_for_unknown_id(self):
        assert not Selector.get_by_payment_method_id(
            "00000000-0000-0000-0000-000000000001"
        ).exists()

    def test_get_by_ids_returns_matching_records(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        results = Selector.get_by_ids([first.pk, second.pk])

        assert set(results) == {first, second}

    def test_get_by_ids_accepts_single_id(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert list(Selector.get_by_ids(direct_debit.pk)) == [direct_debit]

    def test_get_by_ids_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_by_ids([]).exists()

    def test_get_by_ids_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_by_ids(None).exists()

    def test_get_for_payment_methods_accepts_model_instances(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        results = Selector.get_for_payment_methods(
            [first.payment_method, second.payment_method],
        )

        assert set(results) == {first, second}

    def test_get_for_payment_methods_accepts_payment_method_ids(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        results = Selector.get_for_payment_methods(
            [direct_debit.payment_method_id],
        )

        assert list(results) == [direct_debit]

    def test_get_for_payment_methods_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_for_payment_methods([]).exists()


class TestDirectDebitPaymentMethodSelectorDebitSchemeFilters:
    def test_filter_by_debit_scheme(self):
        matching = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
        )
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.SEPA_CORE,
        )

        results = Selector.filter_by_debit_scheme(DebitScheme.ACH)

        assert list(results) == [matching]

    def test_filter_by_debit_scheme_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_debit_scheme("").exists()

    def test_filter_by_debit_schemes(self):
        first = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
        )
        second = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.BACS,
        )
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.SEPA_CORE,
        )

        results = Selector.filter_by_debit_schemes(
            [DebitScheme.ACH, DebitScheme.BACS],
        )

        assert set(results) == {first, second}

    def test_filter_by_debit_schemes_accepts_single_value(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
        )

        assert list(
            Selector.filter_by_debit_schemes(DebitScheme.ACH)
        ) == [direct_debit]

    def test_filter_by_debit_schemes_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_debit_schemes([]).exists()

    def test_filter_by_scheme_and_account_type_filters_both_fields(self):
        matching = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
            account_type=AccountType.CHECKING,
        )
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
            account_type=AccountType.SAVINGS,
        )
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.BACS,
            account_type=AccountType.CHECKING,
        )

        results = Selector.filter_by_scheme_and_account_type(
            debit_scheme=DebitScheme.ACH,
            account_type=AccountType.CHECKING,
        )

        assert list(results) == [matching]

    def test_filter_by_scheme_and_account_type_supports_scheme_only(self):
        matching = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
        )
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.BACS,
        )

        results = Selector.filter_by_scheme_and_account_type(
            debit_scheme=DebitScheme.ACH,
        )

        assert list(results) == [matching]

    def test_filter_by_scheme_and_account_type_supports_account_type_only(self):
        matching = DirectDebitPaymentMethodFactory(
            account_type=AccountType.SAVINGS,
        )
        DirectDebitPaymentMethodFactory(
            account_type=AccountType.CHECKING,
        )

        results = Selector.filter_by_scheme_and_account_type(
            account_type=AccountType.SAVINGS,
        )

        assert list(results) == [matching]

    def test_filter_by_scheme_and_account_type_without_filters_returns_all(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert set(Selector.filter_by_scheme_and_account_type()) == {
            first,
            second,
        }


class TestDirectDebitPaymentMethodSelectorAccountFilters:
    def test_filter_by_account_type(self):
        matching = DirectDebitPaymentMethodFactory(
            account_type=AccountType.SAVINGS,
        )
        DirectDebitPaymentMethodFactory(
            account_type=AccountType.CHECKING,
        )

        results = Selector.filter_by_account_type(AccountType.SAVINGS)

        assert list(results) == [matching]

    def test_filter_by_account_type_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_account_type("").exists()

    def test_filter_by_account_types(self):
        checking = DirectDebitPaymentMethodFactory(
            account_type=AccountType.CHECKING,
        )
        savings = DirectDebitPaymentMethodFactory(
            account_type=AccountType.SAVINGS,
        )
        DirectDebitPaymentMethodFactory(
            account_type=AccountType.CURRENT,
        )

        results = Selector.filter_by_account_types(
            [AccountType.CHECKING, AccountType.SAVINGS],
        )

        assert set(results) == {checking, savings}

    def test_filter_by_account_types_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_account_types([]).exists()

    def test_filter_by_account_holder_type(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        results = Selector.filter_by_account_holder_type(
            AccountHolderType.BUSINESS,
        )

        assert list(results) == [matching]

    def test_filter_by_account_holder_type_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_account_holder_type("").exists()

    def test_filter_by_account_holder_types(self):
        business = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        individual = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.OTHER,
        )

        results = Selector.filter_by_account_holder_types(
            [
                AccountHolderType.BUSINESS,
                AccountHolderType.INDIVIDUAL,
            ],
        )

        assert set(results) == {business, individual}

    def test_filter_by_account_holder_types_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_account_holder_types([]).exists()

    def test_filter_business_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        assert list(Selector.filter_business_accounts()) == [matching]

    def test_filter_individual_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )

        assert list(Selector.filter_individual_accounts()) == [matching]


class TestDirectDebitPaymentMethodSelectorGeographicAndCurrencyFilters:
    def test_filter_by_bank_country_is_case_insensitive(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")

        results = Selector.filter_by_bank_country("ng")

        assert list(results) == [matching]

    def test_filter_by_bank_country_strips_input(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")

        assert list(Selector.filter_by_bank_country(" NG ")) == [matching]

    def test_filter_by_bank_country_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_bank_country("").exists()

    def test_filter_by_bank_countries(self):
        nigeria = DirectDebitPaymentMethodFactory(bank_country="NG")
        united_states = DirectDebitPaymentMethodFactory(bank_country="US")
        DirectDebitPaymentMethodFactory(bank_country="GB")

        results = Selector.filter_by_bank_countries(["ng", "us"])

        assert set(results) == {nigeria, united_states}

    def test_filter_by_bank_countries_normalizes_whitespace(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")

        assert list(
            Selector.filter_by_bank_countries([" NG "])
        ) == [matching]

    def test_filter_by_bank_countries_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_bank_countries([]).exists()

    def test_filter_by_currency_is_case_insensitive(self):
        matching = DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="USD")

        assert list(Selector.filter_by_currency("ngn")) == [matching]

    def test_filter_by_currency_strips_input(self):
        matching = DirectDebitPaymentMethodFactory(currency="NGN")

        assert list(Selector.filter_by_currency(" NGN ")) == [matching]

    def test_filter_by_currency_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_currency("").exists()

    def test_filter_by_currencies(self):
        naira = DirectDebitPaymentMethodFactory(currency="NGN")
        dollar = DirectDebitPaymentMethodFactory(currency="USD")
        DirectDebitPaymentMethodFactory(currency="EUR")

        results = Selector.filter_by_currencies(["ngn", "usd"])

        assert set(results) == {naira, dollar}

    def test_filter_by_currencies_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_currencies([]).exists()

    def test_filter_by_country_and_currency(self):
        matching = DirectDebitPaymentMethodFactory(
            bank_country="NG",
            currency="NGN",
        )
        DirectDebitPaymentMethodFactory(
            bank_country="NG",
            currency="USD",
        )
        DirectDebitPaymentMethodFactory(
            bank_country="US",
            currency="NGN",
        )

        results = Selector.filter_by_country_and_currency(
            country_code="ng",
            currency="ngn",
        )

        assert list(results) == [matching]

    def test_filter_by_country_and_currency_supports_country_only(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")

        results = Selector.filter_by_country_and_currency(
            country_code="NG",
        )

        assert list(results) == [matching]

    def test_filter_by_country_and_currency_supports_currency_only(self):
        matching = DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="USD")

        results = Selector.filter_by_country_and_currency(
            currency="NGN",
        )

        assert list(results) == [matching]


class TestDirectDebitPaymentMethodSelectorRecurringFilters:
    def test_filter_by_recurring_allowed_true(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )

        assert list(Selector.filter_by_recurring_allowed(True)) == [matching]

    def test_filter_by_recurring_allowed_false(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )

        assert list(Selector.filter_by_recurring_allowed(False)) == [matching]

    @pytest.mark.parametrize("invalid_value", [None, 0, 1, "true", "false"])
    def test_filter_by_recurring_allowed_rejects_non_boolean(
        self,
        invalid_value,
    ):
        with pytest.raises(ValueError):
            Selector.filter_by_recurring_allowed(invalid_value)

    def test_filter_recurring_allowed(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )

        assert list(Selector.filter_recurring_allowed()) == [matching]

    def test_filter_non_recurring(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )

        assert list(Selector.filter_non_recurring()) == [matching]

    def test_filter_by_holder_and_recurring(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
            is_recurring_allowed=False,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
            is_recurring_allowed=True,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
            is_recurring_allowed=False,
        )

        results = Selector.filter_by_holder_and_recurring(
            holder_type=AccountHolderType.BUSINESS,
            is_recurring_allowed=False,
        )

        assert list(results) == [matching]

    def test_filter_by_holder_and_recurring_supports_holder_only(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        results = Selector.filter_by_holder_and_recurring(
            holder_type=AccountHolderType.BUSINESS,
        )

        assert list(results) == [matching]

    def test_filter_by_holder_and_recurring_supports_recurring_only(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )

        results = Selector.filter_by_holder_and_recurring(
            is_recurring_allowed=False,
        )

        assert list(results) == [matching]

    def test_filter_by_holder_and_recurring_without_filters_returns_all(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert set(Selector.filter_by_holder_and_recurring()) == {
            first,
            second,
        }

    def test_filter_by_holder_and_recurring_rejects_non_boolean(self):
        with pytest.raises(ValueError):
            Selector.filter_by_holder_and_recurring(
                is_recurring_allowed="yes",
            )


class TestDirectDebitPaymentMethodSelectorCentralPaymentMethodFilters:
    def test_filter_by_payment_method_ids(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        results = Selector.filter_by_payment_method_ids(
            [first.payment_method_id, second.payment_method_id],
        )

        assert set(results) == {first, second}

    def test_filter_by_payment_method_ids_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_ids([]).exists()

    def test_filter_by_payment_method_status(self):
        matching = DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        results = Selector.filter_by_payment_method_status("PENDING")

        assert matching in results
        assert results.count() == 2

    def test_filter_by_payment_method_status_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_status("").exists()

    def test_filter_by_payment_method_statuses(self):
        pending = DirectDebitPaymentMethodFactory()
        second_pending = DirectDebitPaymentMethodFactory()

        results = Selector.filter_by_payment_method_statuses(
            ["PENDING"],
        )

        assert set(results) == {pending, second_pending}

    def test_filter_by_payment_method_statuses_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_statuses([]).exists()

    def test_filter_by_payment_method_type_accepts_related_instance(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method_type = (
            direct_debit.payment_method.payment_method_type
        )

        results = Selector.filter_by_payment_method_type(
            payment_method_type,
        )

        assert direct_debit in results

    def test_filter_by_payment_method_type_accepts_related_id(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method_type_id = (
            direct_debit.payment_method.payment_method_type_id
        )

        results = Selector.filter_by_payment_method_type(
            payment_method_type_id,
        )

        assert direct_debit in results

    def test_filter_by_payment_method_type_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_type(None).exists()

    def test_filter_by_payment_method_types_accepts_related_instances(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        type_instances = [
            first.payment_method.payment_method_type,
            second.payment_method.payment_method_type,
        ]

        results = Selector.filter_by_payment_method_types(type_instances)

        assert first in results
        assert second in results

    def test_filter_by_payment_method_types_accepts_related_ids(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method_type_id = (
            direct_debit.payment_method.payment_method_type_id
        )

        results = Selector.filter_by_payment_method_types(
            [payment_method_type_id],
        )

        assert direct_debit in results

    def test_filter_by_payment_method_types_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_types([]).exists()

    def test_filter_by_provider_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_provider(None).exists()

    def test_filter_by_providers_returns_empty_for_empty_input(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_providers([]).exists()

    def test_filter_by_payment_method_active_true(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.payment_method.__class__.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(is_active=False)

        assert not Selector.filter_by_payment_method_active(True).filter(
            pk=direct_debit.pk,
        ).exists()

    def test_filter_by_payment_method_active_false(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.payment_method.__class__.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(is_active=False)

        results = Selector.filter_by_payment_method_active(False)

        assert direct_debit in results

    @pytest.mark.parametrize("invalid_value", [None, 0, 1, "true"])
    def test_filter_by_payment_method_active_rejects_non_boolean(
        self,
        invalid_value,
    ):
        with pytest.raises(ValueError):
            Selector.filter_by_payment_method_active(invalid_value)

    def test_filter_by_payment_method_verification(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        results = Selector.filter_by_payment_method_verification(
            direct_debit.payment_method.verification_status,
        )

        assert direct_debit in results

    def test_filter_by_payment_method_verification_returns_empty_for_missing_value(
        self,
    ):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_verification(
            "",
        ).exists()

    def test_filter_verified_payment_methods(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.payment_method.__class__.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(is_verified=True)

        results = Selector.filter_verified_payment_methods()

        assert direct_debit in results

    def test_filter_available_payment_methods(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.payment_method.__class__.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(
            is_active=True,
            status="ACTIVE",
            verification_status="NOT_REQUIRED",
        )

        results = Selector.filter_available_payment_methods()

        assert direct_debit in results

    def test_filter_available_payment_methods_excludes_inactive_records(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        direct_debit.payment_method.__class__.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(
            is_active=False,
            status="PENDING",
        )

        results = Selector.filter_available_payment_methods()

        assert direct_debit not in results

    def test_get_for_provider_delegates_to_provider_filter(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert not Selector.get_for_provider(None).exists()

        # PaymentMethodFactory may create payment methods without a provider.
        if direct_debit.payment_method.provider_id is None:
            assert direct_debit not in Selector.get_for_provider(
                direct_debit.payment_method.provider_id,
            )


class TestDirectDebitPaymentMethodSelectorDisplayFilters:
    def test_filter_by_bank_name_uses_partial_match(self):
        matching = DirectDebitPaymentMethodFactory(
            bank_name="Example National Bank",
        )
        DirectDebitPaymentMethodFactory(
            bank_name="Other Financial Institution",
        )

        results = Selector.filter_by_bank_name("National")

        assert list(results) == [matching]

    def test_filter_by_bank_name_is_case_insensitive(self):
        matching = DirectDebitPaymentMethodFactory(
            bank_name="Example National Bank",
        )

        assert list(Selector.filter_by_bank_name("national")) == [matching]

    def test_filter_by_bank_name_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_bank_name("").exists()

    def test_filter_by_branch_name_uses_partial_match(self):
        matching = DirectDebitPaymentMethodFactory(
            branch_name="Victoria Island Branch",
        )
        DirectDebitPaymentMethodFactory(
            branch_name="Ikeja Branch",
        )

        assert list(Selector.filter_by_branch_name("Victoria")) == [matching]

    def test_filter_by_branch_name_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_branch_name("").exists()

    def test_filter_by_scheme_name_uses_partial_match(self):
        matching = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="Regional Clearing Network",
        )
        DirectDebitPaymentMethodFactory(
            other_scheme=True,
            debit_scheme_name="International Clearing Network",
        )

        assert list(
            Selector.filter_by_scheme_name("Regional")
        ) == [matching]

    def test_filter_by_scheme_name_returns_empty_for_missing_value(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_by_scheme_name("").exists()

    def test_filter_with_masked_account_identifier(self):
        matching = DirectDebitPaymentMethodFactory(
            masked_account_identifier="****1234",
        )
        DirectDebitPaymentMethodFactory(
            without_masked_identifier=True,
        )

        assert list(
            Selector.filter_with_masked_account_identifier()
        ) == [matching]

    def test_filter_without_masked_account_identifier(self):
        matching = DirectDebitPaymentMethodFactory(
            without_masked_identifier=True,
        )
        DirectDebitPaymentMethodFactory(
            masked_account_identifier="****5678",
        )

        assert list(
            Selector.filter_without_masked_account_identifier()
        ) == [matching]


class TestDirectDebitPaymentMethodSelectorSearch:
    def test_search_matches_account_holder_name(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_name="Ada Lovelace",
        )
        DirectDebitPaymentMethodFactory(
            account_holder_name="Grace Hopper",
        )

        assert list(Selector.search("Ada")) == [matching]

    def test_search_matches_bank_name(self):
        matching = DirectDebitPaymentMethodFactory(
            bank_name="Example National Bank",
        )
        DirectDebitPaymentMethodFactory(
            bank_name="Other Bank",
        )

        assert list(Selector.search("National")) == [matching]

    def test_search_matches_branch_name(self):
        matching = DirectDebitPaymentMethodFactory(
            branch_name="Victoria Island Branch",
        )
        DirectDebitPaymentMethodFactory(
            branch_name="Central Branch",
        )

        assert list(Selector.search("Victoria")) == [matching]

    def test_search_matches_custom_scheme_name(self):
        matching = DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.OTHER,
            debit_scheme_name="Regional Clearing Network",
        )
        DirectDebitPaymentMethodFactory()

        assert list(Selector.search("Regional Clearing")) == [matching]

    def test_search_matches_masked_account_identifier(self):
        matching = DirectDebitPaymentMethodFactory(
            masked_account_identifier="****9876",
        )
        DirectDebitPaymentMethodFactory(
            masked_account_identifier="****1234",
        )

        assert list(Selector.search("9876")) == [matching]

    def test_search_matches_bank_country(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")

        assert list(Selector.search("NG")) == [matching]

    def test_search_matches_currency(self):
        matching = DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="USD")

        assert list(Selector.search("NGN")) == [matching]

    def test_search_matches_central_payment_method_display_name(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        other = DirectDebitPaymentMethodFactory()

        payment_method_model = direct_debit.payment_method.__class__

        payment_method_model.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(display_name="Primary Direct Debit Account")

        payment_method_model.objects.filter(
            pk=other.payment_method_id,
        ).update(display_name="Secondary Account")

        assert list(Selector.search("Primary Direct Debit")) == [
            direct_debit
        ]

    def test_search_matches_central_payment_method_nickname(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method_model = direct_debit.payment_method.__class__

        payment_method_model.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(nickname="Household Collections")

        assert list(Selector.search("Household Collections")) == [
            direct_debit
        ]

    def test_search_matches_central_masked_identifier(self):
        direct_debit = DirectDebitPaymentMethodFactory()
        payment_method_model = direct_debit.payment_method.__class__

        payment_method_model.objects.filter(
            pk=direct_debit.payment_method_id,
        ).update(masked_identifier="BANK-****-4321")

        assert list(Selector.search("4321")) == [direct_debit]

    def test_search_is_case_insensitive(self):
        matching = DirectDebitPaymentMethodFactory(
            bank_name="Example National Bank",
        )

        assert list(Selector.search("example national")) == [matching]

    def test_search_strips_search_term(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_name="Ada Lovelace",
        )

        assert list(Selector.search("  Ada Lovelace  ")) == [matching]

    def test_search_with_empty_string_returns_all_records(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert set(Selector.search("")) == {first, second}

    def test_search_with_whitespace_returns_all_records(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert set(Selector.search("   ")) == {first, second}

    def test_search_with_none_returns_all_records(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()

        assert set(Selector.search(None)) == {first, second}

    def test_search_does_not_return_duplicate_records(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_name="Example Bank",
            bank_name="Example Bank",
        )

        results = Selector.search("Example Bank")

        assert list(results) == [direct_debit]

    def test_search_does_not_search_nonexistent_raw_credentials(self):
        direct_debit = DirectDebitPaymentMethodFactory(
            account_holder_name="Ada Lovelace",
        )

        assert direct_debit in Selector.search("Ada")
        assert not Selector.search("raw_account_number").exists()


class TestDirectDebitPaymentMethodSelectorMetadataFilters:
    def test_filter_by_metadata_key(self):
        matching = DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )
        DirectDebitPaymentMethodFactory(
            metadata={"channel": "web"},
        )

        assert list(Selector.filter_by_metadata_key("region")) == [matching]

    def test_filter_by_metadata_key_strips_key(self):
        matching = DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )

        assert list(Selector.filter_by_metadata_key(" region ")) == [
            matching
        ]

    @pytest.mark.parametrize("invalid_key", ["", "   ", None, 123])
    def test_filter_by_metadata_key_returns_empty_for_invalid_key(
        self,
        invalid_key,
    ):
        DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )

        assert not Selector.filter_by_metadata_key(invalid_key).exists()

    def test_filter_by_metadata_value(self):
        matching = DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )
        DirectDebitPaymentMethodFactory(
            metadata={"region": "East Africa"},
        )

        assert list(
            Selector.filter_by_metadata_value("region", "West Africa")
        ) == [matching]

    def test_filter_by_metadata_value_supports_boolean_values(self):
        matching = DirectDebitPaymentMethodFactory(
            metadata={"supports_refunds": True},
        )
        DirectDebitPaymentMethodFactory(
            metadata={"supports_refunds": False},
        )

        assert list(
            Selector.filter_by_metadata_value("supports_refunds", True)
        ) == [matching]

    def test_filter_by_metadata_value_returns_empty_for_invalid_key(self):
        DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )

        assert not Selector.filter_by_metadata_value(
            "",
            "West Africa",
        ).exists()

    def test_filter_by_metadata_contains_dictionary(self):
        matching = DirectDebitPaymentMethodFactory(
            metadata={
                "region": "West Africa",
                "features": {
                    "refunds": True,
                    "notifications": True,
                },
            },
        )
        DirectDebitPaymentMethodFactory(
            metadata={
                "region": "East Africa",
                "features": {"refunds": False},
            },
        )

        results = Selector.filter_by_metadata(
            {
                "region": "West Africa",
                "features": {"refunds": True},
            },
        )

        assert list(results) == [matching]

    def test_filter_by_metadata_returns_empty_for_empty_dictionary(self):
        DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )

        assert not Selector.filter_by_metadata({}).exists()

    def test_filter_by_metadata_returns_empty_for_non_dictionary(self):
        DirectDebitPaymentMethodFactory(
            metadata={"region": "West Africa"},
        )

        assert not Selector.filter_by_metadata(["region"]).exists()


class TestDirectDebitPaymentMethodSelectorDateFilters:
    def test_filter_created_after(self):
        older = DirectDebitPaymentMethodFactory()
        newer = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=older.pk).update(
            created_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=newer.pk).update(
            created_at=now - timedelta(days=1),
        )

        results = Selector.filter_created_after(
            now - timedelta(days=1, hours=12),
        )

        assert list(results) == [newer]

    def test_filter_created_after_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_created_after(None).exists()

    def test_filter_created_before(self):
        older = DirectDebitPaymentMethodFactory()
        newer = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=older.pk).update(
            created_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=newer.pk).update(
            created_at=now - timedelta(days=1),
        )

        results = Selector.filter_created_before(
            now - timedelta(days=1, hours=12),
        )

        assert list(results) == [older]

    def test_filter_created_before_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_created_before(None).exists()

    def test_filter_updated_after(self):
        older = DirectDebitPaymentMethodFactory()
        newer = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=older.pk).update(
            updated_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=newer.pk).update(
            updated_at=now - timedelta(days=1),
        )

        results = Selector.filter_updated_after(
            now - timedelta(days=1, hours=12),
        )

        assert list(results) == [newer]

    def test_filter_updated_after_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_updated_after(None).exists()

    def test_filter_updated_before(self):
        older = DirectDebitPaymentMethodFactory()
        newer = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=older.pk).update(
            updated_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=newer.pk).update(
            updated_at=now - timedelta(days=1),
        )

        results = Selector.filter_updated_before(
            now - timedelta(days=1, hours=12),
        )

        assert list(results) == [older]

    def test_filter_updated_before_returns_empty_for_none(self):
        DirectDebitPaymentMethodFactory()

        assert not Selector.filter_updated_before(None).exists()


class TestDirectDebitPaymentMethodSelectorConvenienceMethods:
    def test_get_for_country(self):
        matching = DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")

        assert list(Selector.get_for_country("NG")) == [matching]

    def test_get_for_currency(self):
        matching = DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="USD")

        assert list(Selector.get_for_currency("NGN")) == [matching]

    def test_get_business_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        assert list(Selector.get_business_accounts()) == [matching]

    def test_get_individual_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )

        assert list(Selector.get_individual_accounts()) == [matching]

    def test_get_recurring_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )

        assert list(Selector.get_recurring_accounts()) == [matching]

    def test_get_non_recurring_accounts(self):
        matching = DirectDebitPaymentMethodFactory(
            is_recurring_allowed=False,
        )
        DirectDebitPaymentMethodFactory(
            is_recurring_allowed=True,
        )

        assert list(Selector.get_non_recurring_accounts()) == [matching]


class TestDirectDebitPaymentMethodSelectorRecentRecords:
    def test_get_recent_returns_newest_records_first(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        third = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=first.pk).update(
            created_at=now - timedelta(days=3),
        )
        Model.objects.filter(pk=second.pk).update(
            created_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=third.pk).update(
            created_at=now - timedelta(days=1),
        )

        results = list(Selector.get_recent())

        assert [item.pk for item in results] == [
            third.pk,
            second.pk,
            first.pk,
        ]

    def test_get_recent_respects_limit(self):
        records = [
            DirectDebitPaymentMethodFactory()
            for _ in range(4)
        ]

        results = Selector.get_recent(limit=2)

        assert len(results) == 2
        assert set(results).issubset(set(records))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_returns_empty_for_non_positive_limit(self, limit):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_recent(limit=limit).exists()

    def test_get_recently_updated_returns_latest_updates_first(self):
        first = DirectDebitPaymentMethodFactory()
        second = DirectDebitPaymentMethodFactory()
        third = DirectDebitPaymentMethodFactory()

        now = timezone.now()

        Model.objects.filter(pk=first.pk).update(
            updated_at=now - timedelta(days=3),
        )
        Model.objects.filter(pk=second.pk).update(
            updated_at=now - timedelta(days=2),
        )
        Model.objects.filter(pk=third.pk).update(
            updated_at=now - timedelta(days=1),
        )

        results = list(Selector.get_recently_updated())

        assert [item.pk for item in results] == [
            third.pk,
            second.pk,
            first.pk,
        ]

    def test_get_recently_updated_respects_limit(self):
        for _ in range(4):
            DirectDebitPaymentMethodFactory()

        assert Selector.get_recently_updated(limit=2).count() == 2

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recently_updated_returns_empty_for_non_positive_limit(
        self,
        limit,
    ):
        DirectDebitPaymentMethodFactory()

        assert not Selector.get_recently_updated(limit=limit).exists()


class TestDirectDebitPaymentMethodSelectorDistinctValues:
    def test_get_distinct_debit_schemes(self):
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.ACH)
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.ACH)
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.BACS)

        results = set(Selector.get_distinct_debit_schemes())

        assert results == {DebitScheme.ACH, DebitScheme.BACS}

    def test_get_distinct_account_types(self):
        DirectDebitPaymentMethodFactory(account_type=AccountType.CHECKING)
        DirectDebitPaymentMethodFactory(account_type=AccountType.CHECKING)
        DirectDebitPaymentMethodFactory(account_type=AccountType.SAVINGS)

        results = set(Selector.get_distinct_account_types())

        assert results == {AccountType.CHECKING, AccountType.SAVINGS}

    def test_get_distinct_account_holder_types(self):
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        results = set(Selector.get_distinct_account_holder_types())

        assert results == {
            AccountHolderType.BUSINESS,
            AccountHolderType.INDIVIDUAL,
        }

    def test_get_distinct_bank_countries_excludes_empty_values(self):
        DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")
        DirectDebitPaymentMethodFactory(bank_country="")

        results = set(Selector.get_distinct_bank_countries())

        assert results == {"NG", "US"}

    def test_get_distinct_currencies_excludes_empty_values(self):
        DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="NGN")
        DirectDebitPaymentMethodFactory(currency="USD")
        DirectDebitPaymentMethodFactory(currency="")

        results = set(Selector.get_distinct_currencies())

        assert results == {"NGN", "USD"}

    def test_get_distinct_bank_names_excludes_empty_values(self):
        DirectDebitPaymentMethodFactory(bank_name="Example Bank")
        DirectDebitPaymentMethodFactory(bank_name="Example Bank")
        DirectDebitPaymentMethodFactory(bank_name="Other Bank")
        DirectDebitPaymentMethodFactory(bank_name="")

        results = set(Selector.get_distinct_bank_names())

        assert results == {"Example Bank", "Other Bank"}

    def test_distinct_queries_return_empty_when_no_records_exist(self):
        assert list(Selector.get_distinct_debit_schemes()) == []
        assert list(Selector.get_distinct_account_types()) == []
        assert list(Selector.get_distinct_account_holder_types()) == []
        assert list(Selector.get_distinct_bank_countries()) == []
        assert list(Selector.get_distinct_currencies()) == []
        assert list(Selector.get_distinct_bank_names()) == []


class TestDirectDebitPaymentMethodSelectorCounts:
    def test_count_returns_total_record_count(self):
        DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()
        DirectDebitPaymentMethodFactory()

        assert Selector.count() == 3

    def test_count_returns_zero_when_no_records_exist(self):
        assert Selector.count() == 0

    def test_count_by_debit_scheme(self):
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.ACH)
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.ACH)
        DirectDebitPaymentMethodFactory(debit_scheme=DebitScheme.BACS)

        assert Selector.count_by_debit_scheme(DebitScheme.ACH) == 2

    def test_count_by_account_type(self):
        DirectDebitPaymentMethodFactory(account_type=AccountType.CHECKING)
        DirectDebitPaymentMethodFactory(account_type=AccountType.CHECKING)
        DirectDebitPaymentMethodFactory(account_type=AccountType.SAVINGS)

        assert Selector.count_by_account_type(AccountType.CHECKING) == 2

    def test_count_by_bank_country(self):
        DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="NG")
        DirectDebitPaymentMethodFactory(bank_country="US")

        assert Selector.count_by_bank_country("NG") == 2

    def test_count_recurring_accounts(self):
        DirectDebitPaymentMethodFactory(is_recurring_allowed=True)
        DirectDebitPaymentMethodFactory(is_recurring_allowed=True)
        DirectDebitPaymentMethodFactory(is_recurring_allowed=False)

        assert Selector.count_recurring_accounts() == 2

    def test_count_business_accounts(self):
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.BUSINESS,
        )
        DirectDebitPaymentMethodFactory(
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        assert Selector.count_business_accounts() == 2

    def test_count_methods_return_zero_when_no_records_match(self):
        DirectDebitPaymentMethodFactory(
            debit_scheme=DebitScheme.ACH,
            account_type=AccountType.CHECKING,
            bank_country="NG",
            is_recurring_allowed=False,
            account_holder_type=AccountHolderType.INDIVIDUAL,
        )

        assert Selector.count_by_debit_scheme(DebitScheme.BACS) == 0
        assert Selector.count_by_account_type(AccountType.SAVINGS) == 0
        assert Selector.count_by_bank_country("US") == 0
        assert Selector.count_recurring_accounts() == 0
        assert Selector.count_business_accounts() == 0


class TestDirectDebitPaymentMethodSelectorNormalization:
    def test_normalize_values_returns_empty_for_none(self):
        assert Selector._normalize_values(None) == []

    def test_normalize_values_accepts_scalar_string(self):
        assert Selector._normalize_values("ACH") == ["ACH"]

    def test_normalize_values_accepts_iterable(self):
        assert Selector._normalize_values(["ACH", "BACS"]) == [
            "ACH",
            "BACS",
        ]

    def test_normalize_values_strips_strings(self):
        assert Selector._normalize_values([" ACH ", " BACS "]) == [
            "ACH",
            "BACS",
        ]

    def test_normalize_values_discards_empty_values(self):
        assert Selector._normalize_values(
            ["ACH", "", None, "BACS", "   "]
        ) == ["ACH", "BACS"]

    def test_normalize_values_removes_duplicates_preserving_order(self):
        assert Selector._normalize_values(
            ["ACH", "BACS", "ACH", "BACS"]
        ) == ["ACH", "BACS"]

    def test_normalize_values_uppercases_when_requested(self):
        assert Selector._normalize_values(
            [" ng ", "us"],
            uppercase=True,
        ) == ["NG", "US"]

    def test_normalize_values_preserves_case_by_default(self):
        assert Selector._normalize_values(["ng", "us"]) == ["ng", "us"]

    def test_normalize_values_accepts_non_iterable_scalar(self):
        assert Selector._normalize_values(42) == [42]

    def test_normalize_values_converts_model_instances_to_primary_keys(self):
        direct_debit = DirectDebitPaymentMethodFactory()

        assert Selector._normalize_values([direct_debit]) == [
            direct_debit.pk
        ]

    def test_normalize_related_ids_accepts_related_instances(self):
        payment_method = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            [payment_method]
        ) == [payment_method.pk]

    def test_normalize_related_ids_accepts_primary_keys(self):
        payment_method = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            [payment_method.pk]
        ) == [payment_method.pk]

    def test_normalize_related_ids_returns_empty_for_none(self):
        assert Selector._normalize_related_ids(None) == []