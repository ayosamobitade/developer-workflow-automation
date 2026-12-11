from future import annotations

from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_security_audit_log_selector import (
WalletSecurityAuditLogSelector,
)

class WalletSecurityAuditLogService:
"""
Record and retrieve immutable wallet security audit events.

This service is the write boundary for wallet security audit records.
It validates records before persistence and deliberately exposes no
update or delete operations because audit history must remain immutable.

Sensitive credentials, authentication tokens, secrets, and other
confidential values must never be included in descriptions, reasons,
state snapshots, or metadata. Callers are responsible for supplying
sanitized values.
"""

MODEL = WalletSecurityAuditLog

# Fields callers may supply when recording an event.
# Primary keys and persistence-managed timestamps are intentionally
# excluded so callers cannot override record identity or persistence time.
RECORDABLE_FIELDS = frozenset(
    {
        "wallet",
        "wallet_id",
        "actor",
        "actor_id",
        "actor_type",
        "actor_reference",
        "event_category",
        "event_type",
        "description",
        "outcome",
        "severity",
        "target_type",
        "target_identifier",
        "security_event_id",
        "device_id",
        "session_reference",
        "correlation_id",
        "request_id",
        "ip_address",
        "user_agent",
        "source",
        "reason_code",
        "reason",
        "before_state",
        "after_state",
        "metadata",
        "occurred_at",
    }
)

@classmethod
def _validate_record_data(
    cls,
    data: dict[str, Any],
) -> dict[str, Any]:
    """
    Validate and normalize the supplied record fields.

    Unknown fields are rejected rather than silently discarded.
    Supplying both a relationship object and its raw foreign-key ID
    is rejected to avoid ambiguous input.
    """
    if not isinstance(data, dict):
        raise TypeError("Audit record data must be a dictionary.")

    unknown_fields = set(data) - cls.RECORDABLE_FIELDS

    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        raise ValidationError(
            f"Unsupported wallet security audit fields: {names}."
        )

    normalized = dict(data)

    for relation_name in ("wallet", "actor"):
        relation_id_name = f"{relation_name}_id"

        if (
            relation_name in normalized
            and relation_id_name in normalized
        ):
            raise ValidationError(
                {
                    relation_name: (
                        f"Provide either '{relation_name}' or "
                        f"'{relation_id_name}', not both."
                    )
                }
            )

    return normalized

@classmethod
def _build_validated_record(
    cls,
    data: dict[str, Any],
) -> WalletSecurityAuditLog:
    """
    Construct and validate an unsaved audit record.

    Model validation is executed before persistence so model-level
    invariants are enforced by this service's write operations.
    """
    normalized_data = cls._validate_record_data(data)
    record = cls.MODEL(**normalized_data)

    record.full_clean()

    return record

@classmethod
@transaction.atomic
def record(
    cls,
    *,
    wallet: Any = None,
    wallet_id: UUID | str | None = None,
    actor: Any = None,
    actor_id: Any = None,
    actor_type: str = WalletSecurityAuditLog.ActorType.USER,
    actor_reference: str = "",
    event_category: str,
    event_type: str,
    description: str = "",
    outcome: str = WalletSecurityAuditLog.EventOutcome.UNKNOWN,
    severity: str = WalletSecurityAuditLog.Severity.INFO,
    target_type: str = "",
    target_identifier: str = "",
    security_event_id: UUID | None = None,
    device_id: UUID | None = None,
    session_reference: str = "",
    correlation_id: str = "",
    request_id: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
    source: str = "",
    reason_code: str = "",
    reason: str = "",
    before_state: dict[str, Any] | list[Any] | None = None,
    after_state: dict[str, Any] | list[Any] | None = None,
    metadata: dict[str, Any] | list[Any] | None = None,
    occurred_at: Any = None,
) -> WalletSecurityAuditLog:
    """
    Validate and persist one immutable security audit record.

    The actor and wallet may be supplied as model instances or through
    their corresponding foreign-key IDs. Anonymous events must not
    reference an authenticated actor. USER and ADMIN events must
    identify their actor through an actor or actor reference.

    ``occurred_at`` may be supplied for events recorded after they
    occurred. When omitted, the model's timestamp default is used.
    """
    data: dict[str, Any] = {
        "actor_type": actor_type,
        "actor_reference": actor_reference,
        "event_category": event_category,
        "event_type": event_type,
        "description": description,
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
        "user_agent": user_agent,
        "source": source,
        "reason_code": reason_code,
        "reason": reason,
        "before_state": before_state,
        "after_state": after_state,
    }

    if wallet is not None:
        data["wallet"] = wallet
    elif wallet_id is not None:
        data["wallet_id"] = wallet_id

    if actor is not None:
        data["actor"] = actor
    elif actor_id is not None:
        data["actor_id"] = actor_id

    if metadata is not None:
        data["metadata"] = metadata

    if occurred_at is not None:
        data["occurred_at"] = occurred_at

    record = cls._build_validated_record(data)
    record.save(force_insert=True)

    return record

