from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_log import (
    PaymentLinkNotificationLog,
)
from core.finance.payment_links.services.notifications import (
    payment_link_notification_log_service as service,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_log_factory import (
    PaymentLinkNotificationLogFactory,
)


pytestmark = pytest.mark.django_db


def create_log(**kwargs) -> PaymentLinkNotificationLog:
    defaults = {
        "event_type": "payment_link.paid",
        "channel": "email",
    }
    defaults.update(kwargs)
    return PaymentLinkNotificationLogFactory.create(**defaults)


class TestCreateLog:
    def test_creates_log_with_required_fields(self):
        configuration_id = create_log().configuration_id

        log = service.create_log(
            configuration_id=configuration_id,
            event_type="payment_link.expired",
            channel="sms",
        )

        assert log.pk is not None
        assert log.configuration_id == configuration_id
        assert log.event_type == "payment_link.expired"
        assert log.channel == "sms"
        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert log.attempt_type == PaymentLinkNotificationLog.AttemptType.INITIAL
        assert log.attempt_number == 1
        assert log.request_metadata == {}
        assert log.response_metadata == {}
        assert log.metadata == {}
        assert PaymentLinkNotificationLog.objects.filter(pk=log.pk).exists()

    def test_creates_log_with_all_supported_fields(self):
        configuration_id = create_log().configuration_id
        triggered_by_id = uuid4()
        scheduled_at = timezone.now() + timedelta(minutes=10)

        log = service.create_log(
            configuration_id=configuration_id,
            event_type="payment_link.paid",
            event_reference="payment-123",
            channel="whatsapp",
            attempt_type=PaymentLinkNotificationLog.AttemptType.RETRY,
            attempt_number=2,
            recipient="+2348000000000",
            recipient_reference="recipient-ref",
            provider="provider-x",
            provider_message_id="provider-message-123",
            template_reference="template-123",
            subject="Payment received",
            content_reference="content-123",
            request_metadata={"message_type": "transactional"},
            response_metadata={"accepted": True},
            scheduled_at=scheduled_at,
            triggered_by_id=triggered_by_id,
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
            metadata={"source": "test"},
        )

        assert log.event_reference == "payment-123"
        assert log.attempt_type == PaymentLinkNotificationLog.AttemptType.RETRY
        assert log.attempt_number == 2
        assert log.recipient == "+2348000000000"
        assert log.recipient_reference == "recipient-ref"
        assert log.provider == "provider-x"
        assert log.provider_message_id == "provider-message-123"
        assert log.template_reference == "template-123"
        assert log.subject == "Payment received"
        assert log.content_reference == "content-123"
        assert log.request_metadata == {"message_type": "transactional"}
        assert log.response_metadata == {"accepted": True}
        assert log.scheduled_at == scheduled_at
        assert log.triggered_by_id == triggered_by_id
        assert log.correlation_id == "correlation-123"
        assert log.idempotency_key == "idempotency-123"
        assert log.metadata == {"source": "test"}

    def test_rejects_unsupported_channel(self):
        configuration_id = create_log().configuration_id

        with pytest.raises(ValidationError):
            service.create_log(
                configuration_id=configuration_id,
                event_type="payment_link.paid",
                channel="push",
            )

    def test_rejects_invalid_metadata_types(self):
        configuration_id = create_log().configuration_id

        with pytest.raises(ValidationError):
            service.create_log(
                configuration_id=configuration_id,
                event_type="payment_link.paid",
                channel="email",
                request_metadata=["invalid"],
            )

    def test_rejects_failed_status_without_error_details(self):
        configuration_id = create_log().configuration_id

        with pytest.raises(ValidationError):
            service.create_log(
                configuration_id=configuration_id,
                event_type="payment_link.paid",
                channel="email",
                status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            )


class TestGetLog:
    def test_returns_existing_log(self):
        log = create_log()

        result = service.get_log(log.pk)

        assert result is not None
        assert result.pk == log.pk

    def test_returns_none_for_unknown_id(self):
        assert service.get_log(uuid4()) is None

    def test_accepts_string_uuid(self):
        log = create_log()

        result = service.get_log(str(log.pk))

        assert result is not None
        assert result.pk == log.pk

    def test_get_log_for_update_returns_existing_log(self):
        log = create_log()

        result = service.get_log_for_update(log.pk)

        assert result is not None
        assert result.pk == log.pk

    def test_get_log_for_update_returns_none_for_unknown_id(self):
        assert service.get_log_for_update(uuid4()) is None


class TestUpdateLog:
    def test_updates_delivery_details(self):
        log = create_log()
        triggered_by_id = uuid4()
        scheduled_at = timezone.now() + timedelta(minutes=5)

        result = service.update_log(
            log.pk,
            recipient="customer@example.com",
            recipient_reference="customer-ref",
            provider="provider-y",
            provider_message_id="message-456",
            template_reference="template-y",
            subject="Updated subject",
            content_reference="content-y",
            request_metadata={"request": "updated"},
            response_metadata={"response": "updated"},
            triggered_by_id=triggered_by_id,
            correlation_id="correlation-updated",
            idempotency_key="idempotency-updated",
            metadata={"updated": True},
            scheduled_at=scheduled_at,
        )

        result.refresh_from_db()
        assert result.recipient == "customer@example.com"
        assert result.recipient_reference == "customer-ref"
        assert result.provider == "provider-y"
        assert result.provider_message_id == "message-456"
        assert result.template_reference == "template-y"
        assert result.subject == "Updated subject"
        assert result.content_reference == "content-y"
        assert result.request_metadata == {"request": "updated"}
        assert result.response_metadata == {"response": "updated"}
        assert result.triggered_by_id == triggered_by_id
        assert result.correlation_id == "correlation-updated"
        assert result.idempotency_key == "idempotency-updated"
        assert result.metadata == {"updated": True}
        assert result.scheduled_at == scheduled_at

    def test_returns_unchanged_log_when_no_values_are_supplied(self):
        log = create_log()

        result = service.update_log(log.pk)

        assert result.pk == log.pk
        assert result.recipient == log.recipient
        assert result.updated_at == log.updated_at

    def test_rejects_update_for_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.update_log(uuid4(), recipient="customer@example.com")

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
        ],
    )
    def test_rejects_update_for_final_log(self, status):
        log = create_log()
        if status == PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED:
            log.mark_succeeded()
        elif status == PaymentLinkNotificationLog.DeliveryStatus.FAILED:
            log.mark_failed("Delivery failed")
        elif status == PaymentLinkNotificationLog.DeliveryStatus.SKIPPED:
            log.mark_skipped("Not required")
        else:
            log.mark_cancelled("Cancelled")

        with pytest.raises(ValidationError):
            service.update_log(log.pk, recipient="new@example.com")

    def test_rejects_invalid_metadata_during_update(self):
        log = create_log()

        with pytest.raises(ValidationError):
            service.update_log(log.pk, request_metadata=["invalid"])

    def test_does_not_change_fields_when_update_validation_fails(self):
        log = create_log(recipient="original@example.com")

        with pytest.raises(ValidationError):
            service.update_log(
                log.pk,
                recipient="changed@example.com",
                metadata=["invalid"],
            )

        log.refresh_from_db()
        assert log.recipient == "original@example.com"


