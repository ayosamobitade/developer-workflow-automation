from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_security_audit_log_selector import (
WalletSecurityAuditLogSelector,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def audit_log_factory():
"""Create valid security audit records with overridable attributes."""

def create(**overrides):
    occurred_at = overrides.pop("occurred_at", timezone.now())

    defaults = {
        "actor_type": WalletSecurityAuditLog.ActorType.SERVICE,
        "actor_reference": "security-service",
        "event_category": WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
        "event_type": "authentication.login",
        "description": "Authentication event recorded.",
        "outcome": WalletSecurityAuditLog.EventOutcome.SUCCESS,
        "severity": WalletSecurityAuditLog.Severity.INFO,
        "target_type": "account",
        "target_identifier": "account-001",
        "security_event_id": uuid.uuid4(),
        "device_id": uuid.uuid4(),
        "session_reference": "session-001",
        "correlation_id": "correlation-001",
        "request_id": "request-001",
        "ip_address": "192.0.2.10",
        "user_agent": "TestClient/1.0",
        "source": "wallet-api",
        "reason_code": "AUTHENTICATION_COMPLETED",
        "reason": "Authentication completed successfully.",
        "before_state": {"status": "anonymous"},
        "after_state": {"status": "authenticated"},
        "metadata": {"environment": "test"},
        "occurred_at": occurred_at,
    }
    defaults.update(overrides)

    return WalletSecurityAuditLog.objects.create(**defaults)

return create

class TestWalletSecurityAuditLogSelector:
def test_get_queryset_returns_all_records_with_related_objects_selected(
self,
audit_log_factory,
):
first = audit_log_factory(event_type="authentication.login")
second = audit_log_factory(event_type="device.registered")

    queryset = WalletSecurityAuditLogSelector.get_queryset()

    assert queryset.count() == 2
    assert {record.pk for record in queryset} == {first.pk, second.pk}
    assert {"wallet", "actor"}.issubset(
        queryset.query.select_related
    )

def test_all_returns_all_security_audit_records(self, audit_log_factory):
    first = audit_log_factory(event_type="authentication.login")
    second = audit_log_factory(event_type="device.registered")

    records = WalletSecurityAuditLogSelector.all()

    assert records.count() == 2
    assert {record.pk for record in records} == {first.pk, second.pk}

def test_get_by_id_returns_matching_record(self, audit_log_factory):
    record = audit_log_factory()

    result = WalletSecurityAuditLogSelector.get_by_id(record.pk)

    assert result == record

def test_get_by_id_accepts_string_uuid(self, audit_log_factory):
    record = audit_log_factory()

    result = WalletSecurityAuditLogSelector.get_by_id(str(record.pk))

    assert result == record

def test_get_by_id_returns_none_for_missing_record(self):
    result = WalletSecurityAuditLogSelector.get_by_id(uuid.uuid4())

    assert result is None

def test_get_by_id_or_raise_returns_matching_record(self, audit_log_factory):
    record = audit_log_factory()

    result = WalletSecurityAuditLogSelector.get_by_id_or_raise(record.pk)

    assert result == record

def test_get_by_id_or_raise_raises_for_missing_record(self):
    with pytest.raises(WalletSecurityAuditLog.DoesNotExist):
        WalletSecurityAuditLogSelector.get_by_id_or_raise(uuid.uuid4())

def test_filter_by_wallet_returns_no_records_for_unassociated_wallet(
    self,
    audit_log_factory,
):
    audit_log_factory(wallet=None)

    result = WalletSecurityAuditLogSelector.filter_by_wallet(
        uuid.uuid4()
    )

    assert not result.exists()

def test_filter_by_actor_returns_no_records_for_unassociated_actor(
    self,
    audit_log_factory,
):
    audit_log_factory(actor=None)

    result = WalletSecurityAuditLogSelector.filter_by_actor(
        uuid.uuid4()
    )

    assert not result.exists()

def test_filter_by_actor_type_returns_matching_records(
    self,
    audit_log_factory,
):
    service_record = audit_log_factory(
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
    )
    system_record = audit_log_factory(
        actor_type=WalletSecurityAuditLog.ActorType.SYSTEM,
    )

    result = WalletSecurityAuditLogSelector.filter_by_actor_type(
        WalletSecurityAuditLog.ActorType.SERVICE
    )

    assert list(result) == [service_record]
    assert system_record not in result

def test_filter_by_actor_reference_returns_exact_matches(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(actor_reference="payment-service")
    audit_log_factory(actor_reference="authentication-service")

    result = WalletSecurityAuditLogSelector.filter_by_actor_reference(
        "payment-service"
    )

    assert list(result) == [matching]

def test_filter_by_event_category_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        event_category=WalletSecurityAuditLog.EventCategory.DEVICE,
    )
    audit_log_factory(
        event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
    )

    result = WalletSecurityAuditLogSelector.filter_by_event_category(
        WalletSecurityAuditLog.EventCategory.DEVICE
    )

    assert list(result) == [matching]

def test_filter_by_event_type_returns_exact_matches(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(event_type="device.registered")
    audit_log_factory(event_type="device.removed")

    result = WalletSecurityAuditLogSelector.filter_by_event_type(
        "device.registered"
    )

    assert list(result) == [matching]

def test_filter_by_event_type_contains_is_case_insensitive(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(event_type="authentication.login")
    audit_log_factory(event_type="device.registered")

    result = WalletSecurityAuditLogSelector.filter_by_event_type_contains(
        "AUTHENTICATION"
    )

    assert list(result) == [matching]

def test_filter_by_outcome_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )
    audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    result = WalletSecurityAuditLogSelector.filter_by_outcome(
        WalletSecurityAuditLog.EventOutcome.DENIED
    )

    assert list(result) == [matching]

def test_filter_by_severity_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
    )
    audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.LOW,
    )

    result = WalletSecurityAuditLogSelector.filter_by_severity(
        WalletSecurityAuditLog.Severity.CRITICAL
    )

    assert list(result) == [matching]

