from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.virtual_account_payment_method_selector import (
    VirtualAccountPaymentMethodSelector,
)
from core.finance.payment_methods.tests.factories.virtual_account_payment_method_factory import (
    VirtualAccountPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def selector():
    return VirtualAccountPaymentMethodSelector


@pytest.fixture
def account():
    return VirtualAccountPaymentMethodFactory()


@pytest.fixture
def active_account():
    return VirtualAccountPaymentMethodFactory(
        status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
        is_available=True,
        expires_at=None,
    )


@pytest.fixture
def inactive_account():
    return VirtualAccountPaymentMethodFactory(
        status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
        is_available=False,
    )


@pytest.fixture
def expired_account():
    return VirtualAccountPaymentMethodFactory(
        status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
        is_available=False,
        expires_at=timezone.now() - timedelta(days=1),
    )


class TestVirtualAccountPaymentMethodSelectorBase:
    def test_model_attribute(self, selector):
        assert selector.model is VirtualAccountPaymentMethod

    def test_get_queryset_returns_queryset(self, selector, account):
        queryset = selector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert account in queryset

    def test_get_queryset_selects_related_payment_method(
        self,
        selector,
        account,
    ):
        queryset = selector.get_queryset()

        with pytest.raises(Exception):
            # Accessing the relation should not require another query.
            # The query-count assertion below verifies the optimization.
            pass

        with pytest.django.asserts.assertNumQueries(0):
            selected_account = queryset.get(pk=account.pk)
            selected_account.payment_method

    def test_get_by_id_returns_matching_account(self, selector, account):
        result = selector.get_by_id(account.pk)

        assert result == account

    def test_get_by_id_returns_none_for_unknown_id(self, selector):
        assert selector.get_by_id(None) is None

    def test_get_by_id_returns_none_for_nonexistent_id(self, selector):
        import uuid

        assert selector.get_by_id(uuid.uuid4()) is None

    def test_get_by_payment_method_id_returns_matching_account(
        self,
        selector,
        account,
    ):
        result = selector.get_by_payment_method_id(
            account.payment_method_id,
        )

        assert result == account

    def test_get_by_payment_method_id_returns_none_for_missing_id(
        self,
        selector,
    ):
        assert selector.get_by_payment_method_id(None) is None

    def test_get_by_payment_method_returns_matching_account(
        self,
        selector,
        account,
    ):
        result = selector.get_by_payment_method(account.payment_method)

        assert result == account

    def test_get_by_payment_method_returns_none_for_none(self, selector):
        assert selector.get_by_payment_method(None) is None

    def test_get_by_payment_method_returns_none_for_unsaved_instance(
        self,
        selector,
    ):
        class UnsavedPaymentMethod:
            pk = None

        assert selector.get_by_payment_method(UnsavedPaymentMethod()) is None

    def test_get_all_returns_all_accounts(self, selector, account):
        another_account = VirtualAccountPaymentMethodFactory()

        results = selector.get_all()

        assert account in results
        assert another_account in results

    def test_filter_by_ids_returns_matching_accounts(
        self,
        selector,
        account,
    ):
        another_account = VirtualAccountPaymentMethodFactory()

        results = selector.filter_by_ids(
            [account.pk, another_account.pk],
        )

        assert set(results) == {account, another_account}

    def test_filter_by_ids_accepts_single_uuid(self, selector, account):
        results = selector.filter_by_ids(account.pk)

        assert list(results) == [account]

    def test_filter_by_ids_returns_empty_queryset_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_ids([]).exists()
        assert not selector.filter_by_ids(None).exists()

    def test_filter_by_payment_method_ids_returns_matching_accounts(
        self,
        selector,
        account,
    ):
        another_account = VirtualAccountPaymentMethodFactory()

        results = selector.filter_by_payment_method_ids(
            [
                account.payment_method_id,
                another_account.payment_method_id,
            ],
        )

        assert set(results) == {account, another_account}

    def test_filter_by_payment_method_ids_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_payment_method_ids([]).exists()


class TestVirtualAccountPaymentMethodSelectorAccountTypeAndStatus:
    def test_filter_by_account_type(self, selector):
        static_account = VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.DYNAMIC,
        )

        results = selector.filter_by_account_type("STATIC")

        assert list(results) == [static_account]

    def test_filter_by_account_type_normalizes_case_and_whitespace(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
        )

        assert list(selector.filter_by_account_type(" static ")) == [account]

    def test_filter_by_account_type_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.filter_by_account_type(" ").exists()

    def test_filter_by_account_types(self, selector):
        static_account = VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
        )
        dynamic_account = VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.DYNAMIC,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.OTHER,
        )

        results = selector.filter_by_account_types(
            ["STATIC", "DYNAMIC"],
        )

        assert set(results) == {static_account, dynamic_account}

    def test_filter_by_account_types_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_account_types([]).exists()

    def test_filter_by_status(self, selector):
        pending_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert list(selector.filter_by_status("PENDING")) == [pending_account]

    def test_filter_by_status_normalizes_case_and_whitespace(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        assert list(selector.filter_by_status(" pending ")) == [account]

    def test_filter_by_status_returns_empty_for_blank_value(self, selector):
        assert not selector.filter_by_status("").exists()

    def test_filter_by_statuses(self, selector):
        pending_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        active_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        results = selector.filter_by_statuses(["PENDING", "ACTIVE"])

        assert set(results) == {pending_account, active_account}

    def test_filter_by_statuses_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_statuses([]).exists()

    def test_get_pending(self, selector):
        pending_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert list(selector.get_pending()) == [pending_account]

    def test_get_active_returns_only_available_unexpired_active_accounts(
        self,
        selector,
        active_account,
    ):
        unavailable_active = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=False,
        )
        expired_active = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() - timedelta(days=1),
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        results = selector.get_active()

        assert active_account in results
        assert unavailable_active not in results
        assert expired_active not in results

    def test_get_inactive(self, selector, inactive_account):
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        assert list(selector.get_inactive()) == [inactive_account]

    def test_get_expired_includes_expired_status(self, selector, expired_account):
        assert expired_account in selector.get_expired()

    def test_get_expired_includes_accounts_past_expiration_date(
        self,
        selector,
    ):
        past_expiration = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.CLOSED,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=2),
        )

        assert past_expiration in selector.get_expired()

    def test_get_expired_excludes_unexpired_accounts(
        self,
        selector,
        active_account,
    ):
        assert active_account not in selector.get_expired()

    def test_get_closed(self, selector):
        closed_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.CLOSED,
            is_available=False,
        )

        assert list(selector.get_closed()) == [closed_account]


