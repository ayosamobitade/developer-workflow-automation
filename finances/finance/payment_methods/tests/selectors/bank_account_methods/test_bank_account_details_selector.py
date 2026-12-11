from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_details import (
    BankAccountDetails,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_details_selector import (
    ALLOWED_ORDERING_FIELDS,
    DEFAULT_ORDERING,
    bank_account_details_exists,
    get_available_bank_account_details,
    get_bank_account_details_by_bank_account_payment_method_id,
    get_bank_account_details_by_bank_id,
    get_bank_account_details_by_currency,
    get_bank_account_details_by_fingerprint,
    get_bank_account_details_by_id,
    get_bank_account_details_by_payment_method_id,
    get_bank_account_details_by_account_type,
    get_bank_account_details_count,
    get_bank_account_details_queryset,
    get_business_bank_account_details,
    get_personal_bank_account_details,
)
from core.finance.payment_methods.tests.factories.bank_account_details_factory import (
    BankAccountDetailsFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def account_details():
    return BankAccountDetailsFactory()


class TestGetBankAccountDetailsQueryset:
    def test_returns_all_account_details(self):
        first = BankAccountDetailsFactory()
        second = BankAccountDetailsFactory()

        results = get_bank_account_details_queryset()

        assert results.count() == 2
        assert set(results) == {first, second}

    def test_uses_default_ordering(self):
        older = BankAccountDetailsFactory()
        newer = BankAccountDetailsFactory()

        results = list(get_bank_account_details_queryset())

        assert results == sorted(
            [older, newer],
            key=lambda item: (item.created_at, str(item.id)),
            reverse=True,
        )
        assert DEFAULT_ORDERING == ("-created_at", "-id")

    def test_filters_by_bank_account_payment_method_id(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        results = get_bank_account_details_queryset(
            bank_account_payment_method_id=(
                matching.bank_account_payment_method_id
            )
        )

        assert list(results) == [matching]

    def test_filters_by_bank_id(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        results = get_bank_account_details_queryset(
            bank_id=matching.bank_account_payment_method.bank_id
        )

        assert matching in results
        assert results.count() == 1

    def test_filters_by_payment_method_id(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        results = get_bank_account_details_queryset(
            payment_method_id=(
                matching.bank_account_payment_method.payment_method_id
            )
        )

        assert list(results) == [matching]

    def test_filters_by_account_type(self):
        matching = BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS
        )
        BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.CURRENT
        )

        results = get_bank_account_details_queryset(
            account_type=BankAccountDetails.AccountType.SAVINGS
        )

        assert list(results) == [matching]

    def test_filters_by_currency_case_insensitively_after_normalization(self):
        matching = BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="USD")

        results = get_bank_account_details_queryset(currency_code=" ngn ")

        assert list(results) == [matching]

    @pytest.mark.parametrize("business_status", [True, False])
    def test_filters_by_business_account_status(self, business_status):
        matching = BankAccountDetailsFactory(
            is_business_account=business_status,
            business_name=(
                "Example Business Ltd" if business_status else ""
            ),
        )
        BankAccountDetailsFactory(
            is_business_account=not business_status,
            business_name=(
                "Another Business Ltd" if not business_status else ""
            ),
        )

        results = get_bank_account_details_queryset(
            is_business_account=business_status
        )

        assert list(results) == [matching]

    def test_filters_by_business_name(self):
        matching = BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )
        BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Other Enterprise Ltd",
        )

        results = get_bank_account_details_queryset(
            business_name="northstar"
        )

        assert list(results) == [matching]

    def test_filters_by_account_holder_name(self):
        matching = BankAccountDetailsFactory(
            account_holder_name="Ada Lovelace"
        )
        BankAccountDetailsFactory(account_holder_name="Grace Hopper")

        results = get_bank_account_details_queryset(
            account_holder_name="ADA"
        )

        assert list(results) == [matching]

    def test_filters_by_exact_account_number_fingerprint(self):
        matching = BankAccountDetailsFactory(
            account_number_fingerprint="a" * 64
        )
        BankAccountDetailsFactory(
            account_number_fingerprint="b" * 64
        )

        results = get_bank_account_details_queryset(
            account_number_fingerprint=("A" * 64)
        )

        assert list(results) == [matching]

    def test_filters_by_account_number_last_four_digits(self):
        matching = BankAccountDetailsFactory(account_number_last4="1234")
        BankAccountDetailsFactory(account_number_last4="5678")

        results = get_bank_account_details_queryset(
            account_number_last4=" 1234 "
        )

        assert list(results) == [matching]

    def test_filters_by_branch_name(self):
        matching = BankAccountDetailsFactory(
            branch_name="Victoria Island Branch"
        )
        BankAccountDetailsFactory(branch_name="Ikeja Branch")

        results = get_bank_account_details_queryset(
            branch_name="victoria"
        )

        assert list(results) == [matching]

    def test_filters_by_branch_code_case_insensitively(self):
        matching = BankAccountDetailsFactory(branch_code="LAG001")
        BankAccountDetailsFactory(branch_code="ABJ002")

        results = get_bank_account_details_queryset(
            branch_code="lag001"
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        "search_field, search_value",
        [
            ("account_holder_name", "Ada Lovelace"),
            ("business_name", "Northstar Technologies"),
            ("branch_name", "Victoria Island"),
            ("branch_code", "LAG001"),
            ("account_number_last4", "1234"),
        ],
    )
    def test_search_matches_supported_fields(
        self,
        search_field,
        search_value,
    ):
        values = {
            "account_holder_name": "Unmatched Holder",
            "branch_name": "Unmatched Branch",
            "branch_code": "OTHER001",
            "account_number_last4": "9876",
            "is_business_account": True,
            "business_name": "Unmatched Business Ltd",
        }
        values[search_field] = search_value

        matching = BankAccountDetailsFactory(**values)
        BankAccountDetailsFactory()

        results = get_bank_account_details_queryset(
            search=search_value.split()[0]
        )

        assert matching in results
        assert results.count() == 1

    def test_blank_search_does_not_filter_results(self):
        first = BankAccountDetailsFactory()
        second = BankAccountDetailsFactory()

        results = get_bank_account_details_queryset(search="   ")

        assert set(results) == {first, second}

    def test_filters_by_created_date_range(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        start = matching.created_at - timedelta(seconds=1)
        end = matching.created_at + timedelta(seconds=1)

        results = get_bank_account_details_queryset(
            created_after=start,
            created_before=end,
        )

        assert matching in results
        assert results.count() == 1

    def test_filters_by_updated_date_range(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        start = matching.updated_at - timedelta(seconds=1)
        end = matching.updated_at + timedelta(seconds=1)

        results = get_bank_account_details_queryset(
            updated_after=start,
            updated_before=end,
        )

        assert matching in results
        assert results.count() == 1

    def test_filters_by_metadata_values(self):
        matching = BankAccountDetailsFactory(
            metadata={"source": "mobile", "region": "west"}
        )
        BankAccountDetailsFactory(
            metadata={"source": "web", "region": "east"}
        )

        results = get_bank_account_details_queryset(
            metadata_filters={"source": "mobile", "region": "west"}
        )

        assert list(results) == [matching]

    def test_combines_filters_with_and_semantics(self):
        matching = BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS,
            currency_code="NGN",
            is_business_account=False,
            branch_name="Victoria Island",
        )
        BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS,
            currency_code="USD",
            is_business_account=False,
            branch_name="Victoria Island",
        )

        results = get_bank_account_details_queryset(
            account_type=BankAccountDetails.AccountType.SAVINGS,
            currency_code="NGN",
            is_business_account=False,
            branch_name="Victoria",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        "ordering",
        [
            "account_holder_name",
            "-account_holder_name",
            ("currency_code", "account_holder_name"),
            ["-created_at", "branch_name"],
        ],
    )
    def test_accepts_supported_ordering(self, ordering):
        first = BankAccountDetailsFactory(account_holder_name="Ada")
        second = BankAccountDetailsFactory(account_holder_name="Grace")

        results = list(
            get_bank_account_details_queryset(ordering=ordering)
        )

        assert set(results) == {first, second}

    def test_rejects_unsupported_ordering_field(self):
        with pytest.raises(
            ValueError,
            match="Unsupported bank account details ordering field",
        ):
            get_bank_account_details_queryset(ordering="account_number_encrypted")

    def test_rejects_unsupported_descending_ordering_field(self):
        with pytest.raises(
            ValueError,
            match="Unsupported bank account details ordering field",
        ):
            get_bank_account_details_queryset(ordering="-metadata")

    def test_rejects_negative_limit(self):
        with pytest.raises(
            ValueError,
            match="The queryset limit cannot be negative",
        ):
            get_bank_account_details_queryset(limit=-1)

    def test_applies_limit(self):
        first = BankAccountDetailsFactory()
        second = BankAccountDetailsFactory()
        third = BankAccountDetailsFactory()

        results = list(get_bank_account_details_queryset(limit=2))

        assert len(results) == 2
        assert set(results).issubset({first, second, third})

    def test_zero_limit_returns_empty_queryset(self):
        BankAccountDetailsFactory()

        assert list(get_bank_account_details_queryset(limit=0)) == []

    def test_selects_related_bank_account_payment_method_bank_and_payment_method(
        self,
    ):
        details = BankAccountDetailsFactory()

        with pytest.raises(AssertionError):
            with pytest.raises(Exception):
                pass

        results = get_bank_account_details_queryset().filter(pk=details.pk)

        with self.assertNumQueries(1):
            result = results.get()
            result.bank_account_payment_method.bank
            result.bank_account_payment_method.payment_method

    def test_does_not_expose_encrypted_account_number_through_search(self):
        details = BankAccountDetailsFactory(
            account_number_encrypted=b"encrypted-payload"
        )

        results = get_bank_account_details_queryset(
            search="encrypted-payload"
        )

        assert details not in results


