from future import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)

class WalletErrorLogSelector:
"""Provides optimized read queries for wallet error logs."""

@staticmethod
def _base_queryset() -> QuerySet[WalletErrorLog]:
    return WalletErrorLog.objects.select_related(
        "wallet",
        "actor",
        "resolved_by",
    )

@classmethod
def get_by_id(
    cls,
    error_log_id: UUID | str,
) -> WalletErrorLog | None:
    """Retrieve an error log by its primary key."""
    return cls._base_queryset().filter(pk=error_log_id).first()

@classmethod
def get_by_reference(
    cls,
    error_reference: str,
) -> WalletErrorLog | None:
    """Retrieve an error log by its unique reference."""
    return cls._base_queryset().filter(
        error_reference=error_reference
    ).first()

@classmethod
def filter_records(
    cls,
    *,
    wallet: Any = None,
    wallet_id: UUID | str | None = None,
    actor: Any = None,
    actor_id: Any = None,
    resolved_by: Any = None,
    resolved_by_id: Any = None,
    error_category: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    error_code: str | None = None,
    error_type: str | None = None,
    operation: str | None = None,
    component: str | None = None,
    service_name: str | None = None,
    endpoint: str | None = None,
    http_method: str | None = None,
    http_status_code: int | None = None,
    wallet_reference: str | None = None,
    wallet_identifier: str | None = None,
    transaction_reference: str | None = None,
    external_reference: str | None = None,
    provider_reference: str | None = None,
    source: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    idempotency_key: str | None = None,
    is_retryable: bool | None = None,
    retry_due: bool | None = None,
    resolution_type: str | None = None,
    ip_address: str | None = None,
    first_occurred_from: datetime | None = None,
    first_occurred_to: datetime | None = None,
    last_occurred_from: datetime | None = None,
    last_occurred_to: datetime | None = None,
    recorded_from: datetime | None = None,
    recorded_to: datetime | None = None,
    acknowledged_from: datetime | None = None,
    acknowledged_to: datetime | None = None,
    resolved_from: datetime | None = None,
    resolved_to: datetime | None = None,
    closed_from: datetime | None = None,
    closed_to: datetime | None = None,
    search: str | None = None,
    limit: int | None = None,
) -> QuerySet[WalletErrorLog]:
    """
    Filter error logs by their operational, lifecycle, and correlation
    attributes.

    Date range boundaries are inclusive. ``retry_due=True`` returns
    retryable errors whose next retry time is due.
    """
    queryset = cls._base_queryset()

    if wallet is not None:
        queryset = queryset.filter(wallet=wallet)
    elif wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if actor is not None:
        queryset = queryset.filter(actor=actor)
    elif actor_id is not None:
        queryset = queryset.filter(actor_id=actor_id)

    if resolved_by is not None:
        queryset = queryset.filter(resolved_by=resolved_by)
    elif resolved_by_id is not None:
        queryset = queryset.filter(resolved_by_id=resolved_by_id)

    exact_filters = {
        "error_category": error_category,
        "severity": severity,
        "status": status,
        "error_code": error_code,
        "error_type": error_type,
        "operation": operation,
        "component": component,
        "service_name": service_name,
        "endpoint": endpoint,
        "http_method": http_method,
        "http_status_code": http_status_code,
        "wallet_reference": wallet_reference,
        "wallet_identifier": wallet_identifier,
        "transaction_reference": transaction_reference,
        "external_reference": external_reference,
        "provider_reference": provider_reference,
        "source": source,
        "correlation_id": correlation_id,
        "request_id": request_id,
        "idempotency_key": idempotency_key,
        "is_retryable": is_retryable,
        "resolution_type": resolution_type,
        "ip_address": ip_address,
    }

    queryset = queryset.filter(
        **{
            field: value
            for field, value in exact_filters.items()
            if value is not None
        }
    )

    date_filters = {
        "first_occurred_at__gte": first_occurred_from,
        "first_occurred_at__lte": first_occurred_to,
        "last_occurred_at__gte": last_occurred_from,
        "last_occurred_at__lte": last_occurred_to,
        "recorded_at__gte": recorded_from,
        "recorded_at__lte": recorded_to,
        "acknowledged_at__gte": acknowledged_from,
        "acknowledged_at__lte": acknowledged_to,
        "resolved_at__gte": resolved_from,
        "resolved_at__lte": resolved_to,
        "closed_at__gte": closed_from,
        "closed_at__lte": closed_to,
    }

    queryset = queryset.filter(
        **{
            field: value
            for field, value in date_filters.items()
            if value is not None
        }
    )

    if retry_due is True:
        queryset = queryset.filter(
            is_retryable=True,
            next_retry_at__isnull=False,
            next_retry_at__lte=timezone.now(),
        )
    elif retry_due is False:
        queryset = queryset.exclude(
            is_retryable=True,
            next_retry_at__isnull=False,
            next_retry_at__lte=timezone.now(),
        )

    if search:
        from django.db.models import Q

        queryset = queryset.filter(
            Q(error_reference__icontains=search)
            | Q(error_code__icontains=search)
            | Q(error_type__icontains=search)
            | Q(message__icontains=search)
            | Q(description__icontains=search)
            | Q(operation__icontains=search)
            | Q(component__icontains=search)
            | Q(service_name__icontains=search)
            | Q(wallet_reference__icontains=search)
            | Q(wallet_identifier__icontains=search)
            | Q(transaction_reference__icontains=search)
            | Q(external_reference__icontains=search)
            | Q(provider_reference__icontains=search)
            | Q(source__icontains=search)
            | Q(correlation_id__icontains=search)
            | Q(request_id__icontains=search)
        )

    queryset = queryset.order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

    if limit is not None:
        if limit < 0:
            raise ValueError("limit cannot be negative.")
        queryset = queryset[:limit]

    return queryset

