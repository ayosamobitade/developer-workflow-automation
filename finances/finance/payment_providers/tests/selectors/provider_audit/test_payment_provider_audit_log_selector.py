from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_audit_log_selector import (
    filter_payment_provider_audit_logs,
    get_payment_provider_audit_log_by_id,
    get_payment_provider_audit_log_count,
    get_payment_provider_audit_log_counts,
    get_payment_provider_audit_log_queryset,
    get_payment_provider_audit_logs,
    get_payment_provider_audit_logs_by_action,
    get_payment_provider_audit_logs_by_actor,
    get_payment_provider_audit_logs_by_actor_id,
    get_payment_provider_audit_logs_by_category,
    get_payment_provider_audit_logs_by_correlation_id,
    get_payment_provider_audit_logs_by_event_type,
    get_payment_provider_audit_logs_by_outcome,
    get_payment_provider_audit_logs_by_provider,
    get_payment_provider_audit_logs_by_provider_id,
    get_payment_provider_audit_logs_by_request_id,
    get_payment_provider_audit_logs_by_severity,
    get_payment_provider_audit_logs_by_source,
    get_payment_provider_audit_logs_by_target,
    get_payment_provider_audit_logs_for_export,
    get_payment_provider_critical_audit_logs,
    get_payment_provider_failed_audit_logs,
    get_payment_provider_recent_audit_logs,
    get_payment_provider_security_audit_logs,
)
from core.finance.payment_providers.tests.factories.payment_provider_audit_log_factory import (
    PaymentProviderAuditLogFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def test_base_queryset_returns_lazy_queryset_with_related_objects():
    audit_log = PaymentProviderAuditLogFactory()

    queryset = get_payment_provider_audit_log_queryset()

    assert isinstance(queryset, QuerySet)
    assert audit_log in queryset
    assert queryset.query.select_related is True
    assert queryset.query.order_by == ("-occurred_at", "-created_at")


def test_base_queryset_orders_by_occurred_at_descending():
    now = timezone.now()
    older = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=2)
    )
    newer = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=1)
    )

    results = list(get_payment_provider_audit_log_queryset())

    assert results.index(newer) < results.index(older)


def test_filter_returns_all_records_without_optional_filters():
    first = PaymentProviderAuditLogFactory()
    second = PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs()

    assert isinstance(results, QuerySet)
    assert set(results) == {first, second}


def test_filter_preserves_supplied_queryset():
    first = PaymentProviderAuditLogFactory()
    second = PaymentProviderAuditLogFactory()

    supplied_queryset = PaymentProviderAuditLog.objects.filter(pk=first.pk)
    results = filter_payment_provider_audit_logs(queryset=supplied_queryset)

    assert list(results) == [first]
    assert second not in results


def test_filter_by_provider():
    provider = PaymentProviderFactory()
    other_provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(payment_provider=provider)
    other = PaymentProviderAuditLogFactory(payment_provider=other_provider)

    results = filter_payment_provider_audit_logs(
        payment_provider=provider
    )

    assert list(results) == [matching]
    assert other not in results


def test_filter_by_provider_id():
    provider = PaymentProviderFactory()
    other_provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(payment_provider=provider)
    other = PaymentProviderAuditLogFactory(payment_provider=other_provider)

    results = filter_payment_provider_audit_logs(
        payment_provider_id=provider.pk
    )

    assert list(results) == [matching]
    assert other not in results


def test_filter_by_actor_none():
    first = PaymentProviderAuditLogFactory(without_actor=True)
    second = PaymentProviderAuditLogFactory(without_actor=True)

    results = filter_payment_provider_audit_logs(actor=None)

    assert set(results) == {first, second}


def test_filter_by_actor_id_none():
    first = PaymentProviderAuditLogFactory(without_actor=True)
    second = PaymentProviderAuditLogFactory(without_actor=True)

    results = filter_payment_provider_audit_logs(actor_id=None)

    assert set(results) == {first, second}


def test_filter_by_actor_identifier_is_case_insensitive():
    matching = PaymentProviderAuditLogFactory(
        actor_identifier="OperationsUser"
    )
    PaymentProviderAuditLogFactory(actor_identifier="DifferentUser")

    results = filter_payment_provider_audit_logs(
        actor_identifier="  operationsuser  "
    )

    assert list(results) == [matching]