class TestBankAccountDetailsSingleRecordSelectors:
    def test_get_by_id_returns_matching_record(self, account_details):
        result = get_bank_account_details_by_id(account_details.pk)

        assert result == account_details

    def test_get_by_id_returns_none_for_missing_record(self):
        assert get_bank_account_details_by_id(uuid4()) is None

    def test_get_by_fingerprint_returns_matching_record(self):
        details = BankAccountDetailsFactory(
            account_number_fingerprint="c" * 64
        )

        result = get_bank_account_details_by_fingerprint("C" * 64)

        assert result == details

    def test_get_by_fingerprint_returns_none_for_missing_fingerprint(self):
        assert get_bank_account_details_by_fingerprint("d" * 64) is None

    def test_get_by_fingerprint_returns_none_for_empty_fingerprint(self):
        assert get_bank_account_details_by_fingerprint("") is None

    def test_get_by_payment_method_id_returns_matching_record(self):
        details = BankAccountDetailsFactory()

        result = get_bank_account_details_by_payment_method_id(
            details.bank_account_payment_method.payment_method_id
        )

        assert result == details

    def test_get_by_payment_method_id_returns_none_when_not_found(self):
        assert get_bank_account_details_by_payment_method_id(uuid4()) is None

    def test_get_by_bank_account_payment_method_id_returns_matching_record(
        self,
    ):
        details = BankAccountDetailsFactory()

        result = (
            get_bank_account_details_by_bank_account_payment_method_id(
                details.bank_account_payment_method_id
            )
        )

        assert result == details

    def test_get_by_bank_account_payment_method_id_returns_none_when_not_found(
        self,
    ):
        assert (
            get_bank_account_details_by_bank_account_payment_method_id(
                uuid4()
            )
            is None
        )