class TestMarkLogProcessing:
    def test_marks_pending_log_as_processing(self):
        log = create_log()
        started_at = timezone.now()

        result = service.mark_log_processing(log.pk, started_at=started_at)

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.PROCESSING
        assert result.started_at == started_at
        assert result.completed_at is None
        assert result.duration_ms is None

    def test_uses_current_time_when_start_time_is_omitted(self):
        log = create_log()

        result = service.mark_log_processing(log.pk)

        assert result.started_at is not None
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.PROCESSING

    def test_clears_previous_failure_details(self):
        log = create_log()
        log.error_code = "OLD_ERROR"
        log.error_message = "Old error"
        log.is_retryable = True
        log.retry_after = timezone.now() + timedelta(minutes=5)
        log.save()

        result = service.mark_log_processing(log.pk)

        assert result.error_code == ""
        assert result.error_message == ""
        assert result.is_retryable is False
        assert result.retry_after is None

    def test_rejects_processing_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.mark_log_processing(uuid4())

    def test_rejects_processing_final_log(self):
        log = create_log()
        log.mark_succeeded()

        with pytest.raises(ValidationError):
            service.mark_log_processing(log.pk)


class TestMarkLogSucceeded:
    def test_marks_log_as_succeeded(self):
        log = create_log()
        log.mark_processing()

        completed_at = timezone.now()
        result = service.mark_log_succeeded(
            log.pk,
            completed_at=completed_at,
            provider_message_id="provider-message-789",
            response_metadata={"accepted": True},
        )

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED
        assert result.completed_at == completed_at
        assert result.provider_message_id == "provider-message-789"
        assert result.response_metadata == {"accepted": True}
        assert result.error_code == ""
        assert result.error_message == ""
        assert result.is_retryable is False
        assert result.retry_after is None
        assert result.duration_ms is not None

    def test_can_succeed_without_provider_message_id(self):
        log = create_log()

        result = service.mark_log_succeeded(log.pk)

        assert result.is_successful
        assert result.completed_at is not None

    def test_rejects_invalid_response_metadata(self):
        log = create_log()

        with pytest.raises(ValidationError):
            service.mark_log_succeeded(
                log.pk,
                response_metadata=["invalid"],
            )

    def test_rejects_succeeding_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.mark_log_succeeded(uuid4())

    def test_rejects_changing_final_log(self):
        log = create_log()
        log.mark_failed("Previous failure")

        with pytest.raises(ValidationError):
            service.mark_log_succeeded(log.pk)


