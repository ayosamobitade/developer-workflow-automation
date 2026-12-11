from future import annotations

from datetime import datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_deletion_log_selector import (
WalletDeletionLogSelector,
)

class WalletDeletionLogService:
"""
Manage wallet deletion requests and their audit lifecycle.

The service records deletion operations and their outcomes. It does not
itself delete, anonymize, archive, or purge wallet data. Those operations
must be performed by their responsible components before the corresponding
completion records are written here.

Deletion logs are retained as audit evidence and cannot be deleted through
this service.
"""

TERMINAL_STATUSES = frozenset(
    {
        WalletDeletionLog.Status.COMPLETED,
        WalletDeletionLog.Status.PARTIAL,
        WalletDeletionLog.Status.FAILED,
        WalletDeletionLog.Status.REJECTED,
        WalletDeletionLog.Status.CANCELLED,
    }
)

APPROVABLE_STATUSES = frozenset(
    {
        WalletDeletionLog.Status.REQUESTED,
        WalletDeletionLog.Status.PENDING,
    }
)

STARTABLE_STATUSES = frozenset(
    {
        WalletDeletionLog.Status.REQUESTED,
        WalletDeletionLog.Status.PENDING,
        WalletDeletionLog.Status.APPROVED,
    }
)

@staticmethod
def _resolve_related_id(value: Any) -> Any:
    """Accept either a related model instance or its primary key."""
    if value is None:
        return None

    return getattr(value, "pk", value)

