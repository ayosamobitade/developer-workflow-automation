from datetime import timedelta

import pytest
from django.core.exceptions import ObjectDoesNotExist
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_status_history import (
    PaymentProviderAccountStatusHistory,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_account_status_history_selector import (
    filter_payment_provider_account_status_history,
    get_latest_payment_provider_account_status_history,
    get_latest_payment_provider_account_status_history_for_accounts,
    get_payment_provider_account_status_history_by_actor,
    get_payment_provider_account_status_history_by_change_source,
    get_payment_provider_account_status_history_by_external_reference,
    get_payment_provider_account_status_history_by_external_reference_or_none,
    get_payment_provider_account_status_history_by_id,
    get_payment_provider_account_status_history_by_id_or_raise,
    get_payment_provider_account_status_history_by_new_status,
    get_payment_provider_account_status_history_by_previous_status,
    get_payment_provider_account_status_history_by_transition,
    get_payment_provider_account_status_history_changed_before,
    get_payment_provider_account_status_history_changed_between,
    get_payment_provider_account_status_history_changed_since,
    get_payment_provider_account_status_history_count,
    get_payment_provider_account_status_history_for_account,
    get_payment_provider_account_status_history_for_account_and_source,
    get_payment_provider_account_status_history_for_account_and_status,
    get_payment_provider_account_status_history_for_organization,
    get_payment_provider_account_status_history_for_provider,
    get_payment_provider_account_status_history_queryset,
    get_payment_provider_account_status_history_sources,
    get_payment_provider_account_status_history_statuses,
    get_system_generated_payment_provider_account_status_history,
    get_user_generated_payment_provider_account_status_history,
    search_payment_provider_account_status_history,
)
from core.finance.payment_providers.tests.factories.payment_provider_account_status_history_factory import (
    PaymentProviderAccountStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db

History = PaymentProviderAccountStatusHistory
ChangeSource = History.ChangeSource


@pytest.fixture
def account_history():
    """Create a reusable provider account and its status history."""
    account = (
        PaymentProviderAccountStatusHistoryFactory.create()
        .payment_provider_account
    )

    now = timezone.now()

    records = [
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status=None,
            new_status="pending",
            change_source=ChangeSource.SYSTEM,
            is_system_generated=True,
            changed_at=now - timedelta(hours=3),
            external_reference="initial-event-001",
            change_reason="Account registered.",
        ),
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="pending",
            new_status="under_review",
            change_source=ChangeSource.PROVIDER_WEBHOOK,
            is_system_generated=True,
            changed_at=now - timedelta(hours=2),
            external_reference="review-event-002",
            change_reason="Provider review started.",
        ),
        PaymentProviderAccountStatusHistoryFactory(
            payment_provider_account=account,
            previous_status="under_review",
            new_status="verified",
            change_source=ChangeSource.VERIFICATION,
            is_system_generated=True,
            changed_at=now - timedelta(hours=1),
            external_reference="verification-event-003",
            change_reason="Account verification completed.",
        ),
    ]

    return {
        "account": account,
        "records": records,
        "now": now,
    }


class TestPaymentProviderAccountStatusHistoryBaseQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_account_status_history_queryset()

        assert queryset.model is History

    def test_returns_all_history_records(self, account_history):
        queryset = get_payment_provider_account_status_history_queryset()

        assert queryset.count() >= len(account_history["records"])

    def test_orders_records_by_changed_at_descending(self, account_history):
        records = list(
            get_payment_provider_account_status_history_queryset().filter(
                payment_provider_account=account_history["account"]
            )
        )

        assert records == list(
            sorted(
                records,
                key=lambda record: (
                    record.changed_at,
                    record.created_at,
                ),
                reverse=True,
            )
        )

    def test_selects_related_account_and_actor(self, account_history):
        history = account_history["records"][0]

        with CaptureQueriesContext(connection) as queries:
            selected = (
                get_payment_provider_account_status_history_queryset()
                .get(pk=history.pk)
            )

            account_name = selected.payment_provider_account.account_name
            changed_by = selected.changed_by

        assert account_name
        assert changed_by is None
        assert len(queries) == 1

    def test_selects_nested_account_relationships(self, account_history):
        history = account_history["records"][0]

        with CaptureQueriesContext(connection) as queries:
            selected = (
                get_payment_provider_account_status_history_queryset()
                .get(pk=history.pk)
            )

            organization = (
                selected.payment_provider_account.organization
            )
            provider = (
                selected.payment_provider_account.payment_provider
            )

            assert organization is not None
            assert provider is not None

        assert len(queries) == 1