@classmethod
@transaction.atomic
def record_from_data(
    cls,
    data: dict[str, Any],
) -> WalletSecurityAuditLog:
    """
    Validate and persist an audit record from a field dictionary.

    This method is useful when an application component already
    assembles event data dynamically. Only explicitly supported
    record fields are accepted.
    """
    record = cls._build_validated_record(data)
    record.save(force_insert=True)

    return record

@classmethod
@transaction.atomic
def record_many(
    cls,
    records: Iterable[dict[str, Any]],
) -> list[WalletSecurityAuditLog]:
    """
    Validate and persist multiple audit records atomically.

    Each record receives full model validation before it is saved.
    If validation or persistence fails for any record, the entire
    database transaction is rolled back.

    This method intentionally avoids bulk_create because bulk
    operations bypass model save hooks and do not automatically
    execute full_clean().
    """
    if isinstance(records, (str, bytes, dict)):
        raise TypeError(
            "records must be an iterable of audit record dictionaries."
        )

    created_records: list[WalletSecurityAuditLog] = []

    for data in records:
        record = cls._build_validated_record(data)
        record.save(force_insert=True)
        created_records.append(record)

    return created_records

@classmethod
def get_by_id(
    cls,
    audit_log_id: UUID | str,
) -> WalletSecurityAuditLog | None:
    """Retrieve an audit record by its primary key."""
    return WalletSecurityAuditLogSelector.get_by_id(audit_log_id)

@classmethod
def get_by_id_or_raise(
    cls,
    audit_log_id: UUID | str,
) -> WalletSecurityAuditLog:
    """Retrieve an audit record or raise its DoesNotExist exception."""
    return WalletSecurityAuditLogSelector.get_by_id_or_raise(
        audit_log_id
    )

@classmethod
def get_all(cls):
    """Return all security audit records."""
    return WalletSecurityAuditLogSelector.all()

@classmethod
def get_wallet_audit_history(
    cls,
    wallet_id: UUID | str,
    *,
    start: Any = None,
    end: Any = None,
):
    """Return a wallet's security audit history."""
    return WalletSecurityAuditLogSelector.for_wallet_security_review(
        wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_actor_audit_history(
    cls,
    actor_id: Any,
    *,
    start: Any = None,
    end: Any = None,
):
    """Return a user's security audit history."""
    return WalletSecurityAuditLogSelector.for_actor_security_review(
        actor_id,
        start=start,
        end=end,
    )

@classmethod
def get_security_incidents(
    cls,
    *,
    limit: int = 100,
):
    """Return the latest high- and critical-severity incidents."""
    return WalletSecurityAuditLogSelector.latest_security_incidents(
        limit=limit
    )

@classmethod
def get_events_requiring_investigation(
    cls,
    *,
    limit: int = 100,
):
    """Return the latest events requiring security investigation."""
    return (
        WalletSecurityAuditLogSelector
        .latest_events_requiring_investigation(limit=limit)
    )

@classmethod
def search(cls, term: str):
    """Search human-readable security audit fields."""
    return WalletSecurityAuditLogSelector.search(term)

@classmethod
def filter_by_criteria(cls, **criteria: Any):
    """Retrieve audit records matching supported selector criteria."""
    return WalletSecurityAuditLogSelector.filter_by_criteria(
        **criteria
    )