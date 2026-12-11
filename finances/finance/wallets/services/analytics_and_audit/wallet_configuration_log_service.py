from future import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)
from core.finance.wallets.selectors.analytics_and_audit.wallet_configuration_log_selector import (
WalletConfigurationLogSelector,
)

class WalletConfigurationLogService:
"""
Write and coordinate wallet configuration audit records.

Code
Configuration logs are historical audit records. This service creates
and retrieves records but deliberately does not expose update or delete
operations that could alter the audit trail.

Sensitive credentials, secrets, and authentication tokens must never
be included in before_value, after_value, or metadata.
"""

@staticmethod
def _validate_choice(
    *,
    value: str,
    choices: Any,
    field_name: str,
) -> None:
    valid_values = {choice for choice, _label in choices}

    if value not in valid_values:
        raise ValidationError(
            {
                field_name: (
                    f"Invalid {field_name.replace('_', ' ')}: {value!r}."
                )
            }
        )

@staticmethod
def _normalize_changed_fields(
    changed_fields: list[str] | tuple[str, ...] | None,
    *,
    before_value: Any,
    after_value: Any,
) -> list[str]:
    """
    Normalize explicitly supplied changed fields.

    When both configuration snapshots are dictionaries and no field list
    is supplied, derive the changed top-level keys.
    """
    if changed_fields is not None:
        if not isinstance(changed_fields, (list, tuple)):
            raise ValidationError(
                {
                    "changed_fields": (
                        "Changed fields must be a list or tuple of strings."
                    )
                }
            )

        normalized = list(dict.fromkeys(changed_fields))

        if any(
            not isinstance(field_name, str) or not field_name.strip()
            for field_name in normalized
        ):
            raise ValidationError(
                {
                    "changed_fields": (
                        "Each changed field must be a non-empty string."
                    )
                }
            )

        return normalized

    if isinstance(before_value, dict) and isinstance(after_value, dict):
        keys = before_value.keys() | after_value.keys()

        return sorted(
            key
            for key in keys
            if before_value.get(key) != after_value.get(key)
            or (key in before_value) != (key in after_value)
        )

    return []

@classmethod
def _validate_payload(
    cls,
    *,
    configuration_category: str,
    operation: str,
    change_scope: str,
    outcome: str,
    severity: str,
) -> None:
    cls._validate_choice(
        value=configuration_category,
        choices=WalletConfigurationLog.ConfigurationCategory.choices,
        field_name="configuration_category",
    )
    cls._validate_choice(
        value=operation,
        choices=WalletConfigurationLog.Operation.choices,
        field_name="operation",
    )
    cls._validate_choice(
        value=change_scope,
        choices=WalletConfigurationLog.ChangeScope.choices,
        field_name="change_scope",
    )
    cls._validate_choice(
        value=outcome,
        choices=WalletConfigurationLog.Outcome.choices,
        field_name="outcome",
    )
    cls._validate_choice(
        value=severity,
        choices=WalletConfigurationLog.Severity.choices,
        field_name="severity",
    )