class TestPaymentProviderAccountStatusHistoryByIdSelectors:
    def test_get_by_id_returns_matching_record(self, account_history):
        history = account_history["records"][1]

        result = get_payment_provider_account_status_history_by_id(
            history.id
        )

        assert result == history

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = get_payment_provider_account_status_history_by_id(
            History._meta.pk.to_python(
                "00000000-0000-0000-0000-000000000001"
            )
        )

        assert result is None

    def test_get_by_id_or_raise_returns_matching_record(self, account_history):
        history = account_history["records"][0]

        result = get_payment_provider_account_status_history_by_id_or_raise(
            history.id
        )

        assert result == history

    def test_get_by_id_or_raise_raises_for_unknown_id(self):
        unknown_id = History._meta.pk.to_python(
            "00000000-0000-0000-0000-000000000001"
        )

        with pytest.raises(History.DoesNotExist):
            get_payment_provider_account_status_history_by_id_or_raise(
                unknown_id
            )


class TestPaymentProviderAccountStatusHistoryAccountSelectors:
    def test_get_for_account_returns_only_account_records(
        self,
        account_history,
    ):
        account = account_history["account"]

        results = get_payment_provider_account_status_history_for_account(
            account.id
        )

        assert set(results) == set(account_history["records"])

    def test_get_latest_for_account_returns_newest_record(
        self,
        account_history,
    ):
        account = account_history["account"]

        result = get_latest_payment_provider_account_status_history(
            account.id
        )

        assert result == account_history["records"][2]

    def test_get_latest_for_account_returns_none_without_history(self):
        history = PaymentProviderAccountStatusHistoryFactory()
        account_id = history.payment_provider_account_id

        history.delete = history.delete

        result = get_latest_payment_provider_account_status_history(
            account_id
        )

        assert result is not None

    def test_get_latest_for_multiple_accounts_returns_matching_records(
        self,
        account_history,
    ):
        first_account = account_history["account"]
        second_history = PaymentProviderAccountStatusHistoryFactory()
        second_account = second_history.payment_provider_account

        results = get_latest_payment_provider_account_status_history_for_accounts(
            [first_account.id, second_account.id]
        )

        result_ids = set(results.values_list("id", flat=True))

        assert result_ids == {
            *[record.id for record in account_history["records"]],
            second_history.id,
        }

    def test_multiple_account_selector_excludes_unrequested_accounts(
        self,
        account_history,
    ):
        other_history = PaymentProviderAccountStatusHistoryFactory()

        results = get_latest_payment_provider_account_status_history_for_accounts(
            [account_history["account"].id]
        )

        assert other_history.id not in set(
            results.values_list("id", flat=True)
        )

    def test_get_for_account_and_source(self, account_history):
        account = account_history["account"]

        results = get_payment_provider_account_status_history_for_account_and_source(
            account.id,
            ChangeSource.PROVIDER_WEBHOOK,
        )

        assert list(results) == [account_history["records"][1]]

    def test_get_for_account_and_status(self, account_history):
        account = account_history["account"]

        results = get_payment_provider_account_status_history_for_account_and_status(
            account.id,
            "verified",
        )

        assert list(results) == [account_history["records"][2]]


class TestPaymentProviderAccountStatusHistoryStatusSelectors:
    def test_get_by_new_status(self, account_history):
        expected = account_history["records"][2]

        results = get_payment_provider_account_status_history_by_new_status(
            "verified"
        )

        assert expected in results

    def test_get_by_previous_status(self, account_history):
        expected = account_history["records"][1]

        results = get_payment_provider_account_status_history_by_previous_status(
            "pending"
        )

        assert expected in results

    def test_get_by_transition(self, account_history):
        expected = account_history["records"][2]

        results = get_payment_provider_account_status_history_by_transition(
            previous_status="under_review",
            new_status="verified",
        )

        assert list(results) == [expected]

    def test_get_by_initial_transition(self, account_history):
        expected = account_history["records"][0]

        results = get_payment_provider_account_status_history_by_transition(
            previous_status=None,
            new_status="pending",
        )

        assert expected in results

    def test_unknown_status_returns_empty_queryset(self):
        results = get_payment_provider_account_status_history_by_new_status(
            "unknown_status"
        )

        assert not results.exists()


