from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)

class WalletTransactionAuditLogSelector:
"""
Read-only query operations for wallet transaction audit records.

Audit records are immutable. This selector intentionally exposes retrieval
and filtering operations only.
"""

MODEL = WalletTransactionAuditLog

@classmethod
def get_queryset(cls) -> QuerySet[WalletTransactionAuditLog]:
    """
    Return the optimized base queryset.

    Related wallet, transaction, and actor objects are loaded with joins
    to avoid additional queries when audit records are serialized or
    inspected.
    """
    return (
        cls.MODEL.objects.select_related(
            "wallet",
            "transaction",
            "actor",
        )
        .order_by("-occurred_at", "-recorded_at")
    )

@classmethod
def get_all(cls) -> QuerySet[WalletTransactionAuditLog]:
    """Return all audit records in the model's default ordering."""
    return cls.get_queryset()

@classmethod
def get_by_id(
    cls,
    audit_log_id: UUID | str,
) -> WalletTransactionAuditLog | None:
    """Return an audit record by primary key, or None if it does not exist."""
    return cls.get_queryset().filter(pk=audit_log_id).first()

@classmethod
def get_by_id_or_raise(
    cls,
    audit_log_id: UUID | str,
) -> WalletTransactionAuditLog:
    """Return an audit record by primary key or raise its model DoesNotExist."""
    return cls.get_queryset().get(pk=audit_log_id)

@classmethod
def get_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return audit records associated with a wallet."""
    return cls.get_queryset().filter(wallet_id=wallet_id)

@classmethod
def get_by_transaction(
    cls,
    transaction_id: UUID | str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return audit records associated with a transaction."""
    return cls.get_queryset().filter(transaction_id=transaction_id)

