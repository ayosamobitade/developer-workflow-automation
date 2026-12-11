from future import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import FieldError
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_transaction_audit_log_selector import (
WalletTransactionAuditLogSelector,
)

pytestmark = pytest.mark.django_db

def create_audit_log(**overrides) -> WalletTransactionAuditLog:
"""Create a valid transaction audit record for selector tests."""
defaults = {
"event_category": WalletTransactionAuditLog.EventCategory.PROCESSING,
"event_type": "transaction.processed",
"actor_type": WalletTransactionAuditLog.ActorType.UNKNOWN,
"outcome": WalletTransactionAuditLog.EventOutcome.UNKNOWN,
"severity": WalletTransactionAuditLog.Severity.INFO,
}
defaults.update(overrides)
return WalletTransactionAuditLog.objects.create(**defaults)

class TestWalletTransactionAuditLogSelectorBaseQueryset:
def test_get_queryset_returns_queryset(self):
queryset = WalletTransactionAuditLogSelector.get_queryset()

    assert queryset.model is WalletTransactionAuditLog

def test_get_queryset_selects_related_objects(self):
    queryset = WalletTransactionAuditLogSelector.get_queryset()

    assert queryset.query.select_related == {
        "wallet": {},
        "transaction": {},
        "actor": {},
    }

def test_get_queryset_uses_expected_ordering(self):
    queryset = WalletTransactionAuditLogSelector.get_queryset()

    assert queryset.query.order_by == (
        "-occurred_at",
        "-recorded_at",
    )

