import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_merchant_account_selector import (
    count_payment_provider_merchant_accounts,
    count_payment_provider_merchant_accounts_by_status,
    count_payment_provider_merchant_accounts_by_type,
    filter_payment_provider_merchant_accounts,
    get_active_payment_provider_merchant_accounts,
    get_disconnected_payment_provider_merchant_accounts,
    get_inactive_payment_provider_merchant_accounts,
    get_merchant_accounts_under_review,
    get_payment_provider_merchant_account_by_external_id,
    get_payment_provider_merchant_account_by_id,
    get_payment_provider_merchant_account_by_id_or_none,
    get_payment_provider_merchant_account_by_reference,
    get_payment_provider_merchant_account_by_registration_number,
    get_payment_provider_merchant_account_count_by_parent,
    get_payment_provider_merchant_account_queryset,
    get_payment_provider_merchant_account_queryset_for_export,
    get_payment_provider_merchant_account_queryset_for_update,
    get_payment_provider_merchant_accounts,
    get_payment_provider_merchant_accounts_by_country,
    get_payment_provider_merchant_accounts_by_status,
    get_payment_provider_merchant_accounts_by_type,
    get_payment_provider_merchant_accounts_for_provider,
    get_payment_provider_merchant_accounts_for_provider_account,
    get_payment_provider_merchant_accounts_with_connection_errors,
    get_pending_payment_provider_merchant_accounts,
    get_recently_created_payment_provider_merchant_accounts,
    get_recently_verified_payment_provider_merchant_accounts,
    get_rejected_payment_provider_merchant_accounts,
    get_suspended_payment_provider_merchant_accounts,
    get_unverified_payment_provider_merchant_accounts,
    get_verified_payment_provider_merchant_accounts,
    payment_provider_merchant_account_exists,
    payment_provider_merchant_account_external_id_exists,
    payment_provider_merchant_account_reference_exists,
    search_payment_provider_merchant_accounts,
)
from tests.factories.payment_provider_merchant_account_factory import (
    PaymentProviderMerchantAccountFactory,
)


pytestmark = pytest.mark.django_db


def create_merchant(**kwargs):
    """Create a merchant account with a unique reference."""
    return PaymentProviderMerchantAccountFactory.create(**kwargs)


def create_active_merchant(**kwargs):
    """Create an active merchant and activate its parent account."""
    parent_account = kwargs.pop("payment_provider_account", None)

    if parent_account is None:
        from tests.factories.payment_provider_account_factory import (
            PaymentProviderAccountFactory,
        )

        parent_account = PaymentProviderAccountFactory.create(
            status="active",
            is_active=True,
        )
    else:
        parent_account.status = "active"
        parent_account.is_active = True
        parent_account.save(update_fields=["status", "is_active"])

    return create_merchant(
        payment_provider_account=parent_account,
        registered_country="",
        **kwargs,
        active=True,
    )


class TestPaymentProviderMerchantAccountBaseQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_merchant_account_queryset()

        assert queryset.model is PaymentProviderMerchantAccount

    def test_queryset_is_lazy(self):
        create_merchant()

        with CaptureQueriesContext(connection) as queries:
            queryset = get_payment_provider_merchant_account_queryset()
            assert queryset is not None

        assert len(queries) == 0

    def test_default_queryset_selects_related_objects(self):
        merchant = create_merchant()

        queryset = get_payment_provider_merchant_account_queryset()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=merchant.pk)
            result.payment_provider_account
            result.created_by
            result.updated_by

        assert len(queries) == 1

    def test_queryset_can_disable_related_loading(self):
        merchant = create_merchant()

        queryset = get_payment_provider_merchant_account_queryset(
            with_relations=False,
        )

        assert queryset.query.select_related is False
        assert queryset.get(pk=merchant.pk).pk == merchant.pk

    def test_queryset_accepts_custom_ordering(self):
        first = create_merchant(name="Zulu Merchant")
        second = create_merchant(name="Alpha Merchant")

        queryset = get_payment_provider_merchant_account_queryset(
            ordering=["-name"],
        )

        assert list(queryset[:2]) == [first, second]


