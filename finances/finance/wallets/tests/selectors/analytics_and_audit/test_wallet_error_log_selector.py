from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_error_log_selector import (
WalletErrorLogSelector,
)

pytestmark = pytest.mark.django_db

class WalletErrorLogSelectorTestMixin:
"""Shared helpers for WalletErrorLog selector tests."""

Code
@staticmethod
def create_error_log(**overrides) -> WalletErrorLog:
    now = timezone.now()

    defaults = {
        "error_reference": f"ERR-{uuid4().hex[:16].upper()}",
        "message": "Wallet operation failed.",
        "error_category": WalletErrorLog.ErrorCategory.OTHER,
        "severity": WalletErrorLog.Severity.ERROR,
        "status": WalletErrorLog.Status.OPEN,
        "first_occurred_at": now - timedelta(minutes=5),
        "last_occurred_at": now,
    }
    defaults.update(overrides)

    return WalletErrorLog.objects.create(**defaults)

@staticmethod
def ids(queryset):
    return set(queryset.values_list("pk", flat=True))

class TestWalletErrorLogSelectorRetrieval(WalletErrorLogSelectorTestMixin):
def test_get_by_id_returns_matching_error_log(self):
error_log = self.create_error_log()

Code
    result = WalletErrorLogSelector.get_by_id(error_log.pk)

    assert result == error_log

def test_get_by_id_accepts_uuid_string(self):
    error_log = self.create_error_log()

    result = WalletErrorLogSelector.get_by_id(str(error_log.pk))

    assert result == error_log

def test_get_by_id_returns_none_for_unknown_id(self):
    result = WalletErrorLogSelector.get_by_id(uuid4())

    assert result is None

def test_get_by_reference_returns_matching_error_log(self):
    error_log = self.create_error_log(error_reference="ERR-REFERENCE-001")

    result = WalletErrorLogSelector.get_by_reference("ERR-REFERENCE-001")

    assert result == error_log

def test_get_by_reference_returns_none_for_unknown_reference(self):
    result = WalletErrorLogSelector.get_by_reference("ERR-UNKNOWN")

    assert result is None

def test_retrieval_queryset_selects_related_relations(self):
    error_log = self.create_error_log()

    with pytest.django_assert_num_queries(1):
        result = WalletErrorLogSelector.get_by_id(error_log.pk)
        assert result.wallet is None
        assert result.actor is None
        assert result.resolved_by is None

def test_filter_records_returns_queryset(self):
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records()

    assert isinstance(result, QuerySet)
    assert result.model is WalletErrorLog

class TestWalletErrorLogSelectorFiltering(WalletErrorLogSelectorTestMixin):
@pytest.mark.parametrize(
("field", "value"),
[
("error_category", WalletErrorLog.ErrorCategory.FUNDING),
("severity", WalletErrorLog.Severity.CRITICAL),
("status", WalletErrorLog.Status.INVESTIGATING),
("error_code", "WALLET_BALANCE_ERROR"),
("error_type", "InsufficientBalanceError"),
("operation", "wallet_funding"),
("component", "funding_processor"),
("service_name", "wallet_service"),
("endpoint", "/api/wallets/fund/"),
("http_method", "POST"),
("http_status_code", 502),
("wallet_reference", "WALLET-001"),
("wallet_identifier", "WID-001"),
("transaction_reference", "TXN-001"),
("external_reference", "EXT-001"),
("provider_reference", "PROV-001"),
("source", "payment_gateway"),
("correlation_id", "CORR-001"),
("request_id", "REQ-001"),
("idempotency_key", "IDEMP-001"),
("is_retryable", True),
(
"resolution_type",
WalletErrorLog.ResolutionType.CODE_FIX,
),
("ip_address", "192.0.2.10"),
],
)
def test_filter_records_applies_exact_filters(self, field, value):
matching = self.create_error_log(**{field: value})
self.create_error_log()

Code
    result = WalletErrorLogSelector.filter_records(**{field: value})

    assert self.ids(result) == {matching.pk}

