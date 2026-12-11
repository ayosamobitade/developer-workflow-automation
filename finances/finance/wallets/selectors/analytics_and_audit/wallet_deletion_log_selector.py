from future import annotations

from datetime import datetime
from typing import Any

from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)

class WalletDeletionLogSelector:
"""Read-oriented queries for wallet deletion audit records.

Selectors centralize filtering and query optimization for deletion logs.
They do not mutate records or apply business-process transitions.
"""

@staticmethod
def base_queryset() -> QuerySet[WalletDeletionLog]:
    """Return the default deletion-log queryset."""
    return WalletDeletionLog.objects.all()

@classmethod
def optimized_queryset(cls) -> QuerySet[WalletDeletionLog]:
    """Return deletion logs with related users and wallets loaded."""
    return cls.base_queryset().select_related(
        "wallet",
        "actor",
        "approved_by",
    )

@classmethod
def get_by_id(
    cls,
    log_id: Any,
) -> WalletDeletionLog | None:
    """Retrieve a deletion log by its primary key."""
    return cls.optimized_queryset().filter(pk=log_id).first()

@classmethod
def get_by_reference(
    cls,
    deletion_reference: str,
) -> WalletDeletionLog | None:
    """Retrieve a deletion log by its unique operation reference."""
    if not deletion_reference:
        return None

    return cls.optimized_queryset().filter(
        deletion_reference=deletion_reference
    ).first()

@classmethod
def get_by_wallet(
    cls,
    wallet: Any,
) -> QuerySet[WalletDeletionLog]:
    """Return deletion logs associated with a wallet instance or ID."""
    wallet_id = getattr(wallet, "pk", wallet)

    if wallet_id is None:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(wallet_id=wallet_id)

@classmethod
def get_by_wallet_reference(
    cls,
    wallet_reference: str,
) -> QuerySet[WalletDeletionLog]:
    """Find historical logs using the preserved wallet reference."""
    if not wallet_reference:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        wallet_reference=wallet_reference
    )

@classmethod
def get_by_wallet_identifier(
    cls,
    wallet_identifier: str,
) -> QuerySet[WalletDeletionLog]:
    """Find historical logs using the preserved wallet identifier."""
    if not wallet_identifier:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        wallet_identifier=wallet_identifier
    )

@classmethod
def get_by_actor(
    cls,
    actor: Any,
) -> QuerySet[WalletDeletionLog]:
    """Return deletion operations initiated by a user or actor ID."""
    actor_id = getattr(actor, "pk", actor)

    if actor_id is None:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(actor_id=actor_id)

@classmethod
def get_by_approver(
    cls,
    approver: Any,
) -> QuerySet[WalletDeletionLog]:
    """Return deletion operations approved by a user or user ID."""
    approver_id = getattr(approver, "pk", approver)

    if approver_id is None:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        approved_by_id=approver_id
    )

@classmethod
def get_by_deletion_type(
    cls,
    deletion_type: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by their category."""
    if not deletion_type:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        deletion_type=deletion_type
    )

@classmethod
def get_by_scope(
    cls,
    deletion_scope: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by affected entity scope."""
    if not deletion_scope:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        deletion_scope=deletion_scope
    )

@classmethod
def get_by_method(
    cls,
    deletion_method: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by deletion method."""
    if not deletion_method:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        deletion_method=deletion_method
    )

@classmethod
def get_by_status(
    cls,
    status: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by lifecycle status."""
    if not status:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(status=status)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by execution outcome."""
    if not outcome:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(outcome=outcome)

@classmethod
def get_by_data_disposition(
    cls,
    data_disposition: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter operations by the disposition of affected data."""
    if not data_disposition:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        data_disposition=data_disposition
    )

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion operations by severity."""
    if not severity:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(severity=severity)

@classmethod
def get_permanent_deletions(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return operations marked as permanent."""
    return cls.optimized_queryset().filter(is_permanent=True)

