from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)

class WalletSecurityAuditLogSelector:
"""
Query and retrieve wallet security audit records.

Provides reusable, composable selectors for security audit history,
filtering by wallet, actor, event classification, outcome, severity,
target, request context, and time range.

Selectors return QuerySets unless a method explicitly retrieves a
single record or an aggregate result.
"""

@staticmethod
def get_queryset() -> QuerySet[WalletSecurityAuditLog]:
    """Return the base queryset with related objects selected."""
    return WalletSecurityAuditLog.objects.select_related(
        "wallet",
        "actor",
    )

@classmethod
def all(cls) -> QuerySet[WalletSecurityAuditLog]:
    """Return all security audit records."""
    return cls.get_queryset()

@classmethod
def get_by_id(
    cls,
    audit_log_id: UUID | str,
) -> WalletSecurityAuditLog | None:
    """Retrieve a security audit record by its primary key."""
    return cls.get_queryset().filter(pk=audit_log_id).first()

@classmethod
def get_by_id_or_raise(
    cls,
    audit_log_id: UUID | str,
) -> WalletSecurityAuditLog:
    """Retrieve a security audit record or raise DoesNotExist."""
    return cls.get_queryset().get(pk=audit_log_id)

@classmethod
def filter_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return audit records associated with a wallet."""
    return cls.get_queryset().filter(wallet_id=wallet_id)

@classmethod
def filter_by_actor(
    cls,
    actor_id: Any,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return audit records attributed to an authenticated user."""
    return cls.get_queryset().filter(actor_id=actor_id)

@classmethod
def filter_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records attributed to a specific actor type."""
    return cls.get_queryset().filter(actor_type=actor_type)

@classmethod
def filter_by_actor_reference(
    cls,
    actor_reference: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records matching an external or service actor reference."""
    return cls.get_queryset().filter(
        actor_reference=actor_reference
    )

