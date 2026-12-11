from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.subscriptions.models.analytics_and_audit.subscription_access_log import (
SubscriptionAccessLog,
)
from core.finance.subscriptions.selectors.analytics_and_audit.subscription_access_log_selector import (
SubscriptionAccessLogSelector,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def access_logs():
"""Create representative subscription access audit records."""
now = timezone.now()

granted = SubscriptionAccessLog.objects.create(
    result=SubscriptionAccessLog.AccessResult.GRANTED,
    action=SubscriptionAccessLog.AccessAction.VIEW,
    source=SubscriptionAccessLog.AccessSource.WEB,
    resource_type="course",
    resource_identifier="course-001",
    feature_code="course_access",
    entitlement_code="premium_courses",
    access_policy_code="premium_access",
    request_id="request-granted-001",
    correlation_id="correlation-001",
    session_identifier="session-001",
    ip_address="192.168.1.10",
    domain="example.com",
    context_identifier="school-001",
    organization_identifier="organization-001",
    country_code="ng",
    evaluation_duration_ms=120,
    occurred_at=now - timedelta(minutes=30),
    evaluation_details={"entitlement_valid": True},
    metadata={"environment": "production"},
)

denied = SubscriptionAccessLog.objects.create(
    result=SubscriptionAccessLog.AccessResult.DENIED,
    action=SubscriptionAccessLog.AccessAction.DOWNLOAD,
    source=SubscriptionAccessLog.AccessSource.API,
    resource_type="document",
    resource_identifier="document-001",
    feature_code="document_download",
    entitlement_code="document_access",
    access_policy_code="download_policy",
    denial_reason="INSUFFICIENT_PERMISSION",
    reason="The user does not have permission to download this document.",
    request_id="request-denied-001",
    correlation_id="correlation-002",
    session_identifier="session-002",
    ip_address="192.168.1.20",
    domain="api.example.com",
    context_identifier="school-002",
    organization_identifier="organization-002",
    country_code="US",
    evaluation_duration_ms=1500,
    occurred_at=now - timedelta(minutes=10),
    evaluation_details={"entitlement_valid": False},
    metadata={"environment": "staging"},
)

error = SubscriptionAccessLog.objects.create(
    result=SubscriptionAccessLog.AccessResult.ERROR,
    action=SubscriptionAccessLog.AccessAction.API_REQUEST,
    source=SubscriptionAccessLog.AccessSource.INTEGRATION,
    resource_type="api_endpoint",
    resource_identifier="endpoint-001",
    feature_code="api_access",
    entitlement_code="api_entitlement",
    access_policy_code="api_policy",
    denial_reason="EVALUATION_ERROR",
    request_id="request-error-001",
    correlation_id="correlation-003",
    session_identifier="session-003",
    ip_address="10.0.0.1",
    domain="integration.example.com",
    context_identifier="school-001",
    organization_identifier="organization-001",
    country_code="NG",
    evaluation_duration_ms=2500,
    occurred_at=now,
)

restricted = SubscriptionAccessLog.objects.create(
    result=SubscriptionAccessLog.AccessResult.RESTRICTED,
    action=SubscriptionAccessLog.AccessAction.FEATURE_USE,
    source=SubscriptionAccessLog.AccessSource.MOBILE,
    resource_type="feature",
    resource_identifier="feature-001",
    feature_code="advanced_analytics",
    entitlement_code="analytics_entitlement",
    access_policy_code="analytics_policy",
    request_id="request-restricted-001",
    correlation_id="correlation-001",
    session_identifier="session-001",
    domain="mobile.example.com",
    context_identifier="school-003",
    organization_identifier="organization-003",
    country_code="GB",
    evaluation_duration_ms=800,
    occurred_at=now - timedelta(hours=1),
)

return {
    "granted": granted,
    "denied": denied,
    "error": error,
    "restricted": restricted,
}

class TestSubscriptionAccessLogSelector:
"""Tests for SubscriptionAccessLogSelector."""

def test_get_queryset_returns_queryset(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_queryset()

    assert queryset.model is SubscriptionAccessLog
    assert queryset.count() == 4

def test_get_queryset_selects_related_objects(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_queryset()

    assert "subscription" in queryset.query.select_related
    assert "user" in queryset.query.select_related

def test_get_queryset_preserves_default_ordering(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_queryset()

    assert queryset.ordered
    assert list(queryset.query.order_by) == []

    results = list(queryset)

    assert results == sorted(
        results,
        key=lambda log: (log.occurred_at, log.created_at),
        reverse=True,
    )

def test_get_by_id_returns_matching_record(self, access_logs):
    expected = access_logs["granted"]

    result = SubscriptionAccessLogSelector.get_by_id(expected.id)

    assert result == expected

def test_get_by_id_accepts_string_uuid(self, access_logs):
    expected = access_logs["granted"]

    result = SubscriptionAccessLogSelector.get_by_id(str(expected.id))

    assert result == expected

def test_get_by_id_returns_none_for_missing_record(self):
    result = SubscriptionAccessLogSelector.get_by_id(uuid.uuid4())

    assert result is None

def test_get_by_request_id(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_request_id(
        "request-granted-001"
    )

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_request_id_returns_empty_queryset_for_unknown_id(self):
    queryset = SubscriptionAccessLogSelector.get_by_request_id(
        "unknown-request"
    )

    assert not queryset.exists()

def test_get_by_correlation_id(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_correlation_id(
        "correlation-001"
    )

    assert set(queryset) == {
        access_logs["granted"],
        access_logs["restricted"],
    }

def test_get_by_session_identifier(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_session_identifier(
        "session-002"
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_subscription(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_subscription(None)

    assert queryset.count() == 4

def test_get_by_user(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_user(None)

    assert queryset.count() == 4

def test_get_by_result(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_result(
        SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert list(queryset) == [access_logs["granted"]]

def test_get_granted_access(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_granted_access()

    assert list(queryset) == [access_logs["granted"]]

def test_get_denied_access(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_denied_access()

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_action(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_action(
        SubscriptionAccessLog.AccessAction.DOWNLOAD
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_source(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_source(
        SubscriptionAccessLog.AccessSource.INTEGRATION
    )

    assert list(queryset) == [access_logs["error"]]

def test_get_by_feature_code(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_feature_code(
        "course_access"
    )

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_entitlement_code(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_entitlement_code(
        "document_access"
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_access_policy_code(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_access_policy_code(
        "analytics_policy"
    )

    assert list(queryset) == [access_logs["restricted"]]

def test_get_by_resource_without_identifier(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_resource("course")

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_resource_with_identifier(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_resource(
        "document",
        "document-001",
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_resource_returns_empty_for_unknown_resource(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_by_resource(
        "unknown_resource"
    )

    assert not queryset.exists()

def test_get_by_domain(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_domain(
        "api.example.com"
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_context(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_context(
        "school-001"
    )

    assert set(queryset) == {
        access_logs["granted"],
        access_logs["error"],
    }

def test_get_by_organization(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_organization(
        "organization-002"
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_by_ip_address(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_ip_address(
        "192.168.1.10"
    )

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_country_code_normalizes_lowercase(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_country_code("ng")

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_country_code_accepts_uppercase(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_country_code("NG")

    assert list(queryset) == [access_logs["granted"]]

def test_get_by_denial_reason(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_by_denial_reason(
        "INSUFFICIENT_PERMISSION"
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_failed_access_excludes_granted_records(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_failed_access()

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
        access_logs["restricted"],
    }

    assert access_logs["granted"] not in queryset

def test_get_security_relevant_access(self, access_logs):
    queryset = (
        SubscriptionAccessLogSelector.get_security_relevant_access()
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
    }

def test_get_by_date_range_includes_boundary_timestamps(
    self,
    access_logs,
):
    start = access_logs["denied"].occurred_at
    end = access_logs["error"].occurred_at

    queryset = SubscriptionAccessLogSelector.get_by_date_range(
        start,
        end,
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
    }

def test_get_by_date_range_returns_empty_for_unmatched_range(
    self,
    access_logs,
):
    now = timezone.now()

    queryset = SubscriptionAccessLogSelector.get_by_date_range(
        now + timedelta(days=1),
        now + timedelta(days=2),
    )

    assert not queryset.exists()

def test_get_since_includes_boundary_timestamp(self, access_logs):
    timestamp = access_logs["denied"].occurred_at

    queryset = SubscriptionAccessLogSelector.get_since(timestamp)

    assert access_logs["denied"] in queryset
    assert access_logs["error"] in queryset

def test_get_before_excludes_boundary_timestamp(self, access_logs):
    timestamp = access_logs["denied"].occurred_at

    queryset = SubscriptionAccessLogSelector.get_before(timestamp)

    assert set(queryset) == {
        access_logs["restricted"],
        access_logs["granted"],
    }

def test_get_slow_evaluations_uses_default_threshold(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_slow_evaluations()

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
    }

def test_get_slow_evaluations_accepts_custom_threshold(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_slow_evaluations(
        minimum_duration_ms=800
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
        access_logs["restricted"],
    }

def test_get_slow_evaluations_accepts_zero_threshold(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_slow_evaluations(
        minimum_duration_ms=0
    )

    assert queryset.count() == 4

def test_get_slow_evaluations_rejects_negative_threshold(self):
    with pytest.raises(
        ValueError,
        match="minimum_duration_ms must be greater than or equal to zero",
    ):
        SubscriptionAccessLogSelector.get_slow_evaluations(-1)

def test_filter_access_logs_without_filters_returns_all(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs()

    assert queryset.count() == 4

def test_filter_access_logs_applies_single_filter(self, access_logs):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        result=SubscriptionAccessLog.AccessResult.DENIED
    )

    assert list(queryset) == [access_logs["denied"]]

def test_filter_access_logs_applies_multiple_filters(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        result=SubscriptionAccessLog.AccessResult.GRANTED,
        action=SubscriptionAccessLog.AccessAction.VIEW,
        source=SubscriptionAccessLog.AccessSource.WEB,
        feature_code="course_access",
        resource_type="course",
    )

    assert list(queryset) == [access_logs["granted"]]

def test_filter_access_logs_supports_request_metadata(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        request_id="request-denied-001",
        correlation_id="correlation-002",
        session_identifier="session-002",
        domain="api.example.com",
        context_identifier="school-002",
        organization_identifier="organization-002",
        ip_address="192.168.1.20",
        country_code="us",
    )

    assert list(queryset) == [access_logs["denied"]]

def test_filter_access_logs_normalizes_country_code(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        country_code="ng"
    )

    assert list(queryset) == [access_logs["granted"]]

def test_filter_access_logs_supports_occurred_after(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        occurred_after=access_logs["denied"].occurred_at,
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
    }

def test_filter_access_logs_supports_occurred_before(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        occurred_before=access_logs["denied"].occurred_at,
    )

    assert set(queryset) == {
        access_logs["restricted"],
        access_logs["granted"],
        access_logs["denied"],
    }

def test_filter_access_logs_supports_duration_range(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        minimum_duration_ms=800,
        maximum_duration_ms=1500,
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["restricted"],
    }

def test_filter_access_logs_supports_minimum_duration_only(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        minimum_duration_ms=2000,
    )

    assert list(queryset) == [access_logs["error"]]

def test_filter_access_logs_supports_maximum_duration_only(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        maximum_duration_ms=120,
    )

    assert list(queryset) == [access_logs["granted"]]

def test_filter_access_logs_ignores_none_values(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        result=SubscriptionAccessLog.AccessResult.GRANTED,
        feature_code=None,
        request_id=None,
        country_code=None,
    )

    assert list(queryset) == [access_logs["granted"]]

def test_filter_access_logs_rejects_negative_minimum_duration(self):
    with pytest.raises(
        ValueError,
        match="minimum_duration_ms must be greater than or equal to zero",
    ):
        SubscriptionAccessLogSelector.filter_access_logs(
            minimum_duration_ms=-1
        )

def test_filter_access_logs_rejects_negative_maximum_duration(self):
    with pytest.raises(
        ValueError,
        match="maximum_duration_ms must be greater than or equal to zero",
    ):
        SubscriptionAccessLogSelector.filter_access_logs(
            maximum_duration_ms=-1
        )

def test_filter_access_logs_rejects_minimum_greater_than_maximum(self):
    with pytest.raises(
        ValueError,
        match="minimum_duration_ms cannot exceed maximum_duration_ms",
    ):
        SubscriptionAccessLogSelector.filter_access_logs(
            minimum_duration_ms=2000,
            maximum_duration_ms=1000,
        )

def test_filter_access_logs_rejects_invalid_date_range(self):
    now = timezone.now()

    with pytest.raises(
        ValueError,
        match="occurred_after cannot be later than occurred_before",
    ):
        SubscriptionAccessLogSelector.filter_access_logs(
            occurred_after=now,
            occurred_before=now - timedelta(days=1),
        )

def test_get_latest_returns_most_recent_records(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest()

    results = list(queryset)

    assert len(results) == 4
    assert results[0] == access_logs["error"]
    assert results[1] == access_logs["denied"]

def test_get_latest_respects_limit(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest(limit=2)

    results = list(queryset)

    assert len(results) == 2
    assert results[0] == access_logs["error"]
    assert results[1] == access_logs["denied"]

def test_get_latest_accepts_limit_one(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest(limit=1)

    assert list(queryset) == [access_logs["error"]]

@pytest.mark.parametrize("limit", [0, -1, -100])
def test_get_latest_rejects_nonpositive_limit(self, limit):
    with pytest.raises(
        ValueError,
        match="limit must be greater than zero",
    ):
        SubscriptionAccessLogSelector.get_latest(limit=limit)

def test_get_latest_for_subscription(self, access_logs):
    queryset = (
        SubscriptionAccessLogSelector.get_latest_for_subscription(
            None,
            limit=2,
        )
    )

    results = list(queryset)

    assert len(results) == 2
    assert results[0] == access_logs["error"]
    assert results[1] == access_logs["denied"]

def test_get_latest_for_user(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest_for_user(
        None,
        limit=2,
    )

    results = list(queryset)

    assert len(results) == 2
    assert results[0] == access_logs["error"]
    assert results[1] == access_logs["denied"]

def test_get_latest_denied_access(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest_denied_access()

    assert list(queryset) == [access_logs["denied"]]

def test_get_latest_security_events(self, access_logs):
    queryset = (
        SubscriptionAccessLogSelector.get_latest_security_events()
    )

    assert list(queryset) == [
        access_logs["error"],
        access_logs["denied"],
    ]

@pytest.mark.parametrize(
    "method",
    [
        "get_latest_for_subscription",
        "get_latest_for_user",
        "get_latest_denied_access",
        "get_latest_security_events",
    ],
)
def test_latest_specialized_methods_reject_nonpositive_limits(
    self,
    method,
):
    selector_method = getattr(
        SubscriptionAccessLogSelector,
        method,
    )

    if method in {
        "get_latest_for_subscription",
        "get_latest_for_user",
    }:
        with pytest.raises(
            ValueError,
            match="limit must be greater than zero",
        ):
            selector_method(None, limit=0)
    else:
        with pytest.raises(
            ValueError,
            match="limit must be greater than zero",
        ):
            selector_method(limit=0)

def test_get_queryset_for_export_returns_all_matching_records(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_queryset_for_export()

    assert queryset.count() == 4

    results = list(queryset)

    assert results == sorted(
        results,
        key=lambda log: (log.occurred_at, log.created_at),
        reverse=True,
    )

def test_get_queryset_for_export_filters_by_result(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_queryset_for_export(
        result=SubscriptionAccessLog.AccessResult.DENIED,
    )

    assert list(queryset) == [access_logs["denied"]]

def test_get_queryset_for_export_filters_by_date_range(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_queryset_for_export(
        occurred_after=access_logs["denied"].occurred_at,
        occurred_before=access_logs["error"].occurred_at,
    )

    assert set(queryset) == {
        access_logs["denied"],
        access_logs["error"],
    }

def test_get_queryset_for_export_uses_explicit_ordering(
    self,
    access_logs,
):
    queryset = SubscriptionAccessLogSelector.get_queryset_for_export()

    assert list(queryset.query.order_by) == [
        "-occurred_at",
        "-created_at",
    ]

def test_exists_for_request_returns_true(self, access_logs):
    assert SubscriptionAccessLogSelector.exists_for_request(
        "request-granted-001"
    ) is True

def test_exists_for_request_returns_false(self):
    assert SubscriptionAccessLogSelector.exists_for_request(
        "nonexistent-request"
    ) is False

def test_exists_for_correlation_returns_true(self, access_logs):
    assert SubscriptionAccessLogSelector.exists_for_correlation(
        "correlation-001"
    ) is True

def test_exists_for_correlation_returns_false(self):
    assert SubscriptionAccessLogSelector.exists_for_correlation(
        "nonexistent-correlation"
    ) is False

def test_count_for_subscription(self, access_logs):
    assert SubscriptionAccessLogSelector.count_for_subscription(
        None
    ) == 4

def test_count_for_user(self, access_logs):
    assert SubscriptionAccessLogSelector.count_for_user(None) == 4

def test_count_by_result(self, access_logs):
    assert SubscriptionAccessLogSelector.count_by_result(
        SubscriptionAccessLog.AccessResult.GRANTED
    ) == 1

def test_count_by_result_returns_zero_for_unknown_result(
    self,
    access_logs,
):
    assert SubscriptionAccessLogSelector.count_by_result(
        "UNKNOWN_RESULT"
    ) == 0

def test_selector_methods_do_not_modify_access_logs(self, access_logs):
    original_count = SubscriptionAccessLog.objects.count()

    SubscriptionAccessLogSelector.get_latest()
    SubscriptionAccessLogSelector.get_failed_access()
    SubscriptionAccessLogSelector.get_security_relevant_access()
    SubscriptionAccessLogSelector.filter_access_logs(
        feature_code="course_access"
    )

    assert SubscriptionAccessLog.objects.count() == original_count

def test_returned_querysets_remain_lazy(self, access_logs):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        result=SubscriptionAccessLog.AccessResult.GRANTED
    )

    assert queryset._result_cache is None

def test_filter_access_logs_returns_queryset(self, access_logs):
    queryset = SubscriptionAccessLogSelector.filter_access_logs(
        feature_code="course_access"
    )

    assert isinstance(queryset, type(SubscriptionAccessLog.objects.all()))

def test_get_latest_returns_queryset(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_latest(limit=2)

    assert isinstance(queryset, type(SubscriptionAccessLog.objects.all()))

def test_selector_supports_further_queryset_filtering(self, access_logs):
    queryset = SubscriptionAccessLogSelector.get_queryset().filter(
        country_code="NG"
    )

    assert set(queryset) == {
        access_logs["granted"],
        access_logs["error"],
    }