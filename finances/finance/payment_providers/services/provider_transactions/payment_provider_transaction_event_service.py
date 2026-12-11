from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction as db_transaction

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_event import (
    PaymentProviderTransactionEvent,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_event_selector import (
    get_payment_provider_transaction_event_by_external_id,
    get_payment_provider_transaction_event_by_id,
    get_payment_provider_transaction_event_by_idempotency_key,
    get_payment_provider_transaction_events_for_transaction,
)


def _normalize_optional_identifier(value: str | None) -> str:
    if value is None:
        return ""
    return value.strip()


def _get_existing_event(
    *,
    transaction_id,
    source: str,
    external_event_id: str,
    idempotency_key: str,
) -> PaymentProviderTransactionEvent | None:
    """
    Find an existing event using the model's transaction-scoped deduplication
    identifiers.
    """
    if idempotency_key:
        event = get_payment_provider_transaction_event_by_idempotency_key(
            transaction_id,
            idempotency_key,
        )
        if event is not None:
            return event

    if external_event_id:
        return get_payment_provider_transaction_event_by_external_id(
            transaction_id,
            source,
            external_event_id,
        )

    return None


def create_payment_provider_transaction_event(
    *,
    transaction,
    event_type: str,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    previous_status=None,
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Create and persist an immutable transaction lifecycle event.

    Model validation is performed by the model's save implementation.
    """
    if transaction is None:
        raise ValidationError(
            {"transaction": "A payment transaction is required."}
        )

    event = PaymentProviderTransactionEvent(
        transaction=transaction,
        event_type=event_type,
        severity=severity,
        source=source,
        name=name,
        description=description,
        previous_status=previous_status,
        new_status=new_status,
        external_event_id=_normalize_optional_identifier(
            external_event_id
        ),
        correlation_id=_normalize_optional_identifier(correlation_id),
        idempotency_key=_normalize_optional_identifier(idempotency_key),
        metadata={} if metadata is None else metadata,
    )

    if occurred_at is not None:
        event.occurred_at = occurred_at

    event.save()
    return event


def record_payment_provider_transaction_event(
    *,
    transaction,
    event_type: str,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    previous_status=None,
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record an event while safely reusing an existing event when a supplied
    transaction-scoped idempotency key or external event identifier matches.

    The operation is atomic. Database uniqueness constraints remain the final
    protection against concurrent duplicate submissions.
    """
    if transaction is None:
        raise ValidationError(
            {"transaction": "A payment transaction is required."}
        )

    normalized_external_id = _normalize_optional_identifier(
        external_event_id
    )
    normalized_idempotency_key = _normalize_optional_identifier(
        idempotency_key
    )

    with db_transaction.atomic():
        existing_event = _get_existing_event(
            transaction_id=transaction.pk,
            source=source,
            external_event_id=normalized_external_id,
            idempotency_key=normalized_idempotency_key,
        )

        if existing_event is not None:
            return existing_event

        try:
            return create_payment_provider_transaction_event(
                transaction=transaction,
                event_type=event_type,
                severity=severity,
                source=source,
                name=name,
                description=description,
                previous_status=previous_status,
                new_status=new_status,
                external_event_id=normalized_external_id,
                correlation_id=correlation_id,
                idempotency_key=normalized_idempotency_key,
                occurred_at=occurred_at,
                metadata=metadata,
            )
        except IntegrityError:
            existing_event = _get_existing_event(
                transaction_id=transaction.pk,
                source=source,
                external_event_id=normalized_external_id,
                idempotency_key=normalized_idempotency_key,
            )
            if existing_event is not None:
                return existing_event
            raise


def record_payment_provider_transaction_status_change(
    *,
    transaction,
    previous_status=None,
    new_status=None,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record a transaction status transition.

    At least one of previous_status or new_status must be supplied. When both
    are supplied, the model validates that they are different and belong to
    the transaction's payment provider.
    """
    if previous_status is None and new_status is None:
        raise ValidationError(
            {
                "event_type": (
                    "A status change event must identify at least one status."
                )
            }
        )

    return record_payment_provider_transaction_event(
        transaction=transaction,
        event_type=PaymentProviderTransactionEvent.EventType.STATUS_CHANGED,
        severity=severity,
        source=source,
        name=name,
        description=description,
        previous_status=previous_status,
        new_status=new_status,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        occurred_at=occurred_at,
        metadata=metadata,
    )


def record_payment_provider_transaction_webhook_event(
    *,
    transaction,
    processed: bool = False,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.WEBHOOK,
    name: str = "",
    description: str = "",
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record receipt or successful processing of a provider webhook.

    Webhook receipt and webhook processing are distinct lifecycle events.
    """
    event_type = (
        PaymentProviderTransactionEvent.EventType.WEBHOOK_PROCESSED
        if processed
        else PaymentProviderTransactionEvent.EventType.WEBHOOK_RECEIVED
    )

    return record_payment_provider_transaction_event(
        transaction=transaction,
        event_type=event_type,
        severity=severity,
        source=source,
        name=name,
        description=description,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        occurred_at=occurred_at,
        metadata=metadata,
    )


def record_payment_provider_transaction_provider_event(
    *,
    transaction,
    event_type: str,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    name: str = "",
    description: str = "",
    previous_status=None,
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record an event originating from the external payment provider.
    """
    return record_payment_provider_transaction_event(
        transaction=transaction,
        event_type=event_type,
        severity=severity,
        source=PaymentProviderTransactionEvent.Source.PROVIDER,
        name=name,
        description=description,
        previous_status=previous_status,
        new_status=new_status,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        occurred_at=occurred_at,
        metadata=metadata,
    )


def record_payment_provider_transaction_failure(
    *,
    transaction,
    severity: str = PaymentProviderTransactionEvent.Severity.ERROR,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record a failed transaction event.

    When supplied, new_status must be a failure status belonging to the
    transaction's payment provider.
    """
    return record_payment_provider_transaction_event(
        transaction=transaction,
        event_type=PaymentProviderTransactionEvent.EventType.FAILED,
        severity=severity,
        source=source,
        name=name,
        description=description,
        new_status=new_status,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        occurred_at=occurred_at,
        metadata=metadata,
    )


def record_payment_provider_transaction_completion(
    *,
    transaction,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderTransactionEvent:
    """
    Record successful transaction completion.

    When supplied, new_status must be a successful status belonging to the
    transaction's payment provider.
    """
    return record_payment_provider_transaction_event(
        transaction=transaction,
        event_type=PaymentProviderTransactionEvent.EventType.COMPLETED,
        severity=severity,
        source=source,
        name=name,
        description=description,
        new_status=new_status,
        external_event_id=external_event_id,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        occurred_at=occurred_at,
        metadata=metadata,
    )


def get_or_create_payment_provider_transaction_event(
    *,
    transaction,
    event_type: str,
    severity: str = PaymentProviderTransactionEvent.Severity.INFO,
    source: str = PaymentProviderTransactionEvent.Source.PLATFORM,
    name: str = "",
    description: str = "",
    previous_status=None,
    new_status=None,
    external_event_id: str = "",
    correlation_id: str = "",
    idempotency_key: str = "",
    occurred_at=None,
    metadata: dict[str, Any] | None = None,
) -> tuple[PaymentProviderTransactionEvent, bool]:
    """
    Return an existing event identified by a supplied deduplication key, or
    create a new event.

    The boolean result is True only when a new event was created.
    """
    if transaction is None:
        raise ValidationError(
            {"transaction": "A payment transaction is required."}
        )

    normalized_external_id = _normalize_optional_identifier(
        external_event_id
    )
    normalized_idempotency_key = _normalize_optional_identifier(
        idempotency_key
    )

    with db_transaction.atomic():
        existing_event = _get_existing_event(
            transaction_id=transaction.pk,
            source=source,
            external_event_id=normalized_external_id,
            idempotency_key=normalized_idempotency_key,
        )

        if existing_event is not None:
            return existing_event, False

        try:
            event = create_payment_provider_transaction_event(
                transaction=transaction,
                event_type=event_type,
                severity=severity,
                source=source,
                name=name,
                description=description,
                previous_status=previous_status,
                new_status=new_status,
                external_event_id=normalized_external_id,
                correlation_id=correlation_id,
                idempotency_key=normalized_idempotency_key,
                occurred_at=occurred_at,
                metadata=metadata,
            )
            return event, True
        except IntegrityError:
            existing_event = _get_existing_event(
                transaction_id=transaction.pk,
                source=source,
                external_event_id=normalized_external_id,
                idempotency_key=normalized_idempotency_key,
            )
            if existing_event is not None:
                return existing_event, False
            raise


def get_payment_provider_transaction_event(
    event_id,
) -> PaymentProviderTransactionEvent:
    """
    Retrieve an event by primary key or raise the model's DoesNotExist error.
    """
    event = get_payment_provider_transaction_event_by_id(event_id)
    if event is None:
        raise PaymentProviderTransactionEvent.DoesNotExist(
            f"Payment transaction event '{event_id}' does not exist."
        )
    return event


def get_payment_provider_transaction_event_history(
    transaction,
    **filters,
):
    """
    Retrieve the ordered event history for a payment transaction.
    """
    if transaction is None:
        raise ValidationError(
            {"transaction": "A payment transaction is required."}
        )

    return get_payment_provider_transaction_events_for_transaction(
        transaction,
        **filters,
    )


def delete_payment_provider_transaction_event(
    event_id,
) -> None:
    """
    Reject deletion of audit events.

    Transaction events are intended to provide an immutable audit trail.
    """
    raise ValidationError(
        {
            "event": (
                "Payment transaction events are immutable and cannot be deleted."
            )
        }
    )


def update_payment_provider_transaction_event(
    event_id,
    **changes,
) -> PaymentProviderTransactionEvent:
    """
    Reject mutation of persisted audit events.

    Corrections and subsequent lifecycle changes should be represented by
    additional events rather than modifying historical records.
    """
    raise ValidationError(
        {
            "event": (
                "Payment transaction events are immutable. "
                "Record a new event instead of updating an existing event."
            )
        }
    )