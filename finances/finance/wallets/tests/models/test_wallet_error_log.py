from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)
from core.finance.wallets.tests.factories.wallet_error_log_factory import (
WalletErrorLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletErrorLogCreation:
def test_factory_creates_valid_error_log(self):
error_log = WalletErrorLogFactory()

    assert isinstance(error_log, WalletErrorLog)
    assert error_log.pk is not None
    assert error_log.error_reference.startswith("WALLET-ERROR-")
    error_log.full_clean()

def test_uuid_primary_key_is_generated(self):
    error_log = WalletErrorLogFactory()

    assert error_log.pk is not None
    assert len(str(error_log.pk)) == 36

def test_default_values_are_applied(self):
    error_log = WalletErrorLogFactory()

    assert error_log.error_category == WalletErrorLog.ErrorCategory.OTHER
    assert error_log.severity == WalletErrorLog.Severity.ERROR
    assert error_log.status == WalletErrorLog.Status.OPEN
    assert error_log.is_retryable is False
    assert error_log.retry_count == 0
    assert error_log.max_retries == 0
    assert error_log.occurrence_count == 1
    assert error_log.request_payload == {}
    assert error_log.response_payload == {}
    assert error_log.context == {}
    assert error_log.metadata == {}

def test_optional_relationships_can_be_null(self):
    error_log = WalletErrorLogFactory(
        wallet=None,
        actor=None,
        resolved_by=None,
    )

    assert error_log.wallet is None
    assert error_log.actor is None
    assert error_log.resolved_by is None

def test_error_reference_must_be_unique(self):
    WalletErrorLogFactory(error_reference="WALLET-ERROR-UNIQUE")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletErrorLogFactory(
                error_reference="WALLET-ERROR-UNIQUE"
            )

def test_string_representation_uses_error_code_when_available(self):
    error_log = WalletErrorLogFactory(
        error_reference="ERR-REFERENCE-001",
        error_code="INSUFFICIENT_BALANCE",
        error_category=WalletErrorLog.ErrorCategory.BALANCE,
    )

    assert str(error_log) == (
        "ERR-REFERENCE-001 - INSUFFICIENT_BALANCE"
    )

def test_string_representation_falls_back_to_error_category(self):
    error_log = WalletErrorLogFactory(
        error_reference="ERR-REFERENCE-002",
        error_code="",
        error_category=WalletErrorLog.ErrorCategory.FUNDING,
    )

    assert str(error_log) == "ERR-REFERENCE-002 - FUNDING"

def test_model_ordering_uses_latest_occurrence_first(self):
    now = timezone.now()
    older = WalletErrorLogFactory(
        first_occurred_at=now - timedelta(hours=2),
        last_occurred_at=now - timedelta(hours=2),
    )
    newer = WalletErrorLogFactory(
        first_occurred_at=now - timedelta(hours=1),
        last_occurred_at=now - timedelta(hours=1),
    )

    records = list(WalletErrorLog.objects.all())

    assert records.index(newer) < records.index(older)

def test_recorded_at_is_populated_on_creation(self):
    error_log = WalletErrorLogFactory()

    assert error_log.recorded_at is not None

def test_updated_at_is_populated_on_creation(self):
    error_log = WalletErrorLogFactory()

    assert error_log.updated_at is not None

class TestWalletErrorLogChoices:
@pytest.mark.parametrize(
"error_category",
WalletErrorLog.ErrorCategory.values,
)
def test_all_error_categories_are_valid(self, error_category):
error_log = WalletErrorLogFactory(
error_category=error_category
)

    error_log.full_clean()

@pytest.mark.parametrize(
    "severity",
    WalletErrorLog.Severity.values,
)
def test_all_severities_are_valid(self, severity):
    error_log = WalletErrorLogFactory(severity=severity)

    error_log.full_clean()

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.OPEN,
        WalletErrorLog.Status.IGNORED,
    ],
)
def test_statuses_without_lifecycle_timestamps_are_valid(self, status):
    error_log = WalletErrorLogFactory(status=status)

    error_log.full_clean()

def test_acknowledged_trait_has_required_timestamp(self):
    error_log = WalletErrorLogFactory(acknowledged=True)

    assert error_log.status == WalletErrorLog.Status.ACKNOWLEDGED
    assert error_log.acknowledged_at is not None
    error_log.full_clean()

