from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.provider.models.payment_provider import PaymentProvider
from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_integration_log_selector import (
    PaymentProviderIntegrationLogSelector,
)
from core.finance.payment_providers.services.provider_audit.payment_provider_integration_log_service import (
    PaymentProviderIntegrationLogService,
)


class PaymentProviderIntegrationLogServiceTests(TestCase):
    """Tests for payment provider integration log business operations."""

    @classmethod
    def setUpTestData(cls):
        cls.provider = PaymentProvider.objects.create(
            name="Test Payment Provider",
            code="test-provider",
        )
        cls.other_provider = PaymentProvider.objects.create(
            name="Other Payment Provider",
            code="other-provider",
        )

    def setUp(self):
        self.selector_queryset_patcher = patch.object(
            PaymentProviderIntegrationLogSelector,
            "get_queryset",
            return_value=PaymentProviderIntegrationLog.objects.select_related(
                "provider"
            ),
        )
        self.selector_queryset_patcher.start()
        self.addCleanup(self.selector_queryset_patcher.stop)

    def create_log(self, **overrides):
        now = timezone.now()
        data = {
            "provider": self.provider,
            "event_type": PaymentProviderIntegrationLog.EventType.API_TEST,
            "status": PaymentProviderIntegrationLog.Status.PENDING,
            "environment": PaymentProviderIntegrationLog.Environment.TEST,
            "severity": PaymentProviderIntegrationLog.Severity.INFO,
            "trigger_type": PaymentProviderIntegrationLog.TriggerType.MANUAL,
            "reference": "REF-001",
            "correlation_id": "CORR-001",
            "operation": "Validate API credentials",
            "name": "API credentials test",
            "description": "Test payment provider API credentials.",
            "message": "Integration test created.",
            "request_data": {"endpoint": "/api/test"},
            "response_data": {},
            "context": {"source_context": "unit-test"},
            "error_code": "",
            "error_message": "",
            "initiated_by": "test-user",
            "source": "test-suite",
            "duration_ms": None,
            "retry_count": 0,
            "started_at": None,
            "completed_at": None,
            "is_active": True,
            "is_sensitive": False,
            "metadata": {"test": True},
        }
        data.update(overrides)
        return PaymentProviderIntegrationLog.objects.create(**data)

    def create_in_progress_log(self, **overrides):
        data = {
            "status": PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            "started_at": timezone.now() - timedelta(seconds=5),
        }
        data.update(overrides)
        return self.create_log(**data)

    def create_failed_log(self, **overrides):
        data = {
            "status": PaymentProviderIntegrationLog.Status.FAILED,
            "started_at": timezone.now() - timedelta(seconds=10),
            "completed_at": timezone.now(),
            "error_code": "API_ERROR",
            "error_message": "The provider API request failed.",
            "severity": PaymentProviderIntegrationLog.Severity.ERROR,
        }
        data.update(overrides)
        return self.create_log(**data)

    def test_create_log_persists_all_supplied_fields(self):
        log = PaymentProviderIntegrationLogService.create_log(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.CONNECTION_ESTABLISHED,
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
            severity=PaymentProviderIntegrationLog.Severity.INFO,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
            reference="  REF-CREATE  ",
            correlation_id=" CORR-CREATE ",
            operation=" Establish connection ",
            name=" Connection established ",
            request_data={"host": "provider.example"},
            context={"attempt": 1},
            metadata={"origin": "test"},
        )

        self.assertIsNotNone(log.pk)
        self.assertEqual(log.provider, self.provider)
        self.assertEqual(
            log.event_type,
            PaymentProviderIntegrationLog.EventType.CONNECTION_ESTABLISHED,
        )
        self.assertEqual(log.environment, PaymentProviderIntegrationLog.Environment.LIVE)
        self.assertEqual(log.reference, "REF-CREATE")
        self.assertEqual(log.correlation_id, "CORR-CREATE")
        self.assertEqual(log.operation, "Establish connection")
        self.assertEqual(log.name, "Connection established")
        self.assertEqual(log.request_data, {"host": "provider.example"})
        self.assertEqual(log.context, {"attempt": 1})
        self.assertEqual(log.metadata, {"origin": "test"})

    def test_create_log_rejects_missing_provider(self):
        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.create_log(
                provider=None,
                event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            )

    def test_create_log_rejects_unsupported_fields(self):
        with self.assertRaises(ValidationError) as context:
            PaymentProviderIntegrationLogService.create_log(
                provider=self.provider,
                event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
                unknown_field="not allowed",
            )

        self.assertIn("unknown_field", context.exception.message_dict)

    def test_create_log_validates_model_data(self):
        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.create_log(
                provider=self.provider,
                event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
                status=PaymentProviderIntegrationLog.Status.SUCCESS,
            )

    def test_update_log_updates_supported_fields(self):
        log = self.create_log()

        updated = PaymentProviderIntegrationLogService.update_log(
            log,
            name="Updated integration name",
            message="Updated message",
            retry_count=2,
            metadata={"updated": True},
        )

        self.assertEqual(updated.pk, log.pk)
        self.assertEqual(updated.name, "Updated integration name")
        self.assertEqual(updated.message, "Updated message")
        self.assertEqual(updated.retry_count, 2)
        self.assertEqual(updated.metadata, {"updated": True})

    def test_update_log_accepts_log_primary_key(self):
        log = self.create_log()

        updated = PaymentProviderIntegrationLogService.update_log(
            log.pk,
            message="Updated using primary key",
        )

        self.assertEqual(updated.pk, log.pk)
        self.assertEqual(updated.message, "Updated using primary key")

    def test_update_log_rejects_unsupported_fields(self):
        log = self.create_log()

        with self.assertRaises(ValidationError) as context:
            PaymentProviderIntegrationLogService.update_log(
                log,
                provider=self.other_provider,
            )

        self.assertIn("provider", context.exception.message_dict)

    def test_update_log_validates_model_constraints(self):
        log = self.create_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.update_log(
                log,
                status=PaymentProviderIntegrationLog.Status.SUCCESS,
                completed_at=None,
            )

    def test_update_log_by_id_updates_existing_record(self):
        log = self.create_log()

        updated = PaymentProviderIntegrationLogService.update_log_by_id(
            log.pk,
            message="Updated through ID",
        )

        self.assertIsNotNone(updated)
        self.assertEqual(updated.message, "Updated through ID")

    def test_update_log_by_id_returns_none_for_missing_record(self):
        result = PaymentProviderIntegrationLogService.update_log_by_id(
            "00000000-0000-0000-0000-000000000001",
            message="No record",
        )

        self.assertIsNone(result)

    def test_delete_log_deletes_record(self):
        log = self.create_log()
        log_id = log.pk

        result = PaymentProviderIntegrationLogService.delete_log(log)

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderIntegrationLog.objects.filter(pk=log_id).exists()
        )

    def test_delete_log_accepts_primary_key(self):
        log = self.create_log()

        result = PaymentProviderIntegrationLogService.delete_log(log.pk)

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderIntegrationLog.objects.filter(pk=log.pk).exists()
        )

    def test_delete_log_by_id_deletes_existing_record(self):
        log = self.create_log()

        result = PaymentProviderIntegrationLogService.delete_log_by_id(log.pk)

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderIntegrationLog.objects.filter(pk=log.pk).exists()
        )

    def test_delete_log_by_id_returns_false_for_missing_record(self):
        result = PaymentProviderIntegrationLogService.delete_log_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertFalse(result)

    def test_resolve_log_rejects_unsaved_instance(self):
        log = PaymentProviderIntegrationLog(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
        )

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.update_log(
                log,
                message="Cannot update an unsaved log",
            )

    def test_resolve_log_rejects_unknown_primary_key(self):
        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.update_log(
                "00000000-0000-0000-0000-000000000001",
                message="Missing record",
            )

    def test_get_log_delegates_to_selector(self):
        log = self.create_log()

        result = PaymentProviderIntegrationLogService.get_log(log.pk)

        self.assertEqual(result.pk, log.pk)

    def test_get_log_by_reference_returns_matching_log(self):
        log = self.create_log(reference="REF-LOOKUP")

        result = PaymentProviderIntegrationLogService.get_log_by_reference(
            "REF-LOOKUP"
        )

        self.assertEqual(result.pk, log.pk)

    def test_get_provider_log_by_reference_scopes_to_provider(self):
        self.create_log(
            provider=self.provider,
            reference="SHARED-REF",
        )
        other_log = self.create_log(
            provider=self.other_provider,
            reference="SHARED-REF",
        )

        result = PaymentProviderIntegrationLogService.get_provider_log_by_reference(
            self.other_provider,
            "SHARED-REF",
        )

        self.assertEqual(result.pk, other_log.pk)

    def test_get_logs_returns_queryset(self):
        log = self.create_log()

        result = PaymentProviderIntegrationLogService.get_logs()

        self.assertIn(log, result)

    def test_get_provider_logs_scopes_records_to_provider(self):
        provider_log = self.create_log(provider=self.provider)
        self.create_log(provider=self.other_provider)

        result = PaymentProviderIntegrationLogService.get_provider_logs(
            self.provider
        )

        self.assertEqual(list(result), [provider_log])

    def test_get_latest_provider_log_returns_latest_record(self):
        older = self.create_log(reference="OLDER")
        newer = self.create_log(reference="NEWER")

        PaymentProviderIntegrationLog.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        result = PaymentProviderIntegrationLogService.get_latest_provider_log(
            self.provider
        )

        self.assertEqual(result.pk, newer.pk)

    def test_filter_logs_applies_multiple_filters(self):
        matching = self.create_log(
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            environment=PaymentProviderIntegrationLog.Environment.TEST,
            source="integration-worker",
            retry_count=2,
            duration_ms=2500,
        )
        self.create_log(
            event_type=PaymentProviderIntegrationLog.EventType.OTHER,
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
            source="admin",
            retry_count=0,
            duration_ms=100,
        )

        result = PaymentProviderIntegrationLogService.filter_logs(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            environment=PaymentProviderIntegrationLog.Environment.TEST,
            source="worker",
            retry_min=1,
            duration_min=1000,
        )

        self.assertEqual(list(result), [matching])

    def test_search_logs_finds_matching_message(self):
        matching = self.create_log(
            message="Authentication handshake completed successfully."
        )
        self.create_log(message="Unrelated configuration event.")

        result = PaymentProviderIntegrationLogService.search_logs(
            "handshake"
        )

        self.assertEqual(list(result), [matching])

    def test_start_integration_creates_in_progress_log(self):
        before = timezone.now()

        log = PaymentProviderIntegrationLogService.start_integration(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
            operation="Connect provider",
            name="Provider connection",
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
            reference="START-001",
            correlation_id="START-CORR-001",
            initiated_by="integration-worker",
            source="payment-service",
            request_data={"action": "connect"},
            context={"region": "test"},
            metadata={"version": 1},
            is_sensitive=True,
        )

        self.assertEqual(
            log.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )
        self.assertGreaterEqual(log.started_at, before)
        self.assertIsNone(log.completed_at)
        self.assertEqual(log.provider, self.provider)
        self.assertEqual(log.operation, "Connect provider")
        self.assertEqual(log.environment, PaymentProviderIntegrationLog.Environment.LIVE)
        self.assertEqual(log.trigger_type, PaymentProviderIntegrationLog.TriggerType.AUTOMATIC)
        self.assertEqual(log.request_data, {"action": "connect"})
        self.assertEqual(log.context, {"region": "test"})
        self.assertEqual(log.metadata, {"version": 1})
        self.assertTrue(log.is_sensitive)

    def test_start_integration_uses_empty_dictionaries_for_none_values(self):
        log = PaymentProviderIntegrationLogService.start_integration(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            request_data=None,
            context=None,
            metadata=None,
        )

        self.assertEqual(log.request_data, {})
        self.assertEqual(log.context, {})
        self.assertEqual(log.metadata, {})

    def test_complete_integration_marks_log_successful(self):
        log = self.create_in_progress_log(
            context={"existing": True},
            metadata={"existing": "value"},
        )

        completed = PaymentProviderIntegrationLogService.complete_integration(
            log,
            response_data={"status": "connected"},
            message="Connection successful",
            context={"new": True},
            metadata={"version": 2},
        )

        self.assertEqual(
            completed.status,
            PaymentProviderIntegrationLog.Status.SUCCESS,
        )
        self.assertIsNotNone(completed.completed_at)
        self.assertEqual(
            completed.response_data,
            {"status": "connected"},
        )
        self.assertEqual(completed.message, "Connection successful")
        self.assertEqual(
            completed.context,
            {"existing": True, "new": True},
        )
        self.assertEqual(
            completed.metadata,
            {"existing": "value", "version": 2},
        )
        self.assertGreaterEqual(completed.duration_ms, 0)
        self.assertEqual(completed.error_code, "")
        self.assertEqual(completed.error_message, "")

    def test_complete_integration_uses_explicit_duration(self):
        log = self.create_in_progress_log()

        completed = PaymentProviderIntegrationLogService.complete_integration(
            log,
            duration_ms=1250,
        )

        self.assertEqual(completed.duration_ms, 1250)

    def test_complete_integration_can_resolve_log_by_id(self):
        log = self.create_in_progress_log()

        completed = PaymentProviderIntegrationLogService.complete_integration(
            log.pk
        )

        self.assertEqual(
            completed.status,
            PaymentProviderIntegrationLog.Status.SUCCESS,
        )

    def test_complete_integration_rejects_invalid_state(self):
        log = self.create_failed_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.complete_integration(log)

    def test_fail_integration_records_error_details(self):
        log = self.create_in_progress_log(
            context={"existing": True},
            metadata={"existing": 1},
        )

        failed = PaymentProviderIntegrationLogService.fail_integration(
            log,
            error_code="AUTH_FAILED",
            error_message="Provider rejected credentials.",
            message="Authentication failed",
            response_data={"code": 401},
            context={"attempt": 2},
            metadata={"failure": True},
        )

        self.assertEqual(
            failed.status,
            PaymentProviderIntegrationLog.Status.FAILED,
        )
        self.assertIsNotNone(failed.completed_at)
        self.assertEqual(failed.error_code, "AUTH_FAILED")
        self.assertEqual(
            failed.error_message,
            "Provider rejected credentials.",
        )
        self.assertEqual(failed.message, "Authentication failed")
        self.assertEqual(failed.response_data, {"code": 401})
        self.assertEqual(
            failed.context,
            {"existing": True, "attempt": 2},
        )
        self.assertEqual(
            failed.metadata,
            {"existing": 1, "failure": True},
        )
        self.assertEqual(
            failed.severity,
            PaymentProviderIntegrationLog.Severity.ERROR,
        )
        self.assertGreaterEqual(failed.duration_ms, 0)

    def test_fail_integration_accepts_explicit_severity_and_duration(self):
        log = self.create_in_progress_log()

        failed = PaymentProviderIntegrationLogService.fail_integration(
            log,
            severity=PaymentProviderIntegrationLog.Severity.CRITICAL,
            duration_ms=4500,
        )

        self.assertEqual(
            failed.severity,
            PaymentProviderIntegrationLog.Severity.CRITICAL,
        )
        self.assertEqual(failed.duration_ms, 4500)

    def test_fail_integration_rejects_invalid_state(self):
        log = self.create_failed_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.fail_integration(log)

    def test_mark_partial_sets_partial_status_and_warning_severity(self):
        log = self.create_in_progress_log()

        partial = PaymentProviderIntegrationLogService.mark_partial(
            log,
            message="Some synchronization records were skipped.",
            error_code="PARTIAL_SYNC",
            error_message="Three records could not be synchronized.",
            response_data={"processed": 7, "skipped": 3},
            duration_ms=3000,
        )

        self.assertEqual(
            partial.status,
            PaymentProviderIntegrationLog.Status.PARTIAL,
        )
        self.assertEqual(
            partial.severity,
            PaymentProviderIntegrationLog.Severity.WARNING,
        )
        self.assertIsNotNone(partial.completed_at)
        self.assertEqual(partial.message, "Some synchronization records were skipped.")
        self.assertEqual(partial.error_code, "PARTIAL_SYNC")
        self.assertEqual(partial.duration_ms, 3000)
        self.assertEqual(
            partial.response_data,
            {"processed": 7, "skipped": 3},
        )

    def test_mark_partial_rejects_invalid_state(self):
        log = self.create_failed_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.mark_partial(log)

    def test_cancel_integration_sets_cancelled_status(self):
        log = self.create_in_progress_log()

        cancelled = PaymentProviderIntegrationLogService.cancel_integration(
            log,
            message="Cancelled by operator",
        )

        self.assertEqual(
            cancelled.status,
            PaymentProviderIntegrationLog.Status.CANCELLED,
        )
        self.assertIsNotNone(cancelled.completed_at)
        self.assertEqual(cancelled.message, "Cancelled by operator")
        self.assertGreaterEqual(cancelled.duration_ms, 0)

    def test_cancel_integration_accepts_primary_key(self):
        log = self.create_in_progress_log()

        cancelled = PaymentProviderIntegrationLogService.cancel_integration(
            log.pk
        )

        self.assertEqual(
            cancelled.status,
            PaymentProviderIntegrationLog.Status.CANCELLED,
        )

    def test_cancel_integration_rejects_terminal_state(self):
        log = self.create_failed_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.cancel_integration(log)

    def test_skip_integration_sets_skipped_status(self):
        log = self.create_log()

        skipped = PaymentProviderIntegrationLogService.skip_integration(
            log,
            message="Skipped because provider is disabled.",
        )

        self.assertEqual(
            skipped.status,
            PaymentProviderIntegrationLog.Status.SKIPPED,
        )
        self.assertIsNotNone(skipped.completed_at)
        self.assertEqual(
            skipped.message,
            "Skipped because provider is disabled.",
        )

    def test_skip_integration_rejects_terminal_state(self):
        log = self.create_failed_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.skip_integration(log)

    def test_retry_integration_resets_failed_log(self):
        log = self.create_failed_log(
            retry_count=2,
            duration_ms=5000,
        )

        retried = PaymentProviderIntegrationLogService.retry_integration(
            log,
            initiated_by="retry-worker",
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
            message="Retrying provider connection",
            request_data={"attempt": 3},
        )

        self.assertEqual(
            retried.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )
        self.assertEqual(retried.retry_count, 3)
        self.assertEqual(
            retried.trigger_type,
            PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
        )
        self.assertEqual(retried.initiated_by, "retry-worker")
        self.assertEqual(retried.message, "Retrying provider connection")
        self.assertEqual(retried.request_data, {"attempt": 3})
        self.assertIsNotNone(retried.started_at)
        self.assertIsNone(retried.completed_at)
        self.assertIsNone(retried.duration_ms)
        self.assertEqual(retried.error_code, "")
        self.assertEqual(retried.error_message, "")

    def test_retry_integration_accepts_partial_status(self):
        log = self.create_log(
            status=PaymentProviderIntegrationLog.Status.PARTIAL,
            started_at=timezone.now() - timedelta(seconds=3),
            completed_at=timezone.now(),
        )

        retried = PaymentProviderIntegrationLogService.retry_integration(log)

        self.assertEqual(
            retried.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )
        self.assertEqual(retried.retry_count, 1)

    def test_retry_integration_accepts_cancelled_status(self):
        log = self.create_log(
            status=PaymentProviderIntegrationLog.Status.CANCELLED,
            completed_at=timezone.now(),
        )

        retried = PaymentProviderIntegrationLogService.retry_integration(log)

        self.assertEqual(
            retried.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )

    def test_retry_integration_accepts_skipped_status(self):
        log = self.create_log(
            status=PaymentProviderIntegrationLog.Status.SKIPPED,
            completed_at=timezone.now(),
        )

        retried = PaymentProviderIntegrationLogService.retry_integration(log)

        self.assertEqual(
            retried.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )

    def test_retry_integration_rejects_pending_log(self):
        log = self.create_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.retry_integration(log)

    def test_retry_integration_rejects_in_progress_log(self):
        log = self.create_in_progress_log()

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.retry_integration(log)

    def test_retry_integration_rejects_successful_log(self):
        log = self.create_log(
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService.retry_integration(log)

    def test_record_event_creates_successful_event_with_completion_time(self):
        before = timezone.now()

        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.AUTHENTICATION_SUCCEEDED,
            message="Provider authentication succeeded.",
        )

        self.assertEqual(
            log.status,
            PaymentProviderIntegrationLog.Status.SUCCESS,
        )
        self.assertGreaterEqual(log.completed_at, before)
        self.assertEqual(
            log.trigger_type,
            PaymentProviderIntegrationLog.TriggerType.SYSTEM,
        )

    def test_record_event_creates_failed_event_with_completion_time(self):
        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.AUTHENTICATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            error_code="INVALID_CREDENTIALS",
            error_message="Invalid provider credentials.",
        )

        self.assertEqual(
            log.status,
            PaymentProviderIntegrationLog.Status.FAILED,
        )
        self.assertIsNotNone(log.completed_at)
        self.assertEqual(log.error_code, "INVALID_CREDENTIALS")

    def test_record_event_creates_partial_event_with_completion_time(self):
        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.SYNCHRONIZATION_COMPLETED,
            status=PaymentProviderIntegrationLog.Status.PARTIAL,
        )

        self.assertEqual(
            log.status,
            PaymentProviderIntegrationLog.Status.PARTIAL,
        )
        self.assertIsNotNone(log.completed_at)

    def test_record_event_creates_in_progress_event_with_start_time(self):
        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.DEPLOYMENT_STARTED,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )

        self.assertEqual(
            log.status,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        )
        self.assertIsNotNone(log.started_at)
        self.assertIsNone(log.completed_at)

    def test_record_event_preserves_explicit_completion_time(self):
        completed_at = timezone.now() - timedelta(minutes=1)

        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            completed_at=completed_at,
        )

        self.assertEqual(log.completed_at, completed_at)

    def test_record_event_preserves_explicit_start_time(self):
        started_at = timezone.now() - timedelta(minutes=1)

        log = PaymentProviderIntegrationLogService.record_event(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=started_at,
        )

        self.assertEqual(log.started_at, started_at)

    def test_deactivate_log_sets_inactive(self):
        log = self.create_log()

        updated = PaymentProviderIntegrationLogService.deactivate_log(log)

        self.assertFalse(updated.is_active)

    def test_activate_log_sets_active(self):
        log = self.create_log(is_active=False)

        updated = PaymentProviderIntegrationLogService.activate_log(log)

        self.assertTrue(updated.is_active)

    def test_mark_sensitive_sets_sensitive_flag(self):
        log = self.create_log()

        updated = PaymentProviderIntegrationLogService.mark_sensitive(log)

        self.assertTrue(updated.is_sensitive)

    def test_mark_non_sensitive_clears_sensitive_flag(self):
        log = self.create_log(is_sensitive=True)

        updated = PaymentProviderIntegrationLogService.mark_non_sensitive(log)

        self.assertFalse(updated.is_sensitive)

    def test_get_logs_requiring_attention_returns_warning_and_failed_logs(self):
        warning_log = self.create_log(
            severity=PaymentProviderIntegrationLog.Severity.WARNING
        )
        failed_log = self.create_failed_log()
        self.create_log(
            severity=PaymentProviderIntegrationLog.Severity.INFO,
            status=PaymentProviderIntegrationLog.Status.PENDING,
        )

        result = PaymentProviderIntegrationLogService.get_logs_requiring_attention()

        self.assertCountEqual(result, [warning_log, failed_log])

    def test_get_logs_requiring_attention_can_filter_by_provider(self):
        provider_log = self.create_failed_log(provider=self.provider)
        self.create_failed_log(provider=self.other_provider)

        result = PaymentProviderIntegrationLogService.get_logs_requiring_attention(
            provider=self.provider
        )

        self.assertEqual(list(result), [provider_log])

    def test_get_provider_errors_returns_error_and_failed_records(self):
        error_log = self.create_log(
            error_code="CONNECTION_ERROR",
            error_message="Unable to connect.",
        )
        failed_log = self.create_failed_log()
        self.create_log()

        result = PaymentProviderIntegrationLogService.get_provider_errors(
            self.provider
        )

        self.assertCountEqual(result, [error_log, failed_log])

    def test_get_long_running_integrations_returns_only_unfinished_old_logs(self):
        now = timezone.now()
        old_log = self.create_in_progress_log(
            started_at=now - timedelta(minutes=15)
        )
        self.create_in_progress_log(
            started_at=now - timedelta(seconds=30)
        )
        self.create_log(
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=now - timedelta(minutes=15),
            completed_at=now - timedelta(minutes=10),
        )

        result = PaymentProviderIntegrationLogService.get_long_running_integrations(
            at=now,
            threshold_seconds=300,
        )

        self.assertEqual(list(result), [old_log])

    def test_get_long_running_integrations_can_filter_by_provider(self):
        now = timezone.now()
        provider_log = self.create_in_progress_log(
            started_at=now - timedelta(minutes=10),
        )
        self.create_in_progress_log(
            provider=self.other_provider,
            started_at=now - timedelta(minutes=10),
        )

        result = PaymentProviderIntegrationLogService.get_long_running_integrations(
            at=now,
            threshold_seconds=300,
            provider=self.provider,
        )

        self.assertEqual(list(result), [provider_log])

    def test_get_recent_logs_returns_records_after_timestamp(self):
        old_log = self.create_log(reference="OLD-LOG")
        recent_log = self.create_log(reference="RECENT-LOG")

        PaymentProviderIntegrationLog.objects.filter(pk=old_log.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )

        result = PaymentProviderIntegrationLogService.get_recent_logs(
            since=timezone.now() - timedelta(days=1)
        )

        self.assertEqual(list(result), [recent_log])

    def test_get_recent_logs_can_filter_by_provider(self):
        provider_log = self.create_log(provider=self.provider)
        self.create_log(provider=self.other_provider)

        result = PaymentProviderIntegrationLogService.get_recent_logs(
            since=timezone.now() - timedelta(days=1),
            provider=self.provider,
        )

        self.assertEqual(list(result), [provider_log])

    def test_get_provider_summary_returns_expected_statistics(self):
        self.create_log(
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=timezone.now(),
            duration_ms=1000,
            retry_count=1,
        )
        self.create_failed_log(
            duration_ms=3000,
            retry_count=2,
        )
        self.create_log(
            status=PaymentProviderIntegrationLog.Status.PENDING,
            is_sensitive=True,
            is_active=False,
            retry_count=1,
        )

        summary = PaymentProviderIntegrationLogService.get_provider_summary(
            self.provider
        )

        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["active"], 2)
        self.assertEqual(summary["inactive"], 1)
        self.assertEqual(summary["sensitive"], 1)
        self.assertEqual(summary["successful"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["retries"], 4)
        self.assertEqual(summary["average_duration_ms"], 2000)
        self.assertEqual(summary["maximum_duration_ms"], 3000)

    def test_get_global_summary_includes_all_providers(self):
        self.create_log(provider=self.provider)
        self.create_log(provider=self.other_provider)

        summary = PaymentProviderIntegrationLogService.get_global_summary()

        self.assertEqual(summary["total"], 2)

    def test_get_status_counts_returns_grouped_counts(self):
        self.create_log(status=PaymentProviderIntegrationLog.Status.PENDING)
        self.create_log(status=PaymentProviderIntegrationLog.Status.PENDING)
        self.create_failed_log()

        counts = {
            row["status"]: row["count"]
            for row in PaymentProviderIntegrationLogService.get_status_counts(
                provider=self.provider
            )
        }

        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Status.PENDING],
            2,
        )
        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Status.FAILED],
            1,
        )

    def test_get_event_type_counts_returns_grouped_counts(self):
        self.create_log(
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST
        )
        self.create_log(
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST
        )
        self.create_log(
            event_type=PaymentProviderIntegrationLog.EventType.OTHER
        )

        counts = {
            row["event_type"]: row["count"]
            for row in PaymentProviderIntegrationLogService.get_event_type_counts(
                provider=self.provider
            )
        }

        self.assertEqual(
            counts[PaymentProviderIntegrationLog.EventType.API_TEST],
            2,
        )
        self.assertEqual(
            counts[PaymentProviderIntegrationLog.EventType.OTHER],
            1,
        )

    def test_get_environment_counts_returns_grouped_counts(self):
        self.create_log(
            environment=PaymentProviderIntegrationLog.Environment.TEST
        )
        self.create_log(
            environment=PaymentProviderIntegrationLog.Environment.LIVE
        )

        counts = {
            row["environment"]: row["count"]
            for row in PaymentProviderIntegrationLogService.get_environment_counts(
                provider=self.provider
            )
        }

        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Environment.TEST],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Environment.LIVE],
            1,
        )

    def test_get_severity_counts_returns_grouped_counts(self):
        self.create_log(
            severity=PaymentProviderIntegrationLog.Severity.INFO
        )
        self.create_failed_log(
            severity=PaymentProviderIntegrationLog.Severity.ERROR
        )

        counts = {
            row["severity"]: row["count"]
            for row in PaymentProviderIntegrationLogService.get_severity_counts(
                provider=self.provider
            )
        }

        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Severity.INFO],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderIntegrationLog.Severity.ERROR],
            1,
        )

    def test_merge_dict_combines_values_without_mutating_existing_dict(self):
        existing = {"first": 1, "shared": "old"}
        updates = {"second": 2, "shared": "new"}

        result = PaymentProviderIntegrationLogService._merge_dict(
            existing,
            updates,
        )

        self.assertEqual(
            result,
            {"first": 1, "second": 2, "shared": "new"},
        )
        self.assertEqual(existing, {"first": 1, "shared": "old"})

    def test_merge_dict_rejects_non_dictionary_updates(self):
        with self.assertRaises(ValidationError):
            PaymentProviderIntegrationLogService._merge_dict(
                {"existing": True},
                ["not", "a", "dictionary"],
            )

    def test_merge_dict_handles_non_dictionary_existing_value(self):
        result = PaymentProviderIntegrationLogService._merge_dict(
            None,
            {"new": True},
        )

        self.assertEqual(result, {"new": True})

    def test_calculate_duration_returns_milliseconds(self):
        started_at = timezone.now()
        completed_at = started_at + timedelta(seconds=2, milliseconds=500)

        result = PaymentProviderIntegrationLogService._calculate_duration(
            started_at,
            completed_at,
        )

        self.assertEqual(result, 2500)

    def test_calculate_duration_returns_none_when_timestamp_missing(self):
        self.assertIsNone(
            PaymentProviderIntegrationLogService._calculate_duration(
                None,
                timezone.now(),
            )
        )
        self.assertIsNone(
            PaymentProviderIntegrationLogService._calculate_duration(
                timezone.now(),
                None,
            )
        )

    def test_calculate_duration_never_returns_negative_value(self):
        started_at = timezone.now()
        completed_at = started_at - timedelta(seconds=5)

        result = PaymentProviderIntegrationLogService._calculate_duration(
            started_at,
            completed_at,
        )

        self.assertEqual(result, 0)

    def test_mutable_fields_excludes_provider_and_primary_key(self):
        self.assertNotIn("provider", PaymentProviderIntegrationLogService.MUTABLE_FIELDS)
        self.assertNotIn("id", PaymentProviderIntegrationLogService.MUTABLE_FIELDS)
        self.assertIn("status", PaymentProviderIntegrationLogService.MUTABLE_FIELDS)
        self.assertIn("metadata", PaymentProviderIntegrationLogService.MUTABLE_FIELDS)