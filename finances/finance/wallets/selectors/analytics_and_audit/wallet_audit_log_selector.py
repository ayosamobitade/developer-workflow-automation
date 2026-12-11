from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_audit_log import (
WalletAuditLog,
)
from core.finance.wallets.models.wallet_registry.wallet import Wallet

User = get_user_model()

class WalletAuditLogSelector:
"""
Query selector for wallet audit records.

Provides reusable, composable queries for retrieving audit records
while optimizing access to the optional wallet and actor relationships.
"""

@staticmethod
def base_queryset() -> QuerySet[WalletAuditLog]:
    """
    Return the optimized base queryset.

    Both foreign-key relationships are nullable, so select_related()
    avoids additional queries when either relationship is accessed.
    """
    return WalletAuditLog.objects.select_related(
        "wallet",
        "actor",
    )

@classmethod
def all(cls) -> QuerySet[WalletAuditLog]:
    """Return all wallet audit records."""
    return cls.base_queryset()

@classmethod
def get_by_id(
    cls,
    audit_log_id: UUID | str,
) -> WalletAuditLog | None:
    """Retrieve an audit record by its primary key."""
    try:
        normalized_id = (
            audit_log_id
            if isinstance(audit_log_id, UUID)
            else UUID(str(audit_log_id))
        )
    except (TypeError, ValueError, AttributeError):
        return None

    return cls.base_queryset().filter(pk=normalized_id).first()