class TestVirtualAccountPaymentMethodSelectorAvailability:
    def test_get_available_returns_accounts_marked_available(self, selector):
        available_account = VirtualAccountPaymentMethodFactory(
            is_available=True,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert list(selector.get_available()) == [available_account]

    def test_get_unavailable_returns_accounts_not_available(self, selector):
        unavailable_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )
        VirtualAccountPaymentMethodFactory(is_available=True)

        assert list(selector.get_unavailable()) == [unavailable_account]

    def test_get_usable_returns_active_available_unexpired_accounts(
        self,
        selector,
        active_account,
    ):
        pending_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        inactive_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )
        expired_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() - timedelta(hours=1),
        )

        results = selector.get_usable()

        assert active_account in results
        assert pending_account not in results
        assert inactive_account not in results
        assert expired_account not in results

    def test_get_usable_includes_accounts_without_expiration(
        self,
        selector,
        active_account,
    ):
        assert active_account in selector.get_usable()

    def test_get_usable_includes_future_expiration(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert account in selector.get_usable()

    def test_get_reusable(self, selector):
        reusable_account = VirtualAccountPaymentMethodFactory(
            is_reusable=True,
        )
        VirtualAccountPaymentMethodFactory(is_reusable=False)

        assert list(selector.get_reusable()) == [reusable_account]

    def test_get_non_reusable(self, selector):
        non_reusable_account = VirtualAccountPaymentMethodFactory(
            is_reusable=False,
        )
        VirtualAccountPaymentMethodFactory(is_reusable=True)

        assert list(selector.get_non_reusable()) == [non_reusable_account]

    def test_get_available_for_payment_matches_usable_accounts(
        self,
        selector,
        active_account,
    ):
        assert list(selector.get_available_for_payment()) == [active_account]

    def test_filter_by_reusability(self, selector):
        account = VirtualAccountPaymentMethodFactory(is_reusable=False)

        assert list(selector.filter_by_reusability(False)) == [account]

    def test_filter_by_availability(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert list(selector.filter_by_availability(False)) == [account]


class TestVirtualAccountPaymentMethodSelectorGeographyAndCurrency:
    def test_filter_by_country_code(self, selector):
        account = VirtualAccountPaymentMethodFactory(country_code="NG")
        VirtualAccountPaymentMethodFactory(country_code="GH")

        assert list(selector.filter_by_country_code("NG")) == [account]

    def test_filter_by_country_code_normalizes_case(self, selector):
        account = VirtualAccountPaymentMethodFactory(country_code="NG")

        assert list(selector.filter_by_country_code(" ng ")) == [account]

    def test_filter_by_country_code_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.filter_by_country_code("").exists()

    def test_filter_by_country_codes(self, selector):
        nigeria_account = VirtualAccountPaymentMethodFactory(
            country_code="NG",
        )
        ghana_account = VirtualAccountPaymentMethodFactory(
            country_code="GH",
        )
        VirtualAccountPaymentMethodFactory(country_code="KE")

        results = selector.filter_by_country_codes(["ng", "GH"])

        assert set(results) == {nigeria_account, ghana_account}

    def test_filter_by_country_codes_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_country_codes([]).exists()

    def test_filter_by_currency(self, selector):
        account = VirtualAccountPaymentMethodFactory(currency="NGN")
        VirtualAccountPaymentMethodFactory(currency="USD")

        assert list(selector.filter_by_currency("NGN")) == [account]

    def test_filter_by_currency_normalizes_case(self, selector):
        account = VirtualAccountPaymentMethodFactory(currency="NGN")

        assert list(selector.filter_by_currency(" ngn ")) == [account]

    def test_filter_by_currency_returns_empty_for_blank_value(self, selector):
        assert not selector.filter_by_currency("").exists()

    def test_filter_by_currencies(self, selector):
        naira_account = VirtualAccountPaymentMethodFactory(currency="NGN")
        dollar_account = VirtualAccountPaymentMethodFactory(currency="USD")
        VirtualAccountPaymentMethodFactory(currency="GBP")

        results = selector.filter_by_currencies(["ngn", "USD"])

        assert set(results) == {naira_account, dollar_account}

    def test_filter_by_currencies_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_currencies([]).exists()

    def test_filter_by_country_and_currency(self, selector):
        matching_account = VirtualAccountPaymentMethodFactory(
            country_code="NG",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            country_code="NG",
            currency="USD",
        )
        VirtualAccountPaymentMethodFactory(
            country_code="GH",
            currency="NGN",
        )

        results = selector.filter_by_country_and_currency("ng", "ngn")

        assert list(results) == [matching_account]

    def test_filter_by_country_and_currency_requires_both_values(
        self,
        selector,
    ):
        assert not selector.filter_by_country_and_currency(
            "",
            "NGN",
        ).exists()
        assert not selector.filter_by_country_and_currency(
            "NG",
            "",
        ).exists()

    def test_filter_by_bank_and_currency(self, selector):
        matching_account = VirtualAccountPaymentMethodFactory(
            bank_code="044",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            bank_code="058",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            bank_code="044",
            currency="USD",
        )

        results = selector.filter_by_bank_and_currency("044", "ngn")

        assert list(results) == [matching_account]

    def test_get_available_by_country_and_currency(self, selector):
        matching_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            country_code="NG",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            country_code="NG",
            currency="NGN",
        )

        results = selector.get_available_by_country_and_currency(
            "ng",
            "ngn",
        )

        assert list(results) == [matching_account]

    def test_get_active_by_bank_code(self, selector):
        matching_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            bank_code="044",
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            bank_code="044",
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            bank_code="058",
        )

        assert list(selector.get_active_by_bank_code("044")) == [
            matching_account,
        ]

    def test_get_active_by_bank_code_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.get_active_by_bank_code(" ").exists()


