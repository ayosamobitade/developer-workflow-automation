from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)
from core.finance.wallets.tests.factories.wallet_deletion_log_factory import (
WalletDeletionLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletDeletionLogFactory:
def test_factory_creates_valid_record(self):
log = WalletDeletionLogFactory()

    assert isinstance(log, WalletDeletionLog)
    assert log.pk is not None
    assert isinstance(log.pk, uuid.UUID)
    assert log.deletion_reference
    assert log.reason
    assert log.status == WalletDeletionLog.Status.REQUESTED
    assert log.outcome == WalletDeletionLog.Outcome.PENDING

def test_factory_generates_unique_deletion_references(self):
    first = WalletDeletionLogFactory()
    second = WalletDeletionLogFactory()

    assert first.deletion_reference != second.deletion_reference

def test_factory_uses_independent_json_defaults(self):
    first = WalletDeletionLogFactory()
    second = WalletDeletionLogFactory()

    first.metadata["changed"] = True
    first.deleted_components.append("transactions")

    assert "changed" not in second.metadata
    assert second.deleted_components == []

def test_factory_can_create_completed_record(self):
    log = WalletDeletionLogFactory(completed=True)

    assert log.status == WalletDeletionLog.Status.COMPLETED
    assert log.outcome == WalletDeletionLog.Outcome.SUCCESS
    assert log.started_at is not None
    assert log.completed_at is not None
    assert log.completed_at >= log.started_at
    assert (
        log.data_disposition
        == WalletDeletionLog.DataDisposition.ARCHIVED
    )

def test_factory_can_create_approved_record(self):
    log = WalletDeletionLogFactory(approved=True)

    assert log.status == WalletDeletionLog.Status.APPROVED
    assert log.approved_at is not None
    assert log.approved_at >= log.requested_at

class TestWalletDeletionLogFields:
def test_primary_key_is_uuid(self):
log = WalletDeletionLogFactory()

    assert isinstance(log.pk, uuid.UUID)
    assert log._meta.pk.name == "id"

def test_database_table(self):
    assert WalletDeletionLog._meta.db_table == "wallet_deletion_logs"

def test_model_verbose_names(self):
    assert WalletDeletionLog._meta.verbose_name == "Wallet deletion log"
    assert (
        WalletDeletionLog._meta.verbose_name_plural
        == "Wallet deletion logs"
    )

def test_default_ordering(self):
    assert WalletDeletionLog._meta.ordering == (
        "-requested_at",
        "-recorded_at",
    )

def test_nullable_relationships(self):
    for field_name in ("wallet", "actor", "approved_by"):
        field = WalletDeletionLog._meta.get_field(field_name)
        assert field.null is True
        assert field.blank is True

def test_relationship_on_delete_is_set_null(self):
    for field_name in ("wallet", "actor", "approved_by"):
        field = WalletDeletionLog._meta.get_field(field_name)
        assert field.remote_field.on_delete.__name__ == "SET_NULL"

def test_relationship_related_names(self):
    assert (
        WalletDeletionLog._meta.get_field("wallet")
        .remote_field.related_name
        == "deletion_logs"
    )
    assert (
        WalletDeletionLog._meta.get_field("actor")
        .remote_field.related_name
        == "wallet_deletion_logs"
    )
    assert (
        WalletDeletionLog._meta.get_field("approved_by")
        .remote_field.related_name
        == "approved_wallet_deletions"
    )

def test_required_fields(self):
    for field_name in ("deletion_reference", "deletion_type", "reason"):
        field = WalletDeletionLog._meta.get_field(field_name)
        assert field.blank is False

def test_deletion_reference_is_unique(self):
    field = WalletDeletionLog._meta.get_field("deletion_reference")
    assert field.unique is True

def test_choice_fields_have_expected_choices(self):
    expected = {
        "deletion_type": WalletDeletionLog.DeletionType,
        "deletion_scope": WalletDeletionLog.DeletionScope,
        "deletion_method": WalletDeletionLog.DeletionMethod,
        "status": WalletDeletionLog.Status,
        "outcome": WalletDeletionLog.Outcome,
        "data_disposition": WalletDeletionLog.DataDisposition,
        "severity": WalletDeletionLog.Severity,
    }

    for field_name, choices_class in expected.items():
        field = WalletDeletionLog._meta.get_field(field_name)
        assert field.choices == choices_class.choices

def test_default_values(self):
    log = WalletDeletionLogFactory()

    assert log.deletion_scope == WalletDeletionLog.DeletionScope.WALLET
    assert (
        log.deletion_method
        == WalletDeletionLog.DeletionMethod.SOFT_DELETE
    )
    assert log.status == WalletDeletionLog.Status.REQUESTED
    assert log.outcome == WalletDeletionLog.Outcome.PENDING
    assert (
        log.data_disposition
        == WalletDeletionLog.DataDisposition.UNKNOWN
    )
    assert log.severity == WalletDeletionLog.Severity.INFO
    assert log.is_permanent is False
    assert log.requires_approval is False
    assert log.legal_hold_applied is False

def test_json_field_defaults(self):
    log = WalletDeletionLogFactory()

    assert log.deleted_components == []
    assert log.retained_components == []
    assert log.failed_components == []
    assert log.metadata == {}

def test_timestamps_are_populated_on_save(self):
    log = WalletDeletionLogFactory()

    assert log.requested_at is not None
    assert log.recorded_at is not None
    assert log.updated_at is not None

def test_optional_timestamps_default_to_none(self):
    log = WalletDeletionLogFactory()

    assert log.approved_at is None
    assert log.started_at is None
    assert log.completed_at is None
    assert log.anonymized_at is None
    assert log.purged_at is None
    assert log.cancelled_at is None
    assert log.retention_until is None

class TestWalletDeletionLogValidation:
def test_valid_record_passes_full_clean(self):
log = WalletDeletionLogFactory.build()

    log.full_clean()

@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("deletion_reference", ""),
        ("deletion_reference", "   "),
        ("deletion_reference", " reference "),
        ("reason", ""),
        ("reason", "   "),
        ("wallet_reference", " wallet-reference "),
        ("wallet_identifier", " wallet-identifier "),
    ],
)
def test_required_and_trimmed_values_are_validated(
    self,
    field_name,
    value,
):
    log = WalletDeletionLogFactory.build()
    setattr(log, field_name, value)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("wallet_snapshot", "invalid"),
        ("wallet_snapshot", 42),
        ("related_data_snapshot", "invalid"),
        ("related_data_snapshot", 42),
        ("metadata", "invalid"),
        ("metadata", 42),
    ],
)
def test_snapshot_and_metadata_must_be_json_objects_or_arrays(
    self,
    field_name,
    value,
):
    log = WalletDeletionLogFactory.build()
    setattr(log, field_name, value)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    [
        "deleted_components",
        "retained_components",
        "failed_components",
    ],
)
def test_component_fields_must_be_lists(self, field_name):
    log = WalletDeletionLogFactory.build()
    setattr(log, field_name, {"component": "transactions"})

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    "invalid_components",
    [
        ["transactions", ""],
        ["transactions", "   "],
        ["transactions", 10],
        ["transactions", None],
    ],
)
def test_component_names_must_be_nonempty_strings(
    self,
    invalid_components,
):
    log = WalletDeletionLogFactory.build()
    log.deleted_components = invalid_components

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "deleted_components" in exc_info.value.message_dict

