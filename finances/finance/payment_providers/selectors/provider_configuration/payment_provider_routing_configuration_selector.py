from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)


DEFAULT_ORDERING = (
    "environment",
    "priority",
    "provider__name",
)

ALLOWED_ORDERING_FIELDS = {
    "id",
    "environment",
    "routing_strategy",
    "is_enabled",
    "priority",
    "weight",
    "request_timeout_seconds",
    "max_retry_attempts",
    "retry_delay_seconds",
    "is_failover_enabled",
    "min_health_score",
    "created_at",
    "updated_at",
    "provider__name",
    "provider__code",
}

SEARCH_FIELDS = (
    "provider__name",
    "provider__code",
    "environment",
    "routing_strategy",
)


def _normalize_uuid(value):
    """
    Normalize a UUID value.

    Return None when the supplied value cannot be interpreted as a UUID.
    """
    if value is None:
        return None

    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_ordering(order_by=None):
    """
    Validate and normalize ordering fields.

    Invalid ordering fields are ignored. If no valid fields remain, use
    the model's default ordering.
    """
    if order_by is None:
        return DEFAULT_ORDERING

    if isinstance(order_by, str):
        ordering_fields = [order_by]
    elif isinstance(order_by, (list, tuple)):
        ordering_fields = list(order_by)
    else:
        return DEFAULT_ORDERING

    normalized = []

    for field in ordering_fields:
        if not isinstance(field, str):
            continue

        field = field.strip()
        if not field:
            continue

        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in ALLOWED_ORDERING_FIELDS:
            continue

        normalized.append(f"-{field_name}" if descending else field_name)

    return tuple(normalized) if normalized else DEFAULT_ORDERING


def _apply_limit(queryset, limit=None):
    """Apply a positive result limit when one is supplied."""
    if limit is None:
        return queryset

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        return queryset

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def _apply_search(queryset, search):
    """Filter configurations using provider and routing-related fields."""
    if not isinstance(search, str):
        return queryset

    search = search.strip()
    if not search:
        return queryset

    search_query = Q()

    for field in SEARCH_FIELDS:
        search_query |= Q(**{f"{field}__icontains": search})

    return queryset.filter(search_query)


