from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_audit_log_selector import (
    filter_payment_provider_audit_logs,
    get_payment_provider_audit_log_by_id,
    get_payment_provider_audit_log_count,
    get_payment_provider_audit_log_counts,
    get_payment_provider_audit_log_queryset,
    get_payment_provider_audit_logs,
    get_payment_provider_audit_logs_by_action,
    get_payment_provider_audit_logs_by_actor,
    get_payment_provider_audit_logs_by_actor_id,
    get_payment_provider_audit_logs_by_category,
    get_payment_provider_audit_logs_by_correlation_id,
    get_payment_provider_audit_logs_by_event_type,
    get_payment_provider_audit_logs_by_outcome,
    get_payment_provider_audit_logs_by_provider,
    get_payment_provider_audit_logs_by_provider_id,
    get_payment_provider_audit_logs_by_request_id,
    get_payment_provider_audit_logs_by_severity,
    get_payment_provider_audit_logs_by_source,
    get_payment_provider_audit_logs_by_target,
    get_payment_provider_audit_logs_for_export,
    get_payment_provider_critical_audit_logs,
    get_payment_provider_failed_audit_logs,
    get_payment_provider_recent_audit_logs,
    get_payment_provider_security_audit_logs,
)

_SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "privatekey",
    "authorization",
    "credential",
    "card_number",
    "cardnumber",
    "cvv",
    "cvc",
    "security_code",
    "account_number",
    "accountnumber",
    "pin",
)

_REDACTED_VALUE = "[REDACTED]"

_REQUIRED_CREATE_FIELDS = {
    "payment_provider",
    "action",
    "category",
    "event_type",
}

_ALLOWED_CREATE_FIELDS = {
    "payment_provider",
    "actor",
    "actor_identifier",
    "action",
    "category",
    "severity",
    "outcome",
    "source",
    "event_type",
    "description",
    "target_type",
    "target_id",
    "target_label",
    "changes",
    "previous_state",
    "new_state",
    "metadata",
    "correlation_id",
    "request_id",
    "ip_address",
    "user_agent",
    "occurred_at",
}

_DEFAULT_VALUES = {
    "actor": None,
    "actor_identifier": "",
    "severity": PaymentProviderAuditLog.Severity.INFO,
    "outcome": PaymentProviderAuditLog.Outcome.SUCCESS,
    "source": PaymentProviderAuditLog.Source.SYSTEM,
    "description": "",
    "target_type": "",
    "target_id": "",
    "target_label": "",
    "changes": None,
    "previous_state": None,
    "new_state": None,
    "metadata": None,
    "correlation_id": "",
    "request_id": "",
    "ip_address": None,
    "user_agent": "",
    "occurred_at": None,
}


def _normalize_text(value: Any, field_name: str) -> str:
    if value is None:
        return ""

    if not isinstance(value, str):
        raise ValidationError(
            {field_name: "This field must be a string."}
        )

    return value.strip()


def _validate_choice(value: Any, choices, field_name: str) -> str:
    normalized = _normalize_text(value, field_name).upper()

    if normalized not in {choice[0] for choice in choices}:
        raise ValidationError(
            {field_name: "Select a valid choice."}
        )

    return normalized


def _validate_json_object(value: Any, field_name: str, *, nullable=False):
    if value is None and nullable:
        return None

    if not isinstance(value, Mapping):
        raise ValidationError(
            {field_name: "This field must be a JSON object."}
        )

    return _sanitize_sensitive_data(dict(value))


def _is_sensitive_key(key: Any) -> bool:
    normalized = str(key).lower().replace("-", "_").replace(" ", "_")

    return any(
        sensitive_part in normalized
        for sensitive_part in _SENSITIVE_KEY_PARTS
    )


def _sanitize_sensitive_data(value: Any) -> Any:
    """
    Recursively redact values stored under sensitive JSON keys.

    Audit data may contain operational context and sanitized state snapshots,
    but credentials and sensitive payment information must never be persisted.
    """
    if isinstance(value, Mapping):
        sanitized = {}

        for key, item in value.items():
            if _is_sensitive_key(key):
                sanitized[key] = _REDACTED_VALUE
            else:
                sanitized[key] = _sanitize_sensitive_data(item)

        return sanitized

    if isinstance(value, (list, tuple)):
        return [
            _sanitize_sensitive_data(item)
            for item in value
        ]

    return value


