from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_access_log_selector import (
WalletAccessLogSelector,
)
from core.finance.wallets.tests.factories.wallet_access_log_factory import (
WalletAccessLogFactory,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def wallet_id():
return uuid.uuid4()

@pytest.fixture
def actor_id():
return uuid.uuid4()

@pytest.fixture
def access_log(wallet_id, actor_id):
return WalletAccessLogFactory(
wallet_id=wallet_id,
actor_id=actor_id,
)

def create_log(**overrides) -> WalletAccessLog:
"""Create a persisted access log with valid default values."""
return WalletAccessLogFactory.create(**overrides)

class TestGetQueryset:
def test_returns_all_access_logs(self):
first = create_log()
second = create_log()

    result = WalletAccessLogSelector.get_queryset()

    assert result.count() == 2
    assert set(result) == {first, second}

def test_preserves_model_default_ordering(self):
    older = create_log(
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_log(
        occurred_at=timezone.now() - timedelta(hours=1),
    )

    result = list(WalletAccessLogSelector.get_queryset())

    assert result == [newer, older]

class TestGetById:
def test_returns_matching_log(self, access_log):
result = WalletAccessLogSelector.get_by_id(access_log.pk)

    assert result == access_log

def test_returns_none_for_unknown_id(self):
    result = WalletAccessLogSelector.get_by_id(uuid.uuid4())

    assert result is None

class TestBasicFieldSelectors:
@pytest.mark.parametrize(
("selector_name", "field_name", "value"),
[
("get_by_wallet", "wallet_id", uuid.uuid4()),
("get_by_actor", "actor_id", uuid.uuid4()),
("get_by_actor_reference", "actor_reference", "user:123"),
(
"get_by_actor_type",
"actor_type",
WalletAccessLog.ActorType.SERVICE,
),
(
"get_by_action",
"action",
WalletAccessLog.Action.BALANCE_VIEW,
),
(
"get_by_outcome",
"outcome",
WalletAccessLog.Outcome.DENIED,
),
(
"get_by_access_method",
"access_method",
WalletAccessLog.AccessMethod.API,
),
("get_by_policy", "access_policy_id", uuid.uuid4()),
("get_by_assignment", "access_assignment_id", uuid.uuid4()),
("get_by_session", "session_reference", "session-123"),
("get_by_request", "request_id", "request-123"),
("get_by_ip_address", "ip_address", "192.0.2.20"),
("get_by_device", "device_reference", "device-123"),
("get_by_reason_code", "reason_code", "ACCESS_DENIED"),
(
"get_by_verification_reference",
"verification_reference",
"verification-123",
),
("get_by_response_status", "response_status_code", 403),
("get_by_http_method", "http_method", "get"),
("get_by_endpoint", "endpoint", "/api/wallets/"),
],
)
def test_filters_by_field(
self,
selector_name,
field_name,
value,
):
matching = create_log(**{field_name: value})
create_log()

    selector = getattr(WalletAccessLogSelector, selector_name)

    result = selector(value)

    assert list(result) == [matching]

class TestOutcomeSelectors:
def test_get_security_relevant_returns_all_security_outcomes(self):
expected_outcomes = {
WalletAccessLog.Outcome.DENIED,
WalletAccessLog.Outcome.FAILED,
WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
WalletAccessLog.Outcome.BLOCKED,
}

    matching = [
        create_log(
            outcome=outcome,
            requires_additional_verification=(
                outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
            ),
            verification_method=(
                "TOTP"
                if outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
                else ""
            ),
        )
        for outcome in expected_outcomes
    ]
    successful = create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    result = WalletAccessLogSelector.get_security_relevant()

    assert set(result) == set(matching)
    assert successful not in result

def test_get_successful(self):
    matching = create_log(outcome=WalletAccessLog.Outcome.SUCCESS)
    create_log(outcome=WalletAccessLog.Outcome.DENIED)

    assert list(WalletAccessLogSelector.get_successful()) == [matching]

def test_get_denied(self):
    matching = create_log(outcome=WalletAccessLog.Outcome.DENIED)
    create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    assert list(WalletAccessLogSelector.get_denied()) == [matching]

def test_get_failed(self):
    matching = create_log(outcome=WalletAccessLog.Outcome.FAILED)
    create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    assert list(WalletAccessLogSelector.get_failed()) == [matching]

def test_get_blocked(self):
    matching = create_log(outcome=WalletAccessLog.Outcome.BLOCKED)
    create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    assert list(WalletAccessLogSelector.get_blocked()) == [matching]

def test_get_challenge_required(self):
    matching = create_log(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    assert list(
        WalletAccessLogSelector.get_challenge_required()
    ) == [matching]

def test_get_requiring_additional_verification(self):
    matching = create_log(
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    create_log()

    assert list(
        WalletAccessLogSelector.get_requiring_additional_verification()
    ) == [matching]

def test_get_requiring_additional_verification_filters_method(self):
    matching = create_log(
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    create_log(
        requires_additional_verification=True,
        verification_method="SMS",
    )

    result = WalletAccessLogSelector.get_requiring_additional_verification(
        verification_method="TOTP",
    )

    assert list(result) == [matching]

def test_get_anonymous_events(self):
    matching = create_log(
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
        actor_id=None,
    )
    create_log(actor_type=WalletAccessLog.ActorType.USER)

    assert list(WalletAccessLogSelector.get_anonymous_events()) == [
        matching
    ]

class TestTimeSelectors:
def test_get_in_time_range_includes_both_boundaries(self):
start = timezone.now() - timedelta(hours=2)
end = timezone.now() - timedelta(hours=1)

    first = create_log(occurred_at=start)
    middle = create_log(
        occurred_at=start + timedelta(minutes=30),
    )
    last = create_log(occurred_at=end)
    create_log(occurred_at=start - timedelta(seconds=1))
    create_log(occurred_at=end + timedelta(seconds=1))

    result = WalletAccessLogSelector.get_in_time_range(start, end)

    assert set(result) == {first, middle, last}

def test_get_in_time_range_rejects_reversed_bounds(self):
    start = timezone.now()
    end = start - timedelta(hours=1)

    with pytest.raises(ValueError):
        WalletAccessLogSelector.get_in_time_range(start, end)

def test_get_since_includes_start_boundary(self):
    start = timezone.now()
    matching = create_log(occurred_at=start)
    create_log(occurred_at=start - timedelta(seconds=1))

    assert list(WalletAccessLogSelector.get_since(start)) == [matching]

def test_get_until_includes_end_boundary(self):
    end = timezone.now()
    matching = create_log(occurred_at=end)
    create_log(occurred_at=end + timedelta(seconds=1))

    assert list(WalletAccessLogSelector.get_until(end)) == [matching]

class TestRecentSelectors:
def test_get_recent_returns_limited_most_recent_records(self):
old = create_log(
occurred_at=timezone.now() - timedelta(hours=3),
)
recent = create_log(
occurred_at=timezone.now() - timedelta(hours=2),
)
newest = create_log(
occurred_at=timezone.now() - timedelta(hours=1),
)

    result = list(WalletAccessLogSelector.get_recent(limit=2))

    assert result == [newest, recent]
    assert old not in result

def test_get_recent_rejects_non_positive_limit(self):
    for limit in (0, -1):
        with pytest.raises(ValueError):
            WalletAccessLogSelector.get_recent(limit=limit)

def test_get_recent_for_wallet(self, wallet_id):
    old = create_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newest = create_log(
        wallet_id=wallet_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_log()

    result = list(
        WalletAccessLogSelector.get_recent_for_wallet(
            wallet_id,
            limit=1,
        )
    )

    assert result == [newest]
    assert old not in result

def test_get_recent_for_actor(self, actor_id):
    old = create_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newest = create_log(
        actor_id=actor_id,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_log()

    result = list(
        WalletAccessLogSelector.get_recent_for_actor(
            actor_id,
            limit=1,
        )
    )

    assert result == [newest]
    assert old not in result

@pytest.mark.parametrize(
    "selector_name",
    [
        "get_recent_for_wallet",
        "get_recent_for_actor",
    ],
)
def test_scoped_recent_selectors_reject_non_positive_limit(
    self,
    selector_name,
):
    selector = getattr(WalletAccessLogSelector, selector_name)

    with pytest.raises(ValueError):
        selector(uuid.uuid4(), limit=0)

class TestFilterLogs:
def test_returns_all_records_when_no_filters_are_given(self):
first = create_log()
second = create_log()

    assert set(WalletAccessLogSelector.filter_logs()) == {
        first,
        second,
    }

def test_applies_multiple_exact_match_filters(self):
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    policy_id = uuid.uuid4()
    assignment_id = uuid.uuid4()

    matching = create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletAccessLog.ActorType.USER,
        actor_reference="user:matching",
        action=WalletAccessLog.Action.BALANCE_VIEW,
        outcome=WalletAccessLog.Outcome.DENIED,
        access_method=WalletAccessLog.AccessMethod.API,
        access_policy_id=policy_id,
        access_assignment_id=assignment_id,
        session_reference="session-matching",
        request_id="request-matching",
        ip_address="192.0.2.30",
        device_reference="device-matching",
        reason_code="POLICY_DENIED",
        response_status_code=403,
        requires_additional_verification=False,
    )
    create_log(wallet_id=wallet_id)
    create_log(actor_id=actor_id)

    result = WalletAccessLogSelector.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletAccessLog.ActorType.USER,
        actor_reference="user:matching",
        action=WalletAccessLog.Action.BALANCE_VIEW,
        outcome=WalletAccessLog.Outcome.DENIED,
        access_method=WalletAccessLog.AccessMethod.API,
        access_policy_id=policy_id,
        access_assignment_id=assignment_id,
        session_reference="session-matching",
        request_id="request-matching",
        ip_address="192.0.2.30",
        device_reference="device-matching",
        reason_code="POLICY_DENIED",
        response_status_code=403,
        requires_additional_verification=False,
    )

    assert list(result) == [matching]

def test_applies_verification_method_filter(self):
    matching = create_log(
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    create_log(
        requires_additional_verification=True,
        verification_method="SMS",
    )

    result = WalletAccessLogSelector.filter_logs(
        verification_method="TOTP",
    )

    assert list(result) == [matching]

def test_applies_inclusive_time_bounds(self):
    start = timezone.now() - timedelta(hours=2)
    end = timezone.now() - timedelta(hours=1)

    first = create_log(occurred_at=start)
    last = create_log(occurred_at=end)
    create_log(occurred_at=end + timedelta(seconds=1))

    result = WalletAccessLogSelector.filter_logs(
        start=start,
        end=end,
    )

    assert set(result) == {first, last}

def test_applies_individual_time_bounds(self):
    start = timezone.now()
    matching = create_log(occurred_at=start + timedelta(seconds=1))
    create_log(occurred_at=start - timedelta(seconds=1))

    assert list(
        WalletAccessLogSelector.filter_logs(start=start)
    ) == [matching]

def test_rejects_reversed_time_bounds(self):
    start = timezone.now()
    end = start - timedelta(seconds=1)

    with pytest.raises(ValueError):
        WalletAccessLogSelector.filter_logs(start=start, end=end)

class TestSearch:
@pytest.mark.parametrize(
"field_name",
[
"actor_reference",
"session_reference",
"request_id",
"device_reference",
"endpoint",
"reason_code",
"reason",
"user_agent",
"verification_reference",
],
)
def test_search_matches_supported_text_fields(self, field_name):
matching = create_log(
**{field_name: f"unique-search-token-{field_name}"}
)
create_log()

    result = WalletAccessLogSelector.search(
        f"unique-search-token-{field_name}"
    )

    assert list(result) == [matching]

def test_search_is_case_insensitive(self):
    matching = create_log(
        reason="Access rejected by Security Policy",
    )

    result = WalletAccessLogSelector.search("security policy")

    assert list(result) == [matching]

def test_search_strips_surrounding_whitespace(self):
    matching = create_log(reason_code="UNUSUAL_ACCESS")

    result = WalletAccessLogSelector.search("  UNUSUAL_ACCESS  ")

    assert list(result) == [matching]

def test_search_returns_empty_queryset_for_blank_term(self):
    create_log()

    result = WalletAccessLogSelector.search("   ")

    assert not result.exists()

class TestWalletActivitySummary:
def test_returns_counts_for_each_outcome(self, wallet_id):
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.SUCCESS,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.SUCCESS,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.DENIED,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.FAILED,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.BLOCKED,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
requires_additional_verification=True,
verification_method="TOTP",
)
create_log()

    result = WalletAccessLogSelector.get_wallet_activity_summary(
        wallet_id,
    )

    assert result == {
        "total": 6,
        "successful": 2,
        "denied": 1,
        "failed": 1,
        "blocked": 1,
        "challenge_required": 1,
    }

def test_returns_zero_counts_for_unknown_wallet(self):
    result = WalletAccessLogSelector.get_wallet_activity_summary(
        uuid.uuid4(),
    )

    assert result == {
        "total": 0,
        "successful": 0,
        "denied": 0,
        "failed": 0,
        "blocked": 0,
        "challenge_required": 0,
    }

class TestGroupedCounts:
def test_get_outcome_counts(self, wallet_id, actor_id):
create_log(
wallet_id=wallet_id,
actor_id=actor_id,
outcome=WalletAccessLog.Outcome.SUCCESS,
)
create_log(
wallet_id=wallet_id,
actor_id=actor_id,
outcome=WalletAccessLog.Outcome.SUCCESS,
)
create_log(
wallet_id=wallet_id,
actor_id=actor_id,
outcome=WalletAccessLog.Outcome.DENIED,
)
create_log(outcome=WalletAccessLog.Outcome.BLOCKED)

    result = list(
        WalletAccessLogSelector.get_outcome_counts(
            wallet_id=wallet_id,
            actor_id=actor_id,
        )
    )

    assert result == [
        {"outcome": WalletAccessLog.Outcome.DENIED, "total": 1},
        {"outcome": WalletAccessLog.Outcome.SUCCESS, "total": 2},
    ]

def test_get_action_counts(self, wallet_id):
    create_log(
        wallet_id=wallet_id,
        action=WalletAccessLog.Action.VIEW,
    )
    create_log(
        wallet_id=wallet_id,
        action=WalletAccessLog.Action.VIEW,
    )
    create_log(
        wallet_id=wallet_id,
        action=WalletAccessLog.Action.UPDATE,
    )
    create_log(action=WalletAccessLog.Action.DELETE)

    result = list(
        WalletAccessLogSelector.get_action_counts(
            wallet_id=wallet_id,
        )
    )

    assert result == [
        {"action": WalletAccessLog.Action.UPDATE, "total": 1},
        {"action": WalletAccessLog.Action.VIEW, "total": 2},
    ]

def test_get_access_method_counts(self, wallet_id):
    create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.WEB,
    )
    create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.API,
    )
    create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.API,
    )
    create_log(access_method=WalletAccessLog.AccessMethod.MOBILE)

    result = list(
        WalletAccessLogSelector.get_access_method_counts(
            wallet_id=wallet_id,
        )
    )

    assert result == [
        {"access_method": WalletAccessLog.AccessMethod.API, "total": 2},
        {"access_method": WalletAccessLog.AccessMethod.WEB, "total": 1},
    ]

def test_get_actor_type_counts(self, wallet_id):
    create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.USER,
    )
    create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.SERVICE,
    )
    create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.SERVICE,
    )
    create_log(
        actor_type=WalletAccessLog.ActorType.SYSTEM,
    )

    result = list(
        WalletAccessLogSelector.get_actor_type_counts(
            wallet_id=wallet_id,
        )
    )

    assert result == [
        {"actor_type": WalletAccessLog.ActorType.SERVICE, "total": 2},
        {"actor_type": WalletAccessLog.ActorType.USER, "total": 1},
    ]