def test_null_snapshots_are_valid(self):
    log = WalletDeletionLogFactory.build(
        wallet_snapshot=None,
        related_data_snapshot=None,
        metadata=None,
    )

    log.clean()

def test_empty_component_lists_are_valid(self):
    log = WalletDeletionLogFactory.build(
        deleted_components=[],
        retained_components=[],
        failed_components=[],
    )

    log.clean()

def test_approval_cannot_precede_request(self):
    log = WalletDeletionLogFactory.build()
    log.approved_at = log.requested_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "approved_at" in exc_info.value.message_dict

def test_processing_cannot_start_before_request(self):
    log = WalletDeletionLogFactory.build()
    log.started_at = log.requested_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "started_at" in exc_info.value.message_dict

def test_completion_requires_start_time(self):
    log = WalletDeletionLogFactory.build()
    log.completed_at = log.requested_at + timedelta(minutes=2)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "completed_at" in exc_info.value.message_dict

def test_completion_cannot_precede_start(self):
    log = WalletDeletionLogFactory.build()
    log.started_at = log.requested_at + timedelta(minutes=2)
    log.completed_at = log.started_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "completed_at" in exc_info.value.message_dict

def test_purge_requires_completion(self):
    log = WalletDeletionLogFactory.build()
    log.purged_at = log.requested_at + timedelta(minutes=5)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "purged_at" in exc_info.value.message_dict