@pytest.mark.parametrize(
    ("field", "value", "trait"),
    [
        ("action", PaymentProviderAuditLog.Action.CREATED, "created"),
        ("category", PaymentProviderAuditLog.Category.SECURITY, "security"),
        ("severity", PaymentProviderAuditLog.Severity.CRITICAL, "critical"),
        ("outcome", PaymentProviderAuditLog.Outcome.FAILURE, "failed"),
        ("source", PaymentProviderAuditLog.Source.API, "api"),
    ],
)
def test_filter_by_classification_fields(field, value, trait):
    matching = PaymentProviderAuditLogFactory(**{trait: True})
    PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs(
        **{field: f"  {value.lower()}  "}
    )

    assert list(results) == [matching]


def test_filter_by_event_type_is_case_insensitive():
    matching = PaymentProviderAuditLogFactory(
        event_type="provider.configuration.updated"
    )
    PaymentProviderAuditLogFactory(event_type="provider.created")

    results = filter_payment_provider_audit_logs(
        event_type="  PROVIDER.CONFIGURATION.UPDATED  "
    )

    assert list(results) == [matching]


def test_filter_by_target_type_is_case_insensitive():
    matching = PaymentProviderAuditLogFactory(
        target_type="PaymentProviderCredential",
        target_id="credential-123",
    )
    PaymentProviderAuditLogFactory(
        target_type="PaymentProviderConfiguration",
        target_id="configuration-456",
    )

    results = filter_payment_provider_audit_logs(
        target_type="  paymentprovidercredential  "
    )

    assert list(results) == [matching]


def test_filter_by_target_id():
    matching = PaymentProviderAuditLogFactory(
        target_id="credential-123"
    )
    PaymentProviderAuditLogFactory(target_id="credential-456")

    results = filter_payment_provider_audit_logs(
        target_id=" credential-123 "
    )

    assert list(results) == [matching]


def test_filter_by_correlation_id():
    matching = PaymentProviderAuditLogFactory(
        correlation_id="correlation-123"
    )
    PaymentProviderAuditLogFactory(correlation_id="correlation-456")

    results = filter_payment_provider_audit_logs(
        correlation_id=" correlation-123 "
    )

    assert list(results) == [matching]


def test_filter_by_request_id():
    matching = PaymentProviderAuditLogFactory(request_id="request-123")
    PaymentProviderAuditLogFactory(request_id="request-456")

    results = filter_payment_provider_audit_logs(
        request_id=" request-123 "
    )

    assert list(results) == [matching]


def test_filter_by_ip_address():
    matching = PaymentProviderAuditLogFactory(ip_address="192.0.2.10")
    PaymentProviderAuditLogFactory(ip_address="192.0.2.11")

    results = filter_payment_provider_audit_logs(
        ip_address=" 192.0.2.10 "
    )

    assert list(results) == [matching]


def test_filter_by_occurred_at_lower_boundary():
    now = timezone.now()
    boundary = PaymentProviderAuditLogFactory(occurred_at=now)
    before = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(seconds=1)
    )

    results = filter_payment_provider_audit_logs(occurred_after=now)

    assert boundary in results
    assert before not in results


def test_filter_by_occurred_at_upper_boundary():
    now = timezone.now()
    boundary = PaymentProviderAuditLogFactory(occurred_at=now)
    after = PaymentProviderAuditLogFactory(
        occurred_at=now + timedelta(seconds=1)
    )

    results = filter_payment_provider_audit_logs(occurred_before=now)

    assert boundary in results
    assert after not in results


def test_filter_by_occurred_at_range():
    now = timezone.now()
    before = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(days=2)
    )
    start = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(days=1)
    )
    end = PaymentProviderAuditLogFactory(occurred_at=now)
    after = PaymentProviderAuditLogFactory(
        occurred_at=now + timedelta(days=1)
    )

    results = filter_payment_provider_audit_logs(
        occurred_after=now - timedelta(days=1),
        occurred_before=now,
    )

    assert set(results) == {start, end}
    assert before not in results
    assert after not in results


