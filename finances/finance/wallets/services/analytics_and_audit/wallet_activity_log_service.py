from future import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_activity_log_selector import (
WalletActivityLogSelector,
)

logger = logging.getLogger(name)

class WalletActivityLogService:
"""
Business operations for immutable wallet activity records.

Code
This service provides a controlled write boundary for recording wallet
activity and delegates read operations to WalletActivityLogSelector.

Activity records are append-only. Existing records must never be updated
or deleted; corrections and subsequent state changes are represented by
additional activity records.
"""

selector = WalletActivityLogSelector

# ------------------------------------------------------------------
# Creation
# ------------------------------------------------------------------

@classmethod
def create_activity_log(
    cls,
    *,
    wallet_id: UUID | str,
    activity_type: str,
    actor_id: UUID | str | None = None,
    actor_type: str = WalletActivityLog.ActorType.USER,
    actor_reference: str = "",
    outcome: str = WalletActivityLog.Outcome.SUCCESS,
    severity: str = WalletActivityLog.Severity.INFO,
    source: str = WalletActivityLog.Source.SYSTEM,
    title: str = "",
    description: str = "",
    reason_code: str = "",
    reason: str = "",
    reference_type: str = "",
    reference_id: UUID | str | None = None,
    reference: str = "",
    previous_state: dict[str, Any] | None = None,
    new_state: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str = "",
    device_reference: str = "",
    session_reference: str = "",
    request_id: str = "",
    correlation_id: str = "",
    occurred_at: datetime | None = None,
) -> WalletActivityLog:
    """
    Create and persist an immutable wallet activity record.

    The method validates the record before persistence and translates
    database integrity failures into Django ValidationError instances.
    Mutable JSON fields receive independent dictionaries by default.
    """
    activity_log = WalletActivityLog(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=actor_type,
        actor_reference=actor_reference,
        activity_type=activity_type,
        outcome=outcome,
        severity=severity,
        source=source,
        title=title,
        description=description,
        reason_code=reason_code,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        reference=reference,
        previous_state=(
            {} if previous_state is None else previous_state
        ),
        new_state={} if new_state is None else new_state,
        metadata={} if metadata is None else metadata,
        ip_address=ip_address,
        user_agent=user_agent,
        device_reference=device_reference,
        session_reference=session_reference,
        request_id=request_id,
        correlation_id=correlation_id,
        **(
            {"occurred_at": occurred_at}
            if occurred_at is not None
            else {}
        ),
    )

    try:
        with transaction.atomic():
            activity_log.full_clean()
            activity_log.save(force_insert=True)
    except ValidationError:
        logger.warning(
            "Wallet activity log validation failed for wallet %s "
            "and activity type %s.",
            wallet_id,
            activity_type,
            exc_info=True,
        )
        raise
    except IntegrityError as exc:
        logger.exception(
            "Database integrity error while creating wallet activity "
            "log for wallet %s and activity type %s.",
            wallet_id,
            activity_type,
        )
        raise ValidationError(
            "The wallet activity record could not be created because "
            "it violates a database constraint."
        ) from exc

    logger.info(
        "Wallet activity recorded: log_id=%s wallet_id=%s "
        "activity_type=%s outcome=%s",
        activity_log.pk,
        activity_log.wallet_id,
        activity_log.activity_type,
        activity_log.outcome,
    )
    return activity_log

@classmethod
def create_log(
    cls,
    **kwargs: Any,
) -> WalletActivityLog:
    """Create a wallet activity record using the concise service alias."""
    return cls.create_activity_log(**kwargs)

# ------------------------------------------------------------------
# Basic retrieval
# ------------------------------------------------------------------

@classmethod
def get_queryset(cls) -> QuerySet[WalletActivityLog]:
    """Return the read-only activity-log queryset."""
    return cls.selector.get_queryset()

@classmethod
def get_by_id(
    cls,
    activity_log_id: UUID | str,
) -> WalletActivityLog | None:
    """Retrieve an activity log by its UUID."""
    return cls.selector.get_by_id(activity_log_id)

