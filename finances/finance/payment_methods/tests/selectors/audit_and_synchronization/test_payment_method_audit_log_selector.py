import uuid
from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_audit_log_selector import (
    PaymentMethodAuditLogSelector,
)
from core.finance.payment_methods.tests.factories.payment_method_audit_log_factory import (
    PaymentMethodAuditLogFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def audit_log():
    return PaymentMethodAuditLogFactory()


@pytest.fixture
def audit_logs():
    return [
        PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.CREATED,
            actor_type=PaymentMethodAuditLog.ActorType.USER,
            actor_id="user-001",
            actor_name="Alice Example",
            actor_email="alice@example.com",
            severity=PaymentMethodAuditLog.Severity.INFO,
            description="Payment method created",
            correlation_id="correlation-created",
            request_id="request-created",
            source="payment_methods",
            changes={"status": {"before": "PENDING", "after": "ACTIVE"}},
            metadata={"origin": "dashboard", "attempt": 1},
            ip_address="192.0.2.10",
        ),
        PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.VERIFICATION_FAILED,
            actor_type=PaymentMethodAuditLog.ActorType.PROVIDER,
            actor_id="provider-001",
            actor_name="Example Provider",
            actor_email="provider@example.com",
            severity=PaymentMethodAuditLog.Severity.ERROR,
            description="Provider verification failed",
            correlation_id="correlation-failed",
            request_id="request-failed",
            source="provider_gateway",
            changes={},
            metadata={"origin": "provider"},
            ip_address="192.0.2.20",
        ),
        PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.PROVIDER_SYNCHRONIZED,
            actor_type=PaymentMethodAuditLog.ActorType.SYSTEM,
            actor_id="system-001",
            actor_name="Background Worker",
            severity=PaymentMethodAuditLog.Severity.INFO,
            description="Provider synchronization completed",
            correlation_id="correlation-sync",
            request_id="request-sync",
            source="provider_gateway",
            changes={},
            metadata={},
            ip_address="192.0.2.30",
        ),
        PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.UPDATED,
            actor_type=PaymentMethodAuditLog.ActorType.ADMIN,
            actor_id="admin-001",
            actor_name="Admin User",
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
            description="Payment method security settings updated",
            correlation_id="correlation-critical",
            request_id="request-critical",
            source="admin_panel",
            changes={"enabled": {"before": True, "after": False}},
            metadata={"reviewed": True},
            ip_address="192.0.2.40",
        ),
        PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.VERIFIED,
            actor_type=PaymentMethodAuditLog.ActorType.API,
            actor_id="api-001",
            actor_name="API Client",
            severity=PaymentMethodAuditLog.Severity.WARNING,
            description="Verification completed with a warning",
            correlation_id="correlation-warning",
            request_id="request-warning",
            source="public_api",
            changes={},
            metadata={"warning_code": "LOW_CONFIDENCE"},
            ip_address="192.0.2.50",
        ),
    ]


def ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestPaymentMethodAuditLogSelectorBase:
    def test_model_attribute(self):
        assert PaymentMethodAuditLogSelector.model is PaymentMethodAuditLog

    def test_get_queryset_returns_queryset(self, audit_log):
        queryset = PaymentMethodAuditLogSelector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert audit_log in queryset

    def test_get_queryset_uses_select_related(self):
        queryset = PaymentMethodAuditLogSelector.get_queryset()

        assert "payment_method" in queryset.query.select_related

    def test_get_all_returns_all_records(self, audit_logs):
        assert ids(PaymentMethodAuditLogSelector.get_all()) == {
            item.pk for item in audit_logs
        }

    def test_default_ordering_is_newest_first(self, audit_logs):
        records = list(PaymentMethodAuditLogSelector.get_all())

        assert records == sorted(
            records,
            key=lambda item: (item.occurred_at, str(item.pk)),
            reverse=True,
        )

    def test_get_by_id_returns_matching_record(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_by_id(audit_log.pk)

        assert result.pk == audit_log.pk

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert PaymentMethodAuditLogSelector.get_by_id(uuid.uuid4()) is None

    @pytest.mark.parametrize("value", [None, "", 0, False])
    def test_get_by_id_returns_none_for_empty_identifier(self, value):
        assert PaymentMethodAuditLogSelector.get_by_id(value) is None


class TestPaymentMethodAuditLogSelectorPaymentMethod:
    def test_get_by_payment_method_id(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_by_payment_method_id(
            audit_log.payment_method_id
        )

        assert audit_log in result

    def test_get_by_payment_method_accepts_model_instance(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_by_payment_method(
            audit_log.payment_method
        )

        assert audit_log in result

    def test_get_by_payment_method_accepts_identifier(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_by_payment_method(
            audit_log.payment_method_id
        )

        assert audit_log in result

    def test_get_by_payment_method_id_returns_empty_for_missing_id(self):
        assert not PaymentMethodAuditLogSelector.get_by_payment_method_id(
            None
        ).exists()

    def test_get_by_payment_method_snapshot(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_by_payment_method_snapshot(
            audit_log.payment_method_id_snapshot
        )

        assert audit_log in result

    def test_get_by_payment_method_snapshot_normalizes_whitespace(
        self,
        audit_log,
    ):
        result = PaymentMethodAuditLogSelector.get_by_payment_method_snapshot(
            f"  {audit_log.payment_method_id_snapshot}  "
        )

        assert audit_log in result

    def test_get_by_payment_method_snapshot_returns_empty_for_blank_value(
        self,
    ):
        assert not PaymentMethodAuditLogSelector.get_by_payment_method_snapshot(
            " "
        ).exists()

    def test_filter_by_payment_method_ids(self, audit_logs):
        payment_method_ids = {
            item.payment_method_id for item in audit_logs
        }

        result = PaymentMethodAuditLogSelector.filter_by_payment_method_ids(
            payment_method_ids
        )

        assert ids(result) == {
            item.pk for item in audit_logs
        }

    def test_filter_by_payment_method_ids_returns_empty_for_empty_values(
        self,
    ):
        assert not PaymentMethodAuditLogSelector.filter_by_payment_method_ids(
            []
        ).exists()

    def test_get_with_payment_method(self, audit_log):
        assert audit_log in PaymentMethodAuditLogSelector.get_with_payment_method()

    def test_get_without_payment_method(self):
        record = PaymentMethodAuditLogFactory(payment_method=None)

        assert record in PaymentMethodAuditLogSelector.get_without_payment_method()

    def test_get_with_snapshot(self, audit_log):
        assert audit_log in PaymentMethodAuditLogSelector.get_with_snapshot()

    def test_get_without_snapshot(self):
        record = PaymentMethodAuditLogFactory(
            payment_method=None,
            payment_method_id_snapshot="",
        )

        assert record in PaymentMethodAuditLogSelector.get_without_snapshot()


class TestPaymentMethodAuditLogSelectorIdentifiers:
    def test_filter_by_ids(self, audit_logs):
        selected = audit_logs[:2]

        result = PaymentMethodAuditLogSelector.filter_by_ids(
            [item.pk for item in selected]
        )

        assert ids(result) == {item.pk for item in selected}

    def test_filter_by_ids_accepts_single_string(self, audit_log):
        result = PaymentMethodAuditLogSelector.filter_by_ids(
            str(audit_log.pk)
        )

        assert audit_log in result

    def test_filter_by_ids_returns_empty_for_empty_values(self):
        assert not PaymentMethodAuditLogSelector.filter_by_ids([]).exists()

    def test_filter_by_ids_ignores_none_values(self, audit_log):
        result = PaymentMethodAuditLogSelector.filter_by_ids(
            [None, audit_log.pk, ""]
        )

        assert list(result) == [audit_log]

    def test_filter_by_actor_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_id(
            "user-001"
        )

        assert result.count() == 1
        assert result.first().actor_id == "user-001"

    def test_filter_by_actor_id_normalizes_whitespace(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_id(
            " user-001 "
        )

        assert result.count() == 1

    def test_filter_by_actor_email_is_case_insensitive(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_email(
            "ALICE@EXAMPLE.COM"
        )

        assert result.count() == 1
        assert result.first().actor_email == "alice@example.com"

    def test_filter_by_actor_name_is_partial(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_name("alice")

        assert result.count() == 1

    def test_filter_by_correlation_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_correlation_id(
            "correlation-created"
        )

        assert result.count() == 1

    def test_filter_by_request_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_request_id(
            "request-created"
        )

        assert result.count() == 1

    def test_filter_by_source_is_case_insensitive(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_source(
            "PAYMENT_METHODS"
        )

        assert result.count() == 1

    def test_filter_by_ip_address(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_ip_address(
            "192.0.2.10"
        )

        assert result.count() == 1

    @pytest.mark.parametrize(
        "method_name",
        [
            "filter_by_actor_id",
            "filter_by_actor_email",
            "filter_by_actor_name",
            "filter_by_correlation_id",
            "filter_by_request_id",
            "filter_by_source",
            "filter_by_ip_address",
        ],
    )
    def test_identifier_filters_return_empty_for_blank_values(
        self,
        method_name,
    ):
        method = getattr(PaymentMethodAuditLogSelector, method_name)

        assert not method(" ").exists()


class TestPaymentMethodAuditLogSelectorEventTypes:
    def test_filter_by_event_type(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_event_type(
            PaymentMethodAuditLog.EventType.CREATED
        )

        assert result.count() == 1
        assert result.first().event_type == PaymentMethodAuditLog.EventType.CREATED

    def test_filter_by_event_type_normalizes_case(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_event_type(" created ")

        assert result.count() == 1

    def test_filter_by_event_types(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_event_types(
            ["CREATED", "UPDATED"]
        )

        assert result.count() == 2

    def test_filter_by_event_types_normalizes_and_deduplicates(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_event_types(
            [" created ", "CREATED", "updated"]
        )

        assert result.count() == 2

    def test_filter_by_event_types_accepts_single_string(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_event_types(
            "CREATED"
        )

        assert result.count() == 1

    def test_filter_by_event_type_returns_empty_for_blank_value(self):
        assert not PaymentMethodAuditLogSelector.filter_by_event_type(
            " "
        ).exists()

    def test_filter_by_event_types_returns_empty_for_empty_values(self):
        assert not PaymentMethodAuditLogSelector.filter_by_event_types(
            []
        ).exists()

    def test_get_created(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_created().count() == 1

    def test_get_updated(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_updated().count() == 1

    def test_get_verification_events(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_verification_events()

        assert result.count() == 2
        assert set(result.values_list("event_type", flat=True)) == {
            PaymentMethodAuditLog.EventType.VERIFIED,
            PaymentMethodAuditLog.EventType.VERIFICATION_FAILED,
        }

    def test_get_failed_verification_events(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_failed_verification_events()

        assert result.count() == 1
        assert result.first().event_type == (
            PaymentMethodAuditLog.EventType.VERIFICATION_FAILED
        )

    def test_get_provider_synchronization_events(self, audit_logs):
        result = (
            PaymentMethodAuditLogSelector.get_provider_synchronization_events()
        )

        assert result.count() == 2

    def test_get_failed_provider_synchronizations(self, audit_logs):
        record = PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.PROVIDER_SYNC_FAILED
        )

        result = (
            PaymentMethodAuditLogSelector.get_failed_provider_synchronizations()
        )

        assert record in result
        assert result.count() == 1


class TestPaymentMethodAuditLogSelectorActors:
    def test_filter_by_actor_type(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_type("USER")

        assert result.count() == 1

    def test_filter_by_actor_type_normalizes_case(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_type(" user ")

        assert result.count() == 1

    def test_filter_by_actor_types(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_types(
            ["USER", "ADMIN"]
        )

        assert result.count() == 2

    def test_filter_by_actor_types_accepts_single_string(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_actor_types("USER")

        assert result.count() == 1

    def test_filter_by_actor_types_returns_empty_for_empty_values(self):
        assert not PaymentMethodAuditLogSelector.filter_by_actor_types(
            []
        ).exists()

    def test_filter_by_actor_type_returns_empty_for_blank_value(self):
        assert not PaymentMethodAuditLogSelector.filter_by_actor_type(
            " "
        ).exists()


class TestPaymentMethodAuditLogSelectorSeverityAndFailures:
    def test_filter_by_severity(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_severity("ERROR")

        assert result.count() == 1

    def test_filter_by_severity_normalizes_case(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_severity(" critical ")

        assert result.count() == 1

    def test_filter_by_severities(self, audit_logs):
        result = PaymentMethodAuditLogSelector.filter_by_severities(
            ["ERROR", "CRITICAL"]
        )

        assert result.count() == 2

    def test_filter_by_severities_returns_empty_for_empty_values(self):
        assert not PaymentMethodAuditLogSelector.filter_by_severities(
            []
        ).exists()

    def test_get_critical(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_critical().count() == 1

    def test_get_errors(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_errors().count() == 1

    def test_get_warnings(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_warnings().count() == 1

    def test_get_informational(self, audit_logs):
        assert PaymentMethodAuditLogSelector.get_informational().count() == 2

    def test_get_failures_includes_failed_event_types(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_failures()

        assert result.count() == 2
        assert PaymentMethodAuditLog.EventType.VERIFICATION_FAILED in (
            result.values_list("event_type", flat=True)
        )

    def test_get_failures_includes_error_severity(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_failures()

        assert any(
            item.severity == PaymentMethodAuditLog.Severity.CRITICAL
            for item in result
        )

    def test_get_successful_events_excludes_failures(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_successful_events()

        assert result.count() == 3
        assert all(not item.is_failure for item in result)

    def test_get_recent_failures(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_recent_failures(limit=1)

        assert result.count() == 1
        assert result.first() in PaymentMethodAuditLogSelector.get_failures()


class TestPaymentMethodAuditLogSelectorSearch:
    def test_search_matches_description(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("verification failed")

        assert result.count() == 1

    def test_search_matches_actor_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("provider-001")

        assert result.count() == 1

    def test_search_matches_actor_name(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("background worker")

        assert result.count() == 1

    def test_search_matches_actor_email(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("alice@example.com")

        assert result.count() == 1

    def test_search_matches_payment_method_snapshot(self, audit_log):
        result = PaymentMethodAuditLogSelector.search(
            audit_log.payment_method_id_snapshot
        )

        assert audit_log in result

    def test_search_matches_correlation_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("correlation-warning")

        assert result.count() == 1

    def test_search_matches_request_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("request-critical")

        assert result.count() == 1

    def test_search_matches_source(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("provider_gateway")

        assert result.count() == 2

    def test_search_is_case_insensitive(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("PAYMENT METHOD CREATED")

        assert result.count() == 1

    def test_search_does_not_search_metadata(self, audit_logs):
        result = PaymentMethodAuditLogSelector.search("LOW_CONFIDENCE")

        assert not result.exists()

    def test_search_does_not_search_user_agent(self):
        record = PaymentMethodAuditLogFactory(
            user_agent="UniqueBrowserAgent/987654"
        )

        result = PaymentMethodAuditLogSelector.search("UniqueBrowserAgent")

        assert record not in result

    def test_search_returns_empty_for_blank_query(self):
        assert not PaymentMethodAuditLogSelector.search(" ").exists()


class TestPaymentMethodAuditLogSelectorDatesAndRecent:
    def test_filter_by_date_range_start_and_end(self, audit_logs):
        now = timezone.now()
        first = audit_logs[0]
        second = audit_logs[1]

        PaymentMethodAuditLog.objects.filter(pk=first.pk).update(
            occurred_at=now - timedelta(days=2)
        )
        PaymentMethodAuditLog.objects.filter(pk=second.pk).update(
            occurred_at=now - timedelta(days=1)
        )

        result = PaymentMethodAuditLogSelector.filter_by_date_range(
            start=now - timedelta(days=3),
            end=now - timedelta(hours=12),
        )

        assert first in result
        assert second in result

    def test_filter_by_date_range_with_only_start(self, audit_logs):
        now = timezone.now()
        old_record = audit_logs[0]

        PaymentMethodAuditLog.objects.filter(pk=old_record.pk).update(
            occurred_at=now - timedelta(days=10)
        )

        result = PaymentMethodAuditLogSelector.filter_by_date_range(
            start=now - timedelta(days=2)
        )

        assert old_record not in result

    def test_filter_by_date_range_with_only_end(self, audit_logs):
        now = timezone.now()
        future_record = audit_logs[0]

        PaymentMethodAuditLog.objects.filter(pk=future_record.pk).update(
            occurred_at=now + timedelta(days=2)
        )

        result = PaymentMethodAuditLogSelector.filter_by_date_range(
            end=now + timedelta(hours=1)
        )

        assert future_record not in result

    def test_get_since(self, audit_logs):
        now = timezone.now()
        recent = audit_logs[0]

        PaymentMethodAuditLog.objects.filter(pk=recent.pk).update(
            occurred_at=now
        )

        result = PaymentMethodAuditLogSelector.get_since(
            now - timedelta(minutes=1)
        )

        assert recent in result

    def test_get_until(self, audit_logs):
        now = timezone.now()
        old_record = audit_logs[0]

        PaymentMethodAuditLog.objects.filter(pk=old_record.pk).update(
            occurred_at=now - timedelta(days=2)
        )

        result = PaymentMethodAuditLogSelector.get_until(
            now - timedelta(days=1)
        )

        assert old_record in result

    def test_get_since_returns_empty_for_none(self):
        assert not PaymentMethodAuditLogSelector.get_since(None).exists()

    def test_get_until_returns_empty_for_none(self):
        assert not PaymentMethodAuditLogSelector.get_until(None).exists()

    def test_get_recent_respects_limit(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_recent(limit=2)

        assert result.count() == 2

    def test_get_recent_is_newest_first(self, audit_logs):
        records = list(PaymentMethodAuditLogSelector.get_recent())

        assert records == sorted(
            records,
            key=lambda item: (item.occurred_at, str(item.pk)),
            reverse=True,
        )

    def test_get_recent_for_payment_method(self, audit_log):
        result = PaymentMethodAuditLogSelector.get_recent_for_payment_method(
            audit_log.payment_method_id
        )

        assert audit_log in result

    def test_get_recent_for_payment_method_respects_limit(self, audit_logs):
        payment_method_id = audit_logs[0].payment_method_id
        result = PaymentMethodAuditLogSelector.get_recent_for_payment_method(
            payment_method_id,
            limit=1,
        )

        assert result.count() <= 1

    @pytest.mark.parametrize("limit", [0, -1, None, "5", True, 1.5])
    def test_get_recent_returns_empty_for_invalid_limit(self, limit):
        assert not PaymentMethodAuditLogSelector.get_recent(
            limit=limit
        ).exists()

    @pytest.mark.parametrize("limit", [0, -1, None, "5", True])
    def test_get_recent_failures_returns_empty_for_invalid_limit(self, limit):
        assert not PaymentMethodAuditLogSelector.get_recent_failures(
            limit=limit
        ).exists()


class TestPaymentMethodAuditLogSelectorPayloads:
    def test_get_with_changes(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_with_changes()

        assert result.count() == 2

    def test_get_without_changes(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_without_changes()

        assert result.count() == 3

    def test_get_with_metadata(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_with_metadata()

        assert result.count() == 4

    def test_get_without_metadata(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_without_metadata()

        assert result.count() == 1

    def test_get_with_actor(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_with_actor()

        assert result.count() == 5

    def test_get_without_actor(self):
        record = PaymentMethodAuditLogFactory(actor_id="")

        assert record in PaymentMethodAuditLogSelector.get_without_actor()

    def test_get_by_metadata_key(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_by_metadata_key("origin")

        assert result.count() == 3

    def test_get_by_metadata_key_returns_empty_for_blank_key(self):
        assert not PaymentMethodAuditLogSelector.get_by_metadata_key(
            " "
        ).exists()

    def test_get_by_metadata_value(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_by_metadata_value(
            "origin",
            "dashboard",
        )

        assert result.count() == 1

    def test_get_by_metadata_value_returns_empty_for_blank_key(self):
        assert not PaymentMethodAuditLogSelector.get_by_metadata_value(
            " ",
            "dashboard",
        ).exists()

    def test_get_by_change_key(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_by_change_key("status")

        assert result.count() == 1

    def test_get_by_change_key_returns_empty_for_blank_key(self):
        assert not PaymentMethodAuditLogSelector.get_by_change_key(
            " "
        ).exists()


class TestPaymentMethodAuditLogSelectorCollection:
    def test_get_collection_without_filters_returns_all(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection()

        assert result.count() == len(audit_logs)

    def test_get_collection_filters_by_payment_method(self, audit_logs):
        selected = audit_logs[0]

        result = PaymentMethodAuditLogSelector.get_collection(
            payment_method_id=selected.payment_method_id
        )

        assert selected in result
        assert all(
            item.payment_method_id == selected.payment_method_id
            for item in result
        )

    def test_get_collection_filters_by_event_type(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            event_type=" created "
        )

        assert result.count() == 1

    def test_get_collection_filters_by_event_types(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            event_types=["CREATED", "UPDATED"]
        )

        assert result.count() == 2

    def test_get_collection_filters_by_actor_type(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            actor_type="USER"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_actor_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            actor_id="user-001"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_severity(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            severity="CRITICAL"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_severities(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            severities=["ERROR", "CRITICAL"]
        )

        assert result.count() == 2

    def test_get_collection_filters_by_correlation_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            correlation_id="correlation-created"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_request_id(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            request_id="request-created"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_source_case_insensitively(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            source="PAYMENT_METHODS"
        )

        assert result.count() == 1

    def test_get_collection_filters_by_date_range(self, audit_logs):
        now = timezone.now()
        selected = audit_logs[0]

        PaymentMethodAuditLog.objects.filter(pk=selected.pk).update(
            occurred_at=now - timedelta(days=1)
        )

        result = PaymentMethodAuditLogSelector.get_collection(
            start=now - timedelta(days=2),
            end=now,
        )

        assert selected in result

    def test_get_collection_failures_only(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            failures_only=True
        )

        assert result.count() == 2

    def test_get_collection_critical_only(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            critical_only=True
        )

        assert result.count() == 1
        assert result.first().severity == PaymentMethodAuditLog.Severity.CRITICAL

    def test_get_collection_filters_for_changes_presence(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            has_changes=True
        )

        assert result.count() == 2

    def test_get_collection_filters_for_empty_changes(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            has_changes=False
        )

        assert result.count() == 3

    def test_get_collection_filters_for_metadata_presence(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            has_metadata=True
        )

        assert result.count() == 4

    def test_get_collection_filters_for_empty_metadata(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            has_metadata=False
        )

        assert result.count() == 1

    def test_get_collection_filters_for_related_payment_method(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            has_payment_method=True
        )

        assert result.count() == len(audit_logs)

    def test_get_collection_filters_for_missing_payment_method(self):
        record = PaymentMethodAuditLogFactory(payment_method=None)

        result = PaymentMethodAuditLogSelector.get_collection(
            has_payment_method=False
        )

        assert record in result

    def test_get_collection_combines_filters(self, audit_logs):
        result = PaymentMethodAuditLogSelector.get_collection(
            actor_type="USER",
            event_type="CREATED",
            severity="INFO",
            has_changes=True,
            has_metadata=True,
        )

        assert result.count() == 1
        assert result.first().actor_id == "user-001"

    def test_get_collection_returns_empty_for_invalid_event_type(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            event_type="INVALID"
        )

        assert not result.exists()

    def test_get_collection_returns_empty_for_empty_event_types(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            event_types=[]
        )

        assert not result.exists()

    def test_get_collection_returns_empty_for_invalid_actor_type(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            actor_type="INVALID"
        )

        assert not result.exists()

    def test_get_collection_returns_empty_for_invalid_severity(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            severity="INVALID"
        )

        assert not result.exists()

    def test_get_collection_returns_empty_for_empty_severities(
        self,
        audit_logs,
    ):
        result = PaymentMethodAuditLogSelector.get_collection(
            severities=[]
        )

        assert not result.exists()


class TestPaymentMethodAuditLogSelectorAggregates:
    def test_count_all(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_all() == len(audit_logs)

    def test_count_by_payment_method(self, audit_log):
        assert (
            PaymentMethodAuditLogSelector.count_by_payment_method(
                audit_log.payment_method_id
            )
            == 1
        )

    def test_count_by_payment_method_returns_zero_for_missing_id(self):
        assert PaymentMethodAuditLogSelector.count_by_payment_method(
            None
        ) == 0

    def test_count_by_event_type(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_event_type(
            "CREATED"
        ) == 1

    def test_count_by_event_type_normalizes_case(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_event_type(
            " created "
        ) == 1

    def test_count_by_event_type_returns_zero_for_blank_value(self):
        assert PaymentMethodAuditLogSelector.count_by_event_type(" ") == 0

    def test_count_by_actor_type(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_actor_type("USER") == 1

    def test_count_by_actor_type_returns_zero_for_blank_value(self):
        assert PaymentMethodAuditLogSelector.count_by_actor_type(" ") == 0

    def test_count_by_severity(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_severity(
            "CRITICAL"
        ) == 1

    def test_count_by_severity_returns_zero_for_blank_value(self):
        assert PaymentMethodAuditLogSelector.count_by_severity(" ") == 0

    def test_count_failures(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_failures() == 2

    def test_count_critical(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_critical() == 1

    def test_count_by_source(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_source(
            "PAYMENT_METHODS"
        ) == 1

    def test_count_by_source_returns_zero_for_blank_value(self):
        assert PaymentMethodAuditLogSelector.count_by_source(" ") == 0

    def test_count_by_correlation_id(self, audit_logs):
        assert PaymentMethodAuditLogSelector.count_by_correlation_id(
            "correlation-created"
        ) == 1

    def test_count_by_correlation_id_returns_zero_for_blank_value(self):
        assert PaymentMethodAuditLogSelector.count_by_correlation_id(
            " "
        ) == 0

    def test_count_by_event_type_grouped(self, audit_logs):
        result = list(
            PaymentMethodAuditLogSelector.count_by_event_type_grouped()
        )

        assert sum(item["total"] for item in result) == len(audit_logs)
        assert {item["event_type"] for item in result} == {
            item.event_type for item in audit_logs
        }

    def test_count_by_severity_grouped(self, audit_logs):
        result = list(
            PaymentMethodAuditLogSelector.count_by_severity_grouped()
        )

        assert sum(item["total"] for item in result) == len(audit_logs)
        assert {item["severity"] for item in result} == {
            item.severity for item in audit_logs
        }


class TestPaymentMethodAuditLogSelectorExistence:
    def test_exists_for_payment_method(self, audit_log):
        assert PaymentMethodAuditLogSelector.exists_for_payment_method(
            audit_log.payment_method_id
        )

    def test_exists_for_payment_method_returns_false_for_missing_id(self):
        assert not PaymentMethodAuditLogSelector.exists_for_payment_method(
            None
        )

    def test_exists_for_correlation_id(self, audit_log):
        assert PaymentMethodAuditLogSelector.exists_for_correlation_id(
            audit_log.correlation_id
        )

    def test_exists_for_correlation_id_returns_false_for_blank_value(self):
        assert not PaymentMethodAuditLogSelector.exists_for_correlation_id(
            " "
        )

    def test_exists_for_request_id(self, audit_log):
        assert PaymentMethodAuditLogSelector.exists_for_request_id(
            audit_log.request_id
        )

    def test_exists_for_request_id_returns_false_for_blank_value(self):
        assert not PaymentMethodAuditLogSelector.exists_for_request_id(" ")


class TestPaymentMethodAuditLogSelectorDisplayAndExport:
    def test_get_queryset_for_display_returns_queryset(self, audit_log):
        queryset = PaymentMethodAuditLogSelector.get_queryset_for_display()

        assert isinstance(queryset, QuerySet)
        assert audit_log in queryset

    def test_get_queryset_for_display_uses_select_related(self):
        queryset = PaymentMethodAuditLogSelector.get_queryset_for_display()

        assert "payment_method" in queryset.query.select_related

    def test_get_queryset_for_display_defers_large_payload_fields(
        self,
        audit_log,
    ):
        record = (
            PaymentMethodAuditLogSelector.get_queryset_for_display()
            .get(pk=audit_log.pk)
        )

        assert "changes" in record.get_deferred_fields()
        assert "metadata" in record.get_deferred_fields()
        assert "user_agent" in record.get_deferred_fields()

    def test_get_queryset_for_export_includes_all_model_fields(
        self,
        audit_log,
    ):
        record = (
            PaymentMethodAuditLogSelector.get_queryset_for_export()
            .get(pk=audit_log.pk)
        )

        assert not record.get_deferred_fields()

    def test_get_queryset_for_export_is_newest_first(self, audit_logs):
        records = list(
            PaymentMethodAuditLogSelector.get_queryset_for_export()
        )

        assert records == sorted(
            records,
            key=lambda item: (item.occurred_at, str(item.pk)),
            reverse=True,
        )


class TestPaymentMethodAuditLogSelectorNormalization:
    def test_normalize_string_handles_none(self):
        assert PaymentMethodAuditLogSelector._normalize_string(None) == ""

    def test_normalize_string_converts_non_string_values(self):
        assert PaymentMethodAuditLogSelector._normalize_string(123) == "123"

    def test_normalize_string_strips_whitespace(self):
        assert PaymentMethodAuditLogSelector._normalize_string(
            "  value  "
        ) == "value"

    def test_normalize_choice_uppercases_value(self):
        assert PaymentMethodAuditLogSelector._normalize_choice(
            " created "
        ) == "CREATED"

    def test_normalize_values_handles_none(self):
        assert PaymentMethodAuditLogSelector._normalize_values(None) == []

    def test_normalize_values_handles_string(self):
        assert PaymentMethodAuditLogSelector._normalize_values(
            "value"
        ) == ["value"]

    def test_normalize_values_removes_none_and_empty_strings(self):
        assert PaymentMethodAuditLogSelector._normalize_values(
            [None, "", "value", 0]
        ) == ["value", 0]

    def test_normalize_values_handles_non_iterable(self):
        assert PaymentMethodAuditLogSelector._normalize_values(123) == [123]

    def test_normalize_choice_values_normalizes_and_deduplicates(self):
        assert PaymentMethodAuditLogSelector._normalize_choice_values(
            ["created", " CREATED ", "updated", None, ""]
        ) == ["CREATED", "UPDATED"]

    def test_normalize_choice_values_handles_none(self):
        assert PaymentMethodAuditLogSelector._normalize_choice_values(
            None
        ) == []

    def test_normalize_limit_accepts_positive_integer(self):
        assert PaymentMethodAuditLogSelector._normalize_limit(10) == 10

    def test_normalize_limit_rejects_non_positive_integer(self):
        assert PaymentMethodAuditLogSelector._normalize_limit(0) is None
        assert PaymentMethodAuditLogSelector._normalize_limit(-1) is None

    @pytest.mark.parametrize("value", [None, "10", 1.5, True, False])
    def test_normalize_limit_rejects_non_integer_values(self, value):
        assert PaymentMethodAuditLogSelector._normalize_limit(value) is None