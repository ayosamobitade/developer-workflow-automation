import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_activity_log_service import (
WalletActivityLogService,
)

pytestmark = pytest.mark.django_db

def create_activity_log(**overrides):
"""Create a valid activity record through the service under test."""
values = {
"wallet_id": uuid.uuid4(),
"activity_type": WalletActivityLog.ActivityType.WALLET_CREATED,
}
values.update(overrides)
return WalletActivityLogService.create_activity_log(**values)

class TestCreateActivityLog:
def test_creates_activity_log_with_supplied_values(self):
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()
reference_id = uuid.uuid4()
occurred_at = timezone.now() - timedelta(minutes=5)

Code
    log = create_activity_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletActivityLog.ActorType.ADMIN,
        actor_reference="admin:123",
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        severity=WalletActivityLog.Severity.MEDIUM,
        source=WalletActivityLog.Source.API,
        title="Funds deposited",
        description="A deposit was completed.",
        reason_code="DEPOSIT_COMPLETED",
        reason="Customer deposit",
        reference_type="wallet_transaction",
        reference_id=reference_id,
        reference="TXN-1001",
        previous_state={"balance": "100.00"},
        new_state={"balance": "150.00"},
        metadata={"channel": "bank_transfer"},
        ip_address="192.0.2.10",
        user_agent="Test client",
        device_reference="device-123",
        session_reference="session-123",
        request_id="request-123",
        correlation_id="correlation-123",
        occurred_at=occurred_at,
    )

    assert isinstance(log, WalletActivityLog)
    assert log.pk is not None
    assert log.wallet_id == wallet_id
    assert log.actor_id == actor_id
    assert log.actor_type == WalletActivityLog.ActorType.ADMIN
    assert log.actor_reference == "admin:123"
    assert log.activity_type == WalletActivityLog.ActivityType.FUNDS_DEPOSITED
    assert log.outcome == WalletActivityLog.Outcome.SUCCESS
    assert log.severity == WalletActivityLog.Severity.MEDIUM
    assert log.source == WalletActivityLog.Source.API
    assert log.title == "Funds deposited"
    assert log.description == "A deposit was completed."
    assert log.reason_code == "DEPOSIT_COMPLETED"
    assert log.reason == "Customer deposit"
    assert log.reference_type == "wallet_transaction"
    assert log.reference_id == reference_id
    assert log.reference == "TXN-1001"
    assert log.previous_state == {"balance": "100.00"}
    assert log.new_state == {"balance": "150.00"}
    assert log.metadata == {"channel": "bank_transfer"}
    assert log.ip_address == "192.0.2.10"
    assert log.user_agent == "Test client"
    assert log.device_reference == "device-123"
    assert log.session_reference == "session-123"
    assert log.request_id == "request-123"
    assert log.correlation_id == "correlation-123"
    assert log.occurred_at == occurred_at
    assert WalletActivityLog.objects.filter(pk=log.pk).exists()

def test_uses_model_and_service_defaults(self):
    log = create_activity_log()

    assert log.actor_id is None
    assert log.actor_type == WalletActivityLog.ActorType.USER
    assert log.outcome == WalletActivityLog.Outcome.SUCCESS
    assert log.severity == WalletActivityLog.Severity.INFO
    assert log.source == WalletActivityLog.Source.SYSTEM
    assert log.previous_state == {}
    assert log.new_state == {}
    assert log.metadata == {}
    assert log.title == ""
    assert log.description == ""
    assert log.reason_code == ""
    assert log.reason == ""
    assert log.reference_type == ""
    assert log.reference_id is None
    assert log.reference == ""
    assert log.ip_address is None
    assert log.user_agent == ""
    assert log.device_reference == ""
    assert log.session_reference == ""
    assert log.request_id == ""
    assert log.correlation_id == ""
    assert log.occurred_at is not None
    assert log.created_at is not None

def test_default_json_fields_are_independent_per_record(self):
    first = create_activity_log()
    second = create_activity_log()

    first.previous_state["changed"] = True
    first.new_state["changed"] = True
    first.metadata["changed"] = True

    assert second.previous_state == {}
    assert second.new_state == {}
    assert second.metadata == {}

def test_preserves_explicit_empty_json_dictionaries(self):
    log = create_activity_log(
        previous_state={},
        new_state={},
        metadata={},
    )

    assert log.previous_state == {}
    assert log.new_state == {}
    assert log.metadata == {}

def test_accepts_wallet_and_actor_uuid_strings(self):
    wallet_id = str(uuid.uuid4())
    actor_id = str(uuid.uuid4())

    log = create_activity_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
    )

    assert log.wallet_id == uuid.UUID(wallet_id)
    assert log.actor_id == uuid.UUID(actor_id)

