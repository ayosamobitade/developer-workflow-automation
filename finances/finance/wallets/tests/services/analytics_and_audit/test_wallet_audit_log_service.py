from future import annotations

from datetime import timedelta
from unittest.mock import Mock
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_audit_log import (
WalletAuditLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_audit_log_selector import (
WalletAuditLogSelector,
)
from core.finance.wallets.services.analytics_and_audit.wallet_audit_log_service import (
WalletAuditLogService,
)

pytestmark = pytest.mark.django_db

class TestWalletAuditLogServiceCreate:
def test_create_persists_a_valid_audit_record(self):
audit_log = WalletAuditLogService.create(
event_category=WalletAuditLog.EventCategory.WALLET,
event_type="wallet.created",
description="Wallet created successfully.",
outcome=WalletAuditLog.EventOutcome.SUCCESS,
severity=WalletAuditLog.Severity.INFO,
target_type="Wallet",
target_identifier="wallet-001",
correlation_id="correlation-001",
request_id="request-001",
ip_address="192.0.2.10",
user_agent="WalletServiceTest/1.0",
source="wallets.tests",
before_state={"status": "PENDING"},
after_state={"status": "ACTIVE"},
metadata={"operation": "creation"},
)

Code
    assert isinstance(audit_log, WalletAuditLog)
    assert isinstance(audit_log.id, UUID)
    assert audit_log.pk is not None
    assert audit_log.wallet is None
    assert audit_log.actor is None
    assert audit_log.event_category == WalletAuditLog.EventCategory.WALLET
    assert audit_log.event_type == "wallet.created"
    assert audit_log.description == "Wallet created successfully."
    assert audit_log.outcome == WalletAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletAuditLog.Severity.INFO
    assert audit_log.target_type == "Wallet"
    assert audit_log.target_identifier == "wallet-001"
    assert audit_log.correlation_id == "correlation-001"
    assert audit_log.request_id == "request-001"
    assert audit_log.ip_address == "192.0.2.10"
    assert audit_log.user_agent == "WalletServiceTest/1.0"
    assert audit_log.source == "wallets.tests"
    assert audit_log.before_state == {"status": "PENDING"}
    assert audit_log.after_state == {"status": "ACTIVE"}
    assert audit_log.metadata == {"operation": "creation"}
    assert audit_log.occurred_at is not None
    assert audit_log.recorded_at is not None

    persisted = WalletAuditLog.objects.get(pk=audit_log.pk)
    assert persisted.event_type == "wallet.created"
    assert persisted.metadata == {"operation": "creation"}

def test_create_uses_model_defaults_for_optional_values(self):
    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.updated",
    )

    assert audit_log.description == ""
    assert audit_log.outcome == WalletAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletAuditLog.Severity.INFO
    assert audit_log.target_type == ""
    assert audit_log.target_identifier == ""
    assert audit_log.correlation_id == ""
    assert audit_log.request_id == ""
    assert audit_log.ip_address is None
    assert audit_log.user_agent == ""
    assert audit_log.source == ""
    assert audit_log.before_state is None
    assert audit_log.after_state is None
    assert audit_log.metadata == {}

def test_create_converts_none_metadata_to_empty_dictionary(self):
    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.metadata.defaulted",
        metadata=None,
    )

    assert audit_log.metadata == {}

def test_create_preserves_explicit_empty_metadata(self):
    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.metadata.empty",
        metadata={},
    )

    assert audit_log.metadata == {}

def test_create_accepts_list_json_values(self):
    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.state.list",
        before_state=["PENDING", "ACTIVE"],
        after_state=["ACTIVE"],
        metadata=["automated", "wallet"],
    )

    assert audit_log.before_state == ["PENDING", "ACTIVE"]
    assert audit_log.after_state == ["ACTIVE"]
    assert audit_log.metadata == ["automated", "wallet"]

def test_create_uses_supplied_occurred_at(self):
    occurred_at = timezone.now() - timedelta(days=2)

    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.backdated",
        occurred_at=occurred_at,
    )

    assert audit_log.occurred_at == occurred_at

