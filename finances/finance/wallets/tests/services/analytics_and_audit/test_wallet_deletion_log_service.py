from future import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service import (
WalletDeletionLogService,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def actor(db):
user_model = get_user_model()
return user_model.objects.create_user(
email="wallet-deletion-actor@example.com",
password="test-password",
)

@pytest.fixture
def approver(db):
user_model = get_user_model()
return user_model.objects.create_user(
email="wallet-deletion-approver@example.com",
password="test-password",
)

@pytest.fixture
def deletion_log():
return WalletDeletionLogService.create(
deletion_reference="WDEL-TEST-001",
deletion_type=WalletDeletionLog.DeletionType.USER_REQUESTED,
reason="User requested wallet deletion.",
)

def create_log(**overrides):
values = {
"deletion_reference": "WDEL-TEST-001",
"deletion_type": WalletDeletionLog.DeletionType.USER_REQUESTED,
"reason": "User requested wallet deletion.",
}
values.update(overrides)
return WalletDeletionLogService.create(**values)

def test_create_persists_a_deletion_request_with_defaults():
log = create_log()

assert log.pk is not None
assert log.deletion_reference == "WDEL-TEST-001"
assert log.deletion_type == WalletDeletionLog.DeletionType.USER_REQUESTED
assert log.deletion_scope == WalletDeletionLog.DeletionScope.WALLET
assert log.deletion_method == WalletDeletionLog.DeletionMethod.SOFT_DELETE
assert log.status == WalletDeletionLog.Status.REQUESTED
assert log.outcome == WalletDeletionLog.Outcome.PENDING
assert log.data_disposition == WalletDeletionLog.DataDisposition.UNKNOWN
assert log.severity == WalletDeletionLog.Severity.INFO
assert log.reason == "User requested wallet deletion."
assert log.deleted_components == []
assert log.retained_components == []
assert log.failed_components == []
assert log.metadata == {}
assert log.requested_at is not None
assert WalletDeletionLog.objects.filter(pk=log.pk).exists()

def test_create_accepts_related_model_instances(actor, approver):
log = create_log(
deletion_reference="WDEL-RELATED-001",
actor=actor,
approved_by=approver,
)

assert log.actor_id == actor.pk
assert log.approved_by_id == approver.pk

def test_create_accepts_related_primary_keys(actor, approver):
log = create_log(
deletion_reference="WDEL-RELATED-002",
actor=actor.pk,
approved_by=approver.pk,
)

assert log.actor_id == actor.pk
assert log.approved_by_id == approver.pk

@pytest.mark.parametrize(
("field", "value"),
[
("deletion_reference", ""),
("deletion_reference", " "),
("reason", ""),
("reason", " "),
],
)
def test_create_rejects_missing_required_text(field, value):
with pytest.raises(ValidationError):
create_log(**{field: value})

@pytest.mark.parametrize(
("field", "value"),
[
("deletion_reference", " WDEL-TRIM-001"),
("deletion_reference", "WDEL-TRIM-001 "),
("reason", " User requested deletion."),
("reason", "User requested deletion. "),
],
)
def test_create_rejects_surrounding_whitespace_in_required_text(field, value):
with pytest.raises(ValidationError):
create_log(**{field: value})

@pytest.mark.parametrize(
("field", "value"),
[
("wallet_reference", " wallet-ref"),
("wallet_identifier", "wallet-id "),
("description", " description"),
("rejection_reason", "rejection reason "),
("failure_reason", " failure reason"),
("approval_reference", " approval-ref"),
("source", "source "),
("correlation_id", " correlation-id"),
("request_id", "request-id "),
("user_agent", " user-agent"),
],
)
def test_create_rejects_surrounding_whitespace_in_optional_text(field, value):
with pytest.raises(ValidationError):
create_log(**{field: value})

def test_create_rejects_non_string_optional_text():
with pytest.raises(ValidationError):
create_log(wallet_reference=123)

@pytest.mark.parametrize(
("field", "value"),
[
("deletion_type", "INVALID"),
("deletion_scope", "INVALID"),
("deletion_method", "INVALID"),
("status", "INVALID"),
("outcome", "INVALID"),
("data_disposition", "INVALID"),
("severity", "INVALID"),
],
)
def test_create_rejects_invalid_choice_values(field, value):
with pytest.raises(ValidationError):
create_log(**{field: value})

def test_create_rejects_duplicate_deletion_reference():
create_log()

with pytest.raises(ValidationError):
    create_log()

def test_create_preserves_supplied_snapshots_and_metadata():
wallet_snapshot = {"currency": "NGN", "balance": "1500.00"}
related_snapshot = [{"type": "subaccount", "reference": "SUB-001"}]
metadata = {"source_system": "wallet-admin"}

log = create_log(
    deletion_reference="WDEL-SNAPSHOT-001",
    wallet_snapshot=wallet_snapshot,
    related_data_snapshot=related_snapshot,
    metadata=metadata,
    deleted_components=["wallet_profile"],
    retained_components=["audit_history"],
    failed_components=["external_reference"],
)

assert log.wallet_snapshot == wallet_snapshot
assert log.related_data_snapshot == related_snapshot
assert log.metadata == metadata
assert log.deleted_components == ["wallet_profile"]
assert log.retained_components == ["audit_history"]
assert log.failed_components == ["external_reference"]

def test_create_accepts_list_metadata():
log = create_log(
deletion_reference="WDEL-METADATA-001",
metadata=["migration", "legacy-import"],
)

assert log.metadata == ["migration", "legacy-import"]

def test_create_rejects_invalid_component_lists():
with pytest.raises(ValidationError):
create_log(
deleted_components=["wallet", " "],
)

def test_create_rejects_invalid_snapshot_type():
with pytest.raises(ValidationError):
create_log(
wallet_snapshot="not-an-object-or-array",
)

def test_create_rejects_invalid_metadata_type():
with pytest.raises(ValidationError):
create_log(
metadata="not-json-object-or-array",
)

def test_create_uses_supplied_request_timestamp():
requested_at = timezone.now() - timedelta(days=2)

log = create_log(
    deletion_reference="WDEL-TIME-001",
    requested_at=requested_at,
)

assert log.requested_at == requested_at

def test_approve_updates_approval_details(actor, approver):
log = create_log(
deletion_reference="WDEL-APPROVE-001",
actor=actor,
requires_approval=True,
)
approved_at = timezone.now() + timedelta(seconds=1)

result = WalletDeletionLogService.approve(
    approver=approver,
    log_id=log.pk,
    approval_reference="APPROVAL-001",
    approved_at=approved_at,
)

result.refresh_from_db()

assert result.approved_by_id == approver.pk
assert result.approved_at == approved_at
assert result.approval_reference == "APPROVAL-001"
assert result.status == WalletDeletionLog.Status.APPROVED

def test_approve_can_find_log_by_reference(approver):
log = create_log(
deletion_reference="WDEL-APPROVE-REF-001",
requires_approval=True,
)

result = WalletDeletionLogService.approve(
    approver=approver,
    deletion_reference=log.deletion_reference,
)

assert result.pk == log.pk
assert result.status == WalletDeletionLog.Status.APPROVED

def test_approve_rejects_missing_approver(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.approve(
approver=None,
log_id=deletion_log.pk,
)

def test_approve_rejects_request_that_does_not_require_approval(
approver,
deletion_log,
):
with pytest.raises(ValidationError):
WalletDeletionLogService.approve(
approver=approver,
log_id=deletion_log.pk,
)

def test_approve_rejects_already_approved_request(approver):
log = create_log(
deletion_reference="WDEL-ALREADY-APPROVED-001",
requires_approval=True,
)
WalletDeletionLogService.approve(
approver=approver,
log_id=log.pk,
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.approve(
        approver=approver,
        log_id=log.pk,
    )

def test_approve_rejects_invalid_status(approver):
log = create_log(
deletion_reference="WDEL-APPROVE-STATUS-001",
requires_approval=True,
status=WalletDeletionLog.Status.CANCELLED,
cancelled_at=timezone.now(),
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.approve(
        approver=approver,
        log_id=log.pk,
    )

def test_reject_records_denial_and_approver(approver):
log = create_log(
deletion_reference="WDEL-REJECT-001",
requires_approval=True,
)
rejected_at = timezone.now() + timedelta(seconds=1)

result = WalletDeletionLogService.reject(
    approver=approver,
    rejection_reason="The request does not meet policy requirements.",
    log_id=log.pk,
    rejected_at=rejected_at,
)

result.refresh_from_db()

assert result.approved_by_id == approver.pk
assert result.approved_at == rejected_at
assert result.rejection_reason == (
    "The request does not meet policy requirements."
)
assert result.status == WalletDeletionLog.Status.REJECTED
assert result.outcome == WalletDeletionLog.Outcome.DENIED

def test_reject_rejects_missing_approver(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.reject(
approver=None,
rejection_reason="Rejected.",
log_id=deletion_log.pk,
)

def test_reject_rejects_blank_reason(approver, deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.reject(
approver=approver,
rejection_reason=" ",
log_id=deletion_log.pk,
)

def test_reject_rejects_request_in_non_approvable_status(approver):
log = create_log(
deletion_reference="WDEL-REJECT-STATUS-001",
status=WalletDeletionLog.Status.IN_PROGRESS,
started_at=timezone.now(),
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.reject(
        approver=approver,
        rejection_reason="Rejected.",
        log_id=log.pk,
    )

def test_start_moves_approval_free_request_to_in_progress(deletion_log):
started_at = timezone.now() + timedelta(seconds=1)

result = WalletDeletionLogService.start(
    log_id=deletion_log.pk,
    started_at=started_at,
)

result.refresh_from_db()

assert result.status == WalletDeletionLog.Status.IN_PROGRESS
assert result.started_at == started_at

def test_start_requires_approval_when_configured(approver):
log = create_log(
deletion_reference="WDEL-START-APPROVAL-001",
requires_approval=True,
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.start(log_id=log.pk)

def test_start_allows_approved_request(approver):
log = create_log(
deletion_reference="WDEL-START-APPROVED-001",
requires_approval=True,
)
WalletDeletionLogService.approve(
approver=approver,
log_id=log.pk,
)

result = WalletDeletionLogService.start(log_id=log.pk)

assert result.status == WalletDeletionLog.Status.IN_PROGRESS
assert result.started_at is not None

def test_start_rejects_request_under_legal_hold(deletion_log):
WalletDeletionLogService.apply_legal_hold(log_id=deletion_log.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.start(log_id=deletion_log.pk)

def test_start_rejects_terminal_status():
log = create_log(
deletion_reference="WDEL-START-TERMINAL-001",
status=WalletDeletionLog.Status.CANCELLED,
cancelled_at=timezone.now(),
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.start(log_id=log.pk)

def test_complete_records_successful_outcome(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
completed_at = started.started_at + timedelta(minutes=5)

result = WalletDeletionLogService.complete(
    log_id=started.pk,
    outcome=WalletDeletionLog.Outcome.SUCCESS,
    data_disposition=WalletDeletionLog.DataDisposition.RETAINED,
    deleted_components=["wallet_profile"],
    retained_components=["audit_history"],
    completed_at=completed_at,
)

result.refresh_from_db()

assert result.status == WalletDeletionLog.Status.COMPLETED
assert result.outcome == WalletDeletionLog.Outcome.SUCCESS
assert result.data_disposition == WalletDeletionLog.DataDisposition.RETAINED
assert result.deleted_components == ["wallet_profile"]
assert result.retained_components == ["audit_history"]
assert result.completed_at == completed_at

def test_complete_records_partial_outcome(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)

result = WalletDeletionLogService.complete(
    log_id=started.pk,
    outcome=WalletDeletionLog.Outcome.PARTIAL,
    failed_components=["external_provider_record"],
    failure_reason="Some external records could not be removed.",
)

assert result.status == WalletDeletionLog.Status.PARTIAL
assert result.outcome == WalletDeletionLog.Outcome.PARTIAL
assert result.failed_components == ["external_provider_record"]
assert result.failure_reason == (
    "Some external records could not be removed."
)

@pytest.mark.parametrize(
"outcome",
[
WalletDeletionLog.Outcome.FAILURE,
WalletDeletionLog.Outcome.DENIED,
WalletDeletionLog.Outcome.PENDING,
WalletDeletionLog.Outcome.UNKNOWN,
],
)
def test_complete_rejects_unsupported_outcome(deletion_log, outcome):
with pytest.raises(ValidationError):
WalletDeletionLogService.complete(
log_id=deletion_log.pk,
outcome=outcome,
)

def test_complete_rejects_non_in_progress_log(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.complete(log_id=deletion_log.pk)

def test_complete_rejects_log_under_legal_hold(deletion_log):
WalletDeletionLogService.start(log_id=deletion_log.pk)
WalletDeletionLogService.apply_legal_hold(log_id=deletion_log.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.complete(log_id=deletion_log.pk)

def test_complete_rejects_invalid_data_disposition(deletion_log):
WalletDeletionLogService.start(log_id=deletion_log.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.complete(
        log_id=deletion_log.pk,
        data_disposition="INVALID",
    )

def test_fail_records_failure_details(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
completed_at = started.started_at + timedelta(minutes=1)

result = WalletDeletionLogService.fail(
    log_id=started.pk,
    failure_reason="The deletion provider returned an error.",
    failed_components=["provider_record"],
    completed_at=completed_at,
)

result.refresh_from_db()

assert result.status == WalletDeletionLog.Status.FAILED
assert result.outcome == WalletDeletionLog.Outcome.FAILURE
assert result.failure_reason == (
    "The deletion provider returned an error."
)
assert result.failed_components == ["provider_record"]
assert result.completed_at == completed_at

def test_fail_rejects_blank_failure_reason(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.fail(
log_id=deletion_log.pk,
failure_reason=" ",
)

def test_fail_rejects_non_in_progress_log(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.fail(
log_id=deletion_log.pk,
failure_reason="Provider failure.",
)

def test_cancel_records_cancellation_timestamp(deletion_log):
cancelled_at = timezone.now() + timedelta(seconds=1)

result = WalletDeletionLogService.cancel(
    log_id=deletion_log.pk,
    cancelled_at=cancelled_at,
)

result.refresh_from_db()

assert result.status == WalletDeletionLog.Status.CANCELLED
assert result.cancelled_at == cancelled_at

def test_cancel_accepts_approved_request(approver):
log = create_log(
deletion_reference="WDEL-CANCEL-APPROVED-001",
requires_approval=True,
)
WalletDeletionLogService.approve(
approver=approver,
log_id=log.pk,
)

result = WalletDeletionLogService.cancel(log_id=log.pk)

assert result.status == WalletDeletionLog.Status.CANCELLED
assert result.cancelled_at is not None

def test_cancel_rejects_started_operation(deletion_log):
WalletDeletionLogService.start(log_id=deletion_log.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.cancel(log_id=deletion_log.pk)

def test_apply_legal_hold_updates_disposition(deletion_log):
result = WalletDeletionLogService.apply_legal_hold(
log_id=deletion_log.pk,
)

result.refresh_from_db()

assert result.legal_hold_applied is True
assert result.data_disposition == WalletDeletionLog.DataDisposition.LEGAL_HOLD

def test_apply_legal_hold_rejects_already_purged_record():
log = create_log(
deletion_reference="WDEL-LEGAL-HOLD-PURGED-001",
started_at=timezone.now() - timedelta(minutes=2),
completed_at=timezone.now() - timedelta(minutes=1),
purged_at=timezone.now(),
status=WalletDeletionLog.Status.COMPLETED,
outcome=WalletDeletionLog.Outcome.SUCCESS,
data_disposition=WalletDeletionLog.DataDisposition.PURGED,
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.apply_legal_hold(log_id=log.pk)

def test_release_legal_hold_updates_disposition(deletion_log):
WalletDeletionLogService.apply_legal_hold(log_id=deletion_log.pk)

result = WalletDeletionLogService.release_legal_hold(
    log_id=deletion_log.pk,
    data_disposition=WalletDeletionLog.DataDisposition.ARCHIVED,
)

result.refresh_from_db()

assert result.legal_hold_applied is False
assert result.data_disposition == WalletDeletionLog.DataDisposition.ARCHIVED

def test_release_legal_hold_rejects_record_without_active_hold(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.release_legal_hold(
log_id=deletion_log.pk,
)

@pytest.mark.parametrize(
"disposition",
[
WalletDeletionLog.DataDisposition.LEGAL_HOLD,
WalletDeletionLog.DataDisposition.PURGED,
"INVALID",
],
)
def test_release_legal_hold_rejects_invalid_resulting_disposition(
deletion_log,
disposition,
):
WalletDeletionLogService.apply_legal_hold(log_id=deletion_log.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.release_legal_hold(
        log_id=deletion_log.pk,
        data_disposition=disposition,
    )

def test_record_anonymization_updates_timestamp_and_disposition(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
WalletDeletionLogService.complete(log_id=started.pk)

anonymized_at = timezone.now() + timedelta(seconds=1)
result = WalletDeletionLogService.record_anonymization(
    log_id=started.pk,
    anonymized_at=anonymized_at,
)

result.refresh_from_db()

assert result.anonymized_at == anonymized_at
assert result.data_disposition == WalletDeletionLog.DataDisposition.ANONYMIZED

def test_record_anonymization_rejects_incomplete_operation(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.record_anonymization(
log_id=deletion_log.pk,
)

def test_record_anonymization_rejects_legal_hold(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
WalletDeletionLogService.complete(log_id=started.pk)
WalletDeletionLogService.apply_legal_hold(log_id=started.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.record_anonymization(log_id=started.pk)

def test_record_anonymization_rejects_already_anonymized_record(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
WalletDeletionLogService.complete(log_id=started.pk)
WalletDeletionLogService.record_anonymization(log_id=started.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.record_anonymization(log_id=started.pk)

def test_record_purge_updates_purge_timestamp_and_disposition(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
completed = WalletDeletionLogService.complete(log_id=started.pk)
purged_at = completed.completed_at + timedelta(seconds=1)

result = WalletDeletionLogService.record_purge(
    log_id=completed.pk,
    purged_at=purged_at,
)

result.refresh_from_db()

assert result.purged_at == purged_at
assert result.data_disposition == WalletDeletionLog.DataDisposition.PURGED

def test_record_purge_rejects_incomplete_operation(deletion_log):
with pytest.raises(ValidationError):
WalletDeletionLogService.record_purge(log_id=deletion_log.pk)

def test_record_purge_rejects_legal_hold(deletion_log):
started = WalletDeletionLogService.start(log_id=deletion_log.pk)
completed = WalletDeletionLogService.complete(log_id=started.pk)
WalletDeletionLogService.apply_legal_hold(log_id=completed.pk)

with pytest.raises(ValidationError):
    WalletDeletionLogService.record_purge(log_id=completed.pk)

def test_record_purge_rejects_early_purge_before_retention_deadline():
retention_until = timezone.now() + timedelta(days=30)
log = create_log(
deletion_reference="WDEL-PURGE-RETENTION-001",
started_at=timezone.now() - timedelta(minutes=2),
completed_at=timezone.now() - timedelta(minutes=1),
retention_until=retention_until,
status=WalletDeletionLog.Status.COMPLETED,
outcome=WalletDeletionLog.Outcome.SUCCESS,
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.record_purge(
        log_id=log.pk,
        purged_at=timezone.now(),
    )

def test_record_purge_rejects_duplicate_purge():
completed_at = timezone.now() - timedelta(minutes=2)
log = create_log(
deletion_reference="WDEL-PURGE-DUPLICATE-001",
started_at=completed_at - timedelta(minutes=1),
completed_at=completed_at,
purged_at=completed_at + timedelta(seconds=1),
status=WalletDeletionLog.Status.COMPLETED,
outcome=WalletDeletionLog.Outcome.SUCCESS,
data_disposition=WalletDeletionLog.DataDisposition.PURGED,
)

with pytest.raises(ValidationError):
    WalletDeletionLogService.record_purge(log_id=log.pk)

def test_get_locked_log_rejects_missing_identifiers():
with pytest.raises(ValidationError):
WalletDeletionLogService.start()

def test_get_locked_log_rejects_unknown_id():
with pytest.raises(ValidationError):
WalletDeletionLogService.start(log_id="00000000-0000-0000-0000-000000000001")

def test_get_locked_log_rejects_unknown_reference():
with pytest.raises(ValidationError):
WalletDeletionLogService.start(
deletion_reference="WDEL-DOES-NOT-EXIST",
)

def test_get_by_id_delegates_to_selector(deletion_log):
with patch(
"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.get_by_id",
return_value=deletion_log,
) as selector_method:
result = WalletDeletionLogService.get_by_id(deletion_log.pk)

assert result is deletion_log
selector_method.assert_called_once_with(deletion_log.pk)

def test_get_by_reference_delegates_to_selector(deletion_log):
with patch(
"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.get_by_reference",
return_value=deletion_log,
) as selector_method:
result = WalletDeletionLogService.get_by_reference(
deletion_log.deletion_reference,
)

assert result is deletion_log
selector_method.assert_called_once_with(deletion_log.deletion_reference)

def test_get_by_wallet_delegates_to_selector():
wallet = object()

with patch(
    "core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.get_by_wallet",
    return_value=[],
) as selector_method:
    result = WalletDeletionLogService.get_by_wallet(wallet)

assert result == []
selector_method.assert_called_once_with(wallet)

def test_get_by_actor_delegates_to_selector(actor):
with patch(
"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.get_by_actor",
return_value=[],
) as selector_method:
result = WalletDeletionLogService.get_by_actor(actor)

assert result == []
selector_method.assert_called_once_with(actor)

def test_get_by_approver_delegates_to_selector(approver):
with patch(
"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.get_by_approver",
return_value=[],
) as selector_method:
result = WalletDeletionLogService.get_by_approver(approver)

assert result == []
selector_method.assert_called_once_with(approver)

@pytest.mark.parametrize(
("service_method", "selector_method", "kwargs"),
[
("get_pending_approvals", "get_pending_approvals", {}),
("get_incomplete_operations", "get_incomplete_operations", {}),
("get_failed_operations", "get_failed_operations", {}),
("get_under_legal_hold", "get_under_legal_hold", {}),
("search", "search", {"term": "WDEL"}),
("filter_records", "filter_records", {"status": "FAILED"}),
],
)
def test_read_methods_delegate_to_selector(
service_method,
selector_method,
kwargs,
):
with patch(
f"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.{selector_method}",
return_value=[],
) as selector_method_mock:
result = getattr(WalletDeletionLogService, service_method)(**kwargs)

assert result == []
selector_method_mock.assert_called_once_with(**kwargs)

@pytest.mark.parametrize(
("service_method", "selector_method", "kwargs"),
[
(
"get_retention_due",
"get_retention_due",
{"as_of": timezone.now()},
),
(
"get_purge_candidates",
"get_purge_candidates",
{"as_of": timezone.now()},
),
("list_recent", "list_recent", {"limit": 25}),
],
)
def test_read_methods_forward_keyword_arguments(
service_method,
selector_method,
kwargs,
):
with patch(
f"core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.{selector_method}",
return_value=[],
) as selector_method_mock:
result = getattr(WalletDeletionLogService, service_method)(**kwargs)

assert result == []
selector_method_mock.assert_called_once_with(**kwargs)

def test_list_for_wallet_delegates_wallet_and_limit():
wallet = object()

with patch(
    "core.finance.wallets.services.analytics_and_audit.wallet_deletion_log_service.WalletDeletionLogSelector.list_for_wallet",
    return_value=[],
) as selector_method:
    result = WalletDeletionLogService.list_for_wallet(
        wallet,
        limit=10,
    )

assert result == []
selector_method.assert_called_once_with(wallet, limit=10)

def test_service_does_not_expose_a_delete_operation():
assert not hasattr(WalletDeletionLogService, "delete")
assert not hasattr(WalletDeletionLogService, "delete_by_id")
assert not hasattr(WalletDeletionLogService, "purge_wallet")