def test_get_queryset_orders_records_by_occurrence_time_descending(self):
    older = create_audit_log(
        event_type="transaction.created",
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_audit_log(
        event_type="transaction.processed",
        occurred_at=timezone.now() - timedelta(hours=1),
    )

    results = list(WalletTransactionAuditLogSelector.get_queryset())

    assert results[:2] == [newer, older]

def test_get_all_returns_all_records_in_default_order(self):
    older = create_audit_log(
        event_type="transaction.created",
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_audit_log(
        event_type="transaction.processed",
        occurred_at=timezone.now() - timedelta(hours=1),
    )

    results = list(WalletTransactionAuditLogSelector.get_all())

    assert results == [newer, older]

def test_get_all_returns_empty_queryset_when_no_records_exist(self):
    assert list(WalletTransactionAuditLogSelector.get_all()) == []

class TestWalletTransactionAuditLogSelectorPrimaryKeyLookups:
def test_get_by_id_returns_matching_record(self):
audit_log = create_audit_log()

    result = WalletTransactionAuditLogSelector.get_by_id(audit_log.id)

    assert result == audit_log

def test_get_by_id_accepts_string_uuid(self):
    audit_log = create_audit_log()

    result = WalletTransactionAuditLogSelector.get_by_id(str(audit_log.id))

    assert result == audit_log

def test_get_by_id_returns_none_for_unknown_id(self):
    result = WalletTransactionAuditLogSelector.get_by_id(uuid.uuid4())

    assert result is None

def test_get_by_id_or_raise_returns_matching_record(self):
    audit_log = create_audit_log()

    result = WalletTransactionAuditLogSelector.get_by_id_or_raise(
        audit_log.id
    )

    assert result == audit_log

def test_get_by_id_or_raise_accepts_string_uuid(self):
    audit_log = create_audit_log()

    result = WalletTransactionAuditLogSelector.get_by_id_or_raise(
        str(audit_log.id)
    )

    assert result == audit_log

def test_get_by_id_or_raise_raises_does_not_exist_for_unknown_id(self):
    with pytest.raises(WalletTransactionAuditLog.DoesNotExist):
        WalletTransactionAuditLogSelector.get_by_id_or_raise(
            uuid.uuid4()
        )

class TestWalletTransactionAuditLogSelectorRelationshipLookups:
def test_get_by_wallet_filters_by_wallet_id(self):
wallet_id = uuid.uuid4()
other_wallet_id = uuid.uuid4()

    matching = create_audit_log(wallet_id=wallet_id)
    create_audit_log(wallet_id=other_wallet_id)

    results = list(
        WalletTransactionAuditLogSelector.get_by_wallet(wallet_id)
    )

    assert results == [matching]

def test_get_by_wallet_accepts_string_uuid(self):
    wallet_id = uuid.uuid4()
    matching = create_audit_log(wallet_id=wallet_id)

    results = list(
        WalletTransactionAuditLogSelector.get_by_wallet(str(wallet_id))
    )

    assert results == [matching]

def test_get_by_transaction_filters_by_transaction_id(self):
    transaction_id = uuid.uuid4()
    other_transaction_id = uuid.uuid4()

    matching = create_audit_log(transaction_id=transaction_id)
    create_audit_log(transaction_id=other_transaction_id)

    results = list(
        WalletTransactionAuditLogSelector.get_by_transaction(
            transaction_id
        )
    )

    assert results == [matching]

def test_get_by_transaction_accepts_string_uuid(self):
    transaction_id = uuid.uuid4()
    matching = create_audit_log(transaction_id=transaction_id)

    results = list(
        WalletTransactionAuditLogSelector.get_by_transaction(
            str(transaction_id)
        )
    )

    assert results == [matching]

def test_get_by_actor_filters_by_actor_id(self):
    actor_id = uuid.uuid4()
    other_actor_id = uuid.uuid4()

    matching = create_audit_log(actor_id=actor_id)
    create_audit_log(actor_id=other_actor_id)

    results = list(
        WalletTransactionAuditLogSelector.get_by_actor(actor_id)
    )

    assert results == [matching]

def test_get_by_actor_type_filters_by_actor_type(self):
    matching = create_audit_log(
        actor_type=WalletTransactionAuditLog.ActorType.SERVICE
    )
    create_audit_log(
        actor_type=WalletTransactionAuditLog.ActorType.UNKNOWN
    )

    results = list(
        WalletTransactionAuditLogSelector.get_by_actor_type(
            WalletTransactionAuditLog.ActorType.SERVICE
        )
    )

    assert results == [matching]

class TestWalletTransactionAuditLogSelectorCategoricalLookups:
@pytest.mark.parametrize(
("method_name", "field_name", "value"),
[
(
"get_by_event_category",
"event_category",
WalletTransactionAuditLog.EventCategory.REVERSAL,
),
(
"get_by_event_type",
"event_type",
"transaction.reversed",
),
(
"get_by_outcome",
"outcome",
WalletTransactionAuditLog.EventOutcome.SUCCESS,
),
(
"get_by_severity",
"severity",
WalletTransactionAuditLog.Severity.HIGH,
),
],
)
def test_categorical_lookup_filters_exact_value(
self,
method_name,
field_name,
value,
):
matching = create_audit_log(**{field_name: value})
create_audit_log()

    selector_method = getattr(
        WalletTransactionAuditLogSelector,
        method_name,
    )

    assert list(selector_method(value)) == [matching]

def test_get_security_or_financial_incidents_returns_high_and_critical(self):
    high = create_audit_log(
        event_type="transaction.high_risk",
        severity=WalletTransactionAuditLog.Severity.HIGH,
    )
    critical = create_audit_log(
        event_type="transaction.critical_risk",
        severity=WalletTransactionAuditLog.Severity.CRITICAL,
    )
    create_audit_log(
        event_type="transaction.low_risk",
        severity=WalletTransactionAuditLog.Severity.LOW,
    )

    results = set(
        WalletTransactionAuditLogSelector
        .get_security_or_financial_incidents()
    )

    assert results == {high, critical}

def test_get_events_requiring_investigation_includes_high_severity(self):
    high = create_audit_log(
        event_type="transaction.high",
        severity=WalletTransactionAuditLog.Severity.HIGH,
    )
    critical = create_audit_log(
        event_type="transaction.critical",
        severity=WalletTransactionAuditLog.Severity.CRITICAL,
    )
    create_audit_log(
        event_type="transaction.normal",
        severity=WalletTransactionAuditLog.Severity.INFO,
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
    )

    results = set(
        WalletTransactionAuditLogSelector
        .get_events_requiring_investigation()
    )

    assert results == {high, critical}

@pytest.mark.parametrize(
    "outcome",
    [
        WalletTransactionAuditLog.EventOutcome.FAILURE,
        WalletTransactionAuditLog.EventOutcome.DENIED,
        WalletTransactionAuditLog.EventOutcome.REJECTED,
    ],
)
def test_get_events_requiring_investigation_includes_relevant_outcomes(
    self,
    outcome,
):
    matching = create_audit_log(
        event_type=f"transaction.{outcome.lower()}",
        outcome=outcome,
        severity=WalletTransactionAuditLog.Severity.INFO,
    )
    create_audit_log(
        event_type="transaction.success",
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
    )

    results = list(
        WalletTransactionAuditLogSelector
        .get_events_requiring_investigation()
    )

    assert matching in results
    assert len(results) == 1

def test_get_events_requiring_investigation_does_not_duplicate_records(self):
    audit_log = create_audit_log(
        severity=WalletTransactionAuditLog.Severity.CRITICAL,
        outcome=WalletTransactionAuditLog.EventOutcome.FAILURE,
    )

    results = list(
        WalletTransactionAuditLogSelector
        .get_events_requiring_investigation()
    )

    assert results == [audit_log]

def test_get_successful_events_returns_only_success_outcomes(self):
    successful = create_audit_log(
        event_type="transaction.success",
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
    )
    create_audit_log(
        event_type="transaction.failure",
        outcome=WalletTransactionAuditLog.EventOutcome.FAILURE,
    )

    results = list(
        WalletTransactionAuditLogSelector.get_successful_events()
    )

    assert results == [successful]

def test_get_failed_events_returns_only_failure_outcomes(self):
    failed = create_audit_log(
        event_type="transaction.failure",
        outcome=WalletTransactionAuditLog.EventOutcome.FAILURE,
    )
    create_audit_log(
        event_type="transaction.denied",
        outcome=WalletTransactionAuditLog.EventOutcome.DENIED,
    )

    results = list(
        WalletTransactionAuditLogSelector.get_failed_events()
    )

    assert results == [failed]

def test_get_events_with_status_changes_returns_different_statuses(self):
    changed = create_audit_log(
        event_type="transaction.status_changed",
        previous_status="PENDING",
        new_status="COMPLETED",
    )
    create_audit_log(
        event_type="transaction.same_status",
        previous_status="PENDING",
        new_status="PENDING",
    )
    create_audit_log(
        event_type="transaction.missing_previous",
        previous_status="",
        new_status="COMPLETED",
    )
    create_audit_log(
        event_type="transaction.missing_new",
        previous_status="PENDING",
        new_status="",
    )

    results = list(
        WalletTransactionAuditLogSelector
        .get_events_with_status_changes()
    )

    assert results == [changed]

class TestWalletTransactionAuditLogSelectorReferenceLookups:
@pytest.mark.parametrize(
("method_name", "field_name", "value"),
[
(
"get_by_transaction_reference",
"transaction_reference",
"TXN-REFERENCE-001",
),
(
"get_by_external_reference",
"external_reference",
"EXT-REFERENCE-001",
),
(
"get_by_idempotency_key",
"idempotency_key",
"IDEMPOTENCY-001",
),
(
"get_by_correlation_id",
"correlation_id",
"CORRELATION-001",
),
(
"get_by_request_id",
"request_id",
"REQUEST-001",
),
(
"get_by_provider",
"provider",
"test-provider",
),
(
"get_by_reason_code",
"reason_code",
"LIMIT_EXCEEDED",
),
],
)
def test_reference_lookup_filters_exact_value(
self,
method_name,
field_name,
value,
):
matching = create_audit_log({field_name: value})
create_audit_log({field_name: f"other-{value}"})

    selector_method = getattr(
        WalletTransactionAuditLogSelector,
        method_name,
    )

    assert list(selector_method(value)) == [matching]

def test_get_by_target_filters_both_target_fields(self):
    matching = create_audit_log(
        target_type="TRANSACTION",
        target_identifier="TARGET-001",
    )
    create_audit_log(
        target_type="TRANSACTION",
        target_identifier="TARGET-002",
    )
    create_audit_log(
        target_type="WALLET",
        target_identifier="TARGET-001",
    )

    results = list(
        WalletTransactionAuditLogSelector.get_by_target(
            "TRANSACTION",
            "TARGET-001",
        )
    )

    assert results == [matching]

class TestWalletTransactionAuditLogSelectorDateRangeLookups:
@pytest.fixture
def dated_audit_logs(self):
now = timezone.now()

    before = create_audit_log(
        event_type="transaction.before",
        occurred_at=now - timedelta(days=2),
        recorded_at=now - timedelta(days=2),
    )
    middle = create_audit_log(
        event_type="transaction.middle",
        occurred_at=now,
    )
    after = create_audit_log(
        event_type="transaction.after",
        occurred_at=now + timedelta(days=2),
    )

    return {
        "before": before,
        "middle": middle,
        "after": after,
        "now": now,
    }

def test_get_by_occurred_at_range_filters_between_inclusive_boundaries(
    self,
    dated_audit_logs,
):
    now = dated_audit_logs["now"]

    results = list(
        WalletTransactionAuditLogSelector.get_by_occurred_at_range(
            start=now - timedelta(hours=1),
            end=now + timedelta(hours=1),
        )
    )

    assert results == [dated_audit_logs["middle"]]

def test_get_by_occurred_at_range_supports_start_only(
    self,
    dated_audit_logs,
):
    now = dated_audit_logs["now"]

    results = set(
        WalletTransactionAuditLogSelector.get_by_occurred_at_range(
            start=now,
        )
    )

    assert results == {
        dated_audit_logs["middle"],
        dated_audit_logs["after"],
    }

def test_get_by_occurred_at_range_supports_end_only(
    self,
    dated_audit_logs,
):
    now = dated_audit_logs["now"]

    results = set(
        WalletTransactionAuditLogSelector.get_by_occurred_at_range(
            end=now,
        )
    )

    assert results == {
        dated_audit_logs["before"],
        dated_audit_logs["middle"],
    }

def test_get_by_occurred_at_range_without_boundaries_returns_all(
    self,
    dated_audit_logs,
):
    results = set(
        WalletTransactionAuditLogSelector.get_by_occurred_at_range()
    )

    assert results == {
        dated_audit_logs["before"],
        dated_audit_logs["middle"],
        dated_audit_logs["after"],
    }

def test_get_by_occurred_at_range_rejects_start_after_end(self):
    now = timezone.now()

    with pytest.raises(ValueError, match="start datetime"):
        WalletTransactionAuditLogSelector.get_by_occurred_at_range(
            start=now + timedelta(hours=1),
            end=now,
        )

def test_get_by_recorded_at_range_filters_by_persistence_time(self):
    now = timezone.now()

    older = create_audit_log(
        event_type="transaction.recorded_older",
        recorded_at=now - timedelta(days=2),
    )
    newer = create_audit_log(
        event_type="transaction.recorded_newer",
        recorded_at=now,
    )

    results = list(
        WalletTransactionAuditLogSelector.get_by_recorded_at_range(
            start=now - timedelta(hours=1),
            end=now + timedelta(hours=1),
        )
    )

    assert results == [newer]
    assert older not in results

def test_get_by_recorded_at_range_supports_start_only(self):
    now = timezone.now()
    matching = create_audit_log(
        recorded_at=now,
    )
    create_audit_log(
        recorded_at=now - timedelta(days=1),
    )

    results = list(
        WalletTransactionAuditLogSelector.get_by_recorded_at_range(
            start=now - timedelta(hours=1),
        )
    )

    assert results == [matching]

def test_get_by_recorded_at_range_supports_end_only(self):
    now = timezone.now()
    matching = create_audit_log(
        recorded_at=now - timedelta(days=1),
    )
    create_audit_log(
        recorded_at=now + timedelta(days=1),
    )

    results = list(
        WalletTransactionAuditLogSelector.get_by_recorded_at_range(
            end=now,
        )
    )

    assert results == [matching]

def test_get_by_recorded_at_range_without_boundaries_returns_all(self):
    first = create_audit_log()
    second = create_audit_log()

    results = set(
        WalletTransactionAuditLogSelector.get_by_recorded_at_range()
    )

    assert results == {first, second}

def test_get_by_recorded_at_range_rejects_start_after_end(self):
    now = timezone.now()

    with pytest.raises(ValueError, match="start datetime"):
        WalletTransactionAuditLogSelector.get_by_recorded_at_range(
            start=now + timedelta(hours=1),
            end=now,
        )

class TestWalletTransactionAuditLogSelectorSearch:
@pytest.mark.parametrize(
"field_name",
[
"event_type",
"description",
"transaction_reference",
"external_reference",
"idempotency_key",
"correlation_id",
"request_id",
"target_type",
"target_identifier",
"provider",
"source",
"reason_code",
"reason",
"actor_reference",
],
)
def test_search_matches_supported_fields(self, field_name):
matching = create_audit_log(
**{field_name: f"unique-search-token-{field_name}"}
)
create_audit_log(
**{field_name: f"unrelated-{field_name}"}
)

    results = list(
        WalletTransactionAuditLogSelector.search("unique-search-token")
    )

    assert results == [matching]

def test_search_is_case_insensitive(self):
    matching = create_audit_log(
        event_type="Transaction.Authorization.Completed",
    )

    results = list(
        WalletTransactionAuditLogSelector.search("AUTHORIZATION")
    )

    assert results == [matching]

def test_search_strips_query_whitespace(self):
    matching = create_audit_log(
        event_type="transaction.settled",
    )

    results = list(
        WalletTransactionAuditLogSelector.search("  settled  ")
    )

    assert results == [matching]

@pytest.mark.parametrize("query", ["", " ", "\t", "\n", None])
def test_search_returns_empty_queryset_for_blank_query(self, query):
    create_audit_log()

    results = WalletTransactionAuditLogSelector.search(query)

    assert list(results) == []

def test_search_does_not_search_json_snapshots_or_metadata(self):
    create_audit_log(
        before_state={"private_marker": "snapshot-only-token"},
        after_state={"private_marker": "snapshot-only-token"},
        metadata={"private_marker": "snapshot-only-token"},
    )

    results = list(
        WalletTransactionAuditLogSelector.search("snapshot-only-token")
    )

    assert results == []

class TestWalletTransactionAuditLogSelectorCriteriaFiltering:
def test_filter_by_criteria_returns_all_when_no_criteria_are_supplied(self):
first = create_audit_log()
second = create_audit_log(event_type="transaction.created")

    results = set(
        WalletTransactionAuditLogSelector.filter_by_criteria()
    )

    assert results == {first, second}

def test_filter_by_criteria_combines_multiple_exact_filters(self):
    matching = create_audit_log(
        event_type="transaction.settled",
        event_category=WalletTransactionAuditLog.EventCategory.SETTLEMENT,
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
        severity=WalletTransactionAuditLog.Severity.INFO,
        provider="provider-a",
        source="settlement-service",
    )
    create_audit_log(
        event_type="transaction.settled",
        event_category=WalletTransactionAuditLog.EventCategory.SETTLEMENT,
        outcome=WalletTransactionAuditLog.EventOutcome.FAILURE,
        severity=WalletTransactionAuditLog.Severity.INFO,
        provider="provider-a",
        source="settlement-service",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            event_category=WalletTransactionAuditLog.EventCategory.SETTLEMENT,
            event_type="transaction.settled",
            outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
            provider="provider-a",
            source="settlement-service",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_supports_wallet_transaction_and_actor_ids(self):
    wallet_id = uuid.uuid4()
    transaction_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    matching = create_audit_log(
        wallet_id=wallet_id,
        transaction_id=transaction_id,
        actor_id=actor_id,
    )
    create_audit_log(
        wallet_id=wallet_id,
        transaction_id=transaction_id,
        actor_id=uuid.uuid4(),
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            wallet_id=wallet_id,
            transaction_id=transaction_id,
            actor_id=actor_id,
        )
    )

    assert results == [matching]

def test_filter_by_criteria_supports_all_reference_and_target_fields(self):
    matching = create_audit_log(
        previous_status="PENDING",
        new_status="COMPLETED",
        target_type="TRANSACTION",
        target_identifier="TARGET-100",
        transaction_reference="TXN-100",
        external_reference="EXT-100",
        idempotency_key="IDEMP-100",
        correlation_id="CORR-100",
        request_id="REQ-100",
        reason_code="SETTLED",
    )
    create_audit_log(
        previous_status="PENDING",
        new_status="FAILED",
        target_type="TRANSACTION",
        target_identifier="TARGET-100",
        transaction_reference="TXN-100",
        external_reference="EXT-100",
        idempotency_key="IDEMP-100",
        correlation_id="CORR-100",
        request_id="REQ-100",
        reason_code="SETTLED",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            previous_status="PENDING",
            new_status="COMPLETED",
            target_type="TRANSACTION",
            target_identifier="TARGET-100",
            transaction_reference="TXN-100",
            external_reference="EXT-100",
            idempotency_key="IDEMP-100",
            correlation_id="CORR-100",
            request_id="REQ-100",
            reason_code="SETTLED",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_ignores_none_values(self):
    matching = create_audit_log(event_type="transaction.created")
    create_audit_log(event_type="transaction.failed")

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            event_type="transaction.created",
            provider=None,
            source=None,
        )
    )

    assert results == [matching]

def test_filter_by_criteria_treats_empty_strings_as_explicit_filters(self):
    matching = create_audit_log(
        event_type="transaction.created",
        provider="",
    )
    create_audit_log(
        event_type="transaction.created",
        provider="provider-a",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            event_type="transaction.created",
            provider="",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_supports_occurred_at_boundaries(self):
    now = timezone.now()
    matching = create_audit_log(
        occurred_at=now,
    )
    create_audit_log(
        occurred_at=now - timedelta(days=2),
    )
    create_audit_log(
        occurred_at=now + timedelta(days=2),
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            occurred_at_start=now - timedelta(hours=1),
            occurred_at_end=now + timedelta(hours=1),
        )
    )

    assert results == [matching]

def test_filter_by_criteria_supports_recorded_at_boundaries(self):
    now = timezone.now()
    matching = create_audit_log(
        recorded_at=now,
    )
    create_audit_log(
        recorded_at=now - timedelta(days=2),
    )
    create_audit_log(
        recorded_at=now + timedelta(days=2),
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            recorded_at_start=now - timedelta(hours=1),
            recorded_at_end=now + timedelta(hours=1),
        )
    )

    assert results == [matching]

