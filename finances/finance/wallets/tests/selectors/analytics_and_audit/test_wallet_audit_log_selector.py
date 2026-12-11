from datetime import timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_audit_log import (
WalletAuditLog,
)
from core.finance.wallets.models.wallet_registry.wallet import Wallet
from core.finance.wallets.selectors.analytics_and_audit.wallet_audit_log_selector import (
WalletAuditLogSelector,
)

User = get_user_model()

@pytest.fixture
def audit_actor(db):
return User.objects.create_user(
email=f"audit-actor-{uuid4().hex[:10]}@example.com",
password="test-password",
)

@pytest.fixture
def audit_wallet(db):
"""
Create the minimum valid wallet using the model's declared fields.

Code
If Wallet has additional mandatory fields, replace this fixture with
the project's existing WalletFactory.
"""
return Wallet.objects.create()

@pytest.fixture
def audit_log_factory(db):
def create(**overrides):
defaults = {
"event_category": WalletAuditLog.EventCategory.WALLET,
"event_type": "wallet.created",
"description": "Wallet created successfully",
"outcome": WalletAuditLog.EventOutcome.SUCCESS,
"severity": WalletAuditLog.Severity.INFO,
"target_type": "Wallet",
"target_identifier": "wallet-001",
"correlation_id": "correlation-001",
"request_id": "request-001",
"ip_address": "192.0.2.10",
"user_agent": "pytest-client",
"source": "wallets.api",
"before_state": None,
"after_state": {"status": "active"},
"metadata": {"operation": "creation"},
"occurred_at": timezone.now(),
}
defaults.update(overrides)
return WalletAuditLog.objects.create(**defaults)

Code
return create

@pytest.fixture
def audit_logs(audit_log_factory, audit_actor, audit_wallet):
now = timezone.now()

Code
return {
    "success": audit_log_factory(
        wallet=audit_wallet,
        actor=audit_actor,
        event_type="wallet.created",
        event_category=WalletAuditLog.EventCategory.WALLET,
        outcome=WalletAuditLog.EventOutcome.SUCCESS,
        severity=WalletAuditLog.Severity.INFO,
        occurred_at=now - timedelta(minutes=5),
        correlation_id="correlation-success",
        request_id="request-success",
        metadata={"operation": "creation", "channel": "web"},
    ),
    "failure": audit_log_factory(
        wallet=audit_wallet,
        actor=audit_actor,
        event_type="transaction.failed",
        event_category=WalletAuditLog.EventCategory.TRANSACTION,
        outcome=WalletAuditLog.EventOutcome.FAILURE,
        severity=WalletAuditLog.Severity.ERROR,
        occurred_at=now - timedelta(minutes=4),
        correlation_id="correlation-failure",
        request_id="request-failure",
        target_type="Transaction",
        target_identifier="transaction-001",
        description="Transaction processing failed",
        metadata={"operation": "transfer", "channel": "mobile"},
    ),
    "denied": audit_log_factory(
        wallet=None,
        actor=audit_actor,
        event_type="security.access_denied",
        event_category=WalletAuditLog.EventCategory.SECURITY,
        outcome=WalletAuditLog.EventOutcome.DENIED,
        severity=WalletAuditLog.Severity.WARNING,
        occurred_at=now - timedelta(minutes=3),
        correlation_id="correlation-denied",
        request_id="request-denied",
        target_type="Wallet",
        target_identifier="wallet-002",
        description="Access denied for wallet",
        source="wallets.security",
        ip_address="198.51.100.20",
        metadata={"operation": "access", "reason": "unauthorized"},
    ),
    "critical": audit_log_factory(
        wallet=audit_wallet,
        actor=None,
        event_type="wallet.integrity_violation",
        event_category=WalletAuditLog.EventCategory.SECURITY,
        outcome=WalletAuditLog.EventOutcome.SUCCESS,
        severity=WalletAuditLog.Severity.CRITICAL,
        occurred_at=now - timedelta(minutes=2),
        correlation_id="correlation-critical",
        request_id="request-critical",
        description="Wallet integrity check raised a critical alert",
        source="wallets.monitoring",
        metadata={"operation": "integrity_check"},
    ),
    "unassociated": audit_log_factory(
        wallet=None,
        actor=None,
        event_type="reconciliation.completed",
        event_category=WalletAuditLog.EventCategory.RECONCILIATION,
        outcome=WalletAuditLog.EventOutcome.SUCCESS,
        severity=WalletAuditLog.Severity.INFO,
        occurred_at=now - timedelta(minutes=1),
        correlation_id="correlation-reconciliation",
        request_id="request-reconciliation",
        target_type="Reconciliation",
        target_identifier="reconciliation-001",
        metadata={"operation": "reconciliation", "completed": True},
    ),
}

