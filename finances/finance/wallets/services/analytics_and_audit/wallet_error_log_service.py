from future import annotations

import uuid
from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_error_log_selector import (
WalletErrorLogSelector,
)

class WalletErrorLogService:
"""
Manages wallet error logging, occurrence tracking, lifecycle transitions,
and retry scheduling.

Code
This service records and manages error information. It deliberately does
not execute failed wallet operations or perform automatic retries.
"""

@staticmethod
def _save_validated(
    error_log: WalletErrorLog,
    *,
    update_fields: set[str] | None = None,
    force_insert: bool = False,
) -> WalletErrorLog:
    """Validate an error log before persisting it."""
    error_log.full_clean()
    error_log.save(
        update_fields=update_fields,
        force_insert=force_insert,
    )
    return error_log

@staticmethod
def _get_locked_error_log(
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
) -> WalletErrorLog:
    """Retrieve an error log under a database row lock."""
    if error_log_id is None and not error_reference:
        raise ValueError(
            "Either error_log_id or error_reference must be provided."
        )

    queryset = WalletErrorLog.objects.select_for_update()

    if error_log_id is not None:
        error_log = queryset.filter(pk=error_log_id).first()
    else:
        error_log = queryset.filter(
            error_reference=error_reference
        ).first()

    if error_log is None:
        identifier = (
            f"id={error_log_id}"
            if error_log_id is not None
            else f"reference={error_reference}"
        )
        raise WalletErrorLog.DoesNotExist(
            f"Wallet error log with {identifier} does not exist."
        )

    return error_log

@classmethod
@transaction.atomic
def create_error_log(
    cls,
    *,
    message: str,
    error_reference: str | None = None,
    error_category: str = WalletErrorLog.ErrorCategory.OTHER,
    severity: str = WalletErrorLog.Severity.ERROR,
    actor: Any = None,
    wallet: Any = None,
    **attributes: Any,
) -> WalletErrorLog:
    """
    Create a new wallet error log.

    The caller may provide an error reference for correlation with an
    external operation. When omitted, a unique reference is generated.
    Additional model attributes can be supplied through ``attributes``.
    """
    if not isinstance(message, str) or not message.strip():
        raise ValidationError(
            {"message": "An error message is required."}
        )

    if error_reference is None:
        error_reference = f"WERR-{uuid.uuid4().hex.upper()}"

    if not isinstance(error_reference, str) or not error_reference.strip():
        raise ValidationError(
            {"error_reference": "A valid error reference is required."}
        )

    if WalletErrorLog.objects.filter(
        error_reference=error_reference
    ).exists():
        raise ValidationError(
            {
                "error_reference": (
                    "An error log with this reference already exists."
                )
            }
        )

    reserved_fields = {
        "id",
        "pk",
        "error_reference",
        "message",
        "error_category",
        "severity",
        "actor",
        "wallet",
        "status",
        "recorded_at",
        "updated_at",
    }
    invalid_fields = reserved_fields.intersection(attributes)

    if invalid_fields:
        raise ValueError(
            "These attributes must be supplied through their dedicated "
            f"arguments or managed by the service: "
            f"{', '.join(sorted(invalid_fields))}."
        )

    error_log = WalletErrorLog(
        error_reference=error_reference.strip(),
        message=message.strip(),
        error_category=error_category,
        severity=severity,
        actor=actor,
        wallet=wallet,
        **attributes,
    )

    return cls._save_validated(
        error_log,
        force_insert=True,
    )

@classmethod
@transaction.atomic
def record_occurrence(
    cls,
    *,
    error_reference: str,
    message: str | None = None,
    severity: str | None = None,
    description: str | None = None,
    traceback: str | None = None,
    actor: Any = None,
    context: dict[str, Any] | None = None,
    request_payload: dict[str, Any] | None = None,
    response_payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    occurred_at: datetime | None = None,
) -> WalletErrorLog:
    """
    Record another occurrence of an existing error.

    Existing error identity and classification are preserved. The
    occurrence count and last-occurrence timestamp are updated, while
    optional diagnostic information is refreshed when supplied.
    """
    if not error_reference:
        raise ValueError("error_reference is required.")

    occurred_at = occurred_at or timezone.now()

    error_log = cls._get_locked_error_log(
        error_reference=error_reference
    )

    if occurred_at < error_log.first_occurred_at:
        raise ValidationError(
            {
                "occurred_at": (
                    "A new occurrence cannot precede the first "
                    "recorded occurrence."
                )
            }
        )

    error_log.occurrence_count += 1
    error_log.last_occurred_at = max(
        error_log.last_occurred_at,
        occurred_at,
    )

    if message is not None:
        if not message.strip():
            raise ValidationError(
                {"message": "An error message cannot be empty."}
            )
        error_log.message = message.strip()

    if severity is not None:
        error_log.severity = severity

    if description is not None:
        error_log.description = description

    if traceback is not None:
        error_log.traceback = traceback

    if actor is not None:
        error_log.actor = actor

    if context is not None:
        error_log.context = context

    if request_payload is not None:
        error_log.request_payload = request_payload

    if response_payload is not None:
        error_log.response_payload = response_payload

    if metadata is not None:
        error_log.metadata = metadata

    # A recurring error is active again unless it was explicitly ignored.
    if error_log.status in {
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    }:
        error_log.status = WalletErrorLog.Status.OPEN
        error_log.acknowledged_at = None
        error_log.resolved_at = None
        error_log.closed_at = None
        error_log.resolved_by = None
        error_log.resolution_type = ""
        error_log.resolution_notes = ""

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def acknowledge_error(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    acknowledged_at: datetime | None = None,
) -> WalletErrorLog:
    """Acknowledge an open or already acknowledged error."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if error_log.status == WalletErrorLog.Status.ACKNOWLEDGED:
        return error_log

    if error_log.status != WalletErrorLog.Status.OPEN:
        raise ValidationError(
            {
                "status": (
                    "Only open errors can be acknowledged."
                )
            }
        )

    error_log.status = WalletErrorLog.Status.ACKNOWLEDGED
    error_log.acknowledged_at = (
        acknowledged_at or timezone.now()
    )

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def start_investigation(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    acknowledged_at: datetime | None = None,
) -> WalletErrorLog:
    """Move an acknowledged error into investigation."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if error_log.status == WalletErrorLog.Status.INVESTIGATING:
        return error_log

    if error_log.status not in {
        WalletErrorLog.Status.OPEN,
        WalletErrorLog.Status.ACKNOWLEDGED,
    }:
        raise ValidationError(
            {
                "status": (
                    "Only open or acknowledged errors can be "
                    "moved into investigation."
                )
            }
        )

    error_log.status = WalletErrorLog.Status.INVESTIGATING

    if error_log.acknowledged_at is None:
        error_log.acknowledged_at = (
            acknowledged_at or timezone.now()
        )

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def resolve_error(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    resolved_by: Any = None,
    resolution_type: str = WalletErrorLog.ResolutionType.OTHER,
    resolution_notes: str = "",
    resolved_at: datetime | None = None,
) -> WalletErrorLog:
    """
    Resolve an active error and record its resolution details.

    Resolution is a lifecycle operation only. It does not modify wallet
    balances, reverse transactions, or execute compensating operations.
    """
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if error_log.status in {
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    }:
        raise ValidationError(
            {"status": "This error has already been resolved."}
        )

    if error_log.status == WalletErrorLog.Status.IGNORED:
        raise ValidationError(
            {"status": "Ignored errors cannot be resolved."}
        )

    resolved_at = resolved_at or timezone.now()

    error_log.status = WalletErrorLog.Status.RESOLVED
    error_log.acknowledged_at = (
        error_log.acknowledged_at or resolved_at
    )
    error_log.resolved_at = resolved_at
    error_log.resolved_by = resolved_by
    error_log.resolution_type = resolution_type
    error_log.resolution_notes = resolution_notes

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def close_error(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    closed_at: datetime | None = None,
) -> WalletErrorLog:
    """Close an error that has already been resolved."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if error_log.status == WalletErrorLog.Status.CLOSED:
        return error_log

    if error_log.status != WalletErrorLog.Status.RESOLVED:
        raise ValidationError(
            {
                "status": (
                    "Only resolved errors can be closed."
                )
            }
        )

    error_log.status = WalletErrorLog.Status.CLOSED
    error_log.closed_at = closed_at or timezone.now()

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def ignore_error(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
) -> WalletErrorLog:
    """Mark an active error as ignored."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if error_log.status == WalletErrorLog.Status.IGNORED:
        return error_log

    if error_log.status in {
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
    }:
        raise ValidationError(
            {
                "status": (
                    "Resolved or closed errors cannot be ignored."
                )
            }
        )

    error_log.status = WalletErrorLog.Status.IGNORED
    error_log.next_retry_at = None

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def schedule_retry(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    next_retry_at: datetime,
) -> WalletErrorLog:
    """
    Schedule the next retry time for a retryable error.

    This operation only records the schedule; a separate worker or
    application component must execute the actual retry.
    """
    if next_retry_at is None:
        raise ValidationError(
            {"next_retry_at": "A retry schedule time is required."}
        )

    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if not error_log.is_retryable:
        raise ValidationError(
            {
                "is_retryable": (
                    "A retry cannot be scheduled for a non-retryable "
                    "error."
                )
            }
        )

    if error_log.status in {
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
        WalletErrorLog.Status.IGNORED,
    }:
        raise ValidationError(
            {
                "status": (
                    "A retry cannot be scheduled for a resolved, "
                    "closed, or ignored error."
                )
            }
        )

    if (
        error_log.max_retries
        and error_log.retry_count >= error_log.max_retries
    ):
        raise ValidationError(
            {
                "retry_count": (
                    "The configured retry limit has been reached."
                )
            }
        )

    if error_log.last_retry_at and next_retry_at < error_log.last_retry_at:
        raise ValidationError(
            {
                "next_retry_at": (
                    "The next retry cannot be scheduled before the "
                    "last recorded retry."
                )
            }
        )

    error_log.next_retry_at = next_retry_at

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def record_retry(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    retried_at: datetime | None = None,
    next_retry_at: datetime | None = None,
    retry_succeeded: bool = False,
    response_payload: dict[str, Any] | None = None,
    resolution_notes: str | None = None,
) -> WalletErrorLog:
    """
    Record the outcome of an externally executed retry.

    The service does not execute the retry itself. A successful retry
    resolves the error using RETRY as its resolution type. A failed
    retry increments the retry count and may schedule another attempt.
    """
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if not error_log.is_retryable:
        raise ValidationError(
            {
                "is_retryable": (
                    "A retry cannot be recorded for a non-retryable "
                    "error."
                )
            }
        )

    if error_log.status in {
        WalletErrorLog.Status.RESOLVED,
        WalletErrorLog.Status.CLOSED,
        WalletErrorLog.Status.IGNORED,
    }:
        raise ValidationError(
            {
                "status": (
                    "Retries cannot be recorded for resolved, closed, "
                    "or ignored errors."
                )
            }
        )

    if (
        error_log.max_retries
        and error_log.retry_count >= error_log.max_retries
    ):
        raise ValidationError(
            {
                "retry_count": (
                    "The configured retry limit has been reached."
                )
            }
        )

    retried_at = retried_at or timezone.now()

    if (
        error_log.last_retry_at
        and retried_at < error_log.last_retry_at
    ):
        raise ValidationError(
            {
                "retried_at": (
                    "A retry cannot be recorded before the previous "
                    "retry."
                )
            }
        )

    error_log.retry_count += 1
    error_log.last_retry_at = retried_at
    error_log.next_retry_at = None

    if response_payload is not None:
        error_log.response_payload = response_payload

    if retry_succeeded:
        error_log.status = WalletErrorLog.Status.RESOLVED
        error_log.acknowledged_at = (
            error_log.acknowledged_at or retried_at
        )
        error_log.resolved_at = retried_at
        error_log.resolution_type = (
            WalletErrorLog.ResolutionType.RETRY
        )
        error_log.resolution_notes = (
            resolution_notes
            or "The operation succeeded on retry."
        )
    elif next_retry_at is not None:
        if next_retry_at < retried_at:
            raise ValidationError(
                {
                    "next_retry_at": (
                        "The next retry cannot be scheduled before "
                        "the current retry."
                    )
                }
            )

        if (
            error_log.max_retries
            and error_log.retry_count >= error_log.max_retries
        ):
            raise ValidationError(
                {
                    "next_retry_at": (
                        "The retry limit has been reached; no further "
                        "retry can be scheduled."
                    )
                }
            )

        error_log.next_retry_at = next_retry_at

    elif resolution_notes is not None:
        error_log.resolution_notes = resolution_notes

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def update_diagnostics(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    description: str | None = None,
    traceback: str | None = None,
    context: dict[str, Any] | None = None,
    request_payload: dict[str, Any] | None = None,
    response_payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> WalletErrorLog:
    """Update diagnostic details without changing the error lifecycle."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if description is not None:
        error_log.description = description

    if traceback is not None:
        error_log.traceback = traceback

    if context is not None:
        error_log.context = context

    if request_payload is not None:
        error_log.request_payload = request_payload

    if response_payload is not None:
        error_log.response_payload = response_payload

    if metadata is not None:
        error_log.metadata = metadata

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def update_retry_configuration(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
    is_retryable: bool,
    max_retries: int | None = None,
) -> WalletErrorLog:
    """Update retry eligibility and the configured retry limit."""
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )

    if max_retries is not None and max_retries < 0:
        raise ValidationError(
            {"max_retries": "The retry limit cannot be negative."}
        )

    if not is_retryable and error_log.retry_count > 0:
        raise ValidationError(
            {
                "is_retryable": (
                    "An error with recorded retries cannot be marked "
                    "as non-retryable."
                )
            }
        )

    error_log.is_retryable = is_retryable

    if max_retries is not None:
        error_log.max_retries = max_retries

    if not is_retryable:
        error_log.next_retry_at = None

    return cls._save_validated(error_log)

@classmethod
@transaction.atomic
def delete_error_log(
    cls,
    error_log_id: UUID | str | None = None,
    *,
    error_reference: str | None = None,
) -> bool:
    """
    Delete an error log explicitly.

    Deletion is permanent. Callers should apply their audit-retention
    policies before invoking this operation.
    """
    error_log = cls._get_locked_error_log(
        error_log_id,
        error_reference=error_reference,
    )
    error_log.delete()
    return True

# ------------------------------------------------------------------
# Read operations delegated to the selector
# ------------------------------------------------------------------

@classmethod
def get_by_id(
    cls,
    error_log_id: UUID | str,
) -> WalletErrorLog | None:
    return WalletErrorLogSelector.get_by_id(error_log_id)

@classmethod
def get_by_reference(
    cls,
    error_reference: str,
) -> WalletErrorLog | None:
    return WalletErrorLogSelector.get_by_reference(error_reference)

@classmethod
def filter_records(
    cls,
    **filters: Any,
):
    return WalletErrorLogSelector.filter_records(**filters)

@classmethod
def get_for_wallet(
    cls,
    wallet: Any = None,
    *,
    wallet_id: UUID | str | None = None,
):
    return WalletErrorLogSelector.get_for_wallet(
        wallet,
        wallet_id=wallet_id,
    )

@classmethod
def get_for_actor(
    cls,
    actor: Any = None,
    *,
    actor_id: Any = None,
):
    return WalletErrorLogSelector.get_for_actor(
        actor,
        actor_id=actor_id,
    )

@classmethod
def get_resolved_by(
    cls,
    user: Any = None,
    *,
    user_id: Any = None,
):
    return WalletErrorLogSelector.get_resolved_by(
        user,
        user_id=user_id,
    )

@classmethod
def get_by_status(cls, status: str):
    return WalletErrorLogSelector.get_by_status(status)

@classmethod
def get_open_errors(cls):
    return WalletErrorLogSelector.get_open_errors()

@classmethod
def get_unresolved_errors(cls):
    return WalletErrorLogSelector.get_unresolved_errors()

@classmethod
def get_critical_errors(cls):
    return WalletErrorLogSelector.get_critical_errors()

@classmethod
def get_by_category(cls, error_category: str):
    return WalletErrorLogSelector.get_by_category(error_category)

@classmethod
def get_by_severity(cls, severity: str):
    return WalletErrorLogSelector.get_by_severity(severity)

@classmethod
def get_by_error_code(cls, error_code: str):
    return WalletErrorLogSelector.get_by_error_code(error_code)

@classmethod
def get_by_correlation_id(cls, correlation_id: str):
    return WalletErrorLogSelector.get_by_correlation_id(correlation_id)

@classmethod
def get_by_request_id(cls, request_id: str):
    return WalletErrorLogSelector.get_by_request_id(request_id)

@classmethod
def get_by_transaction_reference(
    cls,
    transaction_reference: str,
):
    return WalletErrorLogSelector.get_by_transaction_reference(
        transaction_reference
    )

@classmethod
def get_by_provider_reference(cls, provider_reference: str):
    return WalletErrorLogSelector.get_by_provider_reference(
        provider_reference
    )

@classmethod
def get_retryable_errors(cls):
    return WalletErrorLogSelector.get_retryable_errors()

@classmethod
def get_due_retries(
    cls,
    *,
    as_of: datetime | None = None,
):
    return WalletErrorLogSelector.get_due_retries(as_of=as_of)

@classmethod
def get_by_source(cls, source: str):
    return WalletErrorLogSelector.get_by_source(source)

@classmethod
def get_by_operation(cls, operation: str):
    return WalletErrorLogSelector.get_by_operation(operation)

@classmethod
def get_by_component(cls, component: str):
    return WalletErrorLogSelector.get_by_component(component)

@classmethod
def get_by_external_reference(cls, external_reference: str):
    return WalletErrorLogSelector.get_by_external_reference(
        external_reference
    )

@classmethod
def get_by_idempotency_key(cls, idempotency_key: str):
    return WalletErrorLogSelector.get_by_idempotency_key(
        idempotency_key
    )

@classmethod
def get_occurrence_window(
    cls,
    *,
    start: datetime,
    end: datetime,
):
    return WalletErrorLogSelector.get_occurrence_window(
        start=start,
        end=end,
    )

@classmethod
def get_recent_errors(
    cls,
    *,
    limit: int = 100,
):
    return WalletErrorLogSelector.get_recent_errors(limit=limit)

@classmethod
def get_repeated_errors(
    cls,
    *,
    minimum_occurrences: int = 2,
):
    return WalletErrorLogSelector.get_repeated_errors(
        minimum_occurrences=minimum_occurrences
    )

@classmethod
def get_with_http_errors(
    cls,
    *,
    minimum_status_code: int | None = None,
    maximum_status_code: int | None = None,
):
    return WalletErrorLogSelector.get_with_http_errors(
        minimum_status_code=minimum_status_code,
        maximum_status_code=maximum_status_code,
    )

@classmethod
def get_by_resolution_type(cls, resolution_type: str):
    return WalletErrorLogSelector.get_by_resolution_type(
        resolution_type
    )

@classmethod
def get_unacknowledged_errors(cls):
    return WalletErrorLogSelector.get_unacknowledged_errors()

@classmethod
def get_by_ip_address(cls, ip_address: str):
    return WalletErrorLogSelector.get_by_ip_address(ip_address)

@classmethod
def count_by_status(cls) -> dict[str, int]:
    return WalletErrorLogSelector.count_by_status()

@classmethod
def count_by_severity(cls) -> dict[str, int]:
    return WalletErrorLogSelector.count_by_severity()

@classmethod
def count_by_category(cls) -> dict[str, int]:
    return WalletErrorLogSelector.count_by_category()

@classmethod
def get_error_statistics(
    cls,
    *,
    recorded_from: datetime | None = None,
    recorded_to: datetime | None = None,
) -> dict[str, int]:
    return WalletErrorLogSelector.get_error_statistics(
        recorded_from=recorded_from,
        recorded_to=recorded_to,
    )