from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_history_factory import (
    PaymentProviderStatusHistoryFactory,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_status_history_selector import (
    PaymentProviderStatusHistorySelector,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderStatusHistorySelectorBase:
    def test_get_queryset_returns_optimized_ordered_queryset(self):
        history = PaymentProviderStatusHistoryFactory()

        queryset = PaymentProviderStatusHistorySelector.get_queryset()

        assert isinstance(queryset, type(PaymentProviderStatusHistory.objects.all()))
        assert queryset.query.select_related is not False
        assert queryset.query.order_by == ("-changed_at", "-created_at")
        assert history in queryset

    def test_get_all_returns_all_records(self):
        records = PaymentProviderStatusHistoryFactory.create_batch(3)

        result = PaymentProviderStatusHistorySelector.get_all()

        assert set(result) == set(records)

    def test_get_queryset_eager_loads_related_objects(self, django_assert_num_queries):
        history = PaymentProviderStatusHistoryFactory()

        with django_assert_num_queries(1):
            result = PaymentProviderStatusHistorySelector.get_by_id(history.pk)

            assert result.provider.name
            assert result.provider.provider_type
            assert result.previous_status.name
            assert result.new_status.name
            assert result.changed_by is None


class TestPaymentProviderStatusHistorySelectorRetrieval:
    def test_get_by_id_accepts_uuid(self):
        history = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_by_id(history.pk)

        assert result == history

    def test_get_by_id_accepts_uuid_string(self):
        history = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_by_id(str(history.pk))

        assert result == history

    def test_get_by_id_returns_none_for_invalid_uuid(self):
        assert PaymentProviderStatusHistorySelector.get_by_id("invalid-uuid") is None

    def test_get_by_id_returns_none_for_missing_record(self):
        assert (
            PaymentProviderStatusHistorySelector.get_by_id(uuid4()) is None
        )

    def test_get_by_id_or_raise_returns_record(self):
        history = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_by_id_or_raise(
            str(history.pk)
        )

        assert result == history

    def test_get_by_id_or_raise_raises_for_invalid_uuid(self):
        with pytest.raises(PaymentProviderStatusHistory.DoesNotExist):
            PaymentProviderStatusHistorySelector.get_by_id_or_raise(
                "invalid-uuid"
            )

    def test_get_by_id_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentProviderStatusHistory.DoesNotExist):
            PaymentProviderStatusHistorySelector.get_by_id_or_raise(uuid4())


class TestPaymentProviderStatusHistorySelectorProviderQueries:
    def test_get_for_provider_returns_only_provider_records(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()

        matching = PaymentProviderStatusHistoryFactory.create_batch(
            2,
            provider=provider,
        )
        PaymentProviderStatusHistoryFactory(provider=other_provider)

        result = PaymentProviderStatusHistorySelector.get_for_provider(
            provider.pk
        )

        assert set(result) == set(matching)

    def test_get_for_provider_accepts_uuid_string(self):
        history = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_for_provider(
            str(history.provider_id)
        )

        assert history in result

    def test_get_for_provider_returns_empty_for_invalid_uuid(self):
        assert not PaymentProviderStatusHistorySelector.get_for_provider(
            "invalid-uuid"
        ).exists()

    def test_get_for_provider_by_id_returns_matching_record(self):
        history = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_for_provider_by_id(
            history.provider_id,
            history.pk,
        )

        assert result == history

    def test_get_for_provider_by_id_rejects_record_from_another_provider(self):
        history = PaymentProviderStatusHistoryFactory()
        other_provider = PaymentProviderFactory()

        result = PaymentProviderStatusHistorySelector.get_for_provider_by_id(
            other_provider.pk,
            history.pk,
        )

        assert result is None

    def test_get_for_provider_by_id_returns_none_for_invalid_ids(self):
        history = PaymentProviderStatusHistoryFactory()

        assert (
            PaymentProviderStatusHistorySelector.get_for_provider_by_id(
                "invalid-provider-id",
                history.pk,
            )
            is None
        )
        assert (
            PaymentProviderStatusHistorySelector.get_for_provider_by_id(
                history.provider_id,
                "invalid-history-id",
            )
            is None
        )

    def test_get_latest_for_provider_returns_most_recent_record(self):
        provider = PaymentProviderFactory()
        older = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=1),
        )

        result = PaymentProviderStatusHistorySelector.get_latest_for_provider(
            provider.pk
        )

        assert result == newer
        assert result != older

    def test_get_latest_for_provider_returns_none_when_no_history_exists(self):
        provider = PaymentProviderFactory()

        assert (
            PaymentProviderStatusHistorySelector.get_latest_for_provider(
                provider.pk
            )
            is None
        )

    def test_get_latest_for_provider_returns_none_for_invalid_uuid(self):
        assert (
            PaymentProviderStatusHistorySelector.get_latest_for_provider(
                "invalid-uuid"
            )
            is None
        )

    def test_get_latest_for_providers_filters_to_supplied_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()

        first_history = PaymentProviderStatusHistoryFactory(
            provider=first_provider
        )
        second_history = PaymentProviderStatusHistoryFactory(
            provider=second_provider
        )
        PaymentProviderStatusHistoryFactory(provider=other_provider)

        result = PaymentProviderStatusHistorySelector.get_latest_for_providers(
            [str(first_provider.pk), second_provider.pk]
        )

        assert set(result) == {first_history, second_history}

    def test_get_latest_for_providers_discards_invalid_ids(self):
        provider = PaymentProviderFactory()
        history = PaymentProviderStatusHistoryFactory(provider=provider)

        result = PaymentProviderStatusHistorySelector.get_latest_for_providers(
            ["invalid-uuid", provider.pk]
        )

        assert set(result) == {history}

    def test_get_latest_for_providers_returns_empty_for_empty_or_invalid_list(self):
        assert not PaymentProviderStatusHistorySelector.get_latest_for_providers(
            []
        ).exists()
        assert not PaymentProviderStatusHistorySelector.get_latest_for_providers(
            ["invalid-uuid"]
        ).exists()