def test_accepts_reference_uuid_string(self):
    reference_id = str(uuid.uuid4())

    log = create_activity_log(reference_id=reference_id)

    assert log.reference_id == uuid.UUID(reference_id)

def test_uses_current_time_when_occurred_at_is_omitted(self):
    before = timezone.now()

    log = create_activity_log()

    after = timezone.now()

    assert before <= log.occurred_at <= after

def test_rejects_invalid_activity_type(self):
    with pytest.raises(ValidationError):
        create_activity_log(activity_type="NOT_A_VALID_ACTIVITY")

    assert WalletActivityLog.objects.count() == 0

def test_rejects_invalid_actor_type(self):
    with pytest.raises(ValidationError):
        create_activity_log(actor_type="INVALID_ACTOR")

    assert WalletActivityLog.objects.count() == 0

def test_rejects_invalid_outcome(self):
    with pytest.raises(ValidationError):
        create_activity_log(outcome="INVALID_OUTCOME")

    assert WalletActivityLog.objects.count() == 0

def test_rejects_invalid_severity(self):
    with pytest.raises(ValidationError):
        create_activity_log(severity="INVALID_SEVERITY")

    assert WalletActivityLog.objects.count() == 0

def test_rejects_invalid_source(self):
    with pytest.raises(ValidationError):
        create_activity_log(source="INVALID_SOURCE")

    assert WalletActivityLog.objects.count() == 0

@pytest.mark.parametrize(
    "field",
    ["previous_state", "new_state", "metadata"],
)
def test_rejects_non_dictionary_json_values(self, field):
    with pytest.raises(ValidationError):
        create_activity_log(**{field: ["not", "a", "dictionary"]})

    assert WalletActivityLog.objects.count() == 0

def test_rejects_naive_occurred_at(self):
    naive_datetime = timezone.now().replace(tzinfo=None)

    with pytest.raises(ValidationError):
        create_activity_log(occurred_at=naive_datetime)

    assert WalletActivityLog.objects.count() == 0

def test_rejects_anonymous_actor_with_actor_id(self):
    with pytest.raises(ValidationError):
        create_activity_log(
            actor_type=WalletActivityLog.ActorType.ANONYMOUS,
            actor_id=uuid.uuid4(),
        )

    assert WalletActivityLog.objects.count() == 0

def test_accepts_anonymous_actor_without_actor_id(self):
    log = create_activity_log(
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        actor_id=None,
    )

    assert log.actor_type == WalletActivityLog.ActorType.ANONYMOUS
    assert log.actor_id is None

def test_translates_database_integrity_error_to_validation_error(self):
    with patch.object(
        WalletActivityLog,
        "save",
        side_effect=IntegrityError("constraint violation"),
    ):
        with pytest.raises(
            ValidationError,
            match="database constraint",
        ):
            create_activity_log()

    assert WalletActivityLog.objects.count() == 0

class TestCreateLogAlias:
def test_create_log_delegates_to_create_activity_log(self):
wallet_id = uuid.uuid4()

    log = WalletActivityLogService.create_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
        title="Deposit",
    )

    assert log.wallet_id == wallet_id
    assert log.activity_type == WalletActivityLog.ActivityType.FUNDS_DEPOSITED
    assert log.title == "Deposit"
    assert WalletActivityLog.objects.filter(pk=log.pk).exists()

class TestBasicRetrieval:
def test_get_queryset_returns_activity_logs(self):
log = create_activity_log()

Code
    queryset = WalletActivityLogService.get_queryset()

    assert log in queryset

def test_get_by_id_returns_matching_log(self):
    log = create_activity_log()

    assert WalletActivityLogService.get_by_id(log.pk) == log
    assert WalletActivityLogService.get_by_id(str(log.pk)) == log

def test_get_by_id_returns_none_for_unknown_id(self):
    assert WalletActivityLogService.get_by_id(uuid.uuid4()) is None