class TestVirtualAccountPaymentMethodSelectorBankAndProvider:
    def test_filter_by_bank_code_is_case_insensitive(self, selector):
        account = VirtualAccountPaymentMethodFactory(bank_code="044")

        assert list(selector.filter_by_bank_code(" 044 ")) == [account]

    def test_filter_by_bank_code_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.filter_by_bank_code("").exists()

    def test_filter_by_bank_codes(self, selector):
        first_account = VirtualAccountPaymentMethodFactory(bank_code="044")
        second_account = VirtualAccountPaymentMethodFactory(bank_code="058")
        VirtualAccountPaymentMethodFactory(bank_code="033")

        results = selector.filter_by_bank_codes(["044", "058"])

        assert set(results) == {first_account, second_account}

    def test_filter_by_bank_codes_returns_empty_for_empty_values(
        self,
        selector,
    ):
        assert not selector.filter_by_bank_codes([]).exists()

    def test_filter_by_bank_name(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            bank_name="Access Bank",
        )
        VirtualAccountPaymentMethodFactory(bank_name="Zenith Bank")

        assert list(selector.filter_by_bank_name("access bank")) == [account]

    def test_search_by_bank_name(self, selector):
        first_account = VirtualAccountPaymentMethodFactory(
            bank_name="Access Bank",
        )
        second_account = VirtualAccountPaymentMethodFactory(
            bank_name="Access Microfinance Bank",
        )
        VirtualAccountPaymentMethodFactory(bank_name="Zenith Bank")

        results = selector.search_by_bank_name("access")

        assert set(results) == {first_account, second_account}

    def test_search_by_bank_name_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.search_by_bank_name(" ").exists()

    def test_filter_by_provider_name(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_name="Payment Provider A",
        )
        VirtualAccountPaymentMethodFactory(
            provider_name="Payment Provider B",
        )

        assert list(
            selector.filter_by_provider_name("payment provider a"),
        ) == [account]

    def test_search_by_provider_name(self, selector):
        first_account = VirtualAccountPaymentMethodFactory(
            provider_name="Provider Alpha",
        )
        second_account = VirtualAccountPaymentMethodFactory(
            provider_name="Alpha Payments",
        )
        VirtualAccountPaymentMethodFactory(
            provider_name="Provider Beta",
        )

        results = selector.search_by_provider_name("alpha")

        assert set(results) == {first_account, second_account}

    def test_search_by_provider_name_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.search_by_provider_name("").exists()

    def test_get_by_provider_reference(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-001",
        )

        assert (
            selector.get_by_provider_reference(" provider-ref-001 ")
            == account
        )

    def test_get_by_provider_reference_returns_none_for_blank_value(
        self,
        selector,
    ):
        assert selector.get_by_provider_reference(" ") is None

    def test_filter_by_provider_reference(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-002",
        )
        VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-003",
        )

        assert list(
            selector.filter_by_provider_reference("provider-ref-002"),
        ) == [account]

    def test_search_by_provider_reference(self, selector):
        first_account = VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-alpha",
        )
        second_account = VirtualAccountPaymentMethodFactory(
            provider_reference="alpha-provider-ref",
        )
        VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-beta",
        )

        results = selector.search_by_provider_reference("alpha")

        assert set(results) == {first_account, second_account}

    def test_search_by_provider_reference_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.search_by_provider_reference("").exists()