class TestPaymentProviderStatusHistorySelectorStatusQueries:
    def test_get_for_status_returns_records_with_new_status(self):
        history = PaymentProviderStatusHistoryFactory()
        other_history = PaymentProviderStatusHistoryFactory(
            inactive_transition=True
        )

        result = PaymentProviderStatusHistorySelector.get_for_status(
            history.new_status_id
        )

        assert history in result
        assert other_history not in result

    def test_get_for_status_returns_empty_for_invalid_uuid(self):
        assert not PaymentProviderStatusHistorySelector.get_for_status(
            "invalid-uuid"
        ).exists()

    def test_get_transitions_from_status_returns_matching_previous_status(self):
        history = PaymentProviderStatusHistoryFactory()
        other_history = PaymentProviderStatusHistoryFactory(
            inactive_transition=True
        )

        result = PaymentProviderStatusHistorySelector.get_transitions_from_status(
            history.previous_status_id
        )

        assert history in result
        assert other_history not in result

    def test_get_transitions_from_status_returns_empty_for_invalid_uuid(self):
        assert not PaymentProviderStatusHistorySelector.get_transitions_from_status(
            "invalid-uuid"
        ).exists()

    def test_get_transitions_between_statuses_returns_exact_transition(self):
        history = PaymentProviderStatusHistoryFactory()
        other_history = PaymentProviderStatusHistoryFactory(
            inactive_transition=True
        )

        result = (
            PaymentProviderStatusHistorySelector.get_transitions_between_statuses(
                history.previous_status_id,
                history.new_status_id,
            )
        )

        assert list(result) == [history]
        assert other_history not in result

    def test_get_transitions_between_statuses_returns_empty_for_invalid_ids(self):
        history = PaymentProviderStatusHistoryFactory()

        assert not (
            PaymentProviderStatusHistorySelector.get_transitions_between_statuses(
                "invalid-uuid",
                history.new_status_id,
            )
        ).exists()

        assert not (
            PaymentProviderStatusHistorySelector.get_transitions_between_statuses(
                history.previous_status_id,
                "invalid-uuid",
            )
        ).exists()

    def test_get_initial_status_records_returns_only_initial_records(self):
        initial = PaymentProviderStatusHistoryFactory(initial_status=True)
        transition = PaymentProviderStatusHistoryFactory()

        result = (
            PaymentProviderStatusHistorySelector.get_initial_status_records()
        )

        assert initial in result
        assert transition not in result


