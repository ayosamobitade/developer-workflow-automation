from future import annotations

from datetime import datetime, timedelta, timezone as datetime_timezone
from uuid import uuid4

import pytest
from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_deletion_log_selector import (
WalletDeletionLogSelector,
)

pytestmark = pytest.mark.django_db

class TestWalletDeletionLogSelector:
@staticmethod
def create_log(**kwargs) -> WalletDeletionLog:
defaults = {
"deletion_reference": f"DEL-{uuid4().hex}",
"deletion_type": WalletDeletionLog.DeletionType.USER_REQUESTED,
"reason": "User requested wallet deletion.",
}
defaults.update(kwargs)
return WalletDeletionLog.objects.create(**defaults)

Code
def test_base_queryset_returns_all_deletion_logs(self):
    first = self.create_log()
    second = self.create_log()

    queryset = WalletDeletionLogSelector.base_queryset()

    assert isinstance(queryset, QuerySet)
    assert set(queryset.values_list("pk", flat=True)) == {
        first.pk,
        second.pk,
    }

def test_optimized_queryset_returns_queryset_with_related_objects_selected(self):
    self.create_log()

    queryset = WalletDeletionLogSelector.optimized_queryset()

    assert isinstance(queryset, QuerySet)
    assert {"wallet", "actor", "approved_by"}.issubset(
        queryset.query.select_related
    )

def test_get_by_id_returns_matching_log(self):
    log = self.create_log()

    result = WalletDeletionLogSelector.get_by_id(log.pk)

    assert result == log

def test_get_by_id_returns_none_for_unknown_id(self):
    result = WalletDeletionLogSelector.get_by_id(uuid4())

    assert result is None

def test_get_by_reference_returns_matching_log(self):
    log = self.create_log(deletion_reference="DEL-REFERENCE-001")

    result = WalletDeletionLogSelector.get_by_reference(
        "DEL-REFERENCE-001"
    )

    assert result == log

@pytest.mark.parametrize("reference", ["", None])
def test_get_by_reference_returns_none_for_empty_reference(self, reference):
    self.create_log()

    assert WalletDeletionLogSelector.get_by_reference(reference) is None

def test_get_by_wallet_returns_logs_for_wallet_id(self):
    wallet_id = uuid4()
    matching = self.create_log(wallet_id=wallet_id)
    self.create_log(wallet_id=uuid4())

    results = WalletDeletionLogSelector.get_by_wallet(wallet_id)

    assert list(results) == [matching]

def test_get_by_wallet_accepts_object_with_primary_key(self):
    wallet_id = uuid4()
    matching = self.create_log(wallet_id=wallet_id)

    class WalletReference:
        pk = wallet_id

    results = WalletDeletionLogSelector.get_by_wallet(WalletReference())

    assert list(results) == [matching]

def test_get_by_wallet_returns_empty_queryset_for_none(self):
    self.create_log()

    results = WalletDeletionLogSelector.get_by_wallet(None)

    assert results.count() == 0

def test_get_by_wallet_reference_returns_matching_logs(self):
    matching = self.create_log(wallet_reference="WALLET-REF-001")
    self.create_log(wallet_reference="WALLET-REF-002")

    results = WalletDeletionLogSelector.get_by_wallet_reference(
        "WALLET-REF-001"
    )

    assert list(results) == [matching]

@pytest.mark.parametrize("reference", ["", None])
def test_get_by_wallet_reference_returns_empty_queryset_for_empty_value(
    self, reference
):
    self.create_log(wallet_reference="WALLET-REF-001")

    assert (
        WalletDeletionLogSelector.get_by_wallet_reference(reference).count()
        == 0
    )

def test_get_by_wallet_identifier_returns_matching_logs(self):
    matching = self.create_log(wallet_identifier="WALLET-ID-001")
    self.create_log(wallet_identifier="WALLET-ID-002")

    results = WalletDeletionLogSelector.get_by_wallet_identifier(
        "WALLET-ID-001"
    )

    assert list(results) == [matching]

@pytest.mark.parametrize("identifier", ["", None])
def test_get_by_wallet_identifier_returns_empty_queryset_for_empty_value(
    self, identifier
):
    self.create_log(wallet_identifier="WALLET-ID-001")

    assert (
        WalletDeletionLogSelector.get_by_wallet_identifier(identifier).count()
        == 0
    )