def test_filter_by_criteria_supports_one_sided_date_ranges(self):
    now = timezone.now()
    newer = create_audit_log(
        occurred_at=now + timedelta(days=1),
    )
    create_audit_log(
        occurred_at=now - timedelta(days=1),
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            occurred_at_start=now,
        )
    )

    assert results == [newer]

def test_filter_by_criteria_supports_search_query(self):
    matching = create_audit_log(
        event_type="transaction.reconciliation.completed",
    )
    create_audit_log(
        event_type="transaction.authorization.completed",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            search_query="reconciliation",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_strips_search_query_whitespace(self):
    matching = create_audit_log(
        event_type="transaction.refunded",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            search_query="  refunded  ",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_ignores_blank_search_query(self):
    first = create_audit_log()
    second = create_audit_log(event_type="transaction.created")

    results = set(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            search_query="   ",
        )
    )

    assert results == {first, second}

def test_filter_by_criteria_combines_search_with_exact_filters(self):
    matching = create_audit_log(
        event_type="transaction.refunded",
        provider="provider-a",
    )
    create_audit_log(
        event_type="transaction.refunded",
        provider="provider-b",
    )
    create_audit_log(
        event_type="transaction.settled",
        provider="provider-a",
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria(
            provider="provider-a",
            search_query="refunded",
        )
    )

    assert results == [matching]

def test_filter_by_criteria_rejects_invalid_occurred_at_range(self):
    now = timezone.now()

    with pytest.raises(
        ValueError,
        match="occurred-at start datetime",
    ):
        WalletTransactionAuditLogSelector.filter_by_criteria(
            occurred_at_start=now + timedelta(hours=1),
            occurred_at_end=now,
        )

def test_filter_by_criteria_rejects_invalid_recorded_at_range(self):
    now = timezone.now()

    with pytest.raises(
        ValueError,
        match="recorded-at start datetime",
    ):
        WalletTransactionAuditLogSelector.filter_by_criteria(
            recorded_at_start=now + timedelta(hours=1),
            recorded_at_end=now,
        )

def test_filter_by_criteria_returns_empty_queryset_when_no_match(self):
    create_audit_log()

    results = WalletTransactionAuditLogSelector.filter_by_criteria(
        event_type="transaction.does_not_exist",
    )

    assert list(results) == []

def test_filter_by_criteria_preserves_default_ordering(self):
    older = create_audit_log(
        event_type="transaction.older",
        occurred_at=timezone.now() - timedelta(hours=2),
    )
    newer = create_audit_log(
        event_type="transaction.newer",
        occurred_at=timezone.now() - timedelta(hours=1),
    )

    results = list(
        WalletTransactionAuditLogSelector.filter_by_criteria()
    )

    assert results == [newer, older]

class TestWalletTransactionAuditLogSelectorReadOnlyContract:
def test_selector_exposes_no_create_or_update_operations(self):
assert not hasattr(WalletTransactionAuditLogSelector, "create")
assert not hasattr(WalletTransactionAuditLogSelector, "update")
assert not hasattr(WalletTransactionAuditLogSelector, "delete")

def test_selector_model_attribute_references_audit_log_model(self):
    assert WalletTransactionAuditLogSelector.MODEL is (
        WalletTransactionAuditLog
    )