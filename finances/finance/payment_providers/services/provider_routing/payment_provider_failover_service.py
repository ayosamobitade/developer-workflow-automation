from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_failover_selector import (
    filter_payment_provider_failovers,
    get_disabled_payment_provider_failovers,
    get_enabled_payment_provider_failovers,
    get_highest_precedence_payment_provider_failover,
    get_ordered_payment_provider_failovers_for_failure,
    get_payment_provider_failover_by_id,
    get_payment_provider_failover_by_precedence,
    get_payment_provider_failover_count,
    get_payment_provider_failover_counts_by_configuration,
    get_payment_provider_failover_counts_by_failure_type,
    get_payment_provider_failover_ids,
    get_payment_provider_failover_priority_range,
    get_payment_provider_failover_queryset,
    get_payment_provider_failover_statistics,
    get_payment_provider_failover_values,
    get_payment_provider_failovers,
    get_payment_provider_failovers_by_environment,
    get_payment_provider_failovers_created_between,
    get_payment_provider_failovers_for_configuration,
    get_payment_provider_failovers_for_failure_type,
    get_payment_provider_failovers_for_fallback_configuration,
    get_payment_provider_failovers_for_provider,
    get_payment_provider_failovers_needing_review,
    get_payment_provider_failovers_requiring_attention,
    get_payment_provider_failovers_updated_since,
    get_payment_provider_failovers_with_active_configurations,
    get_payment_provider_failovers_with_disabled_configurations,
    get_payment_provider_failovers_with_retry_attempts,
    get_recent_payment_provider_failovers,
    payment_provider_failover_exists,
)


def create_payment_provider_failover(**data: Any) -> PaymentProviderFailover:
    """
    Create and validate a payment provider failover route.

    Model validation enforces distinct providers, matching environments,
    valid failure types, and valid retry and JSON configuration values.
    """
    with transaction.atomic():
        failover = PaymentProviderFailover(**data)
        failover.full_clean()
        failover.save()

    return failover


def get_or_create_payment_provider_failover(
    *,
    routing_configuration_id: Any,
    fallback_configuration_id: Any,
    defaults: Mapping[str, Any] | None = None,
) -> tuple[PaymentProviderFailover, bool]:
    """
    Retrieve an existing primary/fallback route or create it.

    The database uniqueness constraint protects the pair against duplicate
    routes. An integrity race is resolved by retrieving the existing row.
    """
    defaults = dict(defaults or {})

    lookup = {
        "routing_configuration_id": routing_configuration_id,
        "fallback_configuration_id": fallback_configuration_id,
    }

    try:
        with transaction.atomic():
            failover, created = PaymentProviderFailover.objects.get_or_create(
                **lookup,
                defaults=defaults,
            )
    except IntegrityError:
        failover = PaymentProviderFailover.objects.get(**lookup)
        created = False

    return failover, created


def update_payment_provider_failover(
    failover_id: UUID | str,
    **updates: Any,
) -> PaymentProviderFailover:
    """
    Update a failover route and validate the resulting model state.

    Only concrete editable model fields are accepted. The primary key and
    automatically managed timestamps cannot be changed through this method.
    """
    failover = get_payment_provider_failover_by_id(failover_id)

    if failover is None:
        raise PaymentProviderFailover.DoesNotExist(
            f"Payment provider failover '{failover_id}' does not exist."
        )

    allowed_fields = {
        "routing_configuration",
        "routing_configuration_id",
        "fallback_configuration",
        "fallback_configuration_id",
        "priority",
        "failure_type",
        "is_enabled",
        "max_retry_attempts",
        "reason",
        "conditions",
        "metadata",
    }

    invalid_fields = set(updates) - allowed_fields
    if invalid_fields:
        raise ValidationError(
            {
                field: "This field cannot be updated through this service."
                for field in sorted(invalid_fields)
            }
        )

    with transaction.atomic():
        for field, value in updates.items():
            setattr(failover, field, value)

        failover.full_clean()
        failover.save()

    return failover