def test_filter_by_created_at_range():
    now = timezone.now()
    matching = PaymentProviderAuditLogFactory()
    outside = PaymentProviderAuditLogFactory()

    PaymentProviderAuditLog.objects.filter(pk=matching.pk).update(
        created_at=now - timedelta(hours=2)
    )
    PaymentProviderAuditLog.objects.filter(pk=outside.pk).update(
        created_at=now - timedelta(days=2)
    )

    results = filter_payment_provider_audit_logs(
        created_after=now - timedelta(hours=3),
        created_before=now - timedelta(hours=1),
    )

    assert list(results) == [matching]


def test_filter_has_actor_true_excludes_null_actors():
    without_actor = PaymentProviderAuditLogFactory(without_actor=True)

    results = filter_payment_provider_audit_logs(has_actor=True)

    assert without_actor not in results


def test_filter_has_actor_false_includes_null_actors():
    without_actor = PaymentProviderAuditLogFactory(without_actor=True)
    another_without_actor = PaymentProviderAuditLogFactory(
        without_actor=True
    )

    results = filter_payment_provider_audit_logs(has_actor=False)

    assert without_actor in results
    assert another_without_actor in results


def test_filter_has_target_true():
    with_target = PaymentProviderAuditLogFactory()
    without_target = PaymentProviderAuditLogFactory(without_target=True)

    results = filter_payment_provider_audit_logs(has_target=True)

    assert with_target in results
    assert without_target not in results


def test_filter_has_target_false():
    with_target = PaymentProviderAuditLogFactory()
    without_target = PaymentProviderAuditLogFactory(without_target=True)

    results = filter_payment_provider_audit_logs(has_target=False)

    assert without_target in results
    assert with_target not in results


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("event_type", "unique-event-search"),
        ("description", "unique-description-search"),
        ("actor_identifier", "unique-actor-search"),
        ("target_type", "unique-target-type-search"),
        ("target_id", "unique-target-id-search"),
        ("target_label", "unique-target-label-search"),
        ("correlation_id", "unique-correlation-search"),
        ("request_id", "unique-request-search"),
    ],
)
def test_search_matches_audit_log_text_fields(field, value):
    matching = PaymentProviderAuditLogFactory(**{field: value})
    PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs(search=value)

    assert list(results) == [matching]


def test_search_matches_provider_name():
    matching = PaymentProviderAuditLogFactory()
    provider = matching.payment_provider
    provider.name = "Unique Provider Search Name"
    provider.save()

    other = PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs(
        search="Unique Provider Search Name"
    )

    assert list(results) == [matching]
    assert other not in results


def test_search_matches_provider_code():
    matching = PaymentProviderAuditLogFactory()
    provider = matching.payment_provider
    provider.code = "UNIQUE_PROVIDER_CODE"
    provider.save()

    other = PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs(
        search="UNIQUE_PROVIDER_CODE"
    )

    assert list(results) == [matching]
    assert other not in results


def test_search_is_case_insensitive():
    matching = PaymentProviderAuditLogFactory(
        description="Credential rotation completed successfully"
    )
    PaymentProviderAuditLogFactory(
        description="Unrelated provider update"
    )

    results = filter_payment_provider_audit_logs(
        search="CREDENTIAL ROTATION"
    )

    assert list(results) == [matching]


def test_empty_search_term_does_not_restrict_queryset():
    first = PaymentProviderAuditLogFactory()
    second = PaymentProviderAuditLogFactory()

    results = filter_payment_provider_audit_logs(search="   ")

    assert set(results) == {first, second}


def test_get_logs_applies_multiple_filters():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        action=PaymentProviderAuditLog.Action.CREATED,
        category=PaymentProviderAuditLog.Category.PROVIDER,
    )
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        action=PaymentProviderAuditLog.Action.UPDATED,
        category=PaymentProviderAuditLog.Category.PROVIDER,
    )
    PaymentProviderAuditLogFactory(
        action=PaymentProviderAuditLog.Action.CREATED,
        category=PaymentProviderAuditLog.Category.PROVIDER,
    )

    results = get_payment_provider_audit_logs(
        payment_provider=provider,
        action=" created ",
        category=" provider ",
    )

    assert list(results) == [matching]