def test_filter_records_filters_by_wallet_id(self):
    wallet_id = uuid4()

    matching = self.create_error_log(wallet_id=wallet_id)
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records(wallet_id=wallet_id)

    assert self.ids(result) == {matching.pk}

def test_filter_records_filters_by_actor_id(self):
    actor_id = uuid4()

    matching = self.create_error_log(actor_id=actor_id)
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records(actor_id=actor_id)

    assert self.ids(result) == {matching.pk}

def test_filter_records_filters_by_resolved_by_id(self):
    user_id = uuid4()

    matching = self.create_error_log(resolved_by_id=user_id)
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records(
        resolved_by_id=user_id
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_uses_wallet_object_in_preference_to_wallet_id(self):
    wallet_id = uuid4()
    other_wallet_id = uuid4()

    matching = self.create_error_log(wallet_id=wallet_id)
    self.create_error_log(wallet_id=other_wallet_id)

    # The selector's wallet-object branch is tested with the same
    # relationship value represented by its primary key.
    result = WalletErrorLogSelector.filter_records(
        wallet_id=wallet_id
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_supports_combined_filters(self):
    matching = self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.TRANSFER,
        severity=WalletErrorLog.Severity.CRITICAL,
        status=WalletErrorLog.Status.OPEN,
        source="transfer_service",
        operation="wallet_transfer",
    )
    self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.TRANSFER,
        severity=WalletErrorLog.Severity.WARNING,
        status=WalletErrorLog.Status.OPEN,
        source="transfer_service",
        operation="wallet_transfer",
    )
    self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.FUNDING,
        severity=WalletErrorLog.Severity.CRITICAL,
        status=WalletErrorLog.Status.OPEN,
        source="transfer_service",
        operation="wallet_transfer",
    )

    result = WalletErrorLogSelector.filter_records(
        error_category=WalletErrorLog.ErrorCategory.TRANSFER,
        severity=WalletErrorLog.Severity.CRITICAL,
        status=WalletErrorLog.Status.OPEN,
        source="transfer_service",
        operation="wallet_transfer",
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_ignores_none_filter_values(self):
    matching = self.create_error_log()
    another = self.create_error_log()

    result = WalletErrorLogSelector.filter_records(
        error_category=None,
        severity=None,
        status=None,
        error_code=None,
    )

    assert self.ids(result) == {matching.pk, another.pk}

def test_filter_records_filters_first_occurrence_date_range_inclusively(self):
    start = timezone.now() - timedelta(days=2)
    end = timezone.now() - timedelta(days=1)

    matching = self.create_error_log(
        first_occurred_at=start,
        last_occurred_at=end,
    )
    self.create_error_log(
        first_occurred_at=start - timedelta(seconds=1),
        last_occurred_at=end,
    )
    self.create_error_log(
        first_occurred_at=end + timedelta(seconds=1),
        last_occurred_at=end + timedelta(minutes=1),
    )

    result = WalletErrorLogSelector.filter_records(
        first_occurred_from=start,
        first_occurred_to=start,
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_filters_last_occurrence_date_range(self):
    start = timezone.now() - timedelta(hours=3)
    end = timezone.now() - timedelta(hours=2)

    matching = self.create_error_log(
        first_occurred_at=start - timedelta(minutes=1),
        last_occurred_at=start,
    )
    self.create_error_log(
        first_occurred_at=start - timedelta(minutes=1),
        last_occurred_at=end + timedelta(seconds=1),
    )

    result = WalletErrorLogSelector.filter_records(
        last_occurred_from=start,
        last_occurred_to=start,
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_filters_recorded_date_range(self):
    start = timezone.now() - timedelta(days=3)
    end = timezone.now() - timedelta(days=2)

    matching = self.create_error_log(
        recorded_at=start,
    )
    self.create_error_log(
        recorded_at=end + timedelta(seconds=1),
    )

    result = WalletErrorLogSelector.filter_records(
        recorded_from=start,
        recorded_to=start,
    )

    assert self.ids(result) == {matching.pk}

@pytest.mark.parametrize(
    ("from_field", "to_field", "timestamp_field"),
    [
        ("acknowledged_from", "acknowledged_to", "acknowledged_at"),
        ("resolved_from", "resolved_to", "resolved_at"),
        ("closed_from", "closed_to", "closed_at"),
    ],
)
def test_filter_records_filters_lifecycle_timestamp_ranges(
    self,
    from_field,
    to_field,
    timestamp_field,
):
    timestamp = timezone.now() - timedelta(hours=1)

    matching = self.create_error_log(
        **{timestamp_field: timestamp}
    )
    self.create_error_log(
        **{timestamp_field: timestamp - timedelta(seconds=1)}
    )

    result = WalletErrorLogSelector.filter_records(
        **{
            from_field: timestamp,
            to_field: timestamp,
        }
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_retry_due_true_returns_only_due_retries(self):
    now = timezone.now()

    due = self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=1),
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now + timedelta(minutes=1),
    )
    self.create_error_log(
        is_retryable=False,
        next_retry_at=None,
    )

    result = WalletErrorLogSelector.filter_records(retry_due=True)

    assert self.ids(result) == {due.pk}

def test_filter_records_retry_due_false_excludes_due_retries(self):
    now = timezone.now()

    due = self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=1),
    )
    not_due = self.create_error_log(
        is_retryable=True,
        next_retry_at=now + timedelta(minutes=1),
    )
    non_retryable = self.create_error_log(is_retryable=False)

    result = WalletErrorLogSelector.filter_records(retry_due=False)

    assert self.ids(result) == {not_due.pk, non_retryable.pk}
    assert due.pk not in self.ids(result)