class TestPaymentProviderStatusHistorySelectorSourceAndUserQueries:
    def test_get_for_source_normalizes_source(self):
        history = PaymentProviderStatusHistoryFactory(source="monitor")
        other_history = PaymentProviderStatusHistoryFactory(source="admin")

        result = PaymentProviderStatusHistorySelector.get_for_source(
            "  MONITOR  "
        )

        assert history in result
        assert other_history not in result

    def test_get_for_source_returns_blank_source_records(self):
        blank_source = PaymentProviderStatusHistoryFactory(source="")
        non_blank_source = PaymentProviderStatusHistoryFactory(source="admin")

        result = PaymentProviderStatusHistorySelector.get_for_source("  ")

        assert blank_source in result
        assert non_blank_source not in result

    def test_get_for_user_returns_empty_for_invalid_uuid(self):
        assert not PaymentProviderStatusHistorySelector.get_for_user(
            "invalid-user-id"
        ).exists()

    def test_get_for_user_returns_empty_for_unknown_uuid(self):
        assert not PaymentProviderStatusHistorySelector.get_for_user(
            uuid4()
        ).exists()

    def test_get_system_initiated_returns_records_without_user(self):
        history = PaymentProviderStatusHistoryFactory(changed_by=None)

        result = PaymentProviderStatusHistorySelector.get_system_initiated()

        assert history in result
        assert all(record.changed_by_id is None for record in result)

    def test_get_with_user_returns_only_records_with_user(self):
        PaymentProviderStatusHistoryFactory(changed_by=None)

        result = PaymentProviderStatusHistorySelector.get_with_user()

        assert not result.exists()


class TestPaymentProviderStatusHistorySelectorDateQueries:
    def test_get_changed_between_includes_range_boundaries(self):
        start = timezone.now() - timedelta(days=3)
        end = timezone.now() - timedelta(days=1)

        at_start = PaymentProviderStatusHistoryFactory(changed_at=start)
        inside = PaymentProviderStatusHistoryFactory(
            changed_at=start + timedelta(days=1)
        )
        at_end = PaymentProviderStatusHistoryFactory(changed_at=end)
        PaymentProviderStatusHistoryFactory(
            changed_at=start - timedelta(seconds=1)
        )
        PaymentProviderStatusHistoryFactory(
            changed_at=end + timedelta(seconds=1)
        )

        result = PaymentProviderStatusHistorySelector.get_changed_between(
            start,
            end,
        )

        assert set(result) == {at_start, inside, at_end}

    def test_get_changed_between_returns_empty_for_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        assert not PaymentProviderStatusHistorySelector.get_changed_between(
            start,
            end
        ).exists()

    def test_get_changed_between_returns_empty_for_invalid_types(self):
        assert not PaymentProviderStatusHistorySelector.get_changed_between(
            "not-a-datetime",
            timezone.now(),
        ).exists()

    def test_get_changed_between_returns_empty_for_incompatible_datetime_awareness(self):
        aware_datetime = timezone.now()
        naive_datetime = aware_datetime.replace(tzinfo=None)

        assert not PaymentProviderStatusHistorySelector.get_changed_between(
            naive_datetime,
            aware_datetime,
        ).exists()

    def test_get_changed_since_returns_records_at_or_after_timestamp(self):
        boundary = timezone.now()
        matching = PaymentProviderStatusHistoryFactory(
            changed_at=boundary + timedelta(seconds=1)
        )
        PaymentProviderStatusHistoryFactory(
            changed_at=boundary - timedelta(seconds=1)
        )

        result = PaymentProviderStatusHistorySelector.get_changed_since(
            boundary
        )

        assert matching in result

    def test_get_changed_since_returns_empty_for_invalid_input(self):
        assert not PaymentProviderStatusHistorySelector.get_changed_since(
            "invalid-date"
        ).exists()

    def test_get_changed_before_returns_records_at_or_before_timestamp(self):
        boundary = timezone.now()
        matching = PaymentProviderStatusHistoryFactory(
            changed_at=boundary - timedelta(seconds=1)
        )
        PaymentProviderStatusHistoryFactory(
            changed_at=boundary + timedelta(seconds=1)
        )

        result = PaymentProviderStatusHistorySelector.get_changed_before(
            boundary
        )

        assert matching in result

    def test_get_changed_before_returns_empty_for_invalid_input(self):
        assert not PaymentProviderStatusHistorySelector.get_changed_before(
            "invalid-date"
        ).exists()


