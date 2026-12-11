from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_log import (
    PaymentLinkNotificationLog,
)
from core.finance.payment_links.selectors.notifications import (
    payment_link_notification_log_selector as log_selector,
)


def create_log(
    *,
    configuration_id: UUID | str,
    event_type: str,
    channel: str,
    event_reference: str = "",
    attempt_type: str = PaymentLinkNotificationLog.AttemptType.INITIAL,
    attempt_number: int = 1,
    recipient: str = "",
    recipient_reference: str = "",
    provider: str = "",
    provider_message_id: str = "",
    template_reference: str = "",
    subject: str = "",
    content_reference: str = "",
    request_metadata: dict[str, Any] | None = None,
    response_metadata: dict[str, Any] | None = None,
    error_code: str = "",
    error_message: str = "",
    is_retryable: bool = False,
    retry_after: datetime | None = None,
    scheduled_at: datetime | None = None,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
    duration_ms: int | None = None,
    triggered_by_id: UUID | None = None,
    correlation_id: str = "",
    idempotency_key: str = "",
    metadata: dict[str, Any] | None = None,
    status: str = PaymentLinkNotificationLog.DeliveryStatus.PENDING,
) -> PaymentLinkNotificationLog:
    """Create and validate a payment link notification delivery log."""
    log = PaymentLinkNotificationLog(
        configuration_id=configuration_id,
        event_type=event_type,
        event_reference=event_reference,
        channel=channel,
        status=status,
        attempt_type=attempt_type,
        attempt_number=attempt_number,
        recipient=recipient,
        recipient_reference=recipient_reference,
        provider=provider,
        provider_message_id=provider_message_id,
        template_reference=template_reference,
        subject=subject,
        content_reference=content_reference,
        request_metadata=request_metadata if request_metadata is not None else {},
        response_metadata=response_metadata if response_metadata is not None else {},
        error_code=error_code,
        error_message=error_message,
        is_retryable=is_retryable,
        retry_after=retry_after,
        scheduled_at=scheduled_at,
        started_at=started_at,
        completed_at=completed_at,
        duration_ms=duration_ms,
        triggered_by_id=triggered_by_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        metadata=metadata if metadata is not None else {},
    )
    log.full_clean()
    log.save()
    return log


def get_log(log_id: UUID | str) -> PaymentLinkNotificationLog | None:
    """Retrieve a notification delivery log by its ID."""
    return log_selector.get_by_id(log_id)


def get_log_for_update(
    log_id: UUID | str,
) -> PaymentLinkNotificationLog | None:
    """Retrieve a notification log for a concurrency-sensitive operation."""
    return log_selector.get_by_id_for_update(log_id)


def update_log(
    log_id: UUID | str,
    *,
    recipient: str | None = None,
    recipient_reference: str | None = None,
    provider: str | None = None,
    provider_message_id: str | None = None,
    template_reference: str | None = None,
    subject: str | None = None,
    content_reference: str | None = None,
    request_metadata: dict[str, Any] | None = None,
    response_metadata: dict[str, Any] | None = None,
    triggered_by_id: UUID | None = None,
    correlation_id: str | None = None,
    idempotency_key: str | None = None,
    metadata: dict[str, Any] | None = None,
    scheduled_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """
    Update editable delivery details on a non-final notification attempt.

    Status transitions and delivery outcome fields should be changed through
    their dedicated service operations.
    """
    with transaction.atomic():
        log = log_selector.get_by_id_for_update(log_id)
        if log is None:
            raise PaymentLinkNotificationLog.DoesNotExist(
                f"Notification log {log_id} does not exist."
            )

        if log.is_final:
            raise ValidationError(
                {"status": "A completed notification attempt cannot be updated."}
            )

        values = {
            "recipient": recipient,
            "recipient_reference": recipient_reference,
            "provider": provider,
            "provider_message_id": provider_message_id,
            "template_reference": template_reference,
            "subject": subject,
            "content_reference": content_reference,
            "request_metadata": request_metadata,
            "response_metadata": response_metadata,
            "triggered_by_id": triggered_by_id,
            "correlation_id": correlation_id,
            "idempotency_key": idempotency_key,
            "metadata": metadata,
            "scheduled_at": scheduled_at,
        }

        update_fields = []
        for field, value in values.items():
            if value is not None:
                setattr(log, field, value)
                update_fields.append(field)

        if not update_fields:
            return log

        log.full_clean()
        log.save(update_fields=[*update_fields, "updated_at"])
        return log


def mark_log_processing(
    log_id: UUID | str,
    *,
    started_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """Atomically move a non-final notification attempt into processing."""
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.mark_processing(started_at=started_at, save=False)
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "started_at",
                "completed_at",
                "duration_ms",
                "error_code",
                "error_message",
                "is_retryable",
                "retry_after",
                "updated_at",
            ]
        )
        return log


