from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_history_factory import (
    PaymentProviderStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db


def get_status(status_value):
    definitions = {
        PaymentProviderStatus.StatusChoices.PENDING: ("pending", "Pending"),
        PaymentProviderStatus.StatusChoices.ACTIVE: ("active", "Active"),
        PaymentProviderStatus.StatusChoices.INACTIVE: ("inactive", "Inactive"),
        PaymentProviderStatus.StatusChoices.SUSPENDED: ("suspended", "Suspended"),
        PaymentProviderStatus.StatusChoices.DEGRADED: ("degraded", "Degraded"),
        PaymentProviderStatus.StatusChoices.MAINTENANCE: (
            "maintenance",
            "Maintenance",
        ),
        PaymentProviderStatus.StatusChoices.UNAVAILABLE: (
            "unavailable",
            "Unavailable",
        ),
    }

    code, name = definitions[status_value]

    status, _ = PaymentProviderStatus.objects.get_or_create(
        status=status_value,
        defaults={
            "code": code,
            "name": name,
            "is_active": True,
            "is_system": True,
            "is_available": status_value
            == PaymentProviderStatus.StatusChoices.ACTIVE,
            "is_terminal": False,
        },
    )

    return status


class TestPaymentProviderStatusHistoryFactory:
    def test_factory_creates_valid_history_record(self):
        history = PaymentProviderStatusHistoryFactory()

        assert isinstance(history, PaymentProviderStatusHistory)
        assert history.pk is not None
        assert history.provider is not None
        assert history.previous_status is not None
        assert history.new_status is not None
        assert history.previous_status != history.new_status
        assert history.new_status_code == history.new_status.code
        assert history.new_status_name == history.new_status.name
        assert history.previous_status_code == history.previous_status.code
        assert history.previous_status_name == history.previous_status.name

    def test_factory_supports_initial_status_trait(self):
        history = PaymentProviderStatusHistoryFactory(initial_status=True)

        assert history.previous_status is None
        assert history.previous_status_code == ""
        assert history.previous_status_name == ""
        assert history.new_status is not None

    def test_factory_supports_transition_traits(self):
        traits = (
            "inactive_transition",
            "suspended_transition",
            "degraded_transition",
            "maintenance_transition",
            "unavailable_transition",
        )

        for trait in traits:
            history = PaymentProviderStatusHistoryFactory(**{trait: True})

            assert history.previous_status is not None
            assert history.new_status is not None
            assert history.previous_status != history.new_status

    def test_factory_supports_source_traits(self):
        admin_history = PaymentProviderStatusHistoryFactory(from_admin=True)
        monitor_history = PaymentProviderStatusHistoryFactory(from_monitor=True)
        integration_history = PaymentProviderStatusHistoryFactory(
            from_integration=True
        )

        assert admin_history.source == "admin"
        assert monitor_history.source == "monitor"
        assert integration_history.source == "integration"

    def test_factory_supports_metadata_trait(self):
        history = PaymentProviderStatusHistoryFactory(with_metadata=True)

        assert history.metadata["event_id"] == "status-change-event"
        assert history.metadata["environment"] == "production"
        assert history.metadata["automated"] is True


class TestPaymentProviderStatusHistoryCreation:
    def test_creates_history_with_required_fields(self):
        provider = PaymentProviderFactory()
        previous_status = get_status(PaymentProviderStatus.StatusChoices.PENDING)
        new_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistory.objects.create(
            provider=provider,
            previous_status=previous_status,
            new_status=new_status,
        )

        assert history.provider == provider
        assert history.previous_status == previous_status
        assert history.new_status == new_status
        assert history.previous_status_code == previous_status.code
        assert history.previous_status_name == previous_status.name
        assert history.new_status_code == new_status.code
        assert history.new_status_name == new_status.name

    def test_creates_initial_status_history_without_previous_status(self):
        provider = PaymentProviderFactory()
        new_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistory.objects.create(
            provider=provider,
            new_status=new_status,
        )

        assert history.previous_status is None
        assert history.previous_status_code == ""
        assert history.previous_status_name == ""
        assert history.new_status_code == new_status.code
        assert history.new_status_name == new_status.name

    def test_generates_uuid_primary_key(self):
        history = PaymentProviderStatusHistoryFactory()

        assert history.pk is not None
        assert len(str(history.pk)) == 36

    def test_sets_changed_at_by_default(self):
        before_creation = timezone.now()
        history = PaymentProviderStatusHistoryFactory()
        after_creation = timezone.now()

        assert before_creation <= history.changed_at <= after_creation

    def test_sets_created_at_automatically(self):
        history = PaymentProviderStatusHistoryFactory()

        assert history.created_at is not None

    def test_uses_empty_metadata_by_default(self):
        history = PaymentProviderStatusHistoryFactory(metadata={})

        assert history.metadata == {}

    def test_accepts_custom_metadata(self):
        metadata = {
            "incident_id": "incident-123",
            "automated": True,
            "details": {"component": "payment-api"},
        }

        history = PaymentProviderStatusHistoryFactory(metadata=metadata)

        assert history.metadata == metadata

    def test_accepts_optional_reason_and_source_as_blank(self):
        history = PaymentProviderStatusHistoryFactory(
            reason="",
            source="",
        )

        assert history.reason == ""
        assert history.source == ""

    def test_accepts_custom_changed_at(self):
        changed_at = timezone.now() - timedelta(days=2)

        history = PaymentProviderStatusHistoryFactory(changed_at=changed_at)

        assert history.changed_at == changed_at


class TestPaymentProviderStatusHistorySnapshots:
    def test_populates_new_status_snapshots_when_blank(self):
        new_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistoryFactory(
            new_status=new_status,
            new_status_code="",
            new_status_name="",
        )

        assert history.new_status_code == new_status.code
        assert history.new_status_name == new_status.name

    def test_preserves_explicit_new_status_snapshots(self):
        new_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistoryFactory(
            new_status=new_status,
            new_status_code="historical-active",
            new_status_name="Historical Active",
        )

        assert history.new_status_code == "historical-active"
        assert history.new_status_name == "Historical Active"

    def test_populates_previous_status_snapshots_when_blank(self):
        previous_status = get_status(PaymentProviderStatus.StatusChoices.PENDING)

        history = PaymentProviderStatusHistoryFactory(
            previous_status=previous_status,
            previous_status_code="",
            previous_status_name="",
        )

        assert history.previous_status_code == previous_status.code
        assert history.previous_status_name == previous_status.name

    def test_preserves_explicit_previous_status_snapshots(self):
        previous_status = get_status(PaymentProviderStatus.StatusChoices.PENDING)

        history = PaymentProviderStatusHistoryFactory(
            previous_status=previous_status,
            previous_status_code="historical-pending",
            previous_status_name="Historical Pending",
        )

        assert history.previous_status_code == "historical-pending"
        assert history.previous_status_name == "Historical Pending"

    def test_snapshots_remain_unchanged_after_status_rename(self):
        history = PaymentProviderStatusHistoryFactory()
        original_code = history.new_status_code
        original_name = history.new_status_name

        history.new_status.code = "renamed-status"
        history.new_status.name = "Renamed Status"
        history.new_status.save()

        history.refresh_from_db()

        assert history.new_status_code == original_code
        assert history.new_status_name == original_name


class TestPaymentProviderStatusHistoryValidation:
    def test_rejects_same_previous_and_new_status(self):
        status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistory(
            provider=PaymentProviderFactory(),
            previous_status=status,
            new_status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            history.save()

        assert "new_status" in exc_info.value.message_dict

    def test_rejects_previous_snapshots_without_previous_status(self):
        new_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistory(
            provider=PaymentProviderFactory(),
            previous_status=None,
            new_status=new_status,
            previous_status_code="pending",
            previous_status_name="Pending",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.save()

        assert "previous_status" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        history = PaymentProviderStatusHistoryFactory.build(
            metadata=["invalid", "metadata"]
        )

        with pytest.raises(ValidationError) as exc_info:
            history.save()

        assert "metadata" in exc_info.value.message_dict

    def test_normalizes_source_to_lowercase(self):
        history = PaymentProviderStatusHistoryFactory(source="  ADMIN  ")

        assert history.source == "admin"

    def test_normalizes_source_during_full_clean(self):
        history = PaymentProviderStatusHistoryFactory.build(source="  MONITOR  ")

        history.full_clean()

        assert history.source == "monitor"

    def test_rejects_empty_new_status_code_at_database_level(self):
        history = PaymentProviderStatusHistoryFactory.build(
            new_status_code=""
        )

        with pytest.raises(ValidationError):
            history.save()

    def test_rejects_empty_new_status_name_at_database_level(self):
        history = PaymentProviderStatusHistoryFactory.build(
            new_status_name=""
        )

        with pytest.raises(ValidationError):
            history.save()

    def test_metadata_none_is_normalized_to_empty_dictionary(self):
        history = PaymentProviderStatusHistory(
            provider=PaymentProviderFactory(),
            new_status=get_status(PaymentProviderStatus.StatusChoices.ACTIVE),
            metadata=None,
        )

        history.save()

        assert history.metadata == {}


class TestPaymentProviderStatusHistoryStringRepresentation:
    def test_string_representation_for_status_transition(self):
        history = PaymentProviderStatusHistoryFactory()

        expected = (
            f"{history.provider} "
            f"({history.previous_status_name} → {history.new_status_name})"
        )

        assert str(history) == expected

    def test_string_representation_for_initial_status(self):
        history = PaymentProviderStatusHistoryFactory(initial_status=True)

        expected = (
            f"{history.provider} "
            f"(Initial status: {history.new_status_name})"
        )

        assert str(history) == expected

    def test_string_representation_uses_status_objects_when_snapshot_blank(self):
        history = PaymentProviderStatusHistoryFactory()
        history.previous_status_name = ""
        history.new_status_name = ""

        expected = (
            f"{history.provider} "
            f"({history.previous_status} → {history.new_status})"
        )

        assert str(history) == expected


class TestPaymentProviderStatusHistoryRelationships:
    def test_provider_reverse_relationship(self):
        history = PaymentProviderStatusHistoryFactory()

        assert history in history.provider.status_history.all()

    def test_previous_status_reverse_relationship(self):
        history = PaymentProviderStatusHistoryFactory()

        assert history in history.previous_status.previous_status_history.all()

    def test_new_status_reverse_relationship(self):
        history = PaymentProviderStatusHistoryFactory()

        assert history in history.new_status.new_status_history.all()

    def test_provider_deletion_cascades_to_history(self):
        history = PaymentProviderStatusHistoryFactory()
        history_id = history.pk
        provider = history.provider

        provider.delete()

        assert not PaymentProviderStatusHistory.objects.filter(
            pk=history_id
        ).exists()

    def test_previous_status_deletion_is_protected(self):
        history = PaymentProviderStatusHistoryFactory()
        previous_status = history.previous_status

        with pytest.raises(ProtectedError):
            previous_status.delete()

    def test_new_status_deletion_is_protected(self):
        history = PaymentProviderStatusHistoryFactory()
        new_status = history.new_status

        with pytest.raises(ProtectedError):
            new_status.delete()


class TestPaymentProviderStatusHistoryOrderingAndIndexes:
    def test_default_ordering_is_newest_changed_at_first(self):
        older = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=2)
        )
        newer = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=1)
        )

        records = list(PaymentProviderStatusHistory.objects.all())

        assert records.index(newer) < records.index(older)

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderStatusHistory._meta.indexes
        }

        assert {
            "ppsh_provider_changed_idx",
            "ppsh_provider_status_idx",
            "ppsh_status_changed_idx",
            "ppsh_source_changed_idx",
            "ppsh_user_changed_idx",
        }.issubset(index_names)

    def test_model_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderStatusHistory._meta.constraints
        }

        assert {
            "ppsh_new_status_code_not_empty",
            "ppsh_new_status_name_not_empty",
            "ppsh_status_must_change",
            "ppsh_initial_previous_code_empty",
            "ppsh_initial_previous_name_empty",
        }.issubset(constraint_names)