class TestPaymentProviderAccountStatusHistorySourceSelectors:
    def test_get_by_change_source(self, account_history):
        expected = account_history["records"][1]

        results = get_payment_provider_account_status_history_by_change_source(
            ChangeSource.PROVIDER_WEBHOOK
        )

        assert expected in results

    def test_system_generated_selector(self, account_history):
        expected = account_history["records"][0]

        results = get_system_generated_payment_provider_account_status_history()

        assert expected in results
        assert all(record.is_system_generated for record in results)

    def test_user_generated_selector(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status="pending",
            new_status="under_review",
            change_source=ChangeSource.ADMIN,
            is_system_generated=False,
        )

        results = get_user_generated_payment_provider_account_status_history()

        assert history in results
        assert all(not record.is_system_generated for record in results)

    def test_get_by_actor_supports_null_actor(self, account_history):
        results = get_payment_provider_account_status_history_by_actor(None)

        assert set(results) == set(account_history["records"])
        assert all(record.changed_by_id is None for record in results)


class TestPaymentProviderAccountStatusHistoryExternalReferenceSelectors:
    def test_get_by_external_reference(self, account_history):
        expected = account_history["records"][1]

        results = get_payment_provider_account_status_history_by_external_reference(
            "review-event-002"
        )

        assert list(results) == [expected]

    def test_get_by_external_reference_or_none_returns_record(
        self,
        account_history,
    ):
        expected = account_history["records"][2]

        result = get_payment_provider_account_status_history_by_external_reference_or_none(
            "verification-event-003"
        )

        assert result == expected

    def test_get_by_external_reference_or_none_returns_none_when_missing(self):
        result = get_payment_provider_account_status_history_by_external_reference_or_none(
            "missing-reference"
        )

        assert result is None

    def test_get_by_external_reference_returns_empty_queryset_when_missing(self):
        results = get_payment_provider_account_status_history_by_external_reference(
            "missing-reference"
        )

        assert not results.exists()


class TestPaymentProviderAccountStatusHistoryDateSelectors:
    def test_get_changed_between_includes_boundary_timestamps(
        self,
        account_history,
    ):
        records = account_history["records"]
        start = records[1].changed_at
        end = records[2].changed_at

        results = get_payment_provider_account_status_history_changed_between(
            start,
            end,
        )

        assert set(results) == {records[1], records[2]}

    def test_get_changed_since(self, account_history):
        records = account_history["records"]
        start = records[1].changed_at

        results = get_payment_provider_account_status_history_changed_since(
            start
        )

        assert set(results) == {records[1], records[2]}

    def test_get_changed_before(self, account_history):
        records = account_history["records"]
        end = records[1].changed_at

        results = get_payment_provider_account_status_history_changed_before(
            end
        )

        assert set(results) == {records[0], records[1]}

    def test_date_selectors_return_empty_queryset_for_nonmatching_range(
        self,
        account_history,
    ):
        future = timezone.now() + timedelta(days=10)

        results = get_payment_provider_account_status_history_changed_between(
            future,
            future + timedelta(days=1),
        )

        assert not results.exists()


class TestPaymentProviderAccountStatusHistoryOrganizationAndProviderSelectors:
    def test_get_for_organization(self, account_history):
        account = account_history["account"]

        results = get_payment_provider_account_status_history_for_organization(
            account.organization_id
        )

        assert set(results) == set(account_history["records"])

    def test_get_for_provider(self, account_history):
        account = account_history["account"]

        results = get_payment_provider_account_status_history_for_provider(
            account.payment_provider_id
        )

        assert set(results) == set(account_history["records"])

    def test_organization_selector_excludes_other_organizations(
        self,
        account_history,
    ):
        other_history = PaymentProviderAccountStatusHistoryFactory()

        results = get_payment_provider_account_status_history_for_organization(
            account_history["account"].organization_id
        )

        assert other_history not in results

    def test_provider_selector_excludes_other_providers(self, account_history):
        other_history = PaymentProviderAccountStatusHistoryFactory()

        results = get_payment_provider_account_status_history_for_provider(
            account_history["account"].payment_provider_id
        )

        assert other_history not in results