def mark_log_succeeded(
    log_id: UUID | str,
    *,
    completed_at: datetime | None = None,
    provider_message_id: str | None = None,
    response_metadata: dict[str, Any] | None = None,
) -> PaymentLinkNotificationLog:
    """Atomically mark a notification delivery attempt as successful."""
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.mark_succeeded(
            completed_at=completed_at,
            provider_message_id=provider_message_id,
            response_metadata=response_metadata,
            save=False,
        )
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "completed_at",
                "duration_ms",
                "provider_message_id",
                "response_metadata",
                "error_code",
                "error_message",
                "is_retryable",
                "retry_after",
                "updated_at",
            ]
        )
        return log


def mark_log_failed(
    log_id: UUID | str,
    error_message: str,
    *,
    error_code: str = "",
    completed_at: datetime | None = None,
    is_retryable: bool = False,
    retry_after: datetime | None = None,
    response_metadata: dict[str, Any] | None = None,
) -> PaymentLinkNotificationLog:
    """Atomically record a failed notification delivery attempt."""
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.mark_failed(
            error_message,
            error_code=error_code,
            completed_at=completed_at,
            is_retryable=is_retryable,
            retry_after=retry_after,
            response_metadata=response_metadata,
            save=False,
        )
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "completed_at",
                "duration_ms",
                "error_code",
                "error_message",
                "is_retryable",
                "retry_after",
                "response_metadata",
                "updated_at",
            ]
        )
        return log


def mark_log_skipped(
    log_id: UUID | str,
    reason: str = "",
    *,
    completed_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """Atomically mark a notification delivery attempt as skipped."""
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.mark_skipped(
            reason,
            completed_at=completed_at,
            save=False,
        )
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "completed_at",
                "duration_ms",
                "error_message",
                "error_code",
                "is_retryable",
                "retry_after",
                "updated_at",
            ]
        )
        return log


def mark_log_cancelled(
    log_id: UUID | str,
    reason: str = "",
    *,
    completed_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """Atomically cancel a pending or processing notification attempt."""
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.mark_cancelled(
            reason,
            completed_at=completed_at,
            save=False,
        )
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "completed_at",
                "duration_ms",
                "error_message",
                "error_code",
                "is_retryable",
                "retry_after",
                "updated_at",
            ]
        )
        return log


