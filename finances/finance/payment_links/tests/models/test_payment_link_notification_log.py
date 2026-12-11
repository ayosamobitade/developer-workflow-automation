import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_log import (
    PaymentLinkNotificationLog,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_log_factory import (
    PaymentLinkNotificationLogFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkNotificationLogCreation:
    def test_factory_creates_valid_pending_log(self):
        log = PaymentLinkNotificationLogFactory.create()

        assert log.pk is not None
        assert isinstance(log.id, uuid.UUID)
        assert log.configuration_id is not None
        assert log.event_type == "payment.succeeded"
        assert log.channel == "email"
        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert log.attempt_type == PaymentLinkNotificationLog.AttemptType.INITIAL
        assert log.attempt_number == 1
        assert log.created_at is not None
        assert log.updated_at is not None

    @pytest.mark.parametrize("channel", ["email", "sms", "whatsapp", "webhook"])
    def test_supported_channels_are_valid(self, channel):
        log = PaymentLinkNotificationLogFactory.build(channel=channel)

        log.full_clean()

        assert log.channel == channel

    def test_string_representation(self):
        log = PaymentLinkNotificationLogFactory.build(
            event_type="payment.completed",
            channel="webhook",
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            attempt_number=3,
        )

        assert str(log) == "payment.completed (webhook) - succeeded - Attempt 3"

    def test_default_metadata_fields_are_independent(self):
        first = PaymentLinkNotificationLogFactory.create()
        second = PaymentLinkNotificationLogFactory.create()

        first.request_metadata["changed"] = True
        first.response_metadata["changed"] = True
        first.metadata["changed"] = True

        second.refresh_from_db()

        assert second.request_metadata == {
            "event_source": "payment_link",
            "environment": "test",
        }
        assert second.response_metadata == {}
        assert second.metadata == {}


class TestPaymentLinkNotificationLogValidation:
    def test_rejects_unsupported_channel(self):
        log = PaymentLinkNotificationLogFactory.build(channel="push")

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "channel" in exc.value.message_dict

    def test_rejects_attempt_number_below_one(self):
        log = PaymentLinkNotificationLogFactory.build(attempt_number=0)

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "attempt_number" in exc.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("request_metadata", []),
            ("request_metadata", "invalid"),
            ("response_metadata", []),
            ("response_metadata", "invalid"),
            ("metadata", []),
            ("metadata", "invalid"),
        ],
    )
    def test_rejects_non_dictionary_metadata(self, field, value):
        log = PaymentLinkNotificationLogFactory.build(**{field: value})

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert field in exc.value.message_dict

    def test_processing_status_requires_started_at(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.PROCESSING,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "started_at" in exc.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
        ],
    )
    def test_final_status_requires_completed_at(self, status):
        log = PaymentLinkNotificationLogFactory.build(
            status=status,
            completed_at=None,
            error_message=(
                "Failure"
                if status == PaymentLinkNotificationLog.DeliveryStatus.FAILED
                else ""
            ),
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "completed_at" in exc.value.message_dict

    def test_rejects_completion_before_start(self):
        started_at = timezone.now()
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "completed_at" in exc.value.message_dict

    def test_successful_attempt_cannot_contain_error_details(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_code="ERROR",
            error_message="Unexpected failure",
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "error_message" in exc.value.message_dict

    def test_successful_attempt_cannot_be_retryable(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            is_retryable=True,
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "is_retryable" in exc.value.message_dict

    def test_failed_attempt_requires_error_message_or_code(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_code="",
            error_message="",
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "error_message" in exc.value.message_dict

    def test_failed_attempt_accepts_error_code_without_message(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_code="PROVIDER_ERROR",
            error_message="",
        )

        log.full_clean()

        assert log.error_code == "PROVIDER_ERROR"

    def test_retry_after_requires_failed_status(self):
        log = PaymentLinkNotificationLogFactory.build(
            retry_after=timezone.now(),
            is_retryable=True,
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "retry_after" in exc.value.message_dict

    def test_retry_after_requires_retryable_failure(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_message="Temporary failure",
            is_retryable=False,
            retry_after=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "retry_after" in exc.value.message_dict

    def test_retryable_failure_can_have_retry_after(self):
        retry_after = timezone.now() + timedelta(minutes=5)
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_message="Temporary failure",
            is_retryable=True,
            retry_after=retry_after,
        )

        log.full_clean()

        assert log.retry_after == retry_after

    def test_duration_requires_started_at(self):
        log = PaymentLinkNotificationLogFactory.build(
            duration_ms=100,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc:
            log.full_clean()

        assert "duration_ms" in exc.value.message_dict


class TestPaymentLinkNotificationLogProperties:
    @pytest.mark.parametrize(
        "status,expected",
        [
            (PaymentLinkNotificationLog.DeliveryStatus.PENDING, False),
            (PaymentLinkNotificationLog.DeliveryStatus.PROCESSING, False),
            (PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED, True),
            (PaymentLinkNotificationLog.DeliveryStatus.FAILED, True),
            (PaymentLinkNotificationLog.DeliveryStatus.SKIPPED, True),
            (PaymentLinkNotificationLog.DeliveryStatus.CANCELLED, True),
        ],
    )
    def test_is_final(self, status, expected):
        log = PaymentLinkNotificationLogFactory.build(
            status=status,
            started_at=timezone.now()
            if status == PaymentLinkNotificationLog.DeliveryStatus.PROCESSING
            else None,
            completed_at=timezone.now() if expected else None,
            error_message=(
                "Failure"
                if status == PaymentLinkNotificationLog.DeliveryStatus.FAILED
                else ""
            ),
        )

        assert log.is_final is expected

    def test_successful_property(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
        )

        assert log.is_successful is True
        assert log.is_failed is False

    def test_failed_property(self):
        log = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_message="Delivery failed",
        )

        assert log.is_failed is True
        assert log.is_successful is False

    def test_pending_property(self):
        log = PaymentLinkNotificationLogFactory.build()

        assert log.is_pending is True
        assert log.is_processing is False

    def test_processing_property(self):
        log = PaymentLinkNotificationLogFactory.build(processing=True)

        assert log.is_processing is True
        assert log.is_pending is False

    def test_can_retry_only_for_retryable_failure(self):
        retryable = PaymentLinkNotificationLogFactory.build(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
            error_message="Temporary failure",
            is_retryable=True,
        )
        non_retryable = PaymentLinkNotificationLogFactory.build(
            failed=True,
            is_retryable=False,
        )

        assert retryable.can_retry is True
        assert non_retryable.can_retry is False

    def test_is_retry(self):
        initial = PaymentLinkNotificationLogFactory.build()
        retry = PaymentLinkNotificationLogFactory.build(retry=True)

        assert initial.is_retry is False
        assert retry.is_retry is True


class TestPaymentLinkNotificationLogProcessing:
    def test_mark_processing_sets_processing_state(self):
        log = PaymentLinkNotificationLogFactory.create()
        started_at = timezone.now()

        log.mark_processing(started_at=started_at)

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PROCESSING
        assert log.started_at == started_at
        assert log.completed_at is None
        assert log.duration_ms is None
        assert log.error_code == ""
        assert log.error_message == ""
        assert log.is_retryable is False
        assert log.retry_after is None

    def test_mark_processing_uses_current_time_by_default(self):
        log = PaymentLinkNotificationLogFactory.create()

        before = timezone.now()
        log.mark_processing()
        after = timezone.now()

        assert before <= log.started_at <= after

    def test_mark_processing_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_processing(save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PROCESSING

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING

    def test_mark_processing_rejects_final_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.mark_processing(save=False)

    def test_mark_succeeded_sets_success_state_and_duration(self):
        log = PaymentLinkNotificationLogFactory.create()
        started_at = timezone.now()
        completed_at = started_at + timedelta(seconds=2)

        log.mark_processing(started_at=started_at)
        log.mark_succeeded(
            completed_at=completed_at,
            provider_message_id="provider-success-123",
            response_metadata={"provider_status": "accepted"},
        )

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED
        assert log.completed_at == completed_at
        assert log.provider_message_id == "provider-success-123"
        assert log.response_metadata == {"provider_status": "accepted"}
        assert log.duration_ms == 2000
        assert log.error_code == ""
        assert log.error_message == ""
        assert log.is_retryable is False
        assert log.retry_after is None

    def test_mark_succeeded_without_start_has_no_duration(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_succeeded()

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED
        assert log.completed_at is not None
        assert log.duration_ms is None

    def test_mark_succeeded_rejects_non_dictionary_response_metadata(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError) as exc:
            log.mark_succeeded(response_metadata=[] , save=False)

        assert "response_metadata" in exc.value.message_dict

    def test_mark_succeeded_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_succeeded(save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING

    def test_mark_succeeded_rejects_final_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.mark_succeeded(save=False)

    def test_mark_failed_sets_failure_details(self):
        log = PaymentLinkNotificationLogFactory.create()
        started_at = timezone.now()
        completed_at = started_at + timedelta(seconds=3)
        retry_after = completed_at + timedelta(minutes=5)

        log.mark_processing(started_at=started_at)
        log.mark_failed(
            "Provider temporarily unavailable",
            error_code="PROVIDER_UNAVAILABLE",
            completed_at=completed_at,
            is_retryable=True,
            retry_after=retry_after,
            response_metadata={"provider_status": "unavailable"},
        )

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.FAILED
        assert log.error_message == "Provider temporarily unavailable"
        assert log.error_code == "PROVIDER_UNAVAILABLE"
        assert log.is_retryable is True
        assert log.retry_after == retry_after
        assert log.response_metadata == {"provider_status": "unavailable"}
        assert log.duration_ms == 3000

    def test_mark_failed_rejects_empty_error_message(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError) as exc:
            log.mark_failed("  ", save=False)

        assert "error_message" in exc.value.message_dict

    def test_mark_failed_rejects_non_string_error_message(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError):
            log.mark_failed(None, save=False)

    def test_mark_failed_rejects_retry_after_for_non_retryable_failure(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError) as exc:
            log.mark_failed(
                "Temporary failure",
                is_retryable=False,
                retry_after=timezone.now(),
                save=False,
            )

        assert "retry_after" in exc.value.message_dict

    def test_mark_failed_rejects_non_dictionary_response_metadata(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError) as exc:
            log.mark_failed(
                "Provider failure",
                response_metadata=[],
                save=False,
            )

        assert "response_metadata" in exc.value.message_dict

    def test_mark_failed_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_failed("Delivery failed", save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.FAILED

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING

    def test_mark_failed_rejects_final_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.mark_failed("Another failure", save=False)

    def test_mark_skipped_sets_final_state(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_skipped("Recipient opted out.")

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.SKIPPED
        assert log.error_message == "Recipient opted out."
        assert log.completed_at is not None
        assert log.error_code == ""
        assert log.is_retryable is False
        assert log.retry_after is None

    def test_mark_skipped_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_skipped("Skipped", save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.SKIPPED

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING

    def test_mark_skipped_rejects_final_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.mark_skipped(save=False)

    def test_mark_cancelled_sets_final_state(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_cancelled("Cancelled by administrator.")

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.CANCELLED
        assert log.error_message == "Cancelled by administrator."
        assert log.completed_at is not None
        assert log.error_code == ""
        assert log.is_retryable is False
        assert log.retry_after is None

    def test_mark_cancelled_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create()

        log.mark_cancelled("Cancelled", save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.CANCELLED

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING

    def test_mark_cancelled_rejects_final_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.mark_cancelled(save=False)

    def test_duration_is_never_negative(self):
        log = PaymentLinkNotificationLogFactory.build(
            started_at=timezone.now(),
            completed_at=timezone.now() - timedelta(seconds=1),
        )

        log._update_duration()

        assert log.duration_ms == 0

    def test_duration_is_none_without_both_timestamps(self):
        log = PaymentLinkNotificationLogFactory.build(
            started_at=None,
            completed_at=timezone.now(),
            duration_ms=100,
        )

        log._update_duration()

        assert log.duration_ms is None


class TestPaymentLinkNotificationLogRetry:
    def test_prepare_retry_resets_retryable_failure(self):
        log = PaymentLinkNotificationLogFactory.create(retryable_failure=True)
        scheduled_at = timezone.now() + timedelta(minutes=10)

        log.prepare_retry(scheduled_at=scheduled_at)

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert log.attempt_type == PaymentLinkNotificationLog.AttemptType.RETRY
        assert log.attempt_number == 2
        assert log.scheduled_at == scheduled_at
        assert log.started_at is None
        assert log.completed_at is None
        assert log.duration_ms is None
        assert log.error_code == ""
        assert log.error_message == ""
        assert log.is_retryable is False
        assert log.retry_after is None
        assert log.is_retry is True

    def test_prepare_retry_uses_current_time_by_default(self):
        log = PaymentLinkNotificationLogFactory.create(retryable_failure=True)

        before = timezone.now()
        log.prepare_retry()
        after = timezone.now()

        assert before <= log.scheduled_at <= after

    def test_prepare_retry_can_skip_saving(self):
        log = PaymentLinkNotificationLogFactory.create(retryable_failure=True)

        log.prepare_retry(save=False)

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.PENDING
        assert log.attempt_number == 2

        log.refresh_from_db()

        assert log.status == PaymentLinkNotificationLog.DeliveryStatus.FAILED
        assert log.attempt_number == 1

    def test_prepare_retry_rejects_non_retryable_failure(self):
        log = PaymentLinkNotificationLogFactory.create(failed=True)

        with pytest.raises(ValidationError):
            log.prepare_retry(save=False)

    def test_prepare_retry_rejects_pending_attempt(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(ValidationError):
            log.prepare_retry(save=False)

    def test_prepare_retry_rejects_successful_attempt(self):
        log = PaymentLinkNotificationLogFactory.create(succeeded=True)

        with pytest.raises(ValidationError):
            log.prepare_retry(save=False)


class TestPaymentLinkNotificationLogDatabase:
    def test_configuration_relationship(self):
        log = PaymentLinkNotificationLogFactory.create()

        assert log.configuration.delivery_logs.filter(pk=log.pk).exists()

    def test_deleting_configuration_deletes_delivery_logs(self):
        log = PaymentLinkNotificationLogFactory.create()
        configuration = log.configuration

        configuration.delete()

        assert not PaymentLinkNotificationLog.objects.filter(pk=log.pk).exists()

    def test_uuid_primary_key_is_generated(self):
        log = PaymentLinkNotificationLogFactory.create()

        assert isinstance(log.pk, uuid.UUID)

    def test_default_ordering_is_newest_first(self):
        first = PaymentLinkNotificationLogFactory.create()
        second = PaymentLinkNotificationLogFactory.create()

        logs = list(
            PaymentLinkNotificationLog.objects.filter(
                configuration=first.configuration
            )
        )

        assert logs[0].created_at >= logs[1].created_at

    def test_attempt_number_database_constraint(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkNotificationLog.objects.filter(pk=log.pk).update(
                    attempt_number=0
                )

    def test_processing_database_constraint(self):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkNotificationLog.objects.filter(pk=log.pk).update(
                    status=PaymentLinkNotificationLog.DeliveryStatus.PROCESSING,
                    started_at=None,
                )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
        ],
    )
    def test_final_status_database_constraint(self, status):
        log = PaymentLinkNotificationLogFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkNotificationLog.objects.filter(pk=log.pk).update(
                    status=status,
                    completed_at=None,
                )

    def test_created_and_updated_timestamps_are_populated(self):
        log = PaymentLinkNotificationLogFactory.create()

        assert log.created_at is not None
        assert log.updated_at is not None

    def test_save_updates_updated_at(self):
        log = PaymentLinkNotificationLogFactory.create()
        previous_updated_at = log.updated_at

        log.event_reference = "updated-event-reference"
        log.save()

        log.refresh_from_db()

        assert log.updated_at >= previous_updated_at

    def test_event_and_correlation_identifiers_are_persisted(self):
        log = PaymentLinkNotificationLogFactory.create(
            event_reference="payment-reference-123",
            correlation_id="correlation-reference-123",
            idempotency_key="idempotency-reference-123",
        )

        log.refresh_from_db()

        assert log.event_reference == "payment-reference-123"
        assert log.correlation_id == "correlation-reference-123"
        assert log.idempotency_key == "idempotency-reference-123"

    def test_provider_delivery_information_is_persisted(self):
        log = PaymentLinkNotificationLogFactory.create(
            provider="example-provider",
            provider_message_id="message-456",
            template_reference="receipt-template",
            subject="Payment receipt",
            content_reference="content-storage-reference",
        )

        log.refresh_from_db()

        assert log.provider == "example-provider"
        assert log.provider_message_id == "message-456"
        assert log.template_reference == "receipt-template"
        assert log.subject == "Payment receipt"
        assert log.content_reference == "content-storage-reference"

    def test_triggered_by_id_is_optional(self):
        log = PaymentLinkNotificationLogFactory.create(triggered_by_id=None)

        assert log.triggered_by_id is None

    def test_triggered_by_id_accepts_uuid(self):
        actor_id = uuid.uuid4()
        log = PaymentLinkNotificationLogFactory.create(
            triggered_by_id=actor_id
        )

        log.refresh_from_db()

        assert log.triggered_by_id == actor_id