@classmethod
def get_for_wallet(
    cls,
    wallet: Any = None,
    *,
    wallet_id: UUID | str | None = None,
) -> QuerySet[WalletErrorLog]:
    """Return error logs associated with a wallet."""
    if wallet is None and wallet_id is None:
        raise ValueError("wallet or wallet_id must be provided.")

    filters = {"wallet": wallet} if wallet is not None else {
        "wallet_id": wallet_id
    }
    return cls._base_queryset().filter(**filters).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_for_actor(
    cls,
    actor: Any = None,
    *,
    actor_id: Any = None,
) -> QuerySet[WalletErrorLog]:
    """Return error logs recorded by an actor."""
    if actor is None and actor_id is None:
        raise ValueError("actor or actor_id must be provided.")

    filters = {"actor": actor} if actor is not None else {
        "actor_id": actor_id
    }
    return cls._base_queryset().filter(**filters).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_resolved_by(
    cls,
    user: Any = None,
    *,
    user_id: Any = None,
) -> QuerySet[WalletErrorLog]:
    """Return error logs resolved by a specific user."""
    if user is None and user_id is None:
        raise ValueError("user or user_id must be provided.")

    filters = {"resolved_by": user} if user is not None else {
        "resolved_by_id": user_id
    }
    return cls._base_queryset().filter(**filters).order_by(
        "-resolved_at",
        "-recorded_at",
    )

@classmethod
def get_by_status(
    cls,
    status: str,
) -> QuerySet[WalletErrorLog]:
    """Return error logs matching a lifecycle status."""
    return cls._base_queryset().filter(status=status).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_open_errors(cls) -> QuerySet[WalletErrorLog]:
    """Return errors that are still open."""
    return cls.get_by_status(WalletErrorLog.Status.OPEN)