class TestPaymentProviderStatusHistoryPersistence:
    def test_updates_reason_and_metadata(self):
        history = PaymentProviderStatusHistoryFactory()

        history.reason = "Provider recovered after maintenance."
        history.metadata = {"resolution": "automated"}
        history.save()

        history.refresh_from_db()

        assert history.reason == "Provider recovered after maintenance."
        assert history.metadata == {"resolution": "automated"}

    def test_updates_status_transition(self):
        history = PaymentProviderStatusHistoryFactory()
        previous_status = get_status(PaymentProviderStatus.StatusChoices.INACTIVE)
        new_status = get_status(PaymentProviderStatus.StatusChoices.SUSPENDED)

        history.previous_status = previous_status
        history.new_status = new_status
        history.previous_status_code = ""
        history.previous_status_name = ""
        history.new_status_code = ""
        history.new_status_name = ""
        history.save()

        history.refresh_from_db()

        assert history.previous_status == previous_status
        assert history.new_status == new_status
        assert history.previous_status_code == previous_status.code
        assert history.previous_status_name == previous_status.name
        assert history.new_status_code == new_status.code
        assert history.new_status_name == new_status.name

    def test_can_query_history_by_provider_and_status(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()
        active_status = get_status(PaymentProviderStatus.StatusChoices.ACTIVE)

        history = PaymentProviderStatusHistoryFactory(
            provider=provider,
            new_status=active_status,
        )
        PaymentProviderStatusHistoryFactory(provider=other_provider)

        records = PaymentProviderStatusHistory.objects.filter(
            provider=provider,
            new_status=active_status,
        )

        assert list(records) == [history]

    def test_can_query_history_by_source(self):
        history = PaymentProviderStatusHistoryFactory(source="monitor")

        assert PaymentProviderStatusHistory.objects.filter(
            source="monitor"
        ).filter(pk=history.pk).exists()

    def test_can_query_history_by_changed_at_range(self):
        start = timezone.now() - timedelta(days=3)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=2)
        )
        PaymentProviderStatusHistoryFactory(
            changed_at=timezone.now() - timedelta(days=5)
        )

        records = PaymentProviderStatusHistory.objects.filter(
            changed_at__range=(start, end)
        )

        assert matching in records


from django.db.models.deletion import ProtectedError