from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_event import (
    PaymentProviderWebhookEvent,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_event_selector import (
    get_webhook_event_by_id,
    get_webhook_event_by_idempotency_key,
    get_webhook_event_by_reference,
    get_webhook_event_queryset,
    get_webhook_events,
)


def _get_webhook_event_for_update(event_id):
    """Retrieve and lock a webhook event for a state-changing operation."""
    return get_webhook_event_queryset(
        optimize=False,
    ).select_for_update().get(
        pk=event_id,
    )


def _validate_event_transition(*, event, allowed_statuses, operation):
    """Ensure an event is in a state that permits the requested transition."""
    if event.status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    f"Cannot {operation} a webhook event "
                    f"with status '{event.status}'."
                )
            }
        )


@transaction.atomic
def create_webhook_event(
    *,
    provider,
    event_type,
    event_reference,
    payload=None,
    provider_account=None,
    idempotency_key="",
    source="",
    occurred_at=None,
    metadata=None,
):
    """
    Create a payment provider webhook event.

    Event references are unique within a provider. Idempotency keys are
    retained as lookup metadata but are not treated as database-unique.
    """
    event = PaymentProviderWebhookEvent(
        provider=provider,
        provider_account=provider_account,
        event_type=event_type,
        event_reference=event_reference,
        idempotency_key=idempotency_key or "",
        payload={} if payload is None else payload,
        source=source or "",
        occurred_at=occurred_at or timezone.now(),
        metadata={} if metadata is None else metadata,
    )
    event.full_clean()
    event.save()
    return event


def get_or_create_webhook_event(
    *,
    provider,
    event_type,
    event_reference,
    payload=None,
    provider_account=None,
    idempotency_key="",
    source="",
    occurred_at=None,
    metadata=None,
):
    """
    Return an existing provider-scoped event or create a new one.

    The event reference is the authoritative uniqueness key. If an existing
    event is found, its stored data is returned unchanged.
    """
    existing_event = get_webhook_event_by_reference(
        event_reference,
        provider_id=provider.pk,
    )
    if existing_event is not None:
        return existing_event, False

    event = create_webhook_event(
        provider=provider,
        event_type=event_type,
        event_reference=event_reference,
        payload=payload,
        provider_account=provider_account,
        idempotency_key=idempotency_key,
        source=source,
        occurred_at=occurred_at,
        metadata=metadata,
    )
    return event, True


def get_webhook_event(
    event_id,
    *,
    optimize=True,
):
    """Retrieve a webhook event by its primary key, returning None if absent."""
    return get_webhook_event_by_id(
        event_id,
        optimize=optimize,
    )


