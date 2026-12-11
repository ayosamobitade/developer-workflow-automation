from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_activity_log_selector import (
WalletActivityLogSelector,
)

pytestmark = pytest.mark.django_db

def create_activity_log(**overrides) -> WalletActivityLog:
"""Create a valid persisted wallet activity log for selector tests."""
defaults = {
"wallet_id": uuid.uuid4(),
"actor_id": uuid.uuid4(),
"actor_type": WalletActivityLog.ActorType.USER,
"actor_reference": "user-actor-001",
"activity_type": WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
"outcome": WalletActivityLog.Outcome.SUCCESS,
"severity": WalletActivityLog.Severity.INFO,
"source": WalletActivityLog.Source.WEB,
"title": "Funds deposited",
"description": "A wallet funding operation was completed.",
"reason_code": "FUNDING_COMPLETED",
"reason": "Customer funded wallet.",
"reference_type": "wallet_funding",
"reference_id": uuid.uuid4(),
"reference": "FUND-REF-001",
"previous_state": {"balance": "100.00"},
"new_state": {"balance": "150.00"},
"metadata": {"channel": "card", "verified": True},
"ip_address": "192.0.2.10",
"user_agent": "Test Browser/1.0",
"device_reference": "device-001",
"session_reference": "session-001",
"request_id": "request-001",
"correlation_id": "correlation-001",
"occurred_at": timezone.now(),
}
defaults.update(overrides)
return WalletActivityLog.objects.create(**defaults)

class TestWalletActivityLogSelectorBasicQueries:
def test_get_queryset_returns_all_logs_in_default_ordering(self):
older = create_activity_log(occurred_at=timezone.now() - timedelta(hours=2))
newer = create_activity_log(occurred_at=timezone.now() - timedelta(hours=1))

Code
    queryset = WalletActivityLogSelector.get_queryset()

    assert queryset.count() == 2
    assert list(queryset) == [newer, older]

def test_get_by_id_returns_matching_log(self):
    log = create_activity_log()

    result = WalletActivityLogSelector.get_by_id(log.pk)

    assert result == log

def test_get_by_id_returns_none_for_unknown_id(self):
    assert WalletActivityLogSelector.get_by_id(uuid.uuid4()) is None