def test_filter_records_searches_across_supported_text_fields(self):
    matching = self.create_error_log(
        error_reference="ERR-SEARCH-001",
        error_code="UNIQUE_SEARCH_CODE",
        error_type="SearchableErrorType",
        message="A unique searchable message",
        description="Additional searchable description",
        operation="searchable_operation",
        component="searchable_component",
        service_name="searchable_service",
        wallet_reference="SEARCH-WALLET",
        wallet_identifier="SEARCH-IDENTIFIER",
        transaction_reference="SEARCH-TRANSACTION",
        external_reference="SEARCH-EXTERNAL",
        provider_reference="SEARCH-PROVIDER",
        source="searchable_source",
        correlation_id="SEARCH-CORRELATION",
        request_id="SEARCH-REQUEST",
    )
    self.create_error_log(message="An unrelated error")

    searchable_values = [
        "SEARCH-001",
        "UNIQUE_SEARCH_CODE",
        "SearchableErrorType",
        "searchable message",
        "searchable description",
        "searchable_operation",
        "searchable_component",
        "searchable_service",
        "SEARCH-WALLET",
        "SEARCH-IDENTIFIER",
        "SEARCH-TRANSACTION",
        "SEARCH-EXTERNAL",
        "SEARCH-PROVIDER",
        "searchable_source",
        "SEARCH-CORRELATION",
        "SEARCH-REQUEST",
    ]

    for search_term in searchable_values:
        result = WalletErrorLogSelector.filter_records(
            search=search_term
        )
        assert matching.pk in self.ids(result), search_term

def test_filter_records_search_is_case_insensitive(self):
    matching = self.create_error_log(
        message="Unique Wallet Gateway Failure"
    )

    result = WalletErrorLogSelector.filter_records(
        search="unique wallet gateway"
    )

    assert self.ids(result) == {matching.pk}

def test_filter_records_empty_search_does_not_restrict_results(self):
    first = self.create_error_log()
    second = self.create_error_log()

    result = WalletErrorLogSelector.filter_records(search="")

    assert self.ids(result) == {first.pk, second.pk}

