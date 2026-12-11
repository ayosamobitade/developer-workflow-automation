import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_error_log_service import (
WalletErrorLogService,
)
from core.finance.wallets.tests.factories.wallet_error_log_factory import (
WalletErrorLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletErrorLogServiceCreate:
def test_create_error_log_with_required_fields(self):
error_log = WalletErrorLogService.create_error_log(
message=" Wallet funding failed. ",
error_reference="WERR-CREATE-001",
)

    assert error_log.pk is not None
    assert error_log.error_reference == "WERR-CREATE-001"
    assert error_log.message == "Wallet funding failed."
    assert error_log.error_category == WalletErrorLog.ErrorCategory.OTHER
    assert error_log.severity == WalletErrorLog.Severity.ERROR
    assert error_log.status == WalletErrorLog.Status.OPEN
    assert error_log.occurrence_count == 1

def test_create_error_log_generates_reference_when_omitted(self):
    error_log = WalletErrorLogService.create_error_log(
        message="Payment provider unavailable."
    )

    assert error_log.error_reference.startswith("WERR-")
    assert len(error_log.error_reference) == 37
    assert WalletErrorLog.objects.filter(
        error_reference=error_log.error_reference
    ).exists()

def test_create_error_log_strips_reference_and_message(self):
    error_log = WalletErrorLogService.create_error_log(
        message="  Transfer failed.  ",
        error_reference="  WERR-TRIM-001  ",
    )

    assert error_log.message == "Transfer failed."
    assert error_log.error_reference == "WERR-TRIM-001"

def test_create_error_log_accepts_classification_and_attributes(self):
    error_log = WalletErrorLogService.create_error_log(
        message="Provider request timed out.",
        error_reference="WERR-PROVIDER-001",
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
        severity=WalletErrorLog.Severity.CRITICAL,
        error_code="PROVIDER_TIMEOUT",
        error_type="TimeoutError",
        operation="fund_wallet",
        component="payment_provider",
        source="paystack",
        correlation_id="correlation-001",
        context={"provider": "paystack"},
        metadata={"attempt": 1},
    )

    assert error_log.error_category == WalletErrorLog.ErrorCategory.PROVIDER
    assert error_log.severity == WalletErrorLog.Severity.CRITICAL
    assert error_log.error_code == "PROVIDER_TIMEOUT"
    assert error_log.error_type == "TimeoutError"
    assert error_log.operation == "fund_wallet"
    assert error_log.component == "payment_provider"
    assert error_log.source == "paystack"
    assert error_log.correlation_id == "correlation-001"
    assert error_log.context == {"provider": "paystack"}
    assert error_log.metadata == {"attempt": 1}

@pytest.mark.parametrize("message", ["", " ", "\n\t"])
def test_create_error_log_rejects_empty_message(self, message):
    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.create_error_log(message=message)

    assert "message" in exc_info.value.message_dict

@pytest.mark.parametrize("message", [None, 123, object()])
def test_create_error_log_rejects_non_string_message(self, message):
    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.create_error_log(message=message)

    assert "message" in exc_info.value.message_dict

@pytest.mark.parametrize("reference", ["", " ", None])
def test_create_error_log_rejects_invalid_explicit_reference(
    self,
    reference,
):
    if reference is None:
        return

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.create_error_log(
            message="An error occurred.",
            error_reference=reference,
        )

    assert "error_reference" in exc_info.value.message_dict

def test_create_error_log_rejects_non_string_reference(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.create_error_log(
            message="An error occurred.",
            error_reference=123,
        )

    assert "error_reference" in exc_info.value.message_dict

def test_create_error_log_rejects_duplicate_reference(self):
    WalletErrorLogFactory(error_reference="WERR-DUPLICATE-001")

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.create_error_log(
            message="Another error.",
            error_reference="WERR-DUPLICATE-001",
        )

    assert "error_reference" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "reserved_field",
    [
        "id",
        "pk",
        "error_reference",
        "message",
        "error_category",
        "severity",
        "actor",
        "wallet",
        "status",
        "recorded_at",
        "updated_at",
    ],
)
def test_create_error_log_rejects_reserved_attributes(
    self,
    reserved_field,
):
    with pytest.raises(ValueError, match="must be supplied"):
        WalletErrorLogService.create_error_log(
            message="An error occurred.",
            **{reserved_field: "invalid"},
        )

def test_create_error_log_validates_model_fields(self):
    with pytest.raises(ValidationError):
        WalletErrorLogService.create_error_log(
            message="Invalid HTTP response.",
            http_status_code=99,
        )

    assert not WalletErrorLog.objects.filter(
        message="Invalid HTTP response."
    ).exists()

class TestWalletErrorLogServiceOccurrence:
def test_record_occurrence_increments_occurrence_count(self):
error_log = WalletErrorLogFactory(
error_reference="WERR-OCCURRENCE-001",
occurrence_count=1,
)
occurred_at = timezone.now() + timedelta(minutes=5)

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
        occurred_at=occurred_at,
    )

    assert updated.pk == error_log.pk
    assert updated.occurrence_count == 2
    assert updated.last_occurred_at == occurred_at