def delete_payment_provider_failover(
    failover_id: UUID | str,
) -> bool:
    """
    Delete a failover route.

    Returns False when the route does not exist and True when it is deleted.
    """
    with transaction.atomic():
        failover = PaymentProviderFailover.objects.filter(
            pk=failover_id
        ).first()

        if failover is None:
            return False

        failover.delete()

    return True


def enable_payment_provider_failover(
    failover_id: UUID | str,
) -> PaymentProviderFailover:
    """Enable a failover route."""
    failover = _get_required_payment_provider_failover(failover_id)

    if not failover.is_enabled:
        with transaction.atomic():
            failover.is_enabled = True
            failover.save(update_fields=["is_enabled", "updated_at"])

    return failover


def disable_payment_provider_failover(
    failover_id: UUID | str,
) -> PaymentProviderFailover:
    """Disable a failover route."""
    failover = _get_required_payment_provider_failover(failover_id)

    if failover.is_enabled:
        with transaction.atomic():
            failover.is_enabled = False
            failover.save(update_fields=["is_enabled", "updated_at"])

    return failover


def set_payment_provider_failover_priority(
    failover_id: UUID | str,
    priority: int,
) -> PaymentProviderFailover:
    """
    Set the precedence priority for a failover route.

    Lower priority values represent higher precedence.
    """
    if isinstance(priority, bool) or not isinstance(priority, int):
        raise ValidationError(
            {"priority": "Priority must be an integer."}
        )

    if priority < 0:
        raise ValidationError(
            {"priority": "Priority cannot be negative."}
        )

    return update_payment_provider_failover(
        failover_id,
        priority=priority,
    )


def set_payment_provider_failover_retry_attempts(
    failover_id: UUID | str,
    max_retry_attempts: int,
) -> PaymentProviderFailover:
    """Set the maximum number of attempts for the fallback configuration."""
    if (
        isinstance(max_retry_attempts, bool)
        or not isinstance(max_retry_attempts, int)
        or max_retry_attempts <= 0
    ):
        raise ValidationError(
            {
                "max_retry_attempts": (
                    "Maximum retry attempts must be a positive integer."
                )
            }
        )

    return update_payment_provider_failover(
        failover_id,
        max_retry_attempts=max_retry_attempts,
    )


def set_payment_provider_failover_failure_type(
    failover_id: UUID | str,
    failure_type: str,
) -> PaymentProviderFailover:
    """Change the failure category that activates a failover route."""
    if failure_type not in PaymentProviderFailover.FailureType.values:
        raise ValidationError(
            {"failure_type": "Invalid payment provider failover failure type."}
        )

    return update_payment_provider_failover(
        failover_id,
        failure_type=failure_type,
    )


def update_payment_provider_failover_conditions(
    failover_id: UUID | str,
    conditions: dict[str, Any],
) -> PaymentProviderFailover:
    """Replace the conditions associated with a failover route."""
    if not isinstance(conditions, dict):
        raise ValidationError(
            {"conditions": "Failover conditions must be a JSON object."}
        )

    return update_payment_provider_failover(
        failover_id,
        conditions=conditions,
    )