@pytest.mark.parametrize(
    "ordering",
    [
        "occurred_at",
        "-occurred_at",
        "created_at",
        "-created_at",
        "action",
        "-action",
        "category",
        "-category",
        "severity",
        "-severity",
        "outcome",
        "-outcome",
        "source",
        "-source",
        "event_type",
        "-event_type",
    ],
)
def test_get_logs_accepts_supported_ordering(ordering):
    PaymentProviderAuditLogFactory()

    results = get_payment_provider_audit_logs(ordering=ordering)

    assert results.query.order_by == (ordering, "-created_at")


@pytest.mark.parametrize(
    "ordering",
    [
        None,
        "",
        "payment_provider",
        "-payment_provider",
        "id",
        "-id",
        "created_at__date",
        "unknown_field",
        "occurred_at__invalid",
    ],
)
def test_get_logs_uses_default_ordering_for_unsupported_ordering(ordering):
    PaymentProviderAuditLogFactory()

    results = get_payment_provider_audit_logs(ordering=ordering)

    assert results.query.order_by == ("-occurred_at", "-created_at")


def test_get_by_id_returns_matching_record():
    audit_log = PaymentProviderAuditLogFactory()

    result = get_payment_provider_audit_log_by_id(str(audit_log.pk))

    assert result == audit_log


def test_get_by_id_returns_none_for_unknown_uuid():
    result = get_payment_provider_audit_log_by_id(
        "00000000-0000-0000-0000-000000000000"
    )

    assert result is None


def test_get_logs_by_provider():
    provider = PaymentProviderFactory()
    other_provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(payment_provider=provider)
    other = PaymentProviderAuditLogFactory(
        payment_provider=other_provider
    )

    results = get_payment_provider_audit_logs_by_provider(provider)

    assert list(results) == [matching]
    assert other not in results


def test_get_logs_by_provider_id():
    provider = PaymentProviderFactory()
    other_provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(payment_provider=provider)
    other = PaymentProviderAuditLogFactory(
        payment_provider=other_provider
    )

    results = get_payment_provider_audit_logs_by_provider_id(provider.pk)

    assert list(results) == [matching]
    assert other not in results


def test_get_logs_by_actor_none():
    first = PaymentProviderAuditLogFactory(without_actor=True)
    second = PaymentProviderAuditLogFactory(without_actor=True)

    results = get_payment_provider_audit_logs_by_actor(None)

    assert set(results) == {first, second}


def test_get_logs_by_actor_id_none():
    first = PaymentProviderAuditLogFactory(without_actor=True)
    second = PaymentProviderAuditLogFactory(without_actor=True)

    results = get_payment_provider_audit_logs_by_actor_id(None)

    assert set(results) == {first, second}


@pytest.mark.parametrize(
    ("selector", "value", "trait"),
    [
        (
            get_payment_provider_audit_logs_by_action,
            PaymentProviderAuditLog.Action.CREATED,
            "created",
        ),
        (
            get_payment_provider_audit_logs_by_category,
            PaymentProviderAuditLog.Category.SECURITY,
            "security",
        ),
        (
            get_payment_provider_audit_logs_by_severity,
            PaymentProviderAuditLog.Severity.CRITICAL,
            "critical",
        ),
        (
            get_payment_provider_audit_logs_by_outcome,
            PaymentProviderAuditLog.Outcome.FAILURE,
            "failed",
        ),
        (
            get_payment_provider_audit_logs_by_source,
            PaymentProviderAuditLog.Source.API,
            "api",
        ),
    ],
)
def test_classification_selectors(selector, value, trait):
    matching = PaymentProviderAuditLogFactory(**{trait: True})
    PaymentProviderAuditLogFactory()

    results = selector(f" {value.lower()} ")

    assert list(results) == [matching]