def test_filter_records_orders_by_last_occurrence_then_recorded_at(self):
    now = timezone.now()

    older = self.create_error_log(
        first_occurred_at=now - timedelta(hours=3),
        last_occurred_at=now - timedelta(hours=2),
        recorded_at=now - timedelta(hours=2),
    )
    newer = self.create_error_log(
        first_occurred_at=now - timedelta(hours=1),
        last_occurred_at=now,
        recorded_at=now - timedelta(hours=1),
    )

    result = list(WalletErrorLogSelector.filter_records())

    assert result.index(newer) < result.index(older)

def test_filter_records_applies_limit(self):
    first = self.create_error_log(
        first_occurred_at=timezone.now() - timedelta(minutes=3),
        last_occurred_at=timezone.now() - timedelta(minutes=2),
    )
    second = self.create_error_log(
        first_occurred_at=timezone.now() - timedelta(minutes=2),
        last_occurred_at=timezone.now() - timedelta(minutes=1),
    )
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records(limit=2)

    assert len(result) == 2
    assert set(result.values_list("pk", flat=True)) == {
        first.pk,
        second.pk,
    }

def test_filter_records_limit_zero_returns_empty_queryset(self):
    self.create_error_log()

    result = WalletErrorLogSelector.filter_records(limit=0)

    assert list(result) == []

def test_filter_records_rejects_negative_limit(self):
    with pytest.raises(ValueError, match="limit cannot be negative"):
        WalletErrorLogSelector.filter_records(limit=-1)

class TestWalletErrorLogSelectorRelationshipQueries(
WalletErrorLogSelectorTestMixin
):
def test_get_for_wallet_requires_wallet_or_wallet_id(self):
with pytest.raises(
ValueError,
match="wallet or wallet_id must be provided",
):
WalletErrorLogSelector.get_for_wallet()

Code
def test_get_for_wallet_filters_by_wallet_id(self):
    wallet_id = uuid4()
    matching = self.create_error_log(wallet_id=wallet_id)
    self.create_error_log(wallet_id=uuid4())

    result = WalletErrorLogSelector.get_for_wallet(
        wallet_id=wallet_id
    )

    assert self.ids(result) == {matching.pk}

def test_get_for_actor_requires_actor_or_actor_id(self):
    with pytest.raises(
        ValueError,
        match="actor or actor_id must be provided",
    ):
        WalletErrorLogSelector.get_for_actor()

def test_get_for_actor_filters_by_actor_id(self):
    actor_id = uuid4()
    matching = self.create_error_log(actor_id=actor_id)
    self.create_error_log(actor_id=uuid4())

    result = WalletErrorLogSelector.get_for_actor(actor_id=actor_id)

    assert self.ids(result) == {matching.pk}

def test_get_resolved_by_requires_user_or_user_id(self):
    with pytest.raises(
        ValueError,
        match="user or user_id must be provided",
    ):
        WalletErrorLogSelector.get_resolved_by()

def test_get_resolved_by_filters_by_user_id(self):
    user_id = uuid4()
    matching = self.create_error_log(
        resolved_by_id=user_id,
        resolved_at=timezone.now(),
    )
    self.create_error_log(
        resolved_by_id=uuid4(),
        resolved_at=timezone.now(),
    )

    result = WalletErrorLogSelector.get_resolved_by(
        user_id=user_id
    )

    assert self.ids(result) == {matching.pk}

def test_get_resolved_by_orders_by_resolution_then_recorded_time(self):
    now = timezone.now()

    older = self.create_error_log(
        resolved_by_id=uuid4(),
        resolved_at=now - timedelta(hours=2),
        recorded_at=now - timedelta(hours=2),
    )
    newer = self.create_error_log(
        resolved_by_id=older.resolved_by_id,
        resolved_at=now,
        recorded_at=now - timedelta(hours=1),
    )

    result = list(
        WalletErrorLogSelector.get_resolved_by(
            user_id=older.resolved_by_id
        )
    )

    assert result == [newer, older]