class TestMarkLogFailed:
    def test_marks_log_as_failed(self):
        log = create_log()
        log.mark_processing()
        completed_at = timezone.now()
        retry_after = completed_at + timedelta(minutes=10)

        result = service.mark_log_failed(
            log.pk,
            "Provider temporarily unavailable",
            error_code="PROVIDER_UNAVAILABLE",
            completed_at=completed_at,
            is_retryable=True,
            retry_after=retry_after,
            response_metadata={"status_code": 503},
        )

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.FAILED
        assert result.error_message == "Provider temporarily unavailable"
        assert result.error_code == "PROVIDER_UNAVAILABLE"
        assert result.completed_at == completed_at
        assert result.is_retryable is True
        assert result.retry_after == retry_after
        assert result.response_metadata == {"status_code": 503}
        assert result.duration_ms is not None

    def test_marks_non_retryable_failure(self):
        log = create_log()

        result = service.mark_log_failed(
            log.pk,
            "Invalid recipient",
            error_code="INVALID_RECIPIENT",
        )

        assert result.is_failed
        assert result.is_retryable is False
        assert result.retry_after is None

    def test_rejects_empty_error_message(self):
        log = create_log()

        with pytest.raises(ValidationError):
            service.mark_log_failed(log.pk, " ")

    def test_rejects_retry_timestamp_for_non_retryable_failure(self):
        log = create_log()

        with pytest.raises(ValidationError):
            service.mark_log_failed(
                log.pk,
                "Temporary error",
                retry_after=timezone.now() + timedelta(minutes=5),
            )

    def test_rejects_invalid_response_metadata(self):
        log = create_log()

        with pytest.raises(ValidationError):
            service.mark_log_failed(
                log.pk,
                "Delivery failed",
                response_metadata=["invalid"],
            )

    def test_rejects_failing_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.mark_log_failed(uuid4(), "Delivery failed")

    def test_rejects_changing_final_log(self):
        log = create_log()
        log.mark_succeeded()

        with pytest.raises(ValidationError):
            service.mark_log_failed(log.pk, "Another failure")


class TestMarkLogSkipped:
    def test_marks_log_as_skipped(self):
        log = create_log()
        completed_at = timezone.now()

        result = service.mark_log_skipped(
            log.pk,
            "Notification disabled",
            completed_at=completed_at,
        )

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.SKIPPED
        assert result.error_message == "Notification disabled"
        assert result.completed_at == completed_at
        assert result.error_code == ""
        assert result.is_retryable is False
        assert result.retry_after is None

    def test_can_skip_without_reason(self):
        log = create_log()

        result = service.mark_log_skipped(log.pk)

        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.SKIPPED
        assert result.completed_at is not None

    def test_rejects_skipping_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.mark_log_skipped(uuid4())

    def test_rejects_changing_final_log(self):
        log = create_log()
        log.mark_cancelled()

        with pytest.raises(ValidationError):
            service.mark_log_skipped(log.pk)


