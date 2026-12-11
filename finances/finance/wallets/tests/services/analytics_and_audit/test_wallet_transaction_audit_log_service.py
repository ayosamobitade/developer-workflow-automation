from future import annotations

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch, sentinel

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_transaction_audit_log_service import (
WalletTransactionAuditLogService,
)

pytestmark = pytest.mark.django_db

class TestWalletTransactionAuditLogServiceValidation:
def test_validate_record_data_accepts_supported_fields(self):
data = {
"event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
"event_type": "transaction.processing.started",
"description": "Transaction processing started.",
"metadata": {"source": "test"},
}

    validated = WalletTransactionAuditLogService._validate_record_data(
        data
    )

    assert validated == data
    assert validated is not data

def test_validate_record_data_requires_a_mapping(self):
    with pytest.raises(
        TypeError,
        match="Audit record data must be a mapping",
    ):
        WalletTransactionAuditLogService._validate_record_data(
            ["event_type", "transaction.processing.started"]
        )

@pytest.mark.parametrize(
    "record_data",
    [
        {},
        None,
    ],
)
def test_validate_record_data_rejects_empty_data(self, record_data):
    if record_data is None:
        with pytest.raises(TypeError):
            WalletTransactionAuditLogService._validate_record_data(
                record_data
            )
    else:
        with pytest.raises(
            ValidationError,
            match="At least one audit record attribute",
        ):
            WalletTransactionAuditLogService._validate_record_data(
                record_data
            )

@pytest.mark.parametrize(
    "unsupported_field",
    [
        "id",
        "pk",
        "recorded_at",
        "created_at",
        "updated_at",
        "unknown_field",
    ],
)
def test_validate_record_data_rejects_non_recordable_fields(
    self,
    unsupported_field,
):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._validate_record_data(
            {
                "event_type": "transaction.processing.started",
                unsupported_field: "not-allowed",
            }
        )

    assert "record_data" in exc_info.value.message_dict
    assert unsupported_field in str(exc_info.value)

@pytest.mark.parametrize(
    ("first_field", "second_field", "first_value", "second_value"),
    [
        ("wallet", "wallet_id", None, "wallet-id"),
        ("transaction", "transaction_id", None, "transaction-id"),
        ("actor", "actor_id", None, "actor-id"),
    ],
)
def test_validate_record_data_rejects_duplicate_relationship_inputs(
    self,
    first_field,
    second_field,
    first_value,
    second_value,
):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._validate_record_data(
            {
                "event_type": "transaction.processing.started",
                first_field: first_value,
                second_field: second_value,
            }
        )

    assert first_field in exc_info.value.message_dict

def test_build_validated_record_returns_unsaved_valid_model(self):
    record = WalletTransactionAuditLogService._build_validated_record(
        {
            "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
            "event_type": "transaction.processing.started",
            "description": "Processing started.",
        }
    )

    assert isinstance(record, WalletTransactionAuditLog)
    assert record.pk is None
    assert (
        record.event_category
        == WalletTransactionAuditLog.EventCategory.PROCESSING
    )
    assert record.event_type == "transaction.processing.started"

def test_build_validated_record_rejects_invalid_model_data(self):
    with pytest.raises(ValidationError):
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": " ",
            }
        )

def test_build_validated_record_rejects_negative_amount(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
                "amount": Decimal("-1.00"),
            }
        )

    assert "amount" in exc_info.value.message_dict

def test_build_validated_record_rejects_invalid_currency(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
                "currency": "ngn",
            }
        )

    assert "currency" in exc_info.value.message_dict

def test_build_validated_record_rejects_invalid_json_values(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
                "metadata": "not-a-json-object-or-array",
            }
        )

    assert "metadata" in exc_info.value.message_dict

def test_build_validated_record_rejects_unknown_actor_with_user(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
                "actor_type": WalletTransactionAuditLog.ActorType.UNKNOWN,
                "actor_id": "00000000-0000-0000-0000-000000000001",
            }
        )

    assert "actor" in exc_info.value.message_dict