@pytest.mark.parametrize(
    ("selector", "field", "value"),
    [
        (
            get_payment_provider_audit_logs_by_action,
            "action",
            PaymentProviderAuditLog.Action.CREATED,
        ),
        (
            get_payment_provider_audit_logs_by_category,
            "category",
            PaymentProviderAuditLog.Category.SECURITY,
        ),
        (
            get_payment_provider_audit_logs_by_severity,
            "severity",
            PaymentProviderAuditLog.Severity.CRITICAL,
        ),
        (
            get_payment_provider_audit_logs_by_outcome,
            "outcome",
            PaymentProviderAuditLog.Outcome.FAILURE,
        ),
        (
            get_payment_provider_audit_logs_by_source,
            "source",
            PaymentProviderAuditLog.Source.API,
        ),
    ],
)
def test_classification_selectors_can_be_scoped_to_provider(
    selector,
    field,
    value,
):
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        **{field: value},
    )
    PaymentProviderAuditLogFactory(**{field: value})

    results = selector(
        value.lower(),
        payment_provider=provider,
    )

    assert list(results) == [matching]


def test_get_logs_by_event_type_is_case_insensitive():
    matching = PaymentProviderAuditLogFactory(
        event_type="provider.configuration.updated"
    )
    PaymentProviderAuditLogFactory(event_type="provider.created")

    results = get_payment_provider_audit_logs_by_event_type(
        " PROVIDER.CONFIGURATION.UPDATED "
    )

    assert list(results) == [matching]


def test_get_logs_by_event_type_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        event_type="provider.created",
    )
    PaymentProviderAuditLogFactory(event_type="provider.created")

    results = get_payment_provider_audit_logs_by_event_type(
        "provider.created",
        payment_provider=provider,
    )

    assert list(results) == [matching]


def test_get_logs_by_target():
    matching = PaymentProviderAuditLogFactory(
        target_type="PaymentProviderCredential",
        target_id="credential-123",
    )
    PaymentProviderAuditLogFactory(
        target_type="PaymentProviderCredential",
        target_id="credential-456",
    )

    results = get_payment_provider_audit_logs_by_target(
        " paymentprovidercredential ",
        " credential-123 ",
    )

    assert list(results) == [matching]


def test_get_logs_by_correlation_id():
    matching = PaymentProviderAuditLogFactory(
        correlation_id="correlation-123"
    )
    PaymentProviderAuditLogFactory(correlation_id="correlation-456")

    results = get_payment_provider_audit_logs_by_correlation_id(
        " correlation-123 "
    )

    assert list(results) == [matching]


def test_get_logs_by_request_id():
    matching = PaymentProviderAuditLogFactory(request_id="request-123")
    PaymentProviderAuditLogFactory(request_id="request-456")

    results = get_payment_provider_audit_logs_by_request_id(
        " request-123 "
    )

    assert list(results) == [matching]


def test_security_selector_includes_security_categories():
    credential = PaymentProviderAuditLogFactory(credential=True)
    compliance = PaymentProviderAuditLogFactory(compliance=True)
    verification = PaymentProviderAuditLogFactory(verification=True)
    security = PaymentProviderAuditLogFactory(security=True)
    ordinary = PaymentProviderAuditLogFactory()

    results = get_payment_provider_security_audit_logs()

    assert credential in results
    assert compliance in results
    assert verification in results
    assert security in results
    assert ordinary not in results


def test_security_selector_includes_high_and_critical_severity():
    high = PaymentProviderAuditLogFactory(high_severity=True)
    critical = PaymentProviderAuditLogFactory(critical=True)
    ordinary = PaymentProviderAuditLogFactory()

    results = get_payment_provider_security_audit_logs()

    assert high in results
    assert critical in results
    assert ordinary not in results


def test_security_selector_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        security=True,
    )
    other = PaymentProviderAuditLogFactory(security=True)

    results = get_payment_provider_security_audit_logs(
        payment_provider=provider
    )

    assert matching in results
    assert other not in results


def test_failed_selector_includes_failure_partial_and_denied_outcomes():
    failure = PaymentProviderAuditLogFactory(failed=True)
    denied = PaymentProviderAuditLogFactory(denied=True)
    partial = PaymentProviderAuditLogFactory(partial=True)
    success = PaymentProviderAuditLogFactory()

    results = get_payment_provider_failed_audit_logs()

    assert failure in results
    assert denied in results
    assert partial in results
    assert success not in results