@classmethod
@transaction.atomic
def create_log(
    cls,
    *,
    configuration_category: str,
    configuration_key: str,
    operation: str,
    wallet: Any = None,
    wallet_id: UUID | str | None = None,
    actor: Any = None,
    actor_id: Any = None,
    configuration_name: str = "",
    change_scope: str = WalletConfigurationLog.ChangeScope.WALLET,
    outcome: str = WalletConfigurationLog.Outcome.SUCCESS,
    severity: str = WalletConfigurationLog.Severity.INFO,
    description: str = "",
    before_value: Any = None,
    after_value: Any = None,
    changed_fields: list[str] | tuple[str, ...] | None = None,
    reason: str = "",
    source: str = "",
    correlation_id: str = "",
    request_id: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
    metadata: dict[str, Any] | list[Any] | None = None,
    occurred_at: Any = None,
) -> WalletConfigurationLog:
    """
    Create and persist a validated configuration audit record.

    Pass either a related object or its foreign-key ID for wallet and
    actor. The model's normal foreign-key validation applies.

    The caller is responsible for excluding sensitive values from all
    JSON snapshots and metadata before invoking this method.
    """
    if wallet is not None and wallet_id is not None:
        raise ValidationError(
            {"wallet": "Provide wallet or wallet_id, not both."}
        )

    if actor is not None and actor_id is not None:
        raise ValidationError(
            {"actor": "Provide actor or actor_id, not both."}
        )

    if not isinstance(configuration_key, str):
        raise ValidationError(
            {"configuration_key": "Configuration key must be a string."}
        )

    cls._validate_payload(
        configuration_category=configuration_category,
        operation=operation,
        change_scope=change_scope,
        outcome=outcome,
        severity=severity,
    )

    normalized_changed_fields = cls._normalize_changed_fields(
        changed_fields,
        before_value=before_value,
        after_value=after_value,
    )

    log = WalletConfigurationLog(
        wallet=wallet,
        wallet_id=wallet_id,
        actor=actor,
        actor_id=actor_id,
        configuration_category=configuration_category,
        configuration_key=configuration_key,
        configuration_name=configuration_name,
        operation=operation,
        change_scope=change_scope,
        outcome=outcome,
        severity=severity,
        description=description,
        before_value=before_value,
        after_value=after_value,
        changed_fields=normalized_changed_fields,
        reason=reason,
        source=source,
        correlation_id=correlation_id,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={} if metadata is None else metadata,
        occurred_at=occurred_at or timezone.now(),
    )

    log.full_clean()
    log.save(force_insert=True)

    return log

@classmethod
def record_change(
    cls,
    *,
    configuration_category: str,
    configuration_key: str,
    operation: str,
    before_value: Any = None,
    after_value: Any = None,
    changed_fields: list[str] | tuple[str, ...] | None = None,
    **context: Any,
) -> WalletConfigurationLog:
    """
    Record a configuration change with optional before-and-after values.

    If changed_fields is omitted and both snapshots are dictionaries,
    the service derives the changed top-level keys.
    """
    return cls.create_log(
        configuration_category=configuration_category,
        configuration_key=configuration_key,
        operation=operation,
        before_value=before_value,
        after_value=after_value,
        changed_fields=changed_fields,
        **context,
    )

@classmethod
def record_success(
    cls,
    **data: Any,
) -> WalletConfigurationLog:
    """Record a successful configuration operation."""
    data["outcome"] = WalletConfigurationLog.Outcome.SUCCESS
    return cls.create_log(**data)

@classmethod
def record_failure(
    cls,
    **data: Any,
) -> WalletConfigurationLog:
    """Record a failed configuration operation."""
    data["outcome"] = WalletConfigurationLog.Outcome.FAILURE

    if "severity" not in data:
        data["severity"] = WalletConfigurationLog.Severity.ERROR

    return cls.create_log(**data)

@classmethod
def record_denied(
    cls,
    **data: Any,
) -> WalletConfigurationLog:
    """Record a denied configuration operation."""
    data["outcome"] = WalletConfigurationLog.Outcome.DENIED

    if "severity" not in data:
        data["severity"] = WalletConfigurationLog.Severity.WARNING

    return cls.create_log(**data)

@classmethod
def record_pending(
    cls,
    **data: Any,
) -> WalletConfigurationLog:
    """Record a configuration operation that has not completed."""
    data["outcome"] = WalletConfigurationLog.Outcome.PENDING
    return cls.create_log(**data)

@classmethod
def record_wallet_change(
    cls,
    *,
    wallet: Any = None,
    wallet_id: UUID | str | None = None,
    configuration_category: str,
    configuration_key: str,
    operation: str,
    **data: Any,
) -> WalletConfigurationLog:
    """Record a configuration operation associated with a wallet."""
    if wallet is None and wallet_id is None:
        raise ValidationError(
            {"wallet": "A wallet or wallet_id is required."}
        )

    if "change_scope" in data:
        raise ValidationError(
            {
                "change_scope": (
                    "record_wallet_change sets change_scope to WALLET."
                )
            }
        )

    return cls.create_log(
        wallet=wallet,
        wallet_id=wallet_id,
        configuration_category=configuration_category,
        configuration_key=configuration_key,
        operation=operation,
        change_scope=WalletConfigurationLog.ChangeScope.WALLET,
        **data,
    )