class TestPaymentProviderStatusHistorySelectorLimits:
    def test_get_recent_returns_records_in_newest_first_order(self):
        older = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=3)
        )
        newest = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=1)
        )
        middle = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=2)
        )

        result = list(PaymentProviderStatusHistorySelector.get_recent())

        assert result[:3] == [newest, middle, older]

    def test_get_recent_respects_limit(self):
        PaymentProviderStatusHistoryFactory.create_batch(5)

        result = PaymentProviderStatusHistorySelector.get_recent(limit=2)

        assert len(result) == 2

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_returns_empty_for_non_positive_limit(self, limit):
        PaymentProviderStatusHistoryFactory()

        assert not PaymentProviderStatusHistorySelector.get_recent(
            limit=limit
        ).exists()

    def test_get_recent_for_provider_respects_limit(self):
        provider = PaymentProviderFactory()
        PaymentProviderStatusHistoryFactory.create_batch(
            4,
            provider=provider,
        )

        result = PaymentProviderStatusHistorySelector.get_recent_for_provider(
            provider.pk,
            limit=2,
        )

        assert len(result) == 2
        assert all(record.provider_id == provider.pk for record in result)

    def test_get_recent_for_provider_returns_empty_for_invalid_provider(self):
        assert not (
            PaymentProviderStatusHistorySelector.get_recent_for_provider(
                "invalid-uuid"
            )
        ).exists()

    def test_get_recent_for_provider_returns_empty_for_non_positive_limit(self):
        history = PaymentProviderStatusHistoryFactory()

        assert not (
            PaymentProviderStatusHistorySelector.get_recent_for_provider(
                history.provider_id,
                limit=0,
            )
        ).exists()