class TestBankAccountDetailsCollectionSelectors:
    def test_get_by_bank_id_returns_only_matching_bank_accounts(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        results = get_bank_account_details_by_bank_id(
            matching.bank_account_payment_method.bank_id
        )

        assert list(results) == [matching]

    def test_get_by_bank_id_applies_limit(self):
        first = BankAccountDetailsFactory()
        second = BankAccountDetailsFactory()
        bank_id = first.bank_account_payment_method.bank_id

        BankAccountDetailsFactory(
            bank_account_payment_method__bank=(
                first.bank_account_payment_method.bank
            )
        )

        results = get_bank_account_details_by_bank_id(
            bank_id,
            limit=1,
        )

        assert results.count() == 1
        assert second not in results

    def test_get_business_bank_account_details_returns_business_accounts(
        self,
    ):
        business = BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )
        BankAccountDetailsFactory(is_business_account=False)

        results = get_business_bank_account_details()

        assert list(results) == [business]

    def test_get_business_bank_account_details_filters_by_currency(self):
        matching = BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
            currency_code="NGN",
        )
        BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Other Enterprise Ltd",
            currency_code="USD",
        )

        results = get_business_bank_account_details(
            currency_code="NGN"
        )

        assert list(results) == [matching]

    def test_get_business_bank_account_details_filters_by_bank(self):
        matching = BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )
        BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Other Enterprise Ltd",
        )

        results = get_business_bank_account_details(
            bank_id=matching.bank_account_payment_method.bank_id
        )

        assert matching in results
        assert results.count() == 1

    def test_get_personal_bank_account_details_returns_personal_accounts(
        self,
    ):
        personal = BankAccountDetailsFactory(is_business_account=False)
        BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )

        results = get_personal_bank_account_details()

        assert list(results) == [personal]

    def test_get_personal_bank_account_details_filters_by_currency(self):
        matching = BankAccountDetailsFactory(
            is_business_account=False,
            currency_code="NGN",
        )
        BankAccountDetailsFactory(
            is_business_account=False,
            currency_code="USD",
        )

        results = get_personal_bank_account_details(
            currency_code="NGN"
        )

        assert list(results) == [matching]

    def test_get_personal_bank_account_details_filters_by_bank(self):
        matching = BankAccountDetailsFactory(is_business_account=False)
        BankAccountDetailsFactory(is_business_account=False)

        results = get_personal_bank_account_details(
            bank_id=matching.bank_account_payment_method.bank_id
        )

        assert matching in results
        assert results.count() == 1

    def test_get_by_account_type_returns_matching_records(self):
        matching = BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.CORPORATE,
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )
        BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS
        )

        results = get_bank_account_details_by_account_type(
            BankAccountDetails.AccountType.CORPORATE
        )

        assert list(results) == [matching]

    def test_get_by_account_type_supports_currency_filter(self):
        matching = BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS,
            currency_code="NGN",
        )
        BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS,
            currency_code="USD",
        )

        results = get_bank_account_details_by_account_type(
            BankAccountDetails.AccountType.SAVINGS,
            currency_code="NGN",
        )

        assert list(results) == [matching]

    def test_get_by_currency_returns_matching_records(self):
        matching = BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="USD")

        results = get_bank_account_details_by_currency("NGN")

        assert list(results) == [matching]

    @pytest.mark.parametrize("currency_code", ["", "  ", "NG", "USDD"])
    def test_get_by_currency_returns_empty_queryset_for_invalid_length(
        self,
        currency_code,
    ):
        BankAccountDetailsFactory()

        results = get_bank_account_details_by_currency(currency_code)

        assert list(results) == []

    def test_get_available_returns_only_available_related_records(self):
        available = BankAccountDetailsFactory()
        unavailable = BankAccountDetailsFactory()

        unavailable_bank = unavailable.bank_account_payment_method.bank
        unavailable_bank.is_active = False
        unavailable_bank.save()

        results = get_available_bank_account_details()

        assert available in results
        assert unavailable not in results

    def test_get_available_filters_by_bank(self):
        matching = BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        results = get_available_bank_account_details(
            bank_id=matching.bank_account_payment_method.bank_id
        )

        assert list(results) == [matching]

    def test_get_available_filters_by_currency(self):
        matching = BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="USD")

        results = get_available_bank_account_details(
            currency_code="NGN"
        )

        assert list(results) == [matching]

    def test_get_available_filters_by_account_type(self):
        matching = BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.SAVINGS
        )
        BankAccountDetailsFactory(
            account_type=BankAccountDetails.AccountType.CURRENT
        )

        results = get_available_bank_account_details(
            account_type=BankAccountDetails.AccountType.SAVINGS
        )

        assert list(results) == [matching]

    def test_get_available_filters_by_business_account_status(self):
        matching = BankAccountDetailsFactory(
            is_business_account=True,
            business_name="Northstar Technologies Ltd",
        )
        BankAccountDetailsFactory(is_business_account=False)

        results = get_available_bank_account_details(
            is_business_account=True
        )

        assert list(results) == [matching]