class TestMarkLogCancelled:
    def test_cancels_pending_log(self):
        log = create_log()
        completed_at = timezone.now()

        result = service.mark_log_cancelled(
            log.pk,
            "Cancelled by administrator",
            completed_at=completed_at,
        )

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.CANCELLED
        assert result.error_message == "Cancelled by administrator"
        assert result.completed_at == completed_at
        assert result.is_retryable is False
        assert result.retry_after is None

    def test_cancels_processing_log(self):
        log = create_log()
        log.mark_processing()

        result = service.mark_log_cancelled(log.pk, "Processing cancelled")

        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.CANCELLED
        assert result.completed_at is not None

    def test_rejects_cancelling_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.mark_log_cancelled(uuid4())

    def test_rejects_cancelling_final_log(self):
        log = create_log()
        log.mark_succeeded()

        with pytest.raises(ValidationError):
            service.mark_log_cancelled(log.pk)


class TestPrepareLogRetry:
    def test_prepares_retryable_failure_for_retry(self):
        log = create_log()
        log.mark_processing()
        log.mark_failed(
            "Temporary provider error",
            error_code="TEMPORARY_ERROR",
            is_retryable=True,
            retry_after=timezone.now() + timedelta(minutes=5),
        )
        scheduled_at = timezone.now() + timedelta(minutes=10)

        result = service.prepare_log_retry(log.pk, scheduled_at=scheduled_at)

        result.refresh_from_db()
        assert result.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert result.attempt_type == PaymentLinkNotificationLog.AttemptType.RETRY
        assert result.attempt_number == 2
        assert result.scheduled_at == scheduled_at
        assert result.started_at is None
        assert result.completed_at is None
        assert result.duration_ms is None
        assert result.error_code == ""
        assert result.error_message == ""
        assert result.is_retryable is False
        assert result.retry_after is None

    def test_uses_current_time_when_schedule_is_omitted(self):
        log = create_log()
        log.mark_failed("Temporary error", is_retryable=True)

        result = service.prepare_log_retry(log.pk)

        assert result.scheduled_at is not None
        assert result.attempt_number == 2

    def test_rejects_non_retryable_log(self):
        log = create_log()
        log.mark_failed("Permanent error")

        with pytest.raises(ValidationError):
            service.prepare_log_retry(log.pk)

    def test_rejects_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.prepare_log_retry(uuid4())


class TestCreateRetryLog:
    def test_creates_new_retry_and_preserves_original(self):
        log = create_log(
            event_reference="payment-123",
            recipient="customer@example.com",
            recipient_reference="customer-ref",
            provider="provider-x",
            template_reference="template-x",
            subject="Payment update",
            content_reference="content-x",
            request_metadata={"template": "payment"},
            metadata={"source": "checkout"},
            correlation_id="correlation-123",
            idempotency_key="original-key",
            triggered_by_id=uuid4(),
        )
        log.mark_failed(
            "Temporary provider error",
            error_code="TEMPORARY",
            is_retryable=True,
            retry_after=timezone.now() + timedelta(minutes=5),
        )
        original_status = log.status
        original_attempt_number = log.attempt_number
        scheduled_at = timezone.now() + timedelta(minutes=15)

        retry = service.create_retry_log(log.pk, scheduled_at=scheduled_at)

        log.refresh_from_db()
        assert log.status == original_status
        assert log.attempt_number == original_attempt_number
        assert log.error_message == "Temporary provider error"

        assert retry.pk != log.pk
        assert retry.configuration_id == log.configuration_id
        assert retry.event_type == log.event_type
        assert retry.event_reference == log.event_reference
        assert retry.channel == log.channel
        assert retry.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert retry.attempt_type == PaymentLinkNotificationLog.AttemptType.RETRY
        assert retry.attempt_number == log.attempt_number + 1
        assert retry.recipient == log.recipient
        assert retry.recipient_reference == log.recipient_reference
        assert retry.provider == log.provider
        assert retry.template_reference == log.template_reference
        assert retry.subject == log.subject
        assert retry.content_reference == log.content_reference
        assert retry.request_metadata == log.request_metadata
        assert retry.response_metadata == {}
        assert retry.scheduled_at == scheduled_at
        assert retry.triggered_by_id == log.triggered_by_id
        assert retry.correlation_id == log.correlation_id
        assert retry.idempotency_key == ""
        assert retry.metadata == log.metadata

    def test_uses_original_retry_after_when_schedule_is_omitted(self):
        log = create_log()
        retry_after = timezone.now() + timedelta(minutes=10)
        log.mark_failed(
            "Temporary error",
            is_retryable=True,
            retry_after=retry_after,
        )

        retry = service.create_retry_log(log.pk)

        assert retry.scheduled_at == retry_after

    def test_uses_current_time_when_no_retry_schedule_exists(self):
        log = create_log()
        log.mark_failed("Temporary error", is_retryable=True)

        retry = service.create_retry_log(log.pk)

        assert retry.scheduled_at is not None

    def test_rejects_non_retryable_log(self):
        log = create_log()
        log.mark_failed("Permanent error")

        with pytest.raises(ValidationError):
            service.create_retry_log(log.pk)

    def test_rejects_missing_log(self):
        with pytest.raises(PaymentLinkNotificationLog.DoesNotExist):
            service.create_retry_log(uuid4())


