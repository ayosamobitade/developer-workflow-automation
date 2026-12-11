from future import annotations

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Count, QuerySet, Q
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)

class WalletActivityLogSelector:
"""
Read-only query operations for wallet activity logs.

The selector centralizes filtering, chronological retrieval, aggregation,
and activity-history search without introducing dependencies on wallet,
actor, or related domain models.
"""

@classmethod
def get_queryset(cls) -> QuerySet[WalletActivityLog]:
    """Return all activity logs using the model's default ordering."""
    return WalletActivityLog.objects.all()

@classmethod
def get_by_id(
    cls,
    activity_log_id: UUID | str,
) -> WalletActivityLog | None:
    """Retrieve an activity log by its UUID."""
    return cls.get_queryset().filter(pk=activity_log_id).first()

@classmethod
def get_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a wallet."""
    return cls.get_queryset().filter(wallet_id=wallet_id)

@classmethod
def get_by_actor(
    cls,
    actor_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs initiated by an actor UUID."""
    return cls.get_queryset().filter(actor_id=actor_id)

@classmethod
def get_by_actor_reference(
    cls,
    actor_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs matching an actor's external reference."""
    return cls.get_queryset().filter(actor_reference=actor_reference)

@classmethod
def get_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs for a specific actor category."""
    return cls.get_queryset().filter(actor_type=actor_type)

@classmethod
def get_by_activity_type(
    cls,
    activity_type: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs for a specific activity type."""
    return cls.get_queryset().filter(activity_type=activity_type)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs with a specific outcome."""
    return cls.get_queryset().filter(outcome=outcome)

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs with a specific severity."""
    return cls.get_queryset().filter(severity=severity)

@classmethod
def get_by_source(
    cls,
    source: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs originating from a specific source."""
    return cls.get_queryset().filter(source=source)

@classmethod
def get_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs matching a business reason code."""
    return cls.get_queryset().filter(reason_code=reason_code)

@classmethod
def get_by_reference(
    cls,
    reference: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs matching a human-readable reference."""
    return cls.get_queryset().filter(reference=reference)

@classmethod
def get_by_reference_type(
    cls,
    reference_type: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a related object type."""
    return cls.get_queryset().filter(reference_type=reference_type)

@classmethod
def get_by_reference_id(
    cls,
    reference_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a related object UUID."""
    return cls.get_queryset().filter(reference_id=reference_id)

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a request identifier."""
    return cls.get_queryset().filter(request_id=request_id)

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a correlation identifier."""
    return cls.get_queryset().filter(correlation_id=correlation_id)

@classmethod
def get_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs originating from an IP address."""
    return cls.get_queryset().filter(ip_address=ip_address)

@classmethod
def get_by_device_reference(
    cls,
    device_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a device reference."""
    return cls.get_queryset().filter(device_reference=device_reference)

@classmethod
def get_by_session_reference(
    cls,
    session_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs associated with a session reference."""
    return cls.get_queryset().filter(session_reference=session_reference)

@classmethod
def get_by_activity_reference(
    cls,
    reference_type: str,
    reference_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs for a specific related object."""
    return cls.get_queryset().filter(
        reference_type=reference_type,
        reference_id=reference_id,
    )

@classmethod
def get_anonymous_activity(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs initiated by anonymous actors."""
    return cls.get_queryset().filter(
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        actor_id__isnull=True,
    )

@classmethod
def get_successful(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return successfully completed activity logs."""
    return cls.get_by_outcome(WalletActivityLog.Outcome.SUCCESS)

@classmethod
def get_failed(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return failed activity logs."""
    return cls.get_by_outcome(WalletActivityLog.Outcome.FAILED)

@classmethod
def get_denied(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return denied activity logs."""
    return cls.get_by_outcome(WalletActivityLog.Outcome.DENIED)

@classmethod
def get_pending(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return pending activity logs."""
    return cls.get_by_outcome(WalletActivityLog.Outcome.PENDING)

@classmethod
def get_partially_completed(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return partially completed activity logs."""
    return cls.get_by_outcome(
        WalletActivityLog.Outcome.PARTIALLY_COMPLETED
    )

@classmethod
def get_cancelled(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return cancelled activity logs."""
    return cls.get_by_outcome(WalletActivityLog.Outcome.CANCELLED)

@classmethod
def get_high_severity(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return high-severity and critical activity logs."""
    return cls.get_queryset().filter(
        severity__in=(
            WalletActivityLog.Severity.HIGH,
            WalletActivityLog.Severity.CRITICAL,
        )
    )

@classmethod
def get_critical(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Return critical activity logs."""
    return cls.get_by_severity(WalletActivityLog.Severity.CRITICAL)

@classmethod
def get_for_wallet_and_activity_type(
    cls,
    wallet_id: UUID | str,
    activity_type: str,
) -> QuerySet[WalletActivityLog]:
    """Return a wallet's activity logs of a specific type."""
    return cls.get_queryset().filter(
        wallet_id=wallet_id,
        activity_type=activity_type,
    )

@classmethod
def get_for_wallet_and_outcome(
    cls,
    wallet_id: UUID | str,
    outcome: str,
) -> QuerySet[WalletActivityLog]:
    """Return a wallet's activity logs with a specific outcome."""
    return cls.get_queryset().filter(
        wallet_id=wallet_id,
        outcome=outcome,
    )

@classmethod
def get_in_time_range(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletActivityLog]:
    """
    Return activity logs occurring within an inclusive time range.

    Both boundaries must be timezone-aware, and the start must not be
    later than the end.
    """
    cls._validate_datetime(start, "start")
    cls._validate_datetime(end, "end")

    if start > end:
        raise ValidationError(
            {"end": "End time must not be earlier than start time."}
        )

    return cls.get_queryset().filter(occurred_at__range=(start, end))

@classmethod
def get_since(
    cls,
    start: datetime,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs occurring at or after a timestamp."""
    cls._validate_datetime(start, "start")
    return cls.get_queryset().filter(occurred_at__gte=start)

@classmethod
def get_until(
    cls,
    end: datetime,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs occurring at or before a timestamp."""
    cls._validate_datetime(end, "end")
    return cls.get_queryset().filter(occurred_at__lte=end)

@classmethod
def get_recent(
    cls,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Return the most recent activity logs, limited to a positive count."""
    cls._validate_limit(limit)
    return cls.get_queryset()[:limit]

@classmethod
def get_recent_for_wallet(
    cls,
    wallet_id: UUID | str,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Return the most recent activity logs for a wallet."""
    cls._validate_limit(limit)
    return cls.get_by_wallet(wallet_id)[:limit]

@classmethod
def get_recent_for_actor(
    cls,
    actor_id: UUID | str,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Return the most recent activity logs for an actor."""
    cls._validate_limit(limit)
    return cls.get_by_actor(actor_id)[:limit]

@classmethod
def filter_logs(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    actor_id: UUID | str | None = None,
    actor_type: str | None = None,
    actor_reference: str | None = None,
    activity_type: str | None = None,
    outcome: str | None = None,
    severity: str | None = None,
    source: str | None = None,
    reason_code: str | None = None,
    reference_type: str | None = None,
    reference_id: UUID | str | None = None,
    reference: str | None = None,
    request_id: str | None = None,
    correlation_id: str | None = None,
    ip_address: str | None = None,
    device_reference: str | None = None,
    session_reference: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletActivityLog]:
    """Apply supported exact-match and occurrence-time filters."""
    queryset = cls.get_queryset()

    filters = {
        "wallet_id": wallet_id,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "actor_reference": actor_reference,
        "activity_type": activity_type,
        "outcome": outcome,
        "severity": severity,
        "source": source,
        "reason_code": reason_code,
        "reference_type": reference_type,
        "reference_id": reference_id,
        "reference": reference,
        "request_id": request_id,
        "correlation_id": correlation_id,
        "ip_address": ip_address,
        "device_reference": device_reference,
        "session_reference": session_reference,
    }
    queryset = queryset.filter(
        **{
            field: value
            for field, value in filters.items()
            if value is not None
        }
    )

    if start is not None:
        cls._validate_datetime(start, "start")
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        cls._validate_datetime(end, "end")
        queryset = queryset.filter(occurred_at__lte=end)

    if start is not None and end is not None and start > end:
        raise ValidationError(
            {"end": "End time must not be earlier than start time."}
        )

    return queryset

@classmethod
def search(
    cls,
    query: str,
    *,
    wallet_id: UUID | str | None = None,
    limit: int | None = None,
) -> QuerySet[WalletActivityLog]:
    """
    Search human-readable activity fields and identifiers.

    Search is case-insensitive and can optionally be restricted to a
    wallet. A positive limit can be supplied to bound the result set.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValidationError(
            {"query": "A non-empty search query is required."}
        )

    if limit is not None:
        cls._validate_limit(limit)

    term = query.strip()
    queryset = cls.get_queryset().filter(
        Q(title__icontains=term)
        | Q(description__icontains=term)
        | Q(reason_code__icontains=term)
        | Q(reason__icontains=term)
        | Q(reference_type__icontains=term)
        | Q(reference__icontains=term)
        | Q(actor_reference__icontains=term)
        | Q(request_id__icontains=term)
        | Q(correlation_id__icontains=term)
        | Q(device_reference__icontains=term)
        | Q(session_reference__icontains=term)
        | Q(user_agent__icontains=term)
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if limit is not None:
        queryset = queryset[:limit]

    return queryset

@classmethod
def get_wallet_activity_summary(
    cls,
    wallet_id: UUID | str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, Any]:
    """Return activity totals and outcome/severity breakdowns for a wallet."""
    queryset = cls.get_by_wallet(wallet_id)

    if start is not None:
        cls._validate_datetime(start, "start")
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        cls._validate_datetime(end, "end")
        queryset = queryset.filter(occurred_at__lte=end)

    if start is not None and end is not None and start > end:
        raise ValidationError(
            {"end": "End time must not be earlier than start time."}
        )

    return {
        "total": queryset.count(),
        "by_activity_type": cls._count_by(queryset, "activity_type"),
        "by_outcome": cls._count_by(queryset, "outcome"),
        "by_severity": cls._count_by(queryset, "severity"),
        "by_source": cls._count_by(queryset, "source"),
    }

@classmethod
def get_outcome_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by outcome."""
    queryset = cls.filter_logs(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )
    return cls._count_by(queryset, "outcome")

@classmethod
def get_activity_type_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by activity type."""
    queryset = cls.filter_logs(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )
    return cls._count_by(queryset, "activity_type")

@classmethod
def get_severity_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by severity."""
    queryset = cls.filter_logs(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )
    return cls._count_by(queryset, "severity")

@classmethod
def get_source_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by source."""
    queryset = cls.filter_logs(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )
    return cls._count_by(queryset, "source")

@classmethod
def get_distinct_actor_ids(
    cls,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[UUID]:
    """Return distinct non-null actor UUIDs."""
    queryset = cls.get_queryset().exclude(actor_id__isnull=True)

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    return queryset.order_by().values_list("actor_id", flat=True).distinct()

@classmethod
def get_distinct_ip_addresses(
    cls,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[str]:
    """Return distinct non-null IP addresses."""
    queryset = cls.get_queryset().exclude(ip_address__isnull=True)

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    return (
        queryset.order_by()
        .values_list("ip_address", flat=True)
        .distinct()
    )

@classmethod
def get_activity_for_security_review(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> QuerySet[WalletActivityLog]:
    """
    Return high-risk activity for security review.

    The result includes denied and failed activities, as well as activities
    marked high or critical severity.
    """
    cls._validate_limit(limit)

    queryset = cls.get_queryset().filter(
        Q(
            outcome__in=(
                WalletActivityLog.Outcome.FAILED,
                WalletActivityLog.Outcome.DENIED,
            )
        )
        | Q(
            severity__in=(
                WalletActivityLog.Severity.HIGH,
                WalletActivityLog.Severity.CRITICAL,
            )
        )
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if start is not None:
        cls._validate_datetime(start, "start")
        queryset = queryset.filter(occurred_at__gte=start)

    if end is not None:
        cls._validate_datetime(end, "end")
        queryset = queryset.filter(occurred_at__lte=end)

    if start is not None and end is not None and start > end:
        raise ValidationError(
            {"end": "End time must not be earlier than start time."}
        )

    return queryset[:limit]

@classmethod
def get_by_metadata_value(
    cls,
    key: str,
    value: Any,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[WalletActivityLog]:
    """Return activity logs whose metadata contains a key/value pair."""
    if not isinstance(key, str) or not key.strip():
        raise ValidationError(
            {"key": "A non-empty metadata key is required."}
        )

    queryset = cls.get_queryset().filter(
        metadata__has_key=key.strip(),
        metadata__contains={key.strip(): value},
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    return queryset

@classmethod
def get_queryset_for_export(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletActivityLog]:
    """Return an ordered activity-log queryset suitable for export."""
    return cls.filter_logs(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_events_for_security_review(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> QuerySet[WalletActivityLog]:
    """Alias for the bounded security-review activity query."""
    return cls.get_activity_for_security_review(
        wallet_id=wallet_id,
        start=start,
        end=end,
        limit=limit,
    )

@staticmethod
def _count_by(
    queryset: QuerySet[WalletActivityLog],
    field: str,
) -> dict[str, int]:
    """Aggregate a queryset into a value-to-count mapping."""
    return {
        row[field]: row["count"]
        for row in queryset.values(field).annotate(count=Count("pk"))
    }

@staticmethod
def _validate_limit(limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValidationError(
            {"limit": "Limit must be a positive integer."}
        )

@staticmethod
def _validate_datetime(value: datetime, field: str) -> None:
    if not isinstance(value, datetime):
        raise ValidationError(
            {field: "A valid datetime value is required."}
        )

    if timezone.is_naive(value):
        raise ValidationError(
            {field: "Datetime values must be timezone-aware."}
        )