def test_failed_selector_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        failed=True,
    )
    other = PaymentProviderAuditLogFactory(failed=True)

    results = get_payment_provider_failed_audit_logs(
        payment_provider=provider
    )

    assert matching in results
    assert other not in results


def test_critical_selector_returns_only_critical_events():
    critical = PaymentProviderAuditLogFactory(critical=True)
    ordinary = PaymentProviderAuditLogFactory()

    results = get_payment_provider_critical_audit_logs()

    assert list(results) == [critical]
    assert ordinary not in results


def test_critical_selector_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        critical=True,
    )
    other = PaymentProviderAuditLogFactory(critical=True)

    results = get_payment_provider_critical_audit_logs(
        payment_provider=provider
    )

    assert list(results) == [matching]
    assert other not in results


def test_recent_selector_returns_most_recent_records():
    now = timezone.now()
    oldest = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=3)
    )
    middle = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=2)
    )
    newest = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=1)
    )

    results = list(get_payment_provider_recent_audit_logs(limit=2))

    assert results == [newest, middle]
    assert oldest not in results


def test_recent_selector_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider
    )
    other = PaymentProviderAuditLogFactory()

    results = get_payment_provider_recent_audit_logs(
        payment_provider=provider
    )

    assert matching in results
    assert other not in results


@pytest.mark.parametrize("limit", [0, -1, -100])
def test_recent_selector_returns_empty_queryset_for_non_positive_limit(
    limit,
):
    PaymentProviderAuditLogFactory()

    results = get_payment_provider_recent_audit_logs(limit=limit)

    assert isinstance(results, QuerySet)
    assert not results.exists()


def test_recent_selector_respects_requested_limit():
    now = timezone.now()
    records = [
        PaymentProviderAuditLogFactory(
            occurred_at=now + timedelta(minutes=index)
        )
        for index in range(5)
    ]

    expected = sorted(
        records,
        key=lambda record: (record.occurred_at, record.created_at),
        reverse=True,
    )[:3]

    results = list(get_payment_provider_recent_audit_logs(limit=3))

    assert results == expected


def test_audit_log_counts_return_total_and_grouped_counts():
    PaymentProviderAuditLogFactory(created=True)
    PaymentProviderAuditLogFactory(created=True)
    PaymentProviderAuditLogFactory(security=True, critical=True)
    PaymentProviderAuditLogFactory(failed=True)

    counts = get_payment_provider_audit_log_counts()

    assert counts["total"] == 4
    assert counts["by_action"] == [
        {"action": PaymentProviderAuditLog.Action.CREATED, "count": 2},
        {"action": PaymentProviderAuditLog.Action.UPDATED, "count": 2},
    ]
    assert {
        item["category"]: item["count"]
        for item in counts["by_category"]
    } == {
        PaymentProviderAuditLog.Category.PROVIDER: 2,
        PaymentProviderAuditLog.Category.CONFIGURATION: 1,
        PaymentProviderAuditLog.Category.SECURITY: 1,
    }
    assert {
        item["severity"]: item["count"]
        for item in counts["by_severity"]
    } == {
        PaymentProviderAuditLog.Severity.INFO: 2,
        PaymentProviderAuditLog.Severity.HIGH: 1,
        PaymentProviderAuditLog.Severity.CRITICAL: 1,
    }
    assert {
        item["outcome"]: item["count"]
        for item in counts["by_outcome"]
    } == {
        PaymentProviderAuditLog.Outcome.SUCCESS: 3,
        PaymentProviderAuditLog.Outcome.FAILURE: 1,
    }
    assert {
        item["source"]: item["count"]
        for item in counts["by_source"]
    } == {
        PaymentProviderAuditLog.Source.SYSTEM: 4,
    }


def test_audit_log_counts_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        created=True,
    )
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        failed=True,
    )
    PaymentProviderAuditLogFactory(created=True)

    counts = get_payment_provider_audit_log_counts(
        payment_provider=provider
    )

    assert counts["total"] == 2
    assert sum(item["count"] for item in counts["by_action"]) == 2
    assert sum(item["count"] for item in counts["by_category"]) == 2
    assert sum(item["count"] for item in counts["by_severity"]) == 2
    assert sum(item["count"] for item in counts["by_outcome"]) == 2
    assert sum(item["count"] for item in counts["by_source"]) == 2