def test_get_by_wallet_returns_only_matching_wallet_logs(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(wallet_id=wallet_id)
    create_activity_log(wallet_id=uuid.uuid4())

    results = WalletActivityLogService.get_by_wallet(wallet_id)

    assert list(results) == [matching]

def test_get_by_actor_returns_only_matching_actor_logs(self):
    actor_id = uuid.uuid4()
    matching = create_activity_log(actor_id=actor_id)
    create_activity_log(actor_id=uuid.uuid4())

    assert list(WalletActivityLogService.get_by_actor(actor_id)) == [
        matching
    ]

@pytest.mark.parametrize(
    ("service_method", "field", "value"),
    [
        ("get_by_actor_reference", "actor_reference", "actor-ref-1"),
        ("get_by_actor_type", "actor_type", WalletActivityLog.ActorType.ADMIN),
        ("get_by_activity_type", "activity_type", WalletActivityLog.ActivityType.FUNDS_DEPOSITED),
        ("get_by_outcome", "outcome", WalletActivityLog.Outcome.FAILED),
        ("get_by_severity", "severity", WalletActivityLog.Severity.HIGH),
        ("get_by_source", "source", WalletActivityLog.Source.API),
        ("get_by_reason_code", "reason_code", "LIMIT_EXCEEDED"),
        ("get_by_reference", "reference", "REF-100"),
        ("get_by_reference_type", "reference_type", "wallet_transaction"),
        ("get_by_request_id", "request_id", "request-100"),
        ("get_by_correlation_id", "correlation_id", "correlation-100"),
        ("get_by_ip_address", "ip_address", "192.0.2.20"),
        ("get_by_device_reference", "device_reference", "device-100"),
        ("get_by_session_reference", "session_reference", "session-100"),
    ],
)
def test_field_specific_retrieval_methods(
    self,
    service_method,
    field,
    value,
):
    matching = create_activity_log(**{field: value})
    create_activity_log()

    results = getattr(WalletActivityLogService, service_method)(value)

    assert list(results) == [matching]

def test_get_by_reference_id(self):
    reference_id = uuid.uuid4()
    matching = create_activity_log(reference_id=reference_id)
    create_activity_log(reference_id=uuid.uuid4())

    results = WalletActivityLogService.get_by_reference_id(reference_id)

    assert list(results) == [matching]

def test_get_by_activity_reference_filters_type_and_id(self):
    reference_id = uuid.uuid4()
    matching = create_activity_log(
        reference_type="wallet_transaction",
        reference_id=reference_id,
    )
    create_activity_log(
        reference_type="wallet_transfer",
        reference_id=reference_id,
    )
    create_activity_log(
        reference_type="wallet_transaction",
        reference_id=uuid.uuid4(),
    )

    results = WalletActivityLogService.get_by_activity_reference(
        "wallet_transaction",
        reference_id,
    )

    assert list(results) == [matching]

class TestOutcomeAndActorQueries:
def test_get_anonymous_activity(self):
anonymous = create_activity_log(
actor_type=WalletActivityLog.ActorType.ANONYMOUS,
actor_id=None,
)
create_activity_log()

Code
    assert list(WalletActivityLogService.get_anonymous_activity()) == [
        anonymous
    ]

@pytest.mark.parametrize(
    ("service_method", "outcome"),
    [
        ("get_successful", WalletActivityLog.Outcome.SUCCESS),
        ("get_failed", WalletActivityLog.Outcome.FAILED),
        ("get_denied", WalletActivityLog.Outcome.DENIED),
        ("get_pending", WalletActivityLog.Outcome.PENDING),
        (
            "get_partially_completed",
            WalletActivityLog.Outcome.PARTIALLY_COMPLETED,
        ),
        ("get_cancelled", WalletActivityLog.Outcome.CANCELLED),
    ],
)
def test_outcome_shortcuts(self, service_method, outcome):
    matching = create_activity_log(outcome=outcome)
    create_activity_log(outcome=WalletActivityLog.Outcome.SUCCESS)

    results = getattr(WalletActivityLogService, service_method)()

    assert matching in results
    assert results.count() == (
        2 if outcome == WalletActivityLog.Outcome.SUCCESS else 1
    )

def test_get_high_severity_returns_high_and_critical(self):
    high = create_activity_log(
        severity=WalletActivityLog.Severity.HIGH
    )
    critical = create_activity_log(
        severity=WalletActivityLog.Severity.CRITICAL
    )
    create_activity_log(severity=WalletActivityLog.Severity.MEDIUM)

    results = WalletActivityLogService.get_high_severity()

    assert set(results) == {high, critical}

def test_get_critical_returns_only_critical_logs(self):
    critical = create_activity_log(
        severity=WalletActivityLog.Severity.CRITICAL
    )
    create_activity_log(severity=WalletActivityLog.Severity.HIGH)

    assert list(WalletActivityLogService.get_critical()) == [critical]

def test_get_for_wallet_and_activity_type(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )
    create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )

    results = WalletActivityLogService.get_for_wallet_and_activity_type(
        wallet_id,
        WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )

    assert list(results) == [matching]

def test_get_for_wallet_and_outcome(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        outcome=WalletActivityLog.Outcome.FAILED,
    )

    results = WalletActivityLogService.get_for_wallet_and_outcome(
        wallet_id,
        WalletActivityLog.Outcome.FAILED,
    )

    assert list(results) == [matching]