def test_grouped_counts_apply_time_filters(self, wallet_id):
    start = timezone.now()
    create_log(
        wallet_id=wallet_id,
        occurred_at=start - timedelta(hours=1),
    )
    create_log(
        wallet_id=wallet_id,
        occurred_at=start + timedelta(minutes=1),
    )

    result = list(
        WalletAccessLogSelector.get_outcome_counts(
            wallet_id=wallet_id,
            start=start,
        )
    )

    assert result == [
        {"outcome": WalletAccessLog.Outcome.SUCCESS, "total": 1}
    ]

class TestDistinctValues:
def test_get_distinct_actor_ids_excludes_null_and_duplicates(
self,
wallet_id,
actor_id,
):
another_actor_id = uuid.uuid4()

    create_log(wallet_id=wallet_id, actor_id=actor_id)
    create_log(wallet_id=wallet_id, actor_id=actor_id)
    create_log(wallet_id=wallet_id, actor_id=another_actor_id)
    create_log(wallet_id=wallet_id, actor_id=None)
    create_log(actor_id=uuid.uuid4())

    result = set(
        WalletAccessLogSelector.get_distinct_actor_ids(
            wallet_id=wallet_id,
        )
    )

    assert result == {actor_id, another_actor_id}

def test_get_distinct_ip_addresses_excludes_null_and_duplicates(
    self,
    wallet_id,
):
    create_log(wallet_id=wallet_id, ip_address="192.0.2.10")
    create_log(wallet_id=wallet_id, ip_address="192.0.2.10")
    create_log(wallet_id=wallet_id, ip_address="192.0.2.20")
    create_log(wallet_id=wallet_id, ip_address=None)
    create_log(ip_address="192.0.2.30")

    result = set(
        WalletAccessLogSelector.get_distinct_ip_addresses(
            wallet_id=wallet_id,
        )
    )

    assert result == {"192.0.2.10", "192.0.2.20"}