class TestVirtualAccountPaymentMethodSelectorAccountNumber:
    def test_get_by_account_number(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            account_number="1234567890",
        )

        assert selector.get_by_account_number("1234567890") == account

    def test_get_by_account_number_normalizes_whitespace(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            account_number="1234567890",
        )

        assert selector.get_by_account_number(" 1234 567 890 ") == account

    def test_get_by_account_number_returns_none_for_blank_value(
        self,
        selector,
    ):
        assert selector.get_by_account_number(" ") is None

    def test_filter_by_account_number(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            account_number="1234567891",
        )
        VirtualAccountPaymentMethodFactory(
            account_number="1234567892",
        )

        assert list(
            selector.filter_by_account_number("1234567891"),
        ) == [account]

    def test_filter_by_account_number_normalizes_whitespace(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            account_number="1234567893",
        )

        assert list(
            selector.filter_by_account_number("1234 567 893"),
        ) == [account]

    def test_filter_by_account_number_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.filter_by_account_number("").exists()

    def test_get_by_bank_account(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            bank_code="044",
            account_number="1234567894",
        )
        VirtualAccountPaymentMethodFactory(
            bank_code="058",
            account_number="1234567894",
        )

        result = selector.get_by_bank_account("044", "1234567894")

        assert result == account

    def test_get_by_bank_account_normalizes_account_number(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            bank_code="044",
            account_number="1234567895",
        )

        result = selector.get_by_bank_account("044", "1234 567 895")

        assert result == account

    def test_get_by_bank_account_returns_none_for_missing_inputs(
        self,
        selector,
    ):
        assert selector.get_by_bank_account("", "1234567890") is None
        assert selector.get_by_bank_account("044", "") is None