def test_create_generates_occurred_at_when_not_supplied(self):
    before_creation = timezone.now()

    audit_log = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.timestamp.generated",
    )

    after_creation = timezone.now()

    assert before_creation <= audit_log.occurred_at <= after_creation

@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    [
        ("event_type", ""),
        ("event_type", "   "),
        ("event_type", " wallet.created"),
        ("event_type", "wallet.created "),
        ("before_state", "not-json"),
        ("before_state", 123),
        ("after_state", "not-json"),
        ("after_state", False),
        ("metadata", "not-json"),
        ("metadata", 123),
    ],
)
def test_create_rejects_invalid_model_data(
    self,
    field_name,
    invalid_value,
):
    valid_data = {
        "event_category": WalletAuditLog.EventCategory.WALLET,
        "event_type": "wallet.valid",
    }
    valid_data[field_name] = invalid_value

    with pytest.raises(ValidationError):
        WalletAuditLogService.create(**valid_data)

    assert not WalletAuditLog.objects.filter(
        event_type="wallet.valid"
    ).exists()

def test_create_rejects_missing_required_event_category(self):
    with pytest.raises(TypeError):
        WalletAuditLogService.create(
            event_type="wallet.category.missing",
        )

def test_create_rejects_missing_required_event_type(self):
    with pytest.raises(TypeError):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
        )

def test_create_rejects_invalid_event_category(self):
    with pytest.raises(ValidationError):
        WalletAuditLogService.create(
            event_category="INVALID_CATEGORY",
            event_type="wallet.invalid.category",
        )

def test_create_rejects_invalid_outcome(self):
    with pytest.raises(ValidationError):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
            event_type="wallet.invalid.outcome",
            outcome="INVALID_OUTCOME",
        )

def test_create_rejects_invalid_severity(self):
    with pytest.raises(ValidationError):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
            event_type="wallet.invalid.severity",
            severity="INVALID_SEVERITY",
        )

def test_create_rejects_invalid_ip_address(self):
    with pytest.raises(ValidationError):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
            event_type="wallet.invalid.ip",
            ip_address="not-an-ip-address",
        )

def test_create_rejects_unknown_arguments(self):
    with pytest.raises(TypeError):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
            event_type="wallet.unknown.argument",
            unsupported_field="value",
        )

def test_create_persists_distinct_audit_events(self):
    first = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.first",
    )
    second = WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.second",
    )

    assert first.pk != second.pk
    assert WalletAuditLog.objects.count() == 2

class TestWalletAuditLogServiceRecordEvent:
def test_record_event_delegates_to_create(self, monkeypatch):
expected = Mock(spec=WalletAuditLog)
create_mock = Mock(return_value=expected)

Code
    monkeypatch.setattr(
        WalletAuditLogService,
        "create",
        create_mock,
    )

    result = WalletAuditLogService.record_event(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        event_type="wallet.login.failed",
        description="Failed wallet login.",
        severity=WalletAuditLog.Severity.WARNING,
        metadata={"reason": "invalid_credentials"},
    )

    assert result is expected
    create_mock.assert_called_once_with(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        event_type="wallet.login.failed",
        description="Failed wallet login.",
        severity=WalletAuditLog.Severity.WARNING,
        metadata={"reason": "invalid_credentials"},
    )

def test_record_event_persists_a_valid_event(self):
    audit_log = WalletAuditLogService.record_event(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        event_type="wallet.security.alert",
        outcome=WalletAuditLog.EventOutcome.FAILURE,
        severity=WalletAuditLog.Severity.CRITICAL,
    )

    assert audit_log.pk is not None
    assert audit_log.event_category == WalletAuditLog.EventCategory.SECURITY
    assert audit_log.event_type == "wallet.security.alert"
    assert audit_log.outcome == WalletAuditLog.EventOutcome.FAILURE
    assert audit_log.severity == WalletAuditLog.Severity.CRITICAL

class TestWalletAuditLogServiceRetrieval:
@pytest.fixture
def selector_delegation_cases(self):
now = timezone.now()
identifier = UUID("12345678-1234-5678-1234-567812345678")
actor = Mock()
wallet = Mock()
expected_queryset = Mock(name="expected_queryset")