def test_filter_security_incidents_returns_high_and_critical_records(
    self,
    audit_log_factory,
):
    high = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.HIGH,
    )
    critical = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
    )
    audit_log_factory(severity=WalletSecurityAuditLog.Severity.MEDIUM)

    result = WalletSecurityAuditLogSelector.filter_security_incidents()

    assert set(result) == {high, critical}

def test_filter_requiring_investigation_returns_matching_records(
    self,
    audit_log_factory,
):
    high_severity = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.HIGH,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )
    failed = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
    )
    denied = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.LOW,
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )
    blocked = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.BLOCKED,
    )
    audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    result = WalletSecurityAuditLogSelector.filter_requiring_investigation()

    assert set(result) == {high_severity, failed, denied, blocked}

def test_filter_failed_events_returns_only_failure_outcomes(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
    )
    audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )

    result = WalletSecurityAuditLogSelector.filter_failed_events()

    assert list(result) == [matching]

def test_filter_denied_events_returns_only_denied_outcomes(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )
    audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
    )

    result = WalletSecurityAuditLogSelector.filter_denied_events()

    assert list(result) == [matching]

def test_filter_blocked_events_returns_only_blocked_outcomes(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.BLOCKED,
    )
    audit_log_factory(
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    result = WalletSecurityAuditLogSelector.filter_blocked_events()

    assert list(result) == [matching]

def test_filter_by_target_returns_exact_target_matches(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        target_type="device",
        target_identifier="device-123",
    )
    audit_log_factory(
        target_type="device",
        target_identifier="device-456",
    )
    audit_log_factory(
        target_type="account",
        target_identifier="device-123",
    )

    result = WalletSecurityAuditLogSelector.filter_by_target(
        "device",
        "device-123",
    )

    assert list(result) == [matching]

def test_filter_by_target_type_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(target_type="device")
    audit_log_factory(target_type="account")

    result = WalletSecurityAuditLogSelector.filter_by_target_type(
        "device"
    )

    assert list(result) == [matching]

def test_filter_by_target_identifier_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(target_identifier="device-123")
    audit_log_factory(target_identifier="device-456")

    result = WalletSecurityAuditLogSelector.filter_by_target_identifier(
        "device-123"
    )

    assert list(result) == [matching]

def test_filter_by_security_event_returns_matching_records(
    self,
    audit_log_factory,
):
    security_event_id = uuid.uuid4()
    matching = audit_log_factory(security_event_id=security_event_id)
    audit_log_factory(security_event_id=uuid.uuid4())

    result = WalletSecurityAuditLogSelector.filter_by_security_event(
        security_event_id
    )

    assert list(result) == [matching]

def test_filter_by_security_event_accepts_string_uuid(
    self,
    audit_log_factory,
):
    security_event_id = uuid.uuid4()
    matching = audit_log_factory(security_event_id=security_event_id)

    result = WalletSecurityAuditLogSelector.filter_by_security_event(
        str(security_event_id)
    )

    assert list(result) == [matching]

def test_filter_by_device_returns_matching_records(
    self,
    audit_log_factory,
):
    device_id = uuid.uuid4()
    matching = audit_log_factory(device_id=device_id)
    audit_log_factory(device_id=uuid.uuid4())

    result = WalletSecurityAuditLogSelector.filter_by_device(device_id)

    assert list(result) == [matching]

def test_filter_by_session_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(session_reference="session-123")
    audit_log_factory(session_reference="session-456")

    result = WalletSecurityAuditLogSelector.filter_by_session(
        "session-123"
    )

    assert list(result) == [matching]

def test_filter_by_correlation_id_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(correlation_id="correlation-123")
    audit_log_factory(correlation_id="correlation-456")

    result = WalletSecurityAuditLogSelector.filter_by_correlation_id(
        "correlation-123"
    )

    assert list(result) == [matching]

def test_filter_by_request_id_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(request_id="request-123")
    audit_log_factory(request_id="request-456")

    result = WalletSecurityAuditLogSelector.filter_by_request_id(
        "request-123"
    )

    assert list(result) == [matching]

def test_filter_by_ip_address_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(ip_address="192.0.2.20")
    audit_log_factory(ip_address="192.0.2.21")

    result = WalletSecurityAuditLogSelector.filter_by_ip_address(
        "192.0.2.20"
    )

    assert list(result) == [matching]

def test_filter_by_source_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(source="wallet-api")
    audit_log_factory(source="admin-dashboard")

    result = WalletSecurityAuditLogSelector.filter_by_source(
        "wallet-api"
    )

    assert list(result) == [matching]

def test_filter_by_reason_code_returns_matching_records(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(reason_code="SUSPICIOUS_LOGIN")
    audit_log_factory(reason_code="AUTHENTICATION_COMPLETED")

    result = WalletSecurityAuditLogSelector.filter_by_reason_code(
        "SUSPICIOUS_LOGIN"
    )

    assert list(result) == [matching]

def test_filter_by_occurred_range_applies_both_inclusive_boundaries(
    self,
    audit_log_factory,
):
    start = timezone.now() - timedelta(hours=2)
    end = timezone.now()

    at_start = audit_log_factory(occurred_at=start)
    inside = audit_log_factory(
        occurred_at=start + timedelta(hours=1)
    )
    at_end = audit_log_factory(occurred_at=end)
    audit_log_factory(occurred_at=start - timedelta(seconds=1))
    audit_log_factory(occurred_at=end + timedelta(seconds=1))

    result = WalletSecurityAuditLogSelector.filter_by_occurred_range(
        start=start,
        end=end,
    )

    assert set(result) == {at_start, inside, at_end}

def test_filter_by_occurred_range_supports_start_only(
    self,
    audit_log_factory,
):
    start = timezone.now()
    matching = audit_log_factory(
        occurred_at=start + timedelta(minutes=1)
    )
    audit_log_factory(
        occurred_at=start - timedelta(minutes=1)
    )

    result = WalletSecurityAuditLogSelector.filter_by_occurred_range(
        start=start
    )

    assert list(result) == [matching]

def test_filter_by_occurred_range_supports_end_only(
    self,
    audit_log_factory,
):
    end = timezone.now()
    matching = audit_log_factory(
        occurred_at=end - timedelta(minutes=1)
    )
    audit_log_factory(
        occurred_at=end + timedelta(minutes=1)
    )

    result = WalletSecurityAuditLogSelector.filter_by_occurred_range(
        end=end
    )

    assert list(result) == [matching]

def test_filter_by_recorded_range_applies_inclusive_boundaries(
    self,
    audit_log_factory,
):
    first = audit_log_factory()
    second = audit_log_factory()

    recorded_times = list(
        WalletSecurityAuditLog.objects.filter(
            pk__in=(first.pk, second.pk)
        ).values_list("recorded_at", flat=True)
    )
    start = min(recorded_times)
    end = max(recorded_times)

    result = WalletSecurityAuditLogSelector.filter_by_recorded_range(
        start=start,
        end=end,
    )

    assert set(result) == {first, second}

def test_filter_by_recorded_range_supports_omitted_boundaries(
    self,
    audit_log_factory,
):
    record = audit_log_factory()

    assert list(
        WalletSecurityAuditLogSelector.filter_by_recorded_range()
    ) == list(WalletSecurityAuditLog.objects.all())

    assert record in WalletSecurityAuditLogSelector.filter_by_recorded_range(
        start=record.recorded_at
    )

    assert record in WalletSecurityAuditLogSelector.filter_by_recorded_range(
        end=record.recorded_at
    )

def test_filter_recent_orders_by_occurrence_and_recorded_time(
    self,
    audit_log_factory,
):
    older = audit_log_factory(
        occurred_at=timezone.now() - timedelta(hours=2)
    )
    newer = audit_log_factory(
        occurred_at=timezone.now() - timedelta(hours=1)
    )
    newest = audit_log_factory(occurred_at=timezone.now())

    result = list(WalletSecurityAuditLogSelector.filter_recent())

    assert result == [newest, newer, older]

def test_filter_recent_applies_since_boundary(
    self,
    audit_log_factory,
):
    since = timezone.now()
    matching = audit_log_factory(
        occurred_at=since + timedelta(minutes=1)
    )
    audit_log_factory(
        occurred_at=since - timedelta(minutes=1)
    )

    result = WalletSecurityAuditLogSelector.filter_recent(since=since)

    assert list(result) == [matching]

def test_filter_recent_applies_limit(self, audit_log_factory):
    records = [
        audit_log_factory(
            occurred_at=timezone.now() + timedelta(seconds=offset)
        )
        for offset in range(3)
    ]

    result = WalletSecurityAuditLogSelector.filter_recent(limit=2)

    assert len(result) == 2
    assert list(result) == records[-2:][::-1]

@pytest.mark.parametrize("limit", [0, -1, -10])
def test_filter_recent_rejects_non_positive_limit(self, limit):
    with pytest.raises(
        ValueError,
        match="limit must be a positive integer",
    ):
        WalletSecurityAuditLogSelector.filter_recent(limit=limit)

def test_filter_current_period_uses_supplied_start_and_end(
    self,
    audit_log_factory,
):
    start = timezone.now()
    end = start + timedelta(hours=2)

    matching = audit_log_factory(
        occurred_at=start + timedelta(hours=1)
    )
    audit_log_factory(
        occurred_at=start - timedelta(seconds=1)
    )
    audit_log_factory(
        occurred_at=end + timedelta(seconds=1)
    )

    result = WalletSecurityAuditLogSelector.filter_current_period(
        start=start,
        end=end,
    )

    assert list(result) == [matching]

def test_filter_current_period_defaults_end_to_current_time(
    self,
    audit_log_factory,
):
    start = timezone.now() - timedelta(hours=1)
    matching = audit_log_factory(
        occurred_at=timezone.now() - timedelta(minutes=1)
    )
    audit_log_factory(
        occurred_at=start - timedelta(minutes=1)
    )
    audit_log_factory(
        occurred_at=timezone.now() + timedelta(hours=1)
    )

    result = WalletSecurityAuditLogSelector.filter_current_period(
        start=start
    )

    assert list(result) == [matching]

def test_search_matches_event_type_case_insensitively(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(event_type="credential.password_changed")
    audit_log_factory(event_type="device.registered")

    result = WalletSecurityAuditLogSelector.search("PASSWORD")

    assert list(result) == [matching]

@pytest.mark.parametrize(
    "field,value,term",
    [
        ("description", "Unusual login location detected.", "unusual"),
        ("actor_reference", "external-service-42", "external-service"),
        ("target_type", "payment-instrument", "payment"),
        ("target_identifier", "resource-abc-123", "abc-123"),
        ("session_reference", "session-search-42", "search-42"),
        ("correlation_id", "correlation-search-42", "search-42"),
        ("request_id", "request-search-42", "search-42"),
        ("source", "security-monitor", "monitor"),
        ("reason_code", "SUSPICIOUS_DEVICE", "suspicious"),
        ("reason", "Access was blocked by policy.", "blocked by policy"),
        ("ip_address", "203.0.113.42", "203.0.113.42"),
    ],
)
def test_search_matches_supported_human_readable_fields(
    self,
    audit_log_factory,
    field,
    value,
    term,
):
    matching = audit_log_factory(**{field: value})
    audit_log_factory(**{field: f"unrelated-{field}"})

    result = WalletSecurityAuditLogSelector.search(term)

    assert list(result) == [matching]

@pytest.mark.parametrize("term", ["", " ", "   ", "\t"])
def test_search_returns_empty_queryset_for_blank_term(
    self,
    audit_log_factory,
    term,
):
    audit_log_factory()

    result = WalletSecurityAuditLogSelector.search(term)

    assert not result.exists()

def test_search_strips_surrounding_whitespace(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(event_type="authentication.login")

    result = WalletSecurityAuditLogSelector.search(
        "  authentication.login  "
    )

    assert list(result) == [matching]

def test_search_does_not_search_json_metadata_or_state_snapshots(
    self,
    audit_log_factory,
):
    audit_log_factory(
        metadata={"search-secret": "metadata-only-value"},
        before_state={"search-secret": "before-only-value"},
        after_state={"search-secret": "after-only-value"},
    )

    assert not WalletSecurityAuditLogSelector.search(
        "metadata-only-value"
    ).exists()
    assert not WalletSecurityAuditLogSelector.search(
        "before-only-value"
    ).exists()
    assert not WalletSecurityAuditLogSelector.search(
        "after-only-value"
    ).exists()

def test_filter_by_criteria_applies_multiple_exact_filters(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="fraud-monitor",
        event_category=WalletSecurityAuditLog.EventCategory.FRAUD,
        event_type="fraud.suspicious_activity",
        outcome=WalletSecurityAuditLog.EventOutcome.DETECTED,
        severity=WalletSecurityAuditLog.Severity.HIGH,
        target_type="transaction",
        target_identifier="transaction-123",
        session_reference="fraud-session",
        correlation_id="fraud-correlation",
        request_id="fraud-request",
        ip_address="203.0.113.50",
        source="fraud-engine",
        reason_code="SUSPICIOUS_ACTIVITY",
    )
    audit_log_factory(
        event_category=WalletSecurityAuditLog.EventCategory.FRAUD,
        event_type="fraud.suspicious_activity",
        severity=WalletSecurityAuditLog.Severity.LOW,
    )

    result = WalletSecurityAuditLogSelector.filter_by_criteria(
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="fraud-monitor",
        event_category=WalletSecurityAuditLog.EventCategory.FRAUD,
        event_type="fraud.suspicious_activity",
        outcome=WalletSecurityAuditLog.EventOutcome.DETECTED,
        severity=WalletSecurityAuditLog.Severity.HIGH,
        target_type="transaction",
        target_identifier="transaction-123",
        session_reference="fraud-session",
        correlation_id="fraud-correlation",
        request_id="fraud-request",
        ip_address="203.0.113.50",
        source="fraud-engine",
        reason_code="SUSPICIOUS_ACTIVITY",
    )

    assert list(result) == [matching]

def test_filter_by_criteria_applies_uuid_filters(
    self,
    audit_log_factory,
):
    security_event_id = uuid.uuid4()
    device_id = uuid.uuid4()
    matching = audit_log_factory(
        security_event_id=security_event_id,
        device_id=device_id,
    )
    audit_log_factory(
        security_event_id=uuid.uuid4(),
        device_id=device_id,
    )

    result = WalletSecurityAuditLogSelector.filter_by_criteria(
        security_event_id=str(security_event_id),
        device_id=str(device_id),
    )

    assert list(result) == [matching]

def test_filter_by_criteria_applies_occurred_time_boundaries(
    self,
    audit_log_factory,
):
    start = timezone.now()
    end = start + timedelta(hours=2)

    matching = audit_log_factory(
        occurred_at=start + timedelta(hours=1)
    )
    audit_log_factory(
        occurred_at=start - timedelta(seconds=1)
    )
    audit_log_factory(
        occurred_at=end + timedelta(seconds=1)
    )

    result = WalletSecurityAuditLogSelector.filter_by_criteria(
        occurred_after=start,
        occurred_before=end,
    )

    assert list(result) == [matching]

def test_filter_by_criteria_applies_recorded_time_boundaries(
    self,
    audit_log_factory,
):
    first = audit_log_factory()
    second = audit_log_factory()

    recorded_times = list(
        WalletSecurityAuditLog.objects.filter(
            pk__in=(first.pk, second.pk)
        ).values_list("recorded_at", flat=True)
    )
    start = min(recorded_times)
    end = max(recorded_times)

    result = WalletSecurityAuditLogSelector.filter_by_criteria(
        recorded_after=start,
        recorded_before=end,
    )

    assert set(result) == {first, second}

def test_filter_by_criteria_ignores_none_values(
    self,
    audit_log_factory,
):
    first = audit_log_factory(event_type="authentication.login")
    second = audit_log_factory(event_type="device.registered")

    result = WalletSecurityAuditLogSelector.filter_by_criteria()

    assert set(result) == {first, second}

def test_filter_by_criteria_preserves_explicit_empty_strings(
    self,
    audit_log_factory,
):
    matching = audit_log_factory(
        actor_reference="",
        target_type="",
        target_identifier="",
        session_reference="",
        correlation_id="",
        request_id="",
        source="",
        reason_code="",
    )
    audit_log_factory(actor_reference="external-service")

    result = WalletSecurityAuditLogSelector.filter_by_criteria(
        actor_reference="",
        target_type="",
        target_identifier="",
        session_reference="",
        correlation_id="",
        request_id="",
        source="",
        reason_code="",
    )

    assert list(result) == [matching]

def test_for_wallet_security_review_returns_empty_for_unknown_wallet(
    self,
    audit_log_factory,
):
    audit_log_factory(wallet=None)

    result = WalletSecurityAuditLogSelector.for_wallet_security_review(
        uuid.uuid4()
    )

    assert not result.exists()

def test_for_wallet_security_review_applies_time_range(
    self,
    audit_log_factory,
):
    wallet_id = uuid.uuid4()
    start = timezone.now()
    end = start + timedelta(hours=2)

    matching = audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=start + timedelta(hours=1),
    )
    audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=start - timedelta(seconds=1),
    )
    audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=end + timedelta(seconds=1),
    )
    audit_log_factory(
        wallet_id=uuid.uuid4(),
        occurred_at=start + timedelta(hours=1),
    )

    result = WalletSecurityAuditLogSelector.for_wallet_security_review(
        wallet_id,
        start=start,
        end=end,
    )

    assert list(result) == [matching]

def test_for_wallet_security_review_orders_newest_first(
    self,
    audit_log_factory,
):
    wallet_id = uuid.uuid4()
    older = audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    newest = audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=timezone.now(),
    )

    result = WalletSecurityAuditLogSelector.for_wallet_security_review(
        wallet_id
    )

    assert list(result) == [newest, newer, older]