def get_payment_provider_routing_configuration_queryset(
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    is_failover_enabled=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    weight=None,
    min_weight=None,
    max_weight=None,
    min_request_timeout_seconds=None,
    max_request_timeout_seconds=None,
    max_retry_attempts=None,
    min_retry_delay_seconds=None,
    max_retry_delay_seconds=None,
    min_health_score=None,
    max_health_score=None,
    search=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
):
    """
    Return an optimized queryset of payment provider routing configurations.

    Supports filtering by provider, environment, routing strategy, enabled
    state, failover state, priority, weight, retry settings, health score,
    search term, and creation or update timestamps.

    The related provider is selected eagerly to avoid additional queries
    when accessing provider fields.
    """
    queryset = PaymentProviderRoutingConfiguration.objects.select_related(
        "provider",
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_uuid(provider_id)
        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if environment is not None:
        queryset = queryset.filter(environment=environment)

    if routing_strategy is not None:
        queryset = queryset.filter(routing_strategy=routing_strategy)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_failover_enabled is not None:
        queryset = queryset.filter(
            is_failover_enabled=is_failover_enabled,
        )

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if weight is not None:
        queryset = queryset.filter(weight=weight)

    if min_weight is not None:
        queryset = queryset.filter(weight__gte=min_weight)

    if max_weight is not None:
        queryset = queryset.filter(weight__lte=max_weight)

    if min_request_timeout_seconds is not None:
        queryset = queryset.filter(
            request_timeout_seconds__gte=min_request_timeout_seconds,
        )

    if max_request_timeout_seconds is not None:
        queryset = queryset.filter(
            request_timeout_seconds__lte=max_request_timeout_seconds,
        )

    if max_retry_attempts is not None:
        queryset = queryset.filter(
            max_retry_attempts__lte=max_retry_attempts,
        )

    if min_retry_delay_seconds is not None:
        queryset = queryset.filter(
            retry_delay_seconds__gte=min_retry_delay_seconds,
        )

    if max_retry_delay_seconds is not None:
        queryset = queryset.filter(
            retry_delay_seconds__lte=max_retry_delay_seconds,
        )

    if min_health_score is not None:
        queryset = queryset.filter(
            min_health_score__gte=min_health_score,
        )

    if max_health_score is not None:
        queryset = queryset.filter(
            min_health_score__lte=max_health_score,
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    queryset = _apply_search(queryset, search)
    queryset = queryset.order_by(*_normalize_ordering(order_by))

    return _apply_limit(queryset, limit)


def get_payment_provider_routing_configurations(
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    is_failover_enabled=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    weight=None,
    min_weight=None,
    max_weight=None,
    min_request_timeout_seconds=None,
    max_request_timeout_seconds=None,
    max_retry_attempts=None,
    min_retry_delay_seconds=None,
    max_retry_delay_seconds=None,
    min_health_score=None,
    max_health_score=None,
    search=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
):
    """Return payment provider routing configurations matching the filters."""
    return get_payment_provider_routing_configuration_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        is_failover_enabled=is_failover_enabled,
        priority=priority,
        min_priority=min_priority,
        max_priority=max_priority,
        weight=weight,
        min_weight=min_weight,
        max_weight=max_weight,
        min_request_timeout_seconds=min_request_timeout_seconds,
        max_request_timeout_seconds=max_request_timeout_seconds,
        max_retry_attempts=max_retry_attempts,
        min_retry_delay_seconds=min_retry_delay_seconds,
        max_retry_delay_seconds=max_retry_delay_seconds,
        min_health_score=min_health_score,
        max_health_score=max_health_score,
        search=search,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        order_by=order_by,
        limit=limit,
    )


def get_payment_provider_routing_configuration(configuration_id):
    """Retrieve a routing configuration by its UUID."""
    normalized_id = _normalize_uuid(configuration_id)
    if normalized_id is None:
        return None

    return (
        get_payment_provider_routing_configuration_queryset()
        .filter(pk=normalized_id)
        .first()
    )


def get_payment_provider_routing_configuration_by_provider_and_environment(
    provider_id,
    environment,
):
    """Retrieve a provider's routing configuration for one environment."""
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None or environment is None:
        return None

    return (
        get_payment_provider_routing_configuration_queryset(
            provider_id=normalized_provider_id,
            environment=environment,
        ).first()
    )


def get_payment_provider_routing_configurations_by_provider(
    provider_id,
    *,
    order_by=None,
):
    """Return all routing configurations belonging to a provider."""
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None:
        return PaymentProviderRoutingConfiguration.objects.none()

    return get_payment_provider_routing_configuration_queryset(
        provider_id=normalized_provider_id,
        order_by=order_by,
    )


def get_payment_provider_routing_configurations_by_environment(
    environment,
    *,
    is_enabled=None,
    order_by=None,
):
    """Return routing configurations for a processing environment."""
    if environment not in PaymentProviderRoutingConfiguration.Environment.values:
        return PaymentProviderRoutingConfiguration.objects.none()

    return get_payment_provider_routing_configuration_queryset(
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_provider_routing_configurations_by_strategy(
    routing_strategy,
    *,
    environment=None,
    is_enabled=None,
    order_by=None,
):
    """Return routing configurations using a specified routing strategy."""
    if (
        routing_strategy
        not in PaymentProviderRoutingConfiguration.RoutingStrategy.values
    ):
        return PaymentProviderRoutingConfiguration.objects.none()

    return get_payment_provider_routing_configuration_queryset(
        routing_strategy=routing_strategy,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_enabled_payment_provider_routing_configurations(
    *,
    environment=None,
    routing_strategy=None,
    order_by=None,
):
    """Return enabled routing configurations, optionally by environment."""
    return get_payment_provider_routing_configuration_queryset(
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=True,
        order_by=order_by,
    )


def get_disabled_payment_provider_routing_configurations(
    *,
    environment=None,
    order_by=None,
):
    """Return disabled routing configurations."""
    return get_payment_provider_routing_configuration_queryset(
        environment=environment,
        is_enabled=False,
        order_by=order_by,
    )


def get_failover_enabled_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations that permit failover routing."""
    return get_payment_provider_routing_configuration_queryset(
        environment=environment,
        is_enabled=is_enabled,
        is_failover_enabled=True,
        order_by=order_by,
    )


def get_weighted_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations that use weighted routing."""
    return get_payment_provider_routing_configurations_by_strategy(
        PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_health_based_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations that use health-based routing."""
    return get_payment_provider_routing_configurations_by_strategy(
        PaymentProviderRoutingConfiguration.RoutingStrategy.HEALTH_BASED,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def search_payment_provider_routing_configurations(
    search_term,
    *,
    environment=None,
    is_enabled=None,
    order_by=None,
    limit=None,
):
    """Search routing configurations by provider details and routing values."""
    return get_payment_provider_routing_configuration_queryset(
        environment=environment,
        is_enabled=is_enabled,
        search=search_term,
        order_by=order_by,
        limit=limit,
    )


def payment_provider_routing_configuration_exists(configuration_id):
    """Check whether a routing configuration with the supplied UUID exists."""
    normalized_id = _normalize_uuid(configuration_id)
    if normalized_id is None:
        return False

    return PaymentProviderRoutingConfiguration.objects.filter(
        pk=normalized_id,
    ).exists()


def payment_provider_routing_configuration_exists_for_provider(
    provider_id,
    environment,
):
    """Check whether a provider has a configuration for an environment."""
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None or environment is None:
        return False

    return PaymentProviderRoutingConfiguration.objects.filter(
        provider_id=normalized_provider_id,
        environment=environment,
    ).exists()


def count_payment_provider_routing_configurations(
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    is_failover_enabled=None,
    search=None,
):
    """Count routing configurations matching the supplied filters."""
    return get_payment_provider_routing_configuration_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        is_failover_enabled=is_failover_enabled,
        search=search,
    ).count()


def get_payment_provider_routing_configuration_ids(
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    order_by=None,
    limit=None,
):
    """Return UUIDs for routing configurations matching the supplied filters."""
    queryset = get_payment_provider_routing_configuration_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list("id", flat=True)


def get_payment_provider_routing_configuration_values(
    fields,
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    order_by=None,
    limit=None,
):
    """Return dictionary values for selected routing configuration fields."""
    if isinstance(fields, str):
        fields = [fields]

    if not isinstance(fields, (list, tuple)) or not fields:
        return PaymentProviderRoutingConfiguration.objects.none().values()

    queryset = get_payment_provider_routing_configuration_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values(*fields)


def get_payment_provider_routing_configuration_values_list(
    field,
    *,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    is_enabled=None,
    flat=True,
    order_by=None,
    limit=None,
):
    """Return a values list for one routing configuration field."""
    if not isinstance(field, str) or not field.strip():
        return PaymentProviderRoutingConfiguration.objects.none().values_list(
            "id",
            flat=True,
        )

    queryset = get_payment_provider_routing_configuration_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list(field, flat=flat)