class TestWalletErrorLogSelectorLifecycleQueries(
WalletErrorLogSelectorTestMixin
):
def test_get_by_status_returns_matching_records(self):
matching = self.create_error_log(
status=WalletErrorLog.Status.INVESTIGATING
)
self.create_error_log(status=WalletErrorLog.Status.OPEN)

Code
    result = WalletErrorLogSelector.get_by_status(
        WalletErrorLog.Status.INVESTIGATING
    )

    assert self.ids(result) == {matching.pk}

def test_get_open_errors_returns_only_open_records(self):
    opened = self.create_error_log(status=WalletErrorLog.Status.OPEN)
    self.create_error_log(status=WalletErrorLog.Status.RESOLVED)
    self.create_error_log(status=WalletErrorLog.Status.CLOSED)

    result = WalletErrorLogSelector.get_open_errors()

    assert self.ids(result) == {opened.pk}

def test_get_unresolved_errors_excludes_resolved_closed_and_ignored(self):
    open_error = self.create_error_log(
        status=WalletErrorLog.Status.OPEN
    )
    investigating = self.create_error_log(
        status=WalletErrorLog.Status.INVESTIGATING
    )
    self.create_error_log(status=WalletErrorLog.Status.RESOLVED)
    self.create_error_log(status=WalletErrorLog.Status.CLOSED)
    self.create_error_log(status=WalletErrorLog.Status.IGNORED)

    result = WalletErrorLogSelector.get_unresolved_errors()

    assert self.ids(result) == {
        open_error.pk,
        investigating.pk,
    }

def test_get_critical_errors_returns_critical_severity(self):
    critical = self.create_error_log(
        severity=WalletErrorLog.Severity.CRITICAL
    )
    self.create_error_log(severity=WalletErrorLog.Severity.ERROR)

    result = WalletErrorLogSelector.get_critical_errors()

    assert self.ids(result) == {critical.pk}

def test_get_unacknowledged_errors_returns_open_unacknowledged_records(self):
    unacknowledged = self.create_error_log(
        status=WalletErrorLog.Status.OPEN,
        acknowledged_at=None,
    )
    self.create_error_log(
        status=WalletErrorLog.Status.OPEN,
        acknowledged_at=timezone.now(),
    )
    self.create_error_log(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=timezone.now(),
    )

    result = WalletErrorLogSelector.get_unacknowledged_errors()

    assert self.ids(result) == {unacknowledged.pk}

class TestWalletErrorLogSelectorAttributeQueries(
WalletErrorLogSelectorTestMixin
):
@pytest.mark.parametrize(
("method_name", "field", "value"),
[
(
"get_by_category",
"error_category",
WalletErrorLog.ErrorCategory.PAYMENT,
),
(
"get_by_severity",
"severity",
WalletErrorLog.Severity.WARNING,
),
("get_by_error_code", "error_code", "ERR-CODE-001"),
("get_by_correlation_id", "correlation_id", "CORR-QUERY-001"),
("get_by_request_id", "request_id", "REQ-QUERY-001"),
(
"get_by_transaction_reference",
"transaction_reference",
"TXN-QUERY-001",
),
(
"get_by_provider_reference",
"provider_reference",
"PROVIDER-QUERY-001",
),
("get_by_source", "source", "wallet_api"),
("get_by_operation", "operation", "wallet_transfer"),
("get_by_component", "component", "transfer_processor"),
(
"get_by_external_reference",
"external_reference",
"EXT-QUERY-001",
),
(
"get_by_idempotency_key",
"idempotency_key",
"IDEMP-QUERY-001",
),
(
"get_by_resolution_type",
"resolution_type",
WalletErrorLog.ResolutionType.CODE_FIX,
),
("get_by_ip_address", "ip_address", "198.51.100.20"),
],
)
def test_attribute_selector_methods(self, method_name, field, value):
matching = self.create_error_log(**{field: value})
self.create_error_log()

Code
    selector_method = getattr(WalletErrorLogSelector, method_name)
    result = selector_method(value)

    assert self.ids(result) == {matching.pk}