def prepare_log_retry(
    log_id: UUID | str,
    *,
    scheduled_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """
    Prepare a retryable failed log for another attempt.

    The model resets the existing log to a pending retry state. Callers that
    need immutable delivery history should create a separate log for the
    subsequent attempt instead of using this operation.
    """
    with transaction.atomic():
        log = _get_log_for_transition(log_id)
        log.prepare_retry(
            scheduled_at=scheduled_at,
            save=False,
        )
        log.full_clean()
        log.save(
            update_fields=[
                "status",
                "attempt_type",
                "attempt_number",
                "scheduled_at",
                "started_at",
                "completed_at",
                "duration_ms",
                "error_code",
                "error_message",
                "is_retryable",
                "retry_after",
                "updated_at",
            ]
        )
        return log


def create_retry_log(
    log_id: UUID | str,
    *,
    scheduled_at: datetime | None = None,
) -> PaymentLinkNotificationLog:
    """
    Create a new pending retry log while preserving the original attempt.

    The new log copies the original delivery context and increments the
    attempt number. The original failed log remains unchanged.
    """
    with transaction.atomic():
        original = _get_log_for_transition(log_id)

        if not original.can_retry:
            raise ValidationError(
                {"status": "Only retryable failed notification attempts can be retried."}
            )

        retry_log = PaymentLinkNotificationLog(
            configuration=original.configuration,
            event_type=original.event_type,
            event_reference=original.event_reference,
            channel=original.channel,
            status=PaymentLinkNotificationLog.DeliveryStatus.PENDING,
            attempt_type=PaymentLinkNotificationLog.AttemptType.RETRY,
            attempt_number=original.attempt_number + 1,
            recipient=original.recipient,
            recipient_reference=original.recipient_reference,
            provider=original.provider,
            template_reference=original.template_reference,
            subject=original.subject,
            content_reference=original.content_reference,
            request_metadata=original.request_metadata.copy(),
            response_metadata={},
            scheduled_at=scheduled_at or original.retry_after or timezone.now(),
            triggered_by_id=original.triggered_by_id,
            correlation_id=original.correlation_id,
            idempotency_key="",
            metadata=original.metadata.copy(),
        )
        retry_log.full_clean()
        retry_log.save()
        return retry_log


def _get_log_for_transition(
    log_id: UUID | str,
) -> PaymentLinkNotificationLog:
    """Retrieve a log under a row lock or raise DoesNotExist."""
    log = log_selector.get_by_id_for_update(log_id)
    if log is None:
        raise PaymentLinkNotificationLog.DoesNotExist(
            f"Notification log {log_id} does not exist."
        )
    return log


def delete_log(log_id: UUID | str) -> bool:
    """Delete a notification log and return whether a record was removed."""
    with transaction.atomic():
        log = log_selector.get_by_id_for_update(log_id)
        if log is None:
            return False

        log.delete()
        return True


def list_logs(**filters: Any):
    """List notification delivery logs using supported selector filters."""
    return log_selector.list_logs(**filters)


def list_for_configuration(
    configuration_id: UUID | str,
):
    """List all delivery attempts for a notification configuration."""
    return log_selector.list_for_configuration(configuration_id)


def list_for_payment_link(
    payment_link_id: UUID | str,
):
    """List all delivery attempts associated with a payment link."""
    return log_selector.list_for_payment_link(payment_link_id)


def list_pending_logs():
    """List notification attempts awaiting processing."""
    return log_selector.list_pending()


def list_processing_logs():
    """List notification attempts currently being processed."""
    return log_selector.list_processing()


def list_failed_logs():
    """List failed notification attempts."""
    return log_selector.list_failed()


def list_succeeded_logs():
    """List successful notification attempts."""
    return log_selector.list_succeeded()


def list_retryable_failures():
    """List failed notification attempts eligible for retry."""
    return log_selector.list_retryable_failures()


def list_ready_for_retry(
    *,
    at: datetime | None = None,
):
    """List retryable failed attempts whose retry time has arrived."""
    return log_selector.list_ready_for_retry(at=at)


def list_scheduled_logs(
    *,
    at: datetime | None = None,
):
    """List pending attempts whose scheduled execution time is due."""
    return log_selector.list_scheduled(at=at)


def list_logs_by_status(status: str):
    """List notification attempts matching a delivery status."""
    return log_selector.list_by_status(status)


def list_logs_by_channel(channel: str):
    """List notification attempts using a delivery channel."""
    return log_selector.list_by_channel(channel)


def list_logs_by_provider(provider: str):
    """List notification attempts processed by a provider."""
    return log_selector.list_by_provider(provider)


def list_logs_by_event_type(event_type: str):
    """List notification attempts triggered by an event type."""
    return log_selector.list_by_event_type(event_type)


def list_logs_by_correlation_id(correlation_id: str):
    """List attempts associated with a correlation identifier."""
    return log_selector.list_by_correlation_id(correlation_id)


def get_delivery_attempt_count(
    *,
    configuration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
) -> int:
    """Count delivery attempts, optionally scoped by owner and status."""
    if status is not None:
        return log_selector.count_by_status(
            status,
            configuration_id=configuration_id,
            payment_link_id=payment_link_id,
        )

    if configuration_id is not None:
        return log_selector.count_for_configuration(configuration_id)

    if payment_link_id is not None:
        return log_selector.count_for_payment_link(payment_link_id)

    return PaymentLinkNotificationLog.objects.count()


def get_failed_attempt_count(
    configuration_id: UUID | str,
) -> int:
    """Return the number of failed attempts for a configuration."""
    return log_selector.count_failed_for_configuration(configuration_id)


def get_successful_attempt_count(
    configuration_id: UUID | str,
) -> int:
    """Return the number of successful attempts for a configuration."""
    return log_selector.count_succeeded_for_configuration(configuration_id)


def has_delivery_attempts_for_configuration(
    configuration_id: UUID | str,
) -> bool:
    """Check whether a configuration has recorded delivery attempts."""
    return log_selector.exists_for_configuration(configuration_id)


def has_delivery_attempts_for_payment_link(
    payment_link_id: UUID | str,
) -> bool:
    """Check whether a payment link has recorded delivery attempts."""
    return log_selector.exists_for_payment_link(payment_link_id)


def has_idempotency_key_been_used(
    idempotency_key: str,
    *,
    configuration_id: UUID | str | None = None,
) -> bool:
    """Check whether an idempotency key has already been recorded."""
    return log_selector.exists_with_idempotency_key(
        idempotency_key,
        configuration_id=configuration_id,
    )


def has_provider_message_been_recorded(
    provider_message_id: str,
) -> bool:
    """Check whether a provider message identifier has been recorded."""
    return log_selector.exists_with_provider_message_id(provider_message_id)