@classmethod
def filter_by_event_category(
    cls,
    event_category: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records belonging to an event category."""
    return cls.get_queryset().filter(
        event_category=event_category
    )

@classmethod
def filter_by_event_type(
    cls,
    event_type: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records matching an exact event type."""
    return cls.get_queryset().filter(event_type=event_type)

@classmethod
def filter_by_event_type_contains(
    cls,
    value: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records whose event type contains the supplied text."""
    return cls.get_queryset().filter(event_type__icontains=value)

@classmethod
def filter_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records with a specific event outcome."""
    return cls.get_queryset().filter(outcome=outcome)

@classmethod
def filter_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records with a specific severity."""
    return cls.get_queryset().filter(severity=severity)

@classmethod
def filter_security_incidents(
    cls,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return high- and critical-severity security incidents."""
    return cls.get_queryset().filter(
        severity__in=(
            WalletSecurityAuditLog.Severity.HIGH,
            WalletSecurityAuditLog.Severity.CRITICAL,
        )
    )

@classmethod
def filter_requiring_investigation(
    cls,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Return records requiring investigation.

    This follows the model property definition: high or critical
    severity, or a failure, denied, or blocked outcome.
    """
    return cls.get_queryset().filter(
        models_q_for_investigation()
    )

@classmethod
def filter_failed_events(
    cls,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records with a failure outcome."""
    return cls.get_queryset().filter(
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE
    )

@classmethod
def filter_denied_events(
    cls,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records with a denied outcome."""
    return cls.get_queryset().filter(
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED
    )

@classmethod
def filter_blocked_events(
    cls,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records with a blocked outcome."""
    return cls.get_queryset().filter(
        outcome=WalletSecurityAuditLog.EventOutcome.BLOCKED
    )

@classmethod
def filter_by_target(
    cls,
    target_type: str,
    target_identifier: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a specific target."""
    return cls.get_queryset().filter(
        target_type=target_type,
        target_identifier=target_identifier,
    )

@classmethod
def filter_by_target_type(
    cls,
    target_type: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a target type."""
    return cls.get_queryset().filter(target_type=target_type)

@classmethod
def filter_by_target_identifier(
    cls,
    target_identifier: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a target identifier."""
    return cls.get_queryset().filter(
        target_identifier=target_identifier
    )

@classmethod
def filter_by_security_event(
    cls,
    security_event_id: UUID | str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records linked to an originating security event."""
    return cls.get_queryset().filter(
        security_event_id=security_event_id
    )

@classmethod
def filter_by_device(
    cls,
    device_id: UUID | str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a device."""
    return cls.get_queryset().filter(device_id=device_id)

@classmethod
def filter_by_session(
    cls,
    session_reference: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a session reference."""
    return cls.get_queryset().filter(
        session_reference=session_reference
    )

@classmethod
def filter_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with a correlation identifier."""
    return cls.get_queryset().filter(correlation_id=correlation_id)

@classmethod
def filter_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records associated with an application request."""
    return cls.get_queryset().filter(request_id=request_id)

@classmethod
def filter_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records originating from an IP address."""
    return cls.get_queryset().filter(ip_address=ip_address)

@classmethod
def filter_by_source(
    cls,
    source: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records created by a specific source component."""
    return cls.get_queryset().filter(source=source)

@classmethod
def filter_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records matching a machine-readable reason code."""
    return cls.get_queryset().filter(reason_code=reason_code)

@classmethod
def filter_by_occurred_range(
    cls,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Return records within an occurrence-time range.

    Both boundaries are inclusive. Either boundary may be omitted.
    """
    queryset = cls.get_queryset()

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset

@classmethod
def filter_by_recorded_range(
    cls,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Return records within a persistence-time range.

    Both boundaries are inclusive. Either boundary may be omitted.
    """
    queryset = cls.get_queryset()

    if start is not None:
        queryset = queryset.filter(recorded_at__gte=start)

    if end is not None:
        queryset = queryset.filter(recorded_at__lte=end)

    return queryset

@classmethod
def filter_recent(
    cls,
    *,
    since: datetime | None = None,
    limit: int | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Return the most recent audit records.

    If ``since`` is omitted, the current time is used as the upper
    boundary and no lower time boundary is applied. ``limit`` is
    optional and must be a positive integer when supplied.
    """
    queryset = cls.get_queryset()

    if since is not None:
        queryset = queryset.filter(occurred_at__gte=since)

    queryset = queryset.order_by("-occurred_at", "-recorded_at")

    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")
        queryset = queryset[:limit]

    return queryset

@classmethod
def filter_current_period(
    cls,
    *,
    start: datetime,
    end: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return records in a specified period."""
    return cls.filter_by_occurred_range(
        start=start,
        end=end or timezone.now(),
    )

@classmethod
def search(
    cls,
    term: str,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Search common human-readable audit fields.

    The search deliberately excludes JSON metadata and state snapshots
    to avoid broad, potentially expensive JSON queries.
    """
    from django.db.models import Q

    if not term or not term.strip():
        return cls.get_queryset().none()

    normalized_term = term.strip()

    return cls.get_queryset().filter(
        Q(event_type__icontains=normalized_term)
        | Q(description__icontains=normalized_term)
        | Q(actor_reference__icontains=normalized_term)
        | Q(target_type__icontains=normalized_term)
        | Q(target_identifier__icontains=normalized_term)
        | Q(session_reference__icontains=normalized_term)
        | Q(correlation_id__icontains=normalized_term)
        | Q(request_id__icontains=normalized_term)
        | Q(source__icontains=normalized_term)
        | Q(reason_code__icontains=normalized_term)
        | Q(reason__icontains=normalized_term)
        | Q(ip_address__icontains=normalized_term)
    )

@classmethod
def filter_by_criteria(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    actor_id: Any = None,
    actor_type: str | None = None,
    actor_reference: str | None = None,
    event_category: str | None = None,
    event_type: str | None = None,
    outcome: str | None = None,
    severity: str | None = None,
    target_type: str | None = None,
    target_identifier: str | None = None,
    security_event_id: UUID | str | None = None,
    device_id: UUID | str | None = None,
    session_reference: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    source: str | None = None,
    reason_code: str | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
    recorded_after: datetime | None = None,
    recorded_before: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Apply multiple optional exact-match and time-range criteria.

    ``None`` means that a criterion is not applied. Empty strings are
    valid explicit values and are therefore retained as filters.
    """
    filters: dict[str, Any] = {
        "wallet_id": wallet_id,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "actor_reference": actor_reference,
        "event_category": event_category,
        "event_type": event_type,
        "outcome": outcome,
        "severity": severity,
        "target_type": target_type,
        "target_identifier": target_identifier,
        "security_event_id": security_event_id,
        "device_id": device_id,
        "session_reference": session_reference,
        "correlation_id": correlation_id,
        "request_id": request_id,
        "ip_address": ip_address,
        "source": source,
        "reason_code": reason_code,
    }

    queryset = cls.get_queryset().filter(
        **{
            field_name: value
            for field_name, value in filters.items()
            if value is not None
        }
    )

    if occurred_after is not None:
        queryset = queryset.filter(
            occurred_at__gte=occurred_after
        )

    if occurred_before is not None:
        queryset = queryset.filter(
            occurred_at__lte=occurred_before
        )

    if recorded_after is not None:
        queryset = queryset.filter(
            recorded_at__gte=recorded_after
        )

    if recorded_before is not None:
        queryset = queryset.filter(
            recorded_at__lte=recorded_before
        )

    return queryset

@classmethod
def for_wallet_security_review(
    cls,
    wallet_id: UUID | str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """
    Return a wallet's security audit history for review.

    Results are ordered chronologically in descending occurrence order.
    """
    queryset = cls.filter_by_wallet(wallet_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.order_by("-occurred_at", "-recorded_at")

@classmethod
def for_actor_security_review(
    cls,
    actor_id: Any,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return an actor's security audit history for review."""
    queryset = cls.filter_by_actor(actor_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.order_by("-occurred_at", "-recorded_at")

@classmethod
def latest_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> WalletSecurityAuditLog | None:
    """Return the latest security audit record for a wallet."""
    return cls.filter_by_wallet(wallet_id).order_by(
        "-occurred_at",
        "-recorded_at",
    ).first()

@classmethod
def latest_for_actor(
    cls,
    actor_id: Any,
) -> WalletSecurityAuditLog | None:
    """Return the latest security audit record for an actor."""
    return cls.filter_by_actor(actor_id).order_by(
        "-occurred_at",
        "-recorded_at",
    ).first()

@classmethod
def latest_security_incidents(
    cls,
    *,
    limit: int = 100,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return the latest high- and critical-severity incidents."""
    if limit <= 0:
        raise ValueError("limit must be a positive integer.")

    return cls.filter_security_incidents().order_by(
        "-occurred_at",
        "-recorded_at",
    )[:limit]

@classmethod
def latest_events_requiring_investigation(
    cls,
    *,
    limit: int = 100,
) -> QuerySet[WalletSecurityAuditLog]:
    """Return the latest events that meet investigation criteria."""
    if limit <= 0:
        raise ValueError("limit must be a positive integer.")

    return cls.filter_requiring_investigation().order_by(
        "-occurred_at",
        "-recorded_at",
    )[:limit]

def models_q_for_investigation():
"""
Build the predicate matching WalletSecurityAuditLog.requires_investigation.

Kept as a small helper so the selector uses the database for filtering
rather than loading records and evaluating Python properties.
"""
from django.db.models import Q

return (
    Q(
        severity__in=(
            WalletSecurityAuditLog.Severity.HIGH,
            WalletSecurityAuditLog.Severity.CRITICAL,
        )
    )
    | Q(
        outcome__in=(
            WalletSecurityAuditLog.EventOutcome.FAILURE,
            WalletSecurityAuditLog.EventOutcome.DENIED,
            WalletSecurityAuditLog.EventOutcome.BLOCKED,
        )
    )
)