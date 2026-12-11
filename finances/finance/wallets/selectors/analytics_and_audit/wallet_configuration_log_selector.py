from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Count, QuerySet, Q

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)

class WalletConfigurationLogSelector:
"""
Read-only query operations for wallet configuration audit logs.

Code
Query methods return lazy QuerySets unless explicitly documented
otherwise. Related wallet and actor records are selected eagerly
to avoid unnecessary database queries when inspecting audit records.
"""

@staticmethod
def base_queryset() -> QuerySet[WalletConfigurationLog]:
    return WalletConfigurationLog.objects.select_related(
        "wallet",
        "actor",
    )

@classmethod
def all(cls) -> QuerySet[WalletConfigurationLog]:
    """Return all configuration logs using the model's default ordering."""
    return cls.base_queryset().all()

@classmethod
def get_by_id(
    cls,
    log_id: UUID | str,
) -> WalletConfigurationLog | None:
    """Return a configuration log by primary key, or None if absent."""
    return cls.base_queryset().filter(pk=log_id).first()

@classmethod
def filter(
    cls,
    **filters: Any,
) -> QuerySet[WalletConfigurationLog]:
    """Apply Django ORM filters to the optimized base queryset."""
    return cls.base_queryset().filter(**filters)

@classmethod
def exclude(
    cls,
    **filters: Any,
) -> QuerySet[WalletConfigurationLog]:
    """Exclude records matching the supplied ORM filters."""
    return cls.base_queryset().exclude(**filters)

@classmethod
def search(
    cls,
    query: str,
) -> QuerySet[WalletConfigurationLog]:
    """
    Search configuration logs by key, name, description, reason,
    source, correlation ID, or request ID.
    """
    query = query.strip()

    if not query:
        return cls.base_queryset().none()

    return cls.base_queryset().filter(
        Q(configuration_key__icontains=query)
        | Q(configuration_name__icontains=query)
        | Q(description__icontains=query)
        | Q(reason__icontains=query)
        | Q(source__icontains=query)
        | Q(correlation_id__icontains=query)
        | Q(request_id__icontains=query)
    )

@classmethod
def filter_by_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(wallet_id=wallet_id)