class TestSuspiciousActivity:
def test_returns_only_security_relevant_events(self, wallet_id):
matching = create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.DENIED,
)
create_log(
wallet_id=wallet_id,
outcome=WalletAccessLog.Outcome.SUCCESS,
)
create_log(
outcome=WalletAccessLog.Outcome.BLOCKED,
)

    result = WalletAccessLogSelector.get_suspicious_activity(
        wallet_id=wallet_id,
    )

    assert list(result) == [matching]

def test_filters_by_actor_and_time(self, wallet_id, actor_id):
    start = timezone.now()
    matching = create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=start,
    )
    create_log(
        wallet_id=wallet_id,
        actor_id=uuid.uuid4(),
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=start,
    )
    create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=start - timedelta(hours=1),
    )

    result = WalletAccessLogSelector.get_suspicious_activity(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
    )

    assert list(result) == [matching]

class TestMetadataSelector:
def test_filters_request_metadata_by_top_level_key(self):
matching = create_log(
request_metadata={
"client": "mobile",
"version": 2,
}
)
create_log(
request_metadata={
"client": "web",
}
)

    result = WalletAccessLogSelector.get_by_metadata_value(
        field="request_metadata",
        key="client",
        value="mobile",
    )

    assert list(result) == [matching]

def test_filters_event_metadata_by_top_level_key(self):
    matching = create_log(
        event_metadata={
            "risk_level": "high",
        }
    )
    create_log(
        event_metadata={
            "risk_level": "low",
        }
    )

    result = WalletAccessLogSelector.get_by_metadata_value(
        field="event_metadata",
        key="risk_level",
        value="high",
    )

    assert list(result) == [matching]