def test_get_by_actor_returns_logs_for_actor_id(self):
    actor_id = uuid4()
    matching = self.create_log(actor_id=actor_id)
    self.create_log(actor_id=uuid4())

    results = WalletDeletionLogSelector.get_by_actor(actor_id)

    assert list(results) == [matching]

def test_get_by_actor_accepts_object_with_primary_key(self):
    actor_id = uuid4()
    matching = self.create_log(actor_id=actor_id)

    class ActorReference:
        pk = actor_id

    results = WalletDeletionLogSelector.get_by_actor(ActorReference())

    assert list(results) == [matching]

def test_get_by_actor_returns_empty_queryset_for_none(self):
    self.create_log()

    assert WalletDeletionLogSelector.get_by_actor(None).count() == 0

def test_get_by_approver_returns_logs_for_approver_id(self):
    approver_id = uuid4()
    matching = self.create_log(approved_by_id=approver_id)
    self.create_log(approved_by_id=uuid4())

    results = WalletDeletionLogSelector.get_by_approver(approver_id)

    assert list(results) == [matching]

def test_get_by_approver_accepts_object_with_primary_key(self):
    approver_id = uuid4()
    matching = self.create_log(approved_by_id=approver_id)

    class ApproverReference:
        pk = approver_id

    results = WalletDeletionLogSelector.get_by_approver(
        ApproverReference()
    )

    assert list(results) == [matching]

def test_get_by_approver_returns_empty_queryset_for_none(self):
    self.create_log()

    assert WalletDeletionLogSelector.get_by_approver(None).count() == 0

@pytest.mark.parametrize(
    ("method_name", "field_name", "value"),
    [
        (
            "get_by_deletion_type",
            "deletion_type",
            WalletDeletionLog.DeletionType.COMPLIANCE,
        ),
        (
            "get_by_scope",
            "deletion_scope",
            WalletDeletionLog.DeletionScope.SUBACCOUNT,
        ),
        (
            "get_by_method",
            "deletion_method",
            WalletDeletionLog.DeletionMethod.HARD_DELETE,
        ),
        (
            "get_by_status",
            "status",
            WalletDeletionLog.Status.IN_PROGRESS,
        ),
        (
            "get_by_outcome",
            "outcome",
            WalletDeletionLog.Outcome.FAILURE,
        ),
        (
            "get_by_data_disposition",
            "data_disposition",
            WalletDeletionLog.DataDisposition.ARCHIVED,
        ),
        (
            "get_by_severity",
            "severity",
            WalletDeletionLog.Severity.WARNING,
        ),
    ],
)
def test_choice_filter_selectors(self, method_name, field_name, value):
    matching = self.create_log(**{field_name: value})
    self.create_log()

    selector_method = getattr(WalletDeletionLogSelector, method_name)
    results = selector_method(value)

    assert list(results) == [matching]

@pytest.mark.parametrize(
    "method_name",
    [
        "get_by_deletion_type",
        "get_by_scope",
        "get_by_method",
        "get_by_status",
        "get_by_outcome",
        "get_by_data_disposition",
        "get_by_severity",
    ],
)
def test_choice_filter_selectors_return_empty_queryset_for_empty_value(
    self, method_name
):
    self.create_log()

    selector_method = getattr(WalletDeletionLogSelector, method_name)

    assert selector_method("").count() == 0

def test_get_permanent_deletions_returns_only_permanent_records(self):
    permanent = self.create_log(is_permanent=True)
    self.create_log(is_permanent=False)

    results = WalletDeletionLogSelector.get_permanent_deletions()

    assert list(results) == [permanent]

def test_get_approval_required_returns_only_records_requiring_approval(self):
    required = self.create_log(requires_approval=True)
    self.create_log(requires_approval=False)

    results = WalletDeletionLogSelector.get_approval_required()

    assert list(results) == [required]

def test_get_pending_approvals_excludes_rejected_and_cancelled_records(self):
    pending = self.create_log(
        requires_approval=True,
        status=WalletDeletionLog.Status.REQUESTED,
        approved_at=None,
    )
    self.create_log(
        requires_approval=True,
        status=WalletDeletionLog.Status.REJECTED,
        approved_at=None,
    )
    self.create_log(
        requires_approval=True,
        status=WalletDeletionLog.Status.CANCELLED,
        approved_at=None,
    )
    self.create_log(
        requires_approval=False,
        status=WalletDeletionLog.Status.REQUESTED,
        approved_at=None,
    )
    self.create_log(
        requires_approval=True,
        status=WalletDeletionLog.Status.APPROVED,
        approved_at=datetime.now(datetime_timezone.utc),
    )

    results = WalletDeletionLogSelector.get_pending_approvals()

    assert list(results) == [pending]