def get_webhook_event_by_reference_value(
    event_reference,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve a webhook event by its provider-scoped reference."""
    return get_webhook_event_by_reference(
        event_reference,
        provider_id=provider_id,
        optimize=optimize,
    )


def get_webhook_event_by_idempotency_key_value(
    idempotency_key,
    *,
    provider_id=None,
    optimize=True,
):
    """Retrieve the most recently created event matching an idempotency key."""
    return get_webhook_event_by_idempotency_key(
        idempotency_key,
        provider_id=provider_id,
        optimize=optimize,
    )


def list_webhook_events(
    *,
    provider_id=None,
    provider_account_id=None,
    event_type=None,
    event_reference=None,
    idempotency_key=None,
    status=None,
    statuses=None,
    source=None,
    payload_hash=None,
    is_active=None,
    is_terminal=None,
    can_be_processed=None,
    has_deliveries=None,
    occurred_after=None,
    occurred_before=None,
    processed_after=None,
    processed_before=None,
    failed_after=None,
    failed_before=None,
    created_after=None,
    created_before=None,
    search=None,
    optimize=True,
):
    """Return webhook events matching the supplied filters."""
    return get_webhook_events(
        provider_id=provider_id,
        provider_account_id=provider_account_id,
        event_type=event_type,
        event_reference=event_reference,
        idempotency_key=idempotency_key,
        status=status,
        statuses=statuses,
        source=source,
        payload_hash=payload_hash,
        is_active=is_active,
        is_terminal=is_terminal,
        can_be_processed=can_be_processed,
        has_deliveries=has_deliveries,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        processed_after=processed_after,
        processed_before=processed_before,
        failed_after=failed_after,
        failed_before=failed_before,
        created_after=created_after,
        created_before=created_before,
        search=search,
        optimize=optimize,
    )


@transaction.atomic
def update_webhook_event(
    event_id,
    *,
    event_type=None,
    event_reference=None,
    provider_account=None,
    update_provider_account=False,
    idempotency_key=None,
    payload=None,
    source=None,
    occurred_at=None,
    metadata=None,
):
    """
    Update mutable event details.

    Processing status, lifecycle timestamps, and error fields must be changed
    through the dedicated lifecycle operations.
    """
    event = _get_webhook_event_for_update(event_id)

    if event.is_terminal:
        raise ValidationError(
            {"status": "A terminal webhook event cannot be modified."}
        )

    if event_type is not None:
        event.event_type = event_type

    if event_reference is not None:
        event.event_reference = event_reference

    if update_provider_account:
        event.provider_account = provider_account

    if idempotency_key is not None:
        event.idempotency_key = idempotency_key

    if payload is not None:
        event.payload = payload

    if source is not None:
        event.source = source

    if occurred_at is not None:
        event.occurred_at = occurred_at

    if metadata is not None:
        event.metadata = metadata

    event.full_clean()
    event.save()
    return event


@transaction.atomic
def mark_webhook_event_processing(event_id):
    """Move an active pending or failed event into processing."""
    event = _get_webhook_event_for_update(event_id)

    if not event.can_be_processed:
        raise ValidationError(
            {
                "status": (
                    "Only active pending or failed webhook events "
                    "can enter processing."
                )
            }
        )

    event.mark_processing()
    return event


@transaction.atomic
def mark_webhook_event_processed(
    event_id,
    *,
    processed_at=None,
):
    """Mark an event as successfully processed."""
    event = _get_webhook_event_for_update(event_id)

    _validate_event_transition(
        event=event,
        allowed_statuses=(PaymentProviderWebhookEvent.Status.PROCESSING,),
        operation="mark as processed",
    )

    event.mark_processed(
        processed_at=processed_at,
    )
    return event


@transaction.atomic
def mark_webhook_event_failed(
    event_id,
    *,
    error_code="",
    error_message="",
    failed_at=None,
):
    """Record a processing failure and make the event eligible for retry."""
    event = _get_webhook_event_for_update(event_id)

    _validate_event_transition(
        event=event,
        allowed_statuses=(PaymentProviderWebhookEvent.Status.PROCESSING,),
        operation="mark as failed",
    )

    event.mark_failed(
        error_code=error_code,
        error_message=error_message,
        failed_at=failed_at,
    )
    return event


@transaction.atomic
def cancel_webhook_event(
    event_id,
    *,
    cancelled_at=None,
):
    """Cancel an event that has not reached a terminal state."""
    event = _get_webhook_event_for_update(event_id)

    if event.is_terminal:
        raise ValidationError(
            {"status": "A terminal webhook event cannot be cancelled again."}
        )

    event.cancel(
        cancelled_at=cancelled_at,
    )
    return event


@transaction.atomic
def retry_failed_webhook_event(event_id):
    """
    Prepare a failed event for another processing attempt.

    The event is moved back to pending and its previous failure information
    is cleared. The event remains active and can subsequently enter processing.
    """
    event = _get_webhook_event_for_update(event_id)

    _validate_event_transition(
        event=event,
        allowed_statuses=(PaymentProviderWebhookEvent.Status.FAILED,),
        operation="retry",
    )

    if not event.is_active:
        raise ValidationError(
            {"is_active": "An inactive webhook event cannot be retried."}
        )

    event.status = PaymentProviderWebhookEvent.Status.PENDING
    event.failed_at = None
    event.last_error_code = ""
    event.last_error_message = ""
    event.full_clean()
    event.save()
    return event


@transaction.atomic
def deactivate_webhook_event(event_id):
    """
    Deactivate a non-terminal event without marking it as processed or cancelled.

    This operation prevents the event from being selected for processing while
    preserving its current processing status.
    """
    event = _get_webhook_event_for_update(event_id)

    if event.is_terminal:
        raise ValidationError(
            {"status": "A terminal webhook event cannot be deactivated."}
        )

    event.is_active = False
    event.full_clean()
    event.save()
    return event


@transaction.atomic
def reactivate_webhook_event(event_id):
    """Reactivate a non-terminal event when its status permits processing."""
    event = _get_webhook_event_for_update(event_id)

    if event.is_terminal:
        raise ValidationError(
            {"status": "A terminal webhook event cannot be reactivated."}
        )

    if event.status not in {
        PaymentProviderWebhookEvent.Status.PENDING,
        PaymentProviderWebhookEvent.Status.FAILED,
    }:
        raise ValidationError(
            {
                "status": (
                    "Only pending or failed webhook events "
                    "can be reactivated."
                )
            }
        )

    event.is_active = True
    event.full_clean()
    event.save()
    return event