class TestPaymentProviderStatusHistorySelectorFiltering:
    def test_filter_records_applies_all_supported_filters(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="monitor",
            changed_at=timezone.now() - timedelta(hours=2),
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="admin",
        )
        PaymentProviderStatusHistoryFactory(source="monitor")

        result = PaymentProviderStatusHistorySelector.filter_records(
            provider_id=str(provider.pk),
            previous_status_id=matching.previous_status_id,
            new_status_id=matching.new_status_id,
            source=" MONITOR ",
            initial_only=False,
            system_initiated=True,
            changed_from=timezone.now() - timedelta(days=1),
            changed_to=timezone.now(),
        )

        assert list(result) == [matching]

    def test_filter_records_can_filter_initial_status_records(self):
        initial = PaymentProviderStatusHistoryFactory(initial_status=True)
        transition = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            initial_only=True
        )

        assert initial in result
        assert transition not in result

    def test_filter_records_can_exclude_initial_status_records(self):
        initial = PaymentProviderStatusHistoryFactory(initial_status=True)
        transition = PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            initial_only=False
        )

        assert transition in result
        assert initial not in result

    def test_filter_records_can_filter_system_initiated_records(self):
        system_record = PaymentProviderStatusHistoryFactory(changed_by=None)

        result = PaymentProviderStatusHistorySelector.filter_records(
            system_initiated=True
        )

        assert system_record in result
        assert all(record.changed_by_id is None for record in result)

    def test_filter_records_can_exclude_system_initiated_records(self):
        history = PaymentProviderStatusHistoryFactory(changed_by=None)

        result = PaymentProviderStatusHistorySelector.filter_records(
            system_initiated=False
        )

        assert history not in result

    def test_filter_records_uses_supplied_queryset(self):
        history = PaymentProviderStatusHistoryFactory()
        other_history = PaymentProviderStatusHistoryFactory()

        base_queryset = PaymentProviderStatusHistory.objects.filter(
            pk=history.pk
        )

        result = PaymentProviderStatusHistorySelector.filter_records(
            base_queryset,
            source=history.source,
        )

        assert list(result) == [history]
        assert other_history not in result

    @pytest.mark.parametrize(
        "filter_name",
        [
            "provider_id",
            "previous_status_id",
            "new_status_id",
            "changed_by_id",
        ],
    )
    def test_filter_records_returns_empty_for_invalid_uuid_filter(
        self,
        filter_name,
    ):
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            **{filter_name: "invalid-uuid"}
        )

        assert not result.exists()

    def test_filter_records_returns_empty_for_invalid_changed_from(self):
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            changed_from="invalid-date"
        )

        assert not result.exists()

    def test_filter_records_returns_empty_for_invalid_changed_to(self):
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            changed_to="invalid-date"
        )

        assert not result.exists()

    def test_filter_records_returns_empty_for_reversed_date_range(self):
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.filter_records(
            changed_from=timezone.now(),
            changed_to=timezone.now() - timedelta(days=1),
        )

        assert not result.exists()

    def test_filter_records_with_no_filters_returns_all_records(self):
        records = PaymentProviderStatusHistoryFactory.create_batch(3)

        result = PaymentProviderStatusHistorySelector.filter_records()

        assert set(result) == set(records)


class TestPaymentProviderStatusHistorySelectorSearch:
    def test_search_matches_previous_status_snapshot(self):
        history = PaymentProviderStatusHistoryFactory(
            previous_status_code="previous-search-code"
        )
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.search(
            "PREVIOUS-SEARCH-CODE"
        )

        assert list(result) == [history]

    def test_search_matches_previous_status_name(self):
        history = PaymentProviderStatusHistoryFactory(
            previous_status_name="Previous Search Name"
        )

        result = PaymentProviderStatusHistorySelector.search(
            "previous search name"
        )

        assert list(result) == [history]

    def test_search_matches_new_status_snapshot(self):
        history = PaymentProviderStatusHistoryFactory(
            new_status_code="new-search-code"
        )

        result = PaymentProviderStatusHistorySelector.search(
            "NEW-SEARCH-CODE"
        )

        assert list(result) == [history]

    def test_search_matches_new_status_name(self):
        history = PaymentProviderStatusHistoryFactory(
            new_status_name="New Search Name"
        )

        result = PaymentProviderStatusHistorySelector.search(
            "new search name"
        )

        assert list(result) == [history]

    def test_search_matches_reason(self):
        history = PaymentProviderStatusHistoryFactory(
            reason="A unique recovery incident occurred."
        )

        result = PaymentProviderStatusHistorySelector.search(
            "unique recovery incident"
        )

        assert list(result) == [history]

    def test_search_matches_source(self):
        history = PaymentProviderStatusHistoryFactory(source="external-monitor")

        result = PaymentProviderStatusHistorySelector.search(
            "external-monitor"
        )

        assert list(result) == [history]

    def test_search_matches_provider_code_and_name(self):
        provider = PaymentProviderFactory(
            code="searchable-provider",
            name="Searchable Provider",
        )
        history = PaymentProviderStatusHistoryFactory(provider=provider)

        assert history in PaymentProviderStatusHistorySelector.search(
            "searchable-provider"
        )
        assert history in PaymentProviderStatusHistorySelector.search(
            "searchable provider"
        )

    def test_search_uses_supplied_queryset(self):
        matching = PaymentProviderStatusHistoryFactory(
            reason="unique supplied queryset phrase"
        )
        other = PaymentProviderStatusHistoryFactory(
            reason="unique supplied queryset phrase"
        )

        queryset = PaymentProviderStatusHistory.objects.filter(
            pk=matching.pk
        )

        result = PaymentProviderStatusHistorySelector.search(
            "unique supplied queryset phrase",
            queryset=queryset,
        )

        assert list(result) == [matching]
        assert other not in result

    def test_search_returns_empty_for_blank_term(self):
        PaymentProviderStatusHistoryFactory()

        assert not PaymentProviderStatusHistorySelector.search("  ").exists()

    def test_search_returns_empty_for_non_string_term(self):
        PaymentProviderStatusHistoryFactory()

        assert not PaymentProviderStatusHistorySelector.search(None).exists()