def test_get_by_wallet_returns_only_matching_wallet_logs(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(wallet_id=wallet_id)
    create_activity_log(wallet_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_by_wallet(wallet_id)

    assert list(result) == [matching]

def test_get_by_actor_returns_only_matching_actor_logs(self):
    actor_id = uuid.uuid4()
    matching = create_activity_log(actor_id=actor_id)
    create_activity_log(actor_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_by_actor(actor_id)

    assert list(result) == [matching]

def test_get_by_actor_reference(self):
    matching = create_activity_log(actor_reference="external-user-42")
    create_activity_log(actor_reference="external-user-99")

    assert list(
        WalletActivityLogSelector.get_by_actor_reference("external-user-42")
    ) == [matching]

def test_get_by_actor_type(self):
    matching = create_activity_log(
        actor_type=WalletActivityLog.ActorType.SYSTEM,
        actor_id=None,
    )
    create_activity_log(actor_type=WalletActivityLog.ActorType.USER)

    assert list(
        WalletActivityLogSelector.get_by_actor_type(
            WalletActivityLog.ActorType.SYSTEM
        )
    ) == [matching]

def test_get_anonymous_activity_only_returns_anonymous_logs(self):
    anonymous = create_activity_log(
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        actor_id=None,
    )
    create_activity_log(actor_type=WalletActivityLog.ActorType.SYSTEM, actor_id=None)

    assert list(WalletActivityLogSelector.get_anonymous_activity()) == [
        anonymous
    ]

class TestWalletActivityLogSelectorAttributeFilters:
def test_get_by_activity_type(self):
matching = create_activity_log(
activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN
)
create_activity_log(
activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED
)

Code
    assert list(
        WalletActivityLogSelector.get_by_activity_type(
            WalletActivityLog.ActivityType.FUNDS_WITHDRAWN
        )
    ) == [matching]

def test_get_by_outcome(self):
    matching = create_activity_log(
        outcome=WalletActivityLog.Outcome.FAILED
    )
    create_activity_log(outcome=WalletActivityLog.Outcome.SUCCESS)

    assert list(
        WalletActivityLogSelector.get_by_outcome(
            WalletActivityLog.Outcome.FAILED
        )
    ) == [matching]

def test_get_by_severity(self):
    matching = create_activity_log(
        severity=WalletActivityLog.Severity.CRITICAL
    )
    create_activity_log(severity=WalletActivityLog.Severity.INFO)

    assert list(
        WalletActivityLogSelector.get_by_severity(
            WalletActivityLog.Severity.CRITICAL
        )
    ) == [matching]

def test_get_by_source(self):
    matching = create_activity_log(source=WalletActivityLog.Source.API)
    create_activity_log(source=WalletActivityLog.Source.WEB)

    assert list(
        WalletActivityLogSelector.get_by_source(WalletActivityLog.Source.API)
    ) == [matching]

def test_get_by_reason_code(self):
    matching = create_activity_log(reason_code="RISK_REVIEW")
    create_activity_log(reason_code="FUNDING_COMPLETED")

    assert list(
        WalletActivityLogSelector.get_by_reason_code("RISK_REVIEW")
    ) == [matching]

def test_get_by_reference(self):
    matching = create_activity_log(reference="TXN-REF-42")
    create_activity_log(reference="TXN-REF-99")

    assert list(
        WalletActivityLogSelector.get_by_reference("TXN-REF-42")
    ) == [matching]

def test_get_by_reference_type(self):
    matching = create_activity_log(reference_type="wallet_transfer")
    create_activity_log(reference_type="wallet_funding")

    assert list(
        WalletActivityLogSelector.get_by_reference_type("wallet_transfer")
    ) == [matching]

def test_get_by_reference_id(self):
    reference_id = uuid.uuid4()
    matching = create_activity_log(reference_id=reference_id)
    create_activity_log(reference_id=uuid.uuid4())

    assert list(
        WalletActivityLogSelector.get_by_reference_id(reference_id)
    ) == [matching]

def test_get_by_request_id(self):
    matching = create_activity_log(request_id="request-target")
    create_activity_log(request_id="request-other")

    assert list(
        WalletActivityLogSelector.get_by_request_id("request-target")
    ) == [matching]

def test_get_by_correlation_id(self):
    matching = create_activity_log(correlation_id="correlation-target")
    create_activity_log(correlation_id="correlation-other")

    assert list(
        WalletActivityLogSelector.get_by_correlation_id("correlation-target")
    ) == [matching]

def test_get_by_ip_address(self):
    matching = create_activity_log(ip_address="198.51.100.15")
    create_activity_log(ip_address="198.51.100.20")

    assert list(
        WalletActivityLogSelector.get_by_ip_address("198.51.100.15")
    ) == [matching]

def test_get_by_device_reference(self):
    matching = create_activity_log(device_reference="device-target")
    create_activity_log(device_reference="device-other")

    assert list(
        WalletActivityLogSelector.get_by_device_reference("device-target")
    ) == [matching]

def test_get_by_session_reference(self):
    matching = create_activity_log(session_reference="session-target")
    create_activity_log(session_reference="session-other")

    assert list(
        WalletActivityLogSelector.get_by_session_reference("session-target")
    ) == [matching]

def test_get_by_activity_reference_matches_both_reference_fields(self):
    reference_id = uuid.uuid4()
    matching = create_activity_log(
        reference_type="wallet_transfer",
        reference_id=reference_id,
    )
    create_activity_log(
        reference_type="wallet_funding",
        reference_id=reference_id,
    )
    create_activity_log(
        reference_type="wallet_transfer",
        reference_id=uuid.uuid4(),
    )

    result = WalletActivityLogSelector.get_by_activity_reference(
        "wallet_transfer",
        reference_id,
    )

    assert list(result) == [matching]

class TestWalletActivityLogSelectorOutcomeQueries:
@pytest.mark.parametrize(
("method_name", "outcome"),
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
def test_outcome_shortcuts(self, method_name, outcome):
matching = create_activity_log(outcome=outcome)
create_activity_log(
outcome=WalletActivityLog.Outcome.SUCCESS
if outcome != WalletActivityLog.Outcome.SUCCESS
else WalletActivityLog.Outcome.FAILED
)

Code
    result = getattr(WalletActivityLogSelector, method_name)()

    assert list(result) == [matching]

def test_get_high_severity_returns_high_and_critical_logs(self):
    high = create_activity_log(severity=WalletActivityLog.Severity.HIGH)
    critical = create_activity_log(severity=WalletActivityLog.Severity.CRITICAL)
    create_activity_log(severity=WalletActivityLog.Severity.MEDIUM)

    assert set(WalletActivityLogSelector.get_high_severity()) == {
        high,
        critical,
    }

def test_get_critical_returns_only_critical_logs(self):
    critical = create_activity_log(
        severity=WalletActivityLog.Severity.CRITICAL
    )
    create_activity_log(severity=WalletActivityLog.Severity.HIGH)

    assert list(WalletActivityLogSelector.get_critical()) == [critical]

def test_get_for_wallet_and_activity_type(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
    )
    create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
    )

    result = WalletActivityLogSelector.get_for_wallet_and_activity_type(
        wallet_id,
        WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
    )

    assert list(result) == [matching]

def test_get_for_wallet_and_outcome(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.DENIED,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        outcome=WalletActivityLog.Outcome.DENIED,
    )

    result = WalletActivityLogSelector.get_for_wallet_and_outcome(
        wallet_id,
        WalletActivityLog.Outcome.DENIED,
    )

    assert list(result) == [matching]

class TestWalletActivityLogSelectorTimeQueries:
def test_get_in_time_range_includes_both_boundaries(self):
start = timezone.now() - timedelta(hours=2)
end = timezone.now() - timedelta(hours=1)
before = create_activity_log(occurred_at=start - timedelta(seconds=1))
first_boundary = create_activity_log(occurred_at=start)
last_boundary = create_activity_log(occurred_at=end)
after = create_activity_log(occurred_at=end + timedelta(seconds=1))

Code
    result = WalletActivityLogSelector.get_in_time_range(start, end)

    assert set(result) == {first_boundary, last_boundary}
    assert before not in result
    assert after not in result

def test_get_in_time_range_rejects_naive_start(self):
    naive = timezone.now().replace(tzinfo=None)

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_in_time_range(
            naive,
            timezone.now(),
        )

def test_get_in_time_range_rejects_naive_end(self):
    naive = timezone.now().replace(tzinfo=None)

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_in_time_range(
            timezone.now() - timedelta(hours=1),
            naive,
        )

def test_get_in_time_range_rejects_start_after_end(self):
    start = timezone.now()
    end = start - timedelta(hours=1)

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_in_time_range(start, end)

def test_get_in_time_range_rejects_non_datetime_boundary(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_in_time_range(
            "not-a-datetime",
            timezone.now(),
        )

def test_get_since_returns_logs_at_or_after_boundary(self):
    boundary = timezone.now()
    matching = create_activity_log(occurred_at=boundary)
    create_activity_log(occurred_at=boundary - timedelta(seconds=1))

    assert list(WalletActivityLogSelector.get_since(boundary)) == [matching]

def test_get_until_returns_logs_at_or_before_boundary(self):
    boundary = timezone.now()
    matching = create_activity_log(occurred_at=boundary)
    create_activity_log(occurred_at=boundary + timedelta(seconds=1))

    assert list(WalletActivityLogSelector.get_until(boundary)) == [matching]

def test_get_since_rejects_naive_datetime(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_since(
            timezone.now().replace(tzinfo=None)
        )

def test_get_until_rejects_naive_datetime(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_until(
            timezone.now().replace(tzinfo=None)
        )

class TestWalletActivityLogSelectorRecentQueries:
def test_get_recent_returns_logs_in_descending_occurrence_order(self):
older = create_activity_log(occurred_at=timezone.now() - timedelta(hours=3))
newest = create_activity_log(occurred_at=timezone.now())
middle = create_activity_log(occurred_at=timezone.now() - timedelta(hours=1))

Code
    result = WalletActivityLogSelector.get_recent()

    assert list(result) == [newest, middle, older]

def test_get_recent_respects_limit(self):
    logs = [
        create_activity_log(occurred_at=timezone.now() + timedelta(seconds=i))
        for i in range(3)
    ]

    result = WalletActivityLogSelector.get_recent(limit=2)

    assert list(result) == list(reversed(logs[-2:]))

def test_get_recent_for_wallet_respects_wallet_and_limit(self):
    wallet_id = uuid.uuid4()
    older = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_activity_log(wallet_id=uuid.uuid4())

    assert list(
        WalletActivityLogSelector.get_recent_for_wallet(wallet_id, limit=1)
    ) == [newer]

def test_get_recent_for_actor_respects_actor_and_limit(self):
    actor_id = uuid.uuid4()
    older = create_activity_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_activity_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_activity_log(actor_id=uuid.uuid4())

    assert list(
        WalletActivityLogSelector.get_recent_for_actor(actor_id, limit=1)
    ) == [newer]

@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "5", None])
def test_recent_queries_reject_invalid_limits(self, limit):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_recent(limit=limit)

def test_recent_wallet_query_rejects_invalid_limit(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_recent_for_wallet(
            uuid.uuid4(),
            limit=0,
        )

def test_recent_actor_query_rejects_invalid_limit(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_recent_for_actor(
            uuid.uuid4(),
            limit=-1,
        )

class TestWalletActivityLogSelectorCombinedFilters:
def test_filter_logs_applies_all_supplied_filters(self):
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()
reference_id = uuid.uuid4()
occurred_at = timezone.now()

Code
    matching = create_activity_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletActivityLog.ActorType.ADMIN,
        actor_reference="admin-42",
        activity_type=WalletActivityLog.ActivityType.BALANCE_ADJUSTED,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        severity=WalletActivityLog.Severity.HIGH,
        source=WalletActivityLog.Source.ADMIN,
        reason_code="MANUAL_ADJUSTMENT",
        reference_type="wallet_adjustment",
        reference_id=reference_id,
        reference="ADJ-42",
        request_id="request-42",
        correlation_id="correlation-42",
        ip_address="203.0.113.42",
        device_reference="device-42",
        session_reference="session-42",
        occurred_at=occurred_at,
    )
    create_activity_log(wallet_id=wallet_id)
    create_activity_log(actor_id=actor_id)

    result = WalletActivityLogSelector.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletActivityLog.ActorType.ADMIN,
        actor_reference="admin-42",
        activity_type=WalletActivityLog.ActivityType.BALANCE_ADJUSTED,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        severity=WalletActivityLog.Severity.HIGH,
        source=WalletActivityLog.Source.ADMIN,
        reason_code="MANUAL_ADJUSTMENT",
        reference_type="wallet_adjustment",
        reference_id=reference_id,
        reference="ADJ-42",
        request_id="request-42",
        correlation_id="correlation-42",
        ip_address="203.0.113.42",
        device_reference="device-42",
        session_reference="session-42",
        start=occurred_at - timedelta(minutes=1),
        end=occurred_at + timedelta(minutes=1),
    )

    assert list(result) == [matching]

def test_filter_logs_ignores_unsupplied_filters(self):
    first = create_activity_log()
    second = create_activity_log()

    assert set(WalletActivityLogSelector.filter_logs()) == {first, second}

def test_filter_logs_supports_start_only(self):
    boundary = timezone.now()
    matching = create_activity_log(occurred_at=boundary)
    create_activity_log(occurred_at=boundary - timedelta(seconds=1))

    assert list(
        WalletActivityLogSelector.filter_logs(start=boundary)
    ) == [matching]

def test_filter_logs_supports_end_only(self):
    boundary = timezone.now()
    matching = create_activity_log(occurred_at=boundary)
    create_activity_log(occurred_at=boundary + timedelta(seconds=1))

    assert list(
        WalletActivityLogSelector.filter_logs(end=boundary)
    ) == [matching]

def test_filter_logs_rejects_naive_start(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.filter_logs(
            start=timezone.now().replace(tzinfo=None)
        )

def test_filter_logs_rejects_naive_end(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.filter_logs(
            end=timezone.now().replace(tzinfo=None)
        )

def test_filter_logs_rejects_reversed_time_range(self):
    now = timezone.now()

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.filter_logs(
            start=now,
            end=now - timedelta(seconds=1),
        )

class TestWalletActivityLogSelectorSearch:
def test_search_matches_title_case_insensitively(self):
matching = create_activity_log(title="Unusual Wallet Activity")
create_activity_log(title="Routine balance check")

Code
    assert list(WalletActivityLogSelector.search("unusual")) == [matching]

def test_search_matches_description(self):
    matching = create_activity_log(
        description="A suspicious transfer was detected."
    )
    create_activity_log(description="Routine account activity.")

    assert list(WalletActivityLogSelector.search("suspicious")) == [matching]

def test_search_matches_reason_code(self):
    matching = create_activity_log(reason_code="FRAUD_REVIEW_REQUIRED")
    create_activity_log(reason_code="NORMAL_OPERATION")

    assert list(WalletActivityLogSelector.search("fraud_review")) == [matching]

def test_search_matches_reason(self):
    matching = create_activity_log(reason="Customer reported an unknown debit.")
    create_activity_log(reason="Routine funding.")

    assert list(WalletActivityLogSelector.search("unknown debit")) == [matching]

def test_search_matches_reference_fields(self):
    matching = create_activity_log(
        reference_type="payment_reference",
        reference="PAYMENT-SEARCH-123",
    )
    create_activity_log(reference="PAYMENT-OTHER-123")

    assert list(
        WalletActivityLogSelector.search("PAYMENT-SEARCH")
    ) == [matching]

def test_search_matches_actor_reference(self):
    matching = create_activity_log(actor_reference="external-actor-search")
    create_activity_log(actor_reference="another-actor")

    assert list(
        WalletActivityLogSelector.search("actor-search")
    ) == [matching]

def test_search_matches_request_and_correlation_identifiers(self):
    matching = create_activity_log(
        request_id="req-search-123",
        correlation_id="corr-search-123",
    )
    create_activity_log(
        request_id="req-other",
        correlation_id="corr-other",
    )

    assert list(WalletActivityLogSelector.search("corr-search")) == [matching]

def test_search_matches_device_session_and_user_agent(self):
    matching = create_activity_log(
        device_reference="device-search-123",
        session_reference="session-search-123",
        user_agent="Searchable Test Agent",
    )
    create_activity_log(
        device_reference="device-other",
        session_reference="session-other",
        user_agent="Other Agent",
    )

    assert list(
        WalletActivityLogSelector.search("Searchable Test Agent")
    ) == [matching]

def test_search_can_be_restricted_to_wallet(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        title="Repeated failed login",
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        title="Repeated failed login",
    )

    assert list(
        WalletActivityLogSelector.search(
            "failed login",
            wallet_id=wallet_id,
        )
    ) == [matching]

def test_search_respects_limit(self):
    create_activity_log(title="Matching activity one")
    create_activity_log(title="Matching activity two")

    result = WalletActivityLogSelector.search("Matching activity", limit=1)

    assert result.count() == 1

@pytest.mark.parametrize("query", ["", " ", None, 123])
def test_search_rejects_empty_or_invalid_query(self, query):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.search(query)

@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "2"])
def test_search_rejects_invalid_limit(self, limit):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.search("activity", limit=limit)

class TestWalletActivityLogSelectorAggregations:
def test_get_wallet_activity_summary_returns_expected_breakdowns(self):
wallet_id = uuid.uuid4()

Code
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
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        severity=WalletActivityLog.Severity.MEDIUM,
        source=WalletActivityLog.Source.WEB,
    )
    create_activity_log(wallet_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_wallet_activity_summary(wallet_id)

    assert result == {
        "total": 3,
        "by_activity_type": {
            WalletActivityLog.ActivityType.FUNDS_DEPOSITED: 2,
            WalletActivityLog.ActivityType.FUNDS_WITHDRAWN: 1,
        },
        "by_outcome": {
            WalletActivityLog.Outcome.SUCCESS: 2,
            WalletActivityLog.Outcome.FAILED: 1,
        },
        "by_severity": {
            WalletActivityLog.Severity.INFO: 1,
            WalletActivityLog.Severity.HIGH: 1,
            WalletActivityLog.Severity.MEDIUM: 1,
        },
        "by_source": {
            WalletActivityLog.Source.WEB: 2,
            WalletActivityLog.Source.API: 1,
        },
    }

def test_wallet_activity_summary_applies_time_range(self):
    wallet_id = uuid.uuid4()
    start = timezone.now()
    matching = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=start,
    )
    create_activity_log(
        wallet_id=wallet_id,
        occurred_at=start - timedelta(days=1),
    )

    result = WalletActivityLogSelector.get_wallet_activity_summary(
        wallet_id,
        start=start,
        end=start + timedelta(hours=1),
    )

    assert result["total"] == 1
    assert result["by_activity_type"] == {
        matching.activity_type: 1,
    }

def test_wallet_activity_summary_rejects_reversed_range(self):
    now = timezone.now()

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_wallet_activity_summary(
            uuid.uuid4(),
            start=now,
            end=now - timedelta(seconds=1),
        )

def test_get_outcome_counts(self):
    wallet_id = uuid.uuid4()
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
    )
    create_activity_log(wallet_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_outcome_counts(
        wallet_id=wallet_id
    )

    assert result == {
        WalletActivityLog.Outcome.SUCCESS: 2,
        WalletActivityLog.Outcome.FAILED: 1,
    }

def test_get_activity_type_counts(self):
    wallet_id = uuid.uuid4()
    create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )
    create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )
    create_activity_log(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_WITHDRAWN,
    )

    result = WalletActivityLogSelector.get_activity_type_counts(
        wallet_id=wallet_id
    )

    assert result == {
        WalletActivityLog.ActivityType.FUNDS_DEPOSITED: 2,
        WalletActivityLog.ActivityType.FUNDS_WITHDRAWN: 1,
    }

def test_get_severity_counts(self):
    create_activity_log(severity=WalletActivityLog.Severity.HIGH)
    create_activity_log(severity=WalletActivityLog.Severity.HIGH)
    create_activity_log(severity=WalletActivityLog.Severity.CRITICAL)

    result = WalletActivityLogSelector.get_severity_counts()

    assert result == {
        WalletActivityLog.Severity.HIGH: 2,
        WalletActivityLog.Severity.CRITICAL: 1,
    }

def test_get_source_counts(self):
    create_activity_log(source=WalletActivityLog.Source.API)
    create_activity_log(source=WalletActivityLog.Source.API)
    create_activity_log(source=WalletActivityLog.Source.WEB)

    result = WalletActivityLogSelector.get_source_counts()

    assert result == {
        WalletActivityLog.Source.API: 2,
        WalletActivityLog.Source.WEB: 1,
    }

def test_count_queries_apply_time_filters(self):
    wallet_id = uuid.uuid4()
    start = timezone.now()
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        occurred_at=start,
    )
    create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=start - timedelta(days=1),
    )

    result = WalletActivityLogSelector.get_outcome_counts(
        wallet_id=wallet_id,
        start=start,
        end=start + timedelta(minutes=1),
    )

    assert result == {WalletActivityLog.Outcome.SUCCESS: 1}

