from collections.abc import Iterable
from typing import Any

from django.db.models import Count, Max, Min, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)


def get_payment_provider_failover_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider failover routes.

    Related routing configurations and providers are selected eagerly to
    avoid additional database queries when accessing route details.
    """
    return PaymentProviderFailover.objects.select_related(
        "routing_configuration",
        "routing_configuration__provider",
        "fallback_configuration",
        "fallback_configuration__provider",
    )


def filter_payment_provider_failovers(
    queryset: QuerySet | None = None,
    *,
    routing_configuration_id: Any = None,
    fallback_configuration_id: Any = None,
    provider_id: Any = None,
    fallback_provider_id: Any = None,
    environment: str | None = None,
    failure_type: str | None = None,
    is_enabled: bool | None = None,
    min_priority: int | None = None,
    max_priority: int | None = None,
    created_after: Any = None,
    created_before: Any = None,
    search: str | None = None,
) -> QuerySet:
    """
    Apply optional filters to a payment provider failover queryset.
    """
    queryset = (
        queryset
        if queryset is not None
        else get_payment_provider_failover_queryset()
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if fallback_configuration_id is not None:
        queryset = queryset.filter(
            fallback_configuration_id=fallback_configuration_id
        )

    if provider_id is not None:
        queryset = queryset.filter(
            routing_configuration__provider_id=provider_id
        )

    if fallback_provider_id is not None:
        queryset = queryset.filter(
            fallback_configuration__provider_id=fallback_provider_id
        )

    if environment is not None:
        queryset = queryset.filter(
            routing_configuration__environment=environment,
            fallback_configuration__environment=environment,
        )

    if failure_type is not None:
        queryset = queryset.filter(failure_type=failure_type)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if search:
        queryset = queryset.filter(
            Q(reason__icontains=search)
            | Q(routing_configuration__provider__name__icontains=search)
            | Q(fallback_configuration__provider__name__icontains=search)
        )

    return queryset


def get_payment_provider_failovers(
    *,
    ordering: Iterable[str] | None = None,
    **filters: Any,
) -> QuerySet:
    """
    Return payment provider failovers with optional filtering and ordering.
    """
    queryset = filter_payment_provider_failovers(**filters)

    if ordering is not None:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_provider_failover_by_id(
    failover_id: Any,
) -> PaymentProviderFailover | None:
    """
    Retrieve a payment provider failover by its primary key.
    """
    return get_payment_provider_failover_queryset().filter(
        pk=failover_id
    ).first()


def get_payment_provider_failovers_for_configuration(
    routing_configuration_id: Any,
    *,
    is_enabled: bool | None = None,
    failure_type: str | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve failover routes configured for a primary routing configuration.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        routing_configuration_id=routing_configuration_id
    )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if failure_type is not None:
        queryset = queryset.filter(
            Q(failure_type=failure_type)
            | Q(failure_type=PaymentProviderFailover.FailureType.ANY)
        )

    return queryset.order_by(*ordering)


def get_payment_provider_failovers_for_fallback_configuration(
    fallback_configuration_id: Any,
    *,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve routes that use a configuration as their fallback destination.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        fallback_configuration_id=fallback_configuration_id
    )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by(*ordering)


def get_payment_provider_failovers_for_provider(
    provider_id: Any,
    *,
    as_primary: bool = True,
    as_fallback: bool = False,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve failover routes involving a provider.

    The provider can be matched against the primary configuration, fallback
    configuration, or both.
    """
    queryset = get_payment_provider_failover_queryset()

    provider_filter = Q()

    if as_primary:
        provider_filter |= Q(
            routing_configuration__provider_id=provider_id
        )

    if as_fallback:
        provider_filter |= Q(
            fallback_configuration__provider_id=provider_id
        )

    if not as_primary and not as_fallback:
        return queryset.none()

    queryset = queryset.filter(provider_filter)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by(*ordering).distinct()


