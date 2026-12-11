from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_environment_selector import (
    count_payment_provider_environments,
    get_active_payment_provider_environments,
    get_custom_payment_provider_environments,
    get_inactive_payment_provider_environments,
    get_live_payment_provider_environments,
    get_payment_provider_environment,
    get_payment_provider_environment_by_code,
    get_payment_provider_environment_by_id,
    get_payment_provider_environment_by_name,
    get_payment_provider_environment_ids,
    get_payment_provider_environment_queryset,
    get_payment_provider_environment_types,
    get_payment_provider_environment_values,
    get_payment_provider_environments,
    get_payment_provider_environments_by_type,
    get_system_payment_provider_environments,
    get_test_payment_provider_environments,
    payment_provider_environment_exists,
    search_payment_provider_environments,
)


UPDATABLE_FIELDS = {
    "code",
    "name",
    "environment_type",
    "description",
    "is_test",
    "is_live",
    "is_active",
    "is_system",
    "display_order",
    "metadata",
}


def _normalize_environment_id(environment_id):
    """Normalize an environment identifier to UUID."""
    if isinstance(environment_id, UUID):
        return environment_id

    try:
        return UUID(str(environment_id))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError({
            "environment_id": "A valid environment UUID is required."
        })


def _get_environment(environment_id, *, for_update=False):
    """Retrieve an environment or raise a validation error."""
    normalized_id = _normalize_environment_id(environment_id)

    queryset = get_payment_provider_environment_queryset()

    if for_update:
        queryset = queryset.select_for_update()

    environment = queryset.filter(pk=normalized_id).first()

    if environment is None:
        raise ValidationError({
            "environment_id": "Payment provider environment does not exist."
        })

    return environment


def _validate_environment_data(data):
    """Validate and normalize environment attributes before persistence."""
    if not isinstance(data, dict):
        raise ValidationError({
            "data": "Environment data must be provided as a dictionary."
        })

    normalized = dict(data)

    if "code" in normalized:
        code = normalized["code"]

        if not isinstance(code, str):
            raise ValidationError({
                "code": "Environment code must be a string."
            })

        normalized["code"] = code.strip().lower()

        if not normalized["code"]:
            raise ValidationError({
                "code": "Environment code cannot be empty."
            })

    if "name" in normalized:
        name = normalized["name"]

        if not isinstance(name, str):
            raise ValidationError({
                "name": "Environment name must be a string."
            })

        normalized["name"] = name.strip()

        if not normalized["name"]:
            raise ValidationError({
                "name": "Environment name cannot be empty."
            })

    if "metadata" in normalized:
        metadata = normalized["metadata"]

        if metadata is None:
            normalized["metadata"] = {}
        elif not isinstance(metadata, dict):
            raise ValidationError({
                "metadata": "Metadata must be a JSON object."
            })

    return normalized


def _save_validated(environment):
    """Run model validation and persist an environment."""
    environment.full_clean()
    environment.save()
    return environment


@transaction.atomic
def create_payment_provider_environment(
    *,
    code,
    name,
    environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
    description="",
    is_test=True,
    is_live=False,
    is_active=True,
    is_system=False,
    display_order=0,
    metadata=None,
):
    """
    Create and return a payment provider environment.

    Model validation enforces unique identifiers, valid processing modes,
    and consistency between the environment type and its processing mode.
    """
    data = _validate_environment_data({
        "code": code,
        "name": name,
        "environment_type": environment_type,
        "description": description,
        "is_test": is_test,
        "is_live": is_live,
        "is_active": is_active,
        "is_system": is_system,
        "display_order": display_order,
        "metadata": metadata if metadata is not None else {},
    })

    environment = PaymentProviderEnvironment(**data)

    try:
        return _save_validated(environment)
    except IntegrityError as exc:
        raise ValidationError({
            "environment": "An environment with the supplied unique values already exists."
        }) from exc


@transaction.atomic
def update_payment_provider_environment(
    environment_id,
    updates=None,
    **kwargs,
):
    """
    Update an existing payment provider environment.

    Fields may be supplied through the updates dictionary or keyword
    arguments. Keyword arguments take precedence when both are supplied.
    """
    if updates is None:
        updates = {}
    elif not isinstance(updates, dict):
        raise ValidationError({
            "updates": "Updates must be provided as a dictionary."
        })

    changes = dict(updates)
    changes.update(kwargs)

    if not changes:
        raise ValidationError({
            "updates": "At least one field must be supplied for update."
        })

    unsupported_fields = set(changes) - UPDATABLE_FIELDS

    if unsupported_fields:
        raise ValidationError({
            "updates": (
                "Unsupported or immutable fields: "
                + ", ".join(sorted(unsupported_fields))
            )
        })

    changes = _validate_environment_data(changes)
    environment = _get_environment(environment_id, for_update=True)

    for field, value in changes.items():
        setattr(environment, field, value)

    try:
        return _save_validated(environment)
    except IntegrityError as exc:
        raise ValidationError({
            "environment": "The update conflicts with an existing environment."
        }) from exc


@transaction.atomic
def delete_payment_provider_environment(environment_id):
    """Delete an existing payment provider environment."""
    environment = _get_environment(environment_id, for_update=True)

    try:
        environment.delete()
    except IntegrityError as exc:
        raise ValidationError({
            "environment": "This environment cannot be deleted because it is referenced by other records."
        }) from exc

    return True