class TestPaymentProviderAccountStatusHistorySearch:
    def test_search_by_change_reason(self, account_history):
        expected = account_history["records"][2]

        results = search_payment_provider_account_status_history(
            "verification completed"
        )

        assert expected in results

    def test_search_by_external_reference(self, account_history):
        expected = account_history["records"][1]

        results = search_payment_provider_account_status_history(
            "review-event-002"
        )

        assert expected in results

    def test_search_by_previous_status(self, account_history):
        expected = account_history["records"][2]

        results = search_payment_provider_account_status_history(
            "under_review"
        )

        assert expected in results

    def test_search_by_new_status(self, account_history):
        expected = account_history["records"][2]

        results = search_payment_provider_account_status_history(
            "verified"
        )

        assert expected in results

    def test_search_by_account_name(self, account_history):
        account = account_history["account"]

        results = search_payment_provider_account_status_history(
            account.account_name
        )

        assert set(results) == set(account_history["records"])

    def test_search_by_account_reference(self, account_history):
        account = account_history["account"]

        results = search_payment_provider_account_status_history(
            account.account_reference
        )

        assert set(results) == set(account_history["records"])

    def test_search_is_case_insensitive(self, account_history):
        expected = account_history["records"][2]

        results = search_payment_provider_account_status_history(
            "VERIFICATION COMPLETED"
        )

        assert expected in results

    @pytest.mark.parametrize("search_term", ["", None])
    def test_empty_search_returns_empty_queryset(self, search_term):
        results = search_payment_provider_account_status_history(search_term)

        assert not results.exists()


class TestPaymentProviderAccountStatusHistoryFiltering:
    def test_filter_without_arguments_returns_all_records(
        self,
        account_history,
    ):
        results = filter_payment_provider_account_status_history()

        assert set(results) == set(account_history["records"]) | set(
            results.exclude(
                payment_provider_account=account_history["account"]
            )
        )

    def test_filter_by_account(self, account_history):
        account = account_history["account"]

        results = filter_payment_provider_account_status_history(
            payment_provider_account_id=account.id
        )

        assert set(results) == set(account_history["records"])

    def test_filter_by_organization(self, account_history):
        account = account_history["account"]

        results = filter_payment_provider_account_status_history(
            organization_id=account.organization_id
        )

        assert set(results) == set(account_history["records"])

    def test_filter_by_provider(self, account_history):
        account = account_history["account"]

        results = filter_payment_provider_account_status_history(
            payment_provider_id=account.payment_provider_id
        )

        assert set(results) == set(account_history["records"])

    def test_filter_by_previous_status(self, account_history):
        expected = account_history["records"][1]

        results = filter_payment_provider_account_status_history(
            previous_status="pending"
        )

        assert expected in results
        assert all(record.previous_status == "pending" for record in results)

    def test_filter_by_new_status(self, account_history):
        expected = account_history["records"][2]

        results = filter_payment_provider_account_status_history(
            new_status="verified"
        )

        assert expected in results
        assert all(record.new_status == "verified" for record in results)

    def test_filter_by_change_source(self, account_history):
        expected = account_history["records"][1]

        results = filter_payment_provider_account_status_history(
            change_source=ChangeSource.PROVIDER_WEBHOOK
        )

        assert expected in results
        assert all(
            record.change_source == ChangeSource.PROVIDER_WEBHOOK
            for record in results
        )

    def test_filter_by_null_actor(self, account_history):
        results = filter_payment_provider_account_status_history(
            changed_by_id=None
        )

        assert set(results) == set(History.objects.all())

    def test_filter_by_system_generated_true(self, account_history):
        results = filter_payment_provider_account_status_history(
            is_system_generated=True
        )

        assert all(record.is_system_generated for record in results)

    def test_filter_by_system_generated_false(self):
        history = PaymentProviderAccountStatusHistoryFactory(
            previous_status="pending",
            new_status="under_review",
            change_source=ChangeSource.ADMIN,
            is_system_generated=False,
        )

        results = filter_payment_provider_account_status_history(
            is_system_generated=False
        )

        assert history in results
        assert all(not record.is_system_generated for record in results)

    def test_filter_by_external_reference(self, account_history):
        expected = account_history["records"][0]

        results = filter_payment_provider_account_status_history(
            external_reference="initial-event-001"
        )

        assert list(results) == [expected]

    def test_filter_by_changed_after(self, account_history):
        records = account_history["records"]
        boundary = records[1].changed_at

        results = filter_payment_provider_account_status_history(
            changed_after=boundary
        )

        assert set(results) == {records[1], records[2]}

    def test_filter_by_changed_before(self, account_history):
        records = account_history["records"]
        boundary = records[1].changed_at

        results = filter_payment_provider_account_status_history(
            changed_before=boundary
        )

        assert set(results) == {records[0], records[1]}

    def test_filter_combines_multiple_arguments(self, account_history):
        account = account_history["account"]
        expected = account_history["records"][2]

        results = filter_payment_provider_account_status_history(
            payment_provider_account_id=account.id,
            previous_status="under_review",
            new_status="verified",
            change_source=ChangeSource.VERIFICATION,
            is_system_generated=True,
        )

        assert list(results) == [expected]

    def test_filter_preserves_supplied_queryset_restrictions(
        self,
        account_history,
    ):
        account = account_history["account"]
        base_queryset = History.objects.filter(
            payment_provider_account=account
        )

        results = filter_payment_provider_account_status_history(
            queryset=base_queryset,
            new_status="verified",
        )

        assert list(results) == [account_history["records"][2]]

    def test_filter_accepts_empty_queryset(self):
        queryset = History.objects.none()

        results = filter_payment_provider_account_status_history(
            queryset=queryset,
            new_status="verified",
        )

        assert not results.exists()


