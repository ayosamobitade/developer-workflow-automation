from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_integration_log_factory import (
    PaymentProviderIntegrationLogFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderIntegrationLog:
    @pytest.fixture(autouse=True)
    def setup_provider(self):
        self.provider = PaymentProviderFactory()

    def test_factory_creates_valid_integration_log(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)

        assert log.pk is not None
        assert isinstance(log.id, type(log.pk))
        assert log.provider == self.provider
        assert log.status == PaymentProviderIntegrationLog.Status.PENDING
        assert log.environment == PaymentProviderIntegrationLog.Environment.UNKNOWN
        assert log.severity == PaymentProviderIntegrationLog.Severity.INFO
        assert log.trigger_type == PaymentProviderIntegrationLog.TriggerType.MANUAL
        assert log.is_active is True
        assert log.is_sensitive is False

    def test_uuid_primary_key_is_generated(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)

        assert log.id is not None
        assert str(log.id)

    def test_provider_relationship_uses_expected_related_name(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)

        assert log in self.provider.integration_logs.all()

    def test_string_representation_uses_name_when_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            name="Connection Test",
        )

        assert str(log) == (
            f"{self.provider.pk}: Connection Test ({log.status})"
        )

    def test_string_representation_falls_back_to_event_type_display(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            name="",
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
        )

        assert str(log) == (
            f"{self.provider.pk}: {log.get_event_type_display()} ({log.status})"
        )

    def test_model_ordering_is_newest_first(self):
        older = PaymentProviderIntegrationLogFactory(provider=self.provider)
        newer = PaymentProviderIntegrationLogFactory(provider=self.provider)

        records = list(PaymentProviderIntegrationLog.objects.filter(
            provider=self.provider
        ))

        assert records.index(newer) < records.index(older)

    def test_default_json_fields_are_independent(self):
        first = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            request_data={},
            response_data={},
            context={},
            metadata={},
        )
        second = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            request_data={},
            response_data={},
            context={},
            metadata={},
        )

        first.request_data["first"] = True
        first.save()

        second.refresh_from_db()

        assert second.request_data == {}

    @pytest.mark.parametrize(
        "field_name",
        [
            "reference",
            "correlation_id",
            "operation",
            "name",
            "description",
            "message",
            "error_code",
            "error_message",
            "initiated_by",
            "source",
        ],
    )
    def test_save_strips_whitespace_from_text_fields(self, field_name):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            **{field_name: "  normalized value  "},
        )

        assert getattr(log, field_name) == "normalized value"

        log.refresh_from_db()

        assert getattr(log, field_name) == "normalized value"

    @pytest.mark.parametrize(
        "field_name",
        ["request_data", "response_data", "context", "metadata"],
    )
    def test_clean_normalizes_none_json_fields_to_empty_dict(self, field_name):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            **{field_name: None},
        )

        log.full_clean()

        assert getattr(log, field_name) == {}

    @pytest.mark.parametrize(
        "field_name",
        ["request_data", "response_data", "context", "metadata"],
    )
    def test_clean_rejects_non_dictionary_json_fields(self, field_name):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            **{field_name: ["invalid", "value"]},
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "event_type",
        PaymentProviderIntegrationLog.EventType.values,
    )
    def test_all_event_types_are_valid(self, event_type):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            event_type=event_type,
        )

        assert log.event_type == event_type

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderIntegrationLog.Status.PENDING,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            PaymentProviderIntegrationLog.Status.CANCELLED,
            PaymentProviderIntegrationLog.Status.SKIPPED,
        ],
    )
    def test_nonterminal_statuses_can_be_saved_without_completion_time(
        self,
        status,
    ):
        started_at = (
            timezone.now()
            if status == PaymentProviderIntegrationLog.Status.IN_PROGRESS
            else None
        )
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=status,
            started_at=started_at,
            completed_at=None,
        )

        assert log.status == status
        assert log.completed_at is None

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderIntegrationLog.Status.SUCCESS,
            PaymentProviderIntegrationLog.Status.FAILED,
            PaymentProviderIntegrationLog.Status.PARTIAL,
        ],
    )
    def test_completed_status_requires_completion_time(self, status):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=status,
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_in_progress_status_requires_start_time(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_completed_time_cannot_precede_started_time(self):
        started_at = timezone.now()
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_success_status_cannot_have_error_code(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_code="UNEXPECTED_ERROR",
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert "error_code" in exc_info.value.message_dict

    def test_success_status_cannot_have_error_message(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_message="Unexpected failure details",
        )

        with pytest.raises(ValidationError) as exc_info:
            log.full_clean()

        assert "error_message" in exc_info.value.message_dict

    def test_success_status_allows_empty_error_fields(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=timezone.now() - timedelta(seconds=5),
            completed_at=timezone.now(),
            error_code="",
            error_message="",
        )

        assert log.status == PaymentProviderIntegrationLog.Status.SUCCESS

    def test_failed_status_can_have_error_details(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            started_at=timezone.now() - timedelta(seconds=5),
            completed_at=timezone.now(),
            error_code="PROVIDER_TIMEOUT",
            error_message="The provider did not respond.",
        )

        assert log.error_code == "PROVIDER_TIMEOUT"
        assert log.error_message == "The provider did not respond."

    def test_positive_duration_and_retry_count_are_persisted(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            duration_ms=1250,
            retry_count=4,
        )

        assert log.duration_ms == 1250
        assert log.retry_count == 4

    def test_negative_duration_is_rejected(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            duration_ms=-1,
        )

        with pytest.raises(ValidationError):
            log.full_clean()

    def test_negative_retry_count_is_rejected(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            retry_count=-1,
        )

        with pytest.raises(ValidationError):
            log.full_clean()

    def test_successful_status_requires_completion_time_at_database_level(self):
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=None,
        )

        with pytest.raises(ValidationError):
            log.save()

    def test_database_completion_period_constraint(self):
        started_at = timezone.now()
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError):
            log.save()

    def test_is_completed_is_false_without_completion_time(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            completed_at=None,
        )

        assert log.is_completed is False

    def test_is_completed_is_true_with_completion_time(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=timezone.now(),
        )

        assert log.is_completed is True

    def test_is_successful_reflects_success_status(self):
        successful = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=timezone.now(),
        )
        unsuccessful = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            completed_at=timezone.now(),
            error_code="FAILED",
        )

        assert successful.is_successful is True
        assert unsuccessful.is_successful is False

    def test_is_failed_reflects_failed_status(self):
        failed = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            completed_at=timezone.now(),
        )
        pending = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.PENDING,
        )

        assert failed.is_failed is True
        assert pending.is_failed is False

    def test_is_in_progress_reflects_in_progress_status(self):
        in_progress = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )
        pending = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.PENDING,
        )

        assert in_progress.is_in_progress is True
        assert pending.is_in_progress is False

    @pytest.mark.parametrize(
        "severity",
        [
            PaymentProviderIntegrationLog.Severity.WARNING,
            PaymentProviderIntegrationLog.Severity.ERROR,
            PaymentProviderIntegrationLog.Severity.CRITICAL,
        ],
    )
    def test_requires_attention_for_attention_severities(self, severity):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            severity=severity,
        )

        assert log.requires_attention is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderIntegrationLog.Status.FAILED,
            PaymentProviderIntegrationLog.Status.PARTIAL,
        ],
    )
    def test_requires_attention_for_failed_or_partial_status(self, status):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=status,
            completed_at=timezone.now(),
        )

        assert log.requires_attention is True

    def test_debug_and_info_pending_records_do_not_require_attention(self):
        debug_log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            severity=PaymentProviderIntegrationLog.Severity.DEBUG,
        )
        info_log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            severity=PaymentProviderIntegrationLog.Severity.INFO,
        )

        assert debug_log.requires_attention is False
        assert info_log.requires_attention is False

    def test_duration_seconds_uses_duration_ms_when_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            duration_ms=2500,
        )

        assert log.duration_seconds == 2.5

    def test_duration_seconds_returns_none_without_duration_or_start_time(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            duration_ms=None,
            started_at=None,
            completed_at=None,
        )

        assert log.duration_seconds is None

    def test_duration_seconds_uses_completed_time_when_available(self):
        started_at = timezone.now() - timedelta(seconds=12)
        completed_at = started_at + timedelta(seconds=8)
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            duration_ms=None,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert log.duration_seconds == 8

    def test_duration_seconds_uses_current_time_for_uncompleted_activity(self):
        started_at = timezone.now() - timedelta(seconds=10)
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            duration_ms=None,
            started_at=started_at,
            completed_at=None,
        )

        assert log.duration_seconds >= 9

    def test_duration_seconds_never_returns_negative_value(self):
        started_at = timezone.now() + timedelta(seconds=10)
        log = PaymentProviderIntegrationLogFactory.build(
            provider=self.provider,
            duration_ms=None,
            started_at=started_at,
            completed_at=started_at,
        )

        assert log.duration_seconds == 0

    def test_is_long_running_is_false_without_start_time(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            started_at=None,
            completed_at=None,
        )

        assert log.is_long_running is False

    def test_is_long_running_is_false_when_completed(self):
        started_at = timezone.now() - timedelta(minutes=10)
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            started_at=started_at,
            completed_at=timezone.now(),
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
        )

        assert log.is_long_running is False

    def test_is_long_running_is_false_for_activity_under_five_minutes(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=timezone.now() - timedelta(minutes=4),
            completed_at=None,
        )

        assert log.is_long_running is False

    def test_is_long_running_is_true_after_five_minutes(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=timezone.now() - timedelta(minutes=6),
            completed_at=None,
        )

        assert log.is_long_running is True

    def test_sensitive_flag_is_persisted(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            is_sensitive=True,
        )

        log.refresh_from_db()

        assert log.is_sensitive is True

    def test_active_flag_is_persisted(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            is_active=False,
        )

        log.refresh_from_db()

        assert log.is_active is False

    def test_all_json_fields_accept_nested_dictionaries(self):
        payload = {
            "request": {
                "headers": {"content_type": "application/json"},
                "body": {"amount": 5000},
            }
        }
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            request_data=payload,
            response_data={"result": {"success": True}},
            context={"organization": {"id": "org-123"}},
            metadata={"integration": {"version": "2.0"}},
        )

        log.refresh_from_db()

        assert log.request_data == payload
        assert log.response_data == {"result": {"success": True}}
        assert log.context == {"organization": {"id": "org-123"}}
        assert log.metadata == {"integration": {"version": "2.0"}}

    def test_created_and_updated_timestamps_are_populated(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)

        assert log.created_at is not None
        assert log.updated_at is not None

    def test_update_refreshes_updated_at(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)
        original_updated_at = log.updated_at

        log.name = "Updated integration event"
        log.save()
        log.refresh_from_db()

        assert log.name == "Updated integration event"
        assert log.updated_at >= original_updated_at

    def test_deleting_provider_cascades_to_integration_logs(self):
        provider = PaymentProviderFactory()
        log = PaymentProviderIntegrationLogFactory(provider=provider)
        log_id = log.pk

        provider.delete()

        assert not PaymentProviderIntegrationLog.objects.filter(
            pk=log_id
        ).exists()

    def test_deleting_log_does_not_delete_provider(self):
        log = PaymentProviderIntegrationLogFactory(provider=self.provider)

        log.delete()

        assert self.provider.__class__.objects.filter(
            pk=self.provider.pk
        ).exists()

    def test_database_check_constraint_rejects_success_without_completion(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=timezone.now(),
        )
        log_id = log.pk

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderIntegrationLog.objects.filter(
                    pk=log_id
                ).update(completed_at=None)

    def test_database_check_constraint_rejects_completion_before_start(self):
        started_at = timezone.now()
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=started_at,
            completed_at=started_at + timedelta(seconds=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderIntegrationLog.objects.filter(
                    pk=log.pk
                ).update(completed_at=started_at - timedelta(seconds=1))

    def test_database_allows_pending_record_without_completion(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.PENDING,
            started_at=None,
            completed_at=None,
        )

        assert PaymentProviderIntegrationLog.objects.filter(
            pk=log.pk,
            completed_at__isnull=True,
        ).exists()

    def test_database_allows_cancelled_record_without_completion(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.CANCELLED,
            completed_at=None,
        )

        assert log.status == PaymentProviderIntegrationLog.Status.CANCELLED
        assert log.completed_at is None

    def test_database_allows_skipped_record_without_completion(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.SKIPPED,
            completed_at=None,
        )

        assert log.status == PaymentProviderIntegrationLog.Status.SKIPPED
        assert log.completed_at is None

    def test_event_type_display_labels_are_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
        )

        assert log.get_event_type_display() == "Integration Started"

    def test_status_display_labels_are_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        assert log.get_status_display() == "In Progress"

    def test_environment_display_labels_are_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
        )

        assert log.get_environment_display() == "Live"

    def test_severity_display_labels_are_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            severity=PaymentProviderIntegrationLog.Severity.CRITICAL,
        )

        assert log.get_severity_display() == "Critical"

    def test_trigger_type_display_labels_are_available(self):
        log = PaymentProviderIntegrationLogFactory(
            provider=self.provider,
            trigger_type=PaymentProviderIntegrationLog.TriggerType.SCHEDULED,
        )

        assert log.get_trigger_type_display() == "Scheduled"