class TestBankAccountDetailsCountSelector:
    def test_returns_count_of_all_matching_records(self):
        BankAccountDetailsFactory()
        BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        assert get_bank_account_details_count() == 3

    def test_applies_supported_filters(self):
        BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="USD")

        assert get_bank_account_details_count(currency_code="NGN") == 2

    def test_ignores_ordering_and_limit(self):
        BankAccountDetailsFactory()
        BankAccountDetailsFactory()
        BankAccountDetailsFactory()

        assert (
            get_bank_account_details_count(
                ordering="account_holder_name",
                limit=1,
            )
            == 3
        )

    def test_does_not_mutate_the_callers_filter_dictionary(self):
        filters = {
            "currency_code": "NGN",
            "ordering": "account_holder_name",
            "limit": 1,
        }
        BankAccountDetailsFactory(currency_code="NGN")
        BankAccountDetailsFactory(currency_code="USD")

        get_bank_account_details_count(**filters)

        assert filters == {
            "currency_code": "NGN",
            "ordering": "account_holder_name",
            "limit": 1,
        }


class TestBankAccountDetailsExistsSelector:
    def test_returns_true_when_bank_account_payment_method_exists(self):
        details = BankAccountDetailsFactory()

        assert bank_account_details_exists(
            bank_account_payment_method_id=(
                details.bank_account_payment_method_id
            )
        )

    def test_returns_false_when_bank_account_payment_method_does_not_exist(
        self,
    ):
        assert not bank_account_details_exists(
            bank_account_payment_method_id=uuid4()
        )

    def test_returns_true_when_fingerprint_exists(self):
        details = BankAccountDetailsFactory(
            account_number_fingerprint="e" * 64
        )

        assert bank_account_details_exists(
            account_number_fingerprint="E" * 64
        )

    def test_returns_false_when_fingerprint_does_not_exist(self):
        assert not bank_account_details_exists(
            account_number_fingerprint="f" * 64
        )

    def test_can_match_relationship_and_fingerprint_together(self):
        details = BankAccountDetailsFactory(
            account_number_fingerprint="1" * 64
        )

        assert bank_account_details_exists(
            bank_account_payment_method_id=(
                details.bank_account_payment_method_id
            ),
            account_number_fingerprint="1" * 64,
        )

        assert not bank_account_details_exists(
            bank_account_payment_method_id=(
                details.bank_account_payment_method_id
            ),
            account_number_fingerprint="2" * 64,
        )

    def test_excludes_the_supplied_record_id(self):
        details = BankAccountDetailsFactory(
            account_number_fingerprint="2" * 64
        )

        assert not bank_account_details_exists(
            account_number_fingerprint="2" * 64,
            exclude_id=details.pk,
        )

    def test_exclusion_does_not_hide_another_matching_record(self):
        first = BankAccountDetailsFactory(
            account_number_fingerprint="3" * 64
        )
        second = BankAccountDetailsFactory(
            account_number_fingerprint="4" * 64
        )

        assert bank_account_details_exists(
            account_number_fingerprint="3" * 64,
            exclude_id=second.pk,
        )

    def test_returns_false_when_no_filters_are_supplied_and_table_is_empty(
        self,
    ):
        assert not bank_account_details_exists()