def test_purge_cannot_precede_completion(self):
    log = WalletDeletionLogFactory.build()
    log.started_at = log.requested_at + timedelta(minutes=1)
    log.completed_at = log.started_at + timedelta(minutes=2)
    log.purged_at = log.completed_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "purged_at" in exc_info.value.message_dict

def test_anonymization_requires_completion(self):
    log = WalletDeletionLogFactory.build()
    log.anonymized_at = log.requested_at + timedelta(minutes=5)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "anonymized_at" in exc_info.value.message_dict

def test_anonymization_cannot_precede_completion(self):
    log = WalletDeletionLogFactory.build()
    log.started_at = log.requested_at + timedelta(minutes=1)
    log.completed_at = log.started_at + timedelta(minutes=2)
    log.anonymized_at = log.completed_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "anonymized_at" in exc_info.value.message_dict

def test_required_approval_needs_approver_and_timestamp(self):
    log = WalletDeletionLogFactory.build(
        requires_approval=True,
        status=WalletDeletionLog.Status.APPROVED,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "approved_at" in exc_info.value.message_dict

def test_required_approval_needs_approver_even_with_timestamp(self):
    log = WalletDeletionLogFactory.build(
        requires_approval=True,
        status=WalletDeletionLog.Status.APPROVED,
        approved_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "approved_at" in exc_info.value.message_dict

def test_legal_hold_prevents_purged_disposition(self):
    log = WalletDeletionLogFactory.build(
        legal_hold_applied=True,
        data_disposition=WalletDeletionLog.DataDisposition.PURGED,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "data_disposition" in exc_info.value.message_dict

def test_completed_status_requires_success_or_partial_outcome(self):
    log = WalletDeletionLogFactory.build(
        status=WalletDeletionLog.Status.COMPLETED,
        outcome=WalletDeletionLog.Outcome.FAILURE,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "outcome" in exc_info.value.message_dict

def test_failed_status_requires_failure_outcome(self):
    log = WalletDeletionLogFactory.build(
        status=WalletDeletionLog.Status.FAILED,
        outcome=WalletDeletionLog.Outcome.SUCCESS,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "outcome" in exc_info.value.message_dict

def test_rejected_status_requires_denied_outcome(self):
    log = WalletDeletionLogFactory.build(
        status=WalletDeletionLog.Status.REJECTED,
        outcome=WalletDeletionLog.Outcome.FAILURE,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "outcome" in exc_info.value.message_dict

def test_cancelled_status_requires_cancellation_timestamp(self):
    log = WalletDeletionLogFactory.build(
        status=WalletDeletionLog.Status.CANCELLED,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "cancelled_at" in exc_info.value.message_dict

def test_purge_cannot_precede_retention_expiry(self):
    retention_until = timezone.now() + timedelta(days=30)
    log = WalletDeletionLogFactory.build(
        retention_until=retention_until,
        started_at=timezone.now(),
        completed_at=timezone.now() + timedelta(minutes=1),
        purged_at=timezone.now() + timedelta(minutes=2),
    )

    with pytest.raises(ValidationError) as exc_info:
        log.clean()

    assert "purged_at" in exc_info.value.message_dict

def test_legal_hold_allows_purge_before_retention_expiry_at_model_clean_level(
    self,
):
    requested_at = timezone.now()
    completed_at = requested_at + timedelta(minutes=2)

    log = WalletDeletionLogFactory.build(
        requested_at=requested_at,
        started_at=requested_at + timedelta(minutes=1),
        completed_at=completed_at,
        purged_at=completed_at + timedelta(minutes=1),
        retention_until=completed_at + timedelta(days=30),
        legal_hold_applied=True,
    )

    # The model's retention check is bypassed under legal hold, but
    # the separate legal-hold/data-disposition rule still applies.
    log.data_disposition = WalletDeletionLog.DataDisposition.ARCHIVED
    log.clean()

class TestWalletDeletionLogPersistence:
def test_record_can_be_retrieved_from_database(self):
log = WalletDeletionLogFactory()

    saved = WalletDeletionLog.objects.get(pk=log.pk)

    assert saved.deletion_reference == log.deletion_reference
    assert saved.reason == log.reason
    assert saved.wallet_snapshot == log.wallet_snapshot

def test_deletion_reference_must_be_unique(self):
    first = WalletDeletionLogFactory()

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference=first.deletion_reference,
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Duplicate deletion reference",
            )

def test_database_rejects_empty_deletion_reference(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Deletion reference constraint test",
            )

def test_database_rejects_empty_reason(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="EMPTY-REASON-TEST",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="",
            )

def test_database_rejects_approval_before_request(self):
    requested_at = timezone.now()
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="APPROVAL-BEFORE-REQUEST",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Approval chronology constraint test",
                requested_at=requested_at,
                approved_at=requested_at - timedelta(seconds=1),
            )

def test_database_rejects_start_before_request(self):
    requested_at = timezone.now()
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="START-BEFORE-REQUEST",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Start chronology constraint test",
                requested_at=requested_at,
                started_at=requested_at - timedelta(seconds=1),
            )

def test_database_rejects_completion_without_start(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="COMPLETION-WITHOUT-START",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Completion constraint test",
                completed_at=timezone.now(),
            )

def test_database_rejects_purge_without_completion(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="PURGE-WITHOUT-COMPLETION",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Purge chronology constraint test",
                purged_at=timezone.now(),
            )

def test_database_rejects_anonymization_without_completion(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletDeletionLog.objects.create(
                deletion_reference="ANON-WITHOUT-COMPLETION",
                deletion_type=WalletDeletionLog.DeletionType.SYSTEM,
                reason="Anonymization chronology constraint test",
                anonymized_at=timezone.now(),
            )

def test_ordering_uses_requested_at_descending(self):
    older = WalletDeletionLogFactory(
        requested_at=timezone.now() - timedelta(days=2)
    )
    newer = WalletDeletionLogFactory(
        requested_at=timezone.now() - timedelta(days=1)
    )

    records = list(WalletDeletionLog.objects.all())

    assert records.index(newer) < records.index(older)

def test_updated_at_changes_when_record_is_saved(self):
    log = WalletDeletionLogFactory()
    original_updated_at = log.updated_at

    log.description = "Updated deletion description"
    log.save()

    log.refresh_from_db()

    assert log.updated_at >= original_updated_at
    assert log.description == "Updated deletion description"

def test_string_representation(self):
    log = WalletDeletionLogFactory(
        deletion_reference="WALLET-DELETE-STRING"
    )

    assert str(log) == (
        f"WALLET-DELETE-STRING ({log.get_status_display()}) "
        f"- {log.requested_at:%Y-%m-%d %H:%M:%S}"
    )

class TestWalletDeletionLogIndexesAndConstraints:
def test_expected_indexes_are_declared(self):
index_names = {
index.name for index in WalletDeletionLog._meta.indexes
}

    expected = {
        "w_delete_wallet_time_idx",
        "w_delete_actor_time_idx",
        "w_delete_type_time_idx",
        "w_delete_status_time_idx",
        "w_delete_outcome_time_idx",
        "w_delete_method_time_idx",
        "w_delete_disposition_idx",
        "w_delete_correlation_idx",
        "w_delete_request_idx",
        "w_delete_retention_hold_idx",
    }

    assert expected.issubset(index_names)

def test_expected_check_constraints_are_declared(self):
    constraint_names = {
        constraint.name
        for constraint in WalletDeletionLog._meta.constraints
    }

    expected = {
        "w_delete_reference_nonempty",
        "w_delete_reason_nonempty",
        "w_delete_approval_after_request",
        "w_delete_start_after_request",
        "w_delete_completion_after_start",
        "w_delete_purge_after_completion",
        "w_delete_anonymize_after_completion",
    }

    assert expected.issubset(constraint_names)

def test_model_uses_wallets_app_label(self):
    assert WalletDeletionLog._meta.app_label == "wallets"

def test_declared_indexes_are_present_in_database(self):
    if not connection.features.supports_table_check_constraints:
        pytest.skip("Database backend does not support check constraints.")

    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(
            cursor,
            WalletDeletionLog._meta.db_table,
        )

    database_index_names = set(constraints)

    expected = {
        "w_delete_wallet_time_idx",
        "w_delete_actor_time_idx",
        "w_delete_type_time_idx",
        "w_delete_status_time_idx",
        "w_delete_outcome_time_idx",
        "w_delete_method_time_idx",
        "w_delete_disposition_idx",
        "w_delete_correlation_idx",
        "w_delete_request_idx",
        "w_delete_retention_hold_idx",
    }

    assert expected.issubset(database_index_names)