@classmethod
def filter_by_wallet(
    cls,
    wallet: Wallet | UUID | str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records associated with a wallet."""
    wallet_id = wallet.pk if isinstance(wallet, Wallet) else wallet

    return cls.base_queryset().filter(wallet_id=wallet_id)

@classmethod
def filter_by_actor(
    cls,
    actor: Any,
) -> QuerySet[WalletAuditLog]:
    """Return audit records initiated by an authenticated user."""
    actor_id = actor.pk if hasattr(actor, "pk") else actor

    return cls.base_queryset().filter(actor_id=actor_id)

@classmethod
def filter_by_event_category(
    cls,
    event_category: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records belonging to an event category."""
    return cls.base_queryset().filter(event_category=event_category)

@classmethod
def filter_by_event_type(
    cls,
    event_type: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records matching an exact event type."""
    return cls.base_queryset().filter(event_type=event_type)

@classmethod
def filter_by_event_types(
    cls,
    event_types: list[str] | tuple[str, ...],
) -> QuerySet[WalletAuditLog]:
    """Return audit records matching any of the supplied event types."""
    if not event_types:
        return cls.base_queryset().none()

    return cls.base_queryset().filter(event_type__in=event_types)

@classmethod
def filter_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records with a specific outcome."""
    return cls.base_queryset().filter(outcome=outcome)

@classmethod
def filter_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records with a specific severity."""
    return cls.base_queryset().filter(severity=severity)

@classmethod
def filter_by_target(
    cls,
    target_type: str,
    target_identifier: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records associated with a specific target."""
    return cls.base_queryset().filter(
        target_type=target_type,
        target_identifier=target_identifier,
    )

@classmethod
def filter_by_target_type(
    cls,
    target_type: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records associated with a target type."""
    return cls.base_queryset().filter(target_type=target_type)

@classmethod
def filter_by_target_identifier(
    cls,
    target_identifier: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records associated with a target identifier."""
    return cls.base_queryset().filter(
        target_identifier=target_identifier,
    )

@classmethod
def filter_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records sharing a correlation identifier."""
    return cls.base_queryset().filter(
        correlation_id=correlation_id,
    )

@classmethod
def filter_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records associated with a request identifier."""
    return cls.base_queryset().filter(request_id=request_id)

@classmethod
def filter_by_source(
    cls,
    source: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records from an application component or integration."""
    return cls.base_queryset().filter(source=source)

@classmethod
def filter_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletAuditLog]:
    """Return audit records originating from an IP address."""
    return cls.base_queryset().filter(ip_address=ip_address)

@classmethod
def filter_occurred_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletAuditLog]:
    """Return records whose occurrence timestamps fall within a range."""
    return cls.base_queryset().filter(
        occurred_at__gte=start,
        occurred_at__lte=end,
    )

@classmethod
def filter_recorded_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletAuditLog]:
    """Return records persisted within a timestamp range."""
    return cls.base_queryset().filter(
        recorded_at__gte=start,
        recorded_at__lte=end,
    )

@classmethod
def filter_occurred_after(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletAuditLog]:
    """Return records occurring at or after a timestamp."""
    return cls.base_queryset().filter(occurred_at__gte=timestamp)

@classmethod
def filter_occurred_before(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletAuditLog]:
    """Return records occurring at or before a timestamp."""
    return cls.base_queryset().filter(occurred_at__lte=timestamp)

@classmethod
def filter_critical_events(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return critical-severity audit records."""
    return cls.filter_by_severity(WalletAuditLog.Severity.CRITICAL)

@classmethod
def filter_failed_events(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return failed audit records."""
    return cls.filter_by_outcome(WalletAuditLog.EventOutcome.FAILURE)

@classmethod
def filter_denied_events(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return denied audit records."""
    return cls.filter_by_outcome(WalletAuditLog.EventOutcome.DENIED)

@classmethod
def filter_security_events(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return security-related audit records."""
    return cls.filter_by_event_category(
        WalletAuditLog.EventCategory.SECURITY,
    )

@classmethod
def filter_transaction_events(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return transaction-related audit records."""
    return cls.filter_by_event_category(
        WalletAuditLog.EventCategory.TRANSACTION,
    )

@classmethod
def filter_events_requiring_attention(
    cls,
) -> QuerySet[WalletAuditLog]:
    """
    Return failed, denied, or critical audit records.

    The query uses a single database filter rather than evaluating
    separate querysets in Python.
    """
    return cls.base_queryset().filter(
        outcome__in=(
            WalletAuditLog.EventOutcome.FAILURE,
            WalletAuditLog.EventOutcome.DENIED,
        )
    ) | cls.base_queryset().filter(
        severity=WalletAuditLog.Severity.CRITICAL,
    )

@classmethod
def filter_with_wallet(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return records associated with an existing wallet."""
    return cls.base_queryset().filter(wallet__isnull=False)

@classmethod
def filter_without_wallet(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return records without an associated wallet."""
    return cls.base_queryset().filter(wallet__isnull=True)

@classmethod
def filter_with_actor(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return records associated with an authenticated actor."""
    return cls.base_queryset().filter(actor__isnull=False)

@classmethod
def filter_without_actor(
    cls,
) -> QuerySet[WalletAuditLog]:
    """Return records without an associated authenticated actor."""
    return cls.base_queryset().filter(actor__isnull=True)

@classmethod
def filter_by_metadata_key(
    cls,
    key: str,
) -> QuerySet[WalletAuditLog]:
    """Return records whose metadata contains a specified top-level key."""
    return cls.base_queryset().filter(metadata__has_key=key)

@classmethod
def filter_by_metadata(
    cls,
    **metadata_filters: Any,
) -> QuerySet[WalletAuditLog]:
    """
    Filter records by JSON metadata values.

    Supports Django JSONField lookup expressions, for example:
    filter_by_metadata(operation="activation").
    """
    return cls.base_queryset().filter(
        **{
            f"metadata__{key}": value
            for key, value in metadata_filters.items()
        }
    )

@classmethod
def filter_by_before_state(
    cls,
    **state_filters: Any,
) -> QuerySet[WalletAuditLog]:
    """Filter records by values stored in before_state."""
    return cls.base_queryset().filter(
        **{
            f"before_state__{key}": value
            for key, value in state_filters.items()
        }
    )

@classmethod
def filter_by_after_state(
    cls,
    **state_filters: Any,
) -> QuerySet[WalletAuditLog]:
    """Filter records by values stored in after_state."""
    return cls.base_queryset().filter(
        **{
            f"after_state__{key}": value
            for key, value in state_filters.items()
        }
    )

@classmethod
def search(
    cls,
    term: str,
) -> QuerySet[WalletAuditLog]:
    """
    Search common textual audit fields.

    Uses database-side case-insensitive matching and does not load
    records into application memory.
    """
    term = term.strip()

    if not term:
        return cls.base_queryset().none()

    from django.db.models import Q

    return cls.base_queryset().filter(
        Q(event_type__icontains=term)
        | Q(description__icontains=term)
        | Q(target_type__icontains=term)
        | Q(target_identifier__icontains=term)
        | Q(correlation_id__icontains=term)
        | Q(request_id__icontains=term)
        | Q(source__icontains=term)
    )

@classmethod
def filter(
    cls,
    *,
    wallet: Wallet | UUID | str | None = None,
    actor: Any = None,
    event_category: str | None = None,
    event_type: str | None = None,
    outcome: str | None = None,
    severity: str | None = None,
    target_type: str | None = None,
    target_identifier: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    source: str | None = None,
    ip_address: str | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
    recorded_after: datetime | None = None,
    recorded_before: datetime | None = None,
) -> QuerySet[WalletAuditLog]:
    """
    Apply multiple optional filters to a single optimized queryset.

    None values are ignored, allowing callers to construct filters
    dynamically without separate query branches.
    """
    queryset = cls.base_queryset()
    filters: dict[str, Any] = {}

    if wallet is not None:
        filters["wallet_id"] = (
            wallet.pk if isinstance(wallet, Wallet) else wallet
        )

    if actor is not None:
        filters["actor_id"] = (
            actor.pk if hasattr(actor, "pk") else actor
        )

    optional_filters = {
        "event_category": event_category,
        "event_type": event_type,
        "outcome": outcome,
        "severity": severity,
        "target_type": target_type,
        "target_identifier": target_identifier,
        "correlation_id": correlation_id,
        "request_id": request_id,
        "source": source,
        "ip_address": ip_address,
    }

    filters.update(
        {
            field_name: value
            for field_name, value in optional_filters.items()
            if value is not None
        }
    )

    timestamp_filters = {
        "occurred_at__gte": occurred_after,
        "occurred_at__lte": occurred_before,
        "recorded_at__gte": recorded_after,
        "recorded_at__lte": recorded_before,
    }

    filters.update(
        {
            field_name: value
            for field_name, value in timestamp_filters.items()
            if value is not None
        }
    )

    return queryset.filter(**filters)

@classmethod
def latest(
    cls,
    limit: int = 100,
) -> QuerySet[WalletAuditLog]:
    """Return the most recently occurred audit records."""
    if limit <= 0:
        return cls.base_queryset().none()

    return cls.base_queryset()[:limit]

@classmethod
def latest_for_wallet(
    cls,
    wallet: Wallet | UUID | str,
    limit: int = 100,
) -> QuerySet[WalletAuditLog]:
    """Return the latest audit records for a wallet."""
    if limit <= 0:
        return cls.base_queryset().none()

    return cls.filter_by_wallet(wallet)[:limit]

@classmethod
def latest_for_actor(
    cls,
    actor: Any,
    limit: int = 100,
) -> QuerySet[WalletAuditLog]:
    """Return the latest audit records initiated by an actor."""
    if limit <= 0:
        return cls.base_queryset().none()

    return cls.filter_by_actor(actor)[:limit]

@classmethod
def count_for_wallet(
    cls,
    wallet: Wallet | UUID | str,
) -> int:
    """Count audit records associated with a wallet."""
    return cls.filter_by_wallet(wallet).count()

@classmethod
def count_for_actor(
    cls,
    actor: Any,
) -> int:
    """Count audit records initiated by an actor."""
    return cls.filter_by_actor(actor).count()

@classmethod
def exists_for_correlation_id(
    cls,
    correlation_id: str,
) -> bool:
    """Check whether an audit record exists for a correlation identifier."""
    return cls.filter_by_correlation_id(correlation_id).exists()

@classmethod
def exists_for_request_id(
    cls,
    request_id: str,
) -> bool:
    """Check whether an audit record exists for a request identifier."""
    return cls.filter_by_request_id(request_id).exists()