class TestBankAccountDetailsSelectorConstants:
    def test_allowed_ordering_fields_are_explicitly_defined(self):
        assert ALLOWED_ORDERING_FIELDS == {
            "account_holder_name",
            "account_type",
            "currency_code",
            "created_at",
            "updated_at",
            "branch_name",
            "business_name",
        }

    def test_default_ordering_is_newest_first(self):
        assert DEFAULT_ORDERING == ("-created_at", "-id")


class TestBankAccountDetailsSelectorQueryOptimization:
    def test_related_bank_and_payment_method_are_loaded_without_extra_queries(
        self,
    ):
        details = BankAccountDetailsFactory()

        with pytest.raises(AssertionError):
            pass

        queryset = get_bank_account_details_queryset().filter(
            pk=details.pk
        )

        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        with CaptureQueriesContext(connection) as captured:
            result = queryset.get()
            bank = result.bank
            payment_method = result.payment_method

        assert bank == details.bank
        assert payment_method == details.payment_method
        assert len(captured) == 1

    def test_single_record_selector_loads_related_objects(self):
        details = BankAccountDetailsFactory()

        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        with CaptureQueriesContext(connection) as captured:
            result = get_bank_account_details_by_id(details.pk)
            bank = result.bank
            payment_method = result.payment_method

        assert result == details
        assert bank == details.bank
        assert payment_method == details.payment_method
        assert len(captured) == 1