Code
    return [
        ("get_by_id", "get_by_id", (identifier,), {}),
        ("all", "all", (), {}),
        ("filter", "filter", (), {"event_type": "wallet.created"}),
        ("search", "search", ("wallet",), {}),
        ("filter_by_wallet", "filter_by_wallet", (identifier,), {}),
        ("filter_by_actor", "filter_by_actor", (actor,), {}),
        (
            "filter_by_event_category",
            "filter_by_event_category",
            (WalletAuditLog.EventCategory.WALLET,),
            {},
        ),
        (
            "filter_by_event_type",
            "filter_by_event_type",
            ("wallet.created",),
            {},
        ),
        (
            "filter_by_event_types",
            "filter_by_event_types",
            (["wallet.created", "wallet.updated"],),
            {},
        ),
        (
            "filter_by_outcome",
            "filter_by_outcome",
            (WalletAuditLog.EventOutcome.FAILURE,),
            {},
        ),
        (
            "filter_by_severity",
            "filter_by_severity",
            (WalletAuditLog.Severity.CRITICAL,),
            {},
        ),
        (
            "filter_by_target",
            "filter_by_target",
            ("Wallet", "wallet-001"),
            {},
        ),
        (
            "filter_by_correlation_id",
            "filter_by_correlation_id",
            ("correlation-001",),
            {},
        ),
        (
            "filter_by_request_id",
            "filter_by_request_id",
            ("request-001",),
            {},
        ),
        (
            "filter_by_source",
            "filter_by_source",
            ("wallets.api",),
            {},
        ),
        (
            "filter_occurred_between",
            "filter_occurred_between",
            (now - timedelta(days=1), now),
            {},
        ),
        (
            "filter_recorded_between",
            "filter_recorded_between",
            (now - timedelta(days=1), now),
            {},
        ),
        ("filter_critical_events", "filter_critical_events", (), {}),
        ("filter_failed_events", "filter_failed_events", (), {}),
        ("filter_denied_events", "filter_denied_events", (), {}),
        ("filter_security_events", "filter_security_events", (), {}),
        (
            "filter_transaction_events",
            "filter_transaction_events",
            (),
            {},
        ),
        (
            "filter_events_requiring_attention",
            "filter_events_requiring_attention",
            (),
            {},
        ),
        (
            "filter_by_metadata_key",
            "filter_by_metadata_key",
            ("operation",),
            {},
        ),
        (
            "filter_by_metadata",
            "filter_by_metadata",
            (),
            {"operation": "creation"},
        ),
        (
            "filter_by_before_state",
            "filter_by_before_state",
            (),
            {"status": "PENDING"},
        ),
        (
            "filter_by_after_state",
            "filter_by_after_state",
            (),
            {"status": "ACTIVE"},
        ),
        ("latest", "latest", (), {"limit": 25}),
        (
            "latest_for_wallet",
            "latest_for_wallet",
            (wallet,),
            {"limit": 10},
        ),
        (
            "latest_for_actor",
            "latest_for_actor",
            (actor,),
            {"limit": 10},
        ),
        ("count_for_wallet", "count_for_wallet", (wallet,), {}),
        ("count_for_actor", "count_for_actor", (actor,), {}),
        (
            "exists_for_correlation_id",
            "exists_for_correlation_id",
            ("correlation-001",),
            {},
        ),
        (
            "exists_for_request_id",
            "exists_for_request_id",
            ("request-001",),
            {},
        ),
    ]