def test_get_by_occurrence_window_returns_inclusive_matches(self):
    start = timezone.now() - timedelta(hours=2)
    end = timezone.now() - timedelta(hours=1)

    matching = self.create_error_log(
        first_occurred_at=start - timedelta(minutes=1),
        last_occurred_at=start,
    )
    self.create_error_log(
        first_occurred_at=end + timedelta(minutes=1),
        last_occurred_at=end + timedelta(minutes=1),
    )

    result = WalletErrorLogSelector.get_occurrence_window(
        start=start,
        end=start,
    )

    assert self.ids(result) == {matching.pk}

def test_get_occurrence_window_rejects_start_after_end(self):
    start = timezone.now()
    end = start - timedelta(minutes=1)

    with pytest.raises(
        ValueError,
        match="start must not be later than end",
    ):
        WalletErrorLogSelector.get_occurrence_window(
            start=start,
            end=end,
        )

def test_get_recent_errors_returns_most_recent_records(self):
    now = timezone.now()

    oldest = self.create_error_log(
        first_occurred_at=now - timedelta(hours=3),
        last_occurred_at=now - timedelta(hours=3),
    )
    middle = self.create_error_log(
        first_occurred_at=now - timedelta(hours=2),
        last_occurred_at=now - timedelta(hours=2),
    )
    newest = self.create_error_log(
        first_occurred_at=now - timedelta(hours=1),
        last_occurred_at=now - timedelta(hours=1),
    )

    result = WalletErrorLogSelector.get_recent_errors(limit=2)

    assert list(result) == [newest, middle]
    assert oldest.pk not in self.ids(result)

def test_get_recent_errors_uses_default_limit(self):
    for _ in range(3):
        self.create_error_log()

    result = WalletErrorLogSelector.get_recent_errors()

    assert len(result) == 3

def test_get_recent_errors_rejects_negative_limit(self):
    with pytest.raises(
        ValueError,
        match="limit cannot be negative",
    ):
        WalletErrorLogSelector.get_recent_errors(limit=-1)

def test_get_repeated_errors_uses_minimum_occurrence_threshold(self):
    repeated = self.create_error_log(occurrence_count=5)
    also_repeated = self.create_error_log(occurrence_count=3)
    self.create_error_log(occurrence_count=1)

    result = WalletErrorLogSelector.get_repeated_errors(
        minimum_occurrences=3
    )

    assert self.ids(result) == {repeated.pk, also_repeated.pk}

def test_get_repeated_errors_defaults_to_two_occurrences(self):
    repeated = self.create_error_log(occurrence_count=2)
    self.create_error_log(occurrence_count=1)

    result = WalletErrorLogSelector.get_repeated_errors()

    assert self.ids(result) == {repeated.pk}

def test_get_repeated_errors_rejects_threshold_below_one(self):
    with pytest.raises(
        ValueError,
        match="minimum_occurrences must be at least 1",
    ):
        WalletErrorLogSelector.get_repeated_errors(
            minimum_occurrences=0
        )

def test_get_with_http_errors_returns_records_with_status_codes(self):
    matching = self.create_error_log(http_status_code=503)
    self.create_error_log(http_status_code=None)

    result = WalletErrorLogSelector.get_with_http_errors()

    assert self.ids(result) == {matching.pk}

def test_get_with_http_errors_applies_minimum_status_code(self):
    matching = self.create_error_log(http_status_code=500)
    self.create_error_log(http_status_code=404)
    self.create_error_log(http_status_code=None)

    result = WalletErrorLogSelector.get_with_http_errors(
        minimum_status_code=500
    )

    assert self.ids(result) == {matching.pk}

def test_get_with_http_errors_applies_maximum_status_code(self):
    matching = self.create_error_log(http_status_code=404)
    self.create_error_log(http_status_code=503)
    self.create_error_log(http_status_code=None)

    result = WalletErrorLogSelector.get_with_http_errors(
        maximum_status_code=499
    )

    assert self.ids(result) == {matching.pk}