def test_build_validated_record_requires_reference_for_user_actor(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService._build_validated_record(
            {
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
                "actor_type": WalletTransactionAuditLog.ActorType.USER,
            }
        )

    assert "actor" in exc_info.value.message_dict

def test_build_validated_record_accepts_user_actor_reference(self):
    record = WalletTransactionAuditLogService._build_validated_record(
        {
            "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
            "event_type": "transaction.processing.started",
            "actor_type": WalletTransactionAuditLog.ActorType.USER,
            "actor_reference": "user-123",
        }
    )

    assert record.actor_reference == "user-123"

class TestWalletTransactionAuditLogServiceWrites:
def test_record_event_persists_audit_record(self):
record = WalletTransactionAuditLogService.record_event(
event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
event_type="transaction.processing.started",
description="Transaction processing started.",
outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
severity=WalletTransactionAuditLog.Severity.INFO,
metadata={"source": "service-test"},
)

    assert record.pk is not None
    assert record.recorded_at is not None
    assert record.occurred_at is not None
    assert WalletTransactionAuditLog.objects.filter(
        pk=record.pk
    ).exists()

    persisted = WalletTransactionAuditLog.objects.get(pk=record.pk)
    assert persisted.event_type == "transaction.processing.started"
    assert persisted.description == "Transaction processing started."
    assert persisted.metadata == {"source": "service-test"}

def test_record_event_accepts_record_data_mapping(self):
    record = WalletTransactionAuditLogService.record_event(
        record_data={
            "event_category": WalletTransactionAuditLog.EventCategory.STATUS_CHANGE,
            "event_type": "transaction.status.changed",
            "previous_status": "PENDING",
            "new_status": "PROCESSING",
        }
    )

    assert record.pk is not None
    assert record.previous_status == "PENDING"
    assert record.new_status == "PROCESSING"

def test_record_event_applies_model_defaults(self):
    record = WalletTransactionAuditLogService.record_event(
        event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
        event_type="transaction.processing.started",
    )

    assert record.actor_type == WalletTransactionAuditLog.ActorType.UNKNOWN
    assert record.outcome == WalletTransactionAuditLog.EventOutcome.UNKNOWN
    assert record.severity == WalletTransactionAuditLog.Severity.INFO
    assert record.metadata == {}

def test_record_event_rejects_mixed_input_styles(self):
    with pytest.raises(
        ValidationError,
        match="Supply record_data or keyword attributes, not both",
    ):
        WalletTransactionAuditLogService.record_event(
            record_data={
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
            },
            description="This must not be accepted.",
        )

    assert not WalletTransactionAuditLog.objects.filter(
        event_type="transaction.processing.started"
    ).exists()

def test_record_event_rejects_empty_input(self):
    with pytest.raises(ValidationError):
        WalletTransactionAuditLogService.record_event()

    assert WalletTransactionAuditLog.objects.count() == 0

def test_record_event_does_not_persist_invalid_record(self):
    with pytest.raises(ValidationError):
        WalletTransactionAuditLogService.record_event(
            event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
            event_type=" ",
        )

    assert WalletTransactionAuditLog.objects.count() == 0

def test_record_event_rejects_primary_key_assignment(self):
    with pytest.raises(ValidationError) as exc_info:
        WalletTransactionAuditLogService.record_event(
            id="00000000-0000-0000-0000-000000000001",
            event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
            event_type="transaction.processing.started",
        )

    assert "record_data" in exc_info.value.message_dict
    assert WalletTransactionAuditLog.objects.count() == 0

def test_create_persists_audit_record(self):
    record = WalletTransactionAuditLogService.create(
        event_category=WalletTransactionAuditLog.EventCategory.CREATION,
        event_type="transaction.created",
        description="Transaction created.",
    )

    assert record.pk is not None
    assert WalletTransactionAuditLog.objects.filter(
        pk=record.pk,
        event_type="transaction.created",
    ).exists()

def test_create_accepts_record_data_mapping(self):
    record = WalletTransactionAuditLogService.create(
        record_data={
            "event_category": WalletTransactionAuditLog.EventCategory.FAILURE,
            "event_type": "transaction.processing.failed",
            "outcome": WalletTransactionAuditLog.EventOutcome.FAILURE,
            "severity": WalletTransactionAuditLog.Severity.HIGH,
        }
    )

    assert record.pk is not None
    assert record.outcome == WalletTransactionAuditLog.EventOutcome.FAILURE
    assert record.severity == WalletTransactionAuditLog.Severity.HIGH

def test_create_rejects_mixed_input_styles(self):
    with pytest.raises(ValidationError):
        WalletTransactionAuditLogService.create(
            record_data={
                "event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
                "event_type": "transaction.processing.started",
            },
            description="Not allowed with record_data.",
        )

    assert WalletTransactionAuditLog.objects.count() == 0

def test_create_rejects_invalid_data_without_persisting(self):
    with pytest.raises(ValidationError):
        WalletTransactionAuditLogService.create(
            event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
            event_type="transaction.processing.started",
            amount=Decimal("-10.00"),
        )

    assert WalletTransactionAuditLog.objects.count() == 0

def test_record_event_preserves_supplied_occurrence_time(self):
    occurred_at = timezone.now() - timedelta(hours=2)

    record = WalletTransactionAuditLogService.record_event(
        event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
        event_type="transaction.processing.started",
        occurred_at=occurred_at,
    )

    assert record.occurred_at == occurred_at

def test_record_event_uses_model_managed_recorded_at(self):
    record = WalletTransactionAuditLogService.record_event(
        event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
        event_type="transaction.processing.started",
    )

    assert record.recorded_at is not None
    assert record.recorded_at <= timezone.now()

def test_service_does_not_expose_update_or_delete_operations(self):
    assert not hasattr(WalletTransactionAuditLogService, "update")
    assert not hasattr(WalletTransactionAuditLogService, "delete")

class TestWalletTransactionAuditLogServiceReadDelegation:
@pytest.mark.parametrize(
("service_method", "selector_method", "args", "kwargs"),
[
("get_queryset", "get_queryset", (), {}),
("get_all", "get_all", (), {}),
("get_by_id", "get_by_id", ("audit-id",), {}),
("get_by_id_or_raise", "get_by_id_or_raise", ("audit-id",), {}),
("get_by_wallet", "get_by_wallet", ("wallet-id",), {}),
(
"get_by_transaction",
"get_by_transaction",
("transaction-id",),
{},
),
("get_by_actor", "get_by_actor", ("actor-id",), {}),
("get_by_actor_type", "get_by_actor_type", ("USER",), {}),
(
"get_by_event_category",
"get_by_event_category",
("PROCESSING",),
{},
),
(
"get_by_event_type",
"get_by_event_type",
("transaction.created",),
{},
),
("get_by_outcome", "get_by_outcome", ("SUCCESS",), {}),
("get_by_severity", "get_by_severity", ("HIGH",), {}),
(
"get_security_or_financial_incidents",
"get_security_or_financial_incidents",
(),
{},
),
(
"get_events_requiring_investigation",
"get_events_requiring_investigation",
(),
{},
),
("get_successful_events", "get_successful_events", (), {}),
("get_failed_events", "get_failed_events", (), {}),
(
"get_events_with_status_changes",
"get_events_with_status_changes",
(),
{},
),
(
"get_by_transaction_reference",
"get_by_transaction_reference",
("transaction-ref",),
{},
),
(
"get_by_external_reference",
"get_by_external_reference",
("external-ref",),
{},
),
(
"get_by_idempotency_key",
"get_by_idempotency_key",
("idempotency-key",),
{},
),
(
"get_by_correlation_id",
"get_by_correlation_id",
("correlation-id",),
{},
),
(
"get_by_request_id",
"get_by_request_id",
("request-id",),
{},
),
("get_by_provider", "get_by_provider", ("provider-name",), {}),
(
"get_by_target",
"get_by_target",
("WALLET_TRANSACTION", "target-123"),
{},
),
(
"get_by_reason_code",
"get_by_reason_code",
("INSUFFICIENT_FUNDS",),
{},
),
(
"get_by_occurred_at_range",
"get_by_occurred_at_range",
(),
{"start": "start-time", "end": "end-time"},
),
(
"get_by_recorded_at_range",
"get_by_recorded_at_range",
(),
{"start": "start-time", "end": "end-time"},
),
("search", "search", ("transaction",), {}),
(
"filter_by_criteria",
"filter_by_criteria",
(),
{"outcome": "SUCCESS", "severity": "HIGH"},
),
],
)
def test_read_methods_delegate_to_selector(
self,
service_method,
selector_method,
args,
kwargs,
):
expected = sentinel.result

    with patch.object(
        WalletTransactionAuditLogService.SELECTOR,
        selector_method,
        return_value=expected,
    ) as selector_call:
        result = getattr(
            WalletTransactionAuditLogService,
            service_method,
        )(*args, **kwargs)

    assert result is expected
    selector_call.assert_called_once_with(*args, **kwargs)

def test_get_queryset_returns_selector_queryset(self):
    expected = WalletTransactionAuditLog.objects.none()

    with patch.object(
        WalletTransactionAuditLogService.SELECTOR,
        "get_queryset",
        return_value=expected,
    ):
        result = WalletTransactionAuditLogService.get_queryset()

    assert result is expected

def test_get_all_returns_selector_result(self):
    expected = WalletTransactionAuditLog.objects.none()

    with patch.object(
        WalletTransactionAuditLogService.SELECTOR,
        "get_all",
        return_value=expected,
    ):
        result = WalletTransactionAuditLogService.get_all()

    assert result is expected

def test_filter_by_criteria_passes_all_criteria_unchanged(self):
    criteria = {
        "event_category": "PROCESSING",
        "outcome": "SUCCESS",
        "severity": "INFO",
        "provider": "internal",
        "search_query": "transaction",
    }

    with patch.object(
        WalletTransactionAuditLogService.SELECTOR,
        "filter_by_criteria",
        return_value=sentinel.result,
    ) as selector_call:
        result = WalletTransactionAuditLogService.filter_by_criteria(
            **criteria
        )

    assert result is sentinel.result
    selector_call.assert_called_once_with(**criteria)

class TestWalletTransactionAuditLogServiceIntegration:
def test_created_record_is_available_through_service_reads(self):
created = WalletTransactionAuditLogService.record_event(
event_category=WalletTransactionAuditLog.EventCategory.STATUS_CHANGE,
event_type="transaction.status.changed",
previous_status="PENDING",
new_status="PROCESSING",
transaction_reference="txn-service-integration-001",
)

    retrieved = WalletTransactionAuditLogService.get_by_id(created.pk)

    assert retrieved is not None
    assert retrieved.pk == created.pk
    assert retrieved.event_type == "transaction.status.changed"

def test_created_record_is_returned_by_reference_filter(self):
    reference = "txn-service-reference-001"

    created = WalletTransactionAuditLogService.record_event(
        event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
        event_type="transaction.processing.started",
        transaction_reference=reference,
    )

    results = WalletTransactionAuditLogService.get_by_transaction_reference(
        reference
    )

    assert created.pk in results.values_list("pk", flat=True)

def test_service_read_methods_return_querysets(self):
    WalletTransactionAuditLogService.record_event(
        event_category=WalletTransactionAuditLog.EventCategory.PROCESSING,
        event_type="transaction.processing.started",
    )

    assert isinstance(
        WalletTransactionAuditLogService.get_all(),
        type(WalletTransactionAuditLog.objects.all()),
    )
    assert isinstance(
        WalletTransactionAuditLogService.get_by_event_type(
            "transaction.processing.started"
        ),
        type(WalletTransactionAuditLog.objects.all()),
    )

def test_get_by_id_returns_none_for_missing_record(self):
    result = WalletTransactionAuditLogService.get_by_id(
        "00000000-0000-0000-0000-000000000001"
    )

    assert result is None

def test_get_by_id_or_raise_raises_for_missing_record(self):
    with pytest.raises(WalletTransactionAuditLog.DoesNotExist):
        WalletTransactionAuditLogService.get_by_id_or_raise(
            "00000000-0000-0000-0000-000000000001"
        )