def test_record_occurrence_updates_optional_diagnostics(self):
    error_log = WalletErrorLogFactory(
        error_reference="WERR-OCCURRENCE-002",
    )
    occurred_at = timezone.now() + timedelta(minutes=1)

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
        message="  Updated error message.  ",
        severity=WalletErrorLog.Severity.CRITICAL,
        description="Updated description.",
        traceback="Updated traceback.",
        context={"step": "funding"},
        request_payload={"amount": 5000},
        response_payload={"error": "timeout"},
        metadata={"source": "provider"},
        occurred_at=occurred_at,
    )

    assert updated.message == "Updated error message."
    assert updated.severity == WalletErrorLog.Severity.CRITICAL
    assert updated.description == "Updated description."
    assert updated.traceback == "Updated traceback."
    assert updated.context == {"step": "funding"}
    assert updated.request_payload == {"amount": 5000}
    assert updated.response_payload == {"error": "timeout"}
    assert updated.metadata == {"source": "provider"}
    assert updated.occurrence_count == 2

def test_record_occurrence_does_not_move_last_occurrence_backwards(self):
    first_occurred_at = timezone.now() - timedelta(hours=2)
    latest_occurred_at = timezone.now() - timedelta(hours=1)
    error_log = WalletErrorLogFactory(
        first_occurred_at=first_occurred_at,
        last_occurred_at=latest_occurred_at,
    )

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
        occurred_at=latest_occurred_at - timedelta(minutes=10),
    )

    assert updated.occurrence_count == 2
    assert updated.last_occurred_at == latest_occurred_at

def test_record_occurrence_rejects_timestamp_before_first_occurrence(self):
    first_occurred_at = timezone.now() - timedelta(hours=1)
    error_log = WalletErrorLogFactory(
        first_occurred_at=first_occurred_at,
        last_occurred_at=first_occurred_at,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_occurrence(
            error_reference=error_log.error_reference,
            occurred_at=first_occurred_at - timedelta(seconds=1),
        )

    assert "occurred_at" in exc_info.value.message_dict

def test_record_occurrence_rejects_empty_updated_message(self):
    error_log = WalletErrorLogFactory()

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_occurrence(
            error_reference=error_log.error_reference,
            message="   ",
        )

    assert "message" in exc_info.value.message_dict

def test_record_occurrence_requires_reference(self):
    with pytest.raises(ValueError, match="error_reference is required"):
        WalletErrorLogService.record_occurrence(error_reference="")

def test_record_occurrence_reopens_resolved_error(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.RESOLVED,
        acknowledged_at=timezone.now() - timedelta(minutes=10),
        resolved_at=timezone.now() - timedelta(minutes=5),
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
        resolution_notes="Fixed the issue.",
    )

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.OPEN
    assert updated.acknowledged_at is None
    assert updated.resolved_at is None
    assert updated.closed_at is None
    assert updated.resolved_by is None
    assert updated.resolution_type == ""
    assert updated.resolution_notes == ""

def test_record_occurrence_reopens_closed_error(self):
    resolved_at = timezone.now() - timedelta(minutes=10)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.CLOSED,
        acknowledged_at=resolved_at - timedelta(minutes=5),
        resolved_at=resolved_at,
        closed_at=resolved_at + timedelta(minutes=2),
        resolution_type=WalletErrorLog.ResolutionType.OTHER,
    )

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.OPEN
    assert updated.acknowledged_at is None
    assert updated.resolved_at is None
    assert updated.closed_at is None
    assert updated.resolution_type == ""