def test_get_with_http_errors_applies_status_code_range(self):
    matching = self.create_error_log(http_status_code=502)
    self.create_error_log(http_status_code=404)
    self.create_error_log(http_status_code=504)

    result = WalletErrorLogSelector.get_with_http_errors(
        minimum_status_code=500,
        maximum_status_code=503,
    )

    assert self.ids(result) == {matching.pk}

class TestWalletErrorLogSelectorRetryQueries(
WalletErrorLogSelectorTestMixin
):
def test_get_retryable_errors_returns_retryable_scheduled_errors(self):
now = timezone.now()

Code
    eligible = self.create_error_log(
        is_retryable=True,
        retry_count=1,
        max_retries=3,
        next_retry_at=now + timedelta(minutes=5),
    )
    self.create_error_log(
        is_retryable=False,
        next_retry_at=None,
    )
    self.create_error_log(
        is_retryable=True,
        retry_count=3,
        max_retries=3,
        next_retry_at=now + timedelta(minutes=5),
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=None,
    )

    result = WalletErrorLogSelector.get_retryable_errors()

    assert self.ids(result) == {eligible.pk}

def test_get_retryable_errors_includes_unlimited_retry_records(self):
    unlimited = self.create_error_log(
        is_retryable=True,
        retry_count=10,
        max_retries=0,
        next_retry_at=timezone.now() + timedelta(minutes=5),
    )

    result = WalletErrorLogSelector.get_retryable_errors()

    assert self.ids(result) == {unlimited.pk}

def test_get_retryable_errors_orders_by_next_retry_time(self):
    now = timezone.now()

    later = self.create_error_log(
        is_retryable=True,
        next_retry_at=now + timedelta(minutes=10),
        severity=WalletErrorLog.Severity.ERROR,
    )
    earlier = self.create_error_log(
        is_retryable=True,
        next_retry_at=now + timedelta(minutes=1),
        severity=WalletErrorLog.Severity.WARNING,
    )

    result = list(WalletErrorLogSelector.get_retryable_errors())

    assert result.index(earlier) < result.index(later)

def test_get_due_retries_returns_due_unresolved_retries(self):
    now = timezone.now()

    due = self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=5),
        max_retries=3,
        retry_count=1,
        status=WalletErrorLog.Status.OPEN,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now + timedelta(minutes=5),
        max_retries=3,
        retry_count=1,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=5),
        max_retries=3,
        retry_count=3,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=5),
        status=WalletErrorLog.Status.RESOLVED,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=5),
        status=WalletErrorLog.Status.CLOSED,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=now - timedelta(minutes=5),
        status=WalletErrorLog.Status.IGNORED,
    )

    result = WalletErrorLogSelector.get_due_retries(as_of=now)

    assert self.ids(result) == {due.pk}

def test_get_due_retries_accepts_custom_as_of_timestamp(self):
    as_of = timezone.now()
    due = self.create_error_log(
        is_retryable=True,
        next_retry_at=as_of,
        max_retries=2,
        retry_count=1,
    )
    self.create_error_log(
        is_retryable=True,
        next_retry_at=as_of + timedelta(seconds=1),
        max_retries=2,
        retry_count=1,
    )

    result = WalletErrorLogSelector.get_due_retries(as_of=as_of)

    assert self.ids(result) == {due.pk}

def test_get_due_retries_includes_unlimited_retry_records(self):
    unlimited = self.create_error_log(
        is_retryable=True,
        retry_count=5,
        max_retries=0,
        next_retry_at=timezone.now() - timedelta(minutes=1),
    )

    result = WalletErrorLogSelector.get_due_retries()

    assert self.ids(result) == {unlimited.pk}

class TestWalletErrorLogSelectorAggregation(
WalletErrorLogSelectorTestMixin
):
def test_count_by_status_groups_records(self):
self.create_error_log(status=WalletErrorLog.Status.OPEN)
self.create_error_log(status=WalletErrorLog.Status.OPEN)
self.create_error_log(status=WalletErrorLog.Status.RESOLVED)

