from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_routing_configuration_selector import (
    count_payment_provider_routing_configurations,
    get_disabled_payment_provider_routing_configurations,
    get_enabled_payment_provider_routing_configurations,
    get_failover_enabled_payment_provider_routing_configurations,
    get_health_based_payment_provider_routing_configurations,
    get_payment_provider_routing_configuration,
    get_payment_provider_routing_configuration_by_provider_and_environment,
    get_payment_provider_routing_configuration_ids,
    get_payment_provider_routing_configuration_queryset,
    get_payment_provider_routing_configuration_values,
    get_payment_provider_routing_configuration_values_list,
    get_payment_provider_routing_configurations,
    get_payment_provider_routing_configurations_by_environment,
    get_payment_provider_routing_configurations_by_provider,
    get_payment_provider_routing_configurations_by_strategy,
    get_weighted_payment_provider_routing_configurations,
    payment_provider_routing_configuration_exists,
    payment_provider_routing_configuration_exists_for_provider,
    search_payment_provider_routing_configurations,
)


MODEL = PaymentProviderRoutingConfiguration

CREATABLE_FIELDS = {
    "provider",
    "provider_id",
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
    "metadata",
}

UPDATABLE_FIELDS = CREATABLE_FIELDS - {"provider_id"}

IMMUTABLE_FIELDS = {
    "id",
    "created_at",
    "updated_at",
}

BOOLEAN_FIELDS = {
    "is_enabled",
    "is_failover_enabled",
}

INTEGER_FIELDS = {
    "priority",
    "weight",
    "request_timeout_seconds",
    "max_retry_attempts",
    "retry_delay_seconds",
    "min_health_score",
}


def _normalize_uuid(value, field_name="id"):
    """Normalize a UUID value or raise a field-specific validation error."""
    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            {field_name: "A valid UUID is required."}
        ) from None


def _validate_data(data, allowed_fields, *, partial=False):
    """Validate service input fields and return a normalized data dictionary."""
    if not isinstance(data, dict):
        raise ValidationError(
            {"data": "Configuration data must be a dictionary."}
        )

    unknown_fields = set(data) - allowed_fields
    immutable_fields = set(data) & IMMUTABLE_FIELDS

    errors = {}

    if unknown_fields:
        errors["unknown_fields"] = (
            "Unsupported configuration fields: "
            + ", ".join(sorted(unknown_fields))
        )

    if immutable_fields:
        errors["immutable_fields"] = (
            "The following fields cannot be changed: "
            + ", ".join(sorted(immutable_fields))
        )

    if errors:
        raise ValidationError(errors)

    normalized = dict(data)

    for field_name in BOOLEAN_FIELDS & normalized.keys():
        if not isinstance(normalized[field_name], bool):
            raise ValidationError(
                {field_name: "A boolean value is required."}
            )

    for field_name in INTEGER_FIELDS & normalized.keys():
        value = normalized[field_name]

        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError(
                {field_name: "An integer value is required."}
            )

        if value < 0:
            raise ValidationError(
                {field_name: "A non-negative integer is required."}
            )

    if "metadata" in normalized:
        metadata = normalized["metadata"]

        if metadata is None:
            normalized["metadata"] = {}
        elif not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

    if not partial and "provider" not in normalized and "provider_id" not in normalized:
        raise ValidationError(
            {"provider": "A payment provider is required."}
        )

    return normalized


def _get_configuration_or_raise(configuration_id, *, for_update=False):
    """Retrieve a configuration or raise ValidationError."""
    normalized_id = _normalize_uuid(configuration_id, "configuration_id")

    if for_update:
        configuration = (
            MODEL.objects.select_for_update()
            .select_related("provider")
            .filter(pk=normalized_id)
            .first()
        )
    else:
        configuration = get_payment_provider_routing_configuration(
            normalized_id
        )

    if configuration is None:
        raise ValidationError(
            {"configuration_id": "Payment provider routing configuration not found."}
        )

    return configuration


