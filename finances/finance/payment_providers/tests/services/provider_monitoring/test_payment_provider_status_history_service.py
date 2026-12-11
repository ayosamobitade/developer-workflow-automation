from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)
from core.finance.payment_providers.services.provider_monitoring import (
    payment_provider_status_history_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_factory import (
    PaymentProviderStatusFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_history_factory import (
    PaymentProviderStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def second_provider():
    return PaymentProviderFactory()


@pytest.fixture
def active_status():
    return PaymentProviderStatusFactory(is_active=True)


@pytest.fixture
def another_active_status():
    return PaymentProviderStatusFactory(is_active=True)


@pytest.fixture
def inactive_status():
    return PaymentProviderStatusFactory(is_active=False)


class TestRecordStatusChange:
    def test_records_initial_status_when_provider_has_no_history(
        self,
        provider,
        active_status,
    ):
        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            reason="Provider activated",
            source=" ADMIN ",
            metadata={"ticket": "INC-100"},
        )

        assert isinstance(history, PaymentProviderStatusHistory)
        assert history.provider_id == provider.pk
        assert history.previous_status_id is None
        assert history.new_status_id == active_status.pk
        assert history.previous_status_code == ""
        assert history.previous_status_name == ""
        assert history.new_status_code == active_status.code
        assert history.new_status_name == active_status.name
        assert history.reason == "Provider activated"
        assert history.source == "admin"
        assert history.metadata == {"ticket": "INC-100"}
        assert history.changed_by is None

    def test_automatically_uses_latest_status_as_previous_status(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        first_history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=another_active_status.pk,
        )

        assert first_history.previous_status_id is None
        assert history.previous_status_id == active_status.pk
        assert history.new_status_id == another_active_status.pk
        assert history.previous_status_code == active_status.code
        assert history.previous_status_name == active_status.name

    def test_accepts_explicit_previous_status_matching_latest_history(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        history = service.record_status_change(
            provider_id=provider.pk,
            previous_status_id=active_status.pk,
            new_status_id=another_active_status.pk,
        )

        assert history.previous_status_id == active_status.pk
        assert history.new_status_id == another_active_status.pk

    def test_accepts_string_uuid_arguments(
        self,
        provider,
        active_status,
    ):
        history = service.record_status_change(
            provider_id=str(provider.pk),
            new_status_id=str(active_status.pk),
        )

        assert history.provider_id == provider.pk
        assert history.new_status_id == active_status.pk

    def test_uses_supplied_timestamp(self, provider, active_status):
        changed_at = timezone.now() - timedelta(hours=3)

        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            changed_at=changed_at,
        )

        assert history.changed_at == changed_at

    def test_defaults_changed_at_to_current_time(self, provider, active_status):
        before = timezone.now()

        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        after = timezone.now()

        assert before <= history.changed_at <= after

    def test_normalizes_source_and_reason(
        self,
        provider,
        active_status,
    ):
        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            source="  AUTOMATED MONITOR  ",
            reason="  Provider health check passed.  ",
        )

        assert history.source == "automated monitor"
        assert history.reason == "Provider health check passed."

    def test_defaults_metadata_to_empty_dictionary(
        self,
        provider,
        active_status,
    ):
        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            metadata=None,
        )

        assert history.metadata == {}

    def test_copies_metadata_before_persisting(
        self,
        provider,
        active_status,
    ):
        metadata = {"environment": "test"}

        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            metadata=metadata,
        )

        metadata["environment"] = "production"

        assert history.metadata == {"environment": "test"}

    def test_does_not_modify_provider_operational_fields(
        self,
        provider,
        active_status,
    ):
        original_is_active = provider.is_active
        original_is_enabled = provider.is_enabled

        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        provider.refresh_from_db()

        assert provider.is_active == original_is_active
        assert provider.is_enabled == original_is_enabled

    def test_rejects_invalid_provider_uuid(self, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id="invalid-provider-id",
                new_status_id=active_status.pk,
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_rejects_invalid_new_status_uuid(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id="invalid-status-id",
            )

        assert "new_status_id" in exc_info.value.message_dict

    def test_rejects_invalid_previous_status_uuid(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                previous_status_id="invalid-status-id",
            )

        assert "previous_status_id" in exc_info.value.message_dict

    def test_rejects_invalid_expected_previous_status_uuid(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                expected_previous_status_id="invalid-status-id",
            )

        assert "expected_previous_status_id" in exc_info.value.message_dict

    def test_rejects_nonexistent_provider(self, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=uuid4(),
                new_status_id=active_status.pk,
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_rejects_nonexistent_new_status(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=uuid4(),
            )

        assert "new_status_id" in exc_info.value.message_dict

    def test_rejects_nonexistent_previous_status(
        self,
        provider,
        active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                previous_status_id=uuid4(),
                new_status_id=PaymentProviderStatusFactory().pk,
            )

        assert "previous_status_id" in exc_info.value.message_dict

    def test_rejects_inactive_new_status(
        self,
        provider,
        inactive_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=inactive_status.pk,
            )

        assert "new_status_id" in exc_info.value.message_dict
        assert not PaymentProviderStatusHistory.objects.filter(
            provider=provider
        ).exists()

    def test_rejects_inactive_previous_status(
        self,
        provider,
        active_status,
        inactive_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=inactive_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
            )

        assert "previous_status_id" in exc_info.value.message_dict

    def test_rejects_same_previous_and_new_status(
        self,
        provider,
        active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                previous_status_id=active_status.pk,
                new_status_id=active_status.pk,
            )

        assert "new_status_id" in exc_info.value.message_dict

    def test_rejects_previous_status_that_does_not_match_latest(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                previous_status_id=another_active_status.pk,
                new_status_id=PaymentProviderStatusFactory().pk,
            )

        assert "previous_status_id" in exc_info.value.message_dict

    def test_rejects_stale_expected_previous_status(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=another_active_status.pk,
                expected_previous_status_id=uuid4(),
            )

        assert "expected_previous_status_id" in exc_info.value.message_dict

    def test_accepts_matching_expected_previous_status(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        service.record_status_change(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        history = service.record_status_change(
            provider_id=provider.pk,
            new_status_id=another_active_status.pk,
            expected_previous_status_id=active_status.pk,
        )

        assert history.previous_status_id == active_status.pk

    def test_rejects_invalid_source(self, provider, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                source=None,
            )

        assert "source" in exc_info.value.message_dict

    def test_rejects_source_longer_than_model_limit(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                source="s" * 101,
            )

        assert "source" in exc_info.value.message_dict

    def test_rejects_non_string_reason(self, provider, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                reason=None,
            )

        assert "reason" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, provider, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_non_datetime_changed_at(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                changed_at="not-a-datetime",
            )

        assert "changed_at" in exc_info.value.message_dict

    def test_rejects_naive_datetime_when_timezone_support_is_enabled(
        self,
        provider,
        active_status,
        settings,
    ):
        settings.USE_TZ = True
        changed_at = timezone.now().replace(tzinfo=None)

        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                changed_at=changed_at,
            )

        assert "changed_at" in exc_info.value.message_dict

    def test_rejects_invalid_changed_by_object(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                changed_by=object(),
            )

        assert "changed_by" in exc_info.value.message_dict

    def test_failed_recording_does_not_create_partial_history(
        self,
        provider,
        active_status,
    ):
        with pytest.raises(ValidationError):
            service.record_status_change(
                provider_id=provider.pk,
                new_status_id=active_status.pk,
                metadata="invalid",
            )

        assert not PaymentProviderStatusHistory.objects.filter(
            provider=provider
        ).exists()


class TestRecordInitialStatus:
    def test_records_initial_status(
        self,
        provider,
        active_status,
    ):
        history = service.record_initial_status(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
            reason="Initial provider registration",
            source=" ADMIN ",
            metadata={"origin": "registration"},
        )

        assert history.provider_id == provider.pk
        assert history.previous_status is None
        assert history.new_status_id == active_status.pk
        assert history.previous_status_code == ""
        assert history.previous_status_name == ""
        assert history.source == "admin"
        assert history.reason == "Initial provider registration"
        assert history.metadata == {"origin": "registration"}

    def test_rejects_invalid_provider_id(self, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_initial_status(
                provider_id="invalid",
                new_status_id=active_status.pk,
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_rejects_nonexistent_provider(self, active_status):
        with pytest.raises(ValidationError) as exc_info:
            service.record_initial_status(
                provider_id=uuid4(),
                new_status_id=active_status.pk,
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_rejects_second_initial_status(
        self,
        provider,
        active_status,
        another_active_status,
    ):
        service.record_initial_status(
            provider_id=provider.pk,
            new_status_id=active_status.pk,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.record_initial_status(
                provider_id=provider.pk,
                new_status_id=another_active_status.pk,
            )

        assert "provider_id" in exc_info.value.message_dict
        assert PaymentProviderStatusHistory.objects.filter(
            provider=provider
        ).count() == 1

    def test_rejects_inactive_initial_status(
        self,
        provider,
        inactive_status,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_initial_status(
                provider_id=provider.pk,
                new_status_id=inactive_status.pk,
            )

        assert "new_status_id" in exc_info.value.message_dict


class TestStatusHistoryReadServices:
    def test_get_status_history_returns_provider_records(self, provider):
        first = PaymentProviderStatusHistoryFactory(provider=provider)
        second = PaymentProviderStatusHistoryFactory(provider=provider)
        other = PaymentProviderStatusHistoryFactory()

        results = service.get_status_history(provider.pk)

        assert set(results) == {first, second}
        assert other not in results

    def test_get_status_history_returns_empty_queryset_for_invalid_id(self):
        assert not service.get_status_history("invalid").exists()

    def test_get_status_history_entry_returns_record(self):
        history = PaymentProviderStatusHistoryFactory()

        assert service.get_status_history_entry(history.pk) == history

    def test_get_status_history_entry_returns_none_for_invalid_id(self):
        assert service.get_status_history_entry("invalid") is None

    def test_get_status_history_entry_returns_none_for_missing_id(self):
        assert service.get_status_history_entry(uuid4()) is None

    def test_get_status_history_entry_or_raise_returns_record(self):
        history = PaymentProviderStatusHistoryFactory()

        assert service.get_status_history_entry_or_raise(history.pk) == history

    def test_get_status_history_entry_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentProviderStatusHistory.DoesNotExist):
            service.get_status_history_entry_or_raise(uuid4())

    def test_get_status_history_entry_or_raise_raises_for_invalid_id(self):
        with pytest.raises(PaymentProviderStatusHistory.DoesNotExist):
            service.get_status_history_entry_or_raise("invalid")

    def test_get_latest_provider_status_history(self, provider):
        older = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=timezone.now() - timedelta(days=1),
        )

        assert (
            service.get_latest_provider_status_history(provider.pk) == newer
        )
        assert older != newer

    def test_get_latest_provider_status_history_returns_none_for_invalid_id(self):
        assert service.get_latest_provider_status_history("invalid") is None

    def test_get_latest_status_history_for_providers(
        self,
        provider,
        second_provider,
    ):
        first_history = PaymentProviderStatusHistoryFactory(
            provider=provider
        )
        second_history = PaymentProviderStatusHistoryFactory(
            provider=second_provider
        )
        excluded_history = PaymentProviderStatusHistoryFactory()

        results = service.get_latest_status_history_for_providers(
            [provider.pk, str(second_provider.pk), "invalid"]
        )

        assert set(results) == {first_history, second_history}
        assert excluded_history not in results

    def test_get_latest_status_history_for_providers_handles_empty_ids(self):
        assert not service.get_latest_status_history_for_providers([]).exists()

    def test_get_status_history_for_status(self, active_status):
        matching = PaymentProviderStatusHistoryFactory(
            new_status=active_status
        )
        PaymentProviderStatusHistoryFactory()

        assert list(
            service.get_status_history_for_status(active_status.pk)
        ) == [matching]

    def test_get_status_transitions_from(self):
        history = PaymentProviderStatusHistoryFactory()
        assert history.previous_status_id is not None

        results = service.get_status_transitions_from(
            history.previous_status_id
        )

        assert history in results

    def test_get_status_transitions_between(self):
        history = PaymentProviderStatusHistoryFactory()
        assert history.previous_status_id is not None

        results = service.get_status_transitions_between(
            history.previous_status_id,
            history.new_status_id,
        )

        assert history in results

    def test_get_initial_status_history(self):
        initial = PaymentProviderStatusHistoryFactory(initial=True)
        transition = PaymentProviderStatusHistoryFactory()

        results = service.get_initial_status_history()

        assert initial in results
        assert transition not in results

    def test_get_status_history_for_source_normalizes_source(self):
        history = PaymentProviderStatusHistoryFactory(source="monitor")

        assert history in service.get_status_history_for_source(" MONITOR ")

    def test_get_system_initiated_status_history(self):
        history = PaymentProviderStatusHistoryFactory(changed_by=None)

        assert history in service.get_system_initiated_status_history()

    def test_get_user_initiated_status_history_excludes_system_records(self):
        history = PaymentProviderStatusHistoryFactory(changed_by=None)

        assert history not in service.get_user_initiated_status_history()

    def test_get_status_history_changed_between(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)
        history = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now()
        )

        assert history in service.get_status_history_changed_between(
            start,
            end,
        )

    def test_get_status_history_changed_since(self):
        cutoff = timezone.now() - timedelta(hours=1)
        history = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now()
        )

        assert history in service.get_status_history_changed_since(cutoff)

    def test_get_status_history_changed_before(self):
        cutoff = timezone.now() + timedelta(hours=1)
        history = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now()
        )

        assert history in service.get_status_history_changed_before(cutoff)

    def test_get_recent_status_history_respects_limit(self):
        for _ in range(3):
            PaymentProviderStatusHistoryFactory()

        assert service.get_recent_status_history(limit=2).count() == 2

    def test_get_recent_status_history_returns_empty_for_nonpositive_limit(self):
        PaymentProviderStatusHistoryFactory()

        assert not service.get_recent_status_history(limit=0).exists()
        assert not service.get_recent_status_history(limit=-1).exists()

    def test_get_recent_status_history_for_provider_respects_limit(self, provider):
        for _ in range(3):
            PaymentProviderStatusHistoryFactory(provider=provider)

        assert (
            service.get_recent_status_history_for_provider(
                provider.pk,
                limit=2,
            ).count()
            == 2
        )

    def test_get_recent_status_history_for_provider_returns_empty_for_invalid_id(
        self,
    ):
        assert not service.get_recent_status_history_for_provider(
            "invalid"
        ).exists()


class TestStatusHistoryFilteringAndSearch:
    def test_filter_status_history_by_provider(self, provider):
        matching = PaymentProviderStatusHistoryFactory(provider=provider)
        PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(provider_id=provider.pk)

        assert list(results) == [matching]

    def test_filter_status_history_by_resulting_status(self, active_status):
        matching = PaymentProviderStatusHistoryFactory(
            new_status=active_status
        )
        PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(
            new_status_id=active_status.pk
        )

        assert matching in results

    def test_filter_status_history_by_previous_status(self):
        history = PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(
            previous_status_id=history.previous_status_id
        )

        assert history in results

    def test_filter_status_history_by_source(self):
        matching = PaymentProviderStatusHistoryFactory(source="monitor")
        PaymentProviderStatusHistoryFactory(source="administrator")

        results = service.filter_status_history(source=" MONITOR ")

        assert list(results) == [matching]

    def test_filter_status_history_for_initial_records(self):
        initial = PaymentProviderStatusHistoryFactory(initial=True)
        transition = PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(initial_only=True)

        assert initial in results
        assert transition not in results

    def test_filter_status_history_for_transition_records(self):
        initial = PaymentProviderStatusHistoryFactory(initial=True)
        transition = PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(initial_only=False)

        assert transition in results
        assert initial not in results

    def test_filter_status_history_for_system_initiated_records(self):
        system_history = PaymentProviderStatusHistoryFactory(changed_by=None)

        results = service.filter_status_history(system_initiated=True)

        assert system_history in results

    def test_filter_status_history_returns_empty_for_invalid_uuid(self):
        PaymentProviderStatusHistoryFactory()

        assert not service.filter_status_history(
            provider_id="invalid"
        ).exists()

    def test_filter_status_history_by_datetime_range(self):
        start = timezone.now() - timedelta(hours=1)
        end = timezone.now() + timedelta(hours=1)
        history = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now()
        )

        results = service.filter_status_history(
            changed_from=start,
            changed_to=end,
        )

        assert history in results

    def test_filter_status_history_returns_empty_for_reversed_range(self):
        PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(
            changed_from=timezone.now(),
            changed_to=timezone.now() - timedelta(days=1),
        )

        assert not results.exists()

    def test_filter_status_history_returns_empty_for_invalid_datetime(self):
        PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(changed_from="invalid")

        assert not results.exists()

    def test_filter_status_history_can_refine_supplied_queryset(self, provider):
        matching = PaymentProviderStatusHistoryFactory(provider=provider)
        other = PaymentProviderStatusHistoryFactory()

        results = service.filter_status_history(
            queryset=PaymentProviderStatusHistory.objects.filter(
                pk=matching.pk
            )
        )

        assert list(results) == [matching]
        assert other not in results

    def test_search_status_history_matches_provider_code(self):
        history = PaymentProviderStatusHistoryFactory()

        results = service.search_status_history(history.provider.code)

        assert history in results

    def test_search_status_history_matches_reason(self):
        history = PaymentProviderStatusHistoryFactory(
            reason="Scheduled maintenance completed"
        )

        results = service.search_status_history("maintenance")

        assert history in results

    def test_search_status_history_matches_source(self):
        history = PaymentProviderStatusHistoryFactory(
            source="automated-monitor"
        )

        results = service.search_status_history("AUTOMATED")

        assert history in results

    def test_search_status_history_matches_status_snapshot(self):
        history = PaymentProviderStatusHistoryFactory()

        results = service.search_status_history(history.new_status_code)

        assert history in results

    def test_search_status_history_returns_empty_for_blank_term(self):
        history = PaymentProviderStatusHistoryFactory()

        assert not service.search_status_history("  ").exists()
        assert history not in service.search_status_history("  ")

    def test_search_status_history_refines_supplied_queryset(self):
        matching = PaymentProviderStatusHistoryFactory(
            reason="Provider maintenance"
        )
        excluded = PaymentProviderStatusHistoryFactory(
            reason="Routine status update"
        )

        results = service.search_status_history(
            "maintenance",
            queryset=PaymentProviderStatusHistory.objects.filter(
                pk=matching.pk
            ),
        )

        assert list(results) == [matching]
        assert excluded not in results


class TestStatusHistoryStatistics:
    def test_get_provider_status_history_counts(self, provider):
        first_status = PaymentProviderStatusFactory(is_active=True)
        second_status = PaymentProviderStatusFactory(is_active=True)

        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=first_status,
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=first_status,
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=second_status,
        )

        results = list(
            service.get_provider_status_history_counts(provider.pk)
        )
        totals = {
            item["new_status_id"]: item["total"]
            for item in results
        }

        assert totals[first_status.pk] == 2
        assert totals[second_status.pk] == 1

    def test_get_provider_status_history_counts_returns_empty_for_invalid_id(
        self,
    ):
        assert not service.get_provider_status_history_counts(
            "invalid"
        ).exists()

    def test_get_status_history_source_counts(self, provider):
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="monitor",
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="monitor",
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="administrator",
        )

        results = list(
            service.get_status_history_source_counts(
                provider_id=provider.pk
            )
        )
        totals = {item["source"]: item["total"] for item in results}

        assert totals["monitor"] == 2
        assert totals["administrator"] == 1

    def test_get_status_history_source_counts_can_include_all_providers(
        self,
        provider,
        second_provider,
    ):
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            source="monitor",
        )
        PaymentProviderStatusHistoryFactory(
            provider=second_provider,
            source="monitor",
        )

        results = list(service.get_status_history_source_counts())

        assert any(
            item["source"] == "monitor" and item["total"] == 2
            for item in results
        )

    def test_get_status_history_source_counts_returns_empty_for_invalid_provider(
        self,
    ):
        assert not service.get_status_history_source_counts(
            provider_id="invalid"
        ).exists()

    def test_get_provider_status_history_count(self, provider):
        PaymentProviderStatusHistoryFactory(provider=provider)
        PaymentProviderStatusHistoryFactory(provider=provider)
        PaymentProviderStatusHistoryFactory()

        assert service.get_provider_status_history_count(provider.pk) == 2

    def test_get_provider_status_history_count_returns_zero_for_invalid_id(self):
        assert service.get_provider_status_history_count("invalid") == 0

    def test_get_status_change_count(self, provider, active_status):
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=active_status,
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=active_status,
        )
        PaymentProviderStatusHistoryFactory()

        assert service.get_status_change_count(
            provider_id=provider.pk,
            status_id=active_status.pk,
        ) == 2

    def test_get_status_change_count_supports_datetime_filters(self, provider):
        cutoff = timezone.now()
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=cutoff - timedelta(days=2),
        )
        recent = PaymentProviderStatusHistoryFactory(
            provider=provider,
            changed_at=cutoff + timedelta(minutes=1),
        )

        assert service.get_status_change_count(
            provider_id=provider.pk,
            changed_from=cutoff,
        ) == 1
        assert recent in service.filter_status_history(
            provider_id=provider.pk,
            changed_from=cutoff,
        )