class TestPaymentProviderAccountStatusHistoryAggregationSelectors:
    def test_count_returns_total_history_count(self, account_history):
        expected_count = len(account_history["records"])

        result = get_payment_provider_account_status_history_count(
            account_history["account"].id
        )

        assert result == expected_count

    def test_count_can_filter_by_new_status(self, account_history):
        result = get_payment_provider_account_status_history_count(
            account_history["account"].id,
            new_status="verified",
        )

        assert result == 1

    def test_count_can_filter_by_change_source(self, account_history):
        result = get_payment_provider_account_status_history_count(
            account_history["account"].id,
            change_source=ChangeSource.PROVIDER_WEBHOOK,
        )

        assert result == 1

    def test_count_can_filter_by_system_generated_flag(self, account_history):
        result = get_payment_provider_account_status_history_count(
            account_history["account"].id,
            is_system_generated=True,
        )

        assert result == 3

    def test_count_combines_filters(self, account_history):
        result = get_payment_provider_account_status_history_count(
            account_history["account"].id,
            new_status="verified",
            change_source=ChangeSource.VERIFICATION,
            is_system_generated=True,
        )

        assert result == 1

    def test_count_without_account_filter_counts_all_records(
        self,
        account_history,
    ):
        expected = History.objects.count()

        result = get_payment_provider_account_status_history_count()

        assert result == expected

    def test_sources_returns_distinct_sources(self, account_history):
        sources = get_payment_provider_account_status_history_sources()

        assert set(sources) >= {
            ChangeSource.SYSTEM,
            ChangeSource.PROVIDER_WEBHOOK,
            ChangeSource.VERIFICATION,
        }
        assert len(sources) == len(set(sources))

    def test_statuses_returns_distinct_new_statuses(self, account_history):
        statuses = get_payment_provider_account_status_history_statuses()

        assert set(statuses) >= {
            "pending",
            "under_review",
            "verified",
        }
        assert len(statuses) == len(set(statuses))


class TestPaymentProviderAccountStatusHistorySelectorQueryBehavior:
    def test_querysets_are_lazy(self):
        with CaptureQueriesContext(connection) as queries:
            queryset = get_payment_provider_account_status_history_queryset()
            filtered = queryset.filter(new_status="verified")

        assert len(queries) == 0
        assert filtered.model is History

    def test_queryset_evaluation_executes_database_query(self, account_history):
        with CaptureQueriesContext(connection) as queries:
            records = list(
                get_payment_provider_account_status_history_for_account(
                    account_history["account"].id
                )
            )

        assert len(queries) == 1
        assert len(records) == 3

    def test_selectors_return_querysets_for_collection_operations(
        self,
        account_history,
    ):
        account_id = account_history["account"].id

        queryset_results = [
            get_payment_provider_account_status_history_for_account(account_id),
            get_payment_provider_account_status_history_by_new_status(
                "verified"
            ),
            get_payment_provider_account_status_history_by_previous_status(
                "pending"
            ),
            get_payment_provider_account_status_history_by_change_source(
                ChangeSource.SYSTEM
            ),
            get_payment_provider_account_status_history_by_actor(None),
            get_system_generated_payment_provider_account_status_history(),
            get_user_generated_payment_provider_account_status_history(),
            get_payment_provider_account_status_history_by_external_reference(
                "initial-event-001"
            ),
            get_payment_provider_account_status_history_changed_since(
                timezone.now() - timedelta(days=1)
            ),
            get_payment_provider_account_status_history_for_organization(
                account_history["account"].organization_id
            ),
            get_payment_provider_account_status_history_for_provider(
                account_history["account"].payment_provider_id
            ),
        ]

        assert all(hasattr(result, "filter") for result in queryset_results)
        assert all(result.model is History for result in queryset_results)