class TestTimeBasedRetrieval:
def test_get_in_time_range_includes_boundary_records(self):
start = timezone.now() - timedelta(hours=2)
end = timezone.now()
before = create_activity_log(
occurred_at=start - timedelta(seconds=1)
)
at_start = create_activity_log(occurred_at=start)
at_end = create_activity_log(occurred_at=end)
after = create_activity_log(
occurred_at=end + timedelta(seconds=1)
)

Code
    results = WalletActivityLogService.get_in_time_range(start, end)

    assert set(results) == {at_start, at_end}
    assert before not in results
    assert after not in results

def test_get_since_includes_timestamp_boundary(self):
    start = timezone.now()
    before = create_activity_log(
        occurred_at=start - timedelta(seconds=1)
    )
    boundary = create_activity_log(occurred_at=start)
    after = create_activity_log(
        occurred_at=start + timedelta(seconds=1)
    )

    results = WalletActivityLogService.get_since(start)

    assert set(results) == {boundary, after}
    assert before not in results

def test_get_until_includes_timestamp_boundary(self):
    end = timezone.now()
    before = create_activity_log(
        occurred_at=end - timedelta(seconds=1)
    )
    boundary = create_activity_log(occurred_at=end)
    after = create_activity_log(
        occurred_at=end + timedelta(seconds=1)
    )

    results = WalletActivityLogService.get_until(end)

    assert set(results) == {before, boundary}
    assert after not in results

def test_get_recent_returns_records_in_descending_time_order(self):
    oldest = create_activity_log(
        occurred_at=timezone.now() - timedelta(minutes=3)
    )
    newest = create_activity_log(
        occurred_at=timezone.now() - timedelta(minutes=1)
    )
    middle = create_activity_log(
        occurred_at=timezone.now() - timedelta(minutes=2)
    )

    results = list(WalletActivityLogService.get_recent(limit=2))

    assert results == [newest, middle]
    assert oldest not in results

def test_get_recent_for_wallet_applies_wallet_filter_and_limit(self):
    wallet_id = uuid.uuid4()
    oldest = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(minutes=3),
    )
    newest = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(minutes=1),
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        occurred_at=timezone.now(),
    )

    results = list(
        WalletActivityLogService.get_recent_for_wallet(
            wallet_id,
            limit=1,
        )
    )

    assert results == [newest]
    assert oldest not in results

def test_get_recent_for_actor_applies_actor_filter_and_limit(self):
    actor_id = uuid.uuid4()
    oldest = create_activity_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(minutes=3),
    )
    newest = create_activity_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(minutes=1),
    )
    create_activity_log(
        actor_id=uuid.uuid4(),
        occurred_at=timezone.now(),
    )

    results = list(
        WalletActivityLogService.get_recent_for_actor(
            actor_id,
            limit=1,
        )
    )

    assert results == [newest]
    assert oldest not in results

class TestFilteringAndSearch:
def test_filter_logs_combines_exact_match_filters(self):
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()
matching = create_activity_log(
wallet_id=wallet_id,
actor_id=actor_id,
actor_type=WalletActivityLog.ActorType.ADMIN,
actor_reference="admin:42",
activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
outcome=WalletActivityLog.Outcome.FAILED,
severity=WalletActivityLog.Severity.HIGH,
source=WalletActivityLog.Source.API,
reason_code="WITHDRAWAL_REJECTED",
reference_type="wallet_transaction",
reference="TXN-42",
request_id="request-42",
correlation_id="correlation-42",
ip_address="192.0.2.42",
device_reference="device-42",
session_reference="session-42",
)
create_activity_log(wallet_id=wallet_id, actor_id=actor_id)
create_activity_log(wallet_id=uuid.uuid4(), actor_id=actor_id)

Code
    results = WalletActivityLogService.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletActivityLog.ActorType.ADMIN,
        actor_reference="admin:42",
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
        outcome=WalletActivityLog.Outcome.FAILED,
        severity=WalletActivityLog.Severity.HIGH,
        source=WalletActivityLog.Source.API,
        reason_code="WITHDRAWAL_REJECTED",
        reference_type="wallet_transaction",
        reference="TXN-42",
        request_id="request-42",
        correlation_id="correlation-42",
        ip_address="192.0.2.42",
        device_reference="device-42",
        session_reference="session-42",
    )

    assert list(results) == [matching]