class TestDeleteLog:
    def test_deletes_existing_log(self):
        log = create_log()

        result = service.delete_log(log.pk)

        assert result is True
        assert not PaymentLinkNotificationLog.objects.filter(pk=log.pk).exists()

    def test_returns_false_for_missing_log(self):
        assert service.delete_log(uuid4()) is False


class TestListOperations:
    def test_list_logs_applies_filters(self):
        log = create_log(
            event_type="payment_link.paid",
            event_reference="event-123",
            channel="email",
            provider="provider-x",
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
        )

        result = service.list_logs(
            configuration_id=log.configuration_id,
            event_type="payment_link.paid",
            event_reference="event-123",
            channel="email",
            status=PaymentLinkNotificationLog.DeliveryStatus.PENDING,
            attempt_type=PaymentLinkNotificationLog.AttemptType.INITIAL,
            attempt_number=1,
            provider="provider-x",
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
        )

        assert list(result) == [log]

    def test_list_logs_supports_payment_link_filter(self):
        log = create_log()

        result = service.list_logs(payment_link_id=log.configuration.payment_link_id)

        assert log in result

    def test_list_for_configuration(self):
        log = create_log()
        another = create_log()

        result = service.list_for_configuration(log.configuration_id)

        assert log in result
        assert another not in result

    def test_list_for_payment_link(self):
        log = create_log()
        another = create_log()

        result = service.list_for_payment_link(log.configuration.payment_link_id)

        assert log in result
        assert another not in result

    def test_list_pending_logs(self):
        pending = create_log()
        processing = create_log()
        processing.mark_processing()

        result = service.list_pending_logs()

        assert pending in result
        assert processing not in result

    def test_list_processing_logs(self):
        log = create_log()
        log.mark_processing()

        assert log in service.list_processing_logs()

    def test_list_failed_logs(self):
        log = create_log()
        log.mark_failed("Delivery failed")

        assert log in service.list_failed_logs()

    def test_list_succeeded_logs(self):
        log = create_log()
        log.mark_succeeded()

        assert log in service.list_succeeded_logs()

    def test_list_retryable_failures(self):
        retryable = create_log()
        retryable.mark_failed("Temporary error", is_retryable=True)
        non_retryable = create_log()
        non_retryable.mark_failed("Permanent error")

        result = service.list_retryable_failures()

        assert retryable in result
        assert non_retryable not in result

    def test_list_ready_for_retry(self):
        now = timezone.now()
        ready = create_log()
        ready.mark_failed(
            "Ready",
            is_retryable=True,
            retry_after=now - timedelta(minutes=1),
        )
        waiting = create_log()
        waiting.mark_failed(
            "Waiting",
            is_retryable=True,
            retry_after=now + timedelta(minutes=10),
        )
        without_schedule = create_log()
        without_schedule.mark_failed("No retry timestamp", is_retryable=True)

        result = service.list_ready_for_retry(at=now)

        assert ready in result
        assert without_schedule in result
        assert waiting not in result

    def test_list_scheduled_logs(self):
        now = timezone.now()
        due = create_log(scheduled_at=now - timedelta(minutes=1))
        unscheduled = create_log()
        future = create_log(scheduled_at=now + timedelta(minutes=10))

        result = service.list_scheduled_logs(at=now)

        assert due in result
        assert unscheduled in result
        assert future not in result

    def test_list_logs_by_status(self):
        log = create_log()

        assert log in service.list_logs_by_status(
            PaymentLinkNotificationLog.DeliveryStatus.PENDING
        )

    def test_list_logs_by_channel(self):
        log = create_log(channel="sms")

        assert log in service.list_logs_by_channel("sms")

    def test_list_logs_by_provider(self):
        log = create_log(provider="provider-x")

        assert log in service.list_logs_by_provider("provider-x")

    def test_list_logs_by_event_type(self):
        log = create_log(event_type="payment_link.expired")

        assert log in service.list_logs_by_event_type("payment_link.expired")

    def test_list_logs_by_correlation_id(self):
        log = create_log(correlation_id="correlation-456")

        assert log in service.list_logs_by_correlation_id("correlation-456")