class TestPaymentProviderStatusHistorySelectorAggregations:
    def test_get_provider_counts_by_new_status_groups_records(self):
        provider = PaymentProviderFactory()
        first = PaymentProviderStatusHistoryFactory(provider=provider)
        second = PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=first.new_status,
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            inactive_transition=True,
        )
        PaymentProviderStatusHistoryFactory()

        result = list(
            PaymentProviderStatusHistorySelector.get_provider_counts_by_new_status(
                provider.pk
            )
        )

        active_group = next(
            row for row in result if row["new_status_id"] == first.new_status_id
        )

        assert active_group["total"] == 2
        assert second.new_status_id == first.new_status_id
        assert sum(row["total"] for row in result) == 3

    def test_get_provider_counts_by_new_status_returns_empty_for_invalid_id(self):
        result = list(
            PaymentProviderStatusHistorySelector.get_provider_counts_by_new_status(
                "invalid-uuid"
            )
        )

        assert result == []

    def test_get_source_counts_groups_all_sources(self):
        PaymentProviderStatusHistoryFactory.create_batch(
            2,
            source="monitor",
        )
        PaymentProviderStatusHistoryFactory(source="admin")

        result = list(
            PaymentProviderStatusHistorySelector.get_source_counts()
        )

        counts = {row["source"]: row["total"] for row in result}

        assert counts["monitor"] == 2
        assert counts["admin"] == 1

    def test_get_source_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderStatusHistoryFactory.create_batch(
            2,
            provider=provider,
            source="monitor",
        )
        PaymentProviderStatusHistoryFactory(source="monitor")

        result = list(
            PaymentProviderStatusHistorySelector.get_source_counts(
                provider_id=provider.pk
            )
        )

        assert result == [{"source": "monitor", "total": 2}]

    def test_get_source_counts_returns_empty_for_invalid_provider_id(self):
        result = list(
            PaymentProviderStatusHistorySelector.get_source_counts(
                provider_id="invalid-uuid"
            )
        )

        assert result == []