def test_filter_logs_supports_reference_id_and_time_bounds(self):
    wallet_id = uuid.uuid4()
    reference_id = uuid.uuid4()
    start = timezone.now() - timedelta(hours=1)
    end = timezone.now()
    matching = create_activity_log(
        wallet_id=wallet_id,
        reference_id=reference_id,
        occurred_at=start + timedelta(minutes=10),
    )
    create_activity_log(
        wallet_id=wallet_id,
        reference_id=uuid.uuid4(),
        occurred_at=start + timedelta(minutes=10),
    )
    create_activity_log(
        wallet_id=wallet_id,
        reference_id=reference_id,
        occurred_at=end + timedelta(minutes=1),
    )

    results = WalletActivityLogService.filter_logs(
        wallet_id=wallet_id,
        reference_id=reference_id,
        start=start,
        end=end,
    )

    assert list(results) == [matching]

def test_search_matches_human_readable_fields(self):
    matching = create_activity_log(
        title="Unusual withdrawal attempt",
        description="A withdrawal was rejected for review.",
    )
    create_activity_log(title="Routine deposit")

    results = WalletActivityLogService.search("UNUSUAL WITHDRAWAL")

    assert list(results) == [matching]

def test_search_supports_wallet_scope(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        title="Security review required",
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        title="Security review required",
    )

    results = WalletActivityLogService.search(
        "security review",
        wallet_id=wallet_id,
    )

    assert list(results) == [matching]

def test_search_applies_limit(self):
    create_activity_log(title="Repeated security event")
    create_activity_log(title="Repeated security event")
    create_activity_log(title="Repeated security event")

    results = WalletActivityLogService.search(
        "security event",
        limit=2,
    )

    assert results.count() == 2

def test_search_rejects_empty_query(self):
    with pytest.raises(ValidationError):
        WalletActivityLogService.search("   ")

def test_search_rejects_invalid_limit(self):
    for limit in (0, -1, True, 1.5, "2"):
        with pytest.raises(ValidationError):
            WalletActivityLogService.search("activity", limit=limit)

class TestAggregationAndReporting:
def test_get_wallet_activity_summary_returns_expected_breakdowns(self):
wallet_id = uuid.uuid4()
create_activity_log(
wallet_id=wallet_id,
activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
outcome=WalletActivityLog.Outcome.SUCCESS,
severity=WalletActivityLog.Severity.INFO,
source=WalletActivityLog.Source.WEB,
)
create_activity_log(
wallet_id=wallet_id,
activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
outcome=WalletActivityLog.Outcome.FAILED,
severity=WalletActivityLog.Severity.HIGH,
source=WalletActivityLog.Source.API,
)
create_activity_log(
wallet_id=uuid.uuid4(),
activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
)

Code
    summary = WalletActivityLogService.get_wallet_activity_summary(
        wallet_id
    )

    assert summary["total"] == 2
    assert summary["by_activity_type"] == {
        WalletActivityLog.ActivityType.FUNDS_DEPOSITED: 2
    }
    assert summary["by_outcome"] == {
        WalletActivityLog.Outcome.SUCCESS: 1,
        WalletActivityLog.Outcome.FAILED: 1,
    }
    assert summary["by_severity"] == {
        WalletActivityLog.Severity.INFO: 1,
        WalletActivityLog.Severity.HIGH: 1,
    }
    assert summary["by_source"] == {
        WalletActivityLog.Source.WEB: 1,
        WalletActivityLog.Source.API: 1,
    }

def test_get_wallet_activity_summary_applies_time_bounds(self):
    wallet_id = uuid.uuid4()
    start = timezone.now() - timedelta(hours=1)
    end = timezone.now()
    create_activity_log(
        wallet_id=wallet_id,
        occurred_at=start - timedelta(minutes=1),
    )
    included = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=start + timedelta(minutes=10),
    )
    create_activity_log(
        wallet_id=wallet_id,
        occurred_at=end + timedelta(minutes=1),
    )

    summary = WalletActivityLogService.get_wallet_activity_summary(
        wallet_id,
        start=start,
        end=end,
    )

    assert summary["total"] == 1
    assert summary["by_activity_type"] == {
        included.activity_type: 1
    }

