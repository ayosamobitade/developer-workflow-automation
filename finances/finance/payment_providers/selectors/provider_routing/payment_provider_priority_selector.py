from datetime import datetime
from typing import Iterable
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)


def get_payment_provider_priority_queryset() -> QuerySet[PaymentProviderPriority]:
    """
    Return the base queryset with related routing objects loaded efficiently.
    """
    return PaymentProviderPriority.objects.select_related(
        "routing_configuration",
        "routing_configuration__provider",
        "routing_rule",
    )


def filter_payment_provider_priorities(
    queryset: QuerySet[PaymentProviderPriority] | None = None,
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    environment: str | None = None,
    routing_strategy: str | None = None,
    is_enabled: bool | None = None,
    priority: int | None = None,
    min_priority: int | None = None,
    max_priority: int | None = None,
    effective_at: datetime | None = None,
    search: str | None = None,
    metadata_filters: dict | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Apply optional filters to a payment provider priority queryset.
    """
    queryset = queryset if queryset is not None else get_payment_provider_priority_queryset()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if routing_rule_id is not None:
        queryset = queryset.filter(routing_rule_id=routing_rule_id)

    if provider_id is not None:
        queryset = queryset.filter(
            routing_configuration__provider_id=provider_id
        )

    if environment is not None:
        queryset = queryset.filter(
            routing_configuration__environment=environment
        )

    if routing_strategy is not None:
        queryset = queryset.filter(
            routing_configuration__routing_strategy=routing_strategy
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=effective_at),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=effective_at),
        )

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(reason__icontains=search)
                | Q(routing_rule__name__icontains=search)
                | Q(routing_configuration__provider__name__icontains=search)
            )

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(**{f"metadata__{key}": value})

    return queryset


def get_payment_provider_priorities(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    environment: str | None = None,
    routing_strategy: str | None = None,
    is_enabled: bool | None = None,
    priority: int | None = None,
    min_priority: int | None = None,
    max_priority: int | None = None,
    effective_at: datetime | None = None,
    search: str | None = None,
    metadata_filters: dict | None = None,
    ordering: Iterable[str] | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve payment provider priorities using optional filters.
    """
    queryset = filter_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        priority=priority,
        min_priority=min_priority,
        max_priority=max_priority,
        effective_at=effective_at,
        search=search,
        metadata_filters=metadata_filters,
    )

    if ordering:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_provider_priority_by_id(
    priority_id: UUID | str,
) -> PaymentProviderPriority | None:
    """
    Retrieve a payment provider priority by its primary key.
    """
    return get_payment_provider_priority_queryset().filter(
        pk=priority_id
    ).first()


def get_payment_provider_priority_by_configuration_and_rule(
    routing_configuration_id: UUID | str,
    routing_rule_id: UUID | str,
) -> PaymentProviderPriority | None:
    """
    Retrieve the priority override for a specific configuration and rule.
    """
    return get_payment_provider_priority_queryset().filter(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
    ).first()


def get_payment_provider_priorities_for_configuration(
    routing_configuration_id: UUID | str,
    *,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve all priority overrides belonging to a routing configuration.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        routing_configuration_id=routing_configuration_id
    )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by("priority", "created_at")


def get_payment_provider_priorities_for_rule(
    routing_rule_id: UUID | str,
    *,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve all priority overrides associated with a routing rule.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        routing_rule_id=routing_rule_id
    )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by("priority", "created_at")