def test_rejects_unsupported_metadata_field(self):
    with pytest.raises(ValueError):
        WalletAccessLogSelector.get_by_metadata_value(
            field="wallet_id",
            key="id",
            value="anything",
        )

class TestExportAndSecurityReview:
def test_get_queryset_for_export_applies_filters(self, wallet_id):
matching = create_log(wallet_id=wallet_id)
create_log()

    result = WalletAccessLogSelector.get_queryset_for_export(
        wallet_id=wallet_id,
    )

    assert list(result) == [matching]

def test_get_queryset_for_export_defers_large_metadata_fields(
    self,
    wallet_id,
):
    log = create_log(wallet_id=wallet_id)

    result = WalletAccessLogSelector.get_queryset_for_export(
        wallet_id=wallet_id,
    )
    selected = result.get()

    deferred_fields = selected.get_deferred_fields()

    assert "request_metadata" in deferred_fields
    assert "event_metadata" in deferred_fields
    assert "user_agent" in deferred_fields
    assert "wallet_id" not in deferred_fields
    assert "occurred_at" not in deferred_fields
    assert selected.pk == log.pk

def test_get_events_for_security_review_returns_security_events(
    self,
):
    denied = create_log(
        outcome=WalletAccessLog.Outcome.DENIED,
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    blocked = create_log(
        outcome=WalletAccessLog.Outcome.BLOCKED,
        occurred_at=timezone.now() - timedelta(hours=1),
    )
    create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    result = list(
        WalletAccessLogSelector.get_events_for_security_review()
    )

    assert result == [blocked, denied]

def test_get_events_for_security_review_applies_time_range(self):
    start = timezone.now()
    matching = create_log(
        outcome=WalletAccessLog.Outcome.DENIED,
        occurred_at=start,
    )
    create_log(
        outcome=WalletAccessLog.Outcome.BLOCKED,
        occurred_at=start - timedelta(hours=1),
    )

    result = list(
        WalletAccessLogSelector.get_events_for_security_review(
            start=start,
        )
    )

    assert result == [matching]

def test_get_events_for_security_review_applies_limit(self):
    for index in range(3):
        create_log(
            outcome=WalletAccessLog.Outcome.DENIED,
            occurred_at=timezone.now() + timedelta(seconds=index),
        )

    result = WalletAccessLogSelector.get_events_for_security_review(
        limit=2,
    )

    assert result.count() == 2

def test_get_events_for_security_review_rejects_non_positive_limit(
    self,
):
    for limit in (0, -1):
        with pytest.raises(ValueError):
            WalletAccessLogSelector.get_events_for_security_review(
                limit=limit,
            )

class TestSelectorQueryBehavior:
def test_selectors_do_not_modify_audit_records(self, access_log):
original_values = (
access_log.wallet_id,
access_log.actor_id,
access_log.action,
access_log.outcome,
)

    list(WalletAccessLogSelector.get_queryset())
    list(WalletAccessLogSelector.get_security_relevant())
    list(WalletAccessLogSelector.get_queryset_for_export())

    access_log.refresh_from_db()

    assert (
        access_log.wallet_id,
        access_log.actor_id,
        access_log.action,
        access_log.outcome,
    ) == original_values

def test_queryset_methods_return_querysets(self, access_log):
    queryset_results = [
        WalletAccessLogSelector.get_queryset(),
        WalletAccessLogSelector.get_by_wallet(access_log.wallet_id),
        WalletAccessLogSelector.get_by_actor(access_log.actor_id),
        WalletAccessLogSelector.get_security_relevant(),
        WalletAccessLogSelector.filter_logs(),
        WalletAccessLogSelector.search(""),
        WalletAccessLogSelector.get_outcome_counts(),
        WalletAccessLogSelector.get_action_counts(),
        WalletAccessLogSelector.get_access_method_counts(),
        WalletAccessLogSelector.get_actor_type_counts(),
        WalletAccessLogSelector.get_distinct_actor_ids(),
        WalletAccessLogSelector.get_distinct_ip_addresses(),
        WalletAccessLogSelector.get_queryset_for_export(),
    ]

    assert all(hasattr(result, "query") for result in queryset_results)


PY