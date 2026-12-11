from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest
from django.db.models import Q
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)
from core.finance.payment_methods.selectors.audit_and_synchronization import (
    payment_method_synchronization_log_selector as selectors,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def queryset():
    query = MagicMock()
    query.select_related.return_value = query
    query.filter.return_value = query
    query.exclude.return_value = query
    return query


@pytest.fixture
def mock_queryset(queryset):
    with patch.object(
        selectors.PaymentMethodSynchronizationLog.objects,
        "all",
        return_value=queryset,
    ) as manager_all:
        yield manager_all


def test_selector_constants_match_model_choices():
    assert selectors.TERMINAL_EVENT_TYPES == (
        PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
        PaymentMethodSynchronizationLog.EventType.FAILED,
        PaymentMethodSynchronizationLog.EventType.PARTIALLY_SUCCEEDED,
        PaymentMethodSynchronizationLog.EventType.CANCELLED,
        PaymentMethodSynchronizationLog.EventType.DISABLED,
    )

    assert selectors.FAILURE_OUTCOMES == (
        PaymentMethodSynchronizationLog.Outcome.FAILURE,
        PaymentMethodSynchronizationLog.Outcome.PARTIAL,
    )

    assert selectors.ERROR_SEVERITIES == (
        PaymentMethodSynchronizationLog.Severity.ERROR,
        PaymentMethodSynchronizationLog.Severity.CRITICAL,
    )


def test_queryset_returns_all_logs_and_selects_related_by_default(
    mock_queryset,
    queryset,
):
    result = selectors.get_payment_method_synchronization_log_queryset()

    assert result is queryset
    mock_queryset.assert_called_once_with()
    queryset.select_related.assert_called_once_with(
        "synchronization",
        "synchronization__payment_method",
        "synchronization__provider",
        "synchronization__provider_reference",
    )
    queryset.filter.assert_not_called()
    queryset.exclude.assert_not_called()


def test_queryset_can_disable_select_related(mock_queryset, queryset):
    result = selectors.get_payment_method_synchronization_log_queryset(
        select_related=False
    )

    assert result is queryset
    queryset.select_related.assert_not_called()


def test_queryset_applies_relationship_filters(mock_queryset, queryset):
    selectors.get_payment_method_synchronization_log_queryset(
        synchronization_id="sync-id",
        payment_method_id="payment-method-id",
        provider_id="provider-id",
        provider_reference_id="provider-reference-id",
    )

    queryset.filter.assert_any_call(synchronization_id="sync-id")
    queryset.filter.assert_any_call(
        synchronization__payment_method_id="payment-method-id"
    )
    queryset.filter.assert_any_call(
        synchronization__provider_id="provider-id"
    )
    queryset.filter.assert_any_call(
        synchronization__provider_reference_id="provider-reference-id"
    )
    assert queryset.filter.call_count == 4


def test_queryset_applies_event_outcome_severity_and_status_filters(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        event_type="CREATED",
        event_types=("CREATED", "QUEUED"),
        outcome="SUCCESS",
        outcomes=("SUCCESS", "FAILURE"),
        severity="ERROR",
        severities=("ERROR", "CRITICAL"),
        status="SUCCEEDED",
        statuses=("SUCCEEDED", "FAILED"),
        previous_status="PENDING",
        direction="OUTBOUND",
        trigger="MANUAL",
    )

    expected_filters = (
        {"event_type": "CREATED"},
        {"event_type__in": ("CREATED", "QUEUED")},
        {"outcome": "SUCCESS"},
        {"outcome__in": ("SUCCESS", "FAILURE")},
        {"severity": "ERROR"},
        {"severity__in": ("ERROR", "CRITICAL")},
        {"status": "SUCCEEDED"},
        {"status__in": ("SUCCEEDED", "FAILED")},
        {"previous_status": "PENDING"},
        {"direction": "OUTBOUND"},
        {"trigger": "MANUAL"},
    )

    for expected_filter in expected_filters:
        queryset.filter.assert_any_call(**expected_filter)

    assert queryset.filter.call_count == len(expected_filters)


def test_queryset_applies_attempt_number_filters(mock_queryset, queryset):
    selectors.get_payment_method_synchronization_log_queryset(
        attempt_number=2,
        minimum_attempt_number=1,
        maximum_attempt_number=4,
    )

    queryset.filter.assert_any_call(attempt_number=2)
    queryset.filter.assert_any_call(attempt_number__gte=1)
    queryset.filter.assert_any_call(attempt_number__lte=4)
    assert queryset.filter.call_count == 3


def test_queryset_applies_identifier_and_actor_filters(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        event_key="event-key",
        correlation_id="correlation-id",
        idempotency_key="idempotency-key",
        provider_event_reference="provider-event",
        actor_type="WEBHOOK",
        actor_reference="webhook-service",
        source="payment-gateway",
        operation="synchronize",
        error_code="PROVIDER_ERROR",
    )

    expected_filters = (
        {"event_key": "event-key"},
        {"correlation_id": "correlation-id"},
        {"idempotency_key": "idempotency-key"},
        {"provider_event_reference": "provider-event"},
        {"actor_type": "WEBHOOK"},
        {"actor_reference": "webhook-service"},
        {"source": "payment-gateway"},
        {"operation": "synchronize"},
        {"error_code": "PROVIDER_ERROR"},
    )

    for expected_filter in expected_filters:
        queryset.filter.assert_any_call(**expected_filter)

    assert queryset.filter.call_count == len(expected_filters)


def test_queryset_filters_logs_with_errors(mock_queryset, queryset):
    selectors.get_payment_method_synchronization_log_queryset(
        has_error=True
    )

    args, kwargs = queryset.filter.call_args
    assert not kwargs
    assert isinstance(args[0], Q)


def test_queryset_excludes_logs_with_errors_when_false(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        has_error=False
    )

    queryset.filter.assert_called_once_with(
        error_code="",
        error_message="",
    )


def test_queryset_does_not_apply_error_filter_when_none(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        has_error=None
    )

    queryset.filter.assert_not_called()


@pytest.mark.parametrize(
    ("filter_name", "expected_operation"),
    (
        ("has_request_summary", "exclude"),
        ("has_response_summary", "exclude"),
    ),
)
def test_queryset_excludes_empty_summary_filters_when_true(
    mock_queryset,
    queryset,
    filter_name,
    expected_operation,
):
    selectors.get_payment_method_synchronization_log_queryset(
        **{filter_name: True}
    )

    operation = getattr(queryset, expected_operation)
    operation.assert_called_once_with(
        **{
            "request_summary" if filter_name == "has_request_summary"
            else "response_summary": {}
        }
    )
    queryset.filter.assert_not_called()


@pytest.mark.parametrize(
    ("filter_name", "field_name"),
    (
        ("has_request_summary", "request_summary"),
        ("has_response_summary", "response_summary"),
    ),
)
def test_queryset_filters_empty_summaries_when_false(
    mock_queryset,
    queryset,
    filter_name,
    field_name,
):
    selectors.get_payment_method_synchronization_log_queryset(
        **{filter_name: False}
    )

    queryset.filter.assert_called_once_with(**{field_name: {}})
    queryset.exclude.assert_not_called()


@pytest.mark.parametrize(
    "filter_name",
    ("has_request_summary", "has_response_summary"),
)
def test_queryset_does_not_filter_summary_when_none(
    mock_queryset,
    queryset,
    filter_name,
):
    selectors.get_payment_method_synchronization_log_queryset(
        **{filter_name: None}
    )

    queryset.filter.assert_not_called()
    queryset.exclude.assert_not_called()


def test_queryset_filters_terminal_events_when_true(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        is_terminal_event=True
    )

    queryset.filter.assert_called_once_with(
        event_type__in=selectors.TERMINAL_EVENT_TYPES
    )


def test_queryset_excludes_terminal_events_when_false(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        is_terminal_event=False
    )

    queryset.exclude.assert_called_once_with(
        event_type__in=selectors.TERMINAL_EVENT_TYPES
    )


def test_queryset_does_not_filter_terminal_events_when_none(
    mock_queryset,
    queryset,
):
    selectors.get_payment_method_synchronization_log_queryset(
        is_terminal_event=None
    )

    queryset.filter.assert_not_called()
    queryset.exclude.assert_not_called()


def test_queryset_applies_datetime_and_duration_filters(
    mock_queryset,
    queryset,
):
    now = timezone.now()
    earlier = now - timedelta(hours=1)
    later = now + timedelta(hours=1)

    selectors.get_payment_method_synchronization_log_queryset(
        occurred_after=earlier,
        occurred_before=later,
        started_after=earlier,
        started_before=later,
        completed_after=earlier,
        completed_before=later,
        created_after=earlier,
        created_before=later,
        duration_minimum=100,
        duration_maximum=5000,
    )

    expected_filters = (
        {"occurred_at__gte": earlier},
        {"occurred_at__lte": later},
        {"started_at__gte": earlier},
        {"started_at__lte": later},
        {"completed_at__gte": earlier},
        {"completed_at__lte": later},
        {"created_at__gte": earlier},
        {"created_at__lte": later},
        {"duration_ms__gte": 100},
        {"duration_ms__lte": 5000},
    )

    for expected_filter in expected_filters:
        queryset.filter.assert_any_call(**expected_filter)

    assert queryset.filter.call_count == len(expected_filters)


@pytest.mark.parametrize(
    "search_field",
    (
        "event_key",
        "correlation_id",
        "idempotency_key",
        "provider_event_reference",
        "actor_reference",
        "source",
        "operation",
        "message",
        "error_code",
        "error_message",
    ),
)
def test_queryset_search_includes_all_searchable_fields(
    mock_queryset,
    queryset,
    search_field,
):
    selectors.get_payment_method_synchronization_log_queryset(
        search="gateway"
    )

    args, kwargs = queryset.filter.call_args
    assert not kwargs
    search_query = args[0]
    assert isinstance(search_query, Q)
    assert search_query.connector == Q.OR
    assert any(
        child[0] == f"{search_field}__icontains"
        for child in search_query.children
    )


def test_queryset_ignores_empty_search(mock_queryset, queryset):
    selectors.get_payment_method_synchronization_log_queryset(search="")

    queryset.filter.assert_not_called()


def test_get_logs_delegates_all_filters_to_queryset():
    filters = {
        "synchronization_id": "sync-id",
        "payment_method_id": "payment-method-id",
        "provider_id": "provider-id",
        "provider_reference_id": "reference-id",
        "event_type": "CREATED",
        "event_types": ("CREATED", "QUEUED"),
        "outcome": "SUCCESS",
        "outcomes": ("SUCCESS", "FAILURE"),
        "severity": "ERROR",
        "severities": ("ERROR", "CRITICAL"),
        "status": "SUCCEEDED",
        "statuses": ("SUCCEEDED", "FAILED"),
        "previous_status": "PENDING",
        "direction": "OUTBOUND",
        "trigger": "MANUAL",
        "attempt_number": 2,
        "minimum_attempt_number": 1,
        "maximum_attempt_number": 3,
        "event_key": "event-key",
        "correlation_id": "correlation-id",
        "idempotency_key": "idempotency-key",
        "provider_event_reference": "provider-event",
        "actor_type": "WEBHOOK",
        "actor_reference": "webhook-service",
        "source": "gateway",
        "operation": "synchronize",
        "error_code": "PROVIDER_ERROR",
        "has_error": True,
        "has_request_summary": True,
        "has_response_summary": True,
        "is_terminal_event": True,
        "search": "gateway",
        "select_related": False,
    }

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="filtered-queryset",
    ) as get_queryset:
        result = selectors.get_payment_method_synchronization_logs(
            **filters
        )

    assert result == "filtered-queryset"
    get_queryset.assert_called_once_with(**filters)


