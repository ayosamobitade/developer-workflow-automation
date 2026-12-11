from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Count, QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)

class WalletAccessLogSelector:
"""Query operations for wallet access audit records.

Selectors are read-only: they expose optimized querysets and retrieval
methods without creating, updating, or deleting audit records.
"""

@staticmethod
def get_queryset() -> QuerySet[WalletAccessLog]:
    """Return the default ordered wallet access log queryset."""
    return WalletAccessLog.objects.all()

@staticmethod
def get_by_id(
    log_id: UUID,
) -> WalletAccessLog | None:
    """Retrieve an access log by its UUID."""
    return WalletAccessLog.objects.filter(pk=log_id).first()

@staticmethod
def get_by_wallet(
    wallet_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Return access events associated with a wallet."""
    return WalletAccessLog.objects.filter(wallet_id=wallet_id)

@staticmethod
def get_by_actor(
    actor_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Return access events initiated by an actor UUID."""
    return WalletAccessLog.objects.filter(actor_id=actor_id)

@staticmethod
def get_by_actor_reference(
    actor_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Return access events matching an external actor reference."""
    return WalletAccessLog.objects.filter(
        actor_reference=actor_reference,
    )

@staticmethod
def get_by_actor_type(
    actor_type: str,
) -> QuerySet[WalletAccessLog]:
    """Return access events for a particular actor type."""
    return WalletAccessLog.objects.filter(actor_type=actor_type)

@staticmethod
def get_by_action(
    action: str,
) -> QuerySet[WalletAccessLog]:
    """Return access events matching an action."""
    return WalletAccessLog.objects.filter(action=action)

@staticmethod
def get_by_outcome(
    outcome: str,
) -> QuerySet[WalletAccessLog]:
    """Return access events matching an outcome."""
    return WalletAccessLog.objects.filter(outcome=outcome)

@staticmethod
def get_by_access_method(
    access_method: str,
) -> QuerySet[WalletAccessLog]:
    """Return access events matching an access method."""
    return WalletAccessLog.objects.filter(
        access_method=access_method,
    )

@staticmethod
def get_by_policy(
    access_policy_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with an access policy."""
    return WalletAccessLog.objects.filter(
        access_policy_id=access_policy_id,
    )

@staticmethod
def get_by_assignment(
    access_assignment_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with an access assignment."""
    return WalletAccessLog.objects.filter(
        access_assignment_id=access_assignment_id,
    )

@staticmethod
def get_by_session(
    session_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with a session."""
    return WalletAccessLog.objects.filter(
        session_reference=session_reference,
    )

@staticmethod
def get_by_request(
    request_id: str,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with a request correlation ID."""
    return WalletAccessLog.objects.filter(request_id=request_id)

@staticmethod
def get_by_ip_address(
    ip_address: str,
) -> QuerySet[WalletAccessLog]:
    """Return events originating from an IP address."""
    return WalletAccessLog.objects.filter(ip_address=ip_address)

@staticmethod
def get_by_device(
    device_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with a device reference."""
    return WalletAccessLog.objects.filter(
        device_reference=device_reference,
    )

@staticmethod
def get_by_reason_code(
    reason_code: str,
) -> QuerySet[WalletAccessLog]:
    """Return events matching a machine-readable reason code."""
    return WalletAccessLog.objects.filter(reason_code=reason_code)

@staticmethod
def get_security_relevant() -> QuerySet[WalletAccessLog]:
    """Return denied, failed, challenged, and blocked access events."""
    return WalletAccessLog.objects.filter(
        outcome__in=(
            WalletAccessLog.Outcome.DENIED,
            WalletAccessLog.Outcome.FAILED,
            WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
            WalletAccessLog.Outcome.BLOCKED,
        )
    )

@staticmethod
def get_successful() -> QuerySet[WalletAccessLog]:
    """Return successful access events."""
    return WalletAccessLog.objects.filter(
        outcome=WalletAccessLog.Outcome.SUCCESS,
    )

@staticmethod
def get_denied() -> QuerySet[WalletAccessLog]:
    """Return denied access events."""
    return WalletAccessLog.objects.filter(
        outcome=WalletAccessLog.Outcome.DENIED,
    )

@staticmethod
def get_failed() -> QuerySet[WalletAccessLog]:
    """Return failed access events."""
    return WalletAccessLog.objects.filter(
        outcome=WalletAccessLog.Outcome.FAILED,
    )

@staticmethod
def get_blocked() -> QuerySet[WalletAccessLog]:
    """Return blocked access events."""
    return WalletAccessLog.objects.filter(
        outcome=WalletAccessLog.Outcome.BLOCKED,
    )

@staticmethod
def get_challenge_required() -> QuerySet[WalletAccessLog]:
    """Return events requiring additional verification."""
    return WalletAccessLog.objects.filter(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
    )

@staticmethod
def get_requiring_additional_verification(
    *,
    verification_method: str | None = None,
) -> QuerySet[WalletAccessLog]:
    """Return events flagged for additional verification."""
    queryset = WalletAccessLog.objects.filter(
        requires_additional_verification=True,
    )

    if verification_method is not None:
        queryset = queryset.filter(
            verification_method=verification_method,
        )

    return queryset

@staticmethod
def get_anonymous_events() -> QuerySet[WalletAccessLog]:
    """Return access events initiated by anonymous actors."""
    return WalletAccessLog.objects.filter(
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
    )

@staticmethod
def get_by_verification_reference(
    verification_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Return events associated with a verification attempt."""
    return WalletAccessLog.objects.filter(
        verification_reference=verification_reference,
    )

@staticmethod
def get_by_response_status(
    response_status_code: int,
) -> QuerySet[WalletAccessLog]:
    """Return events with an exact HTTP response status."""
    return WalletAccessLog.objects.filter(
        response_status_code=response_status_code,
    )

@staticmethod
def get_by_http_method(
    http_method: str,
) -> QuerySet[WalletAccessLog]:
    """Return events matching an HTTP method, case-insensitively."""
    return WalletAccessLog.objects.filter(
        http_method__iexact=http_method,
    )

@staticmethod
def get_by_endpoint(
    endpoint: str,
) -> QuerySet[WalletAccessLog]:
    """Return events for an exact endpoint."""
    return WalletAccessLog.objects.filter(endpoint=endpoint)

@staticmethod
def get_in_time_range(
    start: datetime,
    end: datetime,
) -> QuerySet[WalletAccessLog]:
    """Return events occurring within an inclusive time range."""
    if start > end:
        raise ValueError("The start datetime must not be after the end.")

    return WalletAccessLog.objects.filter(
        occurred_at__gte=start,
        occurred_at__lte=end,
    )

@staticmethod
def get_since(
    start: datetime,
) -> QuerySet[WalletAccessLog]:
    """Return events occurring at or after a datetime."""
    return WalletAccessLog.objects.filter(occurred_at__gte=start)

@staticmethod
def get_until(
    end: datetime,
) -> QuerySet[WalletAccessLog]:
    """Return events occurring at or before a datetime."""
    return WalletAccessLog.objects.filter(occurred_at__lte=end)

@staticmethod
def get_recent(
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Return the most recent access events."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    return WalletAccessLog.objects.all()[:limit]

@staticmethod
def get_recent_for_wallet(
    wallet_id: UUID,
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Return the most recent events for a wallet."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    return WalletAccessLog.objects.filter(
        wallet_id=wallet_id,
    )[:limit]

@staticmethod
def get_recent_for_actor(
    actor_id: UUID,
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Return the most recent events for an actor."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    return WalletAccessLog.objects.filter(
        actor_id=actor_id,
    )[:limit]

@staticmethod
def filter_logs(
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    actor_type: str | None = None,
    actor_reference: str | None = None,
    action: str | None = None,
    outcome: str | None = None,
    access_method: str | None = None,
    access_policy_id: UUID | None = None,
    access_assignment_id: UUID | None = None,
    session_reference: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    device_reference: str | None = None,
    reason_code: str | None = None,
    response_status_code: int | None = None,
    requires_additional_verification: bool | None = None,
    verification_method: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletAccessLog]:
    """Apply optional exact-match and time-range filters."""
    if start is not None and end is not None and start > end:
        raise ValueError("The start datetime must not be after the end.")

    filters: dict[str, Any] = {
        "wallet_id": wallet_id,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "actor_reference": actor_reference,
        "action": action,
        "outcome": outcome,
        "access_method": access_method,
        "access_policy_id": access_policy_id,
        "access_assignment_id": access_assignment_id,
        "session_reference": session_reference,
        "request_id": request_id,
        "ip_address": ip_address,
        "device_reference": device_reference,
        "reason_code": reason_code,
        "response_status_code": response_status_code,
        "requires_additional_verification": (
            requires_additional_verification
        ),
        "verification_method": verification_method,
    }

    queryset = WalletAccessLog.objects.all().filter(
        **{
            field: value
            for field, value in filters.items()
            if value is not None
        }
    )

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset

@staticmethod
def search(
    search_term: str,
) -> QuerySet[WalletAccessLog]:
    """Search textual audit identifiers and descriptions."""
    term = search_term.strip()

    if not term:
        return WalletAccessLog.objects.none()

    from django.db.models import Q

    return WalletAccessLog.objects.filter(
        Q(actor_reference__icontains=term)
        | Q(session_reference__icontains=term)
        | Q(request_id__icontains=term)
        | Q(device_reference__icontains=term)
        | Q(endpoint__icontains=term)
        | Q(reason_code__icontains=term)
        | Q(reason__icontains=term)
        | Q(user_agent__icontains=term)
        | Q(verification_reference__icontains=term)
    )

@staticmethod
def get_wallet_activity_summary(
    wallet_id: UUID,
) -> dict[str, int]:
    """Return action and outcome counts for a wallet."""
    queryset = WalletAccessLog.objects.filter(wallet_id=wallet_id)

    return {
        "total": queryset.count(),
        "successful": queryset.filter(
            outcome=WalletAccessLog.Outcome.SUCCESS,
        ).count(),
        "denied": queryset.filter(
            outcome=WalletAccessLog.Outcome.DENIED,
        ).count(),
        "failed": queryset.filter(
            outcome=WalletAccessLog.Outcome.FAILED,
        ).count(),
        "blocked": queryset.filter(
            outcome=WalletAccessLog.Outcome.BLOCKED,
        ).count(),
        "challenge_required": queryset.filter(
            outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        ).count(),
    }

@staticmethod
def get_outcome_counts(
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by outcome."""
    queryset = WalletAccessLog.objects.all()

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if actor_id is not None:
        queryset = queryset.filter(actor_id=actor_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.values("outcome").annotate(
        total=Count("id"),
    ).order_by("outcome")

@staticmethod
def get_action_counts(
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by action."""
    queryset = WalletAccessLog.objects.all()

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if actor_id is not None:
        queryset = queryset.filter(actor_id=actor_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.values("action").annotate(
        total=Count("id"),
    ).order_by("action")

@staticmethod
def get_access_method_counts(
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by access method."""
    queryset = WalletAccessLog.objects.all()

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.values("access_method").annotate(
        total=Count("id"),
    ).order_by("access_method")

@staticmethod
def get_actor_type_counts(
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by actor type."""
    queryset = WalletAccessLog.objects.all()

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.values("actor_type").annotate(
        total=Count("id"),
    ).order_by("actor_type")

@staticmethod
def get_distinct_actor_ids(
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return distinct non-null actor UUIDs."""
    queryset = WalletAccessLog.objects.filter(
        actor_id__isnull=False,
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.order_by().values_list(
        "actor_id",
        flat=True,
    ).distinct()

@staticmethod
def get_distinct_ip_addresses(
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return distinct non-null IP addresses."""
    queryset = WalletAccessLog.objects.filter(
        ip_address__isnull=False,
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.order_by().values_list(
        "ip_address",
        flat=True,
    ).distinct()

@staticmethod
def get_suspicious_activity(
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletAccessLog]:
    """Return security-relevant events, optionally scoped by wallet,
    actor, and occurrence time.
    """
    queryset = WalletAccessLogSelector.get_security_relevant()

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if actor_id is not None:
        queryset = queryset.filter(actor_id=actor_id)

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset

@staticmethod
def get_by_metadata_value(
    *,
    field: str,
    key: str,
    value: Any,
) -> QuerySet[WalletAccessLog]:
    """Filter logs by a top-level JSON metadata key.

    The field argument is restricted to the two JSON fields on the
    model to prevent arbitrary ORM field traversal.
    """
    if field not in {"request_metadata", "event_metadata"}:
        raise ValueError(
            "field must be 'request_metadata' or 'event_metadata'."
        )

    return WalletAccessLog.objects.filter(
        **{f"{field}__{key}": value}
    )

@staticmethod
def get_queryset_for_export(
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletAccessLog]:
    """Return a bounded-field queryset suitable for audit exports."""
    queryset = WalletAccessLogSelector.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
        end=end,
    )

    return queryset.only(
        "id",
        "wallet_id",
        "actor_id",
        "actor_type",
        "actor_reference",
        "action",
        "outcome",
        "access_method",
        "access_policy_id",
        "access_assignment_id",
        "session_reference",
        "request_id",
        "ip_address",
        "endpoint",
        "http_method",
        "response_status_code",
        "reason_code",
        "reason",
        "requires_additional_verification",
        "verification_method",
        "verification_reference",
        "occurred_at",
        "created_at",
    )

@staticmethod
def get_events_for_security_review(
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 500,
) -> QuerySet[WalletAccessLog]:
    """Return recent security-relevant events for review."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    queryset = WalletAccessLogSelector.get_security_relevant()

    if start is not None:
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        queryset = queryset.filter(occurred_at__lte=end)

    return queryset.select_related().order_by(
        "-occurred_at",
        "-id",
    )[:limit]