@pytest.mark.django_db
class TestWalletAuditLogSelectorBase:
def test_base_queryset_returns_queryset(self, audit_logs):
queryset = WalletAuditLogSelector.base_queryset()

Code
    assert isinstance(queryset, QuerySet)
    assert queryset.model is WalletAuditLog

def test_base_queryset_selects_wallet_and_actor(self, audit_logs):
    queryset = WalletAuditLogSelector.base_queryset()

    assert {"wallet", "actor"}.issubset(
        queryset.query.select_related.keys()
    )

def test_all_returns_all_audit_logs(self, audit_logs):
    queryset = WalletAuditLogSelector.all()

    assert queryset.count() == len(audit_logs)
    assert set(queryset.values_list("pk", flat=True)) == {
        log.pk for log in audit_logs.values()
    }

def test_all_returns_optimized_queryset(self, audit_logs):
    queryset = WalletAuditLogSelector.all()

    assert isinstance(queryset, QuerySet)
    assert {"wallet", "actor"}.issubset(
        queryset.query.select_related.keys()
    )

def test_get_by_id_accepts_uuid(self, audit_logs):
    expected = audit_logs["success"]

    result = WalletAuditLogSelector.get_by_id(expected.pk)

    assert result == expected

def test_get_by_id_accepts_uuid_string(self, audit_logs):
    expected = audit_logs["success"]

    result = WalletAuditLogSelector.get_by_id(str(expected.pk))

    assert result == expected

@pytest.mark.parametrize(
    "invalid_id",
    [
        "not-a-uuid",
        "",
        None,
        object(),
    ],
)
def test_get_by_id_returns_none_for_invalid_id(
    self,
    invalid_id,
):
    assert WalletAuditLogSelector.get_by_id(invalid_id) is None

def test_get_by_id_returns_none_for_unknown_uuid(self):
    assert WalletAuditLogSelector.get_by_id(uuid4()) is None

@pytest.mark.django_db
class TestWalletAuditLogSelectorRelationshipFilters:
def test_filter_by_wallet_accepts_wallet_instance(
self,
audit_logs,
):
wallet = audit_logs["success"].wallet

Code
    results = WalletAuditLogSelector.filter_by_wallet(wallet)

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["failure"].pk,
        audit_logs["critical"].pk,
    }

def test_filter_by_wallet_accepts_wallet_uuid(
    self,
    audit_logs,
):
    wallet_id = audit_logs["success"].wallet_id

    results = WalletAuditLogSelector.filter_by_wallet(wallet_id)

    assert results.count() == 3

def test_filter_by_wallet_accepts_wallet_uuid_string(
    self,
    audit_logs,
):
    wallet_id = str(audit_logs["success"].wallet_id)

    results = WalletAuditLogSelector.filter_by_wallet(wallet_id)

    assert results.count() == 3

def test_filter_by_actor_accepts_user_instance(
    self,
    audit_logs,
):
    actor = audit_logs["success"].actor

    results = WalletAuditLogSelector.filter_by_actor(actor)

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["failure"].pk,
        audit_logs["denied"].pk,
    }