@classmethod
def get_approval_required(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return deletion operations requiring approval."""
    return cls.optimized_queryset().filter(
        requires_approval=True
    )

@classmethod
def get_pending_approvals(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return approval-required operations not yet approved or rejected."""
    return (
        cls.optimized_queryset()
        .filter(
            requires_approval=True,
            approved_at__isnull=True,
        )
        .exclude(
            status__in=(
                WalletDeletionLog.Status.REJECTED,
                WalletDeletionLog.Status.CANCELLED,
            )
        )
    )

@classmethod
def get_under_legal_hold(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return deletion records subject to a legal or regulatory hold."""
    return cls.optimized_queryset().filter(
        legal_hold_applied=True
    )

@classmethod
def get_retention_due(
    cls,
    *,
    as_of: datetime | None = None,
) -> QuerySet[WalletDeletionLog]:
    """Return records whose retention deadline has elapsed.

    Records under legal hold are excluded because their data cannot
    be purged while the hold remains active.
    """
    reference_time = as_of or datetime.now().astimezone()

    return cls.optimized_queryset().filter(
        retention_until__isnull=False,
        retention_until__lte=reference_time,
        legal_hold_applied=False,
    )

@classmethod
def get_purge_candidates(
    cls,
    *,
    as_of: datetime | None = None,
) -> QuerySet[WalletDeletionLog]:
    """Return completed records eligible for data purging.

    This is a read-only candidate query. It does not authorize or
    execute a purge operation.
    """
    reference_time = as_of or datetime.now().astimezone()

    return cls.optimized_queryset().filter(
        status__in=(
            WalletDeletionLog.Status.COMPLETED,
            WalletDeletionLog.Status.PARTIAL,
        ),
        retention_until__isnull=False,
        retention_until__lte=reference_time,
        legal_hold_applied=False,
        purged_at__isnull=True,
    )

@classmethod
def get_failed_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return failed deletion operations."""
    return cls.optimized_queryset().filter(
        status=WalletDeletionLog.Status.FAILED,
        outcome=WalletDeletionLog.Outcome.FAILURE,
    )

@classmethod
def get_incomplete_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return operations that have not reached a terminal status."""
    terminal_statuses = (
        WalletDeletionLog.Status.COMPLETED,
        WalletDeletionLog.Status.FAILED,
        WalletDeletionLog.Status.PARTIAL,
        WalletDeletionLog.Status.REJECTED,
        WalletDeletionLog.Status.CANCELLED,
    )

    return (
        cls.optimized_queryset()
        .exclude(status__in=terminal_statuses)
        .order_by("requested_at", "recorded_at")
    )

@classmethod
def get_partially_completed_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return operations with partial execution results."""
    return cls.optimized_queryset().filter(
        status=WalletDeletionLog.Status.PARTIAL
    )

@classmethod
def get_cancelled_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return cancelled deletion requests."""
    return cls.optimized_queryset().filter(
        status=WalletDeletionLog.Status.CANCELLED
    )

@classmethod
def get_rejected_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return rejected deletion requests."""
    return cls.optimized_queryset().filter(
        status=WalletDeletionLog.Status.REJECTED
    )

@classmethod
def get_anonymized_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return records for operations that have been anonymized."""
    return cls.optimized_queryset().filter(
        anonymized_at__isnull=False
    )

@classmethod
def get_purged_operations(
    cls,
) -> QuerySet[WalletDeletionLog]:
    """Return records for operations that have been purged."""
    return cls.optimized_queryset().filter(
        purged_at__isnull=False
    )

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletDeletionLog]:
    """Find deletion operations linked by a correlation identifier."""
    if not correlation_id:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        correlation_id=correlation_id
    )

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletDeletionLog]:
    """Find deletion operations linked to an application request."""
    if not request_id:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(request_id=request_id)

@classmethod
def get_by_source(
    cls,
    source: str,
) -> QuerySet[WalletDeletionLog]:
    """Filter deletion records by originating application component."""
    if not source:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(source=source)

@classmethod
def get_requested_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletDeletionLog]:
    """Return operations requested within an inclusive time range."""
    if start > end:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        requested_at__gte=start,
        requested_at__lte=end,
    )

@classmethod
def get_completed_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletDeletionLog]:
    """Return operations completed within an inclusive time range."""
    if start > end:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        completed_at__isnull=False,
        completed_at__gte=start,
        completed_at__lte=end,
    )

@classmethod
def search(
    cls,
    term: str,
) -> QuerySet[WalletDeletionLog]:
    """Search common human-readable deletion audit identifiers."""
    normalized_term = (term or "").strip()

    if not normalized_term:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().filter(
        models_q_search(normalized_term)
    )

@classmethod
def filter_records(
    cls,
    *,
    wallet: Any = None,
    actor: Any = None,
    approved_by: Any = None,
    deletion_type: str | None = None,
    deletion_scope: str | None = None,
    deletion_method: str | None = None,
    status: str | None = None,
    outcome: str | None = None,
    data_disposition: str | None = None,
    severity: str | None = None,
    is_permanent: bool | None = None,
    requires_approval: bool | None = None,
    legal_hold_applied: bool | None = None,
    requested_from: datetime | None = None,
    requested_to: datetime | None = None,
    completed_from: datetime | None = None,
    completed_to: datetime | None = None,
    source: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
) -> QuerySet[WalletDeletionLog]:
    """Apply optional exact-match and date-range filters.

    ``None`` means a filter is not applied. Empty strings are ignored.
    Invalid date ranges return an empty queryset.
    """
    queryset = cls.optimized_queryset()

    if wallet is not None:
        queryset = queryset.filter(
            wallet_id=getattr(wallet, "pk", wallet)
        )

    if actor is not None:
        queryset = queryset.filter(
            actor_id=getattr(actor, "pk", actor)
        )

    if approved_by is not None:
        queryset = queryset.filter(
            approved_by_id=getattr(approved_by, "pk", approved_by)
        )

    exact_filters = {
        "deletion_type": deletion_type,
        "deletion_scope": deletion_scope,
        "deletion_method": deletion_method,
        "status": status,
        "outcome": outcome,
        "data_disposition": data_disposition,
        "severity": severity,
        "source": source,
        "correlation_id": correlation_id,
        "request_id": request_id,
    }

    for field_name, value in exact_filters.items():
        if value:
            queryset = queryset.filter(
                **{field_name: value}
            )

    boolean_filters = {
        "is_permanent": is_permanent,
        "requires_approval": requires_approval,
        "legal_hold_applied": legal_hold_applied,
    }

    for field_name, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(
                **{field_name: value}
            )

    if requested_from is not None:
        queryset = queryset.filter(
            requested_at__gte=requested_from
        )

    if requested_to is not None:
        queryset = queryset.filter(
            requested_at__lte=requested_to
        )

    if completed_from is not None:
        queryset = queryset.filter(
            completed_at__gte=completed_from
        )

    if completed_to is not None:
        queryset = queryset.filter(
            completed_at__lte=completed_to
        )

    if (
        requested_from is not None
        and requested_to is not None
        and requested_from > requested_to
    ):
        return queryset.none()

    if (
        completed_from is not None
        and completed_to is not None
        and completed_from > completed_to
    ):
        return queryset.none()

    return queryset

@classmethod
def list_recent(
    cls,
    *,
    limit: int = 100,
) -> QuerySet[WalletDeletionLog]:
    """Return the most recently requested deletion operations."""
    if limit <= 0:
        return cls.optimized_queryset().none()

    return cls.optimized_queryset().order_by(
        "-requested_at",
        "-recorded_at",
    )[:limit]

@classmethod
def list_for_wallet(
    cls,
    wallet: Any,
    *,
    limit: int | None = None,
) -> QuerySet[WalletDeletionLog]:
    """Return a wallet's deletion history, newest request first."""
    queryset = cls.get_by_wallet(wallet).order_by(
        "-requested_at",
        "-recorded_at",
    )

    if limit is not None:
        if limit <= 0:
            return queryset.none()
        queryset = queryset[:limit]

    return queryset

def models_q_search(term: str):
"""Build a case-insensitive search expression for deletion records."""
from django.db.models import Q

return (
    Q(deletion_reference__icontains=term)
    | Q(wallet_reference__icontains=term)
    | Q(wallet_identifier__icontains=term)
    | Q(reason__icontains=term)
    | Q(description__icontains=term)
    | Q(rejection_reason__icontains=term)
    | Q(failure_reason__icontains=term)
    | Q(approval_reference__icontains=term)
    | Q(correlation_id__icontains=term)
    | Q(request_id__icontains=term)
    | Q(source__icontains=term)
)