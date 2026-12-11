from __future__ import annotations

from datetime import datetime
from typing import Iterable
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_log import (
    PaymentLinkNotificationLog,
)


def get_queryset() -> QuerySet[PaymentLinkNotificationLog]:
    """
    Return the base queryset for payment link notification delivery logs.

    The notification configuration and its related payment link are selected
    eagerly to avoid additional database queries when accessing these objects.
    """
    return PaymentLinkNotificationLog.objects.select_related(
        "configuration",
        "configuration__payment_link",
    )


def get_by_id(
    log_id: UUID | str,
) -> PaymentLinkNotificationLog | None:
    """Retrieve a notification delivery log by its primary key."""
    return get_queryset().filter(pk=log_id).first()


def get_by_id_for_update(
    log_id: UUID | str,
) -> PaymentLinkNotificationLog | None:
    """
    Retrieve a notification delivery log with a row-level database lock.

    Use inside transaction.atomic() when performing concurrency-sensitive
    changes to a delivery attempt.
    """
    return (
        PaymentLinkNotificationLog.objects.select_for_update()
        .select_related("configuration", "configuration__payment_link")
        .filter(pk=log_id)
        .first()
    )


def list_logs(
    *,
    configuration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    event_type: str | None = None,
    event_reference: str | None = None,
    channel: str | None = None,
    status: str | None = None,
    attempt_type: str | None = None,
    attempt_number: int | None = None,
    provider: str | None = None,
    provider_message_id: str | None = None,
    error_code: str | None = None,
    is_retryable: bool | None = None,
    triggered_by_id: UUID | str | None = None,
    correlation_id: str | None = None,
    idempotency_key: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    scheduled_after: datetime | None = None,
    scheduled_before: datetime | None = None,
    completed_after: datetime | None = None,
    completed_before: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List notification delivery logs using optional filtering criteria."""
    queryset = get_queryset()

    if configuration_id is not None:
        queryset = queryset.filter(configuration_id=configuration_id)

    if payment_link_id is not None:
        queryset = queryset.filter(
            configuration__payment_link_id=payment_link_id
        )

    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)

    if event_reference is not None:
        queryset = queryset.filter(event_reference=event_reference)

    if channel is not None:
        queryset = queryset.filter(channel=channel)

    if status is not None:
        queryset = queryset.filter(status=status)

    if attempt_type is not None:
        queryset = queryset.filter(attempt_type=attempt_type)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if provider is not None:
        queryset = queryset.filter(provider=provider)

    if provider_message_id is not None:
        queryset = queryset.filter(provider_message_id=provider_message_id)

    if error_code is not None:
        queryset = queryset.filter(error_code=error_code)

    if is_retryable is not None:
        queryset = queryset.filter(is_retryable=is_retryable)

    if triggered_by_id is not None:
        queryset = queryset.filter(triggered_by_id=triggered_by_id)

    if correlation_id is not None:
        queryset = queryset.filter(correlation_id=correlation_id)

    if idempotency_key is not None:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if scheduled_after is not None:
        queryset = queryset.filter(scheduled_at__gte=scheduled_after)

    if scheduled_before is not None:
        queryset = queryset.filter(scheduled_at__lte=scheduled_before)

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    return queryset


def list_for_configuration(
    configuration_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List all delivery attempts for a notification configuration."""
    return get_queryset().filter(configuration_id=configuration_id)


def list_for_configurations(
    configuration_ids: Iterable[UUID | str],
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts belonging to multiple configurations."""
    return get_queryset().filter(configuration_id__in=configuration_ids)


def list_for_payment_link(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List all notification delivery attempts for a payment link."""
    return get_queryset().filter(
        configuration__payment_link_id=payment_link_id
    )


def list_for_payment_links(
    payment_link_ids: Iterable[UUID | str],
) -> QuerySet[PaymentLinkNotificationLog]:
    """List notification delivery attempts for multiple payment links."""
    return get_queryset().filter(
        configuration__payment_link_id__in=payment_link_ids
    )


def list_by_status(
    status: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a particular status."""
    return get_queryset().filter(status=status)


def list_by_channel(
    channel: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts for a particular notification channel."""
    return get_queryset().filter(channel=channel)


def list_by_provider(
    provider: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts processed by a particular provider."""
    return get_queryset().filter(provider=provider)


def list_by_event_type(
    event_type: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts triggered by a particular event type."""
    return get_queryset().filter(event_type=event_type)


def list_by_event_reference(
    event_reference: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts associated with an originating event reference."""
    return get_queryset().filter(event_reference=event_reference)


def list_by_error_code(
    error_code: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts associated with a particular error code."""
    return get_queryset().filter(error_code=error_code)


def list_by_provider_message_id(
    provider_message_id: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """Retrieve delivery attempts using a provider message identifier."""
    return get_queryset().filter(provider_message_id=provider_message_id)


def list_by_correlation_id(
    correlation_id: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts sharing a correlation identifier."""
    return get_queryset().filter(correlation_id=correlation_id)


def list_by_idempotency_key(
    idempotency_key: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts sharing an idempotency key."""
    return get_queryset().filter(idempotency_key=idempotency_key)


def list_by_triggered_by(
    triggered_by_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts initiated by a particular actor."""
    return get_queryset().filter(triggered_by_id=triggered_by_id)


def list_pending() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts awaiting processing."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.PENDING)


def list_processing() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts currently being processed."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.PROCESSING)


def list_succeeded() -> QuerySet[PaymentLinkNotificationLog]:
    """List successfully completed delivery attempts."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED)


def list_failed() -> QuerySet[PaymentLinkNotificationLog]:
    """List failed delivery attempts."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.FAILED)


def list_skipped() -> QuerySet[PaymentLinkNotificationLog]:
    """List skipped delivery attempts."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.SKIPPED)


def list_cancelled() -> QuerySet[PaymentLinkNotificationLog]:
    """List cancelled delivery attempts."""
    return list_by_status(PaymentLinkNotificationLog.DeliveryStatus.CANCELLED)


def list_final() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts that have reached a final state."""
    return get_queryset().filter(
        status__in=[
            PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
        ]
    )


def list_non_final() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts that have not reached a final state."""
    return get_queryset().exclude(
        status__in=[
            PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
        ]
    )


def list_retryable_failures() -> QuerySet[PaymentLinkNotificationLog]:
    """List failed delivery attempts that are eligible for retry."""
    return get_queryset().filter(
        status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
        is_retryable=True,
    )


def list_non_retryable_failures() -> QuerySet[PaymentLinkNotificationLog]:
    """List failed delivery attempts that cannot be retried."""
    return get_queryset().filter(
        status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
        is_retryable=False,
    )


def list_retries() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts marked as retries."""
    return get_queryset().filter(
        attempt_type=PaymentLinkNotificationLog.AttemptType.RETRY
    )


def list_initial_attempts() -> QuerySet[PaymentLinkNotificationLog]:
    """List initial delivery attempts."""
    return get_queryset().filter(
        attempt_type=PaymentLinkNotificationLog.AttemptType.INITIAL
    )


def list_by_attempt_number(
    attempt_number: int,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a particular attempt number."""
    return get_queryset().filter(attempt_number=attempt_number)


def list_with_recipient() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a configured recipient destination."""
    return get_queryset().filter(
        Q(recipient__gt="") | Q(recipient_reference__gt="")
    )


def list_without_recipient() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a configured recipient destination."""
    return get_queryset().filter(
        recipient="",
        recipient_reference="",
    )


def list_with_provider_message_id() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a provider message identifier."""
    return get_queryset().exclude(provider_message_id="")


def list_without_provider_message_id() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a provider message identifier."""
    return get_queryset().filter(provider_message_id="")


def list_with_errors() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts containing an error message or error code."""
    return get_queryset().filter(
        Q(error_message__gt="") | Q(error_code__gt="")
    )


def list_without_errors() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without recorded error details."""
    return get_queryset().filter(
        error_message="",
        error_code="",
    )


def list_scheduled(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationLog]:
    """
    List pending attempts whose scheduled execution time is due.

    Attempts without an explicit scheduled timestamp are also included.
    """
    timestamp = at or timezone.now()

    return list_pending().filter(
        Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=timestamp)
    )


def list_not_yet_scheduled() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a scheduled execution timestamp."""
    return get_queryset().filter(scheduled_at__isnull=True)


def list_scheduled_after(
    timestamp: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts scheduled after a timestamp."""
    return get_queryset().filter(scheduled_at__gt=timestamp)


def list_scheduled_between(
    start: datetime,
    end: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts scheduled within a timestamp range."""
    return get_queryset().filter(
        scheduled_at__gte=start,
        scheduled_at__lte=end,
    )


def list_ready_for_retry(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationLog]:
    """
    List retryable failed attempts whose retry time has arrived.

    Retryable failures without a retry_after timestamp are also included.
    """
    timestamp = at or timezone.now()

    return list_retryable_failures().filter(
        Q(retry_after__isnull=True) | Q(retry_after__lte=timestamp)
    )


def list_waiting_for_retry(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List retryable failures whose retry time is still in the future."""
    timestamp = at or timezone.now()

    return list_retryable_failures().filter(retry_after__gt=timestamp)


def list_completed() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a completion timestamp."""
    return get_queryset().filter(completed_at__isnull=False)


def list_incomplete() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a completion timestamp."""
    return get_queryset().filter(completed_at__isnull=True)


def list_started() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a processing start timestamp."""
    return get_queryset().filter(started_at__isnull=False)


def list_not_started() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a processing start timestamp."""
    return get_queryset().filter(started_at__isnull=True)


def list_with_duration() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts with a recorded processing duration."""
    return get_queryset().filter(duration_ms__isnull=False)


def list_without_duration() -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts without a recorded processing duration."""
    return get_queryset().filter(duration_ms__isnull=True)


def list_created_between(
    start: datetime,
    end: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts created within the supplied timestamp range."""
    return get_queryset().filter(
        created_at__gte=start,
        created_at__lte=end,
    )


def list_created_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts created on or after a timestamp."""
    return get_queryset().filter(created_at__gte=since)


def list_created_before(
    before: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts created before a timestamp."""
    return get_queryset().filter(created_at__lt=before)


def list_updated_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts updated on or after a timestamp."""
    return get_queryset().filter(updated_at__gte=since)


def list_completed_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts completed on or after a timestamp."""
    return get_queryset().filter(completed_at__gte=since)


def list_failed_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List failed delivery attempts completed on or after a timestamp."""
    return list_failed().filter(completed_at__gte=since)


def list_succeeded_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List successful delivery attempts completed on or after a timestamp."""
    return list_succeeded().filter(completed_at__gte=since)


def list_for_configuration_by_status(
    configuration_id: UUID | str,
    status: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List attempts for a configuration filtered by delivery status."""
    return list_for_configuration(configuration_id).filter(status=status)


def list_for_payment_link_by_status(
    payment_link_id: UUID | str,
    status: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List attempts for a payment link filtered by delivery status."""
    return list_for_payment_link(payment_link_id).filter(status=status)


def list_for_configuration_by_event(
    configuration_id: UUID | str,
    event_type: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List attempts for a configuration triggered by a specific event."""
    return list_for_configuration(configuration_id).filter(
        event_type=event_type
    )


def list_for_payment_link_by_event(
    payment_link_id: UUID | str,
    event_type: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List attempts for a payment link triggered by a specific event."""
    return list_for_payment_link(payment_link_id).filter(
        event_type=event_type
    )


def list_latest_for_configuration(
    configuration_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts for a configuration in newest-first order."""
    return list_for_configuration(configuration_id).order_by("-created_at")


def list_latest_for_payment_link(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts for a payment link in newest-first order."""
    return list_for_payment_link(payment_link_id).order_by("-created_at")


def list_latest_for_event(
    event_type: str,
) -> QuerySet[PaymentLinkNotificationLog]:
    """List delivery attempts for an event in newest-first order."""
    return list_by_event_type(event_type).order_by("-created_at")


def count_for_configuration(
    configuration_id: UUID | str,
) -> int:
    """Return the number of delivery attempts for a configuration."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration_id=configuration_id
    ).count()


def count_for_payment_link(
    payment_link_id: UUID | str,
) -> int:
    """Return the number of delivery attempts for a payment link."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration__payment_link_id=payment_link_id
    ).count()


def count_by_status(
    status: str,
    *,
    configuration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
) -> int:
    """Count delivery attempts by status, optionally scoped to an owner."""
    queryset = PaymentLinkNotificationLog.objects.filter(status=status)

    if configuration_id is not None:
        queryset = queryset.filter(configuration_id=configuration_id)

    if payment_link_id is not None:
        queryset = queryset.filter(
            configuration__payment_link_id=payment_link_id
        )

    return queryset.count()


def count_failed_for_configuration(
    configuration_id: UUID | str,
) -> int:
    """Return the number of failed attempts for a configuration."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration_id=configuration_id,
        status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
    ).count()


def count_succeeded_for_configuration(
    configuration_id: UUID | str,
) -> int:
    """Return the number of successful attempts for a configuration."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration_id=configuration_id,
        status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
    ).count()


def exists_for_configuration(
    configuration_id: UUID | str,
) -> bool:
    """Check whether a configuration has any delivery attempts."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration_id=configuration_id
    ).exists()


def exists_for_payment_link(
    payment_link_id: UUID | str,
) -> bool:
    """Check whether a payment link has any delivery attempts."""
    return PaymentLinkNotificationLog.objects.filter(
        configuration__payment_link_id=payment_link_id
    ).exists()


def exists_with_idempotency_key(
    idempotency_key: str,
    *,
    configuration_id: UUID | str | None = None,
) -> bool:
    """Check whether an idempotency key has already been recorded."""
    queryset = PaymentLinkNotificationLog.objects.filter(
        idempotency_key=idempotency_key
    )

    if configuration_id is not None:
        queryset = queryset.filter(configuration_id=configuration_id)

    return queryset.exists()


def exists_with_provider_message_id(
    provider_message_id: str,
) -> bool:
    """Check whether a provider message identifier has been recorded."""
    return PaymentLinkNotificationLog.objects.filter(
        provider_message_id=provider_message_id
    ).exists()