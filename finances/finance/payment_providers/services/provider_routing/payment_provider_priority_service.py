from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_priority_selector import (
    filter_payment_provider_priorities,
    get_effective_payment_provider_priorities,
    get_expired_payment_provider_priorities,
    get_highest_priority_payment_provider_override,
    get_lowest_priority_payment_provider_override,
    get_payment_provider_priorities,
    get_payment_provider_priorities_for_configuration,
    get_payment_provider_priorities_for_provider,
    get_payment_provider_priorities_for_rule,
    get_payment_provider_priorities_requiring_attention,
    get_payment_provider_priority_by_configuration_and_rule,
    get_payment_provider_priority_by_id,
    get_payment_provider_priority_count,
    get_payment_provider_priority_ids,
    get_payment_provider_priority_metadata_value,
    get_payment_provider_priority_queryset,
    get_payment_provider_priority_statistics,
    get_payment_provider_priority_values,
    get_upcoming_payment_provider_priorities,
    payment_provider_priority_exists,
)


@transaction.atomic
def create_payment_provider_priority(
    *,
    routing_configuration,
    routing_rule,
    priority: int = 100,
    is_enabled: bool = True,
    effective_from: datetime | None = None,
    effective_until: datetime | None = None,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderPriority:
    """
    Create a priority override for a routing rule.

    The routing rule must belong to the supplied routing configuration.
    Model validation enforces this relationship and validates the effective
    period, metadata, and database constraints.
    """
    priority_override = PaymentProviderPriority(
        routing_configuration=routing_configuration,
        routing_rule=routing_rule,
        priority=priority,
        is_enabled=is_enabled,
        effective_from=effective_from,
        effective_until=effective_until,
        reason=reason,
        metadata={} if metadata is None else metadata,
    )

    priority_override.full_clean()
    priority_override.save()

    return priority_override


@transaction.atomic
def update_payment_provider_priority(
    priority_id: UUID | str,
    *,
    routing_configuration=None,
    routing_rule=None,
    priority: int | None = None,
    is_enabled: bool | None = None,
    effective_from: datetime | None = None,
    effective_until: datetime | None = None,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderPriority:
    """
    Update an existing priority override.

    Only explicitly supplied values are changed. Passing None for nullable
    effective dates clears the corresponding date boundary. Metadata can be
    cleared by passing an empty dictionary.
    """
    priority_override = get_payment_provider_priority_by_id(priority_id)

    if priority_override is None:
        raise PaymentProviderPriority.DoesNotExist(
            f"Payment provider priority '{priority_id}' does not exist."
        )

    if routing_configuration is not None:
        priority_override.routing_configuration = routing_configuration

    if routing_rule is not None:
        priority_override.routing_rule = routing_rule

    if priority is not None:
        priority_override.priority = priority

    if is_enabled is not None:
        priority_override.is_enabled = is_enabled

    if effective_from is not None:
        priority_override.effective_from = effective_from

    if effective_until is not None:
        priority_override.effective_until = effective_until

    if reason is not None:
        priority_override.reason = reason

    if metadata is not None:
        priority_override.metadata = metadata

    priority_override.full_clean()
    priority_override.save()

    return priority_override


@transaction.atomic
def delete_payment_provider_priority(
    priority_id: UUID | str,
) -> bool:
    """
    Delete a priority override.

    Returns True when an override was deleted and False when it did not exist.
    """
    priority_override = get_payment_provider_priority_by_id(priority_id)

    if priority_override is None:
        return False

    priority_override.delete()
    return True


@transaction.atomic
def enable_payment_provider_priority(
    priority_id: UUID | str,
) -> PaymentProviderPriority:
    """Enable an existing priority override."""
    priority_override = _get_required_payment_provider_priority(priority_id)

    if not priority_override.is_enabled:
        priority_override.is_enabled = True
        priority_override.save(update_fields=["is_enabled", "updated_at"])

    return priority_override


@transaction.atomic
def disable_payment_provider_priority(
    priority_id: UUID | str,
) -> PaymentProviderPriority:
    """Disable an existing priority override."""
    priority_override = _get_required_payment_provider_priority(priority_id)

    if priority_override.is_enabled:
        priority_override.is_enabled = False
        priority_override.save(update_fields=["is_enabled", "updated_at"])

    return priority_override


@transaction.atomic
def set_payment_provider_priority(
    priority_id: UUID | str,
    priority: int,
) -> PaymentProviderPriority:
    """Change the precedence value of an existing priority override."""
    priority_override = _get_required_payment_provider_priority(priority_id)
    priority_override.priority = priority
    priority_override.save(update_fields=["priority", "updated_at"])

    return priority_override


@transaction.atomic
def schedule_payment_provider_priority(
    priority_id: UUID | str,
    *,
    effective_from: datetime,
    effective_until: datetime | None = None,
) -> PaymentProviderPriority:
    """
    Schedule a priority override for a future effective period.

    The model validates that the end boundary, when supplied, is later than
    the start boundary.
    """
    priority_override = _get_required_payment_provider_priority(priority_id)
    priority_override.effective_from = effective_from
    priority_override.effective_until = effective_until
    priority_override.save(
        update_fields=[
            "effective_from",
            "effective_until",
            "updated_at",
        ]
    )

    return priority_override


@transaction.atomic
def expire_payment_provider_priority(
    priority_id: UUID | str,
    *,
    effective_until: datetime | None = None,
) -> PaymentProviderPriority:
    """
    Set the expiration boundary of a priority override.

    When no boundary is supplied, the current time is used.
    """
    priority_override = _get_required_payment_provider_priority(priority_id)
    priority_override.effective_until = effective_until or timezone.now()
    priority_override.save(
        update_fields=["effective_until", "updated_at"]
    )

    return priority_override


@transaction.atomic
def clear_payment_provider_priority_schedule(
    priority_id: UUID | str,
) -> PaymentProviderPriority:
    """Remove both effective date boundaries from a priority override."""
    priority_override = _get_required_payment_provider_priority(priority_id)
    priority_override.effective_from = None
    priority_override.effective_until = None
    priority_override.save(
        update_fields=[
            "effective_from",
            "effective_until",
            "updated_at",
        ]
    )

    return priority_override


def get_or_create_payment_provider_priority(
    *,
    routing_configuration,
    routing_rule,
    defaults: dict[str, Any] | None = None,
) -> tuple[PaymentProviderPriority, bool]:
    """
    Retrieve an existing configuration-and-rule override or create one.

    Returns the override and a boolean indicating whether it was created.
    """
    existing = get_payment_provider_priority_by_configuration_and_rule(
        routing_configuration.id,
        routing_rule.id,
    )

    if existing is not None:
        return existing, False

    values = dict(defaults or {})
    values.pop("routing_configuration", None)
    values.pop("routing_rule", None)

    try:
        with transaction.atomic():
            priority_override = create_payment_provider_priority(
                routing_configuration=routing_configuration,
                routing_rule=routing_rule,
                **values,
            )
        return priority_override, True
    except IntegrityError:
        existing = get_payment_provider_priority_by_configuration_and_rule(
            routing_configuration.id,
            routing_rule.id,
        )
        if existing is not None:
            return existing, False
        raise


def get_or_create_payment_provider_priority_for_rule(
    routing_rule,
    *,
    priority: int = 100,
    is_enabled: bool = True,
    effective_from: datetime | None = None,
    effective_until: datetime | None = None,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> tuple[PaymentProviderPriority, bool]:
    """
    Retrieve or create the priority override associated with a routing rule.

    The routing configuration is taken from the supplied routing rule.
    """
    return get_or_create_payment_provider_priority(
        routing_configuration=routing_rule.routing_configuration,
        routing_rule=routing_rule,
        defaults={
            "priority": priority,
            "is_enabled": is_enabled,
            "effective_from": effective_from,
            "effective_until": effective_until,
            "reason": reason,
            "metadata": {} if metadata is None else metadata,
        },
    )


def list_payment_provider_priorities(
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
    ordering: tuple[str, ...] | list[str] | None = None,
):
    """Return priority overrides matching the supplied filters."""
    return get_payment_provider_priorities(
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
        ordering=ordering,
    )


def get_payment_provider_priority(
    priority_id: UUID | str,
) -> PaymentProviderPriority | None:
    """Retrieve a priority override by its primary key."""
    return get_payment_provider_priority_by_id(priority_id)


def get_payment_provider_priority_for_configuration_and_rule(
    routing_configuration_id: UUID | str,
    routing_rule_id: UUID | str,
) -> PaymentProviderPriority | None:
    """Retrieve the override for a particular configuration and routing rule."""
    return get_payment_provider_priority_by_configuration_and_rule(
        routing_configuration_id,
        routing_rule_id,
    )


def get_payment_provider_priorities_for_configuration_service(
    routing_configuration_id: UUID | str,
    *,
    is_enabled: bool | None = None,
):
    """Retrieve priority overrides belonging to a routing configuration."""
    return get_payment_provider_priorities_for_configuration(
        routing_configuration_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_priorities_for_rule_service(
    routing_rule_id: UUID | str,
    *,
    is_enabled: bool | None = None,
):
    """Retrieve priority overrides associated with a routing rule."""
    return get_payment_provider_priorities_for_rule(
        routing_rule_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_priorities_for_provider_service(
    provider_id: UUID | str,
    *,
    environment: str | None = None,
    is_enabled: bool | None = None,
):
    """Retrieve priority overrides across a provider's routing configurations."""
    return get_payment_provider_priorities_for_provider(
        provider_id,
        environment=environment,
        is_enabled=is_enabled,
    )


def get_enabled_payment_provider_priorities_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
):
    """Retrieve enabled priority overrides."""
    return filter_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=True,
    )


def get_disabled_payment_provider_priorities_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
):
    """Retrieve disabled priority overrides."""
    return filter_payment_provider_priorities(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=False,
    )


def get_effective_payment_provider_priorities_service(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    environment: str | None = None,
):
    """Retrieve enabled priority overrides effective at the specified time."""
    return get_effective_payment_provider_priorities(
        at=at,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        environment=environment,
    )


def get_upcoming_payment_provider_priorities_service(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
):
    """Retrieve enabled priority overrides scheduled to become effective."""
    return get_upcoming_payment_provider_priorities(
        at=at,
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
    )


def get_expired_payment_provider_priorities_service(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
):
    """Retrieve enabled priority overrides whose effective period has ended."""
    return get_expired_payment_provider_priorities(
        at=at,
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
    )


def get_payment_provider_priorities_requiring_attention_service(
    *,
    at: datetime | None = None,
    routing_configuration_id: UUID | str | None = None,
):
    """Retrieve enabled overrides that are upcoming or expired."""
    return get_payment_provider_priorities_requiring_attention(
        at=at,
        routing_configuration_id=routing_configuration_id,
    )


def get_highest_priority_payment_provider_override_service(
    routing_configuration_id: UUID | str,
    *,
    routing_rule_id: UUID | str | None = None,
) -> PaymentProviderPriority | None:
    """Retrieve the enabled override with the highest routing precedence."""
    return get_highest_priority_payment_provider_override(
        routing_configuration_id,
        routing_rule_id=routing_rule_id,
    )


def get_lowest_priority_payment_provider_override_service(
    routing_configuration_id: UUID | str,
    *,
    routing_rule_id: UUID | str | None = None,
) -> PaymentProviderPriority | None:
    """Retrieve the enabled override with the lowest routing precedence."""
    return get_lowest_priority_payment_provider_override(
        routing_configuration_id,
        routing_rule_id=routing_rule_id,
    )


def get_payment_provider_priorities_by_priority_range_service(
    min_priority: int,
    max_priority: int,
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
):
    """Retrieve overrides within an inclusive priority range."""
    if min_priority > max_priority:
        raise ValidationError(
            "The minimum priority cannot exceed the maximum priority."
        )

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


def get_payment_provider_priority_metadata_value_service(
    key: str,
    value: Any,
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
):
    """Retrieve priority overrides matching a metadata key and value."""
    return get_payment_provider_priority_metadata_value(
        key,
        value,
        routing_configuration_id=routing_configuration_id,
        is_enabled=is_enabled,
    )


def count_payment_provider_priorities(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    is_enabled: bool | None = None,
    effective_at: datetime | None = None,
) -> int:
    """Count priority overrides matching the supplied filters."""
    return get_payment_provider_priority_count(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        effective_at=effective_at,
    )


def payment_provider_priority_exists_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    is_enabled: bool | None = None,
) -> bool:
    """Check whether a matching priority override exists."""
    return payment_provider_priority_exists(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_priority_ids_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    routing_rule_id: UUID | str | None = None,
    is_enabled: bool | None = None,
):
    """Return IDs for priority overrides matching the supplied filters."""
    return get_payment_provider_priority_ids(
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_priority_values_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    is_enabled: bool | None = None,
):
    """Return selected priority override fields without loading model instances."""
    return get_payment_provider_priority_values(
        routing_configuration_id=routing_configuration_id,
        is_enabled=is_enabled,
    )


def get_payment_provider_priority_statistics_service(
    *,
    routing_configuration_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> dict[str, int]:
    """Return aggregate priority override statistics."""
    return get_payment_provider_priority_statistics(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
    )


def _get_required_payment_provider_priority(
    priority_id: UUID | str,
) -> PaymentProviderPriority:
    """Retrieve an override or raise its model-specific DoesNotExist exception."""
    priority_override = get_payment_provider_priority_by_id(priority_id)

    if priority_override is None:
        raise PaymentProviderPriority.DoesNotExist(
            f"Payment provider priority '{priority_id}' does not exist."
        )

    return priority_override