class TestVirtualAccountPaymentMethodSelectorExpiration:
    def test_filter_by_expiration_range_with_both_bounds(self, selector):
        start_at = timezone.now()
        matching_account = VirtualAccountPaymentMethodFactory(
            expires_at=start_at + timedelta(days=2),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=start_at + timedelta(days=5),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=start_at - timedelta(days=1),
        )

        results = selector.filter_by_expiration_range(
            start_at=start_at,
            end_at=start_at + timedelta(days=3),
        )

        assert list(results) == [matching_account]

    def test_filter_by_expiration_range_with_start_only(self, selector):
        start_at = timezone.now()
        matching_account = VirtualAccountPaymentMethodFactory(
            expires_at=start_at + timedelta(days=2),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=start_at - timedelta(days=1),
        )

        results = selector.filter_by_expiration_range(start_at=start_at)

        assert list(results) == [matching_account]

    def test_filter_by_expiration_range_with_end_only(self, selector):
        end_at = timezone.now()
        matching_account = VirtualAccountPaymentMethodFactory(
            expires_at=end_at - timedelta(days=2),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=end_at + timedelta(days=1),
        )

        results = selector.filter_by_expiration_range(end_at=end_at)

        assert list(results) == [matching_account]

    def test_filter_by_expiration_range_returns_empty_for_reversed_bounds(
        self,
        selector,
    ):
        start_at = timezone.now()
        results = selector.filter_by_expiration_range(
            start_at=start_at + timedelta(days=2),
            end_at=start_at,
        )

        assert not results.exists()

    def test_get_expiring_soon_returns_accounts_within_window(
        self,
        selector,
    ):
        soon_account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() + timedelta(days=3),
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() + timedelta(days=10),
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            expires_at=timezone.now() + timedelta(days=2),
        )

        assert list(selector.get_expiring_soon(days=7)) == [soon_account]

    def test_get_expiring_soon_excludes_accounts_without_expiration(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=None,
        )

        assert account not in selector.get_expiring_soon(days=7)

    def test_get_expiring_soon_returns_empty_for_negative_days(
        self,
        selector,
    ):
        assert not selector.get_expiring_soon(days=-1).exists()

    def test_get_without_expiration(self, selector):
        account = VirtualAccountPaymentMethodFactory(expires_at=None)
        VirtualAccountPaymentMethodFactory(
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert list(selector.get_without_expiration()) == [account]

    def test_get_with_expiration(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            expires_at=timezone.now() + timedelta(days=1),
        )
        VirtualAccountPaymentMethodFactory(expires_at=None)

        assert list(selector.get_with_expiration()) == [account]


class TestVirtualAccountPaymentMethodSelectorSearchAndMetadata:
    def test_search_matches_account_name(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            account_name="Samuel Obitade",
        )
        VirtualAccountPaymentMethodFactory(
            account_name="Jane Doe",
        )

        assert list(selector.search("Samuel")) == [account]

    def test_search_matches_bank_name(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            bank_name="Access Bank",
        )

        assert list(selector.search("Access")) == [account]

    def test_search_matches_bank_code(self, selector):
        account = VirtualAccountPaymentMethodFactory(bank_code="044")

        assert list(selector.search("044")) == [account]

    def test_search_matches_provider_name(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_name="Provider Alpha",
        )

        assert list(selector.search("Alpha")) == [account]

    def test_search_matches_provider_reference(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_reference="reference-alpha-001",
        )

        assert list(selector.search("alpha-001")) == [account]

    def test_search_does_not_match_account_number_by_default(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            account_number="9876543210",
        )

        assert account not in selector.search("9876543210")

    def test_search_can_include_account_number_when_explicitly_enabled(
        self,
        selector,
    ):
        account = VirtualAccountPaymentMethodFactory(
            account_number="9876543211",
        )

        assert account in selector.search(
            "9876543211",
            include_account_number=True,
        )

    def test_search_returns_empty_for_blank_query(self, selector):
        assert not selector.search(" ").exists()

    def test_get_with_instructions(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            instructions="Transfer funds to this account.",
        )
        VirtualAccountPaymentMethodFactory(instructions="")

        assert list(selector.get_with_instructions()) == [account]

    def test_get_without_instructions(self, selector):
        account = VirtualAccountPaymentMethodFactory(instructions="")
        VirtualAccountPaymentMethodFactory(
            instructions="Transfer funds to this account.",
        )

        assert list(selector.get_without_instructions()) == [account]

    def test_filter_by_metadata_key(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            metadata={"allocation_id": "allocation-001"},
        )
        VirtualAccountPaymentMethodFactory(
            metadata={"other_key": "value"},
        )

        assert list(
            selector.filter_by_metadata_key("allocation_id"),
        ) == [account]

    def test_filter_by_metadata_key_returns_empty_for_blank_key(
        self,
        selector,
    ):
        assert not selector.filter_by_metadata_key(" ").exists()

    def test_filter_by_metadata_value(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            metadata={
                "allocation_id": "allocation-002",
                "environment": "production",
            },
        )
        VirtualAccountPaymentMethodFactory(
            metadata={
                "allocation_id": "allocation-003",
                "environment": "test",
            },
        )

        results = selector.filter_by_metadata_value(
            "environment",
            "production",
        )

        assert list(results) == [account]

    def test_filter_by_metadata_value_returns_empty_for_blank_key(
        self,
        selector,
    ):
        assert not selector.filter_by_metadata_value("", "value").exists()


class TestVirtualAccountPaymentMethodSelectorPaymentMethodRelations:
    def test_get_with_payment_method(self, selector, account):
        assert account in selector.get_with_payment_method()

    def test_filter_by_payment_method_status(self, selector, account):
        payment_method_status = getattr(
            account.payment_method,
            "status",
            None,
        )

        if payment_method_status is None:
            pytest.skip(
                "The central PaymentMethod model has no status attribute.",
            )

        assert account in selector.filter_by_payment_method_status(
            payment_method_status,
        )

    def test_filter_by_payment_method_type(self, selector, account):
        payment_method_type_id = getattr(
            account.payment_method,
            "payment_method_type_id",
            None,
        )

        if payment_method_type_id is None:
            pytest.skip(
                "The central PaymentMethod model has no payment_method_type relation.",
            )

        assert account in selector.filter_by_payment_method_type(
            payment_method_type_id,
        )

    def test_filter_by_payment_method_type_accepts_related_instance(
        self,
        selector,
        account,
    ):
        payment_method_type = getattr(
            account.payment_method,
            "payment_method_type",
            None,
        )

        if payment_method_type is None:
            pytest.skip(
                "The central PaymentMethod model has no payment_method_type relation.",
            )

        assert account in selector.filter_by_payment_method_type(
            payment_method_type,
        )

    def test_filter_by_payment_method_provider(self, selector, account):
        provider_id = getattr(
            account.payment_method,
            "provider_id",
            None,
        )

        if provider_id is None:
            pytest.skip(
                "The central PaymentMethod model has no provider relation.",
            )

        assert account in selector.filter_by_payment_method_provider(
            provider_id,
        )

    def test_filter_by_payment_method_provider_accepts_related_instance(
        self,
        selector,
        account,
    ):
        provider = getattr(account.payment_method, "provider", None)

        if provider is None:
            pytest.skip(
                "The central PaymentMethod model has no provider relation.",
            )

        assert account in selector.filter_by_payment_method_provider(
            provider,
        )

    def test_filter_by_payment_method_status_returns_empty_for_blank_value(
        self,
        selector,
    ):
        assert not selector.filter_by_payment_method_status("").exists()

    def test_filter_by_payment_method_type_returns_empty_for_missing_value(
        self,
        selector,
    ):
        assert not selector.filter_by_payment_method_type(None).exists()

    def test_filter_by_payment_method_provider_returns_empty_for_missing_value(
        self,
        selector,
    ):
        assert not selector.filter_by_payment_method_provider(None).exists()

    def test_get_with_provider_reference(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-present",
        )
        VirtualAccountPaymentMethodFactory(provider_reference="")

        assert list(selector.get_with_provider_reference()) == [account]

    def test_get_without_provider_reference(self, selector):
        account = VirtualAccountPaymentMethodFactory(
            provider_reference="",
        )
        VirtualAccountPaymentMethodFactory(
            provider_reference="provider-ref-present",
        )

        assert list(selector.get_without_provider_reference()) == [account]


class TestVirtualAccountPaymentMethodSelectorCollection:
    def test_get_collection_without_filters_returns_all(
        self,
        selector,
        account,
    ):
        another_account = VirtualAccountPaymentMethodFactory()

        results = selector.get_collection()

        assert set(results) == {account, another_account}

    def test_get_collection_combines_filters(self, selector):
        matching_account = VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            country_code="NG",
            currency="NGN",
            bank_code="044",
            provider_name="Provider Alpha",
            is_available=True,
            is_reusable=True,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.DYNAMIC,
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            country_code="NG",
            currency="NGN",
            bank_code="044",
            provider_name="Provider Alpha",
            is_available=True,
            is_reusable=True,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            country_code="GH",
            currency="GHS",
            bank_code="058",
            provider_name="Provider Beta",
            is_available=True,
            is_reusable=False,
        )

        results = selector.get_collection(
            account_type="static",
            status="pending",
            country_code="ng",
            currency="ngn",
            bank_code="044",
            provider_name="alpha",
            is_available=True,
            is_reusable=True,
        )

        assert list(results) == [matching_account]

    def test_get_collection_filters_by_payment_method_id(
        self,
        selector,
        account,
    ):
        VirtualAccountPaymentMethodFactory()

        results = selector.get_collection(
            payment_method_id=account.payment_method_id,
        )

        assert list(results) == [account]

    def test_get_collection_filters_by_expiration_bounds(self, selector):
        now = timezone.now()
        matching_account = VirtualAccountPaymentMethodFactory(
            expires_at=now + timedelta(days=2),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=now + timedelta(days=5),
        )
        VirtualAccountPaymentMethodFactory(
            expires_at=now - timedelta(days=1),
        )

        results = selector.get_collection(
            expires_after=now,
            expires_before=now + timedelta(days=3),
        )

        assert list(results) == [matching_account]

    @pytest.mark.parametrize(
        "filters",
        [
            {"account_type": ""},
            {"status": ""},
            {"country_code": ""},
            {"currency": ""},
            {"bank_code": ""},
            {"provider_name": ""},
            {"payment_method_id": ""},
        ],
    )
    def test_get_collection_returns_empty_for_blank_filter_values(
        self,
        selector,
        filters,
    ):
        VirtualAccountPaymentMethodFactory()

        assert not selector.get_collection(**filters).exists()

    def test_get_collection_returns_empty_for_reversed_expiration_bounds(
        self,
        selector,
    ):
        now = timezone.now()

        assert not selector.get_collection(
            expires_after=now + timedelta(days=2),
            expires_before=now,
        ).exists()