def test_filter_by_actor_accepts_user_primary_key(
    self,
    audit_logs,
):
    actor_id = audit_logs["success"].actor_id

    results = WalletAuditLogSelector.filter_by_actor(actor_id)

    assert results.count() == 3

def test_filter_with_wallet(self, audit_logs):
    results = WalletAuditLogSelector.filter_with_wallet()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["failure"].pk,
        audit_logs["critical"].pk,
    }

def test_filter_without_wallet(self, audit_logs):
    results = WalletAuditLogSelector.filter_without_wallet()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["denied"].pk,
        audit_logs["unassociated"].pk,
    }

def test_filter_with_actor(self, audit_logs):
    results = WalletAuditLogSelector.filter_with_actor()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["failure"].pk,
        audit_logs["denied"].pk,
    }

def test_filter_without_actor(self, audit_logs):
    results = WalletAuditLogSelector.filter_without_actor()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["critical"].pk,
        audit_logs["unassociated"].pk,
    }

@pytest.mark.django_db
class TestWalletAuditLogSelectorBasicFilters:
def test_filter_by_event_category(self, audit_logs):
results = WalletAuditLogSelector.filter_by_event_category(
WalletAuditLog.EventCategory.SECURITY
)

Code
    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["denied"].pk,
        audit_logs["critical"].pk,
    }