@classmethod
def filter_global(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    """Return logs that are not associated with a specific wallet."""
    return cls.base_queryset().filter(wallet__isnull=True)

@classmethod
def filter_by_actor(
    cls,
    actor_id: Any,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(actor_id=actor_id)

@classmethod
def filter_without_actor(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(actor__isnull=True)

@classmethod
def filter_by_configuration_category(
    cls,
    category: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=category,
    )

@classmethod
def filter_by_configuration_categories(
    cls,
    categories: list[str] | tuple[str, ...],
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category__in=categories,
    )

@classmethod
def filter_by_configuration_key(
    cls,
    configuration_key: str,
    *,
    exact: bool = True,
) -> QuerySet[WalletConfigurationLog]:
    lookup = (
        "configuration_key"
        if exact
        else "configuration_key__icontains"
    )
    return cls.base_queryset().filter(
        **{lookup: configuration_key},
    )

@classmethod
def filter_by_configuration_name(
    cls,
    configuration_name: str,
    *,
    exact: bool = False,
) -> QuerySet[WalletConfigurationLog]:
    lookup = (
        "configuration_name"
        if exact
        else "configuration_name__icontains"
    )
    return cls.base_queryset().filter(
        **{lookup: configuration_name},
    )

@classmethod
def filter_by_operation(
    cls,
    operation: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(operation=operation)

@classmethod
def filter_by_operations(
    cls,
    operations: list[str] | tuple[str, ...],
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(operation__in=operations)

@classmethod
def filter_by_change_scope(
    cls,
    change_scope: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(change_scope=change_scope)

@classmethod
def filter_by_outcome(
    cls,
    outcome: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(outcome=outcome)

@classmethod
def filter_by_outcomes(
    cls,
    outcomes: list[str] | tuple[str, ...],
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(outcome__in=outcomes)

@classmethod
def filter_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(severity=severity)

@classmethod
def filter_by_severities(
    cls,
    severities: list[str] | tuple[str, ...],
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(severity__in=severities)

@classmethod
def filter_by_source(
    cls,
    source: str,
    *,
    exact: bool = True,
) -> QuerySet[WalletConfigurationLog]:
    lookup = "source" if exact else "source__icontains"
    return cls.base_queryset().filter(**{lookup: source})

@classmethod
def filter_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        correlation_id=correlation_id,
    )

@classmethod
def filter_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(request_id=request_id)

@classmethod
def filter_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(ip_address=ip_address)

@classmethod
def filter_by_user_agent(
    cls,
    user_agent: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        user_agent__icontains=user_agent,
    )

@classmethod
def filter_occurred_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletConfigurationLog]:
    """Filter by the time the configuration operation occurred."""
    return cls.base_queryset().filter(
        occurred_at__gte=start,
        occurred_at__lte=end,
    )

@classmethod
def filter_recorded_between(
    cls,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletConfigurationLog]:
    """Filter by the time the log was persisted."""
    return cls.base_queryset().filter(
        recorded_at__gte=start,
        recorded_at__lte=end,
    )

@classmethod
def filter_occurred_after(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        occurred_at__gte=timestamp,
    )

@classmethod
def filter_occurred_before(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        occurred_at__lte=timestamp,
    )

@classmethod
def filter_recorded_after(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        recorded_at__gte=timestamp,
    )

@classmethod
def filter_recorded_before(
    cls,
    timestamp: datetime,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        recorded_at__lte=timestamp,
    )

@classmethod
def filter_by_metadata_key(
    cls,
    key: str,
) -> QuerySet[WalletConfigurationLog]:
    """Return logs whose metadata contains the specified top-level key."""
    return cls.base_queryset().filter(
        metadata__has_key=key,
    )

@classmethod
def filter_by_metadata_value(
    cls,
    key: str,
    value: Any,
) -> QuerySet[WalletConfigurationLog]:
    """Filter logs by a top-level metadata key and its value."""
    return cls.base_queryset().filter(
        **{f"metadata__{key}": value},
    )

@classmethod
def filter_by_metadata(
    cls,
    metadata: dict[str, Any],
) -> QuerySet[WalletConfigurationLog]:
    """Return logs containing all supplied metadata key/value pairs."""
    return cls.base_queryset().filter(
        metadata__contains=metadata,
    )

@classmethod
def filter_by_before_value(
    cls,
    value: Any,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(before_value=value)

@classmethod
def filter_by_after_value(
    cls,
    value: Any,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(after_value=value)

@classmethod
def filter_by_changed_field(
    cls,
    field_name: str,
) -> QuerySet[WalletConfigurationLog]:
    """Return logs whose changed_fields array contains the field name."""
    return cls.base_queryset().filter(
        changed_fields__contains=[field_name],
    )

@classmethod
def filter_successful(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_outcome(
        WalletConfigurationLog.Outcome.SUCCESS,
    )

@classmethod
def filter_failed(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_outcome(
        WalletConfigurationLog.Outcome.FAILURE,
    )

@classmethod
def filter_denied(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_outcome(
        WalletConfigurationLog.Outcome.DENIED,
    )

@classmethod
def filter_pending(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_outcome(
        WalletConfigurationLog.Outcome.PENDING,
    )

@classmethod
def filter_critical(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_severity(
        WalletConfigurationLog.Severity.CRITICAL,
    )

@classmethod
def filter_errors(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_severity(
        WalletConfigurationLog.Severity.ERROR,
    )

@classmethod
def filter_warnings(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.filter_by_severity(
        WalletConfigurationLog.Severity.WARNING,
    )

@classmethod
def filter_requiring_attention(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        Q(severity__in=[
            WalletConfigurationLog.Severity.ERROR,
            WalletConfigurationLog.Severity.CRITICAL,
        ])
        | Q(outcome__in=[
            WalletConfigurationLog.Outcome.FAILURE,
            WalletConfigurationLog.Outcome.DENIED,
        ])
    ).distinct()

@classmethod
def filter_security_changes(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=(
            WalletConfigurationLog.ConfigurationCategory.SECURITY
        ),
    )

@classmethod
def filter_access_changes(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=(
            WalletConfigurationLog.ConfigurationCategory.ACCESS
        ),
    )

@classmethod
def filter_limit_changes(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=(
            WalletConfigurationLog.ConfigurationCategory.LIMIT
        ),
    )

@classmethod
def filter_currency_changes(
    cls,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=(
            WalletConfigurationLog.ConfigurationCategory.CURRENCY
        ),
    )

@classmethod
def filter_by_scope_and_wallet(
    cls,
    *,
    change_scope: str,
    wallet_id: UUID | str | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.base_queryset().filter(
        change_scope=change_scope,
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    return queryset

@classmethod
def filter_by_target_configuration(
    cls,
    *,
    category: str,
    configuration_key: str,
) -> QuerySet[WalletConfigurationLog]:
    return cls.base_queryset().filter(
        configuration_category=category,
        configuration_key=configuration_key,
    )

@classmethod
def latest(
    cls,
    *,
    limit: int | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.base_queryset().order_by(
        "-occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset

@classmethod
def latest_for_wallet(
    cls,
    wallet_id: UUID | str,
    *,
    limit: int | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.filter_by_wallet(wallet_id).order_by(
        "-occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset

@classmethod
def latest_for_actor(
    cls,
    actor_id: Any,
    *,
    limit: int | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.filter_by_actor(actor_id).order_by(
        "-occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset

@classmethod
def latest_for_configuration(
    cls,
    configuration_key: str,
    *,
    limit: int | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.filter_by_configuration_key(
        configuration_key,
    ).order_by(
        "-occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset

@classmethod
def latest_by_category(
    cls,
    category: str,
    *,
    limit: int | None = None,
) -> QuerySet[WalletConfigurationLog]:
    queryset = cls.filter_by_configuration_category(
        category,
    ).order_by(
        "-occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset

@classmethod
def count(
    cls,
    **filters: Any,
) -> int:
    return cls.base_queryset().filter(**filters).count()

@classmethod
def count_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> int:
    return cls.filter_by_wallet(wallet_id).count()

@classmethod
def count_for_actor(
    cls,
    actor_id: Any,
) -> int:
    return cls.filter_by_actor(actor_id).count()

@classmethod
def count_by_category(
    cls,
) -> QuerySet:
    return (
        WalletConfigurationLog.objects.values(
            "configuration_category",
        )
        .annotate(total=Count("id"))
        .order_by("configuration_category")
    )

@classmethod
def count_by_operation(
    cls,
) -> QuerySet:
    return (
        WalletConfigurationLog.objects.values("operation")
        .annotate(total=Count("id"))
        .order_by("operation")
    )

@classmethod
def count_by_outcome(
    cls,
) -> QuerySet:
    return (
        WalletConfigurationLog.objects.values("outcome")
        .annotate(total=Count("id"))
        .order_by("outcome")
    )

@classmethod
def count_by_severity(
    cls,
) -> QuerySet:
    return (
        WalletConfigurationLog.objects.values("severity")
        .annotate(total=Count("id"))
        .order_by("severity")
    )

@classmethod
def exists_for_correlation_id(
    cls,
    correlation_id: str,
) -> bool:
    return cls.base_queryset().filter(
        correlation_id=correlation_id,
    ).exists()

@classmethod
def exists_for_request_id(
    cls,
    request_id: str,
) -> bool:
    return cls.base_queryset().filter(
        request_id=request_id,
    ).exists()

@classmethod
def exists_for_configuration(
    cls,
    *,
    configuration_category: str,
    configuration_key: str,
) -> bool:
    return cls.base_queryset().filter(
        configuration_category=configuration_category,
        configuration_key=configuration_key,
    ).exists()