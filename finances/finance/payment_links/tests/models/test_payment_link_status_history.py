import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_status_history_factory import (
    PaymentLinkStatusHistoryFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkStatusHistoryFactory:
    def test_factory_creates_valid_status_history(self):
        history = PaymentLinkStatusHistoryFactory()

        assert history.pk is not None
        assert history.payment_link_id is not None
        assert history.previous_status == PaymentLink.Status.DRAFT
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.USER
        assert isinstance(history.changed_by_id, uuid.UUID)
        assert isinstance(history.metadata, dict)

    def test_factory_supports_initial_status_trait(self):
        history = PaymentLinkStatusHistoryFactory(initial_status=True)

        assert history.previous_status is None
        assert history.new_status == PaymentLink.Status.ACTIVE
        assert history.is_initial_status is True

    def test_factory_supports_system_change_trait(self):
        history = PaymentLinkStatusHistoryFactory(system_change=True)

        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.SYSTEM
        assert history.changed_by_id is None

    def test_factory_supports_transition_traits(self):
        history = PaymentLinkStatusHistoryFactory(pause=True)

        assert history.previous_status == PaymentLink.Status.ACTIVE
        assert history.new_status == PaymentLink.Status.PAUSED

    def test_factory_supports_metadata_trait(self):
        history = PaymentLinkStatusHistoryFactory(with_metadata=True)

        assert history.metadata["source"] == "payment_link_service"
        assert "request_id" in history.metadata

    def test_factory_supports_historical_trait(self):
        history = PaymentLinkStatusHistoryFactory(historical=True)

        assert history.changed_at < timezone.now() - timedelta(days=29)


class TestPaymentLinkStatusHistoryFields:
    def test_model_uses_expected_database_table(self):
        assert PaymentLinkStatusHistory._meta.db_table == (
            "finance_payment_link_status_history"
        )

    def test_model_has_expected_verbose_names(self):
        assert PaymentLinkStatusHistory._meta.verbose_name == (
            "Payment Link Status History"
        )
        assert PaymentLinkStatusHistory._meta.verbose_name_plural == (
            "Payment Link Status History"
        )

    def test_model_uses_expected_ordering(self):
        assert PaymentLinkStatusHistory._meta.ordering == [
            "-changed_at",
            "-pk",
        ]

    def test_primary_key_is_big_auto_field(self):
        field = PaymentLinkStatusHistory._meta.get_field("id")

        assert field.primary_key is True
        assert field.get_internal_type() == "BigAutoField"

    def test_payment_link_relationship_uses_expected_configuration(self):
        field = PaymentLinkStatusHistory._meta.get_field("payment_link")

        assert field.remote_field.model is PaymentLink
        assert field.remote_field.related_name == "status_history"
        assert field.remote_field.on_delete is not None
        assert field.db_index is True

    def test_previous_status_allows_null_and_blank(self):
        field = PaymentLinkStatusHistory._meta.get_field("previous_status")

        assert field.null is True
        assert field.blank is True
        assert field.max_length == 20

    def test_status_fields_use_payment_link_status_choices(self):
        previous_status_field = PaymentLinkStatusHistory._meta.get_field(
            "previous_status"
        )
        new_status_field = PaymentLinkStatusHistory._meta.get_field(
            "new_status"
        )

        assert previous_status_field.choices == PaymentLink.Status.choices
        assert new_status_field.choices == PaymentLink.Status.choices

    def test_changed_by_id_is_nullable_indexed_uuid_field(self):
        field = PaymentLinkStatusHistory._meta.get_field("changed_by_id")

        assert field.get_internal_type() == "UUIDField"
        assert field.null is True
        assert field.blank is True
        assert field.db_index is True

    def test_change_source_uses_expected_choices_and_default(self):
        field = PaymentLinkStatusHistory._meta.get_field("change_source")

        assert field.choices == PaymentLinkStatusHistory.ChangeSource.choices
        assert field.default == PaymentLinkStatusHistory.ChangeSource.USER
        assert field.max_length == 20
        assert field.db_index is True

    def test_reason_is_optional_text_field(self):
        field = PaymentLinkStatusHistory._meta.get_field("reason")

        assert field.get_internal_type() == "TextField"
        assert field.blank is True
        assert field.default == ""

    def test_metadata_defaults_to_dictionary(self):
        field = PaymentLinkStatusHistory._meta.get_field("metadata")

        assert field.get_internal_type() == "JSONField"
        assert field.default is dict
        assert field.blank is True

    def test_changed_at_defaults_to_timezone_now(self):
        field = PaymentLinkStatusHistory._meta.get_field("changed_at")

        assert field.default is timezone.now
        assert field.db_index is True

    def test_created_at_is_auto_created_and_indexed(self):
        field = PaymentLinkStatusHistory._meta.get_field("created_at")

        assert field.auto_now_add is True
        assert field.db_index is True


class TestPaymentLinkStatusHistoryCreation:
    def test_creates_status_history_record(self):
        history = PaymentLinkStatusHistoryFactory()

        stored = PaymentLinkStatusHistory.objects.get(pk=history.pk)

        assert stored.payment_link == history.payment_link
        assert stored.previous_status == PaymentLink.Status.DRAFT
        assert stored.new_status == PaymentLink.Status.ACTIVE

    def test_creates_initial_status_record(self):
        history = PaymentLinkStatusHistoryFactory(initial_status=True)

        assert history.previous_status is None
        assert history.new_status == PaymentLink.Status.ACTIVE

    def test_creates_record_with_optional_actor(self):
        history = PaymentLinkStatusHistoryFactory(changed_by_id=None)

        assert history.changed_by_id is None

    def test_creates_record_with_reason(self):
        reason = "Payment link activated after approval."

        history = PaymentLinkStatusHistoryFactory(reason=reason)

        assert history.reason == reason

    def test_creates_record_with_metadata(self):
        metadata = {
            "request_id": str(uuid.uuid4()),
            "source": "admin_dashboard",
            "details": {"approved": True},
        }

        history = PaymentLinkStatusHistoryFactory(metadata=metadata)

        assert history.metadata == metadata

    def test_creates_record_with_each_change_source(self):
        for source, _label in PaymentLinkStatusHistory.ChangeSource.choices:
            history = PaymentLinkStatusHistoryFactory(change_source=source)

            assert history.change_source == source

    def test_creates_record_with_each_payment_link_status(self):
        statuses = [status.value for status in PaymentLink.Status]

        for index, new_status in enumerate(statuses):
            previous_status = statuses[(index + 1) % len(statuses)]

            history = PaymentLinkStatusHistoryFactory(
                previous_status=previous_status,
                new_status=new_status,
            )

            assert history.new_status == new_status
            assert history.previous_status == previous_status

    def test_created_at_is_populated_on_save(self):
        history = PaymentLinkStatusHistoryFactory()

        assert history.created_at is not None

    def test_changed_at_can_be_set_explicitly(self):
        changed_at = timezone.now() - timedelta(days=5)

        history = PaymentLinkStatusHistoryFactory(changed_at=changed_at)

        assert history.changed_at == changed_at

    def test_metadata_defaults_to_a_separate_dictionary_per_instance(self):
        first = PaymentLinkStatusHistoryFactory()
        second = PaymentLinkStatusHistoryFactory()

        first.metadata["changed"] = True

        assert "changed" not in second.metadata


class TestPaymentLinkStatusHistoryStringRepresentation:
    def test_string_representation_includes_payment_link_and_transition(self):
        history = PaymentLinkStatusHistoryFactory(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert str(history) == (
            f"{history.payment_link.name}: draft → active"
        )

    def test_initial_status_string_uses_initial_label(self):
        history = PaymentLinkStatusHistoryFactory(
            initial_status=True,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert str(history) == (
            f"{history.payment_link.name}: initial → active"
        )


class TestPaymentLinkStatusHistoryProperties:
    def test_initial_status_property_is_true_when_previous_status_is_null(self):
        history = PaymentLinkStatusHistoryFactory(initial_status=True)

        assert history.is_initial_status is True

    def test_initial_status_property_is_false_for_regular_transition(self):
        history = PaymentLinkStatusHistoryFactory()

        assert history.is_initial_status is False

    def test_is_status_change_is_true_for_different_statuses(self):
        history = PaymentLinkStatusHistoryFactory(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert history.is_status_change is True

    def test_is_status_change_is_false_for_initial_status(self):
        history = PaymentLinkStatusHistoryFactory(initial_status=True)

        assert history.is_status_change is False

    def test_duration_since_transition_returns_elapsed_duration(self):
        changed_at = timezone.now() - timedelta(minutes=10)
        history = PaymentLinkStatusHistoryFactory(changed_at=changed_at)

        duration = history.duration_since_transition

        assert duration >= timedelta(minutes=10)
        assert duration < timedelta(minutes=11)


class TestPaymentLinkStatusHistoryValidation:
    def test_clean_accepts_valid_status_transition(self):
        history = PaymentLinkStatusHistoryFactory.build()

        history.full_clean()

    def test_clean_accepts_initial_status_transition(self):
        history = PaymentLinkStatusHistoryFactory.build(
            initial_status=True,
        )

        history.full_clean()

    def test_clean_rejects_invalid_previous_status(self):
        history = PaymentLinkStatusHistoryFactory.build(
            previous_status="invalid_status",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "previous_status" in exc_info.value.message_dict

    def test_clean_rejects_invalid_new_status(self):
        history = PaymentLinkStatusHistoryFactory.build(
            new_status="invalid_status",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "new_status" in exc_info.value.message_dict

    def test_clean_rejects_identical_previous_and_new_status(self):
        history = PaymentLinkStatusHistoryFactory.build(
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "new_status" in exc_info.value.message_dict

    def test_clean_rejects_invalid_change_source(self):
        history = PaymentLinkStatusHistoryFactory.build(
            change_source="invalid_source",
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "change_source" in exc_info.value.message_dict

    def test_clean_rejects_non_dictionary_metadata(self):
        history = PaymentLinkStatusHistoryFactory.build(
            metadata=["not", "a", "dictionary"],
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_rejects_missing_changed_at(self):
        history = PaymentLinkStatusHistoryFactory.build(
            changed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "changed_at" in exc_info.value.message_dict

    def test_clean_rejects_missing_payment_link(self):
        history = PaymentLinkStatusHistoryFactory.build(
            payment_link=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            history.clean()

        assert "payment_link" in exc_info.value.message_dict

    def test_full_clean_rejects_invalid_status_choice(self):
        history = PaymentLinkStatusHistoryFactory.build(
            new_status="invalid_status",
        )

        with pytest.raises(ValidationError):
            history.full_clean()

    def test_full_clean_rejects_invalid_change_source_choice(self):
        history = PaymentLinkStatusHistoryFactory.build(
            change_source="invalid_source",
        )

        with pytest.raises(ValidationError):
            history.full_clean()


class TestPaymentLinkStatusHistoryRecordTransition:
    def test_record_transition_uses_payment_link_current_status(self):
        payment_link = PaymentLinkFactory(status=PaymentLink.Status.ACTIVE)

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.PAUSED,
        )

        assert history.payment_link is payment_link
        assert history.previous_status == PaymentLink.Status.ACTIVE
        assert history.new_status == PaymentLink.Status.PAUSED
        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.USER

    def test_record_transition_accepts_actor(self):
        payment_link = PaymentLinkFactory()
        actor_id = uuid.uuid4()

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
            changed_by_id=actor_id,
        )

        assert history.changed_by_id == actor_id

    def test_record_transition_accepts_change_source(self):
        payment_link = PaymentLinkFactory()

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM,
        )

        assert history.change_source == PaymentLinkStatusHistory.ChangeSource.SYSTEM

    def test_record_transition_accepts_reason_and_metadata(self):
        payment_link = PaymentLinkFactory()
        metadata = {"event": "activation"}

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
            reason="Approved by the organization.",
            metadata=metadata,
        )

        assert history.reason == "Approved by the organization."
        assert history.metadata == metadata

    def test_record_transition_accepts_custom_timestamp(self):
        payment_link = PaymentLinkFactory()
        changed_at = timezone.now() - timedelta(hours=2)

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
            changed_at=changed_at,
        )

        assert history.changed_at == changed_at

    def test_record_transition_defaults_metadata_to_dictionary(self):
        payment_link = PaymentLinkFactory()

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert history.metadata == {}

    def test_record_transition_defaults_timestamp(self):
        payment_link = PaymentLinkFactory()

        before = timezone.now()
        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
        )
        after = timezone.now()

        assert before <= history.changed_at <= after

    def test_record_transition_does_not_persist_record(self):
        payment_link = PaymentLinkFactory()

        history = PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
        )

        assert history.pk is None
        assert not PaymentLinkStatusHistory.objects.filter(
            payment_link=payment_link
        ).exists()

    def test_record_transition_does_not_change_payment_link_status(self):
        payment_link = PaymentLinkFactory(status=PaymentLink.Status.DRAFT)

        PaymentLinkStatusHistory.record_transition(
            payment_link=payment_link,
            new_status=PaymentLink.Status.ACTIVE,
        )

        payment_link.refresh_from_db()

        assert payment_link.status == PaymentLink.Status.DRAFT


class TestPaymentLinkStatusHistoryDatabaseConstraints:
    def test_database_rejects_invalid_previous_status(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkStatusHistory.objects.create(
                    payment_link=payment_link,
                    previous_status="invalid_status",
                    new_status=PaymentLink.Status.ACTIVE,
                )

    def test_database_rejects_invalid_new_status(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkStatusHistory.objects.create(
                    payment_link=payment_link,
                    previous_status=PaymentLink.Status.DRAFT,
                    new_status="invalid_status",
                )

    def test_database_rejects_identical_transition_statuses(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkStatusHistory.objects.create(
                    payment_link=payment_link,
                    previous_status=PaymentLink.Status.ACTIVE,
                    new_status=PaymentLink.Status.ACTIVE,
                )

    def test_database_rejects_invalid_change_source(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkStatusHistory.objects.create(
                    payment_link=payment_link,
                    previous_status=PaymentLink.Status.DRAFT,
                    new_status=PaymentLink.Status.ACTIVE,
                    change_source="invalid_source",
                )

    def test_database_allows_null_previous_status(self):
        history = PaymentLinkStatusHistoryFactory(initial_status=True)

        assert history.previous_status is None
        assert PaymentLinkStatusHistory.objects.filter(
            pk=history.pk,
            previous_status__isnull=True,
        ).exists()

    def test_deleting_payment_link_cascades_to_status_history(self):
        payment_link = PaymentLinkFactory()
        history = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
        )
        history_id = history.pk

        payment_link.delete()

        assert not PaymentLinkStatusHistory.objects.filter(
            pk=history_id
        ).exists()


class TestPaymentLinkStatusHistoryOrderingAndRelations:
    def test_payment_link_exposes_status_history_related_manager(self):
        payment_link = PaymentLinkFactory()

        history = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
        )

        assert payment_link.status_history.get(pk=history.pk) == history

    def test_records_are_ordered_by_changed_at_descending(self):
        payment_link = PaymentLinkFactory()
        earlier = timezone.now() - timedelta(hours=2)
        later = timezone.now() - timedelta(hours=1)

        older_history = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
            changed_at=earlier,
        )
        newer_history = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
            changed_at=later,
        )

        records = list(
            PaymentLinkStatusHistory.objects.filter(
                payment_link=payment_link,
            )
        )

        assert records == [newer_history, older_history]

    def test_multiple_transitions_can_be_recorded_for_same_payment_link(self):
        payment_link = PaymentLinkFactory()

        first = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )
        second = PaymentLinkStatusHistoryFactory(
            payment_link=payment_link,
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        assert payment_link.status_history.count() == 2
        assert set(payment_link.status_history.all()) == {first, second}


class TestPaymentLinkStatusHistoryIndexesAndConstraints:
    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentLinkStatusHistory._meta.indexes
        }

        assert index_names == {
            "pl_status_hist_link_date_idx",
            "pl_status_hist_status_idx",
            "pl_status_hist_actor_idx",
            "pl_status_hist_source_idx",
        }

    def test_expected_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkStatusHistory._meta.constraints
        }

        assert constraint_names == {
            "pl_status_hist_prev_valid",
            "pl_status_hist_new_valid",
            "pl_status_hist_transition_diff",
            "pl_status_hist_source_valid",
        }