def test_audit_log_count_returns_total_matching_filters():
    provider = PaymentProviderFactory()
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        category=PaymentProviderAuditLog.Category.SECURITY,
    )
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        category=PaymentProviderAuditLog.Category.SECURITY,
    )
    PaymentProviderAuditLogFactory(
        category=PaymentProviderAuditLog.Category.SECURITY
    )

    count = get_payment_provider_audit_log_count(
        payment_provider=provider,
        category="security",
    )

    assert count == 2


def test_export_selector_returns_lazy_queryset():
    audit_log = PaymentProviderAuditLogFactory()

    queryset = get_payment_provider_audit_logs_for_export()

    assert isinstance(queryset, QuerySet)
    assert audit_log in queryset


def test_export_selector_applies_provider_and_date_filters():
    provider = PaymentProviderFactory()
    now = timezone.now()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider,
        occurred_at=now,
    )
    PaymentProviderAuditLogFactory(
        payment_provider=provider,
        occurred_at=now - timedelta(days=2),
    )
    PaymentProviderAuditLogFactory(occurred_at=now)

    results = get_payment_provider_audit_logs_for_export(
        payment_provider=provider,
        occurred_after=now - timedelta(minutes=1),
        occurred_before=now + timedelta(minutes=1),
    )

    assert list(results) == [matching]


def test_export_selector_applies_category_severity_and_outcome_filters():
    matching = PaymentProviderAuditLogFactory(
        category=PaymentProviderAuditLog.Category.SECURITY,
        severity=PaymentProviderAuditLog.Severity.CRITICAL,
        outcome=PaymentProviderAuditLog.Outcome.FAILURE,
    )
    PaymentProviderAuditLogFactory(
        category=PaymentProviderAuditLog.Category.PROVIDER,
        severity=PaymentProviderAuditLog.Severity.CRITICAL,
        outcome=PaymentProviderAuditLog.Outcome.FAILURE,
    )
    PaymentProviderAuditLogFactory(
        category=PaymentProviderAuditLog.Category.SECURITY,
        severity=PaymentProviderAuditLog.Severity.INFO,
        outcome=PaymentProviderAuditLog.Outcome.FAILURE,
    )
    PaymentProviderAuditLogFactory(
        category=PaymentProviderAuditLog.Category.SECURITY,
        severity=PaymentProviderAuditLog.Severity.CRITICAL,
        outcome=PaymentProviderAuditLog.Outcome.SUCCESS,
    )

    results = get_payment_provider_audit_logs_for_export(
        category=" security ",
        severity=" critical ",
        outcome=" failure ",
    )

    assert list(results) == [matching]


def test_export_selector_orders_by_occurred_at_and_created_at():
    now = timezone.now()
    older = PaymentProviderAuditLogFactory(
        occurred_at=now - timedelta(hours=1)
    )
    newer = PaymentProviderAuditLogFactory(occurred_at=now)

    results = list(get_payment_provider_audit_logs_for_export())

    assert results.index(newer) < results.index(older)
    assert results[0] == newer


def test_export_selector_can_be_scoped_to_provider():
    provider = PaymentProviderFactory()
    matching = PaymentProviderAuditLogFactory(
        payment_provider=provider
    )
    other = PaymentProviderAuditLogFactory()

    results = get_payment_provider_audit_logs_for_export(
        payment_provider=provider
    )

    assert matching in results
    assert other not in results


def test_export_selector_without_filters_includes_all_records():
    first = PaymentProviderAuditLogFactory()
    second = PaymentProviderAuditLogFactory()

    results = get_payment_provider_audit_logs_for_export()

    assert set(results) == {first, second}


def test_filter_results_are_distinct():
    audit_log = PaymentProviderAuditLogFactory()

    supplied_queryset = PaymentProviderAuditLog.objects.filter(
        pk=audit_log.pk
    )
    results = filter_payment_provider_audit_logs(
        queryset=supplied_queryset,
        search=audit_log.event_type,
    )

    assert results.count() == 1
    assert list(results) == [audit_log]