def _validate_create_data(data: Mapping[str, Any]) -> dict:
    if not isinstance(data, Mapping):
        raise ValidationError(
            {"data": "Audit event data must be a mapping."}
        )

    payload = dict(data)
    unknown_fields = set(payload) - _ALLOWED_CREATE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                "data": (
                    "Unsupported audit event fields: "
                    + ", ".join(sorted(unknown_fields))
                )
            }
        )

    missing_fields = _REQUIRED_CREATE_FIELDS - set(payload)

    if missing_fields:
        raise ValidationError(
            {
                field: "This field is required."
                for field in sorted(missing_fields)
            }
        )

    provider = payload.get("payment_provider")

    if provider is None or not getattr(provider, "pk", None):
        raise ValidationError(
            {
                "payment_provider": (
                    "A saved payment provider instance is required."
                )
            }
        )

    actor = payload.get("actor")

    if actor is not None and not getattr(actor, "pk", None):
        raise ValidationError(
            {"actor": "The actor must be a saved user instance or null."}
        )

    payload["action"] = _validate_choice(
        payload["action"],
        PaymentProviderAuditLog.Action.choices,
        "action",
    )
    payload["category"] = _validate_choice(
        payload["category"],
        PaymentProviderAuditLog.Category.choices,
        "category",
    )
    payload["severity"] = _validate_choice(
        payload.get("severity", _DEFAULT_VALUES["severity"]),
        PaymentProviderAuditLog.Severity.choices,
        "severity",
    )
    payload["outcome"] = _validate_choice(
        payload.get("outcome", _DEFAULT_VALUES["outcome"]),
        PaymentProviderAuditLog.Outcome.choices,
        "outcome",
    )
    payload["source"] = _validate_choice(
        payload.get("source", _DEFAULT_VALUES["source"]),
        PaymentProviderAuditLog.Source.choices,
        "source",
    )

    for field_name in (
        "actor_identifier",
        "event_type",
        "description",
        "target_type",
        "target_id",
        "target_label",
        "correlation_id",
        "request_id",
        "user_agent",
    ):
        if field_name in payload:
            payload[field_name] = _normalize_text(
                payload[field_name],
                field_name,
            )
        elif field_name in _DEFAULT_VALUES:
            payload[field_name] = _DEFAULT_VALUES[field_name]

    if not payload["event_type"]:
        raise ValidationError(
            {"event_type": "An event type is required."}
        )

    if not payload["actor_identifier"] and actor is not None:
        payload["actor_identifier"] = f"user:{actor.pk}"

    if "changes" in payload:
        payload["changes"] = _validate_json_object(
            payload["changes"],
            "changes",
        )
    else:
        payload["changes"] = {}

    if "metadata" in payload:
        payload["metadata"] = _validate_json_object(
            payload["metadata"],
            "metadata",
        )
    else:
        payload["metadata"] = {}

    for field_name in ("previous_state", "new_state"):
        payload[field_name] = _validate_json_object(
            payload.get(field_name),
            field_name,
            nullable=True,
        )

    occurred_at = payload.get("occurred_at")

    if occurred_at is None:
        payload["occurred_at"] = timezone.now()
    elif not isinstance(occurred_at, datetime):
        raise ValidationError(
            {"occurred_at": "A valid datetime is required."}
        )

    return payload


@transaction.atomic
def create_payment_provider_audit_log(
    *,
    payment_provider=None,
    actor=None,
    action=None,
    category=None,
    event_type=None,
    **kwargs,
) -> PaymentProviderAuditLog:
    """
    Create an immutable audit event for a payment provider operation.

    The event is validated before persistence. Sensitive values nested inside
    JSON payloads are redacted before the record is saved.
    """
    data = {
        "payment_provider": payment_provider,
        "actor": actor,
        "action": action,
        "category": category,
        "event_type": event_type,
        **kwargs,
    }

    payload = _validate_create_data(data)
    audit_log = PaymentProviderAuditLog(**payload)
    audit_log.full_clean()
    audit_log.save(force_insert=True)

    return audit_log


@transaction.atomic
def record_payment_provider_audit_event(
    *,
    payment_provider,
    action,
    category,
    event_type,
    actor=None,
    description="",
    severity=PaymentProviderAuditLog.Severity.INFO,
    outcome=PaymentProviderAuditLog.Outcome.SUCCESS,
    source=PaymentProviderAuditLog.Source.SYSTEM,
    target_type="",
    target_id="",
    target_label="",
    changes=None,
    previous_state=None,
    new_state=None,
    metadata=None,
    actor_identifier="",
    correlation_id="",
    request_id="",
    ip_address=None,
    user_agent="",
    occurred_at=None,
) -> PaymentProviderAuditLog:
    """
    Record a provider audit event using explicit, commonly used event fields.

    This is the preferred entry point for provider services that need to
    capture an operational or administrative event.
    """
    return create_payment_provider_audit_log(
        payment_provider=payment_provider,
        actor=actor,
        actor_identifier=actor_identifier,
        action=action,
        category=category,
        severity=severity,
        outcome=outcome,
        source=source,
        event_type=event_type,
        description=description,
        target_type=target_type,
        target_id=target_id,
        target_label=target_label,
        changes={} if changes is None else changes,
        previous_state=previous_state,
        new_state=new_state,
        metadata={} if metadata is None else metadata,
        correlation_id=correlation_id,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        occurred_at=occurred_at,
    )


def get_payment_provider_audit_log(
    audit_log_id: UUID | str,
) -> PaymentProviderAuditLog | None:
    """Retrieve a single provider audit event by its primary key."""
    return get_payment_provider_audit_log_by_id(audit_log_id)