def test_get_under_legal_hold_returns_only_held_records(self):
    held = self.create_log(legal_hold_applied=True)
    self.create_log(legal_hold_applied=False)

    results = WalletDeletionLogSelector.get_under_legal_hold()

    assert list(results) == [held]

def test_get_retention_due_returns_expired_records_not_under_legal_hold(self):
    reference_time = datetime.now(datetime_timezone.utc)
    due = self.create_log(
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=False,
    )
    self.create_log(
        retention_until=reference_time + timedelta(days=1),
        legal_hold_applied=False,
    )
    self.create_log(
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=True,
    )
    self.create_log(retention_until=None)

    results = WalletDeletionLogSelector.get_retention_due(
        as_of=reference_time
    )

    assert list(results) == [due]

def test_get_retention_due_uses_current_time_when_as_of_is_omitted(self):
    due = self.create_log(
        retention_until=datetime.now(datetime_timezone.utc)
        - timedelta(days=1),
        legal_hold_applied=False,
    )

    results = WalletDeletionLogSelector.get_retention_due()

    assert due in results

def test_get_purge_candidates_returns_only_eligible_completed_records(self):
    reference_time = datetime.now(datetime_timezone.utc)
    completed = self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=False,
        purged_at=None,
    )
    partial = self.create_log(
        status=WalletDeletionLog.Status.PARTIAL,
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=False,
        purged_at=None,
    )
    self.create_log(
        status=WalletDeletionLog.Status.IN_PROGRESS,
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=False,
        purged_at=None,
    )
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=reference_time + timedelta(days=1),
        legal_hold_applied=False,
        purged_at=None,
    )
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=True,
        purged_at=None,
    )
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=reference_time - timedelta(days=1),
        legal_hold_applied=False,
        purged_at=reference_time - timedelta(hours=1),
    )
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=None,
        legal_hold_applied=False,
        purged_at=None,
    )

    results = WalletDeletionLogSelector.get_purge_candidates(
        as_of=reference_time
    )

    assert set(results) == {completed, partial}

def test_get_purge_candidates_uses_current_time_when_as_of_is_omitted(self):
    candidate = self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        retention_until=datetime.now(datetime_timezone.utc)
        - timedelta(days=1),
        legal_hold_applied=False,
        purged_at=None,
    )

    results = WalletDeletionLogSelector.get_purge_candidates()

    assert candidate in results

def test_get_failed_operations_requires_failed_status_and_failure_outcome(self):
    failed = self.create_log(
        status=WalletDeletionLog.Status.FAILED,
        outcome=WalletDeletionLog.Outcome.FAILURE,
    )
    self.create_log(
        status=WalletDeletionLog.Status.FAILED,
        outcome=WalletDeletionLog.Outcome.PENDING,
    )
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        outcome=WalletDeletionLog.Outcome.FAILURE,
    )

    results = WalletDeletionLogSelector.get_failed_operations()

    assert list(results) == [failed]

def test_get_incomplete_operations_excludes_terminal_statuses_and_orders_oldest_first(
    self,
):
    now = datetime.now(datetime_timezone.utc)
    older = self.create_log(requested_at=now - timedelta(days=2))
    newer = self.create_log(requested_at=now - timedelta(days=1))
    self.create_log(
        status=WalletDeletionLog.Status.COMPLETED,
        requested_at=now - timedelta(days=3),
    )
    self.create_log(
        status=WalletDeletionLog.Status.FAILED,
        requested_at=now - timedelta(days=4),
    )
    self.create_log(
        status=WalletDeletionLog.Status.PARTIAL,
        requested_at=now - timedelta(days=5),
    )
    self.create_log(
        status=WalletDeletionLog.Status.REJECTED,
        requested_at=now - timedelta(days=6),
    )
    self.create_log(
        status=WalletDeletionLog.Status.CANCELLED,
        requested_at=now - timedelta(days=7),
    )

    results = WalletDeletionLogSelector.get_incomplete_operations()

    assert list(results) == [older, newer]

def test_get_partially_completed_operations_returns_partial_status(self):
    partial = self.create_log(status=WalletDeletionLog.Status.PARTIAL)
    self.create_log(status=WalletDeletionLog.Status.COMPLETED)

    assert list(
        WalletDeletionLogSelector.get_partially_completed_operations()
    ) == [partial]