def test_investigating_trait_has_required_timestamp(self):
    error_log = WalletErrorLogFactory(investigating=True)

    assert error_log.status == WalletErrorLog.Status.INVESTIGATING
    assert error_log.acknowledged_at is not None
    error_log.full_clean()

def test_resolved_trait_has_required_fields(self):
    error_log = WalletErrorLogFactory(resolved=True)

    assert error_log.status == WalletErrorLog.Status.RESOLVED
    assert error_log.acknowledged_at is not None
    assert error_log.resolved_at is not None
    assert error_log.resolution_type == (
        WalletErrorLog.ResolutionType.CODE_FIX
    )
    error_log.full_clean()

def test_closed_trait_has_required_fields(self):
    error_log = WalletErrorLogFactory(closed=True)

    assert error_log.status == WalletErrorLog.Status.CLOSED
    assert error_log.acknowledged_at is not None
    assert error_log.resolved_at is not None
    assert error_log.closed_at is not None
    error_log.full_clean()

def test_resolution_type_is_valid_for_resolved_error(self):
    error_log = WalletErrorLogFactory(
        resolved=True,
        resolution_type=WalletErrorLog.ResolutionType.RETRY,
    )

    error_log.full_clean()

class TestWalletErrorLogValidation:
@pytest.mark.parametrize(
"field_name",
[
"request_payload",
"response_payload",
"context",
"metadata",
],
)
def test_json_fields_must_be_objects(self, field_name):
error_log = WalletErrorLogFactory()
setattr(error_log, field_name, ["not", "an", "object"])

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert field_name in exc_info.value.message_dict