@pytest.mark.parametrize(
    ("service_method", "selector_method"),
    [
        ("get_by_id", "get_by_id"),
        ("all", "all"),
        ("filter", "filter"),
        ("search", "search"),
        ("filter_by_wallet", "filter_by_wallet"),
        ("filter_by_actor", "filter_by_actor"),
        ("filter_by_event_category", "filter_by_event_category"),
        ("filter_by_event_type", "filter_by_event_type"),
        ("filter_by_event_types", "filter_by_event_types"),
        ("filter_by_outcome", "filter_by_outcome"),
        ("filter_by_severity", "filter_by_severity"),
        ("filter_by_target", "filter_by_target"),
        ("filter_by_correlation_id", "filter_by_correlation_id"),
        ("filter_by_request_id", "filter_by_request_id"),
        ("filter_by_source", "filter_by_source"),
        ("filter_occurred_between", "filter_occurred_between"),
        ("filter_recorded_between", "filter_recorded_between"),
        ("filter_critical_events", "filter_critical_events"),
        ("filter_failed_events", "filter_failed_events"),
        ("filter_denied_events", "filter_denied_events"),
        ("filter_security_events", "filter_security_events"),
        ("filter_transaction_events", "filter_transaction_events"),
        (
            "filter_events_requiring_attention",
            "filter_events_requiring_attention",
        ),
        ("filter_by_metadata_key", "filter_by_metadata_key"),
        ("filter_by_metadata", "filter_by_metadata"),
        ("filter_by_before_state", "filter_by_before_state"),
        ("filter_by_after_state", "filter_by_after_state"),
        ("latest", "latest"),
        ("latest_for_wallet", "latest_for_wallet"),
        ("latest_for_actor", "latest_for_actor"),
        ("count_for_wallet", "count_for_wallet"),
        ("count_for_actor", "count_for_actor"),
        (
            "exists_for_correlation_id",
            "exists_for_correlation_id",
        ),
        ("exists_for_request_id", "exists_for_request_id"),
    ],
)
def test_retrieval_methods_delegate_to_selector(
    self,
    service_method,
    selector_method,
    selector_delegation_cases,
    monkeypatch,
):
    case = next(
        case
        for case in selector_delegation_cases
        if case[0] == service_method
    )
    _, _, args, kwargs = case
    expected = Mock(name="selector_result")
    selector_mock = Mock(return_value=expected)

    monkeypatch.setattr(
        WalletAuditLogSelector,
        selector_method,
        selector_mock,
    )

    result = getattr(WalletAuditLogService, service_method)(
        *args,
        **kwargs,
    )

    assert result is expected
    selector_mock.assert_called_once_with(*args, **kwargs)

def test_get_by_id_returns_none_when_record_does_not_exist(self):
    result = WalletAuditLogService.get_by_id(
        UUID("12345678-1234-5678-1234-567812345678")
    )

    assert result is None

def test_all_returns_queryset(self):
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.created",
    )

    result = WalletAuditLogService.all()

    assert result.count() == 1
    assert result.first().event_type == "wallet.created"

def test_filter_returns_matching_records(self):
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.created",
    )
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        event_type="wallet.login.failed",
    )

    result = WalletAuditLogService.filter(
        event_category=WalletAuditLog.EventCategory.WALLET,
    )

    assert result.count() == 1
    assert result.first().event_type == "wallet.created"

def test_search_returns_matching_records(self):
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.created",
        description="A new wallet was created.",
    )
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        event_type="security.login",
        description="A security event occurred.",
    )

    result = WalletAuditLogService.search("created")

    assert result.count() == 1
    assert result.first().event_type == "wallet.created"

def test_latest_respects_limit(self):
    for index in range(3):
        WalletAuditLogService.create(
            event_category=WalletAuditLog.EventCategory.WALLET,
            event_type=f"wallet.event.{index}",
            occurred_at=timezone.now() + timedelta(seconds=index),
        )

    result = WalletAuditLogService.latest(limit=2)

    assert result.count() == 2

def test_count_for_wallet_returns_zero_for_unassociated_records(self):
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.without_relation",
    )

    assert WalletAuditLogService.count_for_wallet(
        UUID("12345678-1234-5678-1234-567812345678")
    ) == 0

def test_count_for_actor_returns_zero_for_unassociated_records(self):
    WalletAuditLogService.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.without_actor",
    )

    assert WalletAuditLogService.count_for_actor(
        UUID("12345678-1234-5678-1234-567812345678")
    ) == 0

def test_exists_methods_return_false_when_identifiers_are_missing(self):
    assert not WalletAuditLogService.exists_for_correlation_id(
        "missing-correlation"
    )
    assert not WalletAuditLogService.exists_for_request_id(
        "missing-request"
    )