@classmethod
def get_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs associated with a wallet."""
    return cls.selector.get_by_wallet(wallet_id)

@classmethod
def get_by_actor(
    cls,
    actor_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs initiated by an actor."""
    return cls.selector.get_by_actor(actor_id)

@classmethod
def get_by_actor_reference(
    cls,
    actor_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs by an actor's external reference."""
    return cls.selector.get_by_actor_reference(actor_reference)

@classmethod
def get_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs for an actor category."""
    return cls.selector.get_by_actor_type(actor_type)

@classmethod
def get_by_activity_type(
    cls,
    activity_type: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs of a particular type."""
    return cls.selector.get_by_activity_type(activity_type)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs with a particular outcome."""
    return cls.selector.get_by_outcome(outcome)

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs with a particular severity."""
    return cls.selector.get_by_severity(severity)

@classmethod
def get_by_source(
    cls,
    source: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs from a particular source."""
    return cls.selector.get_by_source(source)

@classmethod
def get_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs by business reason code."""
    return cls.selector.get_by_reason_code(reason_code)

@classmethod
def get_by_reference(
    cls,
    reference: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs by human-readable reference."""
    return cls.selector.get_by_reference(reference)

@classmethod
def get_by_reference_type(
    cls,
    reference_type: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs by related object type."""
    return cls.selector.get_by_reference_type(reference_type)

@classmethod
def get_by_reference_id(
    cls,
    reference_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs by related object UUID."""
    return cls.selector.get_by_reference_id(reference_id)

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs associated with a request."""
    return cls.selector.get_by_request_id(request_id)

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs associated with a correlation ID."""
    return cls.selector.get_by_correlation_id(correlation_id)

@classmethod
def get_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs originating from an IP address."""
    return cls.selector.get_by_ip_address(ip_address)

@classmethod
def get_by_device_reference(
    cls,
    device_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs associated with a device."""
    return cls.selector.get_by_device_reference(device_reference)

@classmethod
def get_by_session_reference(
    cls,
    session_reference: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs associated with a session."""
    return cls.selector.get_by_session_reference(session_reference)

@classmethod
def get_by_activity_reference(
    cls,
    reference_type: str,
    reference_id: UUID | str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity logs for a specific related object."""
    return cls.selector.get_by_activity_reference(
        reference_type,
        reference_id,
    )

# ------------------------------------------------------------------
# Outcome and actor queries
# ------------------------------------------------------------------

@classmethod
def get_anonymous_activity(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity records initiated by anonymous actors."""
    return cls.selector.get_anonymous_activity()

@classmethod
def get_successful(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve successfully completed activity records."""
    return cls.selector.get_successful()

@classmethod
def get_failed(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve failed activity records."""
    return cls.selector.get_failed()

@classmethod
def get_denied(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve denied activity records."""
    return cls.selector.get_denied()

@classmethod
def get_pending(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve pending activity records."""
    return cls.selector.get_pending()

@classmethod
def get_partially_completed(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve partially completed activity records."""
    return cls.selector.get_partially_completed()

@classmethod
def get_cancelled(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve cancelled activity records."""
    return cls.selector.get_cancelled()

@classmethod
def get_high_severity(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve high and critical severity activity records."""
    return cls.selector.get_high_severity()

@classmethod
def get_critical(
    cls,
) -> QuerySet[WalletActivityLog]:
    """Retrieve critical severity activity records."""
    return cls.selector.get_critical()

@classmethod
def get_for_wallet_and_activity_type(
    cls,
    wallet_id: UUID | str,
    activity_type: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve a wallet's activity records of a given type."""
    return cls.selector.get_for_wallet_and_activity_type(
        wallet_id,
        activity_type,
    )

@classmethod
def get_for_wallet_and_outcome(
    cls,
    wallet_id: UUID | str,
    outcome: str,
) -> QuerySet[WalletActivityLog]:
    """Retrieve a wallet's activity records with a given outcome."""
    return cls.selector.get_for_wallet_and_outcome(
        wallet_id,
        outcome,
    )

# ------------------------------------------------------------------
# Time-based retrieval
# ------------------------------------------------------------------

@classmethod
def get_in_time_range(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity records within an inclusive time range."""
    return cls.selector.get_in_time_range(start, end)

@classmethod
def get_since(
    cls,
    start: datetime,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity records occurring at or after a timestamp."""
    return cls.selector.get_since(start)

@classmethod
def get_until(
    cls,
    end: datetime,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity records occurring at or before a timestamp."""
    return cls.selector.get_until(end)

@classmethod
def get_recent(
    cls,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Retrieve the most recent activity records."""
    return cls.selector.get_recent(limit)

@classmethod
def get_recent_for_wallet(
    cls,
    wallet_id: UUID | str,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Retrieve the most recent activity records for a wallet."""
    return cls.selector.get_recent_for_wallet(wallet_id, limit)

@classmethod
def get_recent_for_actor(
    cls,
    actor_id: UUID | str,
    limit: int = 50,
) -> QuerySet[WalletActivityLog]:
    """Retrieve the most recent activity records for an actor."""
    return cls.selector.get_recent_for_actor(actor_id, limit)

# ------------------------------------------------------------------
# Filtering and search
# ------------------------------------------------------------------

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
    """Filter activity records using supported exact-match criteria."""
    return cls.selector.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=actor_type,
        actor_reference=actor_reference,
        activity_type=activity_type,
        outcome=outcome,
        severity=severity,
        source=source,
        reason_code=reason_code,
        reference_type=reference_type,
        reference_id=reference_id,
        reference=reference,
        request_id=request_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        device_reference=device_reference,
        session_reference=session_reference,
        start=start,
        end=end,
    )

@classmethod
def search(
    cls,
    query: str,
    *,
    wallet_id: UUID | str | None = None,
    limit: int | None = None,
) -> QuerySet[WalletActivityLog]:
    """Search human-readable activity fields and identifiers."""
    return cls.selector.search(
        query,
        wallet_id=wallet_id,
        limit=limit,
    )

# ------------------------------------------------------------------
# Aggregation and reporting
# ------------------------------------------------------------------

@classmethod
def get_wallet_activity_summary(
    cls,
    wallet_id: UUID | str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, Any]:
    """Return activity totals and breakdowns for a wallet."""
    return cls.selector.get_wallet_activity_summary(
        wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_outcome_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by outcome."""
    return cls.selector.get_outcome_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_activity_type_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by activity type."""
    return cls.selector.get_activity_type_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_severity_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by severity."""
    return cls.selector.get_severity_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_source_counts(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, int]:
    """Return activity counts grouped by source."""
    return cls.selector.get_source_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_distinct_actor_ids(
    cls,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[UUID]:
    """Return distinct non-null actor UUIDs."""
    return cls.selector.get_distinct_actor_ids(wallet_id=wallet_id)

@classmethod
def get_distinct_ip_addresses(
    cls,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[str]:
    """Return distinct non-null IP addresses."""
    return cls.selector.get_distinct_ip_addresses(wallet_id=wallet_id)

# ------------------------------------------------------------------
# Security review
# ------------------------------------------------------------------

@classmethod
def get_activity_for_security_review(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> QuerySet[WalletActivityLog]:
    """Retrieve failed, denied, high-severity, and critical activity."""
    return cls.selector.get_activity_for_security_review(
        wallet_id=wallet_id,
        start=start,
        end=end,
        limit=limit,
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
    """Retrieve bounded activity events for security review."""
    return cls.selector.get_events_for_security_review(
        wallet_id=wallet_id,
        start=start,
        end=end,
        limit=limit,
    )

# ------------------------------------------------------------------
# Metadata and export
# ------------------------------------------------------------------

@classmethod
def get_by_metadata_value(
    cls,
    key: str,
    value: Any,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[WalletActivityLog]:
    """Retrieve activity records matching a metadata key/value pair."""
    return cls.selector.get_by_metadata_value(
        key,
        value,
        wallet_id=wallet_id,
    )

@classmethod
def get_queryset_for_export(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletActivityLog]:
    """Return an ordered activity-log queryset suitable for export."""
    return cls.selector.get_queryset_for_export(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )