from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_access_log_selector import (
WalletAccessLogSelector,
)

class WalletAccessLogService:
"""
Service for recording and retrieving immutable wallet access audit events.

Responsibilities:
- Validate and persist wallet access audit records.
- Expose selector-backed retrieval, filtering, and reporting operations.
- Preserve audit records as append-only records through this service.

Non-responsibilities:
- Authorizing wallet access or evaluating access policies.
- Executing wallet operations such as funding, withdrawal, or transfer.
- Updating or deleting existing audit records.
- Sanitizing request metadata; callers must provide sanitized metadata.
"""

model = WalletAccessLog
selector = WalletAccessLogSelector

@classmethod
@transaction.atomic
def create_log(
    cls,
    **attributes: Any,
) -> WalletAccessLog:
    """
    Validate and persist a new wallet access audit record.

    All model fields may be supplied as keyword arguments. Required
    fields, field constraints, and model-level validation are enforced
    through full_clean() before persistence.
    """
    log = cls.model(**attributes)
    log.full_clean()

    try:
        log.save(force_insert=True)
    except IntegrityError as exc:
        raise ValidationError(
            "The wallet access log could not be created because "
            "one or more database constraints were violated."
        ) from exc

    return cls.selector.get_by_id(log.pk) or log

@classmethod
def record_access(
    cls,
    **attributes: Any,
) -> WalletAccessLog:
    """
    Record an access attempt or access-related wallet action.

    This is the domain-facing entry point for appending an audit event.
    """
    return cls.create_log(**attributes)

@classmethod
def get_queryset(cls) -> QuerySet[WalletAccessLog]:
    """Return the default ordered wallet access log queryset."""
    return cls.selector.get_queryset()

@classmethod
def get_by_id(
    cls,
    log_id: UUID,
) -> WalletAccessLog | None:
    """Retrieve an audit record by its UUID."""
    return cls.selector.get_by_id(log_id)