def _save_configuration(configuration, *, update_fields=None):
    """Validate and persist a configuration."""
    configuration.full_clean()

    if update_fields is None:
        configuration.save()
        return configuration

    fields = set(update_fields)
    fields.add("updated_at")
    configuration.save(update_fields=fields)
    return configuration


def _handle_integrity_error(error):
    """Translate database integrity errors into a service validation error."""
    raise ValidationError(
        {
            "configuration": (
                "The routing configuration could not be saved because it "
                "conflicts with an existing configuration or database constraint."
            )
        }
    ) from error


@transaction.atomic
def create_payment_provider_routing_configuration(**data):
    """
    Create a payment provider routing configuration.

    The provider and environment combination must be unique. Model validation
    and database constraints are both enforced.
    """
    normalized_data = _validate_data(data, CREATABLE_FIELDS)

    if "provider_id" in normalized_data:
        provider_id = _normalize_uuid(
            normalized_data.pop("provider_id"),
            "provider_id",
        )
        normalized_data["provider_id"] = provider_id

    configuration = MODEL(**normalized_data)

    try:
        return _save_configuration(configuration)
    except IntegrityError as error:
        _handle_integrity_error(error)


@transaction.atomic
def update_payment_provider_routing_configuration(
    configuration_id,
    **data,
):
    """
    Update an existing routing configuration.

    Only explicitly supplied mutable fields are changed. The configuration
    row is locked during the operation to prevent concurrent lost updates.
    """
    normalized_data = _validate_data(
        data,
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if not normalized_data:
        return configuration

    for field_name, value in normalized_data.items():
        setattr(configuration, field_name, value)

    try:
        return _save_configuration(
            configuration,
            update_fields=set(normalized_data),
        )
    except IntegrityError as error:
        _handle_integrity_error(error)


@transaction.atomic
def delete_payment_provider_routing_configuration(configuration_id):
    """Delete a routing configuration and return whether it was deleted."""
    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.delete()
    return True


def get_payment_provider_routing_configuration_detail(configuration_id):
    """Retrieve a routing configuration by UUID."""
    return get_payment_provider_routing_configuration(configuration_id)


def get_payment_provider_routing_configuration_for_provider(
    provider_id,
    environment,
):
    """Retrieve a provider's routing configuration for one environment."""
    return get_payment_provider_routing_configuration_by_provider_and_environment(
        provider_id,
        environment,
    )


def list_payment_provider_routing_configurations(**filters):
    """Return routing configurations matching the supplied filters."""
    return get_payment_provider_routing_configurations(**filters)


def list_payment_provider_routing_configurations_by_provider(
    provider_id,
    *,
    order_by=None,
):
    """Return all routing configurations belonging to a provider."""
    return get_payment_provider_routing_configurations_by_provider(
        provider_id,
        order_by=order_by,
    )


def list_payment_provider_routing_configurations_by_environment(
    environment,
    *,
    is_enabled=None,
    order_by=None,
):
    """Return configurations for a valid processing environment."""
    return get_payment_provider_routing_configurations_by_environment(
        environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def list_payment_provider_routing_configurations_by_strategy(
    routing_strategy,
    *,
    environment=None,
    is_enabled=None,
    order_by=None,
):
    """Return configurations using a specified routing strategy."""
    return get_payment_provider_routing_configurations_by_strategy(
        routing_strategy,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def list_enabled_payment_provider_routing_configurations(
    *,
    environment=None,
    routing_strategy=None,
    order_by=None,
):
    """Return enabled configurations, optionally filtered by environment and strategy."""
    return get_enabled_payment_provider_routing_configurations(
        environment=environment,
        routing_strategy=routing_strategy,
        order_by=order_by,
    )


def list_disabled_payment_provider_routing_configurations(
    *,
    environment=None,
    order_by=None,
):
    """Return disabled routing configurations."""
    return get_disabled_payment_provider_routing_configurations(
        environment=environment,
        order_by=order_by,
    )


def list_failover_enabled_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations that permit failover routing."""
    return get_failover_enabled_payment_provider_routing_configurations(
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def list_weighted_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations using weighted routing."""
    return get_weighted_payment_provider_routing_configurations(
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def list_health_based_payment_provider_routing_configurations(
    *,
    environment=None,
    is_enabled=True,
    order_by=None,
):
    """Return configurations using health-based routing."""
    return get_health_based_payment_provider_routing_configurations(
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def search_payment_provider_routing_configuration_records(
    search_term,
    *,
    environment=None,
    is_enabled=None,
    order_by=None,
    limit=None,
):
    """Search configurations by provider details and routing values."""
    return search_payment_provider_routing_configurations(
        search_term,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
        limit=limit,
    )


def get_payment_provider_routing_configuration_queryset_for_service(
    **filters,
):
    """Return the optimized configuration queryset for service consumers."""
    return get_payment_provider_routing_configuration_queryset(**filters)


def payment_provider_routing_configuration_is_existing(configuration_id):
    """Return whether a configuration exists for the supplied UUID."""
    return payment_provider_routing_configuration_exists(configuration_id)


def payment_provider_routing_configuration_exists_for_provider_environment(
    provider_id,
    environment,
):
    """Return whether a provider has a configuration for an environment."""
    return payment_provider_routing_configuration_exists_for_provider(
        provider_id,
        environment,
    )


def count_matching_payment_provider_routing_configurations(**filters):
    """Count configurations matching the supplied filters."""
    return count_payment_provider_routing_configurations(**filters)


def get_matching_payment_provider_routing_configuration_ids(**filters):
    """Return UUIDs for configurations matching the supplied filters."""
    return get_payment_provider_routing_configuration_ids(**filters)


def get_payment_provider_routing_configuration_field_values(
    fields,
    **filters,
):
    """Return dictionaries containing selected configuration fields."""
    return get_payment_provider_routing_configuration_values(
        fields,
        **filters,
    )


def get_payment_provider_routing_configuration_field_values_list(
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
    """Return a values list for one configuration field."""
    return get_payment_provider_routing_configuration_values_list(
        field,
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        flat=flat,
        order_by=order_by,
        limit=limit,
    )


@transaction.atomic
def enable_payment_provider_routing_configuration(configuration_id):
    """Enable a routing configuration."""
    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if configuration.is_enabled:
        return configuration

    configuration.is_enabled = True
    return _save_configuration(
        configuration,
        update_fields={"is_enabled"},
    )


@transaction.atomic
def disable_payment_provider_routing_configuration(configuration_id):
    """Disable a routing configuration."""
    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if not configuration.is_enabled:
        return configuration

    configuration.is_enabled = False
    return _save_configuration(
        configuration,
        update_fields={"is_enabled"},
    )


@transaction.atomic
def enable_payment_provider_routing_failover(configuration_id):
    """Allow failover routing for a configuration."""
    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if configuration.is_failover_enabled:
        return configuration

    configuration.is_failover_enabled = True
    return _save_configuration(
        configuration,
        update_fields={"is_failover_enabled"},
    )


@transaction.atomic
def disable_payment_provider_routing_failover(configuration_id):
    """Prevent failover routing for a configuration."""
    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if not configuration.is_failover_enabled:
        return configuration

    configuration.is_failover_enabled = False
    return _save_configuration(
        configuration,
        update_fields={"is_failover_enabled"},
    )


@transaction.atomic
def change_payment_provider_routing_strategy(
    configuration_id,
    routing_strategy,
):
    """Change the routing strategy used by a configuration."""
    normalized_data = _validate_data(
        {"routing_strategy": routing_strategy},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.routing_strategy = normalized_data["routing_strategy"]

    return _save_configuration(
        configuration,
        update_fields={"routing_strategy"},
    )


@transaction.atomic
def update_payment_provider_routing_priority(
    configuration_id,
    priority,
):
    """Update the priority assigned to a routing configuration."""
    normalized_data = _validate_data(
        {"priority": priority},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.priority = normalized_data["priority"]

    return _save_configuration(
        configuration,
        update_fields={"priority"},
    )


@transaction.atomic
def update_payment_provider_routing_weight(
    configuration_id,
    weight,
):
    """Update the weight used by weighted routing."""
    normalized_data = _validate_data(
        {"weight": weight},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.weight = normalized_data["weight"]

    return _save_configuration(
        configuration,
        update_fields={"weight"},
    )


@transaction.atomic
def update_payment_provider_routing_request_timeout(
    configuration_id,
    request_timeout_seconds,
):
    """Update the maximum provider request timeout."""
    normalized_data = _validate_data(
        {"request_timeout_seconds": request_timeout_seconds},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.request_timeout_seconds = normalized_data[
        "request_timeout_seconds"
    ]

    return _save_configuration(
        configuration,
        update_fields={"request_timeout_seconds"},
    )


@transaction.atomic
def update_payment_provider_routing_retry_configuration(
    configuration_id,
    *,
    max_retry_attempts=None,
    retry_delay_seconds=None,
):
    """Update retry attempts and delay without changing unspecified values."""
    data = {}

    if max_retry_attempts is not None:
        data["max_retry_attempts"] = max_retry_attempts

    if retry_delay_seconds is not None:
        data["retry_delay_seconds"] = retry_delay_seconds

    normalized_data = _validate_data(
        data,
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    if not normalized_data:
        return configuration

    for field_name, value in normalized_data.items():
        setattr(configuration, field_name, value)

    return _save_configuration(
        configuration,
        update_fields=set(normalized_data),
    )


@transaction.atomic
def update_payment_provider_routing_minimum_health_score(
    configuration_id,
    min_health_score,
):
    """Update the minimum health score required for routing eligibility."""
    normalized_data = _validate_data(
        {"min_health_score": min_health_score},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.min_health_score = normalized_data["min_health_score"]

    return _save_configuration(
        configuration,
        update_fields={"min_health_score"},
    )


@transaction.atomic
def replace_payment_provider_routing_configuration_metadata(
    configuration_id,
    metadata,
):
    """Replace all metadata on a routing configuration."""
    normalized_data = _validate_data(
        {"metadata": metadata},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )
    configuration.metadata = normalized_data["metadata"]

    return _save_configuration(
        configuration,
        update_fields={"metadata"},
    )


@transaction.atomic
def merge_payment_provider_routing_configuration_metadata(
    configuration_id,
    metadata,
):
    """Merge metadata keys into the existing configuration metadata."""
    normalized_data = _validate_data(
        {"metadata": metadata},
        UPDATABLE_FIELDS,
        partial=True,
    )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    merged_metadata = dict(configuration.metadata or {})
    merged_metadata.update(normalized_data["metadata"])
    configuration.metadata = merged_metadata

    return _save_configuration(
        configuration,
        update_fields={"metadata"},
    )


@transaction.atomic
def remove_payment_provider_routing_configuration_metadata_keys(
    configuration_id,
    keys,
):
    """Remove selected keys from configuration metadata."""
    if isinstance(keys, str):
        keys = [keys]

    if not isinstance(keys, (list, tuple, set)):
        raise ValidationError(
            {"keys": "Metadata keys must be supplied as a string or collection."}
        )

    if any(not isinstance(key, str) or not key for key in keys):
        raise ValidationError(
            {"keys": "Every metadata key must be a non-empty string."}
        )

    configuration = _get_configuration_or_raise(
        configuration_id,
        for_update=True,
    )

    metadata = dict(configuration.metadata or {})
    changed = False

    for key in keys:
        if key in metadata:
            metadata.pop(key)
            changed = True

    if not changed:
        return configuration

    configuration.metadata = metadata
    return _save_configuration(
        configuration,
        update_fields={"metadata"},
    )