def test_for_actor_security_review_returns_empty_for_unknown_actor(
    self,
    audit_log_factory,
):
    audit_log_factory(actor=None)

    result = WalletSecurityAuditLogSelector.for_actor_security_review(
        uuid.uuid4()
    )

    assert not result.exists()

def test_for_actor_security_review_applies_time_range(
    self,
    audit_log_factory,
):
    actor_id = uuid.uuid4()
    start = timezone.now()
    end = start + timedelta(hours=2)

    matching = audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=start + timedelta(hours=1),
    )
    audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=start - timedelta(seconds=1),
    )
    audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=end + timedelta(seconds=1),
    )
    audit_log_factory(
        actor_id=uuid.uuid4(),
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=start + timedelta(hours=1),
    )

    result = WalletSecurityAuditLogSelector.for_actor_security_review(
        actor_id,
        start=start,
        end=end,
    )

    assert list(result) == [matching]

def test_for_actor_security_review_orders_newest_first(
    self,
    audit_log_factory,
):
    actor_id = uuid.uuid4()
    older = audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    newest = audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=timezone.now(),
    )

    result = WalletSecurityAuditLogSelector.for_actor_security_review(
        actor_id
    )

    assert list(result) == [newest, newer, older]

def test_latest_for_wallet_returns_none_for_unknown_wallet(
    self,
    audit_log_factory,
):
    audit_log_factory(wallet=None)

    result = WalletSecurityAuditLogSelector.latest_for_wallet(
        uuid.uuid4()
    )

    assert result is None