@classmethod
def get_unresolved_errors(cls) -> QuerySet[WalletErrorLog]:
    """Return errors that have not been resolved or closed."""
    return cls._base_queryset().exclude(
        status__in=[
            WalletErrorLog.Status.RESOLVED,
            WalletErrorLog.Status.CLOSED,
            WalletErrorLog.Status.IGNORED,
        ]
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_critical_errors(cls) -> QuerySet[WalletErrorLog]:
    """Return critical-severity errors."""
    return cls._base_queryset().filter(
        severity=WalletErrorLog.Severity.CRITICAL
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_category(
    cls,
    error_category: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors belonging to a category."""
    return cls._base_queryset().filter(
        error_category=error_category
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_severity(
    cls,
    severity: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors matching a severity."""
    return cls._base_queryset().filter(
        severity=severity
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_error_code(
    cls,
    error_code: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors matching an exact error code."""
    return cls._base_queryset().filter(
        error_code=error_code
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_correlation_id(
    cls,
    correlation_id: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors sharing a correlation identifier."""
    return cls._base_queryset().filter(
        correlation_id=correlation_id
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_request_id(
    cls,
    request_id: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors sharing a request identifier."""
    return cls._base_queryset().filter(
        request_id=request_id
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_transaction_reference(
    cls,
    transaction_reference: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with a transaction reference."""
    return cls._base_queryset().filter(
        transaction_reference=transaction_reference
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_provider_reference(
    cls,
    provider_reference: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with a provider reference."""
    return cls._base_queryset().filter(
        provider_reference=provider_reference
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_retryable_errors(cls) -> QuerySet[WalletErrorLog]:
    """Return retryable errors that have not exhausted their retry limit."""
    from django.db.models import F, Q

    return cls._base_queryset().filter(
        is_retryable=True,
        next_retry_at__isnull=False,
    ).filter(
        Q(max_retries=0) | Q(retry_count__lt=F("max_retries"))
    ).order_by("next_retry_at", "-severity", "-recorded_at")

@classmethod
def get_due_retries(
    cls,
    *,
    as_of: datetime | None = None,
) -> QuerySet[WalletErrorLog]:
    """Return retryable errors scheduled at or before the given time."""
    from django.db.models import F, Q

    as_of = as_of or timezone.now()

    return cls._base_queryset().filter(
        is_retryable=True,
        next_retry_at__isnull=False,
        next_retry_at__lte=as_of,
    ).filter(
        Q(max_retries=0) | Q(retry_count__lt=F("max_retries"))
    ).exclude(
        status__in=[
            WalletErrorLog.Status.RESOLVED,
            WalletErrorLog.Status.CLOSED,
            WalletErrorLog.Status.IGNORED,
        ]
    ).order_by("next_retry_at", "-recorded_at")

@classmethod
def get_by_source(
    cls,
    source: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors originating from a particular source."""
    return cls._base_queryset().filter(source=source).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_by_operation(
    cls,
    operation: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with an operation."""
    return cls._base_queryset().filter(operation=operation).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_by_component(
    cls,
    component: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with a component."""
    return cls._base_queryset().filter(component=component).order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_by_external_reference(
    cls,
    external_reference: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with an external reference."""
    return cls._base_queryset().filter(
        external_reference=external_reference
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_by_idempotency_key(
    cls,
    idempotency_key: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors associated with an idempotency key."""
    return cls._base_queryset().filter(
        idempotency_key=idempotency_key
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_occurrence_window(
    cls,
    *,
    start: datetime,
    end: datetime,
) -> QuerySet[WalletErrorLog]:
    """Return errors whose last occurrence falls within a time window."""
    if start > end:
        raise ValueError("start must not be later than end.")

    return cls._base_queryset().filter(
        last_occurred_at__gte=start,
        last_occurred_at__lte=end,
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def get_recent_errors(
    cls,
    *,
    limit: int = 100,
) -> QuerySet[WalletErrorLog]:
    """Return the most recently occurring errors."""
    if limit < 0:
        raise ValueError("limit cannot be negative.")

    return cls._base_queryset().order_by(
        "-last_occurred_at",
        "-recorded_at",
    )[:limit]

@classmethod
def get_repeated_errors(
    cls,
    *,
    minimum_occurrences: int = 2,
) -> QuerySet[WalletErrorLog]:
    """Return errors whose occurrence count meets the given threshold."""
    if minimum_occurrences < 1:
        raise ValueError("minimum_occurrences must be at least 1.")

    return cls._base_queryset().filter(
        occurrence_count__gte=minimum_occurrences
    ).order_by("-occurrence_count", "-last_occurred_at")

@classmethod
def get_with_http_errors(
    cls,
    *,
    minimum_status_code: int | None = None,
    maximum_status_code: int | None = None,
) -> QuerySet[WalletErrorLog]:
    """Return logs with HTTP response status codes."""
    queryset = cls._base_queryset().filter(
        http_status_code__isnull=False
    )

    if minimum_status_code is not None:
        queryset = queryset.filter(
            http_status_code__gte=minimum_status_code
        )

    if maximum_status_code is not None:
        queryset = queryset.filter(
            http_status_code__lte=maximum_status_code
        )

    return queryset.order_by(
        "-last_occurred_at",
        "-recorded_at",
    )

@classmethod
def get_by_resolution_type(
    cls,
    resolution_type: str,
) -> QuerySet[WalletErrorLog]:
    """Return resolved errors matching a resolution type."""
    return cls._base_queryset().filter(
        resolution_type=resolution_type
    ).order_by("-resolved_at", "-recorded_at")

@classmethod
def get_unacknowledged_errors(cls) -> QuerySet[WalletErrorLog]:
    """Return open errors that have not been acknowledged."""
    return cls._base_queryset().filter(
        status=WalletErrorLog.Status.OPEN,
        acknowledged_at__isnull=True,
    ).order_by("-severity", "-last_occurred_at")

@classmethod
def get_by_ip_address(
    cls,
    ip_address: str,
) -> QuerySet[WalletErrorLog]:
    """Return errors recorded from a specific IP address."""
    return cls._base_queryset().filter(
        ip_address=ip_address
    ).order_by("-last_occurred_at", "-recorded_at")

@classmethod
def count_by_status(cls) -> dict[str, int]:
    """Return error counts grouped by lifecycle status."""
    from django.db.models import Count

    return {
        row["status"]: row["total"]
        for row in WalletErrorLog.objects.values("status").annotate(
            total=Count("id")
        )
    }

@classmethod
def count_by_severity(cls) -> dict[str, int]:
    """Return error counts grouped by severity."""
    from django.db.models import Count

    return {
        row["severity"]: row["total"]
        for row in WalletErrorLog.objects.values("severity").annotate(
            total=Count("id")
        )
    }

@classmethod
def count_by_category(cls) -> dict[str, int]:
    """Return error counts grouped by error category."""
    from django.db.models import Count

    return {
        row["error_category"]: row["total"]
        for row in WalletErrorLog.objects.values(
            "error_category"
        ).annotate(total=Count("id"))
    }

@classmethod
def get_error_statistics(
    cls,
    *,
    recorded_from: datetime | None = None,
    recorded_to: datetime | None = None,
) -> dict[str, int]:
    """Return aggregate counts for common error lifecycle groups."""
    from django.db.models import Count, Q

    queryset = WalletErrorLog.objects.all()

    if recorded_from is not None:
        queryset = queryset.filter(recorded_at__gte=recorded_from)

    if recorded_to is not None:
        queryset = queryset.filter(recorded_at__lte=recorded_to)

    return queryset.aggregate(
        total=Count("id"),
        open=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.OPEN),
        ),
        acknowledged=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.ACKNOWLEDGED),
        ),
        investigating=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.INVESTIGATING),
        ),
        resolved=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.RESOLVED),
        ),
        ignored=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.IGNORED),
        ),
        closed=Count(
            "id",
            filter=Q(status=WalletErrorLog.Status.CLOSED),
        ),
        critical=Count(
            "id",
            filter=Q(severity=WalletErrorLog.Severity.CRITICAL),
        ),
        retryable=Count(
            "id",
            filter=Q(is_retryable=True),
        ),
    )