class TestWalletActivityLogSelectorDistinctValues:
def test_get_distinct_actor_ids_excludes_null_and_duplicates(self):
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()

Code
    create_activity_log(wallet_id=wallet_id, actor_id=actor_id)
    create_activity_log(wallet_id=wallet_id, actor_id=actor_id)
    create_activity_log(
        wallet_id=wallet_id,
        actor_id=None,
        actor_type=WalletActivityLog.ActorType.SYSTEM,
    )
    create_activity_log(wallet_id=uuid.uuid4(), actor_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_distinct_actor_ids(
        wallet_id=wallet_id
    )

    assert list(result) == [actor_id]

def test_get_distinct_actor_ids_without_wallet_filter(self):
    first_actor = uuid.uuid4()
    second_actor = uuid.uuid4()

    create_activity_log(actor_id=first_actor)
    create_activity_log(actor_id=first_actor)
    create_activity_log(actor_id=second_actor)

    result = set(WalletActivityLogSelector.get_distinct_actor_ids())

    assert result == {first_actor, second_actor}

def test_get_distinct_ip_addresses_excludes_null_and_duplicates(self):
    wallet_id = uuid.uuid4()

    create_activity_log(wallet_id=wallet_id, ip_address="192.0.2.1")
    create_activity_log(wallet_id=wallet_id, ip_address="192.0.2.1")
    create_activity_log(wallet_id=wallet_id, ip_address="192.0.2.2")
    create_activity_log(wallet_id=wallet_id, ip_address=None)
    create_activity_log(wallet_id=uuid.uuid4(), ip_address="192.0.2.3")

    result = set(
        WalletActivityLogSelector.get_distinct_ip_addresses(
            wallet_id=wallet_id
        )
    )

    assert result == {"192.0.2.1", "192.0.2.2"}

def test_get_distinct_ip_addresses_without_wallet_filter(self):
    create_activity_log(ip_address="198.51.100.1")
    create_activity_log(ip_address="198.51.100.1")
    create_activity_log(ip_address="198.51.100.2")

    result = set(WalletActivityLogSelector.get_distinct_ip_addresses())

    assert result == {"198.51.100.1", "198.51.100.2"}

class TestWalletActivityLogSelectorSecurityReview:
def test_security_review_includes_failed_denied_and_high_severity_logs(self):
failed = create_activity_log(
outcome=WalletActivityLog.Outcome.FAILED,
severity=WalletActivityLog.Severity.INFO,
)
denied = create_activity_log(
outcome=WalletActivityLog.Outcome.DENIED,
severity=WalletActivityLog.Severity.LOW,
)
high = create_activity_log(
outcome=WalletActivityLog.Outcome.SUCCESS,
severity=WalletActivityLog.Severity.HIGH,
)
critical = create_activity_log(
outcome=WalletActivityLog.Outcome.SUCCESS,
severity=WalletActivityLog.Severity.CRITICAL,
)
create_activity_log(
outcome=WalletActivityLog.Outcome.SUCCESS,
severity=WalletActivityLog.Severity.INFO,
)

Code
    result = WalletActivityLogSelector.get_activity_for_security_review()

    assert set(result) == {failed, denied, high, critical}

def test_security_review_can_filter_by_wallet(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        outcome=WalletActivityLog.Outcome.FAILED,
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        outcome=WalletActivityLog.Outcome.FAILED,
    )

    result = WalletActivityLogSelector.get_activity_for_security_review(
        wallet_id=wallet_id
    )

    assert list(result) == [matching]

def test_security_review_applies_time_range(self):
    boundary = timezone.now()
    matching = create_activity_log(
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=boundary,
    )
    create_activity_log(
        outcome=WalletActivityLog.Outcome.FAILED,
        occurred_at=boundary - timedelta(days=1),
    )

    result = WalletActivityLogSelector.get_activity_for_security_review(
        start=boundary,
        end=boundary + timedelta(minutes=1),
    )

    assert list(result) == [matching]

def test_security_review_respects_limit(self):
    for index in range(3):
        create_activity_log(
            outcome=WalletActivityLog.Outcome.FAILED,
            occurred_at=timezone.now() + timedelta(seconds=index),
        )

    result = WalletActivityLogSelector.get_activity_for_security_review(
        limit=2
    )

    assert result.count() == 2

def test_security_review_rejects_invalid_limit(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_activity_for_security_review(limit=0)

def test_security_review_rejects_naive_datetime(self):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_activity_for_security_review(
            start=timezone.now().replace(tzinfo=None)
        )

def test_security_review_rejects_reversed_time_range(self):
    now = timezone.now()

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_activity_for_security_review(
            start=now,
            end=now - timedelta(seconds=1),
        )

def test_security_review_alias_returns_same_results(self):
    log = create_activity_log(outcome=WalletActivityLog.Outcome.FAILED)

    result = WalletActivityLogSelector.get_events_for_security_review()

    assert list(result) == [log]

class TestWalletActivityLogSelectorMetadataAndExport:
def test_get_by_metadata_value_matches_key_and_value(self):
matching = create_activity_log(
metadata={"channel": "card", "verified": True}
)
create_activity_log(metadata={"channel": "bank", "verified": True})
create_activity_log(metadata={"channel": "card", "verified": False})

Code
    result = WalletActivityLogSelector.get_by_metadata_value(
        "channel",
        "card",
    )

    assert list(result) == [matching]

def test_get_by_metadata_value_can_filter_by_wallet(self):
    wallet_id = uuid.uuid4()
    matching = create_activity_log(
        wallet_id=wallet_id,
        metadata={"risk_level": "high"},
    )
    create_activity_log(
        wallet_id=uuid.uuid4(),
        metadata={"risk_level": "high"},
    )

    result = WalletActivityLogSelector.get_by_metadata_value(
        "risk_level",
        "high",
        wallet_id=wallet_id,
    )

    assert list(result) == [matching]

@pytest.mark.parametrize("key", ["", " ", None, 123])
def test_get_by_metadata_value_rejects_invalid_key(self, key):
    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_by_metadata_value(key, "value")

def test_get_queryset_for_export_returns_all_matching_logs_in_order(self):
    wallet_id = uuid.uuid4()
    older = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_activity_log(wallet_id=uuid.uuid4())

    result = WalletActivityLogSelector.get_queryset_for_export(
        wallet_id=wallet_id
    )

    assert list(result) == [newer, older]

def test_get_queryset_for_export_applies_time_range(self):
    wallet_id = uuid.uuid4()
    boundary = timezone.now()
    matching = create_activity_log(
        wallet_id=wallet_id,
        occurred_at=boundary,
    )
    create_activity_log(
        wallet_id=wallet_id,
        occurred_at=boundary - timedelta(days=1),
    )

    result = WalletActivityLogSelector.get_queryset_for_export(
        wallet_id=wallet_id,
        start=boundary,
        end=boundary + timedelta(minutes=1),
    )

    assert list(result) == [matching]

def test_export_query_rejects_invalid_time_range(self):
    now = timezone.now()

    with pytest.raises(ValidationError):
        WalletActivityLogSelector.get_queryset_for_export(
            start=now,
            end=now - timedelta(seconds=1),
        )