def test_latest_for_wallet_returns_newest_record(
    self,
    audit_log_factory,
):
    wallet_id = uuid.uuid4()
    audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    newest = audit_log_factory(
        wallet_id=wallet_id,
        occurred_at=timezone.now(),
    )

    result = WalletSecurityAuditLogSelector.latest_for_wallet(wallet_id)

    assert result == newest

def test_latest_for_actor_returns_none_for_unknown_actor(
    self,
    audit_log_factory,
):
    audit_log_factory(actor=None)

    result = WalletSecurityAuditLogSelector.latest_for_actor(
        uuid.uuid4()
    )

    assert result is None

def test_latest_for_actor_returns_newest_record(
    self,
    audit_log_factory,
):
    actor_id = uuid.uuid4()
    audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    newest = audit_log_factory(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        occurred_at=timezone.now(),
    )

    result = WalletSecurityAuditLogSelector.latest_for_actor(actor_id)

    assert result == newest

def test_latest_security_incidents_returns_high_and_critical_only(
    self,
    audit_log_factory,
):
    high = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.HIGH,
        occurred_at=timezone.now() - timedelta(minutes=1),
    )
    critical = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
        occurred_at=timezone.now(),
    )
    audit_log_factory(severity=WalletSecurityAuditLog.Severity.MEDIUM)

    result = WalletSecurityAuditLogSelector.latest_security_incidents()

    assert list(result) == [critical, high]