def test_last_occurrence_cannot_precede_first_occurrence(self):
    now = timezone.now()
    error_log = WalletErrorLogFactory(
        first_occurred_at=now,
        last_occurred_at=now - timedelta(seconds=1),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "last_occurred_at" in exc_info.value.message_dict

def test_retry_count_requires_retryable_error(self):
    error_log = WalletErrorLogFactory(
        is_retryable=False,
        retry_count=1,
        max_retries=3,
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "retry_count" in exc_info.value.message_dict

def test_retry_count_cannot_exceed_maximum(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=4,
        max_retries=3,
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "retry_count" in exc_info.value.message_dict

def test_zero_max_retries_allows_retry_count_at_model_level(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=4,
        max_retries=0,
    )

    error_log.full_clean()

def test_last_retry_timestamp_requires_positive_retry_count(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=0,
        max_retries=3,
        last_retry_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "last_retry_at" in exc_info.value.message_dict

def test_next_retry_requires_retryable_error(self):
    error_log = WalletErrorLogFactory(
        is_retryable=False,
        next_retry_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "next_retry_at" in exc_info.value.message_dict

def test_next_retry_is_invalid_when_retry_limit_is_reached(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=3,
        max_retries=3,
        next_retry_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "next_retry_at" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.ACKNOWLEDGED,
        WalletErrorLog.Status.INVESTIGATING,
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_acknowledged_timestamp_is_required_for_managed_statuses(
    self,
    status,
):
    error_log = WalletErrorLogFactory(status=status)

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "acknowledged_at" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "status",
    [
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    ],
)
def test_resolution_timestamp_is_required_for_resolved_statuses(
    self,
    status,
):
    error_log = WalletErrorLogFactory(
        status=status,
        acknowledged_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "resolved_at" in exc_info.value.message_dict

def test_closed_timestamp_is_required_for_closed_status(self):
    error_log = WalletErrorLogFactory(
        status=WalletErrorLog.Status.CLOSED,
        acknowledged_at=timezone.now(),
        resolved_at=timezone.now(),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "closed_at" in exc_info.value.message_dict

def test_resolution_cannot_precede_first_occurrence(self):
    now = timezone.now()
    error_log = WalletErrorLogFactory(
        first_occurred_at=now,
        last_occurred_at=now,
        status=WalletErrorLog.Status.RESOLVED,
        acknowledged_at=now,
        resolved_at=now - timedelta(seconds=1),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "resolved_at" in exc_info.value.message_dict

def test_closure_cannot_precede_resolution(self):
    now = timezone.now()
    error_log = WalletErrorLogFactory(
        first_occurred_at=now - timedelta(hours=1),
        last_occurred_at=now - timedelta(hours=1),
        status=WalletErrorLog.Status.CLOSED,
        acknowledged_at=now,
        resolved_at=now,
        closed_at=now - timedelta(seconds=1),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "closed_at" in exc_info.value.message_dict

def test_acknowledgement_cannot_precede_first_occurrence(self):
    now = timezone.now()
    error_log = WalletErrorLogFactory(
        first_occurred_at=now,
        last_occurred_at=now,
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=now - timedelta(seconds=1),
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "acknowledged_at" in exc_info.value.message_dict

def test_resolved_user_requires_resolution_timestamp(self):
    error_log = WalletErrorLogFactory.build(
        resolved_by_id="00000000-0000-0000-0000-000000000001",
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "resolved_by" in exc_info.value.message_dict

def test_resolution_type_is_restricted_to_resolved_or_closed_status(self):
    error_log = WalletErrorLogFactory(
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "resolution_type" in exc_info.value.message_dict

@pytest.mark.parametrize("status_code", [99, 600])
def test_http_status_code_must_be_within_http_range(self, status_code):
    error_log = WalletErrorLogFactory(
        http_status_code=status_code,
    )

    with pytest.raises(ValidationError) as exc_info:
        error_log.full_clean()

    assert "http_status_code" in exc_info.value.message_dict

@pytest.mark.parametrize("status_code", [100, 200, 404, 500, 599])
def test_valid_http_status_codes_are_accepted(self, status_code):
    error_log = WalletErrorLogFactory(
        http_status_code=status_code,
    )

    error_log.full_clean()

class TestWalletErrorLogDatabaseConstraints:
def test_last_occurrence_must_not_precede_first_occurrence(self):
error_log = WalletErrorLogFactory()
earlier = error_log.first_occurred_at - timedelta(seconds=1)

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletErrorLog.objects.filter(pk=error_log.pk).update(
                last_occurred_at=earlier
            )

def test_retry_count_cannot_exceed_nonzero_maximum(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=0,
        max_retries=2,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletErrorLog.objects.filter(pk=error_log.pk).update(
                retry_count=3
            )

def test_zero_max_retries_disables_database_retry_limit(self):
    error_log = WalletErrorLogFactory(
        is_retryable=True,
        retry_count=0,
        max_retries=0,
    )

    WalletErrorLog.objects.filter(pk=error_log.pk).update(
        retry_count=5
    )

    error_log.refresh_from_db()
    assert error_log.retry_count == 5

def test_occurrence_count_must_be_positive(self):
    error_log = WalletErrorLogFactory()

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletErrorLog.objects.filter(pk=error_log.pk).update(
                occurrence_count=0
            )

class TestWalletErrorLogPersistence:
def test_occurrence_count_can_be_incremented(self):
error_log = WalletErrorLogFactory(occurrence_count=1)

    error_log.occurrence_count += 1
    error_log.last_occurred_at = timezone.now()
    error_log.save(
        update_fields=[
            "occurrence_count",
            "last_occurred_at",
            "updated_at",
        ]
    )

    error_log.refresh_from_db()

    assert error_log.occurrence_count == 2

def test_updated_at_changes_when_existing_record_is_saved(self):
    error_log = WalletErrorLogFactory()
    original_updated_at = error_log.updated_at

    error_log.message = "Updated error message."
    error_log.save()

    error_log.refresh_from_db()

    assert error_log.updated_at >= original_updated_at
    assert error_log.message == "Updated error message."

def test_recorded_at_is_not_changed_by_update(self):
    error_log = WalletErrorLogFactory()
    original_recorded_at = error_log.recorded_at

    error_log.message = "Updated error message."
    error_log.save()

    error_log.refresh_from_db()

    assert error_log.recorded_at == original_recorded_at

def test_error_log_can_be_deleted(self):
    error_log = WalletErrorLogFactory()
    error_log_id = error_log.pk

    error_log.delete()

    assert not WalletErrorLog.objects.filter(pk=error_log_id).exists()