def test_grouped_count_methods_return_expected_counts(self):
    wallet_id = uuid.uuid4()
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
        severity=WalletActivityLog.Severity.INFO,
        source=WalletActivityLog.Source.WEB,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
        severity=WalletActivityLog.Severity.INFO,
        source=WalletActivityLog.Source.WEB,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
        severity=WalletActivityLog.Severity.HIGH,
        source=WalletActivityLog.Source.API,
    )
    create_activity_log(wallet_id=uuid.uuid4())

    assert WalletActivityLogService.get_outcome_counts(
        wallet_id=wallet_id
    ) == {
        WalletActivityLog.Outcome.SUCCESS: 2,
        WalletActivityLog.Outcome.FAILED: 1,
    }
    assert WalletActivityLogService.get_activity_type_counts(
        wallet_id=wallet_id
    ) == {
        WalletActivityLog.ActivityType.FUNDS_DEPOSITED: 2,
        WalletActivityLog.ActivityType.FUNDS_WITHDRAWN: 1,
    }
    assert WalletActivityLogService.get_severity_counts(
        wallet_id=wallet_id
    ) == {
        WalletActivityLog.Severity.INFO: 2,
        WalletActivityLog.Severity.HIGH: 1,
    }
    assert WalletActivityLogService.get_source_counts(
        wallet_id=wallet_id
    ) == {
        WalletActivityLog.Source.WEB: 2,
        WalletActivityLog.Source.API: 1,
    }

def test_grouped_count_methods_support_time_bounds(self):
    wallet_id = uuid.uuid4()
    start = timezone.now() - timedelta(hours=1)
    end = timezone.now()
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        occurred_at=start - timedelta(minutes=1),
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=start + timedelta(minutes=10),
    )

    counts = WalletActivityLogService.get_outcome_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

    assert counts == {WalletActivityLog.Outcome.FAILED: 1}

def test_get_distinct_actor_ids_excludes_nulls_and_duplicates(self):
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    create_activity_log(wallet_id=wallet_id, actor_id=actor_id)
    create_activity_log(wallet_id=wallet_id, actor_id=actor_id)
    create_activity_log(
        wallet_id=wallet_id,
        actor_id=None,
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
    )
    create_activity_log(wallet_id=uuid.uuid4(), actor_id=uuid.uuid4())

    results = WalletActivityLogService.get_distinct_actor_ids(
        wallet_id=wallet_id
    )

    assert set(results) == {actor_id}

def test_get_distinct_ip_addresses_excludes_nulls_and_duplicates(self):
    wallet_id = uuid.uuid4()
    create_activity_log(
        wallet_id=wallet_id,
        ip_address="192.0.2.1",
    )
    create_activity_log(
        wallet_id=wallet_id,
        ip_address="192.0.2.1",
    )
    create_activity_log(wallet_id=wallet_id, ip_address=None)
    create_activity_log(
        wallet_id=uuid.uuid4(),
        ip_address="192.0.2.2",
    )

    results = WalletActivityLogService.get_distinct_ip_addresses(
        wallet_id=wallet_id
    )

    assert set(results) == {"192.0.2.1"}

class TestSecurityReview:
def test_get_activity_for_security_review_returns_security_events(self):
wallet_id = uuid.uuid4()
failed = create_activity_log(
wallet_id=wallet_id,
outcome=WalletActivityLog.Outcome.FAILED,
)
denied = create_activity_log(
wallet_id=wallet_id,
outcome=WalletActivityLog.Outcome.DENIED,
)
high = create_activity_log(
wallet_id=wallet_id,
severity=WalletActivityLog.Severity.HIGH,
)
critical = create_activity_log(
wallet_id=wallet_id,
severity=WalletActivityLog.Severity.CRITICAL,
)
create_activity_log(
wallet_id=wallet_id,
outcome=WalletActivityLog.Outcome.SUCCESS,
severity=WalletActivityLog.Severity.INFO,
)
create_activity_log(
wallet_id=uuid.uuid4(),
outcome=WalletActivityLog.Outcome.FAILED,
)

Code
    results = WalletActivityLogService.get_activity_for_security_review(
        wallet_id=wallet_id
    )

    assert set(results) == {failed, denied, high, critical}

def test_security_review_applies_time_bounds_and_limit(self):
    wallet_id = uuid.uuid4()
    start = timezone.now() - timedelta(hours=1)
    end = timezone.now()
    outside = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=start - timedelta(minutes=1),
    )
    older = create_activity_log(
        wallet_id=wallet_id,
        severity=WalletActivityLog.Severity.HIGH,
        occurred_at=start + timedelta(minutes=5),
    )
    newer = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.DENIED,
        occurred_at=end - timedelta(minutes=1),
    )

    results = list(
        WalletActivityLogService.get_activity_for_security_review(
            wallet_id=wallet_id,
            start=start,
            end=end,
            limit=1,
        )
    )

    assert results == [newer]
    assert older not in results
    assert outside not in results