def update_payment_provider_failover_metadata(
    failover_id: UUID | str,
    metadata: dict[str, Any],
) -> PaymentProviderFailover:
    """Replace the metadata associated with a failover route."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Failover metadata must be a JSON object."}
        )

    return update_payment_provider_failover(
        failover_id,
        metadata=metadata,
    )


def update_payment_provider_failover_reason(
    failover_id: UUID | str,
    reason: str,
) -> PaymentProviderFailover:
    """Update the explanatory reason associated with a failover route."""
    if not isinstance(reason, str):
        raise ValidationError(
            {"reason": "Failover reason must be a string."}
        )

    return update_payment_provider_failover(
        failover_id,
        reason=reason,
    )


def _get_required_payment_provider_failover(
    failover_id: UUID | str,
) -> PaymentProviderFailover:
    """Retrieve a failover route or raise its model DoesNotExist exception."""
    failover = get_payment_provider_failover_by_id(failover_id)

    if failover is None:
        raise PaymentProviderFailover.DoesNotExist(
            f"Payment provider failover '{failover_id}' does not exist."
        )

    return failover


def get_payment_provider_failover(
    failover_id: UUID | str,
) -> PaymentProviderFailover:
    """Retrieve a failover route by its primary key."""
    return _get_required_payment_provider_failover(failover_id)


def list_payment_provider_failovers(
    *,
    ordering: Iterable[str] | None = None,
    **filters: Any,
) -> QuerySet:
    """Return failover routes matching the supplied filters."""
    return get_payment_provider_failovers(
        ordering=ordering,
        **filters,
    )


def get_filtered_payment_provider_failovers(
    queryset: QuerySet | None = None,
    **filters: Any,
) -> QuerySet:
    """Apply supported filters to an existing or base failover queryset."""
    return filter_payment_provider_failovers(
        queryset=queryset,
        **filters,
    )


def get_payment_provider_failovers_for_primary_configuration(
    routing_configuration_id: Any,
    *,
    is_enabled: bool | None = None,
    failure_type: str | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve routes configured for a primary routing configuration."""
    return get_payment_provider_failovers_for_configuration(
        routing_configuration_id,
        is_enabled=is_enabled,
        failure_type=failure_type,
        ordering=ordering,
    )