@staticmethod
def _validate_required_text(
    value: str | None,
    *,
    field_name: str,
    label: str,
) -> str:
    """Validate and normalize required text values."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            {field_name: f"{label} is required."}
        )

    normalized = value.strip()

    if normalized != value:
        raise ValidationError(
            {
                field_name: (
                    f"{label} cannot contain leading or trailing whitespace."
                )
            }
        )

    return normalized

@staticmethod
def _validate_optional_text(
    value: str | None,
    *,
    field_name: str,
    label: str,
) -> str:
    """Normalize optional text and reject surrounding whitespace."""
    if value is None:
        return ""

    if not isinstance(value, str):
        raise ValidationError(
            {field_name: f"{label} must be a string."}
        )

    if value != value.strip():
        raise ValidationError(
            {
                field_name: (
                    f"{label} cannot contain leading or trailing whitespace."
                )
            }
        )

    return value

@staticmethod
def _validate_choice(
    value: str,
    *,
    choices: Any,
    field_name: str,
    label: str,
) -> None:
    """Ensure a supplied value belongs to a model choice field."""
    valid_values = {choice_value for choice_value, _ in choices}

    if value not in valid_values:
        raise ValidationError(
            {field_name: f"Invalid {label} value: {value!r}."}
        )

@classmethod
def _get_locked_log(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
) -> WalletDeletionLog:
    """Retrieve a deletion log while holding a database row lock."""
    if log_id is None and not deletion_reference:
        raise ValidationError(
            "A deletion log ID or deletion reference is required."
        )

    queryset = WalletDeletionLog.objects.select_for_update()

    if log_id is not None:
        log = queryset.filter(pk=log_id).first()
    else:
        log = queryset.filter(
            deletion_reference=deletion_reference
        ).first()

    if log is None:
        identifier = (
            f"ID {log_id!r}"
            if log_id is not None
            else f"reference {deletion_reference!r}"
        )
        raise ValidationError(
            f"Wallet deletion log with {identifier} does not exist."
        )

    return log

@staticmethod
def _save_log(
    log: WalletDeletionLog,
    *,
    update_fields: tuple[str, ...] | list[str] | None = None,
) -> WalletDeletionLog:
    """
    Validate and persist a deletion log.

    The model's clean() method and database constraints remain the
    authoritative validation layer.
    """
    log.full_clean()

    if update_fields is None:
        log.save()
        return log

    fields = set(update_fields)
    fields.add("updated_at")

    log.save(update_fields=tuple(fields))
    return log

@classmethod
@transaction.atomic
def create(
    cls,
    *,
    deletion_reference: str,
    deletion_type: str,
    reason: str,
    actor: Any = None,
    wallet: Any = None,
    approved_by: Any = None,
    wallet_reference: str = "",
    wallet_identifier: str = "",
    deletion_scope: str = WalletDeletionLog.DeletionScope.WALLET,
    deletion_method: str = WalletDeletionLog.DeletionMethod.SOFT_DELETE,
    status: str = WalletDeletionLog.Status.REQUESTED,
    outcome: str = WalletDeletionLog.Outcome.PENDING,
    data_disposition: str = WalletDeletionLog.DataDisposition.UNKNOWN,
    severity: str = WalletDeletionLog.Severity.INFO,
    description: str = "",
    rejection_reason: str = "",
    failure_reason: str = "",
    wallet_snapshot: dict[str, Any] | list[Any] | None = None,
    related_data_snapshot: dict[str, Any] | list[Any] | None = None,
    deleted_components: list[str] | None = None,
    retained_components: list[str] | None = None,
    failed_components: list[str] | None = None,
    metadata: dict[str, Any] | list[Any] | None = None,
    is_permanent: bool = False,
    requires_approval: bool = False,
    approval_reference: str = "",
    legal_hold_applied: bool = False,
    retention_until: datetime | None = None,
    requested_at: datetime | None = None,
    approved_at: datetime | None = None,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
    anonymized_at: datetime | None = None,
    purged_at: datetime | None = None,
    cancelled_at: datetime | None = None,
    source: str = "",
    correlation_id: str = "",
    request_id: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> WalletDeletionLog:
    """
    Create a deletion request or import a fully described audit record.

    Relationship arguments accept model instances or primary keys.
    Sensitive credentials, authentication tokens, and payment secrets
    must not be included in snapshots or metadata.
    """
    deletion_reference = cls._validate_required_text(
        deletion_reference,
        field_name="deletion_reference",
        label="Deletion reference",
    )
    reason = cls._validate_required_text(
        reason,
        field_name="reason",
        label="Deletion reason",
    )

    cls._validate_choice(
        deletion_type,
        choices=WalletDeletionLog.DeletionType.choices,
        field_name="deletion_type",
        label="deletion type",
    )
    cls._validate_choice(
        deletion_scope,
        choices=WalletDeletionLog.DeletionScope.choices,
        field_name="deletion_scope",
        label="deletion scope",
    )
    cls._validate_choice(
        deletion_method,
        choices=WalletDeletionLog.DeletionMethod.choices,
        field_name="deletion_method",
        label="deletion method",
    )
    cls._validate_choice(
        status,
        choices=WalletDeletionLog.Status.choices,
        field_name="status",
        label="status",
    )
    cls._validate_choice(
        outcome,
        choices=WalletDeletionLog.Outcome.choices,
        field_name="outcome",
        label="outcome",
    )
    cls._validate_choice(
        data_disposition,
        choices=WalletDeletionLog.DataDisposition.choices,
        field_name="data_disposition",
        label="data disposition",
    )
    cls._validate_choice(
        severity,
        choices=WalletDeletionLog.Severity.choices,
        field_name="severity",
        label="severity",
    )

    text_fields = {
        "wallet_reference": wallet_reference,
        "wallet_identifier": wallet_identifier,
        "description": description,
        "rejection_reason": rejection_reason,
        "failure_reason": failure_reason,
        "approval_reference": approval_reference,
        "source": source,
        "correlation_id": correlation_id,
        "request_id": request_id,
        "user_agent": user_agent,
    }

    normalized_text = {
        field_name: cls._validate_optional_text(
            value,
            field_name=field_name,
            label=field_name.replace("_", " ").capitalize(),
        )
        for field_name, value in text_fields.items()
    }

    log = WalletDeletionLog(
        deletion_reference=deletion_reference,
        wallet_id=cls._resolve_related_id(wallet),
        actor_id=cls._resolve_related_id(actor),
        approved_by_id=cls._resolve_related_id(approved_by),
        deletion_type=deletion_type,
        deletion_scope=deletion_scope,
        deletion_method=deletion_method,
        status=status,
        outcome=outcome,
        data_disposition=data_disposition,
        severity=severity,
        reason=reason,
        wallet_snapshot=wallet_snapshot,
        related_data_snapshot=related_data_snapshot,
        deleted_components=(
            deleted_components if deleted_components is not None else []
        ),
        retained_components=(
            retained_components if retained_components is not None else []
        ),
        failed_components=(
            failed_components if failed_components is not None else []
        ),
        metadata=metadata if metadata is not None else {},
        is_permanent=is_permanent,
        requires_approval=requires_approval,
        legal_hold_applied=legal_hold_applied,
        retention_until=retention_until,
        requested_at=requested_at or timezone.now(),
        approved_at=approved_at,
        started_at=started_at,
        completed_at=completed_at,
        anonymized_at=anonymized_at,
        purged_at=purged_at,
        cancelled_at=cancelled_at,
        ip_address=ip_address,
        **normalized_text,
    )

    try:
        log.full_clean()
        log.save(force_insert=True)
    except IntegrityError as exc:
        raise ValidationError(
            {
                "deletion_reference": (
                    "A deletion log with this reference already exists."
                )
            }
        ) from exc

    return log

@classmethod
@transaction.atomic
def approve(
    cls,
    *,
    approver: Any,
    log_id: Any = None,
    deletion_reference: str | None = None,
    approval_reference: str = "",
    approved_at: datetime | None = None,
) -> WalletDeletionLog:
    """Approve a deletion request that is awaiting approval."""
    approver_id = cls._resolve_related_id(approver)

    if approver_id is None:
        raise ValidationError(
            {"approved_by": "An approver is required."}
        )

    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if not log.requires_approval:
        raise ValidationError(
            "This deletion request does not require approval."
        )

    if log.status not in cls.APPROVABLE_STATUSES:
        raise ValidationError(
            "Only requested or pending deletion operations can be approved."
        )

    if log.approved_at is not None or log.approved_by_id is not None:
        raise ValidationError(
            "This deletion request has already been approved."
        )

    if approval_reference:
        approval_reference = cls._validate_optional_text(
            approval_reference,
            field_name="approval_reference",
            label="Approval reference",
        )

    log.approved_by_id = approver_id
    log.approved_at = approved_at or timezone.now()
    log.status = WalletDeletionLog.Status.APPROVED

    if approval_reference:
        log.approval_reference = approval_reference

    return cls._save_log(
        log,
        update_fields=(
            "approved_by",
            "approved_at",
            "approval_reference",
            "status",
        ),
    )

@classmethod
@transaction.atomic
def reject(
    cls,
    *,
    approver: Any,
    rejection_reason: str,
    log_id: Any = None,
    deletion_reference: str | None = None,
    rejected_at: datetime | None = None,
) -> WalletDeletionLog:
    """Reject a deletion request awaiting an approval decision."""
    approver_id = cls._resolve_related_id(approver)

    if approver_id is None:
        raise ValidationError(
            {"approved_by": "A rejecting approver is required."}
        )

    rejection_reason = cls._validate_required_text(
        rejection_reason,
        field_name="rejection_reason",
        label="Rejection reason",
    )

    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.status not in cls.APPROVABLE_STATUSES:
        raise ValidationError(
            "Only requested or pending deletion operations can be rejected."
        )

    log.approved_by_id = approver_id
    log.rejection_reason = rejection_reason
    log.status = WalletDeletionLog.Status.REJECTED
    log.outcome = WalletDeletionLog.Outcome.DENIED
    log.completed_at = None
    log.cancelled_at = None

    # The rejection decision is recorded in approved_at because the
    # model has no separate rejected_at field.
    log.approved_at = rejected_at or timezone.now()

    return cls._save_log(
        log,
        update_fields=(
            "approved_by",
            "approved_at",
            "rejection_reason",
            "status",
            "outcome",
        ),
    )

@classmethod
@transaction.atomic
def start(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    started_at: datetime | None = None,
) -> WalletDeletionLog:
    """Mark an approved or approval-free request as in progress."""
    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.status not in cls.STARTABLE_STATUSES:
        raise ValidationError(
            "This deletion operation cannot be started from its current status."
        )

    if log.requires_approval and (
        log.approved_at is None or log.approved_by_id is None
    ):
        raise ValidationError(
            "This deletion operation must be approved before processing."
        )

    if log.legal_hold_applied:
        raise ValidationError(
            "A deletion operation under legal hold cannot be started."
        )

    log.started_at = started_at or timezone.now()
    log.status = WalletDeletionLog.Status.IN_PROGRESS

    return cls._save_log(
        log,
        update_fields=("started_at", "status"),
    )

@classmethod
@transaction.atomic
def complete(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    outcome: str = WalletDeletionLog.Outcome.SUCCESS,
    data_disposition: str | None = None,
    deleted_components: list[str] | None = None,
    retained_components: list[str] | None = None,
    failed_components: list[str] | None = None,
    completed_at: datetime | None = None,
    failure_reason: str = "",
) -> WalletDeletionLog:
    """
    Record successful or partially successful deletion processing.

    This method records an outcome; it does not execute deletion work.
    """
    if outcome not in {
        WalletDeletionLog.Outcome.SUCCESS,
        WalletDeletionLog.Outcome.PARTIAL,
    }:
        raise ValidationError(
            {
                "outcome": (
                    "Completion requires a SUCCESS or PARTIAL outcome."
                )
            }
        )

    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.status != WalletDeletionLog.Status.IN_PROGRESS:
        raise ValidationError(
            "Only an in-progress deletion operation can be completed."
        )

    if log.legal_hold_applied:
        raise ValidationError(
            "A deletion operation under legal hold cannot be completed."
        )

    if data_disposition is not None:
        cls._validate_choice(
            data_disposition,
            choices=WalletDeletionLog.DataDisposition.choices,
            field_name="data_disposition",
            label="data disposition",
        )
        log.data_disposition = data_disposition

    if failure_reason:
        log.failure_reason = cls._validate_optional_text(
            failure_reason,
            field_name="failure_reason",
            label="Failure reason",
        )

    if deleted_components is not None:
        log.deleted_components = deleted_components

    if retained_components is not None:
        log.retained_components = retained_components

    if failed_components is not None:
        log.failed_components = failed_components

    log.completed_at = completed_at or timezone.now()
    log.outcome = outcome
    log.status = (
        WalletDeletionLog.Status.COMPLETED
        if outcome == WalletDeletionLog.Outcome.SUCCESS
        else WalletDeletionLog.Status.PARTIAL
    )

    return cls._save_log(
        log,
        update_fields=(
            "data_disposition",
            "failure_reason",
            "deleted_components",
            "retained_components",
            "failed_components",
            "completed_at",
            "outcome",
            "status",
        ),
    )

@classmethod
@transaction.atomic
def fail(
    cls,
    *,
    failure_reason: str,
    log_id: Any = None,
    deletion_reference: str | None = None,
    failed_components: list[str] | None = None,
    completed_at: datetime | None = None,
) -> WalletDeletionLog:
    """Record an unsuccessful deletion operation."""
    failure_reason = cls._validate_required_text(
        failure_reason,
        field_name="failure_reason",
        label="Failure reason",
    )

    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.status != WalletDeletionLog.Status.IN_PROGRESS:
        raise ValidationError(
            "Only an in-progress deletion operation can be marked as failed."
        )

    log.failure_reason = failure_reason
    log.failed_components = (
        failed_components
        if failed_components is not None
        else log.failed_components
    )
    log.completed_at = completed_at or timezone.now()
    log.status = WalletDeletionLog.Status.FAILED
    log.outcome = WalletDeletionLog.Outcome.FAILURE

    return cls._save_log(
        log,
        update_fields=(
            "failure_reason",
            "failed_components",
            "completed_at",
            "status",
            "outcome",
        ),
    )

@classmethod
@transaction.atomic
def cancel(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    cancelled_at: datetime | None = None,
) -> WalletDeletionLog:
    """Cancel a deletion request before processing has started."""
    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.status not in {
        WalletDeletionLog.Status.REQUESTED,
        WalletDeletionLog.Status.PENDING,
        WalletDeletionLog.Status.APPROVED,
    }:
        raise ValidationError(
            "Only unstarted deletion requests can be cancelled."
        )

    log.status = WalletDeletionLog.Status.CANCELLED
    log.cancelled_at = cancelled_at or timezone.now()

    return cls._save_log(
        log,
        update_fields=("status", "cancelled_at"),
    )

@classmethod
@transaction.atomic
def apply_legal_hold(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
) -> WalletDeletionLog:
    """Apply a legal hold and prevent subsequent purge processing."""
    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.purged_at is not None:
        raise ValidationError(
            "A legal hold cannot reverse an already recorded purge."
        )

    log.legal_hold_applied = True
    log.data_disposition = WalletDeletionLog.DataDisposition.LEGAL_HOLD

    return cls._save_log(
        log,
        update_fields=("legal_hold_applied", "data_disposition"),
    )

@classmethod
@transaction.atomic
def release_legal_hold(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    data_disposition: str = WalletDeletionLog.DataDisposition.RETAINED,
) -> WalletDeletionLog:
    """Release a legal hold and record the resulting data disposition."""
    cls._validate_choice(
        data_disposition,
        choices=WalletDeletionLog.DataDisposition.choices,
        field_name="data_disposition",
        label="data disposition",
    )

    if data_disposition == WalletDeletionLog.DataDisposition.LEGAL_HOLD:
        raise ValidationError(
            "The resulting disposition cannot remain LEGAL_HOLD."
        )

    if data_disposition == WalletDeletionLog.DataDisposition.PURGED:
        raise ValidationError(
            "Use record_purge() to record a completed purge."
        )

    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if not log.legal_hold_applied:
        raise ValidationError(
            "This deletion record does not have an active legal hold."
        )

    log.legal_hold_applied = False
    log.data_disposition = data_disposition

    return cls._save_log(
        log,
        update_fields=("legal_hold_applied", "data_disposition"),
    )

@classmethod
@transaction.atomic
def record_anonymization(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    anonymized_at: datetime | None = None,
) -> WalletDeletionLog:
    """
    Record that anonymization has been completed by another component.
    """
    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.completed_at is None:
        raise ValidationError(
            "Deletion processing must be completed before anonymization is recorded."
        )

    if log.legal_hold_applied:
        raise ValidationError(
            "An operation under legal hold cannot be anonymized."
        )

    if log.purged_at is not None:
        raise ValidationError(
            "An already purged record cannot be marked as anonymized."
        )

    if log.anonymized_at is not None:
        raise ValidationError(
            "Anonymization has already been recorded."
        )

    log.anonymized_at = anonymized_at or timezone.now()
    log.data_disposition = WalletDeletionLog.DataDisposition.ANONYMIZED

    return cls._save_log(
        log,
        update_fields=("anonymized_at", "data_disposition"),
    )

@classmethod
@transaction.atomic
def record_purge(
    cls,
    *,
    log_id: Any = None,
    deletion_reference: str | None = None,
    purged_at: datetime | None = None,
) -> WalletDeletionLog:
    """
    Record that permanent data purging has been completed externally.

    Purging is rejected while a legal hold is active or before the
    retention deadline has elapsed.
    """
    log = cls._get_locked_log(
        log_id=log_id,
        deletion_reference=deletion_reference,
    )

    if log.completed_at is None:
        raise ValidationError(
            "Deletion processing must be completed before purging is recorded."
        )

    if log.status not in {
        WalletDeletionLog.Status.COMPLETED,
        WalletDeletionLog.Status.PARTIAL,
    }:
        raise ValidationError(
            "Only completed or partially completed operations can be purged."
        )

    if log.legal_hold_applied:
        raise ValidationError(
            "Data under legal hold cannot be purged."
        )

    if log.purged_at is not None:
        raise ValidationError(
            "A purge has already been recorded for this deletion operation."
        )

    purge_time = purged_at or timezone.now()

    if log.retention_until is not None and purge_time < log.retention_until:
        raise ValidationError(
            {
                "purged_at": (
                    "Data cannot be purged before its retention period expires."
                )
            }
        )

    log.purged_at = purge_time
    log.data_disposition = WalletDeletionLog.DataDisposition.PURGED

    return cls._save_log(
        log,
        update_fields=("purged_at", "data_disposition"),
    )

@classmethod
def get_by_id(cls, log_id: Any) -> WalletDeletionLog | None:
    """Retrieve a deletion log by primary key."""
    return WalletDeletionLogSelector.get_by_id(log_id)

@classmethod
def get_by_reference(
    cls,
    deletion_reference: str,
) -> WalletDeletionLog | None:
    """Retrieve a deletion log by its unique reference."""
    return WalletDeletionLogSelector.get_by_reference(
        deletion_reference
    )

@classmethod
def get_by_wallet(
    cls,
    wallet: Any,
):
    """Retrieve the deletion history associated with a wallet."""
    return WalletDeletionLogSelector.get_by_wallet(wallet)

@classmethod
def get_by_actor(
    cls,
    actor: Any,
):
    """Retrieve deletion operations initiated by an actor."""
    return WalletDeletionLogSelector.get_by_actor(actor)

@classmethod
def get_by_approver(
    cls,
    approver: Any,
):
    """Retrieve deletion operations approved by a user."""
    return WalletDeletionLogSelector.get_by_approver(approver)

@classmethod
def get_pending_approvals(cls):
    """Retrieve deletion requests awaiting approval."""
    return WalletDeletionLogSelector.get_pending_approvals()

@classmethod
def get_incomplete_operations(cls):
    """Retrieve deletion operations that have not reached a terminal status."""
    return WalletDeletionLogSelector.get_incomplete_operations()

@classmethod
def get_failed_operations(cls):
    """Retrieve failed deletion operations."""
    return WalletDeletionLogSelector.get_failed_operations()

@classmethod
def get_under_legal_hold(cls):
    """Retrieve deletion records currently subject to legal hold."""
    return WalletDeletionLogSelector.get_under_legal_hold()

@classmethod
def get_retention_due(
    cls,
    *,
    as_of: datetime | None = None,
):
    """Retrieve records whose retention deadline has elapsed."""
    return WalletDeletionLogSelector.get_retention_due(as_of=as_of)

@classmethod
def get_purge_candidates(
    cls,
    *,
    as_of: datetime | None = None,
):
    """Retrieve completed records eligible for purge review."""
    return WalletDeletionLogSelector.get_purge_candidates(as_of=as_of)

@classmethod
def search(cls, term: str):
    """Search deletion logs by their human-readable audit identifiers."""
    return WalletDeletionLogSelector.search(term)

@classmethod
def filter_records(cls, **filters: Any):
    """Delegate optional filtering to the deletion-log selector."""
    return WalletDeletionLogSelector.filter_records(**filters)

@classmethod
def list_recent(
    cls,
    *,
    limit: int = 100,
):
    """List the most recently requested deletion operations."""
    return WalletDeletionLogSelector.list_recent(limit=limit)

@classmethod
def list_for_wallet(
    cls,
    wallet: Any,
    *,
    limit: int | None = None,
):
    """List a wallet's deletion history."""
    return WalletDeletionLogSelector.list_for_wallet(
        wallet,
        limit=limit,
    )