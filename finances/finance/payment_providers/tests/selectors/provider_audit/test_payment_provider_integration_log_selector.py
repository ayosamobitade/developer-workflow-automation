from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import FieldError
from django.db.models import QuerySet
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_integration_log_selector import (
    PaymentProviderIntegrationLogSelector,
)
from core.provider.models.payment_provider import PaymentProvider


class PaymentProviderIntegrationLogSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.provider = PaymentProvider.objects.create(
            name="Test Payment Provider",
            code="test-payment-provider",
        )
        cls.other_provider = PaymentProvider.objects.create(
            name="Other Payment Provider",
            code="other-payment-provider",
        )

        now = timezone.now()

        cls.pending_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
            reference="REF-PENDING",
            correlation_id="CORR-001",
            operation="create_payment",
            name="Pending Payment",
            message="Payment is awaiting processing",
            source="payment_service",
            initiated_by="system",
            retry_count=0,
            duration_ms=1200,
            started_at=now - timedelta(minutes=2),
        )
        cls.success_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_COMPLETED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
            severity=PaymentProviderIntegrationLog.Severity.INFO,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.API,
            reference="REF-SUCCESS",
            correlation_id="CORR-002",
            operation="capture_payment",
            name="Successful Payment",
            description="Payment captured successfully",
            message="Capture completed",
            source="payment_api",
            initiated_by="admin",
            retry_count=1,
            duration_ms=2500,
            started_at=now - timedelta(minutes=5),
            completed_at=now - timedelta(minutes=4),
        )
        cls.failed_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            environment=PaymentProviderIntegrationLog.Environment.TEST,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
            reference="REF-FAILED",
            correlation_id="CORR-003",
            operation="verify_payment",
            name="Failed Payment",
            message="Payment verification failed",
            error_code="PAYMENT_ERROR",
            error_message="The provider rejected the request",
            source="webhook",
            initiated_by="payment_worker",
            retry_count=3,
            duration_ms=7000,
            started_at=now - timedelta(minutes=10),
            completed_at=now - timedelta(minutes=9),
            is_active=False,
            is_sensitive=True,
        )
        cls.partial_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.SYNCHRONIZATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.PARTIAL,
            environment=PaymentProviderIntegrationLog.Environment.BOTH,
            severity=PaymentProviderIntegrationLog.Severity.WARNING,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.SCHEDULED,
            reference="REF-PARTIAL",
            correlation_id="CORR-004",
            operation="synchronize_transactions",
            name="Partial Synchronization",
            error_message="Some transactions could not be synchronized",
            source="sync_worker",
            initiated_by="scheduler",
            retry_count=2,
            duration_ms=9000,
            started_at=now - timedelta(minutes=15),
            completed_at=now - timedelta(minutes=14),
        )
        cls.in_progress_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.CONNECTION_ESTABLISHED,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            environment=PaymentProviderIntegrationLog.Environment.TEST,
            severity=PaymentProviderIntegrationLog.Severity.DEBUG,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.MANUAL,
            reference="REF-IN-PROGRESS",
            correlation_id="CORR-005",
            operation="establish_connection",
            name="Connection in Progress",
            source="integration_service",
            initiated_by="operator",
            retry_count=0,
            started_at=now - timedelta(minutes=20),
        )
        cls.cancelled_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.DEPLOYMENT_STARTED,
            status=PaymentProviderIntegrationLog.Status.CANCELLED,
            reference="REF-CANCELLED",
            correlation_id="CORR-006",
            operation="deploy_configuration",
            name="Cancelled Deployment",
            source="deployment_service",
            initiated_by="admin",
        )
        cls.skipped_log = cls.create_log(
            provider=cls.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            status=PaymentProviderIntegrationLog.Status.SKIPPED,
            reference="REF-SKIPPED",
            correlation_id="CORR-007",
            operation="test_api",
            name="Skipped API Test",
            source="test_service",
            initiated_by="system",
        )
        cls.other_provider_log = cls.create_log(
            provider=cls.other_provider,
            event_type=PaymentProviderIntegrationLog.EventType.CONFIGURATION_CREATED,
            reference="REF-OTHER",
            correlation_id="CORR-OTHER",
            operation="create_configuration",
            name="Other Provider Configuration",
            source="configuration_service",
            initiated_by="admin",
            retry_count=4,
            duration_ms=4000,
        )

    @classmethod
    def create_log(cls, provider, **kwargs):
        defaults = {
            "event_type": PaymentProviderIntegrationLog.EventType.OTHER,
        }
        defaults.update(kwargs)
        return PaymentProviderIntegrationLog.objects.create(
            provider=provider,
            **defaults,
        )

    def setUp(self):
        self.original_get_queryset = PaymentProviderIntegrationLogSelector.get_queryset
        self.queryset_patcher = patch.object(
            PaymentProviderIntegrationLogSelector,
            "get_queryset",
            return_value=PaymentProviderIntegrationLog.objects.select_related(
                "provider"
            ),
        )
        self.queryset_patcher.start()
        self.addCleanup(self.queryset_patcher.stop)

    def test_get_queryset_returns_queryset(self):
        queryset = PaymentProviderIntegrationLogSelector.get_queryset()

        self.assertIsInstance(queryset, QuerySet)
        self.assertEqual(queryset.model, PaymentProviderIntegrationLog)
        self.assertEqual(
            list(queryset),
            list(PaymentProviderIntegrationLog.objects.order_by("-created_at")),
        )

    def test_original_get_queryset_references_nonexistent_provider_type(self):
        with self.assertRaises(FieldError):
            self.original_get_queryset()

    def test_get_by_id_returns_matching_log(self):
        result = PaymentProviderIntegrationLogSelector.get_by_id(
            self.success_log.pk
        )

        self.assertEqual(result, self.success_log)

    def test_get_by_id_returns_none_for_unknown_id(self):
        self.assertIsNone(
            PaymentProviderIntegrationLogSelector.get_by_id(
                "00000000-0000-0000-0000-000000000000"
            )
        )

    def test_get_by_reference_returns_matching_log(self):
        result = PaymentProviderIntegrationLogSelector.get_by_reference(
            " REF-SUCCESS "
        )

        self.assertEqual(result, self.success_log)

    def test_get_by_reference_returns_none_for_empty_reference(self):
        self.assertIsNone(
            PaymentProviderIntegrationLogSelector.get_by_reference("")
        )

    def test_get_by_provider_and_reference_accepts_provider_instance(self):
        result = PaymentProviderIntegrationLogSelector.get_by_provider_and_reference(
            self.provider,
            "REF-SUCCESS",
        )

        self.assertEqual(result, self.success_log)

    def test_get_by_provider_and_reference_accepts_provider_id(self):
        result = PaymentProviderIntegrationLogSelector.get_by_provider_and_reference(
            self.provider.pk,
            "REF-SUCCESS",
        )

        self.assertEqual(result, self.success_log)

    def test_get_by_provider_and_reference_returns_none_for_empty_reference(self):
        self.assertIsNone(
            PaymentProviderIntegrationLogSelector.get_by_provider_and_reference(
                self.provider,
                "",
            )
        )

    def test_get_all_returns_all_logs(self):
        self.assertCountEqual(
            PaymentProviderIntegrationLogSelector.get_all(),
            PaymentProviderIntegrationLog.objects.all(),
        )

    def test_get_for_provider_accepts_instance_and_id(self):
        by_instance = PaymentProviderIntegrationLogSelector.get_for_provider(
            self.provider
        )
        by_id = PaymentProviderIntegrationLogSelector.get_for_provider(
            self.provider.pk
        )

        self.assertEqual(by_instance.count(), 7)
        self.assertCountEqual(by_instance, by_id)
        self.assertNotIn(self.other_provider_log, by_instance)

    def test_get_latest_for_provider_returns_latest_log(self):
        result = PaymentProviderIntegrationLogSelector.get_latest_for_provider(
            self.provider
        )

        expected = PaymentProviderIntegrationLog.objects.filter(
            provider=self.provider
        ).order_by("-created_at").first()
        self.assertEqual(result, expected)

    def test_get_latest_for_provider_returns_none_without_logs(self):
        unused_provider = PaymentProvider.objects.create(
            name="Unused Provider",
            code="unused-provider",
        )

        self.assertIsNone(
            PaymentProviderIntegrationLogSelector.get_latest_for_provider(
                unused_provider
            )
        )

    def test_basic_choice_filters(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertQuerySetEqual(
            selector.get_by_event_type(
                PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED
            ),
            [self.pending_log],
        )
        self.assertQuerySetEqual(
            selector.get_by_status(PaymentProviderIntegrationLog.Status.SUCCESS),
            [self.success_log],
        )
        self.assertQuerySetEqual(
            selector.get_by_environment(
                PaymentProviderIntegrationLog.Environment.LIVE
            ),
            [self.success_log],
        )
        self.assertQuerySetEqual(
            selector.get_by_severity(
                PaymentProviderIntegrationLog.Severity.ERROR
            ),
            [self.failed_log],
        )
        self.assertQuerySetEqual(
            selector.get_by_trigger_type(
                PaymentProviderIntegrationLog.TriggerType.API
            ),
            [self.success_log],
        )

    def test_get_by_correlation_id_trims_value(self):
        result = PaymentProviderIntegrationLogSelector.get_by_correlation_id(
            " CORR-001 "
        )

        self.assertQuerySetEqual(result, [self.pending_log])

    def test_get_by_correlation_id_returns_empty_for_blank_value(self):
        self.assertFalse(
            PaymentProviderIntegrationLogSelector.get_by_correlation_id("").exists()
        )

    def test_active_and_inactive_filters(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertIn(self.pending_log, selector.get_active())
        self.assertNotIn(self.failed_log, selector.get_active())
        self.assertQuerySetEqual(selector.get_inactive(), [self.failed_log])

    def test_sensitive_and_non_sensitive_filters(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertQuerySetEqual(selector.get_sensitive(), [self.failed_log])
        self.assertIn(self.pending_log, selector.get_non_sensitive())
        self.assertNotIn(self.failed_log, selector.get_non_sensitive())

    def test_status_shortcut_methods(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertQuerySetEqual(selector.get_pending(), [self.pending_log])
        self.assertQuerySetEqual(
            selector.get_in_progress(),
            [self.in_progress_log],
        )
        self.assertQuerySetEqual(selector.get_successful(), [self.success_log])
        self.assertQuerySetEqual(selector.get_failed(), [self.failed_log])
        self.assertQuerySetEqual(selector.get_partial(), [self.partial_log])
        self.assertQuerySetEqual(selector.get_cancelled(), [self.cancelled_log])
        self.assertQuerySetEqual(selector.get_skipped(), [self.skipped_log])

    def test_get_requires_attention_matches_severity_or_failure_status(self):
        result = PaymentProviderIntegrationLogSelector.get_requires_attention()

        self.assertCountEqual(
            result,
            [self.failed_log, self.partial_log],
        )

    def test_get_with_errors_matches_error_code_or_message(self):
        result = PaymentProviderIntegrationLogSelector.get_with_errors()

        self.assertCountEqual(
            result,
            [self.failed_log, self.partial_log],
        )

    def test_get_by_error_code_is_case_insensitive(self):
        result = PaymentProviderIntegrationLogSelector.get_by_error_code(
            "payment_error"
        )

        self.assertQuerySetEqual(result, [self.failed_log])

    def test_get_by_error_code_returns_empty_for_blank_value(self):
        self.assertFalse(
            PaymentProviderIntegrationLogSelector.get_by_error_code("").exists()
        )

    def test_started_completed_and_uncompleted_filters(self):
        selector = PaymentProviderIntegrationLogSelector

        started = selector.get_started()
        completed = selector.get_completed()
        uncompleted = selector.get_uncompleted()

        self.assertIn(self.pending_log, started)
        self.assertIn(self.success_log, started)
        self.assertNotIn(self.cancelled_log, started)

        self.assertIn(self.success_log, completed)
        self.assertIn(self.failed_log, completed)
        self.assertNotIn(self.pending_log, completed)

        self.assertIn(self.pending_log, uncompleted)
        self.assertIn(self.in_progress_log, uncompleted)
        self.assertNotIn(self.success_log, uncompleted)

    def test_get_long_running_returns_only_old_uncompleted_logs(self):
        now = timezone.now()
        result = PaymentProviderIntegrationLogSelector.get_long_running(
            at=now,
            threshold_seconds=300,
        )

        self.assertQuerySetEqual(result, [self.in_progress_log])

    def test_get_long_running_uses_default_threshold(self):
        now = timezone.now()
        result = PaymentProviderIntegrationLogSelector.get_long_running(at=now)

        self.assertIn(self.in_progress_log, result)
        self.assertNotIn(self.success_log, result)

    def test_get_recent_accepts_explicit_cutoff(self):
        cutoff = timezone.now() - timedelta(days=1)
        result = PaymentProviderIntegrationLogSelector.get_recent(since=cutoff)

        self.assertCountEqual(
            result,
            PaymentProviderIntegrationLog.objects.filter(created_at__gte=cutoff),
        )

    def test_get_recent_defaults_to_last_seven_days(self):
        with patch(
            "core.finance.payment_providers.selectors.provider_audit."
            "payment_provider_integration_log_selector.timezone.now"
        ) as mocked_now:
            now = timezone.now()
            mocked_now.return_value = now

            result = PaymentProviderIntegrationLogSelector.get_recent()

        self.assertCountEqual(
            result,
            PaymentProviderIntegrationLog.objects.filter(
                created_at__gte=now - timedelta(days=7)
            ),
        )

    def test_get_by_source_is_case_insensitive(self):
        result = PaymentProviderIntegrationLogSelector.get_by_source(
            "PAYMENT_SERVICE"
        )

        self.assertQuerySetEqual(result, [self.pending_log])

    def test_get_by_source_returns_empty_for_blank_value(self):
        self.assertFalse(
            PaymentProviderIntegrationLogSelector.get_by_source("").exists()
        )

    def test_get_by_initiator_is_case_insensitive(self):
        result = PaymentProviderIntegrationLogSelector.get_by_initiator("ADMIN")

        self.assertQuerySetEqual(result, [self.success_log])

    def test_get_by_initiator_returns_empty_for_blank_value(self):
        self.assertFalse(
            PaymentProviderIntegrationLogSelector.get_by_initiator("").exists()
        )

    def test_get_by_operation_performs_partial_case_insensitive_match(self):
        result = PaymentProviderIntegrationLogSelector.get_by_operation(
            "PAYMENT"
        )

        self.assertCountEqual(
            result,
            [self.pending_log, self.success_log],
        )

    def test_get_by_operation_returns_empty_for_blank_value(self):
        self.assertFalse(
            PaymentProviderIntegrationLogSelector.get_by_operation("").exists()
        )

    def test_get_by_retry_count_supports_minimum_and_maximum(self):
        selector = PaymentProviderIntegrationLogSelector

        result = selector.get_by_retry_count(minimum=1, maximum=3)

        self.assertCountEqual(
            result,
            [self.success_log, self.failed_log, self.partial_log],
        )

    def test_get_by_retry_count_supports_open_ended_ranges(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertIn(
            self.failed_log,
            selector.get_by_retry_count(minimum=3),
        )
        self.assertNotIn(
            self.other_provider_log,
            selector.get_by_retry_count(maximum=2),
        )

    def test_get_retried_uses_minimum_retry_count(self):
        result = PaymentProviderIntegrationLogSelector.get_retried(minimum=2)

        self.assertCountEqual(
            result,
            [self.failed_log, self.partial_log, self.other_provider_log],
        )

    def test_get_by_duration_range_filters_non_null_durations(self):
        result = PaymentProviderIntegrationLogSelector.get_by_duration_range(
            minimum=2000,
            maximum=7000,
        )

        self.assertCountEqual(
            result,
            [self.success_log, self.failed_log, self.other_provider_log],
        )

    def test_get_by_duration_range_supports_open_ended_bounds(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertIn(
            self.failed_log,
            selector.get_by_duration_range(minimum=7000),
        )
        self.assertIn(
            self.pending_log,
            selector.get_by_duration_range(maximum=1200),
        )
        self.assertNotIn(
            self.cancelled_log,
            selector.get_by_duration_range(),
        )

    def test_get_slow_operations_uses_inclusive_threshold(self):
        result = PaymentProviderIntegrationLogSelector.get_slow_operations(
            minimum_duration_ms=7000
        )

        self.assertCountEqual(result, [self.failed_log, self.partial_log])

    def test_search_matches_all_supported_text_fields(self):
        selector = PaymentProviderIntegrationLogSelector

        search_cases = (
            ("REF-PENDING", self.pending_log),
            ("CORR-002", self.success_log),
            ("capture_payment", self.success_log),
            ("Successful Payment", self.success_log),
            ("captured successfully", self.success_log),
            ("Capture completed", self.success_log),
            ("PAYMENT_ERROR", self.failed_log),
            ("rejected the request", self.failed_log),
            ("payment_worker", self.failed_log),
            ("payment_api", self.success_log),
        )

        for query, expected in search_cases:
            with self.subTest(query=query):
                self.assertIn(expected, selector.search(query))

    def test_search_is_case_insensitive_and_trims_query(self):
        result = PaymentProviderIntegrationLogSelector.search(
            "  REF-SUCCESS  "
        )

        self.assertQuerySetEqual(result, [self.success_log])

    def test_search_returns_empty_for_blank_query(self):
        selector = PaymentProviderIntegrationLogSelector

        self.assertFalse(selector.search("").exists())
        self.assertFalse(selector.search("   ").exists())
        self.assertFalse(selector.search(None).exists())

    def test_filter_records_applies_all_supported_filters(self):
        result = PaymentProviderIntegrationLogSelector.filter_records(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            environment=PaymentProviderIntegrationLog.Environment.TEST,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
            is_active=False,
            is_sensitive=True,
            reference="REF-FAIL",
            correlation_id="CORR-003",
            operation="verify",
            error_code="PAYMENT",
            initiated_by="payment_worker",
            source="webhook",
            retry_min=2,
            retry_max=4,
            duration_min=5000,
            duration_max=8000,
            started_after=self.failed_log.started_at - timedelta(seconds=1),
            started_before=self.failed_log.started_at + timedelta(seconds=1),
            completed_after=self.failed_log.completed_at - timedelta(seconds=1),
            completed_before=self.failed_log.completed_at + timedelta(seconds=1),
            created_after=self.failed_log.created_at - timedelta(seconds=1),
            created_before=self.failed_log.created_at + timedelta(seconds=1),
        )

        self.assertQuerySetEqual(result, [self.failed_log])

    def test_filter_records_returns_all_logs_without_optional_filters(self):
        result = PaymentProviderIntegrationLogSelector.filter_records()

        self.assertCountEqual(
            result,
            PaymentProviderIntegrationLog.objects.all(),
        )

    def test_filter_records_accepts_provider_id(self):
        result = PaymentProviderIntegrationLogSelector.filter_records(
            provider=self.provider.pk
        )

        self.assertEqual(result.count(), 7)
        self.assertNotIn(self.other_provider_log, result)

    def test_filter_records_handles_boolean_false_values(self):
        result = PaymentProviderIntegrationLogSelector.filter_records(
            is_active=False,
            is_sensitive=False,
        )

        self.assertQuerySetEqual(result, [self.cancelled_log])

    def test_filter_records_ignores_blank_text_filters(self):
        result = PaymentProviderIntegrationLogSelector.filter_records(
            reference="",
            correlation_id="",
            operation="",
            error_code="",
            initiated_by="",
            source="",
        )

        self.assertCountEqual(
            result,
            PaymentProviderIntegrationLog.objects.all(),
        )

    def test_get_for_provider_and_event_type(self):
        result = PaymentProviderIntegrationLogSelector.get_for_provider_and_event_type(
            self.provider,
            PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
        )

        self.assertQuerySetEqual(result, [self.pending_log])

    def test_get_for_provider_and_status(self):
        result = PaymentProviderIntegrationLogSelector.get_for_provider_and_status(
            self.provider,
            PaymentProviderIntegrationLog.Status.FAILED,
        )

        self.assertQuerySetEqual(result, [self.failed_log])

    def test_get_for_provider_and_environment(self):
        result = PaymentProviderIntegrationLogSelector.get_for_provider_and_environment(
            self.provider,
            PaymentProviderIntegrationLog.Environment.LIVE,
        )

        self.assertQuerySetEqual(result, [self.success_log])

    def test_get_for_provider_and_correlation_id(self):
        result = PaymentProviderIntegrationLogSelector.get_for_provider_and_correlation_id(
            self.provider,
            " CORR-001 ",
        )

        self.assertQuerySetEqual(result, [self.pending_log])

    def test_get_for_provider_and_correlation_id_returns_empty_for_blank_value(self):
        result = PaymentProviderIntegrationLogSelector.get_for_provider_and_correlation_id(
            self.provider,
            "",
        )

        self.assertFalse(result.exists())

    def test_get_errors_for_provider_includes_error_fields_and_failure_statuses(self):
        result = PaymentProviderIntegrationLogSelector.get_errors_for_provider(
            self.provider
        )

        self.assertCountEqual(
            result,
            [self.failed_log, self.partial_log],
        )
        self.assertNotIn(self.other_provider_log, result)

    def test_get_latest_by_event_type_returns_latest_matching_provider_log(self):
        result = PaymentProviderIntegrationLogSelector.get_latest_by_event_type(
            self.provider,
            PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
        )

        self.assertEqual(result, self.pending_log)

    def test_get_latest_by_event_type_returns_none_without_match(self):
        result = PaymentProviderIntegrationLogSelector.get_latest_by_event_type(
            self.other_provider,
            PaymentProviderIntegrationLog.EventType.DEPLOYMENT_FAILED,
        )

        self.assertIsNone(result)

    def test_get_count_by_status_groups_all_providers(self):
        result = list(
            PaymentProviderIntegrationLogSelector.get_count_by_status()
        )
        counts = {item["status"]: item["count"] for item in result}

        self.assertEqual(counts[PaymentProviderIntegrationLog.Status.PENDING], 2)
        self.assertEqual(counts[PaymentProviderIntegrationLog.Status.SUCCESS], 1)
        self.assertEqual(counts[PaymentProviderIntegrationLog.Status.FAILED], 1)
        self.assertEqual(counts[PaymentProviderIntegrationLog.Status.PARTIAL], 1)

    def test_get_count_by_status_can_filter_provider_instance_or_id(self):
        selector = PaymentProviderIntegrationLogSelector

        by_instance = list(selector.get_count_by_status(self.provider))
        by_id = list(selector.get_count_by_status(self.provider.pk))

        self.assertEqual(by_instance, by_id)
        self.assertEqual(sum(item["count"] for item in by_instance), 7)

    def test_get_count_by_event_type(self):
        result = list(
            PaymentProviderIntegrationLogSelector.get_count_by_event_type(
                self.provider
            )
        )
        counts = {item["event_type"]: item["count"] for item in result}

        self.assertEqual(
            counts[PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderIntegrationLog.EventType.INTEGRATION_FAILED],
            1,
        )

    def test_get_count_by_environment(self):
        result = list(
            PaymentProviderIntegrationLogSelector.get_count_by_environment(
                self.provider
            )
        )
        counts = {item["environment"]: item["count"] for item in result}

        self.assertEqual(counts["unknown"], 4)
        self.assertEqual(counts["live"], 1)
        self.assertEqual(counts["test"], 2)

    def test_get_count_by_severity(self):
        result = list(
            PaymentProviderIntegrationLogSelector.get_count_by_severity(
                self.provider
            )
        )
        counts = {item["severity"]: item["count"] for item in result}

        self.assertEqual(counts["info"], 1)
        self.assertEqual(counts["error"], 1)
        self.assertEqual(counts["warning"], 1)
        self.assertEqual(counts["debug"], 1)

    def test_get_provider_summary_returns_expected_statistics(self):
        summary = PaymentProviderIntegrationLogSelector.get_provider_summary(
            self.provider
        )

        self.assertEqual(summary["total"], 7)
        self.assertEqual(summary["active"], 6)
        self.assertEqual(summary["inactive"], 1)
        self.assertEqual(summary["sensitive"], 1)
        self.assertEqual(summary["successful"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["partial"], 1)
        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["in_progress"], 1)
        self.assertEqual(summary["retries"], 6)
        self.assertEqual(summary["average_duration_ms"], 4925)
        self.assertEqual(summary["maximum_duration_ms"], 9000)

    def test_get_provider_summary_returns_zero_counts_for_empty_provider(self):
        unused_provider = PaymentProvider.objects.create(
            name="Empty Summary Provider",
            code="empty-summary-provider",
        )

        summary = PaymentProviderIntegrationLogSelector.get_provider_summary(
            unused_provider
        )

        self.assertEqual(summary["total"], 0)
        self.assertEqual(summary["active"], 0)
        self.assertEqual(summary["inactive"], 0)
        self.assertEqual(summary["retries"], None)
        self.assertIsNone(summary["average_duration_ms"])
        self.assertIsNone(summary["maximum_duration_ms"])

    def test_get_global_summary_includes_all_providers(self):
        summary = PaymentProviderIntegrationLogSelector.get_global_summary()

        self.assertEqual(summary["total"], 8)
        self.assertEqual(summary["active"], 7)
        self.assertEqual(summary["inactive"], 1)
        self.assertEqual(summary["sensitive"], 1)
        self.assertEqual(summary["successful"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["partial"], 1)
        self.assertEqual(summary["pending"], 2)
        self.assertEqual(summary["in_progress"], 1)
        self.assertEqual(summary["retries"], 10)
        self.assertEqual(summary["maximum_duration_ms"], 9000)