@transaction.atomic
def activate_payment_provider_environment(environment_id):
    """Activate an environment, returning it unchanged when already active."""
    environment = _get_environment(environment_id, for_update=True)

    if environment.is_active:
        return environment

    environment.is_active = True
    return _save_validated(environment)


@transaction.atomic
def deactivate_payment_provider_environment(environment_id):
    """Deactivate an environment, returning it unchanged when already inactive."""
    environment = _get_environment(environment_id, for_update=True)

    if not environment.is_active:
        return environment

    environment.is_active = False
    return _save_validated(environment)


def get_environment(environment_id, *, optimize=True):
    """Return an environment by UUID, or None when it does not exist."""
    return get_payment_provider_environment(
        environment_id,
        optimize=optimize,
    )


def get_environment_by_id(environment_id, *, optimize=True):
    """Return an environment by its UUID primary key."""
    return get_payment_provider_environment_by_id(
        environment_id,
        optimize=optimize,
    )


def get_environment_by_code(code, *, optimize=True):
    """Return an environment by its machine-readable code."""
    return get_payment_provider_environment_by_code(
        code,
        optimize=optimize,
    )


def get_environment_by_name(name, *, optimize=True):
    """Return an environment by its human-readable name."""
    return get_payment_provider_environment_by_name(
        name,
        optimize=optimize,
    )


def get_environments(
    *,
    code=None,
    name=None,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_active=None,
    is_system=None,
    display_order=None,
    min_display_order=None,
    max_display_order=None,
    search=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
    optimize=True,
):
    """Return environments matching the supplied filters."""
    return get_payment_provider_environments(
        code=code,
        name=name,
        environment_type=environment_type,
        is_test=is_test,
        is_live=is_live,
        is_active=is_active,
        is_system=is_system,
        display_order=display_order,
        min_display_order=min_display_order,
        max_display_order=max_display_order,
        search=search,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        order_by=order_by,
        limit=limit,
        optimize=optimize,
    )


def get_environments_by_type(
    environment_type,
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return environments belonging to a specific environment type."""
    return get_payment_provider_environments_by_type(
        environment_type,
        is_active=is_active,
        order_by=order_by,
        optimize=optimize,
    )


def get_active_environments(
    *,
    environment_type=None,
    is_test=None,
    is_live=None,
    order_by=None,
    optimize=True,
):
    """Return active environments, optionally filtered by processing mode."""
    return get_active_payment_provider_environments(
        environment_type=environment_type,
        is_test=is_test,
        is_live=is_live,
        order_by=order_by,
        optimize=optimize,
    )


def get_inactive_environments(
    *,
    environment_type=None,
    order_by=None,
    optimize=True,
):
    """Return inactive environments."""
    return get_inactive_payment_provider_environments(
        environment_type=environment_type,
        order_by=order_by,
        optimize=optimize,
    )


def get_test_environments(
    *,
    is_active=None,
    environment_type=None,
    order_by=None,
    optimize=True,
):
    """Return non-live payment processing environments."""
    return get_test_payment_provider_environments(
        is_active=is_active,
        environment_type=environment_type,
        order_by=order_by,
        optimize=optimize,
    )


def get_live_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return live payment processing environments."""
    return get_live_payment_provider_environments(
        is_active=is_active,
        order_by=order_by,
        optimize=optimize,
    )


def get_system_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return platform-defined system environments."""
    return get_system_payment_provider_environments(
        is_active=is_active,
        order_by=order_by,
        optimize=optimize,
    )


def get_custom_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return environments that are not platform-defined system environments."""
    return get_custom_payment_provider_environments(
        is_active=is_active,
        order_by=order_by,
        optimize=optimize,
    )


def search_environments(
    search_term,
    *,
    is_active=None,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_system=None,
    order_by=None,
    limit=None,
    optimize=True,
):
    """Search environment codes, names, and descriptions."""
    return search_payment_provider_environments(
        search_term,
        is_active=is_active,
        environment_type=environment_type,
        is_test=is_test,
        is_live=is_live,
        is_system=is_system,
        order_by=order_by,
        limit=limit,
        optimize=optimize,
    )


def environment_exists(
    *,
    environment_id=None,
    code=None,
    name=None,
    exclude_id=None,
):
    """Check whether an environment exists using the supplied identifiers."""
    return payment_provider_environment_exists(
        environment_id=environment_id,
        code=code,
        name=name,
        exclude_id=exclude_id,
    )


def count_environments(
    *,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_active=None,
    is_system=None,
):
    """Count environments matching the supplied filters."""
    return count_payment_provider_environments(
        environment_type=environment_type,
        is_test=is_test,
        is_live=is_live,
        is_active=is_active,
        is_system=is_system,
    )


def get_environment_types():
    """Return the available environment type choices."""
    return get_payment_provider_environment_types()


def get_environment_ids(
    *,
    is_active=None,
    environment_type=None,
    is_test=None,
    is_live=None,
):
    """Return UUIDs for environments matching the supplied filters."""
    return get_payment_provider_environment_ids(
        is_active=is_active,
        environment_type=environment_type,
        is_test=is_test,
        is_live=is_live,
    )


def get_environment_values(
    *,
    fields=None,
    is_active=None,
    environment_type=None,
):
    """Return selected environment fields as dictionaries."""
    return get_payment_provider_environment_values(
        fields=fields,
        is_active=is_active,
        environment_type=environment_type,
    )