@classmethod
def get_by_actor(
    cls,
    actor_id: Any,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return audit records created by an authenticated actor."""
    return cls.get_queryset().filter(actor_id=actor_id)

@classmethod
def get_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return audit records associated with a particular actor type."""
    return cls.get_queryset().filter(actor_type=actor_type)

@classmethod
def get_by_event_category(
    cls,
    event_category: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records belonging to an event category."""
    return cls.get_queryset().filter(event_category=event_category)

@classmethod
def get_by_event_type(
    cls,
    event_type: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records matching an exact event type."""
    return cls.get_queryset().filter(event_type=event_type)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records with a particular event outcome."""
    return cls.get_queryset().filter(outcome=outcome)

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records with a particular severity."""
    return cls.get_queryset().filter(severity=severity)

@classmethod
def get_security_or_financial_incidents(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return high- and critical-severity audit records."""
    return cls.get_queryset().filter(
        severity__in=(
            cls.MODEL.Severity.HIGH,
            cls.MODEL.Severity.CRITICAL,
        )
    )

@classmethod
def get_events_requiring_investigation(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Return records requiring investigation.

    These include high- or critical-severity events and events with
    failure, denied, or rejected outcomes.
    """
    return cls.get_queryset().filter(
        Q(
            severity__in=(
                cls.MODEL.Severity.HIGH,
                cls.MODEL.Severity.CRITICAL,
            )
        )
        | Q(
            outcome__in=(
                cls.MODEL.EventOutcome.FAILURE,
                cls.MODEL.EventOutcome.DENIED,
                cls.MODEL.EventOutcome.REJECTED,
            )
        )
    )

@classmethod
def get_successful_events(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return successfully completed audit events."""
    return cls.get_queryset().filter(
        outcome=cls.MODEL.EventOutcome.SUCCESS
    )

@classmethod
def get_failed_events(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return audit events with a failure outcome."""
    return cls.get_queryset().filter(
        outcome=cls.MODEL.EventOutcome.FAILURE
    )

@classmethod
def get_events_with_status_changes(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records where both statuses exist and differ."""
    return (
        cls.get_queryset()
        .exclude(previous_status="")
        .exclude(new_status="")
        .exclude(previous_status=Q(new_status=cls.MODEL._meta.get_field(
            "previous_status"
        )))
    )

@classmethod
def get_by_transaction_reference(
    cls,
    reference: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records matching an internal transaction reference."""
    return cls.get_queryset().filter(transaction_reference=reference)

@classmethod
def get_by_external_reference(
    cls,
    reference: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records matching an external provider reference."""
    return cls.get_queryset().filter(external_reference=reference)

@classmethod
def get_by_idempotency_key(
    cls,
    idempotency_key: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records associated with an idempotency key."""
    return cls.get_queryset().filter(idempotency_key=idempotency_key)

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records associated with a correlation identifier."""
    return cls.get_queryset().filter(correlation_id=correlation_id)

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records associated with an application request."""
    return cls.get_queryset().filter(request_id=request_id)

@classmethod
def get_by_provider(
    cls,
    provider: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records associated with a transaction provider."""
    return cls.get_queryset().filter(provider=provider)

@classmethod
def get_by_target(
    cls,
    target_type: str,
    target_identifier: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records associated with a particular target resource."""
    return cls.get_queryset().filter(
        target_type=target_type,
        target_identifier=target_identifier,
    )

@classmethod
def get_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Return records matching a machine-readable reason code."""
    return cls.get_queryset().filter(reason_code=reason_code)

@classmethod
def get_by_occurred_at_range(
    cls,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Return records within an event occurrence time range.

    Either boundary may be omitted. When both are provided, the start
    must not be later than the end.
    """
    if start is not None and end is not None and start > end:
        raise ValueError("The start datetime cannot be later than the end.")

    queryset = cls.get_queryset()

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset

@classmethod
def get_by_recorded_at_range(
    cls,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Return records within a persistence time range.

    Either boundary may be omitted. When both are provided, the start
    must not be later than the end.
    """
    if start is not None and end is not None and start > end:
        raise ValueError("The start datetime cannot be later than the end.")

    queryset = cls.get_queryset()

    if start is not None:
        queryset = queryset.filter(recorded_at__gte=start)

    if end is not None:
        queryset = queryset.filter(recorded_at__lte=end)

    return queryset

@classmethod
def search(
    cls,
    query: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Search common audit identifiers and descriptive fields.

    The search is case-insensitive and does not search JSON snapshots or
    metadata, which may contain sensitive structured information.
    """
    if not query or not query.strip():
        return cls.get_queryset().none()

    search_term = query.strip()

    return cls.get_queryset().filter(
        Q(event_type__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(transaction_reference__icontains=search_term)
        | Q(external_reference__icontains=search_term)
        | Q(idempotency_key__icontains=search_term)
        | Q(correlation_id__icontains=search_term)
        | Q(request_id__icontains=search_term)
        | Q(target_type__icontains=search_term)
        | Q(target_identifier__icontains=search_term)
        | Q(provider__icontains=search_term)
        | Q(source__icontains=search_term)
        | Q(reason_code__icontains=search_term)
        | Q(reason__icontains=search_term)
        | Q(actor_reference__icontains=search_term)
    )

@classmethod
def filter_by_criteria(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    transaction_id: UUID | str | None = None,
    actor_id: Any = None,
    actor_type: str | None = None,
    event_category: str | None = None,
    event_type: str | None = None,
    outcome: str | None = None,
    severity: str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
    target_type: str | None = None,
    target_identifier: str | None = None,
    transaction_reference: str | None = None,
    external_reference: str | None = None,
    idempotency_key: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    provider: str | None = None,
    source: str | None = None,
    reason_code: str | None = None,
    occurred_at_start: datetime | None = None,
    occurred_at_end: datetime | None = None,
    recorded_at_start: datetime | None = None,
    recorded_at_end: datetime | None = None,
    search_query: str | None = None,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Filter audit records using any combination of supported criteria.

    Unspecified or None criteria are ignored. Empty strings are treated
    as explicit values so callers can filter blank fields when needed.
    """
    if (
        occurred_at_start is not None
        and occurred_at_end is not None
        and occurred_at_start > occurred_at_end
    ):
        raise ValueError(
            "The occurred-at start datetime cannot be later than the end."
        )

    if (
        recorded_at_start is not None
        and recorded_at_end is not None
        and recorded_at_start > recorded_at_end
    ):
        raise ValueError(
            "The recorded-at start datetime cannot be later than the end."
        )

    filters = {
        "wallet_id": wallet_id,
        "transaction_id": transaction_id,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "event_category": event_category,
        "event_type": event_type,
        "outcome": outcome,
        "severity": severity,
        "previous_status": previous_status,
        "new_status": new_status,
        "target_type": target_type,
        "target_identifier": target_identifier,
        "transaction_reference": transaction_reference,
        "external_reference": external_reference,
        "idempotency_key": idempotency_key,
        "correlation_id": correlation_id,
        "request_id": request_id,
        "provider": provider,
        "source": source,
        "reason_code": reason_code,
    }

    queryset = cls.get_queryset().filter(
        **{
            field: value
            for field, value in filters.items()
            if value is not None
        }
    )

    if occurred_at_start is not None:
        queryset = queryset.filter(
            occurred_at__gte=occurred_at_start
        )

    if occurred_at_end is not None:
        queryset = queryset.filter(
            occurred_at__lte=occurred_at_end
        )

    if recorded_at_start is not None:
        queryset = queryset.filter(
            recorded_at__gte=recorded_at_start
        )

    if recorded_at_end is not None:
        queryset = queryset.filter(
            recorded_at__lte=recorded_at_end
        )

    if search_query is not None and search_query.strip():
        search_term = search_query.strip()
        queryset = queryset.filter(
            Q(event_type__icontains=search_term)
            | Q(description__icontains=search_term)
            | Q(transaction_reference__icontains=search_term)
            | Q(external_reference__icontains=search_term)
            | Q(idempotency_key__icontains=search_term)
            | Q(correlation_id__icontains=search_term)
            | Q(request_id__icontains=search_term)
            | Q(target_type__icontains=search_term)
            | Q(target_identifier__icontains=search_term)
            | Q(provider__icontains=search_term)
            | Q(source__icontains=search_term)
            | Q(reason_code__icontains=search_term)
            | Q(reason__icontains=search_term)
            | Q(actor_reference__icontains=search_term)
        )

    return queryset