class TestStatusHistoryExistenceAndMetadata:
    def test_provider_has_status_history_returns_true(self, provider):
        PaymentProviderStatusHistoryFactory(provider=provider)

        assert service.provider_has_status_history(provider.pk) is True

    def test_provider_has_status_history_returns_false_without_records(
        self,
        provider,
    ):
        assert service.provider_has_status_history(provider.pk) is False

    def test_provider_has_status_history_returns_false_for_invalid_id(self):
        assert service.provider_has_status_history("invalid") is False

    def test_provider_has_status_transition_returns_true(self, provider):
        history = PaymentProviderStatusHistoryFactory(provider=provider)

        assert service.provider_has_status_transition(
            provider.pk,
            history.previous_status_id,
            history.new_status_id,
        ) is True

    def test_provider_has_status_transition_returns_false_for_unrecorded_transition(
        self,
        provider,
    ):
        history = PaymentProviderStatusHistoryFactory(provider=provider)
        another_status = PaymentProviderStatusFactory(is_active=True)

        assert service.provider_has_status_transition(
            provider.pk,
            history.previous_status_id,
            another_status.pk,
        ) is False

    def test_provider_has_status_transition_returns_false_for_invalid_ids(
        self,
        provider,
    ):
        assert service.provider_has_status_transition(
            provider.pk,
            "invalid",
            uuid4(),
        ) is False

    def test_get_status_history_for_metadata_value(self, provider):
        matching = PaymentProviderStatusHistoryFactory(
            provider=provider,
            metadata={"environment": "sandbox"},
        )
        PaymentProviderStatusHistoryFactory(
            provider=provider,
            metadata={"environment": "production"},
        )

        results = service.get_status_history_for_metadata_value(
            "environment",
            "sandbox",
        )

        assert matching in results
        assert results.count() == 1

    def test_get_status_history_for_metadata_value_can_filter_provider(
        self,
        provider,
        second_provider,
    ):
        matching = PaymentProviderStatusHistoryFactory(
            provider=provider,
            metadata={"event": "health-check"},
        )
        PaymentProviderStatusHistoryFactory(
            provider=second_provider,
            metadata={"event": "health-check"},
        )

        results = service.get_status_history_for_metadata_value(
            "event",
            "health-check",
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_get_status_history_for_metadata_value_returns_empty_for_blank_key(
        self,
    ):
        PaymentProviderStatusHistoryFactory(
            metadata={"environment": "test"}
        )

        assert not service.get_status_history_for_metadata_value(
            " ",
            "test",
        ).exists()

    def test_get_status_history_for_metadata_value_returns_empty_for_invalid_provider(
        self,
    ):
        PaymentProviderStatusHistoryFactory(
            metadata={"environment": "test"}
        )

        assert not service.get_status_history_for_metadata_value(
            "environment",
            "test",
            provider_id="invalid",
        ).exists()