def get_payment_provider_failovers_for_fallback_destination(
    fallback_configuration_id: Any,
    *,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve routes that use a configuration as their fallback destination."""
    return get_payment_provider_failovers_for_fallback_configuration(
        fallback_configuration_id,
        is_enabled=is_enabled,
        ordering=ordering,
    )


def get_payment_provider_failovers_involving_provider(
    provider_id: Any,
    *,
    as_primary: bool = True,
    as_fallback: bool = False,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve routes involving a provider in either routing role."""
    return get_payment_provider_failovers_for_provider(
        provider_id,
        as_primary=as_primary,
        as_fallback=as_fallback,
        is_enabled=is_enabled,
        ordering=ordering,
    )


def get_enabled_payment_provider_failover_routes(
    *,
    routing_configuration_id: Any = None,
    failure_type: str | None = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve enabled failover routes."""
    return get_enabled_payment_provider_failovers(
        routing_configuration_id=routing_configuration_id,
        failure_type=failure_type,
        ordering=ordering,
    )


def get_disabled_payment_provider_failover_routes(
    *,
    routing_configuration_id: Any = None,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve disabled failover routes."""
    return get_disabled_payment_provider_failovers(
        routing_configuration_id=routing_configuration_id,
        ordering=ordering,
    )


def get_payment_provider_failover_routes_for_failure(
    failure_type: str,
    *,
    routing_configuration_id: Any = None,
    include_any: bool = True,
    enabled_only: bool = True,
    ordering: Iterable[str] = ("priority", "created_at"),
) -> QuerySet:
    """Retrieve routes applicable to a particular failure category."""
    if failure_type not in PaymentProviderFailover.FailureType.values:
        raise ValidationError(
            {"failure_type": "Invalid payment provider failover failure type."}
        )

    return get_payment_provider_failovers_for_failure_type(
        failure_type,
        routing_configuration_id=routing_configuration_id,
        include_any=include_any,
        enabled_only=enabled_only,
        ordering=ordering,
    )


def get_ordered_payment_provider_failover_routes(
    routing_configuration_id: Any,
    failure_type: str,
) -> QuerySet:
    """
    Retrieve enabled routes applicable to a failure in selector-defined order.
    """
    if failure_type not in PaymentProviderFailover.FailureType.values:
        raise ValidationError(
            {"failure_type": "Invalid payment provider failover failure type."}
        )

    return get_ordered_payment_provider_failovers_for_failure(
        routing_configuration_id,
        failure_type,
    )


def get_next_payment_provider_failover(
    routing_configuration_id: Any,
    failure_type: str,
) -> PaymentProviderFailover | None:
    """
    Retrieve the highest-precedence enabled route for a failure.

    An exact failure-type match is preferred over an ANY route. This function
    only retrieves configuration; it does not initiate a payment attempt.
    """
    if failure_type not in PaymentProviderFailover.FailureType.values:
        raise ValidationError(
            {"failure_type": "Invalid payment provider failover failure type."}
        )

    return get_highest_precedence_payment_provider_failover(
        routing_configuration_id,
        failure_type,
    )


def get_payment_provider_failover_at_precedence(
    routing_configuration_id: Any,
    failure_type: str,
    precedence: int,
) -> PaymentProviderFailover | None:
    """Retrieve a matching route at a zero-based precedence position."""
    if failure_type not in PaymentProviderFailover.FailureType.values:
        raise ValidationError(
            {"failure_type": "Invalid payment provider failover failure type."}
        )

    if isinstance(precedence, bool) or not isinstance(precedence, int):
        raise ValidationError(
            {"precedence": "Precedence must be an integer."}
        )

    if precedence < 0:
        return None

    return get_payment_provider_failover_by_precedence(
        routing_configuration_id,
        failure_type,
        precedence,
    )


def get_payment_provider_failovers_requiring_operational_attention() -> QuerySet:
    """Retrieve enabled routes whose primary or fallback configuration is disabled."""
    return get_payment_provider_failovers_requiring_attention()


def get_payment_provider_failovers_with_disabled_routing_configurations() -> QuerySet:
    """Retrieve routes where either related routing configuration is disabled."""
    return get_payment_provider_failovers_with_disabled_configurations()


def get_payment_provider_failovers_with_enabled_routing_configurations() -> QuerySet:
    """Retrieve routes where both related routing configurations are enabled."""
    return get_payment_provider_failovers_with_active_configurations()


def get_payment_provider_failovers_for_processing_environment(
    environment: str,
    *,
    is_enabled: bool | None = None,
    ordering: Iterable[str] = ("routing_configuration_id", "priority"),
) -> QuerySet:
    """Retrieve failover routes for a processing environment."""
    return get_payment_provider_failovers_by_environment(
        environment,
        is_enabled=is_enabled,
        ordering=ordering,
    )


def get_payment_provider_failovers_by_retry_attempts(
    *,
    min_attempts: int | None = None,
    max_attempts: int | None = None,
    ordering: Iterable[str] = ("max_retry_attempts", "priority"),
) -> QuerySet:
    """Retrieve routes within a configured retry-attempt range."""
    if min_attempts is not None and min_attempts <= 0:
        raise ValidationError(
            {"min_attempts": "Minimum retry attempts must be positive."}
        )

    if max_attempts is not None and max_attempts <= 0:
        raise ValidationError(
            {"max_attempts": "Maximum retry attempts must be positive."}
        )

    if (
        min_attempts is not None
        and max_attempts is not None
        and min_attempts > max_attempts
    ):
        raise ValidationError(
            {
                "max_attempts": (
                    "Maximum retry attempts cannot be less than minimum "
                    "retry attempts."
                )
            }
        )

    return get_payment_provider_failovers_with_retry_attempts(
        min_attempts=min_attempts,
        max_attempts=max_attempts,
        ordering=ordering,
    )


def get_payment_provider_failovers_created_in_range(
    start: Any,
    end: Any,
    *,
    ordering: Iterable[str] = ("-created_at",),
) -> QuerySet:
    """Retrieve routes created within an inclusive datetime range."""
    if start > end:
        raise ValidationError(
            {"end": "End datetime cannot be earlier than start datetime."}
        )

    return get_payment_provider_failovers_created_between(
        start,
        end,
        ordering=ordering,
    )


def get_payment_provider_failovers_updated_after(
    since: Any,
    *,
    ordering: Iterable[str] = ("-updated_at",),
) -> QuerySet:
    """Retrieve routes updated at or after the supplied datetime."""
    return get_payment_provider_failovers_updated_since(
        since,
        ordering=ordering,
    )


def get_recent_payment_provider_failover_routes(
    *,
    limit: int = 10,
) -> QuerySet:
    """Retrieve the most recently created failover routes."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValidationError({"limit": "Limit must be an integer."})

    return get_recent_payment_provider_failovers(limit=limit)


def count_payment_provider_failovers(
    *,
    routing_configuration_id: Any = None,
    fallback_configuration_id: Any = None,
    is_enabled: bool | None = None,
    failure_type: str | None = None,
) -> int:
    """Count routes matching the supplied criteria."""
    return get_payment_provider_failover_count(
        routing_configuration_id=routing_configuration_id,
        fallback_configuration_id=fallback_configuration_id,
        is_enabled=is_enabled,
        failure_type=failure_type,
    )


def get_payment_provider_failover_failure_type_counts(
    *,
    routing_configuration_id: Any = None,
    enabled_only: bool = False,
) -> QuerySet:
    """Return route counts grouped by failure type."""
    return get_payment_provider_failover_counts_by_failure_type(
        routing_configuration_id=routing_configuration_id,
        enabled_only=enabled_only,
    )


def get_payment_provider_failover_configuration_counts(
    *,
    enabled_only: bool = False,
) -> QuerySet:
    """Return route counts grouped by primary routing configuration."""
    return get_payment_provider_failover_counts_by_configuration(
        enabled_only=enabled_only,
    )


def get_payment_provider_failover_priority_bounds(
    *,
    routing_configuration_id: Any = None,
    enabled_only: bool = False,
) -> dict[str, int | None]:
    """Return the minimum and maximum route priorities."""
    return get_payment_provider_failover_priority_range(
        routing_configuration_id=routing_configuration_id,
        enabled_only=enabled_only,
    )


def payment_provider_failover_route_exists(
    *,
    routing_configuration_id: Any = None,
    fallback_configuration_id: Any = None,
    failure_type: str | None = None,
    is_enabled: bool | None = None,
) -> bool:
    """Check whether a route matching the supplied criteria exists."""
    return payment_provider_failover_exists(
        routing_configuration_id=routing_configuration_id,
        fallback_configuration_id=fallback_configuration_id,
        failure_type=failure_type,
        is_enabled=is_enabled,
    )


def get_payment_provider_failover_primary_keys(
    *,
    routing_configuration_id: Any = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """Return route UUIDs without loading complete model instances."""
    return get_payment_provider_failover_ids(
        routing_configuration_id=routing_configuration_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_failover_field_values(
    fields: Iterable[str],
    *,
    routing_configuration_id: Any = None,
    is_enabled: bool | None = None,
) -> QuerySet:
    """Return selected route fields without loading complete model instances."""
    return get_payment_provider_failover_values(
        fields,
        routing_configuration_id=routing_configuration_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_failover_aggregate_statistics(
    *,
    routing_configuration_id: Any = None,
) -> dict[str, Any]:
    """Return aggregate statistics for failover routes."""
    return get_payment_provider_failover_statistics(
        routing_configuration_id=routing_configuration_id,
    )


def get_payment_provider_failovers_for_review(
    *,
    older_than: Any = None,
) -> QuerySet:
    """Retrieve enabled failover routes requiring operational review."""
    return get_payment_provider_failovers_needing_review(
        older_than=older_than,
    )


def get_all_payment_provider_failover_routes() -> QuerySet:
    """Return the optimized base queryset for all failover routes."""
    return get_payment_provider_failover_queryset()