def test_get_cancelled_operations_returns_cancelled_records(self):
    cancelled = self.create_log(status=WalletDeletionLog.Status.CANCELLED)
    self.create_log(status=WalletDeletionLog.Status.REQUESTED)

    assert list(WalletDeletionLogSelector.get_cancelled_operations()) == [
        cancelled
    ]

def test_get_rejected_operations_returns_rejected_records(self):
    rejected = self.create_log(status=WalletDeletionLog.Status.REJECTED)
    self.create_log(status=WalletDeletionLog.Status.REQUESTED)

    assert list(WalletDeletionLogSelector.get_rejected_operations()) == [
        rejected
    ]

def test_get_anonymized_operations_returns_records_with_anonymized_timestamp(
    self,
):
    anonymized = self.create_log(
        anonymized_at=datetime.now(datetime_timezone.utc)
    )
    self.create_log(anonymized_at=None)

    assert list(WalletDeletionLogSelector.get_anonymized_operations()) == [
        anonymized
    ]

def test_get_purged_operations_returns_records_with_purge_timestamp(self):
    purged = self.create_log(
        purged_at=datetime.now(datetime_timezone.utc)
    )
    self.create_log(purged_at=None)

    assert list(WalletDeletionLogSelector.get_purged_operations()) == [
        purged
    ]

@pytest.mark.parametrize(
    ("method_name", "field_name", "value"),
    [
        ("get_by_correlation_id", "correlation_id", "CORR-001"),
        ("get_by_request_id", "request_id", "REQ-001"),
        ("get_by_source", "source", "wallet-service"),
    ],
)
def test_identifier_and_source_selectors(
    self, method_name, field_name, value
):
    matching = self.create_log(**{field_name: value})
    self.create_log(**{field_name: f"other-{value}"})

    selector_method = getattr(WalletDeletionLogSelector, method_name)

    assert list(selector_method(value)) == [matching]

@pytest.mark.parametrize(
    "method_name",
    [
        "get_by_correlation_id",
        "get_by_request_id",
        "get_by_source",
    ],
)
def test_identifier_and_source_selectors_return_empty_for_empty_value(
    self, method_name
):
    self.create_log()

    selector_method = getattr(WalletDeletionLogSelector, method_name)

    assert selector_method("").count() == 0

def test_get_requested_between_includes_both_range_boundaries(self):
    start = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 1, 31, tzinfo=datetime_timezone.utc)
    at_start = self.create_log(requested_at=start)
    inside = self.create_log(
        requested_at=start + timedelta(days=10)
    )
    at_end = self.create_log(requested_at=end)
    self.create_log(requested_at=start - timedelta(seconds=1))
    self.create_log(requested_at=end + timedelta(seconds=1))

    results = WalletDeletionLogSelector.get_requested_between(start, end)

    assert set(results) == {at_start, inside, at_end}

def test_get_requested_between_returns_empty_for_reversed_range(self):
    start = datetime(2026, 1, 31, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 1, 1, tzinfo=datetime_timezone.utc)
    self.create_log(requested_at=end)

    assert (
        WalletDeletionLogSelector.get_requested_between(start, end).count()
        == 0
    )

def test_get_completed_between_includes_boundaries_and_excludes_nulls(self):
    start = datetime(2026, 2, 1, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 2, 28, tzinfo=datetime_timezone.utc)
    at_start = self.create_log(completed_at=start)
    inside = self.create_log(
        completed_at=start + timedelta(days=10)
    )
    at_end = self.create_log(completed_at=end)
    self.create_log(completed_at=None)
    self.create_log(completed_at=start - timedelta(seconds=1))
    self.create_log(completed_at=end + timedelta(seconds=1))

    results = WalletDeletionLogSelector.get_completed_between(start, end)

    assert set(results) == {at_start, inside, at_end}

def test_get_completed_between_returns_empty_for_reversed_range(self):
    start = datetime(2026, 2, 28, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 2, 1, tzinfo=datetime_timezone.utc)
    self.create_log(completed_at=end)

    assert (
        WalletDeletionLogSelector.get_completed_between(start, end).count()
        == 0
    )

def test_search_matches_deletion_reference_case_insensitively(self):
    matching = self.create_log(
        deletion_reference="DEL-UNIQUE-SEARCH-001"
    )
    self.create_log(deletion_reference="DEL-OTHER-002")

    results = WalletDeletionLogSelector.search("unique-search")

    assert list(results) == [matching]