@classmethod
def get_by_wallet(
    cls,
    wallet_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with a wallet."""
    return cls.selector.get_by_wallet(wallet_id)

@classmethod
def get_by_actor(
    cls,
    actor_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records initiated by an actor UUID."""
    return cls.selector.get_by_actor(actor_id)

@classmethod
def get_by_actor_reference(
    cls,
    actor_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records matching an external actor reference."""
    return cls.selector.get_by_actor_reference(actor_reference)

@classmethod
def get_by_actor_type(
    cls,
    actor_type: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records for a particular actor type."""
    return cls.selector.get_by_actor_type(actor_type)

@classmethod
def get_by_action(
    cls,
    action: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records matching an action."""
    return cls.selector.get_by_action(action)

@classmethod
def get_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records matching an outcome."""
    return cls.selector.get_by_outcome(outcome)

@classmethod
def get_by_access_method(
    cls,
    access_method: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records matching an access method."""
    return cls.selector.get_by_access_method(access_method)

@classmethod
def get_by_policy(
    cls,
    access_policy_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with an access policy."""
    return cls.selector.get_by_policy(access_policy_id)

@classmethod
def get_by_assignment(
    cls,
    access_assignment_id: UUID,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with an access assignment."""
    return cls.selector.get_by_assignment(access_assignment_id)

@classmethod
def get_by_session(
    cls,
    session_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with a session."""
    return cls.selector.get_by_session(session_reference)

@classmethod
def get_by_request(
    cls,
    request_id: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with a request."""
    return cls.selector.get_by_request(request_id)

@classmethod
def get_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records originating from an IP address."""
    return cls.selector.get_by_ip_address(ip_address)

@classmethod
def get_by_device(
    cls,
    device_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records associated with a device."""
    return cls.selector.get_by_device(device_reference)

@classmethod
def get_by_reason_code(
    cls,
    reason_code: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve audit records matching a reason code."""
    return cls.selector.get_by_reason_code(reason_code)

@classmethod
def get_security_relevant(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve denied, failed, challenged, and blocked events."""
    return cls.selector.get_security_relevant()

@classmethod
def get_successful(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve successful access events."""
    return cls.selector.get_successful()

@classmethod
def get_denied(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve denied access events."""
    return cls.selector.get_denied()

@classmethod
def get_failed(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve failed access events."""
    return cls.selector.get_failed()

@classmethod
def get_blocked(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve blocked access events."""
    return cls.selector.get_blocked()

@classmethod
def get_challenge_required(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve events requiring additional verification."""
    return cls.selector.get_challenge_required()

@classmethod
def get_requiring_additional_verification(
    cls,
    *,
    verification_method: str | None = None,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events flagged for additional verification."""
    return cls.selector.get_requiring_additional_verification(
        verification_method=verification_method,
    )

@classmethod
def get_anonymous_events(cls) -> QuerySet[WalletAccessLog]:
    """Retrieve events initiated by anonymous actors."""
    return cls.selector.get_anonymous_events()

@classmethod
def get_by_verification_reference(
    cls,
    verification_reference: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events associated with a verification attempt."""
    return cls.selector.get_by_verification_reference(
        verification_reference,
    )

@classmethod
def get_by_response_status(
    cls,
    response_status_code: int,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events matching an HTTP response status."""
    return cls.selector.get_by_response_status(response_status_code)

@classmethod
def get_by_http_method(
    cls,
    http_method: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events matching an HTTP method."""
    return cls.selector.get_by_http_method(http_method)

@classmethod
def get_by_endpoint(
    cls,
    endpoint: str,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events for an exact endpoint."""
    return cls.selector.get_by_endpoint(endpoint)

@classmethod
def get_in_time_range(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events occurring within an inclusive time range."""
    return cls.selector.get_in_time_range(start, end)

@classmethod
def get_since(
    cls,
    start: datetime,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events occurring at or after a datetime."""
    return cls.selector.get_since(start)

@classmethod
def get_until(
    cls,
    end: datetime,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events occurring at or before a datetime."""
    return cls.selector.get_until(end)

@classmethod
def get_recent(
    cls,
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Retrieve the most recent audit events."""
    return cls.selector.get_recent(limit=limit)

@classmethod
def get_recent_for_wallet(
    cls,
    wallet_id: UUID,
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Retrieve the most recent events for a wallet."""
    return cls.selector.get_recent_for_wallet(
        wallet_id,
        limit=limit,
    )

@classmethod
def get_recent_for_actor(
    cls,
    actor_id: UUID,
    *,
    limit: int = 100,
) -> QuerySet[WalletAccessLog]:
    """Retrieve the most recent events for an actor."""
    return cls.selector.get_recent_for_actor(
        actor_id,
        limit=limit,
    )

@classmethod
def filter_logs(
    cls,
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
    """Retrieve audit events matching the supplied filters."""
    return cls.selector.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=actor_type,
        actor_reference=actor_reference,
        action=action,
        outcome=outcome,
        access_method=access_method,
        access_policy_id=access_policy_id,
        access_assignment_id=access_assignment_id,
        session_reference=session_reference,
        request_id=request_id,
        ip_address=ip_address,
        device_reference=device_reference,
        reason_code=reason_code,
        response_status_code=response_status_code,
        requires_additional_verification=(
            requires_additional_verification
        ),
        verification_method=verification_method,
        start=start,
        end=end,
    )

@classmethod
def search(
    cls,
    search_term: str,
) -> QuerySet[WalletAccessLog]:
    """Search audit identifiers, endpoints, and descriptions."""
    return cls.selector.search(search_term)

@classmethod
def get_wallet_activity_summary(
    cls,
    wallet_id: UUID,
) -> dict[str, int]:
    """Return outcome counts for a wallet's access activity."""
    return cls.selector.get_wallet_activity_summary(wallet_id)

@classmethod
def get_outcome_counts(
    cls,
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by outcome."""
    return cls.selector.get_outcome_counts(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
        end=end,
    )

@classmethod
def get_action_counts(
    cls,
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by action."""
    return cls.selector.get_action_counts(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
        end=end,
    )

@classmethod
def get_access_method_counts(
    cls,
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by access method."""
    return cls.selector.get_access_method_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_actor_type_counts(
    cls,
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return grouped event counts by actor type."""
    return cls.selector.get_actor_type_counts(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_distinct_actor_ids(
    cls,
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return distinct non-null actor UUIDs."""
    return cls.selector.get_distinct_actor_ids(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_distinct_ip_addresses(
    cls,
    *,
    wallet_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet:
    """Return distinct non-null IP addresses."""
    return cls.selector.get_distinct_ip_addresses(
        wallet_id=wallet_id,
        start=start,
        end=end,
    )

@classmethod
def get_suspicious_activity(
    cls,
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletAccessLog]:
    """Retrieve security-relevant events within optional boundaries."""
    return cls.selector.get_suspicious_activity(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
        end=end,
    )

@classmethod
def get_by_metadata_value(
    cls,
    *,
    field: str,
    key: str,
    value: Any,
) -> QuerySet[WalletAccessLog]:
    """Retrieve events matching a top-level JSON metadata value."""
    return cls.selector.get_by_metadata_value(
        field=field,
        key=key,
        value=value,
    )

@classmethod
def get_queryset_for_export(
    cls,
    *,
    wallet_id: UUID | None = None,
    actor_id: UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> QuerySet[WalletAccessLog]:
    """Return the selector's bounded-field queryset for audit exports."""
    return cls.selector.get_queryset_for_export(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
        end=end,
    )

@classmethod
def get_events_for_security_review(
    cls,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 500,
) -> QuerySet[WalletAccessLog]:
    """Retrieve recent security-relevant events for review."""
    return cls.selector.get_events_for_security_review(
        start=start,
        end=end,
        limit=limit,
    )