def test_latest_security_incidents_applies_limit(
    self,
    audit_log_factory,
):
    records = [
        audit_log_factory(
            severity=WalletSecurityAuditLog.Severity.HIGH,
            occurred_at=timezone.now() + timedelta(seconds=offset),
        )
        for offset in range(3)
    ]

    result = WalletSecurityAuditLogSelector.latest_security_incidents(
        limit=2
    )

    assert len(result) == 2
    assert list(result) == records[-2:][::-1]

@pytest.mark.parametrize("limit", [0, -1, -100])
def test_latest_security_incidents_rejects_non_positive_limit(
    self,
    limit,
):
    with pytest.raises(
        ValueError,
        match="limit must be a positive integer",
    ):
        WalletSecurityAuditLogSelector.latest_security_incidents(
            limit=limit
        )

def test_latest_events_requiring_investigation_returns_matching_records(
    self,
    audit_log_factory,
):
    critical = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )
    denied = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )
    ordinary = audit_log_factory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    result = (
        WalletSecurityAuditLogSelector.latest_events_requiring_investigation()
    )

    assert set(result) == {critical, denied}
    assert ordinary not in result

def test_latest_events_requiring_investigation_applies_limit(
    self,
    audit_log_factory,
):
    records = [
        audit_log_factory(
            severity=WalletSecurityAuditLog.Severity.HIGH,
            occurred_at=timezone.now() + timedelta(seconds=offset),
        )
        for offset in range(3)
    ]

    result = (
        WalletSecurityAuditLogSelector.latest_events_requiring_investigation(
            limit=2
        )
    )

    assert len(result) == 2
    assert list(result) == records[-2:][::-1]

@pytest.mark.parametrize("limit", [0, -1, -100])
def test_latest_events_requiring_investigation_rejects_non_positive_limit(
    self,
    limit,
):
    with pytest.raises(
        ValueError,
        match="limit must be a positive integer",
    ):
        WalletSecurityAuditLogSelector.latest_events_requiring_investigation(
            limit=limit
        )