from future import annotations

from typing import Any, Mapping
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_transaction_audit_log_selector import (
WalletTransactionAuditLogSelector,
)

class WalletTransactionAuditLogService:
"""
Business operations for immutable wallet transaction audit records.

This service is the write boundary for transaction audit events. It
validates supplied data before inserting records and delegates read
operations to WalletTransactionAuditLogSelector.

Audit records are append-only. Existing records must not be updated or
deleted through this service.

Callers are responsible for ensuring that descriptions, state snapshots,
metadata, and other supplied values do not contain authentication secrets,
payment credentials, tokens, or unnecessary personal or financial data.
"""

MODEL = WalletTransactionAuditLog
SELECTOR = WalletTransactionAuditLogSelector

RECORDABLE_FIELDS = frozenset(
    {
        "wallet",
        "wallet_id",
        "transaction",
        "transaction_id",
        "actor",
        "actor_id",
        "actor_type",
        "actor_reference",
        "event_category",
        "event_type",
        "description",
        "outcome",
        "severity",
        "previous_status",
        "new_status",
        "target_type",
        "target_identifier",
        "transaction_reference",
        "external_reference",
        "idempotency_key",
        "correlation_id",
        "request_id",
        "provider",
        "source",
        "reason_code",
        "reason",
        "amount",
        "currency",
        "before_state",
        "after_state",
        "metadata",
        "ip_address",
        "user_agent",
        "occurred_at",
    }
)

@classmethod
def _validate_record_data(
    cls,
    record_data: Mapping[str, Any],
) -> dict[str, Any]:
    """
    Validate the supplied record attributes before model construction.

    Only explicitly recordable model fields are accepted. Primary keys
    and persistence-managed timestamps cannot be supplied by callers.
    """
    if not isinstance(record_data, Mapping):
        raise TypeError("Audit record data must be a mapping.")

    data = dict(record_data)

    if not data:
        raise ValidationError(
            "At least one audit record attribute must be supplied."
        )

    unexpected_fields = set(data) - cls.RECORDABLE_FIELDS

    if unexpected_fields:
        unexpected = ", ".join(sorted(unexpected_fields))
        raise ValidationError(
            {
                "record_data": (
                    f"Unsupported or non-recordable audit fields: "
                    f"{unexpected}."
                )
            }
        )

    if "wallet" in data and "wallet_id" in data:
        raise ValidationError(
            {
                "wallet": (
                    "Supply either wallet or wallet_id, not both."
                )
            }
        )

    if "transaction" in data and "transaction_id" in data:
        raise ValidationError(
            {
                "transaction": (
                    "Supply either transaction or transaction_id, "
                    "not both."
                )
            }
        )

    if "actor" in data and "actor_id" in data:
        raise ValidationError(
            {
                "actor": (
                    "Supply either actor or actor_id, not both."
                )
            }
        )

    return data

@classmethod
def _build_validated_record(
    cls,
    record_data: Mapping[str, Any],
) -> WalletTransactionAuditLog:
    """
    Construct and fully validate an unsaved audit record.

    Model validation includes field validation, custom clean() rules,
    relationship consistency checks, and model constraints supported
    by Django's full_clean() implementation.
    """
    validated_data = cls._validate_record_data(record_data)

    record = cls.MODEL(**validated_data)
    record.full_clean()

    return record

@classmethod
@transaction.atomic
def record_event(
    cls,
    *,
    record_data: Mapping[str, Any] | None = None,
    **fields: Any,
) -> WalletTransactionAuditLog:
    """
    Validate and persist one immutable transaction audit event.

    Attributes may be supplied through record_data or keyword arguments.
    The two input styles cannot be mixed.

    The record is inserted rather than saved as an update. Its primary
    key and recorded_at timestamp remain managed by the model.
    """
    if record_data is not None and fields:
        raise ValidationError(
            "Supply record_data or keyword attributes, not both."
        )

    data = record_data if record_data is not None else fields

    record = cls._build_validated_record(data)
    record.save(force_insert=True)

    return record

@classmethod
@transaction.atomic
def create(
    cls,
    *,
    record_data: Mapping[str, Any] | None = None,
    **fields: Any,
) -> WalletTransactionAuditLog:
    """
    Create an immutable transaction audit record.

    This is an explicit creation alias for record_event().
    """
    return cls.record_event(
        record_data=record_data,
        **fields,
    )

@classmethod
def get_queryset(cls) -> QuerySet[WalletTransactionAuditLog]:
    """Return the selector's optimized audit-record queryset."""
    return cls.SELECTOR.get_queryset()

@classmethod
def get_all(cls) -> QuerySet[WalletTransactionAuditLog]:
    """Return all audit records in the selector's default ordering."""
    return cls.SELECTOR.get_all()