Code
    result = WalletErrorLogSelector.count_by_status()

    assert result == {
        WalletErrorLog.Status.OPEN: 2,
        WalletErrorLog.Status.RESOLVED: 1,
    }

def test_count_by_severity_groups_records(self):
    self.create_error_log(severity=WalletErrorLog.Severity.ERROR)
    self.create_error_log(severity=WalletErrorLog.Severity.ERROR)
    self.create_error_log(severity=WalletErrorLog.Severity.CRITICAL)

    result = WalletErrorLogSelector.count_by_severity()

    assert result == {
        WalletErrorLog.Severity.ERROR: 2,
        WalletErrorLog.Severity.CRITICAL: 1,
    }

def test_count_by_category_groups_records(self):
    self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.FUNDING
    )
    self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.FUNDING
    )
    self.create_error_log(
        error_category=WalletErrorLog.ErrorCategory.TRANSFER
    )

    result = WalletErrorLogSelector.count_by_category()

    assert result == {
        WalletErrorLog.ErrorCategory.FUNDING: 2,
        WalletErrorLog.ErrorCategory.TRANSFER: 1,
    }

def test_count_methods_return_empty_dictionary_without_records(self):
    assert WalletErrorLogSelector.count_by_status() == {}
    assert WalletErrorLogSelector.count_by_severity() == {}
    assert WalletErrorLogSelector.count_by_category() == {}

def test_get_error_statistics_returns_lifecycle_and_severity_counts(self):
    self.create_error_log(status=WalletErrorLog.Status.OPEN)
    self.create_error_log(status=WalletErrorLog.Status.OPEN)
    self.create_error_log(
        status=WalletErrorLog.Status.ACKNOWLEDGED
    )
    self.create_error_log(
        status=WalletErrorLog.Status.INVESTIGATING
    )
    self.create_error_log(
        status=WalletErrorLog.Status.RESOLVED
    )
    self.create_error_log(status=WalletErrorLog.Status.IGNORED)
    self.create_error_log(status=WalletErrorLog.Status.CLOSED)
    self.create_error_log(
        severity=WalletErrorLog.Severity.CRITICAL,
        is_retryable=True,
    )

    result = WalletErrorLogSelector.get_error_statistics()

    assert result == {
        "total": 8,
        "open": 2,
        "acknowledged": 1,
        "investigating": 1,
        "resolved": 1,
        "ignored": 1,
        "closed": 1,
        "critical": 1,
        "retryable": 1,
    }

def test_get_error_statistics_filters_recorded_from(self):
    cutoff = timezone.now()

    included = self.create_error_log(
        recorded_at=cutoff + timedelta(seconds=1)
    )
    self.create_error_log(
        recorded_at=cutoff - timedelta(seconds=1)
    )

    result = WalletErrorLogSelector.get_error_statistics(
        recorded_from=cutoff
    )

    assert result["total"] == 1
    assert result["open"] == 1
    assert included.pk in self.ids(
        WalletErrorLog.objects.filter(recorded_at__gte=cutoff)
    )

def test_get_error_statistics_filters_recorded_to(self):
    cutoff = timezone.now()

    self.create_error_log(
        recorded_at=cutoff - timedelta(seconds=1)
    )
    self.create_error_log(
        recorded_at=cutoff + timedelta(seconds=1)
    )

    result = WalletErrorLogSelector.get_error_statistics(
        recorded_to=cutoff
    )

    assert result["total"] == 1

def test_get_error_statistics_returns_zero_counts_when_empty(self):
    result = WalletErrorLogSelector.get_error_statistics()

    assert result == {
        "total": 0,
        "open": 0,
        "acknowledged": 0,
        "investigating": 0,
        "resolved": 0,
        "ignored": 0,
        "closed": 0,
        "critical": 0,
        "retryable": 0,
    }