def test_filter_by_event_type(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_event_type(
        "transaction.failed"
    )

    assert list(results) == [audit_logs["failure"]]

def test_filter_by_event_types(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_event_types(
        ["wallet.created", "transaction.failed"]
    )

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["failure"].pk,
    }

def test_filter_by_event_types_accepts_tuple(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_event_types(
        ("wallet.created", "transaction.failed")
    )

    assert results.count() == 2

@pytest.mark.parametrize("event_types", [[], (), None])
def test_filter_by_event_types_returns_empty_queryset(
    self,
    event_types,
    audit_logs,
):
    results = WalletAuditLogSelector.filter_by_event_types(
        event_types
    )

    assert isinstance(results, QuerySet)
    assert not results.exists()

def test_filter_by_outcome(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_outcome(
        WalletAuditLog.EventOutcome.FAILURE
    )

    assert list(results) == [audit_logs["failure"]]

def test_filter_by_severity(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_severity(
        WalletAuditLog.Severity.CRITICAL
    )

    assert list(results) == [audit_logs["critical"]]

def test_filter_by_target(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_target(
        "Transaction",
        "transaction-001",
    )

    assert list(results) == [audit_logs["failure"]]

def test_filter_by_target_type(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_target_type("Wallet")

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["success"].pk,
        audit_logs["denied"].pk,
    }

def test_filter_by_target_identifier(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_target_identifier(
        "wallet-002"
    )

    assert list(results) == [audit_logs["denied"]]

def test_filter_by_correlation_id(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_correlation_id(
        "correlation-failure"
    )

    assert list(results) == [audit_logs["failure"]]

def test_filter_by_request_id(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_request_id(
        "request-denied"
    )

    assert list(results) == [audit_logs["denied"]]

def test_filter_by_source(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_source(
        "wallets.security"
    )

    assert list(results) == [audit_logs["denied"]]

def test_filter_by_ip_address(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_ip_address(
        "198.51.100.20"
    )

    assert list(results) == [audit_logs["denied"]]

@pytest.mark.django_db
class TestWalletAuditLogSelectorConvenienceFilters:
def test_filter_critical_events(self, audit_logs):
results = WalletAuditLogSelector.filter_critical_events()

Code
    assert list(results) == [audit_logs["critical"]]

def test_filter_failed_events(self, audit_logs):
    results = WalletAuditLogSelector.filter_failed_events()

    assert list(results) == [audit_logs["failure"]]

def test_filter_denied_events(self, audit_logs):
    results = WalletAuditLogSelector.filter_denied_events()

    assert list(results) == [audit_logs["denied"]]

def test_filter_security_events(self, audit_logs):
    results = WalletAuditLogSelector.filter_security_events()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["denied"].pk,
        audit_logs["critical"].pk,
    }

def test_filter_transaction_events(self, audit_logs):
    results = WalletAuditLogSelector.filter_transaction_events()

    assert list(results) == [audit_logs["failure"]]

def test_filter_events_requiring_attention(self, audit_logs):
    results = WalletAuditLogSelector.filter_events_requiring_attention()

    assert set(results.values_list("pk", flat=True)) == {
        audit_logs["failure"].pk,
        audit_logs["denied"].pk,
        audit_logs["critical"].pk,
    }

def test_filter_events_requiring_attention_does_not_duplicate_records(
    self,
    audit_log_factory,
):
    log = audit_log_factory(
        event_type="security.critical_failure",
        outcome=WalletAuditLog.EventOutcome.FAILURE,
        severity=WalletAuditLog.Severity.CRITICAL,
    )

    results = WalletAuditLogSelector.filter_events_requiring_attention()

    assert list(results).count(log) == 1

@pytest.mark.django_db
class TestWalletAuditLogSelectorTimeFilters:
def test_filter_occurred_between_includes_range_boundaries(
self,
audit_log_factory,
):
start = timezone.now()
end = start + timedelta(minutes=10)

Code
    before = audit_log_factory(
        event_type="before.range",
        occurred_at=start - timedelta(seconds=1),
    )
    at_start = audit_log_factory(
        event_type="at.start",
        occurred_at=start,
    )
    at_end = audit_log_factory(
        event_type="at.end",
        occurred_at=end,
    )
    after = audit_log_factory(
        event_type="after.range",
        occurred_at=end + timedelta(seconds=1),
    )

    results = WalletAuditLogSelector.filter_occurred_between(
        start,
        end,
    )

    result_ids = set(results.values_list("pk", flat=True))

    assert at_start.pk in result_ids
    assert at_end.pk in result_ids
    assert before.pk not in result_ids
    assert after.pk not in result_ids

def test_filter_recorded_between_includes_range_boundaries(
    self,
    audit_log_factory,
):
    first = audit_log_factory(event_type="recorded.first")
    second = audit_log_factory(event_type="recorded.second")

    results = WalletAuditLogSelector.filter_recorded_between(
        first.recorded_at,
        second.recorded_at,
    )

    result_ids = set(results.values_list("pk", flat=True))

    assert first.pk in result_ids
    assert second.pk in result_ids

def test_filter_occurred_after(self, audit_log_factory):
    now = timezone.now()

    older = audit_log_factory(
        event_type="older.event",
        occurred_at=now - timedelta(hours=1),
    )
    newer = audit_log_factory(
        event_type="newer.event",
        occurred_at=now,
    )

    results = WalletAuditLogSelector.filter_occurred_after(now)

    assert newer in results
    assert older not in results

def test_filter_occurred_before(self, audit_log_factory):
    now = timezone.now()

    older = audit_log_factory(
        event_type="older.event",
        occurred_at=now - timedelta(hours=1),
    )
    newer = audit_log_factory(
        event_type="newer.event",
        occurred_at=now,
    )

    results = WalletAuditLogSelector.filter_occurred_before(
        now - timedelta(minutes=30)
    )

    assert older in results
    assert newer not in results

@pytest.mark.django_db
class TestWalletAuditLogSelectorJSONFilters:
def test_filter_by_metadata_key(self, audit_logs):
results = WalletAuditLogSelector.filter_by_metadata_key(
"reason"
)

Code
    assert list(results) == [audit_logs["denied"]]

def test_filter_by_metadata(self, audit_logs):
    results = WalletAuditLogSelector.filter_by_metadata(
        operation="creation"
    )

    assert list(results) == [audit_logs["success"]]

def test_filter_by_metadata_supports_multiple_values(
    self,
    audit_logs,
):
    results = WalletAuditLogSelector.filter_by_metadata(
        operation="access",
        reason="unauthorized",
    )

    assert list(results) == [audit_logs["denied"]]

def test_filter_by_before_state(self, audit_log_factory):
    matching = audit_log_factory(
        event_type="state.before.match",
        before_state={"status": "pending", "balance": 100},
    )
    audit_log_factory(
        event_type="state.before.other",
        before_state={"status": "active", "balance": 100},
    )

    results = WalletAuditLogSelector.filter_by_before_state(
        status="pending"
    )

    assert list(results) == [matching]

def test_filter_by_after_state(self, audit_log_factory):
    matching = audit_log_factory(
        event_type="state.after.match",
        after_state={"status": "active", "balance": 200},
    )
    audit_log_factory(
        event_type="state.after.other",
        after_state={"status": "pending", "balance": 200},
    )

    results = WalletAuditLogSelector.filter_by_after_state(
        status="active"
    )

    assert list(results) == [matching]

@pytest.mark.django_db
class TestWalletAuditLogSelectorSearch:
def test_search_matches_event_type_case_insensitively(
self,
audit_logs,
):
results = WalletAuditLogSelector.search("TRANSACTION.FAILED")

Code
    assert list(results) == [audit_logs["failure"]]

def test_search_matches_description(self, audit_logs):
    results = WalletAuditLogSelector.search("integrity check")

    assert list(results) == [audit_logs["critical"]]

def test_search_matches_target_type(self, audit_logs):
    results = WalletAuditLogSelector.search("transaction")

    assert audit_logs["failure"] in results

def test_search_matches_target_identifier(self, audit_logs):
    results = WalletAuditLogSelector.search("wallet-002")

    assert list(results) == [audit_logs["denied"]]

def test_search_matches_correlation_id(self, audit_logs):
    results = WalletAuditLogSelector.search("correlation-critical")

    assert list(results) == [audit_logs["critical"]]

def test_search_matches_request_id(self, audit_logs):
    results = WalletAuditLogSelector.search("request-reconciliation")

    assert list(results) == [audit_logs["unassociated"]]

def test_search_matches_source(self, audit_logs):
    results = WalletAuditLogSelector.search("wallets.monitoring")

    assert list(results) == [audit_logs["critical"]]

@pytest.mark.parametrize("term", ["", " ", "   "])
def test_search_returns_empty_queryset_for_blank_term(
    self,
    term,
    audit_logs,
):
    results = WalletAuditLogSelector.search(term)

    assert isinstance(results, QuerySet)
    assert not results.exists()

def test_search_trims_search_term(self, audit_logs):
    results = WalletAuditLogSelector.search("  wallet.created  ")

    assert list(results) == [audit_logs["success"]]

@pytest.mark.django_db
class TestWalletAuditLogSelectorCombinedFilter:
def test_filter_applies_all_supplied_filters(
self,
audit_logs,
):
log = audit_logs["failure"]

Code
    results = WalletAuditLogSelector.filter(
        wallet=log.wallet,
        actor=log.actor,
        event_category=log.event_category,
        event_type=log.event_type,
        outcome=log.outcome,
        severity=log.severity,
        target_type=log.target_type,
        target_identifier=log.target_identifier,
        correlation_id=log.correlation_id,
        request_id=log.request_id,
        source=log.source,
        ip_address=log.ip_address,
        occurred_after=log.occurred_at - timedelta(seconds=1),
        occurred_before=log.occurred_at + timedelta(seconds=1),
        recorded_after=log.recorded_at - timedelta(seconds=1),
        recorded_before=log.recorded_at + timedelta(seconds=1),
    )

    assert list(results) == [log]

def test_filter_ignores_none_values(self, audit_logs):
    results = WalletAuditLogSelector.filter()

    assert results.count() == len(audit_logs)

def test_filter_accepts_wallet_instance(self, audit_logs):
    wallet = audit_logs["success"].wallet

    results = WalletAuditLogSelector.filter(wallet=wallet)

    assert results.count() == 3

def test_filter_accepts_wallet_uuid(self, audit_logs):
    wallet_id = audit_logs["success"].wallet_id

    results = WalletAuditLogSelector.filter(wallet=wallet_id)

    assert results.count() == 3

def test_filter_accepts_wallet_uuid_string(self, audit_logs):
    wallet_id = str(audit_logs["success"].wallet_id)

    results = WalletAuditLogSelector.filter(wallet=wallet_id)

    assert results.count() == 3

def test_filter_accepts_actor_instance(self, audit_logs):
    actor = audit_logs["success"].actor

    results = WalletAuditLogSelector.filter(actor=actor)

    assert results.count() == 3

def test_filter_accepts_actor_primary_key(self, audit_logs):
    actor_id = audit_logs["success"].actor_id

    results = WalletAuditLogSelector.filter(actor=actor_id)

    assert results.count() == 3

def test_filter_supports_timestamp_bounds(self, audit_log_factory):
    now = timezone.now()

    matching = audit_log_factory(
        event_type="timestamp.match",
        occurred_at=now,
        recorded_at=now,
    )
    audit_log_factory(
        event_type="timestamp.outside",
        occurred_at=now - timedelta(days=2),
    )

    results = WalletAuditLogSelector.filter(
        occurred_after=now - timedelta(minutes=1),
        occurred_before=now + timedelta(minutes=1),
    )

    assert matching in results

def test_filter_returns_optimized_queryset(self, audit_logs):
    results = WalletAuditLogSelector.filter(
        event_category=WalletAuditLog.EventCategory.SECURITY
    )

    assert isinstance(results, QuerySet)
    assert {"wallet", "actor"}.issubset(
        results.query.select_related.keys()
    )

@pytest.mark.django_db
class TestWalletAuditLogSelectorLatest:
def test_latest_returns_records_in_default_order(
self,
audit_log_factory,
):
now = timezone.now()

Code
    oldest = audit_log_factory(
        event_type="latest.oldest",
        occurred_at=now - timedelta(minutes=3),
    )
    middle = audit_log_factory(
        event_type="latest.middle",
        occurred_at=now - timedelta(minutes=2),
    )
    newest = audit_log_factory(
        event_type="latest.newest",
        occurred_at=now - timedelta(minutes=1),
    )

    results = list(WalletAuditLogSelector.latest())

    assert results.index(newest) < results.index(middle)
    assert results.index(middle) < results.index(oldest)

def test_latest_respects_limit(self, audit_log_factory):
    for index in range(5):
        audit_log_factory(
            event_type=f"latest.limit.{index}",
            occurred_at=timezone.now() + timedelta(seconds=index),
        )

    results = WalletAuditLogSelector.latest(limit=2)

    assert len(results) == 2

@pytest.mark.parametrize("limit", [0, -1, -100])
def test_latest_returns_empty_queryset_for_nonpositive_limit(
    self,
    limit,
    audit_logs,
):
    results = WalletAuditLogSelector.latest(limit=limit)

    assert isinstance(results, QuerySet)
    assert not results.exists()

def test_latest_for_wallet(self, audit_logs):
    wallet = audit_logs["success"].wallet

    results = WalletAuditLogSelector.latest_for_wallet(
        wallet,
        limit=10,
    )

    assert results.count() == 3
    assert all(log.wallet_id == wallet.pk for log in results)

def test_latest_for_wallet_respects_limit(self, audit_logs):
    wallet = audit_logs["success"].wallet

    results = WalletAuditLogSelector.latest_for_wallet(
        wallet,
        limit=1,
    )

    assert len(results) == 1

@pytest.mark.parametrize("limit", [0, -1])
def test_latest_for_wallet_returns_empty_for_nonpositive_limit(
    self,
    audit_logs,
    limit,
):
    wallet = audit_logs["success"].wallet

    results = WalletAuditLogSelector.latest_for_wallet(
        wallet,
        limit=limit,
    )

    assert not results.exists()

def test_latest_for_actor(self, audit_logs):
    actor = audit_logs["success"].actor

    results = WalletAuditLogSelector.latest_for_actor(
        actor,
        limit=10,
    )

    assert results.count() == 3
    assert all(log.actor_id == actor.pk for log in results)

def test_latest_for_actor_respects_limit(self, audit_logs):
    actor = audit_logs["success"].actor

    results = WalletAuditLogSelector.latest_for_actor(
        actor,
        limit=1,
    )

    assert len(results) == 1

@pytest.mark.parametrize("limit", [0, -1])
def test_latest_for_actor_returns_empty_for_nonpositive_limit(
    self,
    audit_logs,
    limit,
):
    actor = audit_logs["success"].actor

    results = WalletAuditLogSelector.latest_for_actor(
        actor,
        limit=limit,
    )

    assert not results.exists()

@pytest.mark.django_db
class TestWalletAuditLogSelectorAggregates:
def test_count_for_wallet(self, audit_logs):
wallet = audit_logs["success"].wallet

Code
    assert WalletAuditLogSelector.count_for_wallet(wallet) == 3

def test_count_for_wallet_accepts_uuid(self, audit_logs):
    wallet_id = audit_logs["success"].wallet_id

    assert WalletAuditLogSelector.count_for_wallet(wallet_id) == 3

def test_count_for_actor(self, audit_logs):
    actor = audit_logs["success"].actor

    assert WalletAuditLogSelector.count_for_actor(actor) == 3

def test_count_for_actor_accepts_primary_key(self, audit_logs):
    actor_id = audit_logs["success"].actor_id

    assert WalletAuditLogSelector.count_for_actor(actor_id) == 3

def test_exists_for_correlation_id_returns_true(self, audit_logs):
    assert WalletAuditLogSelector.exists_for_correlation_id(
        "correlation-success"
    )

def test_exists_for_correlation_id_returns_false(self):
    assert not WalletAuditLogSelector.exists_for_correlation_id(
        "missing-correlation"
    )

def test_exists_for_request_id_returns_true(self, audit_logs):
    assert WalletAuditLogSelector.exists_for_request_id(
        "request-success"
    )

def test_exists_for_request_id_returns_false(self):
    assert not WalletAuditLogSelector.exists_for_request_id(
        "missing-request"
    )

@pytest.mark.django_db
class TestWalletAuditLogSelectorQueryOptimization:
def test_related_wallet_and_actor_are_loaded_without_extra_queries(
self,
audit_logs,
django_assert_num_queries,
):
log = audit_logs["success"]

Code
    with django_assert_num_queries(1):
        result = WalletAuditLogSelector.get_by_id(log.pk)
        assert result.wallet_id == log.wallet_id
        assert result.actor_id == log.actor_id
        assert result.wallet is not None
        assert result.actor is not None

def test_nullable_relationships_are_safe_to_access(
    self,
    audit_logs,
    django_assert_num_queries,
):
    log = audit_logs["unassociated"]

    with django_assert_num_queries(1):
        result = WalletAuditLogSelector.get_by_id(log.pk)

        assert result.wallet is None
        assert result.actor is None

def test_search_returns_queryset_without_eager_evaluation(
    self,
    audit_logs,
):
    results = WalletAuditLogSelector.search("wallet")

    assert isinstance(results, QuerySet)
    assert results._result_cache is None

def test_filter_returns_queryset_without_eager_evaluation(
    self,
    audit_logs,
):
    results = WalletAuditLogSelector.filter(
        event_category=WalletAuditLog.EventCategory.WALLET
    )

    assert isinstance(results, QuerySet)
    assert results._result_cache is None