def get_enabled_payment_provider_failovers(
    *,
    routing_configuration_id: Any = None,
    failure_type: str | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve enabled failover routes, optionally for a configuration
    and failure category.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        is_enabled=True
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if failure_type is not None:
        queryset = queryset.filter(
            Q(failure_type=failure_type)
            | Q(failure_type=PaymentProviderFailover.FailureType.ANY)
        )

    return queryset.order_by(*ordering)


def get_disabled_payment_provider_failovers(
    *,
    routing_configuration_id: Any = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve disabled failover routes.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        is_enabled=False
    )

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    return queryset.order_by(*ordering)


def get_payment_provider_failovers_for_failure_type(
    failure_type: str,
    *,
    routing_configuration_id: Any = None,
    include_any: bool = True,
    enabled_only: bool = True,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """
    Retrieve routes matching a failure category.

    When include_any is enabled, routes configured for ANY failure are
    included alongside routes configured for the requested failure type.
    """
    queryset = get_payment_provider_failover_queryset()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if include_any:
        queryset = queryset.filter(
            Q(failure_type=failure_type)
            | Q(failure_type=PaymentProviderFailover.FailureType.ANY)
        )
    else:
        queryset = queryset.filter(failure_type=failure_type)

    if enabled_only:
        queryset = queryset.filter(is_enabled=True)

    return queryset.order_by(*ordering)


def get_ordered_payment_provider_failovers_for_failure(
    routing_configuration_id: Any,
    failure_type: str,
) -> QuerySet:
    """
    Retrieve enabled routes for a failure, prioritizing exact failure-type
    matches over routes configured for any failure.

    Within each match category, lower priority values are considered first.
    """
    return (
        get_payment_provider_failover_queryset()
        .filter(
            routing_configuration_id=routing_configuration_id,
            is_enabled=True,
        )
        .filter(
            Q(failure_type=failure_type)
            | Q(failure_type=PaymentProviderFailover.FailureType.ANY)
        )
        .order_by(
            "failure_type",
            "priority",
            "created_at",
        )
    )


def get_highest_precedence_payment_provider_failover(
    routing_configuration_id: Any,
    failure_type: str,
) -> PaymentProviderFailover | None:
    """
    Retrieve the highest-precedence enabled route matching a failure.

    An exact failure-type match takes precedence over an ANY route.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        routing_configuration_id=routing_configuration_id,
        is_enabled=True,
    )

    exact_match = queryset.filter(failure_type=failure_type).order_by(
        "priority",
        "created_at",
    ).first()

    if exact_match is not None:
        return exact_match

    return queryset.filter(
        failure_type=PaymentProviderFailover.FailureType.ANY
    ).order_by("priority", "created_at").first()


def get_payment_provider_failover_by_precedence(
    routing_configuration_id: Any,
    failure_type: str,
    precedence: int,
) -> PaymentProviderFailover | None:
    """
    Retrieve a failover route at a given zero-based precedence position
    for a particular failure category.
    """
    if precedence < 0:
        return None

    queryset = get_ordered_payment_provider_failovers_for_failure(
        routing_configuration_id,
        failure_type,
    )

    exact_matches = queryset.filter(failure_type=failure_type)
    any_matches = queryset.filter(
        failure_type=PaymentProviderFailover.FailureType.ANY
    )

    exact_count = exact_matches.count()

    if precedence < exact_count:
        return exact_matches[precedence]

    return any_matches[precedence - exact_count].first() if (
        precedence - exact_count < any_matches.count()
    ) else None


def get_payment_provider_failovers_requiring_attention() -> QuerySet:
    """
    Retrieve enabled failover routes whose primary or fallback routing
    configuration is disabled.
    """
    return (
        get_payment_provider_failover_queryset()
        .filter(is_enabled=True)
        .filter(
            Q(routing_configuration__is_enabled=False)
            | Q(fallback_configuration__is_enabled=False)
        )
        .order_by("routing_configuration_id", "priority", "created_at")
    )


def get_payment_provider_failovers_with_disabled_configurations() -> QuerySet:
    """
    Retrieve failover routes where either related routing configuration
    is disabled.
    """
    return (
        get_payment_provider_failover_queryset()
        .filter(
            Q(routing_configuration__is_enabled=False)
            | Q(fallback_configuration__is_enabled=False)
        )
        .order_by("routing_configuration_id", "priority", "created_at")
    )


def get_payment_provider_failovers_with_active_configurations() -> QuerySet:
    """
    Retrieve failover routes where both related routing configurations
    are enabled.
    """
    return (
        get_payment_provider_failover_queryset()
        .filter(
            routing_configuration__is_enabled=True,
            fallback_configuration__is_enabled=True,
        )
        .order_by("routing_configuration_id", "priority", "created_at")
    )


def get_payment_provider_failovers_by_environment(
    environment: str,
    *,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("routing_configuration_id", "priority"),
) -> QuerySet:
    """
    Retrieve failover routes for a processing environment.
    """
    queryset = get_payment_provider_failover_queryset().filter(
        routing_configuration__environment=environment,
        fallback_configuration__environment=environment,
    )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.order_by(*ordering)


def get_payment_provider_failovers_with_retry_attempts(
    *,
    min_attempts: int | None = None,
    max_attempts: int | None = None,
    ordering: Iterable[str] = ("max_retry_attempts", "priority"),
) -> QuerySet:
    """
    Retrieve failover routes filtered by their configured retry attempts.
    """
    queryset = get_payment_provider_failover_queryset()

    if min_attempts is not None:
        queryset = queryset.filter(
            max_retry_attempts__gte=min_attempts
        )

    if max_attempts is not None:
        queryset = queryset.filter(
            max_retry_attempts__lte=max_attempts
        )

    return queryset.order_by(*ordering)


def get_payment_provider_failovers_created_between(
    start: Any,
    end: Any,
    *,
    ordering: Iterable[str] = ("-created_at",),
) -> QuerySet:
    """
    Retrieve failover routes created within an inclusive datetime range.
    """
    return get_payment_provider_failover_queryset().filter(
        created_at__gte=start,
        created_at__lte=end,
    ).order_by(*ordering)


def get_payment_provider_failovers_updated_since(
    since: Any,
    *,
    ordering: Iterable[str] = ("-updated_at",),
) -> QuerySet:
    """
    Retrieve failover routes updated at or after a given datetime.
    """
    return get_payment_provider_failover_queryset().filter(
        updated_at__gte=since
    ).order_by(*ordering)


def get_recent_payment_provider_failovers(
    *,
    limit: int = 10,
) -> QuerySet:
    """
    Retrieve the most recently created failover routes.
    """
    queryset = get_payment_provider_failover_queryset().order_by(
        "-created_at"
    )

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def get_payment_provider_failover_count(
    *,
    routing_configuration_id: Any = None,
    fallback_configuration_id: Any = None,
    is_enabled: bool | None = None,
    failure_type: str | None = None,
) -> int:
    """
    Count payment provider failover routes matching optional filters.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if fallback_configuration_id is not None:
        queryset = queryset.filter(
            fallback_configuration_id=fallback_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if failure_type is not None:
        queryset = queryset.filter(failure_type=failure_type)

    return queryset.count()


def get_payment_provider_failover_counts_by_failure_type(
    *,
    routing_configuration_id: Any = None,
    enabled_only: bool = False,
) -> QuerySet:
    """
    Return failover route counts grouped by failure type.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if enabled_only:
        queryset = queryset.filter(is_enabled=True)

    return (
        queryset.values("failure_type")
        .annotate(total=Count("id"))
        .order_by("failure_type")
    )


def get_payment_provider_failover_counts_by_configuration(
    *,
    enabled_only: bool = False,
) -> QuerySet:
    """
    Return failover route counts grouped by primary routing configuration.
    """
    queryset = PaymentProviderFailover.objects.all()

    if enabled_only:
        queryset = queryset.filter(is_enabled=True)

    return (
        queryset.values(
            "routing_configuration_id",
            "routing_configuration__provider_id",
            "routing_configuration__provider__name",
        )
        .annotate(total=Count("id"))
        .order_by("routing_configuration_id")
    )


def get_payment_provider_failover_priority_range(
    *,
    routing_configuration_id: Any = None,
    enabled_only: bool = False,
) -> dict[str, int | None]:
    """
    Return the minimum and maximum configured failover priorities.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if enabled_only:
        queryset = queryset.filter(is_enabled=True)

    result = queryset.aggregate(
        minimum_priority=Min("priority"),
        maximum_priority=Max("priority"),
    )

    return {
        "minimum_priority": result["minimum_priority"],
        "maximum_priority": result["maximum_priority"],
    }


def payment_provider_failover_exists(
    *,
    routing_configuration_id: Any = None,
    fallback_configuration_id: Any = None,
    failure_type: str | None = None,
    is_enabled: bool | None = None,
) -> bool:
    """
    Check whether a payment provider failover route exists for the
    supplied criteria.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if fallback_configuration_id is not None:
        queryset = queryset.filter(
            fallback_configuration_id=fallback_configuration_id
        )

    if failure_type is not None:
        queryset = queryset.filter(failure_type=failure_type)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.exists()


def get_payment_provider_failover_ids(
    *,
    routing_configuration_id: Any = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """
    Return failover route primary keys without loading model instances.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.values_list("id", flat=True)


def get_payment_provider_failover_values(
    fields: Iterable[str],
    *,
    routing_configuration_id: Any = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """
    Return selected failover route fields without loading full model
    instances.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.values(*fields)


def get_payment_provider_failover_statistics(
    *,
    routing_configuration_id: Any = None,
) -> dict[str, Any]:
    """
    Return aggregate statistics for payment provider failover routes.
    """
    queryset = PaymentProviderFailover.objects.all()

    if routing_configuration_id is not None:
        queryset = queryset.filter(
            routing_configuration_id=routing_configuration_id
        )

    return queryset.aggregate(
        total=Count("id"),
        enabled=Count("id", filter=Q(is_enabled=True)),
        disabled=Count("id", filter=Q(is_enabled=False)),
        minimum_priority=Min("priority"),
        maximum_priority=Max("priority"),
        average_priority=Count("priority"),
    )


def get_payment_provider_failovers_needing_review(
    *,
    older_than: Any = None,
) -> QuerySet:
    """
    Retrieve enabled failover routes that may need operational review.

    Routes are included when either related routing configuration is
    disabled, or when the route references a disabled configuration.
    """
    queryset = get_payment_provider_failovers_requiring_attention()

    if older_than is not None:
        queryset = queryset.filter(created_at__lte=older_than)

    return queryset.order_by(
        "routing_configuration_id",
        "priority",
        "created_at",
    )