def test_get_events_for_security_review_returns_bounded_events(self):
    wallet_id = uuid.uuid4()
    first = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=timezone.now() - timedelta(minutes=2),
    )
    second = create_activity_log(
        wallet_id=wallet_id,
        severity=WalletActivityLog.Severity.CRITICAL,
        occurred_at=timezone.now() - timedelta(minutes=1),
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        outcome=WalletActivityLog.Outcome.FAILED,
    )

    results = list(
        WalletActivityLogService.get_events_for_security_review(
            wallet_id=wallet_id,
            limit=1,
        )
    )

    assert results == [second]
    assert first not in results

def test_security_review_rejects_invalid_limit(self):
    for limit in (0, -1, True, 1.5, "10"):
        with pytest.raises(ValidationError):
            WalletActivityLogService.get_activity_for_security_review(
                limit=limit
            )

def test_events_security_review_rejects_invalid_limit(self):
    with pytest.raises(ValidationError):
        WalletActivityLogService.get_events_for_security_review(
            limit=0
        )

class TestMetadataAndExport:
def test_get_by_metadata_value_matches_key_and_value(self):
wallet_id = uuid.uuid4()
matching = create_activity_log(
wallet_id=wallet_id,
metadata={"channel": "bank_transfer", "verified": True},
)
create_activity_log(
wallet_id=wallet_id,
metadata={"channel": "card", "verified": True},
)
create_activity_log(
wallet_id=uuid.uuid4(),
metadata={"channel": "bank_transfer"},
)

Code
    results = WalletActivityLogService.get_by_metadata_value(
        "channel",
        "bank_transfer",
        wallet_id=wallet_id,
    )

    assert list(results) == [matching]