def get_payment_provider_priorities_for_provider(
    provider_id: UUID | str,
    *,
    environment: str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve priority overrides for all routing configurations of a provider.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        routing_configuration__provider_id=provider_id
    )

    if environment is not None:
        queryset = queryset.filter(
            routing_configuration__environment=environment
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by(
        "routing_configuration__environment",
        "priority",
        "created_at",
    )


def get_enabled_payment_provider_priorities(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve enabled priority overrides.
    """
    return get_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=True,
    )


def get_disabled_payment_provider_priorities(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve disabled priority overrides.
    """
    return get_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=False,
    )


def get_effective_payment_provider_priorities(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    environment: str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve enabled priority overrides effective at the specified time.
    """
    effective_at = at or timezone.now()

    queryset = get_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        environment=environment,
        is_enabled=True,
        effective_at=effective_at,
    )

    return queryset.order_by("priority", "created_at")


def get_upcoming_payment_provider_priorities(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve enabled priority overrides whose effective start is in the future.
    """
    at = at or timezone.now()

    queryset = get_payment_provider_priority_queryset().filter(
        is_enabled=True,
        effective_from__gt=at,
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if provider_id is not None:
        queryset = queryset.filter(
            routing_configuration__provider_id=provider_id
        )

    return queryset.order_by("effective_from", "priority")


def get_expired_payment_provider_priorities(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve enabled priority overrides whose effective end has passed.
    """
    at = at or timezone.now()

    queryset = get_payment_provider_priority_queryset().filter(
        is_enabled=True,
        effective_until__lte=at,
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if provider_id is not None:
        queryset = queryset.filter(
            routing_configuration__provider_id=provider_id
        )

    return queryset.order_by("-effective_until", "priority")


def get_payment_provider_priorities_by_priority_range(
    min_priority: int,
    max_priority: int,
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve priority overrides within an inclusive priority range.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        priority__gte=min_priority,
        priority__lte=max_priority,
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by("priority", "created_at")


def get_highest_priority_payment_provider_override(
    routing_configuration_id: UUID | str,
    *,
    routing_rule_id: UUID | str | None = None,
) -> PaymentProviderPriority | None:
    """
    Retrieve the highest-precedence enabled priority override.

    Lower numeric priority values represent higher precedence.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        routing_configuration_id=routing_configuration_id,
        is_enabled=True,
    )

    if routing_rule_id is not None:
        queryset = queryset.filter(routing_rule_id=routing_rule_id)

    return queryset.order_by("priority", "created_at").first()


def get_lowest_priority_payment_provider_override(
    routing_configuration_id: UUID | str,
    *,
    routing_rule_id: UUID | str | None = None,
) -> PaymentProviderPriority | None:
    """
    Retrieve the lowest-precedence enabled priority override.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        routing_configuration_id=routing_configuration_id,
        is_enabled=True,
    )

    if routing_rule_id is not None:
        queryset = queryset.filter(routing_rule_id=routing_rule_id)

    return queryset.order_by("-priority", "-created_at").first()


def get_payment_provider_priority_count(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    is_enabled: bool | None = None,
    effective_at: datetime | None = None,
) -> int:
    """
    Count payment provider priority overrides matching the supplied filters.
    """
    return filter_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        effective_at=effective_at,
    ).count()


def payment_provider_priority_exists(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> bool:
    """
    Check whether a payment provider priority override exists.
    """
    return filter_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
    ).exists()


def get_payment_provider_priority_metadata_value(
    key: str,
    value,
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve priority overrides matching a JSON metadata key and value.
    """
    queryset = get_payment_provider_priority_queryset().filter(
        **{f"metadata__{key}": value}
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by("priority", "created_at")


def get_payment_provider_priorities_requiring_attention(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderPriority]:
    """
    Retrieve enabled overrides that are not currently effective.

    This includes overrides scheduled to start in the future and overrides
    whose effective end time has passed.
    """
    at = at or timezone.now()

    queryset = get_payment_provider_priority_queryset().filter(
        is_enabled=True,
    ).filter(
        Q(effective_from__gt=at)
        | Q(effective_until__lte=at)
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    return queryset.order_by("routing_configuration_id", "priority")


def get_payment_provider_priority_ids(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """
    Return primary keys for priority overrides matching the supplied filters.
    """
    queryset = PaymentProviderPriority.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if routing_rule_id is not None:
        queryset = queryset.filter(routing_rule_id=routing_rule_id)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.values_list("id", flat=True)


def get_payment_provider_priority_values(
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """
    Return priority override values without loading model instances.
    """
    queryset = PaymentProviderPriority.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.values(
        "id",
        "routing_configuration_id",
        "routing_rule_id",
        "priority",
        "is_enabled",
        "effective_from",
        "effective_until",
        "created_at",
    )


def get_payment_provider_priority_statistics(
    *,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> dict[str, int]:
    """
    Return aggregate counts for enabled, disabled, effective, and expired
    priority overrides.
    """
    now = timezone.now()

    queryset = get_payment_provider_priority_queryset()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if provider_id is not None:
        queryset = queryset.filter(
            routing_configuration__provider_id=provider_id
        )

    effective_queryset = queryset.filter(
        is_enabled=True,
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=now),
        Q(effective_until__isnull=True)
        | Q(effective_until__gt=now),
    )

    return {
        "total": queryset.count(),
        "enabled": queryset.filter(is_enabled=True).count(),
        "disabled": queryset.filter(is_enabled=False).count(),
        "effective": effective_queryset.count(),
        "upcoming": queryset.filter(
            is_enabled=True,
            effective_from__gt=now,
        ).count(),
        "expired": queryset.filter(
            is_enabled=True,
            effective_until__lte=now,
        ).count(),
    }