def test_get_log_by_id_returns_matching_record():
    log = object()
    filtered_queryset = MagicMock()
    filtered_queryset.filter.return_value.first.return_value = log

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ) as get_queryset:
        result = selectors.get_payment_method_synchronization_log_by_id(
            "log-id",
            synchronization_id="sync-id",
            payment_method_id="payment-method-id",
            provider_id="provider-id",
            select_related=False,
        )

    assert result is log
    get_queryset.assert_called_once_with(
        synchronization_id="sync-id",
        payment_method_id="payment-method-id",
        provider_id="provider-id",
        select_related=False,
    )
    filtered_queryset.filter.assert_called_once_with(pk="log-id")


def test_get_log_by_id_returns_none_when_not_found():
    filtered_queryset = MagicMock()
    filtered_queryset.filter.return_value.first.return_value = None

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ):
        result = selectors.get_payment_method_synchronization_log_by_id(
            "missing-id"
        )

    assert result is None


@pytest.mark.parametrize(
    ("function", "expected_filters"),
    (
        (
            selectors.get_payment_method_synchronization_logs_for_synchronization,
            {
                "synchronization_id": "sync-id",
                "event_type": "CREATED",
                "outcome": "SUCCESS",
                "severity": "INFO",
                "status": "PENDING",
                "attempt_number": 1,
                "correlation_id": "correlation-id",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_for_payment_method,
            {
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "event_type": "CREATED",
                "outcome": "SUCCESS",
                "severity": "INFO",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_for_provider,
            {
                "provider_id": "provider-id",
                "payment_method_id": "payment-method-id",
                "event_type": "CREATED",
                "outcome": "SUCCESS",
                "severity": "INFO",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_for_attempt,
            {
                "synchronization_id": "sync-id",
                "attempt_number": 2,
                "event_type": "STARTED",
                "outcome": "PENDING",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_correlation_id,
            {
                "synchronization_id": "sync-id",
                "provider_id": "provider-id",
                "correlation_id": "correlation-id",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_idempotency_key,
            {
                "synchronization_id": "sync-id",
                "provider_id": "provider-id",
                "idempotency_key": "idempotency-key",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_event_key,
            {
                "synchronization_id": "sync-id",
                "provider_id": "provider-id",
                "event_key": "event-key",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_actor,
            {
                "synchronization_id": "sync-id",
                "provider_id": "provider-id",
                "actor_type": "WEBHOOK",
                "actor_reference": "webhook-service",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_event_type,
            {
                "event_type": "FAILED",
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_outcome,
            {
                "outcome": "FAILURE",
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_payment_method_synchronization_logs_by_severity,
            {
                "severity": "CRITICAL",
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
    ),
)
def test_specialized_list_selectors_delegate_expected_filters(
    function,
    expected_filters,
):
    positional_arguments = []

    if function is selectors.get_payment_method_synchronization_logs_for_synchronization:
        positional_arguments = ["sync-id"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "synchronization_id"
        }
    elif function is selectors.get_payment_method_synchronization_logs_for_payment_method:
        positional_arguments = ["payment-method-id"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "payment_method_id"
        }
    elif function is selectors.get_payment_method_synchronization_logs_for_provider:
        positional_arguments = ["provider-id"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "provider_id"
        }
    elif function is selectors.get_payment_method_synchronization_logs_for_attempt:
        positional_arguments = ["sync-id", 2]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key not in {"synchronization_id", "attempt_number"}
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_correlation_id:
        positional_arguments = ["correlation-id"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "correlation_id"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_idempotency_key:
        positional_arguments = ["idempotency-key"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "idempotency_key"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_event_key:
        positional_arguments = ["event-key"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "event_key"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_actor:
        positional_arguments = ["WEBHOOK"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "actor_type"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_event_type:
        positional_arguments = ["FAILED"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "event_type"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_outcome:
        positional_arguments = ["FAILURE"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "outcome"
        }
    elif function is selectors.get_payment_method_synchronization_logs_by_severity:
        positional_arguments = ["CRITICAL"]
        expected_filters = {
            key: value
            for key, value in expected_filters.items()
            if key != "severity"
        }

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="filtered-queryset",
    ) as get_queryset:
        result = function(*positional_arguments, **expected_filters)

    assert result == "filtered-queryset"
    get_queryset.assert_called_once_with(**expected_filters)


@pytest.mark.parametrize(
    ("function", "expected_filters"),
    (
        (
            selectors.get_successful_payment_method_synchronization_logs,
            {
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "outcome": PaymentMethodSynchronizationLog.Outcome.SUCCESS,
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_failed_payment_method_synchronization_logs,
            {
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "outcome": PaymentMethodSynchronizationLog.Outcome.FAILURE,
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_unsuccessful_payment_method_synchronization_logs,
            {
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "outcomes": selectors.FAILURE_OUTCOMES,
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
        (
            selectors.get_critical_payment_method_synchronization_logs,
            {
                "synchronization_id": "sync-id",
                "payment_method_id": "payment-method-id",
                "provider_id": "provider-id",
                "severities": selectors.ERROR_SEVERITIES,
                "occurred_after": "after",
                "occurred_before": "before",
                "select_related": False,
            },
        ),
    ),
)
def test_outcome_and_severity_selectors_delegate_expected_filters(
    function,
    expected_filters,
):
    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="filtered-queryset",
    ) as get_queryset:
        result = function(
            synchronization_id="sync-id",
            payment_method_id="payment-method-id",
            provider_id="provider-id",
            occurred_after="after",
            occurred_before="before",
            select_related=False,
        )

    assert result == "filtered-queryset"
    get_queryset.assert_called_once_with(**expected_filters)


def test_error_selector_returns_error_logs_without_severity_threshold():
    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="error-queryset",
    ) as get_queryset:
        result = selectors.get_error_payment_method_synchronization_logs(
            synchronization_id="sync-id",
            payment_method_id="payment-method-id",
            provider_id="provider-id",
            occurred_after="after",
            occurred_before="before",
            select_related=False,
        )

    assert result == "error-queryset"
    get_queryset.assert_called_once_with(
        synchronization_id="sync-id",
        payment_method_id="payment-method-id",
        provider_id="provider-id",
        has_error=True,
        occurred_after="after",
        occurred_before="before",
        select_related=False,
    )


@pytest.mark.parametrize(
    ("minimum_severity", "expected_severities"),
    (
        ("DEBUG", ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
        ("INFO", ("INFO", "WARNING", "ERROR", "CRITICAL")),
        ("WARNING", ("WARNING", "ERROR", "CRITICAL")),
        ("ERROR", ("ERROR", "CRITICAL")),
        ("CRITICAL", ("CRITICAL",)),
    ),
)
def test_error_selector_applies_minimum_severity(
    minimum_severity,
    expected_severities,
):
    error_queryset = MagicMock()
    error_queryset.filter.return_value = error_queryset

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=error_queryset,
    ):
        result = selectors.get_error_payment_method_synchronization_logs(
            minimum_severity=minimum_severity
        )

    assert result is error_queryset
    error_queryset.filter.assert_called_once_with(
        severity__in=expected_severities
    )


def test_error_selector_returns_empty_queryset_for_invalid_minimum_severity():
    with (
        patch.object(
            selectors,
            "get_payment_method_synchronization_log_queryset",
            return_value=MagicMock(),
        ),
        patch.object(
            selectors.PaymentMethodSynchronizationLog.objects,
            "none",
            return_value="empty-queryset",
        ) as none,
    ):
        result = selectors.get_error_payment_method_synchronization_logs(
            minimum_severity="INVALID"
        )

    assert result == "empty-queryset"
    none.assert_called_once_with()


def test_error_selector_does_not_apply_severity_filter_without_threshold():
    error_queryset = MagicMock()

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=error_queryset,
    ):
        result = selectors.get_error_payment_method_synchronization_logs()

    assert result is error_queryset
    error_queryset.filter.assert_not_called()


def test_terminal_selector_returns_all_terminal_event_types():
    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="terminal-queryset",
    ) as get_queryset:
        result = selectors.get_terminal_payment_method_synchronization_logs(
            synchronization_id="sync-id",
            payment_method_id="payment-method-id",
            provider_id="provider-id",
            occurred_after="after",
            occurred_before="before",
            select_related=False,
        )

    assert result == "terminal-queryset"
    get_queryset.assert_called_once_with(
        synchronization_id="sync-id",
        payment_method_id="payment-method-id",
        provider_id="provider-id",
        event_types=selectors.TERMINAL_EVENT_TYPES,
        occurred_after="after",
        occurred_before="before",
        select_related=False,
    )


@pytest.mark.parametrize("event_type", selectors.TERMINAL_EVENT_TYPES)
def test_terminal_selector_accepts_each_terminal_event_type(event_type):
    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="terminal-queryset",
    ) as get_queryset:
        result = selectors.get_terminal_payment_method_synchronization_logs(
            event_type=event_type
        )

    assert result == "terminal-queryset"
    get_queryset.assert_called_once_with(
        synchronization_id=None,
        payment_method_id=None,
        provider_id=None,
        event_types=(event_type,),
        occurred_after=None,
        occurred_before=None,
        select_related=True,
    )


def test_terminal_selector_returns_empty_queryset_for_non_terminal_event():
    with (
        patch.object(
            selectors.PaymentMethodSynchronizationLog.objects,
            "none",
            return_value="empty-queryset",
        ) as none,
        patch.object(
            selectors,
            "get_payment_method_synchronization_log_queryset",
        ) as get_queryset,
    ):
        result = selectors.get_terminal_payment_method_synchronization_logs(
            event_type=PaymentMethodSynchronizationLog.EventType.CREATED
        )

    assert result == "empty-queryset"
    none.assert_called_once_with()
    get_queryset.assert_not_called()


def test_terminal_selector_returns_empty_queryset_for_unknown_event():
    with patch.object(
        selectors.PaymentMethodSynchronizationLog.objects,
        "none",
        return_value="empty-queryset",
    ):
        result = selectors.get_terminal_payment_method_synchronization_logs(
            event_type="UNKNOWN_EVENT"
        )

    assert result == "empty-queryset"


def test_provider_event_reference_selector_returns_first_match():
    log = object()
    filtered_queryset = MagicMock()
    filtered_queryset.first.return_value = log

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ) as get_queryset:
        result = (
            selectors.get_payment_method_synchronization_log_by_provider_event_reference(
                "provider-event",
                synchronization_id="sync-id",
                provider_id="provider-id",
                select_related=False,
            )
        )

    assert result is log
    get_queryset.assert_called_once_with(
        synchronization_id="sync-id",
        provider_id="provider-id",
        provider_event_reference="provider-event",
        select_related=False,
    )
    filtered_queryset.first.assert_called_once_with()


def test_provider_event_reference_selector_returns_none_when_missing():
    filtered_queryset = MagicMock()
    filtered_queryset.first.return_value = None

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ):
        result = (
            selectors.get_payment_method_synchronization_log_by_provider_event_reference(
                "missing-reference"
            )
        )

    assert result is None


@pytest.mark.parametrize(
    ("function", "positional_arguments", "expected_filters"),
    (
        (
            selectors.get_latest_payment_method_synchronization_log,
            ("sync-id",),
            {
                "synchronization_id": "sync-id",
                "event_type": "CREATED",
                "outcome": "SUCCESS",
                "select_related": False,
            },
        ),
        (
            selectors.get_latest_payment_method_synchronization_log_for_attempt,
            ("sync-id", 2),
            {
                "synchronization_id": "sync-id",
                "attempt_number": 2,
                "select_related": False,
            },
        ),
        (
            selectors.get_latest_payment_method_synchronization_failure,
            ("sync-id",),
            {
                "synchronization_id": "sync-id",
                "outcome": PaymentMethodSynchronizationLog.Outcome.FAILURE,
                "select_related": False,
            },
        ),
        (
            selectors.get_latest_payment_method_synchronization_success,
            ("sync-id",),
            {
                "synchronization_id": "sync-id",
                "outcome": PaymentMethodSynchronizationLog.Outcome.SUCCESS,
                "select_related": False,
            },
        ),
    ),
)
def test_latest_selectors_return_first_matching_record(
    function,
    positional_arguments,
    expected_filters,
):
    log = object()
    filtered_queryset = MagicMock()
    filtered_queryset.first.return_value = log

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ) as get_queryset:
        if function is selectors.get_latest_payment_method_synchronization_log:
            result = function(
                *positional_arguments,
                event_type="CREATED",
                outcome="SUCCESS",
                select_related=False,
            )
        else:
            result = function(
                *positional_arguments,
                select_related=False,
            )

    assert result is log
    get_queryset.assert_called_once_with(**expected_filters)
    filtered_queryset.first.assert_called_once_with()


def test_latest_selector_returns_none_when_no_record_matches():
    filtered_queryset = MagicMock()
    filtered_queryset.first.return_value = None

    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value=filtered_queryset,
    ):
        result = selectors.get_latest_payment_method_synchronization_log(
            "sync-id"
        )

    assert result is None


@pytest.mark.parametrize(
    ("function", "expected_filters"),
    (
        (
            selectors.get_payment_method_synchronization_logs_with_request_summaries,
            {"has_request_summary": True},
        ),
        (
            selectors.get_payment_method_synchronization_logs_with_response_summaries,
            {"has_response_summary": True},
        ),
    ),
)
def test_summary_selectors_apply_summary_filter(
    function,
    expected_filters,
):
    with patch.object(
        selectors,
        "get_payment_method_synchronization_log_queryset",
        return_value="summary-queryset",
    ) as get_queryset:
        result = function(
            synchronization_id="sync-id",
            payment_method_id="payment-method-id",
            provider_id="provider-id",
            occurred_after="after",
            occurred_before="before",
            select_related=False,
        )

    assert result == "summary-queryset"
    get_queryset.assert_called_once_with(
        synchronization_id="sync-id",
        payment_method_id="payment-method-id",
        provider_id="provider-id",
        **expected_filters,
        occurred_after="after",
        occurred_before="before",
        select_related=False,
    )