def test_get_queryset_for_export_applies_wallet_and_time_filters(self):
    wallet_id = uuid.uuid4()
    start = timezone.now() - timedelta(hours=1)
    end = timezone.now()
    matching = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=start + timedelta(minutes=10),
    )
    create_activity_log(
        wallet_id=wallet_id,
        occurred_at=end + timedelta(minutes=1),
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        occurred_at=start + timedelta(minutes=10),
    )

    results = WalletActivityLogService.get_queryset_for_export(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

    assert list(results) == [matching]

def test_get_queryset_for_export_returns_queryset(self):
    create_activity_log()

    results = WalletActivityLogService.get_queryset_for_export()

    assert results.model is WalletActivityLog
    assert results.count() == 1

class TestServiceDelegation:
@pytest.mark.parametrize(
("service_method", "selector_method", "args", "kwargs"),
[
("get_queryset", "get_queryset", (), {}),
("get_by_id", "get_by_id", (uuid.uuid4(),), {}),
("get_by_wallet", "get_by_wallet", (uuid.uuid4(),), {}),
("get_by_actor", "get_by_actor", (uuid.uuid4(),), {}),
("get_by_actor_reference", "get_by_actor_reference", ("actor",), {}),
("get_by_actor_type", "get_by_actor_type", ("ADMIN",), {}),
("get_by_activity_type", "get_by_activity_type", ("OTHER",), {}),
("get_by_outcome", "get_by_outcome", ("FAILED",), {}),
("get_by_severity", "get_by_severity", ("HIGH",), {}),
("get_by_source", "get_by_source", ("API",), {}),
("get_by_reason_code", "get_by_reason_code", ("CODE",), {}),
("get_by_reference", "get_by_reference", ("REF",), {}),
("get_by_reference_type", "get_by_reference_type", ("transaction",), {}),
("get_by_reference_id", "get_by_reference_id", (uuid.uuid4(),), {}),
("get_by_request_id", "get_by_request_id", ("request",), {}),
("get_by_correlation_id", "get_by_correlation_id", ("correlation",), {}),
("get_by_ip_address", "get_by_ip_address", ("192.0.2.1",), {}),
("get_by_device_reference", "get_by_device_reference", ("device",), {}),
("get_by_session_reference", "get_by_session_reference", ("session",), {}),
(
"get_by_activity_reference",
"get_by_activity_reference",
("transaction", uuid.uuid4()),
{},
),
("get_anonymous_activity", "get_anonymous_activity", (), {}),
("get_successful", "get_successful", (), {}),
("get_failed", "get_failed", (), {}),
("get_denied", "get_denied", (), {}),
("get_pending", "get_pending", (), {}),
("get_partially_completed", "get_partially_completed", (), {}),
("get_cancelled", "get_cancelled", (), {}),
("get_high_severity", "get_high_severity", (), {}),
("get_critical", "get_critical", (), {}),
(
"get_for_wallet_and_activity_type",
"get_for_wallet_and_activity_type",
(uuid.uuid4(), "OTHER"),
{},
),
(
"get_for_wallet_and_outcome",
"get_for_wallet_and_outcome",
(uuid.uuid4(), "FAILED"),
{},
),
(
"get_in_time_range",
"get_in_time_range",
(timezone.now() - timedelta(hours=1), timezone.now()),
{},
),
("get_since", "get_since", (timezone.now(),), {}),
("get_until", "get_until", (timezone.now(),), {}),
("get_recent", "get_recent", (), {"limit": 5}),
(
"get_recent_for_wallet",
"get_recent_for_wallet",
(uuid.uuid4(),),
{"limit": 5},
),
(
"get_recent_for_actor",
"get_recent_for_actor",
(uuid.uuid4(),),
{"limit": 5},
),
("search", "search", ("activity",), {"limit": 5}),
(
"get_wallet_activity_summary",
"get_wallet_activity_summary",
(uuid.uuid4(),),
{},
),
("get_distinct_actor_ids", "get_distinct_actor_ids", (), {}),
(
"get_distinct_ip_addresses",
"get_distinct_ip_addresses",
(),
{},
),
(
"get_activity_for_security_review",
"get_activity_for_security_review",
(),
{"limit": 5},
),
(
"get_events_for_security_review",
"get_events_for_security_review",
(),
{"limit": 5},
),
(
"get_by_metadata_value",
"get_by_metadata_value",
("channel", "web"),
{},
),
(
"get_queryset_for_export",
"get_queryset_for_export",
(),
{},
),
],
)
def test_read_methods_delegate_to_selector(
self,
monkeypatch,
service_method,
selector_method,
args,
kwargs,
):
sentinel = object()
calls = []

Code
    def fake_selector_method(*received_args, **received_kwargs):
        calls.append((received_args, received_kwargs))
        return sentinel

    monkeypatch.setattr(
        WalletActivityLogService.selector,
        selector_method,
        fake_selector_method,
    )

    result = getattr(WalletActivityLogService, service_method)(
        *args,
        **kwargs,
    )

    assert result is sentinel
    assert calls == [(args, kwargs)]

def test_filter_logs_delegates_all_filters_to_selector(self, monkeypatch):
    sentinel = object()
    calls = []
    filters = {
        "wallet_id": uuid.uuid4(),
        "actor_id": uuid.uuid4(),
        "actor_type": "ADMIN",
        "actor_reference": "admin:1",
        "activity_type": "OTHER",
        "outcome": "FAILED",
        "severity": "HIGH",
        "source": "API",
        "reason_code": "CODE",
        "reference_type": "transaction",
        "reference_id": uuid.uuid4(),
        "reference": "REF-1",
        "request_id": "request-1",
        "correlation_id": "correlation-1",
        "ip_address": "192.0.2.1",
        "device_reference": "device-1",
        "session_reference": "session-1",
        "start": timezone.now() - timedelta(hours=1),
        "end": timezone.now(),
    }

    def fake_filter_logs(**kwargs):
        calls.append(kwargs)
        return sentinel

    monkeypatch.setattr(
        WalletActivityLogService.selector,
        "filter_logs",
        fake_filter_logs,
    )

    result = WalletActivityLogService.filter_logs(**filters)

    assert result is sentinel
    assert calls == [filters]

@pytest.mark.parametrize(
    "method_name",
    [
        "get_outcome_counts",
        "get_activity_type_counts",
        "get_severity_counts",
        "get_source_counts",
    ],
)
def test_count_methods_delegate_filter_arguments(
    self,
    monkeypatch,
    method_name,
):
    sentinel = object()
    calls = []
    filters = {
        "wallet_id": uuid.uuid4(),
        "start": timezone.now() - timedelta(hours=1),
        "end": timezone.now(),
    }

    def fake_method(**kwargs):
        calls.append(kwargs)
        return sentinel

    monkeypatch.setattr(
        WalletActivityLogService.selector,
        method_name,
        fake_method,
    )

    result = getattr(WalletActivityLogService, method_name)(**filters)

    assert result is sentinel
    assert calls == [filters]

@pytest.mark.parametrize(
    "method_name",
    [
        "get_distinct_actor_ids",
        "get_distinct_ip_addresses",
    ],
)
def test_distinct_value_methods_delegate_wallet_filter(
    self,
    monkeypatch,
    method_name,
):
    sentinel = object()
    wallet_id = uuid.uuid4()
    calls = []

    def fake_method(**kwargs):
        calls.append(kwargs)
        return sentinel

    monkeypatch.setattr(
        WalletActivityLogService.selector,
        method_name,
        fake_method,
    )

    result = getattr(WalletActivityLogService, method_name)(
        wallet_id=wallet_id
    )

    assert result is sentinel
    assert calls == [{"wallet_id": wallet_id}]