class TestVirtualAccountPaymentMethodSelectorCountsAndExistence:
    def test_count_all(self, selector):
        VirtualAccountPaymentMethodFactory.create_batch(3)

        assert selector.count_all() == 3

    def test_count_available(self, selector):
        VirtualAccountPaymentMethodFactory(is_available=True)
        VirtualAccountPaymentMethodFactory(is_available=True)
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert selector.count_available() == 2

    def test_count_usable(self, selector):
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        assert selector.count_usable() == 2

    def test_count_by_status(self, selector):
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )
        VirtualAccountPaymentMethodFactory(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert selector.count_by_status("PENDING") == 2

    def test_count_by_account_type(self, selector):
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.STATIC,
        )
        VirtualAccountPaymentMethodFactory(
            account_type=VirtualAccountPaymentMethod.AccountType.DYNAMIC,
        )

        assert selector.count_by_account_type("STATIC") == 2

    def test_count_by_bank_code(self, selector):
        VirtualAccountPaymentMethodFactory(bank_code="044")
        VirtualAccountPaymentMethodFactory(bank_code="044")
        VirtualAccountPaymentMethodFactory(bank_code="058")

        assert selector.count_by_bank_code("044") == 2

    def test_count_by_country_and_currency(self, selector):
        VirtualAccountPaymentMethodFactory(
            country_code="NG",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            country_code="NG",
            currency="NGN",
        )
        VirtualAccountPaymentMethodFactory(
            country_code="GH",
            currency="GHS",
        )

        assert selector.count_by_country_and_currency("NG", "NGN") == 2

    def test_exists_for_payment_method_returns_true(self, selector, account):
        assert selector.exists_for_payment_method(
            account.payment_method_id,
        )

    def test_exists_for_payment_method_returns_false_for_unknown_id(
        self,
        selector,
        account,
    ):
        import uuid

        assert not selector.exists_for_payment_method(uuid.uuid4())

    def test_exists_for_payment_method_returns_false_for_missing_id(
        self,
        selector,
    ):
        assert not selector.exists_for_payment_method(None)

    def test_exists_for_bank_account_returns_true(self, selector):
        VirtualAccountPaymentMethodFactory(
            bank_code="044",
            account_number="1234567896",
        )

        assert selector.exists_for_bank_account(
            "044",
            "1234567896",
        )

    def test_exists_for_bank_account_normalizes_account_number(
        self,
        selector,
    ):
        VirtualAccountPaymentMethodFactory(
            bank_code="044",
            account_number="1234567897",
        )

        assert selector.exists_for_bank_account(
            "044",
            "1234 567 897",
        )

    def test_exists_for_bank_account_returns_false_for_unknown_account(
        self,
        selector,
    ):
        assert not selector.exists_for_bank_account(
            "044",
            "1234567898",
        )

    def test_exists_for_bank_account_returns_false_for_missing_inputs(
        self,
        selector,
    ):
        assert not selector.exists_for_bank_account(
            "",
            "1234567899",
        )
        assert not selector.exists_for_bank_account(
            "044",
            "",
        )


