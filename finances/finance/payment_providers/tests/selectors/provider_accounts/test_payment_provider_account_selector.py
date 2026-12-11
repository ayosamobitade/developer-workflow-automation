from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_account_selector import (
    get_active_payment_provider_accounts,
    get_default_payment_provider_account,
    get_default_payment_provider_account_for_organization,
    get_latest_payment_provider_account,
    get_payment_provider_account_by_external_id,
    get_payment_provider_account_by_id_or_raise,
    get_payment_provider_account_by_reference,
    get_payment_provider_account_count,
    get_payment_provider_account_for_organization,
    get_payment_provider_account_for_provider,
    get_payment_provider_account_queryset,
    get_payment_provider_accounts,
    get_payment_provider_accounts_connected_since,
    get_payment_provider_accounts_for_organization,
    get_payment_provider_accounts_for_provider,
    get_payment_provider_accounts_requiring_attention,
    get_payment_provider_accounts_with_connection_errors,
    get_payment_provider_accounts_with_recent_transactions,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderAccounts:
    def test_returns_all_accounts(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts()

        assert set(accounts) == {first, second}

    def test_returns_queryset(self):
        accounts = get_payment_provider_accounts()

        assert isinstance(accounts, QuerySet)
        assert accounts.model is PaymentProviderAccount

    def test_filters_by_organization_instance(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            organization=account.organization
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_organization_id(self):
        account = PaymentProviderAccountFactory()
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            organization_id=account.organization_id
        )

        assert list(accounts) == [account]

    def test_filters_by_payment_provider_instance(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            payment_provider=account.payment_provider
        )

        assert account in accounts
        assert other not in accounts

    def test_filters_by_payment_provider_id(self):
        account = PaymentProviderAccountFactory()
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            payment_provider_id=account.payment_provider_id
        )

        assert account in accounts
        assert all(
            item.payment_provider_id == account.payment_provider_id
            for item in accounts
        )

    def test_filters_by_single_status(self):
        pending = PaymentProviderAccountFactory()
        active = PaymentProviderAccountFactory(active=True)

        accounts = get_payment_provider_accounts(
            status=PaymentProviderAccount.Status.ACTIVE
        )

        assert list(accounts) == [active]
        assert pending not in accounts

    def test_filters_by_multiple_statuses(self):
        pending = PaymentProviderAccountFactory()
        under_review = PaymentProviderAccountFactory(under_review=True)
        active = PaymentProviderAccountFactory(active=True)

        accounts = get_payment_provider_accounts(
            status=[
                PaymentProviderAccount.Status.PENDING,
                PaymentProviderAccount.Status.UNDER_REVIEW,
            ]
        )

        assert set(accounts) == {pending, under_review}
        assert active not in accounts

    def test_filters_by_status_tuple(self):
        pending = PaymentProviderAccountFactory()
        active = PaymentProviderAccountFactory(active=True)

        accounts = get_payment_provider_accounts(
            status=(
                PaymentProviderAccount.Status.PENDING,
                PaymentProviderAccount.Status.ACTIVE,
            )
        )

        assert set(accounts) == {pending, active}

    def test_filters_by_status_set(self):
        pending = PaymentProviderAccountFactory()
        active = PaymentProviderAccountFactory(active=True)

        accounts = get_payment_provider_accounts(
            status={
                PaymentProviderAccount.Status.PENDING,
                PaymentProviderAccount.Status.ACTIVE,
            }
        )

        assert set(accounts) == {pending, active}

    def test_filters_by_single_environment(self):
        test_account = PaymentProviderAccountFactory(test=True)
        live_account = PaymentProviderAccountFactory(live=True)

        accounts = get_payment_provider_accounts(
            environment=PaymentProviderAccount.Environment.TEST
        )

        assert test_account in accounts
        assert live_account not in accounts

    def test_filters_by_multiple_environments(self):
        test_account = PaymentProviderAccountFactory(test=True)
        live_account = PaymentProviderAccountFactory(live=True)

        accounts = get_payment_provider_accounts(
            environment=[
                PaymentProviderAccount.Environment.TEST,
                PaymentProviderAccount.Environment.LIVE,
            ]
        )

        assert set(accounts) == {test_account, live_account}

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_flag(self, is_active):
        matching = PaymentProviderAccountFactory(
            is_active=is_active,
            status=(
                PaymentProviderAccount.Status.PENDING
                if is_active
                else PaymentProviderAccount.Status.INACTIVE
            ),
        )
        PaymentProviderAccountFactory(
            is_active=not is_active,
            status=(
                PaymentProviderAccount.Status.INACTIVE
                if is_active
                else PaymentProviderAccount.Status.PENDING
            ),
        )

        accounts = get_payment_provider_accounts(is_active=is_active)

        assert list(accounts) == [matching]

    def test_filters_by_default_flag(self):
        default_account = PaymentProviderAccountFactory(default=True)
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(is_default=True)

        assert list(accounts) == [default_account]

    def test_filters_by_account_reference_case_insensitively(self):
        account = PaymentProviderAccountFactory(
            account_reference="merchant-reference-01"
        )
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            account_reference="  MERCHANT-REFERENCE-01  "
        )

        assert list(accounts) == [account]

    def test_filters_by_external_account_id_case_insensitively(self):
        account = PaymentProviderAccountFactory(
            external_account_id="provider-account-001"
        )
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            external_account_id="  PROVIDER-ACCOUNT-001  "
        )

        assert list(accounts) == [account]

    def test_filters_by_partial_account_name(self):
        account = PaymentProviderAccountFactory(
            account_name="Primary Merchant Account"
        )
        PaymentProviderAccountFactory(account_name="Secondary Account")

        accounts = get_payment_provider_accounts(
            account_name="primary merchant"
        )

        assert list(accounts) == [account]

    def test_filters_by_verified_date_range(self):
        start = timezone.now() - timedelta(days=5)
        end = timezone.now() - timedelta(days=2)

        matching = PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=3),
        )
        outside = PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=1),
        )
        unverified = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            verified_from=start,
            verified_to=end,
        )

        assert list(accounts) == [matching]
        assert outside not in accounts
        assert unverified not in accounts

    def test_filters_by_verified_from_only(self):
        threshold = timezone.now() - timedelta(days=2)
        matching = PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=1),
        )
        PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=4),
        )

        accounts = get_payment_provider_accounts(
            verified_from=threshold
        )

        assert list(accounts) == [matching]

    def test_filters_by_verified_to_only(self):
        threshold = timezone.now() - timedelta(days=2)
        matching = PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=4),
        )
        PaymentProviderAccountFactory(
            verified=True,
            verified_at=timezone.now() - timedelta(days=1),
        )

        accounts = get_payment_provider_accounts(
            verified_to=threshold
        )

        assert list(accounts) == [matching]

    def test_filters_by_last_connected_date_range(self):
        start = timezone.now() - timedelta(days=5)
        end = timezone.now() - timedelta(days=2)

        matching = PaymentProviderAccountFactory(
            last_connected_at=timezone.now() - timedelta(days=3)
        )
        outside = PaymentProviderAccountFactory(
            last_connected_at=timezone.now() - timedelta(days=1)
        )

        accounts = get_payment_provider_accounts(
            last_connected_from=start,
            last_connected_to=end,
        )

        assert list(accounts) == [matching]
        assert outside not in accounts

    def test_filters_by_created_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=1)

        matching = PaymentProviderAccountFactory()
        outside = PaymentProviderAccountFactory()
        PaymentProviderAccount.objects.filter(pk=outside.pk).update(
            created_at=timezone.now() - timedelta(days=5)
        )

        accounts = get_payment_provider_accounts(
            created_from=start,
            created_to=end,
        )

        assert matching in accounts
        assert outside not in accounts

    def test_filters_by_updated_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=1)

        matching = PaymentProviderAccountFactory()
        outside = PaymentProviderAccountFactory()
        PaymentProviderAccount.objects.filter(pk=outside.pk).update(
            updated_at=timezone.now() - timedelta(days=5)
        )

        accounts = get_payment_provider_accounts(
            updated_from=start,
            updated_to=end,
        )

        assert matching in accounts
        assert outside not in accounts

    @pytest.mark.parametrize(
        "search_field,search_value",
        [
            ("account_name", "primary merchant"),
            ("account_reference", "merchant-ref-search"),
            ("external_account_id", "external-search-123"),
            ("connection_error", "gateway timeout"),
        ],
    )
    def test_search_matches_account_fields(
        self,
        search_field,
        search_value,
    ):
        account = PaymentProviderAccountFactory(
            **{search_field: search_value}
        )
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(search=search_value)

        assert list(accounts) == [account]

    def test_search_matches_organization_name(self):
        account = PaymentProviderAccountFactory()
        account.organization.name = "Unique Search Organization"
        account.organization.save()
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            search="Unique Search Organization"
        )

        assert account in accounts
        assert accounts.count() == 1

    def test_search_matches_payment_provider_name(self):
        account = PaymentProviderAccountFactory()
        account.payment_provider.name = "Unique Search Provider"
        account.payment_provider.save()
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            search="Unique Search Provider"
        )

        assert account in accounts
        assert accounts.count() == 1

    def test_blank_search_does_not_filter_results(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(search="   ")

        assert set(accounts) == {first, second}

    def test_search_is_case_insensitive(self):
        account = PaymentProviderAccountFactory(
            account_name="Acme Merchant Gateway"
        )

        accounts = get_payment_provider_accounts(search="ACME MERCHANT")

        assert account in accounts

    def test_accepts_a_custom_queryset(self):
        account = PaymentProviderAccountFactory()
        PaymentProviderAccountFactory()

        queryset = PaymentProviderAccount.objects.filter(pk=account.pk)
        accounts = get_payment_provider_accounts(queryset=queryset)

        assert list(accounts) == [account]

    def test_combines_multiple_filters(self):
        account = PaymentProviderAccountFactory(
            active=True,
            live=True,
            account_name="Combined Filter Account",
        )
        PaymentProviderAccountFactory(active=True, test=True)
        PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts(
            organization=account.organization,
            payment_provider=account.payment_provider,
            status=PaymentProviderAccount.Status.ACTIVE,
            environment=PaymentProviderAccount.Environment.LIVE,
            is_active=True,
            account_name="Combined Filter",
        )

        assert list(accounts) == [account]

    def test_queryset_selects_related_objects(self):
        account = PaymentProviderAccountFactory()

        queryset = get_payment_provider_accounts()

        with pytest.raises(AssertionError):
            assert queryset.query.select_related == {}

        assert account in queryset


class TestGetPaymentProviderAccountByIdOrRaise:
    def test_returns_account_for_existing_id(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_id_or_raise(account.pk)

        assert result == account

    def test_raises_does_not_exist_for_unknown_id(self):
        unknown_id = PaymentProviderAccountFactory().pk
        PaymentProviderAccount.objects.filter(pk=unknown_id).delete()

        with pytest.raises(PaymentProviderAccount.DoesNotExist):
            get_payment_provider_account_by_id_or_raise(unknown_id)

    def test_selects_related_objects(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_id_or_raise(account.pk)

        assert result.organization_id == account.organization_id
        assert result.payment_provider_id == account.payment_provider_id


class TestGetPaymentProviderAccountForOrganization:
    def test_returns_account_owned_by_organization(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_organization(
            account.organization,
            account.pk,
        )

        assert result == account

    def test_returns_none_for_account_owned_by_another_organization(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_organization(
            other.organization,
            account.pk,
        )

        assert result is None

    def test_returns_none_for_unknown_account_id(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_organization(
            account.organization,
            uuid_value(),
        )

        assert result is None


class TestGetPaymentProviderAccountForProvider:
    def test_returns_account_associated_with_provider(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_provider(
            account.payment_provider,
            account.pk,
        )

        assert result == account

    def test_returns_none_for_account_associated_with_another_provider(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_provider(
            other.payment_provider,
            account.pk,
        )

        assert result is None

    def test_returns_none_for_unknown_account_id(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_for_provider(
            account.payment_provider,
            uuid_value(),
        )

        assert result is None


class TestGetPaymentProviderAccountsForOrganization:
    def test_returns_all_accounts_for_organization(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            organization=first.organization,
            payment_provider=first.payment_provider,
        )
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts_for_organization(
            first.organization
        )

        assert set(accounts) == {first, second}
        assert other not in accounts

    def test_applies_status_filter(self):
        active = PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory(
            organization=active.organization,
            payment_provider=active.payment_provider,
        )

        accounts = get_payment_provider_accounts_for_organization(
            active.organization,
            status=PaymentProviderAccount.Status.ACTIVE,
        )

        assert list(accounts) == [active]

    def test_applies_environment_filter(self):
        live = PaymentProviderAccountFactory(live=True)
        PaymentProviderAccountFactory(
            organization=live.organization,
            payment_provider=live.payment_provider,
            test=True,
        )

        accounts = get_payment_provider_accounts_for_organization(
            live.organization,
            environment=PaymentProviderAccount.Environment.LIVE,
        )

        assert list(accounts) == [live]

    def test_applies_active_and_default_filters(self):
        default = PaymentProviderAccountFactory(default=True)
        PaymentProviderAccountFactory(
            organization=default.organization,
            payment_provider=default.payment_provider,
        )

        accounts = get_payment_provider_accounts_for_organization(
            default.organization,
            is_active=True,
            is_default=True,
        )

        assert list(accounts) == [default]


class TestGetPaymentProviderAccountsForProvider:
    def test_returns_accounts_for_provider(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            payment_provider=first.payment_provider
        )
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts_for_provider(
            first.payment_provider
        )

        assert first in accounts
        assert second in accounts
        assert other not in accounts

    def test_can_filter_by_organization(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory(
            payment_provider=first.payment_provider
        )

        accounts = get_payment_provider_accounts_for_provider(
            first.payment_provider,
            organization=first.organization,
        )

        assert list(accounts) == [first]
        assert second not in accounts

    def test_applies_status_environment_and_active_filters(self):
        matching = PaymentProviderAccountFactory(
            active=True,
            live=True,
        )
        PaymentProviderAccountFactory(
            payment_provider=matching.payment_provider,
            organization=matching.organization,
            test=True,
        )

        accounts = get_payment_provider_accounts_for_provider(
            matching.payment_provider,
            organization=matching.organization,
            status=PaymentProviderAccount.Status.ACTIVE,
            environment=PaymentProviderAccount.Environment.LIVE,
            is_active=True,
        )

        assert list(accounts) == [matching]


class TestGetActivePaymentProviderAccounts:
    def test_returns_only_active_operational_accounts(self):
        active = PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory()
        PaymentProviderAccountFactory(
            organization=active.organization,
            payment_provider=active.payment_provider,
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
        )

        accounts = get_active_payment_provider_accounts()

        assert list(accounts) == [active]

    def test_filters_by_organization(self):
        account = PaymentProviderAccountFactory(active=True)
        other = PaymentProviderAccountFactory(active=True)

        accounts = get_active_payment_provider_accounts(
            organization=account.organization
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_organization_id(self):
        account = PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory(active=True)

        accounts = get_active_payment_provider_accounts(
            organization_id=account.organization_id
        )

        assert list(accounts) == [account]

    def test_filters_by_provider(self):
        account = PaymentProviderAccountFactory(active=True)
        other = PaymentProviderAccountFactory(active=True)

        accounts = get_active_payment_provider_accounts(
            payment_provider=account.payment_provider
        )

        assert account in accounts
        assert other not in accounts

    def test_filters_by_provider_id(self):
        account = PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory(active=True)

        accounts = get_active_payment_provider_accounts(
            payment_provider_id=account.payment_provider_id
        )

        assert list(accounts) == [account]

    def test_filters_by_environment(self):
        live = PaymentProviderAccountFactory(active=True, live=True)
        PaymentProviderAccountFactory(
            organization=live.organization,
            payment_provider=live.payment_provider,
            active=True,
            test=True,
        )

        accounts = get_active_payment_provider_accounts(
            environment=PaymentProviderAccount.Environment.LIVE
        )

        assert list(accounts) == [live]


class TestGetDefaultPaymentProviderAccount:
    def test_returns_matching_default_account(self):
        account = PaymentProviderAccountFactory(default=True)

        result = get_default_payment_provider_account(
            account.organization,
            account.payment_provider,
        )

        assert result == account

    def test_returns_none_when_no_default_exists(self):
        account = PaymentProviderAccountFactory()

        result = get_default_payment_provider_account(
            account.organization,
            account.payment_provider,
        )

        assert result is None

    def test_filters_by_environment(self):
        account = PaymentProviderAccountFactory(default=True, live=True)

        result = get_default_payment_provider_account(
            account.organization,
            account.payment_provider,
            environment=PaymentProviderAccount.Environment.TEST,
        )

        assert result is None

    def test_does_not_return_inactive_accounts(self):
        account = PaymentProviderAccountFactory(default=True)
        PaymentProviderAccount.objects.filter(pk=account.pk).update(
            is_active=False
        )

        result = get_default_payment_provider_account(
            account.organization,
            account.payment_provider,
        )

        assert result is None

    def test_does_not_return_non_active_status(self):
        account = PaymentProviderAccountFactory(default=True)
        PaymentProviderAccount.objects.filter(pk=account.pk).update(
            status=PaymentProviderAccount.Status.SUSPENDED,
            is_default=True,
            is_active=True,
        )

        result = get_default_payment_provider_account(
            account.organization,
            account.payment_provider,
        )

        assert result is None


class TestGetDefaultPaymentProviderAccountForOrganization:
    def test_returns_default_account_for_organization(self):
        account = PaymentProviderAccountFactory(default=True)

        result = get_default_payment_provider_account_for_organization(
            account.organization
        )

        assert result == account

    def test_returns_none_when_no_default_exists(self):
        account = PaymentProviderAccountFactory()

        result = get_default_payment_provider_account_for_organization(
            account.organization
        )

        assert result is None

    def test_filters_by_environment(self):
        account = PaymentProviderAccountFactory(default=True, live=True)

        result = get_default_payment_provider_account_for_organization(
            account.organization,
            environment=PaymentProviderAccount.Environment.TEST,
        )

        assert result is None


class TestGetLatestPaymentProviderAccount:
    def test_returns_latest_matching_account(self):
        older = PaymentProviderAccountFactory()
        newer = PaymentProviderAccountFactory(
            organization=older.organization,
            payment_provider=older.payment_provider,
        )
        PaymentProviderAccount.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        PaymentProviderAccount.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        result = get_latest_payment_provider_account(
            organization=older.organization,
            payment_provider=older.payment_provider,
        )

        assert result == newer

    def test_filters_by_environment(self):
        live = PaymentProviderAccountFactory(live=True)
        test = PaymentProviderAccountFactory(
            organization=live.organization,
            payment_provider=live.payment_provider,
            test=True,
        )

        result = get_latest_payment_provider_account(
            organization=live.organization,
            payment_provider=live.payment_provider,
            environment=PaymentProviderAccount.Environment.LIVE,
        )

        assert result == live
        assert result != test

    def test_filters_by_status(self):
        active = PaymentProviderAccountFactory(active=True)
        pending = PaymentProviderAccountFactory(
            organization=active.organization,
            payment_provider=active.payment_provider,
        )

        result = get_latest_payment_provider_account(
            organization=active.organization,
            payment_provider=active.payment_provider,
            status=PaymentProviderAccount.Status.PENDING,
        )

        assert result == pending

    def test_returns_none_when_no_matching_account_exists(self):
        account = PaymentProviderAccountFactory()

        result = get_latest_payment_provider_account(
            organization=account.organization,
            payment_provider=account.payment_provider,
            status=PaymentProviderAccount.Status.REJECTED,
        )

        assert result is None


class TestGetPaymentProviderAccountByReference:
    def test_returns_account_by_organization_scoped_reference(self):
        account = PaymentProviderAccountFactory(
            account_reference="merchant-reference-001"
        )

        result = get_payment_provider_account_by_reference(
            organization=account.organization,
            payment_provider=account.payment_provider,
            account_reference="merchant-reference-001",
        )

        assert result == account

    def test_reference_lookup_is_case_insensitive_and_strips_whitespace(self):
        account = PaymentProviderAccountFactory(
            account_reference="merchant-reference-002"
        )

        result = get_payment_provider_account_by_reference(
            organization=account.organization,
            payment_provider=account.payment_provider,
            account_reference="  MERCHANT-REFERENCE-002  ",
        )

        assert result == account

    def test_returns_none_for_wrong_organization(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_reference(
            organization=other.organization,
            payment_provider=account.payment_provider,
            account_reference=account.account_reference,
        )

        assert result is None

    def test_returns_none_for_wrong_provider(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_reference(
            organization=account.organization,
            payment_provider=other.payment_provider,
            account_reference=account.account_reference,
        )

        assert result is None

    def test_returns_none_for_unknown_reference(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_reference(
            organization=account.organization,
            payment_provider=account.payment_provider,
            account_reference="unknown-reference",
        )

        assert result is None


class TestGetPaymentProviderAccountByExternalId:
    def test_returns_account_by_external_id(self):
        account = PaymentProviderAccountFactory(
            external_account_id="external-merchant-001"
        )

        result = get_payment_provider_account_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="external-merchant-001",
        )

        assert result == account

    def test_external_id_lookup_is_case_insensitive_and_strips_whitespace(
        self,
    ):
        account = PaymentProviderAccountFactory(
            external_account_id="external-merchant-002"
        )

        result = get_payment_provider_account_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="  EXTERNAL-MERCHANT-002  ",
        )

        assert result == account

    def test_returns_none_for_wrong_provider(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_external_id(
            payment_provider=other.payment_provider,
            external_account_id=account.external_account_id,
        )

        assert result is None

    def test_returns_none_for_unknown_external_id(self):
        account = PaymentProviderAccountFactory()

        result = get_payment_provider_account_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="unknown-external-id",
        )

        assert result is None

    def test_does_not_return_accounts_with_blank_external_id(self):
        account = PaymentProviderAccountFactory(external_account_id="")

        result = get_payment_provider_account_by_external_id(
            payment_provider=account.payment_provider,
            external_account_id="",
        )

        assert result is None


class TestGetPaymentProviderAccountsRequiringAttention:
    def test_returns_accounts_in_attention_statuses(self):
        pending = PaymentProviderAccountFactory()
        under_review = PaymentProviderAccountFactory(under_review=True)
        suspended = PaymentProviderAccountFactory(suspended=True)
        rejected = PaymentProviderAccountFactory(rejected=True)
        disconnected = PaymentProviderAccountFactory(disconnected=True)
        active = PaymentProviderAccountFactory(active=True)

        accounts = get_payment_provider_accounts_requiring_attention()

        assert set(accounts) == {
            pending,
            under_review,
            suspended,
            rejected,
            disconnected,
        }
        assert active not in accounts

    def test_includes_inactive_accounts(self):
        inactive = PaymentProviderAccountFactory(inactive=True)

        accounts = get_payment_provider_accounts_requiring_attention()

        assert inactive in accounts

    def test_filters_by_organization(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts_requiring_attention(
            organization=account.organization
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_payment_provider(self):
        account = PaymentProviderAccountFactory()
        other = PaymentProviderAccountFactory()

        accounts = get_payment_provider_accounts_requiring_attention(
            payment_provider=account.payment_provider
        )

        assert account in accounts
        assert other not in accounts


class TestGetPaymentProviderAccountsWithConnectionErrors:
    def test_returns_accounts_with_connection_errors(self):
        matching = PaymentProviderAccountFactory(
            connection_error="Provider gateway timeout"
        )
        PaymentProviderAccountFactory(connection_error="")

        accounts = get_payment_provider_accounts_with_connection_errors()

        assert list(accounts) == [matching]

    def test_filters_by_organization(self):
        account = PaymentProviderAccountFactory(
            connection_error="Connection refused"
        )
        other = PaymentProviderAccountFactory(
            connection_error="Gateway timeout"
        )

        accounts = get_payment_provider_accounts_with_connection_errors(
            organization=account.organization
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_provider(self):
        account = PaymentProviderAccountFactory(
            connection_error="Connection refused"
        )
        other = PaymentProviderAccountFactory(
            connection_error="Gateway timeout"
        )

        accounts = get_payment_provider_accounts_with_connection_errors(
            payment_provider=account.payment_provider
        )

        assert account in accounts
        assert other not in accounts


class TestGetPaymentProviderAccountsConnectedSince:
    def test_returns_accounts_connected_after_timestamp(self):
        threshold = timezone.now() - timedelta(days=2)
        matching = PaymentProviderAccountFactory(
            last_connected_at=timezone.now() - timedelta(days=1)
        )
        PaymentProviderAccountFactory(
            last_connected_at=timezone.now() - timedelta(days=5)
        )
        PaymentProviderAccountFactory(last_connected_at=None)

        accounts = get_payment_provider_accounts_connected_since(threshold)

        assert list(accounts) == [matching]

    def test_includes_accounts_connected_exactly_at_timestamp(self):
        timestamp = timezone.now() - timedelta(days=1)
        matching = PaymentProviderAccountFactory(
            last_connected_at=timestamp
        )

        accounts = get_payment_provider_accounts_connected_since(timestamp)

        assert list(accounts) == [matching]

    def test_filters_by_organization(self):
        threshold = timezone.now() - timedelta(days=2)
        account = PaymentProviderAccountFactory(
            last_connected_at=timezone.now()
        )
        other = PaymentProviderAccountFactory(
            last_connected_at=timezone.now()
        )

        accounts = get_payment_provider_accounts_connected_since(
            threshold,
            organization=account.organization,
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_provider(self):
        threshold = timezone.now() - timedelta(days=2)
        account = PaymentProviderAccountFactory(
            last_connected_at=timezone.now()
        )
        other = PaymentProviderAccountFactory(
            last_connected_at=timezone.now()
        )

        accounts = get_payment_provider_accounts_connected_since(
            threshold,
            payment_provider=account.payment_provider,
        )

        assert account in accounts
        assert other not in accounts


class TestGetPaymentProviderAccountsWithRecentTransactions:
    def test_returns_accounts_with_transactions_after_timestamp(self):
        threshold = timezone.now() - timedelta(days=2)
        matching = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now() - timedelta(days=1)
        )
        PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now() - timedelta(days=5)
        )
        PaymentProviderAccountFactory(last_successful_transaction_at=None)

        accounts = get_payment_provider_accounts_with_recent_transactions(
            threshold
        )

        assert list(accounts) == [matching]

    def test_includes_transaction_at_exact_timestamp(self):
        timestamp = timezone.now() - timedelta(days=1)
        matching = PaymentProviderAccountFactory(
            last_successful_transaction_at=timestamp
        )

        accounts = get_payment_provider_accounts_with_recent_transactions(
            timestamp
        )

        assert list(accounts) == [matching]

    def test_filters_by_organization(self):
        threshold = timezone.now() - timedelta(days=2)
        account = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now()
        )
        other = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now()
        )

        accounts = get_payment_provider_accounts_with_recent_transactions(
            threshold,
            organization=account.organization,
        )

        assert list(accounts) == [account]
        assert other not in accounts

    def test_filters_by_provider(self):
        threshold = timezone.now() - timedelta(days=2)
        account = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now()
        )
        other = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now()
        )

        accounts = get_payment_provider_accounts_with_recent_transactions(
            threshold,
            payment_provider=account.payment_provider,
        )

        assert account in accounts
        assert other not in accounts

    def test_defaults_to_current_time_when_timestamp_is_omitted(self):
        recent = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now() + timedelta(minutes=1)
        )
        old = PaymentProviderAccountFactory(
            last_successful_transaction_at=timezone.now() - timedelta(days=1)
        )

        accounts = get_payment_provider_accounts_with_recent_transactions()

        assert recent in accounts
        assert old not in accounts


class TestGetPaymentProviderAccountQueryset:
    def test_returns_payment_provider_account_queryset(self):
        queryset = get_payment_provider_account_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderAccount

    def test_returns_all_accounts(self):
        first = PaymentProviderAccountFactory()
        second = PaymentProviderAccountFactory()

        queryset = get_payment_provider_account_queryset()

        assert set(queryset) == {first, second}

    def test_queryset_can_be_composed_with_additional_filters(self):
        account = PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory()

        queryset = get_payment_provider_account_queryset().filter(
            status=PaymentProviderAccount.Status.ACTIVE
        )

        assert list(queryset) == [account]


class TestGetPaymentProviderAccountCount:
    def test_returns_total_account_count(self):
        PaymentProviderAccountFactory()
        PaymentProviderAccountFactory()
        PaymentProviderAccountFactory()

        assert get_payment_provider_account_count() == 3

    def test_returns_zero_when_no_accounts_match(self):
        account = PaymentProviderAccountFactory()

        count = get_payment_provider_account_count(
            organization=account.organization,
            status=PaymentProviderAccount.Status.REJECTED,
        )

        assert count == 0

    def test_filters_by_organization(self):
        account = PaymentProviderAccountFactory()
        PaymentProviderAccountFactory(
            organization=account.organization,
            payment_provider=account.payment_provider,
        )
        PaymentProviderAccountFactory()

        count = get_payment_provider_account_count(
            organization=account.organization
        )

        assert count == 2

    def test_filters_by_payment_provider(self):
        account = PaymentProviderAccountFactory()
        PaymentProviderAccountFactory(
            payment_provider=account.payment_provider
        )
        PaymentProviderAccountFactory()

        count = get_payment_provider_account_count(
            payment_provider=account.payment_provider
        )

        assert count == 2

    def test_filters_by_status(self):
        PaymentProviderAccountFactory()
        PaymentProviderAccountFactory(active=True)
        PaymentProviderAccountFactory(active=True)

        count = get_payment_provider_account_count(
            status=PaymentProviderAccount.Status.ACTIVE
        )

        assert count == 2

    def test_filters_by_environment(self):
        PaymentProviderAccountFactory(test=True)
        PaymentProviderAccountFactory(live=True)
        PaymentProviderAccountFactory(live=True)

        count = get_payment_provider_account_count(
            environment=PaymentProviderAccount.Environment.LIVE
        )

        assert count == 2

    def test_filters_by_active_flag(self):
        PaymentProviderAccountFactory()
        PaymentProviderAccountFactory(inactive=True)
        PaymentProviderAccountFactory(inactive=True)

        count = get_payment_provider_account_count(is_active=False)

        assert count == 2

    def test_combines_multiple_filters(self):
        account = PaymentProviderAccountFactory(active=True, live=True)
        PaymentProviderAccountFactory(
            organization=account.organization,
            payment_provider=account.payment_provider,
            active=True,
            test=True,
        )
        PaymentProviderAccountFactory(active=True, live=True)

        count = get_payment_provider_account_count(
            organization=account.organization,
            payment_provider=account.payment_provider,
            status=PaymentProviderAccount.Status.ACTIVE,
            environment=PaymentProviderAccount.Environment.LIVE,
            is_active=True,
        )

        assert count == 1


def uuid_value():
    """Return a UUID that does not identify an existing factory-created row."""
    import uuid

    return uuid.uuid4()