def list_payment_provider_audit_logs(**filters):
    """
    Retrieve audit events using the selector's supported filters and ordering.

    Returns a lazy queryset.
    """
    return get_payment_provider_audit_logs(**filters)


def filter_payment_provider_audit_log_queryset(
    queryset=None,
    **filters,
):
    """Apply reusable audit filters to an existing or default queryset."""
    return filter_payment_provider_audit_logs(
        queryset=queryset,
        **filters,
    )


def get_payment_provider_audit_logs_for_provider(payment_provider):
    """Retrieve all audit events associated with a provider."""
    return get_payment_provider_audit_logs_by_provider(payment_provider)


def get_payment_provider_audit_logs_for_provider_id(payment_provider_id):
    """Retrieve provider audit events using the provider primary key."""
    return get_payment_provider_audit_logs_by_provider_id(
        payment_provider_id
    )


def get_payment_provider_audit_logs_for_actor(actor):
    """Retrieve audit events attributed to a user."""
    return get_payment_provider_audit_logs_by_actor(actor)


def get_payment_provider_audit_logs_for_actor_id(actor_id):
    """Retrieve audit events attributed to a user primary key."""
    return get_payment_provider_audit_logs_by_actor_id(actor_id)


def get_payment_provider_audit_logs_for_action(
    action: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching an action."""
    return get_payment_provider_audit_logs_by_action(
        action,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_category(
    category: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching a category."""
    return get_payment_provider_audit_logs_by_category(
        category,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_severity(
    severity: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching a severity."""
    return get_payment_provider_audit_logs_by_severity(
        severity,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_outcome(
    outcome: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching an outcome."""
    return get_payment_provider_audit_logs_by_outcome(
        outcome,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_source(
    source: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching an event source."""
    return get_payment_provider_audit_logs_by_source(
        source,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_event_type(
    event_type: str,
    *,
    payment_provider=None,
):
    """Retrieve audit events matching an event type."""
    return get_payment_provider_audit_logs_by_event_type(
        event_type,
        payment_provider=payment_provider,
    )


def get_payment_provider_audit_logs_for_target(
    target_type: str,
    target_id: str,
):
    """Retrieve audit events associated with an application-level target."""
    return get_payment_provider_audit_logs_by_target(
        target_type,
        target_id,
    )


def get_payment_provider_audit_logs_for_correlation_id(
    correlation_id: str,
):
    """Retrieve events associated with an operation correlation ID."""
    return get_payment_provider_audit_logs_by_correlation_id(
        correlation_id,
    )


def get_payment_provider_audit_logs_for_request_id(request_id: str):
    """Retrieve events associated with an application request ID."""
    return get_payment_provider_audit_logs_by_request_id(request_id)


def list_payment_provider_security_audit_logs(*, payment_provider=None):
    """Retrieve security-focused provider audit events."""
    return get_payment_provider_security_audit_logs(
        payment_provider=payment_provider,
    )


def list_payment_provider_failed_audit_logs(*, payment_provider=None):
    """Retrieve failed, partially successful, and denied audit events."""
    return get_payment_provider_failed_audit_logs(
        payment_provider=payment_provider,
    )


def list_payment_provider_critical_audit_logs(*, payment_provider=None):
    """Retrieve critical-severity provider audit events."""
    return get_payment_provider_critical_audit_logs(
        payment_provider=payment_provider,
    )


def list_recent_payment_provider_audit_logs(
    *,
    payment_provider=None,
    limit: int = 100,
):
    """Retrieve the most recent provider audit events."""
    if not isinstance(limit, int):
        raise ValidationError(
            {"limit": "The limit must be an integer."}
        )

    return get_payment_provider_recent_audit_logs(
        payment_provider=payment_provider,
        limit=limit,
    )


def get_payment_provider_audit_log_statistics(*, payment_provider=None):
    """Return grouped audit event counts for a provider or all providers."""
    return get_payment_provider_audit_log_counts(
        payment_provider=payment_provider,
    )


def count_payment_provider_audit_logs(
    *,
    payment_provider=None,
    **filters,
) -> int:
    """Count audit events matching the supplied filters."""
    return get_payment_provider_audit_log_count(
        payment_provider=payment_provider,
        **filters,
    )


def list_payment_provider_audit_logs_for_export(
    *,
    payment_provider=None,
    occurred_after=None,
    occurred_before=None,
    category=None,
    severity=None,
    outcome=None,
):
    """
    Retrieve a lazy, ordered queryset suitable for audit exports.

    Export consumers remain responsible for applying access controls and
    ensuring that exported data is handled as sensitive operational data.
    """
    return get_payment_provider_audit_logs_for_export(
        payment_provider=payment_provider,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        category=category,
        severity=severity,
        outcome=outcome,
    )


def get_all_payment_provider_audit_logs():
    """Return the optimized base queryset for provider audit events."""
    return get_payment_provider_audit_log_queryset()