def test_record_occurrence_preserves_ignored_status(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.IGNORED,
    )

    updated = WalletErrorLogService.record_occurrence(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.IGNORED

class TestWalletErrorLogServiceAcknowledgement:
def test_acknowledge_error_by_id(self):
error_log = WalletErrorLogFactory()
acknowledged_at = timezone.now() + timedelta(minutes=1)

    updated = WalletErrorLogService.acknowledge_error(
        error_log.pk,
        acknowledged_at=acknowledged_at,
    )

    assert updated.status == WalletErrorLog.Status.ACKNOWLEDGED
    assert updated.acknowledged_at == acknowledged_at

def test_acknowledge_error_by_reference(self):
    error_log = WalletErrorLogFactory(
        error_reference="WERR-ACK-001",
    )

    updated = WalletErrorLogService.acknowledge_error(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.ACKNOWLEDGED
    assert updated.acknowledged_at is not None

def test_acknowledge_error_is_idempotent(self):
    acknowledged_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=acknowledged_at,
    )

    updated = WalletErrorLogService.acknowledge_error(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.ACKNOWLEDGED
    assert updated.acknowledged_at == acknowledged_at

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.INVESTIGATING,
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.IGNORED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_acknowledge_error_rejects_ineligible_status(self, status):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.acknowledge_error(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

class TestWalletErrorLogServiceInvestigation:
def test_start_investigation_from_open(self):
error_log = WalletErrorLogFactory()
acknowledged_at = timezone.now() + timedelta(minutes=1)

    updated = WalletErrorLogService.start_investigation(
        error_log.pk,
        acknowledged_at=acknowledged_at,
    )

    assert updated.status == WalletErrorLog.Status.INVESTIGATING
    assert updated.acknowledged_at == acknowledged_at

def test_start_investigation_from_acknowledged(self):
    acknowledged_at = timezone.now() - timedelta(minutes=2)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=acknowledged_at,
    )

    updated = WalletErrorLogService.start_investigation(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.INVESTIGATING
    assert updated.acknowledged_at == acknowledged_at

def test_start_investigation_is_idempotent(self):
    acknowledged_at = timezone.now() - timedelta(minutes=2)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.INVESTIGATING,
        acknowledged_at=acknowledged_at,
    )

    updated = WalletErrorLogService.start_investigation(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.INVESTIGATING
    assert updated.acknowledged_at == acknowledged_at

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.IGNORED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_start_investigation_rejects_ineligible_status(self, status):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.start_investigation(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

class TestWalletErrorLogServiceResolution:
def test_resolve_open_error(self):
error_log = WalletErrorLogFactory()
resolved_at = timezone.now() + timedelta(minutes=5)

    updated = WalletErrorLogService.resolve_error(
        error_log.pk,
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
        resolution_notes="The underlying code issue was fixed.",
        resolved_at=resolved_at,
    )

    assert updated.status == WalletErrorLog.Status.RESOLVED
    assert updated.acknowledged_at == resolved_at
    assert updated.resolved_at == resolved_at
    assert updated.resolution_type == WalletErrorLog.ResolutionType.CODE_FIX
    assert updated.resolution_notes == "The underlying code issue was fixed."

def test_resolve_acknowledged_error_preserves_acknowledgement_time(self):
    acknowledged_at = timezone.now() - timedelta(minutes=10)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=acknowledged_at,
    )

    updated = WalletErrorLogService.resolve_error(
        error_reference=error_log.error_reference,
        resolution_type=WalletErrorLog.ResolutionType.MANUAL_CORRECTION,
    )

    assert updated.status == WalletErrorLog.Status.RESOLVED
    assert updated.acknowledged_at == acknowledged_at
    assert updated.resolved_at is not None

def test_resolve_error_records_resolver(self):
    from django.contrib.auth import get_user_model

    user_model = get_user_model()
    resolver = user_model.objects.create_user(
        email="wallet-error-resolver@example.com",
        password="test-password",
    )
    error_log = WalletErrorLogFactory()

    updated = WalletErrorLogService.resolve_error(
        error_reference=error_log.error_reference,
        resolved_by=resolver,
    )

    assert updated.resolved_by == resolver
    assert updated.resolved_by_id == resolver.pk

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_resolve_error_rejects_already_resolved_or_closed_error(
    self,
    status,
):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.resolve_error(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

def test_resolve_error_rejects_ignored_error(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.IGNORED,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.resolve_error(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

def test_resolve_error_rejects_resolution_before_first_occurrence(self):
    first_occurred_at = timezone.now() - timedelta(hours=1)
    error_log = WalletErrorLogFactory(
        first_occurred_at=first_occurred_at,
        last_occurred_at=first_occurred_at,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.resolve_error(
            error_reference=error_log.error_reference,
            resolved_at=first_occurred_at - timedelta(seconds=1),
        )

    assert "resolved_at" in exc_info.value.message_dict

class TestWalletErrorLogServiceClosure:
def test_close_resolved_error(self):
resolved_at = timezone.now() - timedelta(minutes=5)
error_log = WalletErrorLogFactory(
status=WalletErrorLog.Status.RESOLVED,
acknowledged_at=resolved_at - timedelta(minutes=5),
resolved_at=resolved_at,
)
closed_at = timezone.now() + timedelta(minutes=1)

    updated = WalletErrorLogService.close_error(
        error_reference=error_log.error_reference,
        closed_at=closed_at,
    )

    assert updated.status == WalletErrorLog.Status.CLOSED
    assert updated.closed_at == closed_at

def test_close_error_is_idempotent(self):
    resolved_at = timezone.now() - timedelta(minutes=10)
    closed_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.CLOSED,
        acknowledged_at=resolved_at - timedelta(minutes=5),
        resolved_at=resolved_at,
        closed_at=closed_at,
    )

    updated = WalletErrorLogService.close_error(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.CLOSED
    assert updated.closed_at == closed_at

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.OPEN,
        WalletErrorLog.Status.ACKNOWLEDGED,
        WalletErrorLog.Status.INVESTIGATING,
        WalletErrorLog.Status.IGNORED,
    ],
)
def test_close_error_rejects_unresolved_status(self, status):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.close_error(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

def test_close_error_rejects_closure_before_resolution(self):
    resolved_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.RESOLVED,
        acknowledged_at=resolved_at - timedelta(minutes=5),
        resolved_at=resolved_at,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.close_error(
            error_reference=error_log.error_reference,
            closed_at=resolved_at - timedelta(seconds=1),
        )

    assert "closed_at" in exc_info.value.message_dict

class TestWalletErrorLogServiceIgnore:
def test_ignore_open_error(self):
error_log = WalletErrorLogFactory(
is_retryable=True,
max_retries=3,
next_retry_at=timezone.now() + timedelta(minutes=10),
)

    updated = WalletErrorLogService.ignore_error(
        error_log.pk,
    )

    assert updated.status == WalletErrorLog.Status.IGNORED
    assert updated.next_retry_at is None

def test_ignore_error_is_idempotent(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.IGNORED,
    )

    updated = WalletErrorLogService.ignore_error(
        error_reference=error_log.error_reference,
    )

    assert updated.status == WalletErrorLog.Status.IGNORED

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_ignore_error_rejects_resolved_or_closed_error(self, status):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.ignore_error(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

class TestWalletErrorLogServiceRetryScheduling:
def test_schedule_retry(self):
error_log = WalletErrorLogFactory(
is_retryable=True,
max_retries=3,
)
next_retry_at = timezone.now() + timedelta(minutes=15)

    updated = WalletErrorLogService.schedule_retry(
        error_log.pk,
        next_retry_at=next_retry_at,
    )

    assert updated.next_retry_at == next_retry_at

def test_schedule_retry_by_reference(self):
    error_log = WalletErrorLogFactory(
        error_reference="WERR-RETRY-SCHEDULE-001",
        is_retryable=True,
        max_retries=3,
    )
    next_retry_at = timezone.now() + timedelta(minutes=10)

    updated = WalletErrorLogService.schedule_retry(
        error_reference=error_log.error_reference,
        next_retry_at=next_retry_at,
    )

    assert updated.next_retry_at == next_retry_at

def test_schedule_retry_allows_unlimited_retry_configuration(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=0,
    )
    next_retry_at = timezone.now() + timedelta(minutes=5)

    updated = WalletErrorLogService.schedule_retry(
        error_reference=error_log.error_reference,
        next_retry_at=next_retry_at,
    )

    assert updated.next_retry_at == next_retry_at

def test_schedule_retry_rejects_non_retryable_error(self):
    error_log = WalletErrorLogFactory(is_retryable=False)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.schedule_retry(
            error_reference=error_log.error_reference,
            next_retry_at=timezone.now() + timedelta(minutes=5),
        )

    assert "is_retryable" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
        WalletErrorLog.Status.IGNORED,
    ],
)
def test_schedule_retry_rejects_inactive_error(self, status):
    error_log = WalletErrorLogFactory(
        status=status,
        is_retryable=True,
        max_retries=3,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.schedule_retry(
            error_reference=error_log.error_reference,
            next_retry_at=timezone.now() + timedelta(minutes=5),
        )

    assert "status" in exc_info.value.message_dict

def test_schedule_retry_rejects_reached_retry_limit(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=2,
        max_retries=2,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.schedule_retry(
            error_reference=error_log.error_reference,
            next_retry_at=timezone.now() + timedelta(minutes=5),
        )

    assert "retry_count" in exc_info.value.message_dict

def test_schedule_retry_rejects_time_before_last_retry(self):
    last_retry_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=1,
        max_retries=3,
        last_retry_at=last_retry_at,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.schedule_retry(
            error_reference=error_log.error_reference,
            next_retry_at=last_retry_at - timedelta(seconds=1),
        )

    assert "next_retry_at" in exc_info.value.message_dict

def test_schedule_retry_requires_retry_time(self):
    error_log = WalletErrorLogFactory(is_retryable=True)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.schedule_retry(
            error_reference=error_log.error_reference,
            next_retry_at=None,
        )

    assert "next_retry_at" in exc_info.value.message_dict

class TestWalletErrorLogServiceRetryRecording:
def test_record_failed_retry_increments_count(self):
error_log = WalletErrorLogFactory(
is_retryable=True,
max_retries=3,
)
retried_at = timezone.now() + timedelta(minutes=1)

    updated = WalletErrorLogService.record_retry(
        error_log.pk,
        retried_at=retried_at,
    )

    assert updated.retry_count == 1
    assert updated.last_retry_at == retried_at
    assert updated.next_retry_at is None
    assert updated.status == WalletErrorLog.Status.OPEN

def test_record_failed_retry_schedules_next_attempt(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )
    retried_at = timezone.now() + timedelta(minutes=1)
    next_retry_at = retried_at + timedelta(minutes=10)

    updated = WalletErrorLogService.record_retry(
        error_reference=error_log.error_reference,
        retried_at=retried_at,
        next_retry_at=next_retry_at,
        response_payload={"error": "temporary provider failure"},
    )

    assert updated.retry_count == 1
    assert updated.last_retry_at == retried_at
    assert updated.next_retry_at == next_retry_at
    assert updated.response_payload == {
        "error": "temporary provider failure"
    }

def test_record_failed_retry_updates_resolution_notes_when_supplied(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )

    updated = WalletErrorLogService.record_retry(
        error_reference=error_log.error_reference,
        resolution_notes="Provider remains unavailable.",
    )

    assert updated.retry_count == 1
    assert updated.resolution_notes == "Provider remains unavailable."

def test_record_successful_retry_resolves_error(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )
    retried_at = timezone.now() + timedelta(minutes=2)

    updated = WalletErrorLogService.record_retry(
        error_log.pk,
        retried_at=retried_at,
        retry_succeeded=True,
        response_payload={"status": "success"},
    )

    assert updated.retry_count == 1
    assert updated.last_retry_at == retried_at
    assert updated.next_retry_at is None
    assert updated.status == WalletErrorLog.Status.RESOLVED
    assert updated.acknowledged_at == retried_at
    assert updated.resolved_at == retried_at
    assert updated.resolution_type == WalletErrorLog.ResolutionType.RETRY
    assert updated.resolution_notes == (
        "The operation succeeded on retry."
    )
    assert updated.response_payload == {"status": "success"}

def test_record_successful_retry_uses_supplied_resolution_notes(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )

    updated = WalletErrorLogService.record_retry(
        error_reference=error_log.error_reference,
        retry_succeeded=True,
        resolution_notes="Funding completed successfully.",
    )

    assert updated.status == WalletErrorLog.Status.RESOLVED
    assert updated.resolution_notes == (
        "Funding completed successfully."
    )

def test_record_retry_rejects_non_retryable_error(self):
    error_log = WalletErrorLogFactory(is_retryable=False)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
        )

    assert "is_retryable" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
        WalletErrorLog.Status.IGNORED,
    ],
)
def test_record_retry_rejects_inactive_error(self, status):
    error_log = WalletErrorLogFactory(
        status=status,
        is_retryable=True,
        max_retries=3,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
        )

    assert "status" in exc_info.value.message_dict

def test_record_retry_rejects_reached_retry_limit(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=2,
        max_retries=2,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
        )

    assert "retry_count" in exc_info.value.message_dict

def test_record_retry_rejects_timestamp_before_previous_retry(self):
    last_retry_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=1,
        max_retries=3,
        last_retry_at=last_retry_at,
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
            retried_at=last_retry_at - timedelta(seconds=1),
        )

    assert "retried_at" in exc_info.value.message_dict

def test_record_retry_rejects_next_attempt_before_current_retry(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )
    retried_at = timezone.now()

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
            retried_at=retried_at,
            next_retry_at=retried_at - timedelta(seconds=1),
        )

    assert "next_retry_at" in exc_info.value.message_dict

    error_log.refresh_from_db()
    assert error_log.retry_count == 0
    assert error_log.last_retry_at is None

def test_record_retry_rejects_scheduling_after_retry_limit(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=1,
        max_retries=2,
    )
    retried_at = timezone.now()

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.record_retry(
            error_reference=error_log.error_reference,
            retried_at=retried_at,
            next_retry_at=retried_at + timedelta(minutes=5),
        )

    assert "next_retry_at" in exc_info.value.message_dict

    error_log.refresh_from_db()
    assert error_log.retry_count == 1

class TestWalletErrorLogServiceDiagnostics:
def test_update_diagnostics_by_id(self):
error_log = WalletErrorLogFactory()

    updated = WalletErrorLogService.update_diagnostics(
        error_log.pk,
        description="Provider returned an invalid response.",
        traceback="Traceback details.",
        context={"provider": "example"},
        request_payload={"reference": "request-001"},
        response_payload={"error": "invalid response"},
        metadata={"diagnostic_version": 2},
    )

    assert updated.description == (
        "Provider returned an invalid response."
    )
    assert updated.traceback == "Traceback details."
    assert updated.context == {"provider": "example"}
    assert updated.request_payload == {
        "reference": "request-001"
    }
    assert updated.response_payload == {
        "error": "invalid response"
    }
    assert updated.metadata == {"diagnostic_version": 2}

def test_update_diagnostics_by_reference(self):
    error_log = WalletErrorLogFactory()

    updated = WalletErrorLogService.update_diagnostics(
        error_reference=error_log.error_reference,
        description="Additional diagnostic details.",
    )

    assert updated.description == "Additional diagnostic details."

@pytest.mark.parametrize(
    "field_name",
    [
        "context",
        "request_payload",
        "response_payload",
        "metadata",
    ],
)
def test_update_diagnostics_validates_json_objects(self, field_name):
    error_log = WalletErrorLogFactory()

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.update_diagnostics(
            error_reference=error_log.error_reference,
            **{field_name: ["not", "an", "object"]},
        )

    assert field_name in exc_info.value.message_dict

def test_update_diagnostics_does_not_change_lifecycle(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=timezone.now(),
    )
    original_status = error_log.status
    original_acknowledged_at = error_log.acknowledged_at

    updated = WalletErrorLogService.update_diagnostics(
        error_reference=error_log.error_reference,
        description="New details.",
    )

    assert updated.status == original_status
    assert updated.acknowledged_at == original_acknowledged_at

class TestWalletErrorLogServiceRetryConfiguration:
def test_enable_retry_configuration(self):
error_log = WalletErrorLogFactory(is_retryable=False)

    updated = WalletErrorLogService.update_retry_configuration(
        error_log.pk,
        is_retryable=True,
        max_retries=5,
    )

    assert updated.is_retryable is True
    assert updated.max_retries == 5

def test_disable_retry_configuration(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
        next_retry_at=timezone.now() + timedelta(minutes=10),
    )

    updated = WalletErrorLogService.update_retry_configuration(
        error_reference=error_log.error_reference,
        is_retryable=False,
    )

    assert updated.is_retryable is False
    assert updated.next_retry_at is None

def test_update_retry_configuration_preserves_limit_when_omitted(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=4,
    )

    updated = WalletErrorLogService.update_retry_configuration(
        error_reference=error_log.error_reference,
        is_retryable=True,
    )

    assert updated.max_retries == 4

def test_update_retry_configuration_allows_unlimited_retries(self):
    error_log = WalletErrorLogFactory(is_retryable=True, max_retries=3)

    updated = WalletErrorLogService.update_retry_configuration(
        error_reference=error_log.error_reference,
        is_retryable=True,
        max_retries=0,
    )

    assert updated.max_retries == 0

def test_update_retry_configuration_rejects_negative_limit(self):
    error_log = WalletErrorLogFactory(is_retryable=True)

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.update_retry_configuration(
            error_reference=error_log.error_reference,
            is_retryable=True,
            max_retries=-1,
        )

    assert "max_retries" in exc_info.value.message_dict

def test_update_retry_configuration_rejects_disabling_after_retry(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=1,
        max_retries=3,
        last_retry_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        WalletErrorLogService.update_retry_configuration(
            error_reference=error_log.error_reference,
            is_retryable=False,
        )

    assert "is_retryable" in exc_info.value.message_dict

def test_update_retry_configuration_rejects_limit_below_retry_count(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=2,
        max_retries=3,
        last_retry_at=timezone.now(),
    )

    with pytest.raises(ValidationError):
        WalletErrorLogService.update_retry_configuration(
            error_reference=error_log.error_reference,
            is_retryable=True,
            max_retries=1,
        )

class TestWalletErrorLogServiceDeletion:
def test_delete_error_log_by_id(self):
error_log = WalletErrorLogFactory()

    result = WalletErrorLogService.delete_error_log(error_log.pk)

    assert result is True
    assert not WalletErrorLog.objects.filter(pk=error_log.pk).exists()

def test_delete_error_log_by_reference(self):
    error_log = WalletErrorLogFactory()

    result = WalletErrorLogService.delete_error_log(
        error_reference=error_log.error_reference,
    )

    assert result is True
    assert not WalletErrorLog.objects.filter(pk=error_log.pk).exists()

class TestWalletErrorLogServiceLookup:
def test_get_by_id_returns_matching_error(self):
error_log = WalletErrorLogFactory()

    result = WalletErrorLogService.get_by_id(error_log.pk)

    assert result.pk == error_log.pk

def test_get_by_id_returns_none_for_missing_error(self):
    assert WalletErrorLogService.get_by_id(uuid.uuid4()) is None

def test_get_by_reference_returns_matching_error(self):
    error_log = WalletErrorLogFactory()

    result = WalletErrorLogService.get_by_reference(
        error_log.error_reference
    )

    assert result.pk == error_log.pk

def test_get_by_reference_returns_none_for_missing_error(self):
    assert (
        WalletErrorLogService.get_by_reference("WERR-MISSING-001")
        is None
    )

def test_filter_records_delegates_to_selector(self):
    expected = WalletErrorLog.objects.none()

    with patch.object(
        WalletErrorLogService,
        "filter_records",
        wraps=WalletErrorLogService.filter_records,
    ):
        WalletErrorLogFactory(error_code="FILTER-TARGET")

        result = WalletErrorLogService.filter_records(
            error_code="FILTER-TARGET"
        )

    assert result.count() == 1
    assert result.first().error_code == "FILTER-TARGET"

def test_get_open_errors(self):
    open_error = WalletErrorLogFactory(
        status=WalletErrorLog.Status.OPEN,
    )
    WalletErrorLogFactory(
        status=WalletErrorLog.Status.RESOLVED,
    )

    result = WalletErrorLogService.get_open_errors()

    assert list(result) == [open_error]

def test_get_critical_errors(self):
    critical_error = WalletErrorLogFactory(
        severity=WalletErrorLog.Severity.CRITICAL,
    )
    WalletErrorLogFactory(
        severity=WalletErrorLog.Severity.WARNING,
    )

    result = WalletErrorLogService.get_critical_errors()

    assert list(result) == [critical_error]

def test_get_retryable_errors(self):
    retryable_error = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
    )
    WalletErrorLogFactory(is_retryable=False)

    result = WalletErrorLogService.get_retryable_errors()

    assert retryable_error in result

def test_get_due_retries(self):
    due_error = WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
        next_retry_at=timezone.now() - timedelta(minutes=5),
    )
    WalletErrorLogFactory(
        is_retryable=True,
        max_retries=3,
        next_retry_at=timezone.now() + timedelta(minutes=5),
    )

    result = WalletErrorLogService.get_due_retries()

    assert due_error in result

def test_get_by_category(self):
    provider_error = WalletErrorLogFactory(
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
    )
    WalletErrorLogFactory(
        error_category=WalletErrorLog.ErrorCategory.VALIDATION,
    )

    result = WalletErrorLogService.get_by_category(
        WalletErrorLog.ErrorCategory.PROVIDER
    )

    assert list(result) == [provider_error]

def test_get_by_severity(self):
    critical_error = WalletErrorLogFactory(
        severity=WalletErrorLog.Severity.CRITICAL,
    )
    WalletErrorLogFactory(
        severity=WalletErrorLog.Severity.INFO,
    )

    result = WalletErrorLogService.get_by_severity(
        WalletErrorLog.Severity.CRITICAL
    )

    assert list(result) == [critical_error]

def test_get_by_error_code(self):
    error_log = WalletErrorLogFactory(error_code="WALLET-ERROR-001")

    result = WalletErrorLogService.get_by_error_code(
        "WALLET-ERROR-001"
    )

    assert list(result) == [error_log]

def test_get_by_correlation_id(self):
    error_log = WalletErrorLogFactory(
        correlation_id="correlation-lookup-001",
    )

    result = WalletErrorLogService.get_by_correlation_id(
        "correlation-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_request_id(self):
    error_log = WalletErrorLogFactory(request_id="request-lookup-001")

    result = WalletErrorLogService.get_by_request_id(
        "request-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_source(self):
    error_log = WalletErrorLogFactory(source="wallet-api")

    result = WalletErrorLogService.get_by_source("wallet-api")

    assert list(result) == [error_log]

def test_get_by_operation(self):
    error_log = WalletErrorLogFactory(operation="withdraw_wallet")

    result = WalletErrorLogService.get_by_operation(
        "withdraw_wallet"
    )

    assert list(result) == [error_log]

def test_get_by_component(self):
    error_log = WalletErrorLogFactory(component="withdrawal_service")

    result = WalletErrorLogService.get_by_component(
        "withdrawal_service"
    )

    assert list(result) == [error_log]

def test_get_by_external_reference(self):
    error_log = WalletErrorLogFactory(
        external_reference="external-lookup-001",
    )

    result = WalletErrorLogService.get_by_external_reference(
        "external-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_idempotency_key(self):
    error_log = WalletErrorLogFactory(
        idempotency_key="idempotency-lookup-001",
    )

    result = WalletErrorLogService.get_by_idempotency_key(
        "idempotency-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_transaction_reference(self):
    error_log = WalletErrorLogFactory(
        transaction_reference="transaction-lookup-001",
    )

    result = WalletErrorLogService.get_by_transaction_reference(
        "transaction-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_provider_reference(self):
    error_log = WalletErrorLogFactory(
        provider_reference="provider-lookup-001",
    )

    result = WalletErrorLogService.get_by_provider_reference(
        "provider-lookup-001"
    )

    assert list(result) == [error_log]

def test_get_by_ip_address(self):
    error_log = WalletErrorLogFactory(ip_address="192.0.2.10")

    result = WalletErrorLogService.get_by_ip_address("192.0.2.10")

    assert list(result) == [error_log]

def test_get_recent_errors_respects_limit(self):
    older = timezone.now() - timedelta(hours=2)
    newer = timezone.now() - timedelta(hours=1)

    older_error = WalletErrorLogFactory(
        first_occurred_at=older,
        last_occurred_at=older,
    )
    newer_error = WalletErrorLogFactory(
        first_occurred_at=newer,
        last_occurred_at=newer,
    )

    result = WalletErrorLogService.get_recent_errors(limit=1)

    assert list(result) == [newer_error]
    assert older_error not in result

def test_get_repeated_errors(self):
    repeated_error = WalletErrorLogFactory(occurrence_count=4)
    WalletErrorLogFactory(occurrence_count=1)

    result = WalletErrorLogService.get_repeated_errors(
        minimum_occurrences=3
    )

    assert list(result) == [repeated_error]

def test_get_with_http_errors(self):
    matching_error = WalletErrorLogFactory(http_status_code=503)
    WalletErrorLogFactory(http_status_code=404)
    WalletErrorLogFactory(http_status_code=None)

    result = WalletErrorLogService.get_with_http_errors(
        minimum_status_code=500,
    )

    assert list(result) == [matching_error]

def test_get_by_resolution_type(self):
    resolved_at = timezone.now() - timedelta(minutes=5)
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.RESOLVED,
        acknowledged_at=resolved_at - timedelta(minutes=5),
        resolved_at=resolved_at,
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
    )

    result = WalletErrorLogService.get_by_resolution_type(
        WalletErrorLog.ResolutionType.CODE_FIX
    )

    assert list(result) == [error_log]

def test_get_unacknowledged_errors(self):
    open_error = WalletErrorLogFactory(
        status=WalletErrorLog.Status.OPEN,
    )
    WalletErrorLogFactory(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=timezone.now(),
    )

    result = WalletErrorLogService.get_unacknowledged_errors()

    assert open_error in result

def test_count_by_status(self):
    WalletErrorLogFactory(status=WalletErrorLog.Status.OPEN)
    WalletErrorLogFactory(status=WalletErrorLog.Status.OPEN)
    WalletErrorLogFactory(status=WalletErrorLog.Status.RESOLVED)

    result = WalletErrorLogService.count_by_status()

    assert result[WalletErrorLog.Status.OPEN] == 2
    assert result[WalletErrorLog.Status.RESOLVED] == 1

def test_count_by_severity(self):
    WalletErrorLogFactory(severity=WalletErrorLog.Severity.ERROR)
    WalletErrorLogFactory(severity=WalletErrorLog.Severity.ERROR)
    WalletErrorLogFactory(severity=WalletErrorLog.Severity.CRITICAL)

    result = WalletErrorLogService.count_by_severity()

    assert result[WalletErrorLog.Severity.ERROR] == 2
    assert result[WalletErrorLog.Severity.CRITICAL] == 1

def test_count_by_category(self):
    WalletErrorLogFactory(
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
    )
    WalletErrorLogFactory(
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
    )
    WalletErrorLogFactory(
        error_category=WalletErrorLog.ErrorCategory.VALIDATION,
    )

    result = WalletErrorLogService.count_by_category()

    assert result[WalletErrorLog.ErrorCategory.PROVIDER] == 2
    assert result[WalletErrorLog.ErrorCategory.VALIDATION] == 1

def test_get_error_statistics(self):
    recorded_from = timezone.now() - timedelta(hours=1)
    recorded_to = timezone.now() + timedelta(hours=1)

    WalletErrorLogFactory(
        status=WalletErrorLog.Status.OPEN,
        severity=WalletErrorLog.Severity.ERROR,
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
    )
    WalletErrorLogFactory(
        status=WalletErrorLog.Status.RESOLVED,
        severity=WalletErrorLog.Severity.CRITICAL,
        error_category=WalletErrorLog.ErrorCategory.VALIDATION,
    )

    result = WalletErrorLogService.get_error_statistics(
        recorded_from=recorded_from,
        recorded_to=recorded_to,
    )

    assert result["total"] == 2
    assert result["open"] == 1
    assert result["resolved"] == 1
    assert result["critical"] == 1

class TestWalletErrorLogServiceLockedLookup:
def test_locked_lookup_requires_identifier(self):
with pytest.raises(
ValueError,
match="Either error_log_id or error_reference must be provided",
):
WalletErrorLogService._get_locked_error_log()

def test_locked_lookup_raises_for_missing_id(self):
    with pytest.raises(WalletErrorLog.DoesNotExist):
        WalletErrorLogService._get_locked_error_log(
            uuid.uuid4()
        )

def test_locked_lookup_raises_for_missing_reference(self):
    with pytest.raises(WalletErrorLog.DoesNotExist):
        WalletErrorLogService._get_locked_error_log(
            error_reference="WERR-NOT-FOUND-001"
        )

def test_locked_lookup_returns_error_by_id(self):
    error_log = WalletErrorLogFactory()

    result = WalletErrorLogService._get_locked_error_log(
        error_log.pk
    )

    assert result.pk == error_log.pk

def test_locked_lookup_returns_error_by_reference(self):
    error_log = WalletErrorLogFactory()

    result = WalletErrorLogService._get_locked_error_log(
        error_reference=error_log.error_reference
    )

    assert result.pk == error_log.pk