class TestCountOperations:
    def test_counts_all_logs(self):
        create_log()
        create_log()

        assert service.get_delivery_attempt_count() == 2

    def test_counts_logs_for_configuration(self):
        log = create_log()
        create_log()

        assert service.get_delivery_attempt_count(
            configuration_id=log.configuration_id
        ) == 1

    def test_counts_logs_for_payment_link(self):
        log = create_log()
        create_log()

        assert service.get_delivery_attempt_count(
            payment_link_id=log.configuration.payment_link_id
        ) == 1

    def test_counts_logs_by_status(self):
        log = create_log()
        log.mark_failed("Delivery failed")
        create_log()

        assert service.get_delivery_attempt_count(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED
        ) == 1

    def test_counts_logs_by_status_and_configuration(self):
        log = create_log()
        log.mark_failed("Delivery failed")
        create_log()

        assert service.get_delivery_attempt_count(
            configuration_id=log.configuration_id,
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
        ) == 1

    def test_counts_failed_attempts_for_configuration(self):
        log = create_log()
        log.mark_failed("Delivery failed")
        create_log(configuration=log.configuration)

        assert service.get_failed_attempt_count(log.configuration_id) == 1

    def test_counts_successful_attempts_for_configuration(self):
        log = create_log()
        log.mark_succeeded()
        create_log(configuration=log.configuration)

        assert service.get_successful_attempt_count(log.configuration_id) == 1


class TestExistenceOperations:
    def test_checks_attempts_for_configuration(self):
        log = create_log()

        assert service.has_delivery_attempts_for_configuration(
            log.configuration_id
        )
        assert not service.has_delivery_attempts_for_configuration(uuid4())

    def test_checks_attempts_for_payment_link(self):
        log = create_log()

        assert service.has_delivery_attempts_for_payment_link(
            log.configuration.payment_link_id
        )
        assert not service.has_delivery_attempts_for_payment_link(uuid4())

    def test_checks_idempotency_key_globally(self):
        log = create_log(idempotency_key="unique-idempotency-key")

        assert service.has_idempotency_key_been_used("unique-idempotency-key")
        assert not service.has_idempotency_key_been_used("unknown-key")
        assert service.has_idempotency_key_been_used(
            "unique-idempotency-key",
            configuration_id=log.configuration_id,
        )

    def test_scopes_idempotency_key_to_configuration(self):
        log = create_log(idempotency_key="scoped-key")

        assert not service.has_idempotency_key_been_used(
            "scoped-key",
            configuration_id=uuid4(),
        )
        assert service.has_idempotency_key_been_used(
            "scoped-key",
            configuration_id=log.configuration_id,
        )

    def test_checks_provider_message_id(self):
        create_log(provider_message_id="provider-message-unique")

        assert service.has_provider_message_been_recorded(
            "provider-message-unique"
        )
        assert not service.has_provider_message_been_recorded("unknown-message")