@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("wallet_reference", "WALLET-SEARCH-REF"),
        ("wallet_identifier", "WALLET-SEARCH-ID"),
        ("reason", "specific deletion reason"),
        ("description", "additional search description"),
        ("rejection_reason", "rejection detail"),
        ("failure_reason", "failure detail"),
        ("approval_reference", "APPROVAL-SEARCH-001"),
        ("correlation_id", "CORRELATION-SEARCH-001"),
        ("request_id", "REQUEST-SEARCH-001"),
        ("source", "searchable-wallet-component"),
    ],
)
def test_search_matches_each_supported_search_field(self, field_name, value):
    matching = self.create_log(**{field_name: value})
    self.create_log()

    results = WalletDeletionLogSelector.search(value)

    assert list(results) == [matching]

@pytest.mark.parametrize("term", ["", "   ", None])
def test_search_returns_empty_queryset_for_blank_term(self, term):
    self.create_log()

    assert WalletDeletionLogSelector.search(term).count() == 0

def test_filter_records_applies_exact_match_filters(self):
    matching = self.create_log(
        deletion_type=WalletDeletionLog.DeletionType.COMPLIANCE,
        deletion_scope=WalletDeletionLog.DeletionScope.ORGANIZATION,
        deletion_method=WalletDeletionLog.DeletionMethod.HARD_DELETE,
        status=WalletDeletionLog.Status.COMPLETED,
        outcome=WalletDeletionLog.Outcome.SUCCESS,
        data_disposition=WalletDeletionLog.DataDisposition.PURGED,
        severity=WalletDeletionLog.Severity.WARNING,
        source="compliance-service",
        correlation_id="CORR-FILTER-001",
        request_id="REQ-FILTER-001",
    )
    self.create_log(
        deletion_type=WalletDeletionLog.DeletionType.USER_REQUESTED
    )

    results = WalletDeletionLogSelector.filter_records(
        deletion_type=WalletDeletionLog.DeletionType.COMPLIANCE,
        deletion_scope=WalletDeletionLog.DeletionScope.ORGANIZATION,
        deletion_method=WalletDeletionLog.DeletionMethod.HARD_DELETE,
        status=WalletDeletionLog.Status.COMPLETED,
        outcome=WalletDeletionLog.Outcome.SUCCESS,
        data_disposition=WalletDeletionLog.DataDisposition.PURGED,
        severity=WalletDeletionLog.Severity.WARNING,
        source="compliance-service",
        correlation_id="CORR-FILTER-001",
        request_id="REQ-FILTER-001",
    )

    assert list(results) == [matching]

def test_filter_records_applies_boolean_filters_including_false_values(self):
    matching = self.create_log(
        is_permanent=False,
        requires_approval=False,
        legal_hold_applied=True,
    )
    self.create_log(
        is_permanent=True,
        requires_approval=False,
        legal_hold_applied=True,
    )
    self.create_log(
        is_permanent=False,
        requires_approval=True,
        legal_hold_applied=True,
    )
    self.create_log(
        is_permanent=False,
        requires_approval=False,
        legal_hold_applied=False,
    )

    results = WalletDeletionLogSelector.filter_records(
        is_permanent=False,
        requires_approval=False,
        legal_hold_applied=True,
    )

    assert list(results) == [matching]

def test_filter_records_applies_requested_date_bounds(self):
    start = datetime(2026, 3, 1, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 3, 31, tzinfo=datetime_timezone.utc)
    matching = self.create_log(
        requested_at=start + timedelta(days=10)
    )
    self.create_log(requested_at=start - timedelta(days=1))
    self.create_log(requested_at=end + timedelta(days=1))

    results = WalletDeletionLogSelector.filter_records(
        requested_from=start,
        requested_to=end,
    )

    assert list(results) == [matching]

def test_filter_records_applies_completed_date_bounds(self):
    start = datetime(2026, 4, 1, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 4, 30, tzinfo=datetime_timezone.utc)
    matching = self.create_log(
        completed_at=start + timedelta(days=10)
    )
    self.create_log(completed_at=start - timedelta(days=1))
    self.create_log(completed_at=end + timedelta(days=1))
    self.create_log(completed_at=None)

    results = WalletDeletionLogSelector.filter_records(
        completed_from=start,
        completed_to=end,
    )

    assert list(results) == [matching]