class TestPaymentProviderMerchantAccountSingleRecordSelectors:
    def test_get_by_id_returns_matching_merchant(self):
        merchant = create_merchant()

        result = get_payment_provider_merchant_account_by_id(merchant.pk)

        assert result == merchant

    def test_get_by_id_raises_for_missing_record(self):
        with pytest.raises(PaymentProviderMerchantAccount.DoesNotExist):
            get_payment_provider_merchant_account_by_id(
                "00000000-0000-0000-0000-000000000001",
            )

    def test_get_by_id_or_none_returns_matching_merchant(self):
        merchant = create_merchant()

        result = get_payment_provider_merchant_account_by_id_or_none(
            merchant.pk,
        )

        assert result == merchant

    def test_get_by_id_or_none_returns_none_for_missing_record(self):
        result = get_payment_provider_merchant_account_by_id_or_none(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_get_by_reference_scopes_to_parent_account(self):
        merchant = create_merchant(reference="merchant-reference")

        result = get_payment_provider_merchant_account_by_reference(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
        )

        assert result == merchant

    def test_get_by_reference_raises_for_missing_reference(self):
        merchant = create_merchant()

        with pytest.raises(PaymentProviderMerchantAccount.DoesNotExist):
            get_payment_provider_merchant_account_by_reference(
                payment_provider_account=merchant.payment_provider_account,
                reference="missing-reference",
            )

    def test_get_by_external_id_returns_matching_merchant(self):
        merchant = create_merchant(
            external_merchant_id="external-merchant-001",
        )

        result = get_payment_provider_merchant_account_by_external_id(
            external_merchant_id=merchant.external_merchant_id,
        )

        assert result == merchant

    def test_get_by_external_id_can_scope_to_parent_account(self):
        merchant = create_merchant(
            external_merchant_id="external-merchant-002",
        )

        result = get_payment_provider_merchant_account_by_external_id(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id=merchant.external_merchant_id,
        )

        assert result == merchant

    def test_get_by_external_id_raises_for_missing_record(self):
        with pytest.raises(PaymentProviderMerchantAccount.DoesNotExist):
            get_payment_provider_merchant_account_by_external_id(
                external_merchant_id="missing-external-id",
            )

    def test_get_by_registration_number_returns_matching_merchant(self):
        merchant = create_merchant(
            registration_number="RC-123456",
            registered_country="NG",
        )

        result = get_payment_provider_merchant_account_by_registration_number(
            registration_number="RC-123456",
        )

        assert result == merchant

    def test_get_by_registration_number_can_scope_to_parent(self):
        merchant = create_merchant(
            registration_number="RC-654321",
        )

        result = get_payment_provider_merchant_account_by_registration_number(
            registration_number="RC-654321",
            payment_provider_account=merchant.payment_provider_account,
        )

        assert result == merchant

    def test_get_by_registration_number_normalizes_country_filter(self):
        merchant = create_merchant(
            registration_number="RC-COUNTRY-001",
            registered_country="NG",
        )

        result = get_payment_provider_merchant_account_by_registration_number(
            registration_number="RC-COUNTRY-001",
            registered_country=" ng ",
        )

        assert result == merchant

    def test_get_by_registration_number_returns_none_when_missing(self):
        result = get_payment_provider_merchant_account_by_registration_number(
            registration_number="missing-registration-number",
        )

        assert result is None


class TestPaymentProviderMerchantAccountGeneralSelectors:
    def test_get_all_merchant_accounts(self):
        first = create_merchant()
        second = create_merchant()

        results = get_payment_provider_merchant_accounts()

        assert first in results
        assert second in results

    def test_filter_by_parent_account(self):
        merchant = create_merchant()
        other_merchant = create_merchant()

        results = get_payment_provider_merchant_accounts(
            payment_provider_account=merchant.payment_provider_account,
        )

        assert merchant in results
        assert other_merchant not in results

    def test_filter_by_parent_account_id(self):
        merchant = create_merchant()

        results = get_payment_provider_merchant_accounts(
            payment_provider_account_id=merchant.payment_provider_account_id,
        )

        assert list(results) == [merchant]

    def test_filter_by_provider(self):
        merchant = create_merchant()
        provider = merchant.payment_provider_account.payment_provider

        results = get_payment_provider_merchant_accounts(
            payment_provider=provider,
        )

        assert merchant in results

    def test_filter_by_provider_id(self):
        merchant = create_merchant()
        provider_id = merchant.payment_provider_account.payment_provider_id

        results = get_payment_provider_merchant_accounts(
            payment_provider_id=provider_id,
        )

        assert merchant in results

    def test_filter_by_status(self):
        pending = create_merchant(status="pending")
        create_merchant(status="under_review")

        results = get_payment_provider_merchant_accounts(status="pending")

        assert list(results) == [pending]

    def test_filter_by_merchant_type(self):
        individual = create_merchant(merchant_type="individual")
        create_merchant(merchant_type="company")

        results = get_payment_provider_merchant_accounts(
            merchant_type="individual",
        )

        assert list(results) == [individual]

    def test_filter_by_active_flag_false(self):
        inactive = create_merchant(is_active=False)
        create_merchant(is_active=True, status="active")

        results = get_payment_provider_merchant_accounts(is_active=False)

        assert inactive in results

    def test_filter_by_registered_country_normalizes_country(self):
        merchant = create_merchant(registered_country="NG")
        create_merchant(registered_country="US")

        results = get_payment_provider_merchant_accounts(
            registered_country=" ng ",
        )

        assert list(results) == [merchant]

    def test_filter_can_combine_multiple_arguments(self):
        merchant = create_merchant(
            status="pending",
            merchant_type="company",
            registered_country="NG",
        )
        create_merchant(
            status="under_review",
            merchant_type="company",
            registered_country="NG",
        )

        results = get_payment_provider_merchant_accounts(
            status="pending",
            merchant_type="company",
            is_active=False,
            registered_country="NG",
        )

        assert list(results) == [merchant]

    def test_for_provider_account_delegates_filters(self):
        merchant = create_merchant(status="pending")

        results = get_payment_provider_merchant_accounts_for_provider_account(
            merchant.payment_provider_account,
            status="pending",
        )

        assert list(results) == [merchant]

    def test_for_provider_delegates_filters(self):
        merchant = create_merchant(status="pending")
        provider = merchant.payment_provider_account.payment_provider

        results = get_payment_provider_merchant_accounts_for_provider(
            provider,
            status="pending",
        )

        assert merchant in results


class TestPaymentProviderMerchantAccountLifecycleSelectors:
    def test_get_active_merchants(self):
        active = create_active_merchant()
        create_merchant(status="pending")

        results = get_active_payment_provider_merchant_accounts()

        assert list(results) == [active]

    def test_get_active_merchants_can_filter_by_parent(self):
        active = create_active_merchant()
        other_active = create_active_merchant()

        results = get_active_payment_provider_merchant_accounts(
            payment_provider_account=active.payment_provider_account,
        )

        assert list(results) == [active]
        assert other_active not in results

    def test_get_active_merchants_can_filter_by_country(self):
        active = create_active_merchant(registered_country="NG")
        create_active_merchant(registered_country="US")

        results = get_active_payment_provider_merchant_accounts(
            registered_country=" ng ",
        )

        assert list(results) == [active]

    def test_get_inactive_merchants(self):
        inactive = create_merchant(status="pending", is_active=False)
        create_active_merchant()

        results = get_inactive_payment_provider_merchant_accounts()

        assert inactive in results
        assert all(not item.is_active for item in results)

    def test_get_inactive_merchants_can_filter_by_status(self):
        pending = create_merchant(status="pending")
        create_merchant(status="rejected")

        results = get_inactive_payment_provider_merchant_accounts(
            status="pending",
        )

        assert list(results) == [pending]

    def test_get_pending_merchants(self):
        pending = create_merchant(status="pending")
        create_merchant(status="under_review")

        results = get_pending_payment_provider_merchant_accounts()

        assert list(results) == [pending]

    def test_get_pending_merchants_can_filter_by_parent(self):
        pending = create_merchant(status="pending")
        other_pending = create_merchant(status="pending")

        results = get_pending_payment_provider_merchant_accounts(
            payment_provider_account=pending.payment_provider_account,
        )

        assert list(results) == [pending]
        assert other_pending not in results

    def test_get_merchants_under_review(self):
        under_review = create_merchant(status="under_review")
        create_merchant(status="pending")

        results = get_merchant_accounts_under_review()

        assert list(results) == [under_review]

    def test_get_verified_merchants(self):
        verified = create_merchant(verified=True)
        create_merchant(status="pending")

        results = get_verified_payment_provider_merchant_accounts()

        assert list(results) == [verified]

    def test_get_verified_merchants_can_filter_by_country(self):
        verified = create_merchant(
            verified=True,
            registered_country="NG",
        )
        create_merchant(
            verified=True,
            registered_country="US",
        )

        results = get_verified_payment_provider_merchant_accounts(
            registered_country=" ng ",
        )

        assert list(results) == [verified]

    def test_get_unverified_merchants(self):
        unverified = create_merchant(status="pending")
        create_merchant(verified=True)

        results = get_unverified_payment_provider_merchant_accounts()

        assert unverified in results
        assert all(item.verified_at is None for item in results)

    def test_get_suspended_merchants(self):
        suspended = create_merchant(suspended=True)
        create_merchant(status="pending")

        results = get_suspended_payment_provider_merchant_accounts()

        assert list(results) == [suspended]

    def test_get_rejected_merchants(self):
        rejected = create_merchant(rejected=True)
        create_merchant(status="pending")

        results = get_rejected_payment_provider_merchant_accounts()

        assert list(results) == [rejected]

    def test_get_disconnected_merchants(self):
        disconnected = create_merchant(status="disconnected")
        create_merchant(status="pending")

        results = get_disconnected_payment_provider_merchant_accounts()

        assert list(results) == [disconnected]

    def test_get_merchants_with_connection_errors(self):
        errored = create_merchant(connection_error="Provider timeout")
        create_merchant(connection_error="")

        results = get_payment_provider_merchant_accounts_with_connection_errors()

        assert list(results) == [errored]


class TestPaymentProviderMerchantAccountSearch:
    @pytest.mark.parametrize(
        "field_name,search_value",
        [
            ("name", "Northstar"),
            ("display_name", "Northstar Trading"),
            ("reference", "northstar-ref"),
            ("external_merchant_id", "external-northstar"),
            ("registration_number", "RC-NORTHSTAR"),
            ("tax_identification_number", "TIN-NORTHSTAR"),
            ("contact_name", "Ada Northstar"),
            ("contact_email", "northstar@example.com"),
            ("contact_phone", "+2348012345678"),
            ("website_url", "northstar.example.com"),
        ],
    )
    def test_search_matches_supported_fields(self, field_name, search_value):
        merchant = create_merchant(
            **{field_name: search_value},
        )

        results = search_payment_provider_merchant_accounts(search_value)

        assert merchant in results

    def test_search_is_case_insensitive(self):
        merchant = create_merchant(name="Northstar Trading")

        results = search_payment_provider_merchant_accounts("NORTHSTAR")

        assert list(results) == [merchant]

    def test_search_strips_search_term(self):
        merchant = create_merchant(name="Northstar Trading")

        results = search_payment_provider_merchant_accounts("  Northstar  ")

        assert list(results) == [merchant]

    def test_empty_search_returns_no_results(self):
        create_merchant()

        assert not search_payment_provider_merchant_accounts("")
        assert not search_payment_provider_merchant_accounts("   ")

    def test_search_can_be_scoped_to_parent_account(self):
        merchant = create_merchant(name="Searchable Merchant")
        other = create_merchant(name="Searchable Merchant Two")

        results = search_payment_provider_merchant_accounts(
            "Searchable",
            payment_provider_account=merchant.payment_provider_account,
        )

        assert merchant in results
        assert other not in results

    def test_search_can_filter_by_provider(self):
        merchant = create_merchant(name="Provider Search Merchant")
        provider = merchant.payment_provider_account.payment_provider

        results = search_payment_provider_merchant_accounts(
            "Provider Search",
            payment_provider=provider,
        )

        assert merchant in results

    def test_search_can_combine_status_type_and_country_filters(self):
        merchant = create_merchant(
            name="Filtered Search Merchant",
            status="pending",
            merchant_type="company",
            registered_country="NG",
        )
        create_merchant(
            name="Filtered Search Other",
            status="under_review",
            merchant_type="company",
            registered_country="NG",
        )

        results = search_payment_provider_merchant_accounts(
            "Filtered Search",
            status="pending",
            merchant_type="company",
            is_active=False,
            registered_country="NG",
        )

        assert list(results) == [merchant]


class TestPaymentProviderMerchantAccountComposableFilters:
    def test_filter_without_queryset_uses_base_queryset(self):
        merchant = create_merchant()

        results = filter_payment_provider_merchant_accounts(
            statuses=["pending"],
        )

        assert list(results) == [merchant]

    def test_filter_accepts_existing_queryset(self):
        merchant = create_merchant()
        other = create_merchant()

        results = filter_payment_provider_merchant_accounts(
            get_payment_provider_merchant_account_queryset().filter(
                pk__in=[merchant.pk, other.pk],
            ),
            payment_provider_account=merchant.payment_provider_account,
        )

        assert list(results) == [merchant]

    def test_filter_by_parent_account_and_parent_id(self):
        merchant = create_merchant()

        results = filter_payment_provider_merchant_accounts(
            payment_provider_account=merchant.payment_provider_account,
            payment_provider_account_id=merchant.payment_provider_account_id,
        )

        assert list(results) == [merchant]

    def test_filter_by_provider_and_provider_id(self):
        merchant = create_merchant()
        provider = merchant.payment_provider_account.payment_provider

        results = filter_payment_provider_merchant_accounts(
            payment_provider=provider,
            payment_provider_id=provider.pk,
        )

        assert merchant in results

    def test_filter_by_multiple_statuses(self):
        pending = create_merchant(status="pending")
        under_review = create_merchant(status="under_review")
        create_merchant(status="rejected")

        results = filter_payment_provider_merchant_accounts(
            statuses=["pending", "under_review"],
        )

        assert set(results) == {pending, under_review}

    def test_empty_statuses_returns_empty_queryset(self):
        create_merchant()

        results = filter_payment_provider_merchant_accounts(statuses=[])

        assert not results

    def test_filter_by_multiple_merchant_types(self):
        individual = create_merchant(merchant_type="individual")
        company = create_merchant(merchant_type="company")
        create_merchant(merchant_type="partnership")

        results = filter_payment_provider_merchant_accounts(
            merchant_types=["individual", "company"],
        )

        assert set(results) == {individual, company}

    def test_empty_merchant_types_returns_empty_queryset(self):
        create_merchant()

        results = filter_payment_provider_merchant_accounts(
            merchant_types=[],
        )

        assert not results

    def test_filter_by_active_flag(self):
        active = create_merchant(status="active", is_active=True)
        create_merchant(status="pending", is_active=False)

        results = filter_payment_provider_merchant_accounts(is_active=True)

        assert list(results) == [active]

    def test_filter_by_country(self):
        nigerian = create_merchant(registered_country="NG")
        create_merchant(registered_country="US")

        results = filter_payment_provider_merchant_accounts(
            registered_country=" ng ",
        )

        assert list(results) == [nigerian]

    def test_filter_by_search_term(self):
        merchant = create_merchant(
            name="Composable Search Merchant",
            contact_email="composable@example.com",
        )
        create_merchant(name="Different Merchant")

        results = filter_payment_provider_merchant_accounts(
            search_term="Composable",
        )

        assert list(results) == [merchant]

    def test_blank_search_term_returns_empty_queryset(self):
        create_merchant()

        results = filter_payment_provider_merchant_accounts(
            search_term="   ",
        )

        assert not results

    def test_filter_by_creation_date_range(self):
        merchant = create_merchant()
        create_merchant()

        results = filter_payment_provider_merchant_accounts(
            created_after=merchant.created_at,
            created_before=merchant.created_at,
        )

        assert merchant in results

    def test_filter_by_verification_date_range(self):
        verified = create_merchant(verified=True)
        create_merchant(status="pending")

        results = filter_payment_provider_merchant_accounts(
            verified_after=verified.verified_at,
            verified_before=verified.verified_at,
        )

        assert list(results) == [verified]

    def test_filter_for_records_with_connection_errors(self):
        errored = create_merchant(connection_error="Connection refused")
        create_merchant(connection_error="")

        results = filter_payment_provider_merchant_accounts(
            with_connection_errors=True,
        )

        assert list(results) == [errored]

    def test_filter_for_records_without_connection_errors(self):
        clean = create_merchant(connection_error="")
        create_merchant(connection_error="Connection refused")

        results = filter_payment_provider_merchant_accounts(
            with_connection_errors=False,
        )

        assert clean in results
        assert all(not item.connection_error for item in results)

    def test_filter_can_combine_multiple_criteria(self):
        merchant = create_merchant(
            status="pending",
            merchant_type="company",
            registered_country="NG",
            name="Combined Filter Merchant",
            connection_error="",
        )
        create_merchant(
            status="under_review",
            merchant_type="company",
            registered_country="NG",
            name="Combined Filter Other",
        )

        results = filter_payment_provider_merchant_accounts(
            statuses=["pending"],
            merchant_types=["company"],
            is_active=False,
            registered_country="NG",
            search_term="Combined Filter",
            with_connection_errors=False,
        )

        assert list(results) == [merchant]


class TestPaymentProviderMerchantAccountCategorizedSelectors:
    def test_get_by_status(self):
        pending = create_merchant(status="pending")
        create_merchant(status="rejected")

        results = get_payment_provider_merchant_accounts_by_status("pending")

        assert list(results) == [pending]

    def test_get_by_status_can_filter_by_parent(self):
        pending = create_merchant(status="pending")
        other = create_merchant(status="pending")

        results = get_payment_provider_merchant_accounts_by_status(
            "pending",
            payment_provider_account=pending.payment_provider_account,
        )

        assert list(results) == [pending]
        assert other not in results

    def test_get_by_type(self):
        company = create_merchant(merchant_type="company")
        create_merchant(merchant_type="individual")

        results = get_payment_provider_merchant_accounts_by_type("company")

        assert list(results) == [company]

    def test_get_by_type_can_filter_by_provider(self):
        merchant = create_merchant(merchant_type="company")
        provider = merchant.payment_provider_account.payment_provider

        results = get_payment_provider_merchant_accounts_by_type(
            "company",
            payment_provider=provider,
        )

        assert merchant in results

    def test_get_by_country(self):
        nigerian = create_merchant(registered_country="NG")
        create_merchant(registered_country="US")

        results = get_payment_provider_merchant_accounts_by_country(" ng ")

        assert list(results) == [nigerian]

    def test_get_by_country_can_filter_by_parent(self):
        merchant = create_merchant(registered_country="NG")
        other = create_merchant(registered_country="NG")

        results = get_payment_provider_merchant_accounts_by_country(
            "NG",
            payment_provider_account=merchant.payment_provider_account,
        )

        assert list(results) == [merchant]
        assert other not in results


class TestPaymentProviderMerchantAccountDateSelectors:
    def test_get_recently_created_orders_descending(self):
        older = create_merchant()
        newer = create_merchant()

        results = list(
            get_recently_created_payment_provider_merchant_accounts(),
        )

        assert results.index(newer) < results.index(older)

    def test_get_recently_created_can_limit_results(self):
        create_merchant()
        create_merchant()
        create_merchant()

        results = get_recently_created_payment_provider_merchant_accounts(
            limit=2,
        )

        assert len(results) == 2

    def test_get_recently_created_zero_limit_returns_empty_queryset(self):
        create_merchant()

        results = get_recently_created_payment_provider_merchant_accounts(
            limit=0,
        )

        assert list(results) == []

    def test_get_recently_created_negative_limit_returns_empty_queryset(self):
        create_merchant()

        results = get_recently_created_payment_provider_merchant_accounts(
            limit=-1,
        )

        assert list(results) == []

    def test_get_recently_verified_orders_by_verification_time(self):
        older = create_merchant(verified=True)
        newer = create_merchant(verified=True)

        older.verified_at = older.verified_at.replace(year=older.verified_at.year - 1)
        older.save(update_fields=["verified_at"])

        results = list(
            get_recently_verified_payment_provider_merchant_accounts(),
        )

        assert results.index(newer) < results.index(older)

    def test_get_recently_verified_can_limit_results(self):
        create_merchant(verified=True)
        create_merchant(verified=True)

        results = get_recently_verified_payment_provider_merchant_accounts(
            limit=1,
        )

        assert len(results) == 1


class TestPaymentProviderMerchantAccountExistenceSelectors:
    def test_exists_by_reference(self):
        merchant = create_merchant(reference="exists-reference")

        assert payment_provider_merchant_account_exists(
            reference=merchant.reference,
        )

    def test_exists_by_external_id(self):
        merchant = create_merchant(
            external_merchant_id="exists-external-id",
        )

        assert payment_provider_merchant_account_exists(
            external_merchant_id=merchant.external_merchant_id,
        )

    def test_exists_can_scope_to_parent_account(self):
        merchant = create_merchant(reference="scoped-reference")
        other = create_merchant(reference="other-reference")

        assert payment_provider_merchant_account_exists(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
        )
        assert not payment_provider_merchant_account_exists(
            payment_provider_account=other.payment_provider_account,
            reference=merchant.reference,
        )

    def test_exists_can_exclude_a_record(self):
        merchant = create_merchant(reference="excluded-reference")

        assert not payment_provider_merchant_account_exists(
            reference=merchant.reference,
            exclude_id=merchant.pk,
        )

    def test_exists_returns_false_for_missing_identity(self):
        assert not payment_provider_merchant_account_exists(
            reference="missing-reference",
        )

    def test_reference_exists(self):
        merchant = create_merchant(reference="unique-reference")

        assert payment_provider_merchant_account_reference_exists(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
        )

    def test_reference_exists_can_exclude_record(self):
        merchant = create_merchant(reference="excluded-unique-reference")

        assert not payment_provider_merchant_account_reference_exists(
            payment_provider_account=merchant.payment_provider_account,
            reference=merchant.reference,
            exclude_id=merchant.pk,
        )

    def test_reference_exists_returns_false_for_another_parent(self):
        merchant = create_merchant(reference="parent-scoped-reference")
        other = create_merchant()

        assert not payment_provider_merchant_account_reference_exists(
            payment_provider_account=other.payment_provider_account,
            reference=merchant.reference,
        )

    def test_external_id_exists(self):
        merchant = create_merchant(
            external_merchant_id="unique-external-merchant-id",
        )

        assert payment_provider_merchant_account_external_id_exists(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id=merchant.external_merchant_id,
        )

    def test_external_id_exists_returns_false_for_blank_id(self):
        merchant = create_merchant()

        assert not payment_provider_merchant_account_external_id_exists(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id="",
        )

    def test_external_id_exists_can_exclude_record(self):
        merchant = create_merchant(
            external_merchant_id="excluded-external-id",
        )

        assert not payment_provider_merchant_account_external_id_exists(
            payment_provider_account=merchant.payment_provider_account,
            external_merchant_id=merchant.external_merchant_id,
            exclude_id=merchant.pk,
        )

    def test_external_id_exists_is_scoped_to_parent(self):
        merchant = create_merchant(
            external_merchant_id="parent-specific-external-id",
        )
        other = create_merchant()

        assert not payment_provider_merchant_account_external_id_exists(
            payment_provider_account=other.payment_provider_account,
            external_merchant_id=merchant.external_merchant_id,
        )


class TestPaymentProviderMerchantAccountCountSelectors:
    def test_count_all_merchant_accounts(self):
        create_merchant()
        create_merchant()

        assert count_payment_provider_merchant_accounts() == 2

    def test_count_can_filter_by_parent_account(self):
        merchant = create_merchant()
        create_merchant()

        assert count_payment_provider_merchant_accounts(
            payment_provider_account=merchant.payment_provider_account,
        ) == 1

    def test_count_can_filter_by_provider(self):
        merchant = create_merchant()
        provider = merchant.payment_provider_account.payment_provider

        assert count_payment_provider_merchant_accounts(
            payment_provider=provider,
        ) >= 1

    def test_count_can_filter_by_status(self):
        create_merchant(status="pending")
        create_merchant(status="pending")
        create_merchant(status="rejected")

        assert count_payment_provider_merchant_accounts(
            status="pending",
        ) == 2

    def test_count_can_filter_by_type(self):
        create_merchant(merchant_type="individual")
        create_merchant(merchant_type="company")

        assert count_payment_provider_merchant_accounts(
            merchant_type="individual",
        ) == 1

    def test_count_can_filter_by_active_flag(self):
        create_merchant(status="pending", is_active=False)
        create_merchant(status="pending", is_active=False)

        assert count_payment_provider_merchant_accounts(
            is_active=False,
        ) == 2

    def test_count_can_filter_by_country(self):
        create_merchant(registered_country="NG")
        create_merchant(registered_country="US")

        assert count_payment_provider_merchant_accounts(
            registered_country=" ng ",
        ) == 1

    def test_count_by_status_groups_results(self):
        create_merchant(status="pending")
        create_merchant(status="pending")
        create_merchant(status="rejected")

        results = {
            item["status"]: item["total"]
            for item in count_payment_provider_merchant_accounts_by_status()
        }

        assert results["pending"] == 2
        assert results["rejected"] == 1

    def test_count_by_status_can_scope_to_parent(self):
        merchant = create_merchant(status="pending")
        create_merchant(status="rejected")

        results = list(
            count_payment_provider_merchant_accounts_by_status(
                payment_provider_account=merchant.payment_provider_account,
            ),
        )

        assert results == [{"status": "pending", "total": 1}]

    def test_count_by_type_groups_results(self):
        create_merchant(merchant_type="company")
        create_merchant(merchant_type="company")
        create_merchant(merchant_type="individual")

        results = {
            item["merchant_type"]: item["total"]
            for item in count_payment_provider_merchant_accounts_by_type()
        }

        assert results["company"] == 2
        assert results["individual"] == 1

    def test_count_by_type_can_scope_to_provider(self):
        merchant = create_merchant(merchant_type="company")
        provider = merchant.payment_provider_account.payment_provider

        results = list(
            count_payment_provider_merchant_accounts_by_type(
                payment_provider=provider,
            ),
        )

        assert results == [{"merchant_type": "company", "total": 1}]

    def test_count_by_parent(self):
        merchant = create_merchant()
        create_merchant(
            payment_provider_account=merchant.payment_provider_account,
        )
        create_merchant()

        assert get_payment_provider_merchant_account_count_by_parent(
            merchant.payment_provider_account,
        ) == 2


class TestPaymentProviderMerchantAccountExportSelector:
    def test_export_queryset_returns_queryset(self):
        queryset = get_payment_provider_merchant_account_queryset_for_export()

        assert queryset.model is PaymentProviderMerchantAccount

    def test_export_queryset_orders_by_name(self):
        zulu = create_merchant(name="Zulu Export Merchant")
        alpha = create_merchant(name="Alpha Export Merchant")

        results = list(
            get_payment_provider_merchant_account_queryset_for_export(),
        )

        assert results.index(alpha) < results.index(zulu)

    def test_export_queryset_filters_by_parent(self):
        merchant = create_merchant()
        other = create_merchant()

        results = get_payment_provider_merchant_account_queryset_for_export(
            payment_provider_account=merchant.payment_provider_account,
        )

        assert list(results) == [merchant]
        assert other not in results

    def test_export_queryset_filters_by_provider(self):
        merchant = create_merchant()
        provider = merchant.payment_provider_account.payment_provider

        results = get_payment_provider_merchant_account_queryset_for_export(
            payment_provider=provider,
        )

        assert merchant in results

    def test_export_queryset_filters_by_statuses(self):
        pending = create_merchant(status="pending")
        create_merchant(status="rejected")

        results = get_payment_provider_merchant_account_queryset_for_export(
            statuses=["pending"],
        )

        assert list(results) == [pending]

    def test_export_queryset_with_empty_statuses_returns_no_results(self):
        create_merchant()

        results = get_payment_provider_merchant_account_queryset_for_export(
            statuses=[],
        )

        assert not results

    def test_export_queryset_filters_by_country(self):
        nigerian = create_merchant(registered_country="NG")
        create_merchant(registered_country="US")

        results = get_payment_provider_merchant_account_queryset_for_export(
            registered_country=" ng ",
        )

        assert list(results) == [nigerian]

    def test_export_queryset_eager_loads_relations(self):
        merchant = create_merchant()

        queryset = get_payment_provider_merchant_account_queryset_for_export()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=merchant.pk)
            result.payment_provider_account
            result.payment_provider_account.payment_provider

        assert len(queries) == 1


class TestPaymentProviderMerchantAccountUpdateSelector:
    def test_update_queryset_targets_correct_model(self):
        queryset = get_payment_provider_merchant_account_queryset_for_update()

        assert queryset.model is PaymentProviderMerchantAccount

    def test_update_queryset_uses_select_for_update(self):
        with transaction.atomic():
            queryset = get_payment_provider_merchant_account_queryset_for_update()

            assert queryset.query.select_for_update is True

    def test_update_queryset_selects_parent_relations(self):
        queryset = get_payment_provider_merchant_account_queryset_for_update()

        assert queryset.query.select_related is not False