class TestVirtualAccountPaymentMethodSelectorDisplayAndNormalization:
    def test_get_queryset_for_display_orders_by_newest_first(self, selector):
        older_account = VirtualAccountPaymentMethodFactory()
        newer_account = VirtualAccountPaymentMethodFactory()

        older_account.created_at = timezone.now() - timedelta(days=2)
        older_account.save(update_fields=["created_at"])

        newer_account.created_at = timezone.now()
        newer_account.save(update_fields=["created_at"])

        results = list(selector.get_queryset_for_display())

        assert results.index(newer_account) < results.index(older_account)

    def test_get_queryset_for_display_selects_related_payment_method(
        self,
        selector,
        account,
    ):
        queryset = selector.get_queryset_for_display()

        with pytest.django.asserts.assertNumQueries(1):
            selected_account = queryset.get(pk=account.pk)
            selected_account.payment_method

    def test_normalize_string_strips_whitespace(self, selector):
        assert selector._normalize_string("  value  ") == "value"

    def test_normalize_string_converts_to_uppercase(self, selector):
        assert selector._normalize_string(
            " ngn ",
            uppercase=True,
        ) == "NGN"

    def test_normalize_string_handles_none(self, selector):
        assert selector._normalize_string(None) == ""

    def test_normalize_values_handles_none(self, selector):
        assert selector._normalize_values(None) == []

    def test_normalize_values_handles_scalar_string(self, selector):
        assert selector._normalize_values("value") == ["value"]

    def test_normalize_values_handles_iterable(self, selector):
        assert selector._normalize_values(
            ["first", "", None, "second"],
        ) == ["first", "second"]

    def test_normalize_values_handles_non_iterable_scalar(self, selector):
        assert selector._normalize_values(123) == [123]

    def test_normalize_string_values_strips_and_deduplicates(
        self,
        selector,
    ):
        assert selector._normalize_string_values(
            [" NG ", "ng", "GH"],
            uppercase=True,
        ) == ["NG", "GH"]

    def test_normalize_string_values_handles_scalar(self, selector):
        assert selector._normalize_string_values(" ng ") == ["ng"]

    def test_normalize_account_number_removes_all_whitespace(self, selector):
        assert selector._normalize_account_number(
            " 1234 56\t78\n90 ",
        ) == "1234567890"

    def test_normalize_account_number_handles_none(self, selector):
        assert selector._normalize_account_number(None) == ""