class TestPaymentProviderStatusHistorySelectorCountsAndExistence:
    def test_get_provider_history_count_returns_count(self):
        provider = PaymentProviderFactory()
        PaymentProviderStatusHistoryFactory.create_batch(
            3,
            provider=provider,
        )
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_provider_history_count(
            provider.pk
        )

        assert result == 3

    def test_get_provider_history_count_returns_zero_for_invalid_id(self):
        assert (
            PaymentProviderStatusHistorySelector.get_provider_history_count(
                "invalid-uuid"
            )
            == 0
        )

    def test_get_status_change_count_counts_matching_records(self):
        provider = PaymentProviderFactory()
        history = PaymentProviderStatusHistoryFactory(provider=provider)
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=history.new_status,
        )
        PaymentProviderStatusHistoryFactory()

        result = PaymentProviderStatusHistorySelector.get_status_change_count(
            provider_id=provider.pk,
            status_id=history.new_status_id,
        )

        assert result == 2

    def test_get_status_change_count_applies_date_range(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=1),
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=5),
        )

        result = PaymentProviderStatusHistorySelector.get_status_change_count(
            provider_id=provider.pk,
            changed_from=timezone.now() - timedelta(days=2),
            changed_to=timezone.now(),
        )

        assert result == 1
        assert matching.provider_id == provider.pk

    def test_get_status_change_count_returns_zero_for_invalid_provider(self):
        assert (
            PaymentProviderStatusHistorySelector.get_status_change_count(
                provider_id="invalid-uuid"
            )
            == 0
        )

    def test_has_history_returns_true_when_provider_has_records(self):
        history = PaymentProviderStatusHistoryFactory()

        assert PaymentProviderStatusHistorySelector.has_history(
            history.provider_id
        ) is True

    def test_has_history_returns_false_when_provider_has_no_records(self):
        provider = PaymentProviderFactory()

        assert PaymentProviderStatusHistorySelector.has_history(
            provider.pk
        ) is False

    def test_has_history_returns_false_for_invalid_id(self):
        assert PaymentProviderStatusHistorySelector.has_history(
            "invalid-uuid"
        ) is False

    def test_has_status_transition_returns_true_for_existing_transition(self):
        history = PaymentProviderStatusHistoryFactory()

        assert PaymentProviderStatusHistorySelector.has_status_transition(
            history.provider_id,
            history.previous_status_id,
            history.new_status_id,
        ) is True

    def test_has_status_transition_returns_false_for_other_provider(self):
        history = PaymentProviderStatusHistoryFactory()
        other_provider = PaymentProviderFactory()

        assert PaymentProviderStatusHistorySelector.has_status_transition(
            other_provider.pk,
            history.previous_status_id,
            history.new_status_id,
        ) is False

    def test_has_status_transition_returns_false_for_invalid_ids(self):
        history = PaymentProviderStatusHistoryFactory()

        assert PaymentProviderStatusHistorySelector.has_status_transition(
            "invalid-provider-id",
            history.previous_status_id,
            history.new_status_id,
        ) is False

        assert PaymentProviderStatusHistorySelector.has_status_transition(
            history.provider_id,
            "invalid-previous-status-id",
            history.new_status_id,
        ) is False

        assert PaymentProviderStatusHistorySelector.has_status_transition(
            history.provider_id,
            history.previous_status_id,
            "invalid-new-status-id",
        ) is False