@classmethod
def record_global_change(
    cls,
    *,
    configuration_category: str,
    configuration_key: str,
    operation: str,
    change_scope: str = WalletConfigurationLog.ChangeScope.PLATFORM,
    **data: Any,
) -> WalletConfigurationLog:
    """
    Record a configuration operation that is not tied to one wallet.

    The supplied scope can identify platform, organization, user, or
    system-level configuration changes.
    """
    if "wallet" in data or "wallet_id" in data:
        raise ValidationError(
            {
                "wallet": (
                    "Global configuration changes cannot specify a wallet."
                )
            }
        )

    if change_scope == WalletConfigurationLog.ChangeScope.WALLET:
        raise ValidationError(
            {
                "change_scope": (
                    "Global configuration changes cannot use WALLET scope."
                )
            }
        )

    return cls.create_log(
        configuration_category=configuration_category,
        configuration_key=configuration_key,
        operation=operation,
        change_scope=change_scope,
        **data,
    )

@classmethod
def get_log(
    cls,
    log_id: UUID | str,
) -> WalletConfigurationLog | None:
    """Retrieve one configuration log by its primary key."""
    return WalletConfigurationLogSelector.get_by_id(log_id)

@classmethod
def get_logs(
    cls,
    **filters: Any,
):
    """Return configuration logs matching the supplied ORM filters."""
    return WalletConfigurationLogSelector.filter(**filters)

@classmethod
def search_logs(
    cls,
    query: str,
):
    """Search configuration logs using the selector's searchable fields."""
    return WalletConfigurationLogSelector.search(query)

@classmethod
def get_latest_logs(
    cls,
    *,
    limit: int | None = None,
):
    """Return the latest configuration audit records."""
    return WalletConfigurationLogSelector.latest(limit=limit)

@classmethod
def get_wallet_logs(
    cls,
    wallet_id: UUID | str,
    *,
    limit: int | None = None,
):
    """Return configuration audit records for a wallet."""
    return WalletConfigurationLogSelector.latest_for_wallet(
        wallet_id,
        limit=limit,
    )

@classmethod
def get_actor_logs(
    cls,
    actor_id: Any,
    *,
    limit: int | None = None,
):
    """Return configuration audit records initiated by an actor."""
    return WalletConfigurationLogSelector.latest_for_actor(
        actor_id,
        limit=limit,
    )

@classmethod
def get_configuration_history(
    cls,
    *,
    configuration_category: str,
    configuration_key: str,
    limit: int | None = None,
):
    """Return the audit history for a specific configuration setting."""
    queryset = WalletConfigurationLogSelector.filter_by_target_configuration(
        category=configuration_category,
        configuration_key=configuration_key,
    ).order_by("-occurred_at", "-recorded_at")

    if limit is not None:
        queryset = queryset[: max(0, limit)]

    return queryset

@classmethod
def get_logs_requiring_attention(
    cls,
):
    """Return failed, denied, error, and critical configuration records."""
    return WalletConfigurationLogSelector.filter_requiring_attention()

@classmethod
def count_logs(
    cls,
    **filters: Any,
) -> int:
    """Count configuration logs matching the supplied ORM filters."""
    return WalletConfigurationLogSelector.count(**filters)

@classmethod
def count_wallet_logs(
    cls,
    wallet_id: UUID | str,
) -> int:
    """Count configuration audit records associated with a wallet."""
    return WalletConfigurationLogSelector.count_for_wallet(wallet_id)

@classmethod
def count_actor_logs(
    cls,
    actor_id: Any,
) -> int:
    """Count configuration audit records associated with an actor."""
    return WalletConfigurationLogSelector.count_for_actor(actor_id)

@classmethod
def has_correlation_id(
    cls,
    correlation_id: str,
) -> bool:
    """Check whether a correlation ID has an associated audit record."""
    return WalletConfigurationLogSelector.exists_for_correlation_id(
        correlation_id
    )

@classmethod
def has_request_id(
    cls,
    request_id: str,
) -> bool:
    """Check whether a request ID has an associated audit record."""
    return WalletConfigurationLogSelector.exists_for_request_id(request_id)