@classmethod
def get_by_id(
    cls,
    audit_log_id: UUID | str,
) -> WalletTransactionAuditLog | None:
    """Retrieve an audit record by primary key, if it exists."""
    return cls.SELECTOR.get_by_id(audit_log_id)

@classmethod
def get_by_id_or_raise(
    cls,
    audit_log_id: UUID | str,
) -> WalletTransactionAuditLog:
    """Retrieve an audit record or raise its DoesNotExist exception."""
    return cls.SELECTOR.get_by_id_or_raise(audit_log_id)

@classmethod
def get_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records associated with a wallet."""
    return cls.SELECTOR.get_by_wallet(wallet_id)

@classmethod
def get_by_transaction(
    cls,
    transaction_id: UUID | str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records associated with a transaction."""
    return cls.SELECTOR.get_by_transaction(transaction_id)

@classmethod
def get_by_actor(
    cls,
    actor_id: Any,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records associated with an authenticated actor."""
    return cls.SELECTOR.get_by_actor(actor_id)

@classmethod
def get_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records for a particular actor type."""
    return cls.SELECTOR.get_by_actor_type(actor_type)

@classmethod
def get_by_event_category(
    cls,
    event_category: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records belonging to an event category."""
    return cls.SELECTOR.get_by_event_category(event_category)

@classmethod
def get_by_event_type(
    cls,
    event_type: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records matching an exact event type."""
    return cls.SELECTOR.get_by_event_type(event_type)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records with a particular outcome."""
    return cls.SELECTOR.get_by_outcome(outcome)

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit records with a particular severity."""
    return cls.SELECTOR.get_by_severity(severity)

@classmethod
def get_security_or_financial_incidents(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve high- and critical-severity audit events."""
    return cls.SELECTOR.get_security_or_financial_incidents()

@classmethod
def get_events_requiring_investigation(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve events whose severity or outcome requires investigation."""
    return cls.SELECTOR.get_events_requiring_investigation()

@classmethod
def get_successful_events(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve successfully completed audit events."""
    return cls.SELECTOR.get_successful_events()

@classmethod
def get_failed_events(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events with a failure outcome."""
    return cls.SELECTOR.get_failed_events()

@classmethod
def get_events_with_status_changes(
    cls,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events recording an actual status transition."""
    return cls.SELECTOR.get_events_with_status_changes()

@classmethod
def get_by_transaction_reference(
    cls,
    reference: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events by internal transaction reference."""
    return cls.SELECTOR.get_by_transaction_reference(reference)

@classmethod
def get_by_external_reference(
    cls,
    reference: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events by external provider reference."""
    return cls.SELECTOR.get_by_external_reference(reference)

@classmethod
def get_by_idempotency_key(
    cls,
    idempotency_key: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events associated with an idempotency key."""
    return cls.SELECTOR.get_by_idempotency_key(idempotency_key)

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events associated with a correlation identifier."""
    return cls.SELECTOR.get_by_correlation_id(correlation_id)

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events associated with an application request."""
    return cls.SELECTOR.get_by_request_id(request_id)

@classmethod
def get_by_provider(
    cls,
    provider: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events associated with a provider."""
    return cls.SELECTOR.get_by_provider(provider)

@classmethod
def get_by_target(
    cls,
    target_type: str,
    target_identifier: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events associated with a target resource."""
    return cls.SELECTOR.get_by_target(
        target_type,
        target_identifier,
    )

@classmethod
def get_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events matching a machine-readable reason code."""
    return cls.SELECTOR.get_by_reason_code(reason_code)

@classmethod
def get_by_occurred_at_range(
    cls,
    start: Any = None,
    end: Any = None,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events within their occurrence time range."""
    return cls.SELECTOR.get_by_occurred_at_range(
        start=start,
        end=end,
    )

@classmethod
def get_by_recorded_at_range(
    cls,
    start: Any = None,
    end: Any = None,
) -> QuerySet[WalletTransactionAuditLog]:
    """Retrieve audit events within their persistence time range."""
    return cls.SELECTOR.get_by_recorded_at_range(
        start=start,
        end=end,
    )

@classmethod
def search(
    cls,
    query: str,
) -> QuerySet[WalletTransactionAuditLog]:
    """Search supported descriptive fields and audit identifiers."""
    return cls.SELECTOR.search(query)

@classmethod
def filter_by_criteria(
    cls,
    **criteria: Any,
) -> QuerySet[WalletTransactionAuditLog]:
    """
    Retrieve audit records using the selector's supported filters.

    Supported criteria are defined by
    WalletTransactionAuditLogSelector.filter_by_criteria().
    """
    return cls.SELECTOR.filter_by_criteria(**criteria)