class TestPaymentProviderStatusHistorySelectorMetadataQueries:
    def test_get_for_metadata_value_matches_top_level_value(self):
        history = PaymentProviderStatusHistoryFactory(
            metadata={
                "incident_id": "incident-456",
                "automated": True,
            }
        )
        PaymentProviderStatusHistoryFactory(
            metadata={"incident_id": "incident-789"}
        )

        result = PaymentProviderStatusHistorySelector.get_for_metadata_value(
            "incident_id",
            "incident-456",
        )

        assert list(result) == [history]

    def test_get_for_metadata_value_matches_boolean_value(self):
        history = PaymentProviderStatusHistoryFactory(
            metadata={"automated": True}
        )
        PaymentProviderStatusHistoryFactory(
            metadata={"automated": False}
        )

        result = PaymentProviderStatusHistorySelector.get_for_metadata_value(
            "automated",
            True,
        )

        assert list(result) == [history]

    def test_get_for_metadata_value_normalizes_metadata_key(self):
        history = PaymentProviderStatusHistoryFactory(
            metadata={"incident_id": "incident-123"}
        )

        result = PaymentProviderStatusHistorySelector.get_for_metadata_value(
            " INCIDENT_ID ",
            "incident-123",
        )

        assert list(result) == [history]

    def test_get_for_metadata_value_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        history = PaymentProviderStatusHistoryFactory(
            provider=provider,
            metadata={"environment": "production"},
        )
        PaymentProviderStatusHistoryFactory(
            metadata={"environment": "production"}
        )

        result = PaymentProviderStatusHistorySelector.get_for_metadata_value(
            "environment",
            "production",
            provider_id=provider.pk,
        )

        assert list(result) == [history]

    def test_get_for_metadata_value_returns_empty_for_invalid_key(self):
        PaymentProviderStatusHistoryFactory(
            metadata={"environment": "production"}
        )

        assert not (
            PaymentProviderStatusHistorySelector.get_for_metadata_value(
                "  ",
                "production",
            )
        ).exists()

    def test_get_for_metadata_value_returns_empty_for_invalid_provider(self):
        PaymentProviderStatusHistoryFactory(
            metadata={"environment": "production"}
        )

        assert not (
            PaymentProviderStatusHistorySelector.get_for_metadata_value(
                "environment",
                "production",
                provider_id="invalid-uuid",
            )
        ).exists()


class TestPaymentProviderStatusHistorySelectorNormalization:
    def test_normalize_uuid_accepts_uuid_instance(self):
        value = uuid4()

        assert (
            PaymentProviderStatusHistorySelector._normalize_uuid(value)
            == value
        )

    def test_normalize_uuid_accepts_uuid_string(self):
        value = uuid4()

        assert (
            PaymentProviderStatusHistorySelector._normalize_uuid(str(value))
            == value
        )

    @pytest.mark.parametrize("value", [None, "", "invalid-uuid", 123])
    def test_normalize_uuid_returns_none_for_invalid_values(self, value):
        assert (
            PaymentProviderStatusHistorySelector._normalize_uuid(value)
            is None
        )

    def test_normalize_uuid_list_discards_invalid_and_duplicate_values(self):
        first = uuid4()
        second = uuid4()

        result = PaymentProviderStatusHistorySelector._normalize_uuid_list(
            [str(first), first, "invalid-uuid", second]
        )

        assert result == [first, second]

    def test_normalize_uuid_list_returns_empty_for_empty_input(self):
        assert (
            PaymentProviderStatusHistorySelector._normalize_uuid_list([])
            == []
        )
        assert (
            PaymentProviderStatusHistorySelector._normalize_uuid_list(None)
            == []
        )

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("  MONITOR  ", "monitor"),
            ("Admin", "admin"),
            ("", ""),
            (None, ""),
            (123, ""),
        ],
    )
    def test_normalize_text(self, value, expected):
        assert (
            PaymentProviderStatusHistorySelector._normalize_text(value)
            == expected
        )

    def test_is_valid_datetime_range_accepts_ordered_datetimes(self):
        start = timezone.now()
        end = start + timedelta(hours=1)

        assert (
            PaymentProviderStatusHistorySelector._is_valid_datetime_range(
                start,
                end,
            )
            is True
        )

    def test_is_valid_datetime_range_rejects_reversed_datetimes(self):
        start = timezone.now()
        end = start - timedelta(hours=1)

        assert (
            PaymentProviderStatusHistorySelector._is_valid_datetime_range(
                start,
                end,
            )
            is False
        )

    def test_is_valid_datetime_range_rejects_invalid_types(self):
        assert (
            PaymentProviderStatusHistorySelector._is_valid_datetime_range(
                "invalid",
                timezone.now(),
            )
            is False
        )

    def test_is_valid_datetime_range_rejects_incompatible_datetime_awareness(self):
        aware = timezone.now()
        naive = aware.replace(tzinfo=None)

        assert (
            PaymentProviderStatusHistorySelector._is_valid_datetime_range(
                naive,
                aware,
            )
            is False
        )