def test_filter_records_returns_empty_for_reversed_requested_range(self):
    start = datetime(2026, 5, 31, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 5, 1, tzinfo=datetime_timezone.utc)
    self.create_log(requested_at=end)

    results = WalletDeletionLogSelector.filter_records(
        requested_from=start,
        requested_to=end,
    )

    assert results.count() == 0

def test_filter_records_returns_empty_for_reversed_completed_range(self):
    start = datetime(2026, 6, 30, tzinfo=datetime_timezone.utc)
    end = datetime(2026, 6, 1, tzinfo=datetime_timezone.utc)
    self.create_log(completed_at=end)

    results = WalletDeletionLogSelector.filter_records(
        completed_from=start,
        completed_to=end,
    )

    assert results.count() == 0

def test_filter_records_ignores_empty_exact_match_values(self):
    log = self.create_log(
        source="wallet-api",
        correlation_id="CORR-IGNORE-001",
    )

    results = WalletDeletionLogSelector.filter_records(
        source="",
        correlation_id="",
        request_id="",
    )

    assert list(results) == [log]

def test_list_recent_returns_newest_requested_records_first(self):
    now = datetime.now(datetime_timezone.utc)
    oldest = self.create_log(requested_at=now - timedelta(days=3))
    newest = self.create_log(requested_at=now)
    middle = self.create_log(requested_at=now - timedelta(days=1))

    results = WalletDeletionLogSelector.list_recent()

    assert list(results) == [newest, middle, oldest]

def test_list_recent_respects_limit(self):
    now = datetime.now(datetime_timezone.utc)
    first = self.create_log(requested_at=now - timedelta(days=2))
    second = self.create_log(requested_at=now - timedelta(days=1))
    newest = self.create_log(requested_at=now)

    results = WalletDeletionLogSelector.list_recent(limit=2)

    assert list(results) == [newest, second]
    assert first not in results

@pytest.mark.parametrize("limit", [0, -1, -100])
def test_list_recent_returns_empty_queryset_for_non_positive_limit(
    self, limit
):
    self.create_log()

    assert WalletDeletionLogSelector.list_recent(limit=limit).count() == 0

def test_list_for_wallet_returns_newest_history_first(self):
    wallet_id = uuid4()
    now = datetime.now(datetime_timezone.utc)
    oldest = self.create_log(
        wallet_id=wallet_id,
        requested_at=now - timedelta(days=3),
    )
    newest = self.create_log(
        wallet_id=wallet_id,
        requested_at=now,
    )
    middle = self.create_log(
        wallet_id=wallet_id,
        requested_at=now - timedelta(days=1),
    )
    self.create_log(wallet_id=uuid4(), requested_at=now)

    results = WalletDeletionLogSelector.list_for_wallet(wallet_id)

    assert list(results) == [newest, middle, oldest]

def test_list_for_wallet_accepts_object_with_primary_key(self):
    wallet_id = uuid4()
    matching = self.create_log(wallet_id=wallet_id)

    class WalletReference:
        pk = wallet_id

    results = WalletDeletionLogSelector.list_for_wallet(
        WalletReference()
    )

    assert list(results) == [matching]

def test_list_for_wallet_respects_limit(self):
    wallet_id = uuid4()
    now = datetime.now(datetime_timezone.utc)
    oldest = self.create_log(
        wallet_id=wallet_id,
        requested_at=now - timedelta(days=2),
    )
    newest = self.create_log(wallet_id=wallet_id, requested_at=now)
    middle = self.create_log(
        wallet_id=wallet_id,
        requested_at=now - timedelta(days=1),
    )

    results = WalletDeletionLogSelector.list_for_wallet(
        wallet_id,
        limit=2,
    )

    assert list(results) == [newest, middle]
    assert oldest not in results

@pytest.mark.parametrize("limit", [0, -1, -10])
def test_list_for_wallet_returns_empty_queryset_for_non_positive_limit(
    self, limit
):
    wallet_id = uuid4()
    self.create_log(wallet_id=wallet_id)

    results = WalletDeletionLogSelector.list_for_wallet(
        wallet_id,
        limit=limit,
    )

    assert results.count() == 0

def test_list_for_wallet_without_limit_returns_all_matching_records(self):
    wallet_id = uuid4()
    first = self.create_log(wallet_id=wallet_id)
    second = self.create_log(wallet_id=wallet_id)

    results = WalletDeletionLogSelector.list_for_wallet(wallet_id)

    assert set(results) == {first, second}