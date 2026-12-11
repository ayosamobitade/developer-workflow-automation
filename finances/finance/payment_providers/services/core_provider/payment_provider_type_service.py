from collections.abc import Iterable, Mapping

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_type_selector import (
    filter_payment_provider_types,
    get_active_payment_provider_types,
    get_all_payment_provider_types,
    get_custom_payment_provider_types,
    get_inactive_payment_provider_types,
    get_payment_provider_type_by_code,
    get_payment_provider_type_by_code_or_name,
    get_payment_provider_type_by_id,
    get_payment_provider_type_by_name,
    get_payment_provider_type_by_value,
    get_payment_provider_type_choices,
    get_payment_provider_type_codes,
    get_payment_provider_type_count,
    get_payment_provider_type_ids,
    get_payment_provider_type_names,
    get_payment_provider_type_queryset,
    get_payment_provider_type_queryset_for_export,
    get_payment_provider_type_statistics,
    get_payment_provider_type_values,
    get_payment_provider_types_by_choice,
    get_payment_provider_types_by_choices,
    get_payment_provider_types_by_display_order_range,
    get_payment_provider_types_created_between,
    get_payment_provider_types_ordered_for_display,
    get_payment_provider_types_updated_since,
    get_system_payment_provider_types,
    payment_provider_type_exists,
    search_payment_provider_types,
)


PAYMENT_PROVIDER_TYPE_MUTABLE_FIELDS = frozenset(
    {
        "code",
        "name",
        "type",
        "description",
        "is_active",
        "is_system",
        "display_order",
        "metadata",
    }
)

PAYMENT_PROVIDER_TYPE_REQUIRED_FIELDS = frozenset(
    {
        "code",
        "name",
        "type",
    }
)


def _validate_provider_type_data(data: Mapping) -> dict:
    """
    Validate and normalize data supplied for a provider type.

    Only fields explicitly supported by the model are accepted. Model-level
    validation remains responsible for field constraints and uniqueness.
    """
    if not isinstance(data, Mapping):
        raise ValidationError(
            _("Provider type data must be supplied as a mapping.")
        )

    unknown_fields = set(data.keys()) - PAYMENT_PROVIDER_TYPE_MUTABLE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                field: _("This field cannot be changed through this service.")
                for field in sorted(unknown_fields)
            }
        )

    validated_data = dict(data)

    if "code" in validated_data:
        code = validated_data["code"]

        if not isinstance(code, str):
            raise ValidationError(
                {"code": _("Provider type code must be a string.")}
            )

        validated_data["code"] = code.strip().upper()

        if not validated_data["code"]:
            raise ValidationError(
                {"code": _("Provider type code cannot be empty.")}
            )

    if "name" in validated_data:
        name = validated_data["name"]

        if not isinstance(name, str):
            raise ValidationError(
                {"name": _("Provider type name must be a string.")}
            )

        validated_data["name"] = name.strip()

        if not validated_data["name"]:
            raise ValidationError(
                {"name": _("Provider type name cannot be empty.")}
            )

    if "type" in validated_data:
        type_value = validated_data["type"]
        allowed_values = PaymentProviderType.TypeChoices.values

        if type_value not in allowed_values:
            raise ValidationError(
                {
                    "type": _(
                        "Select a valid payment provider type classification."
                    )
                }
            )

    if "description" in validated_data:
        description = validated_data["description"]

        if description is None:
            validated_data["description"] = ""
        elif not isinstance(description, str):
            raise ValidationError(
                {"description": _("Description must be a string.")}
            )

    for field in ("is_active", "is_system"):
        if field in validated_data and not isinstance(
            validated_data[field], bool
        ):
            raise ValidationError(
                {field: _("This field must be a boolean value.")}
            )

    if "display_order" in validated_data:
        display_order = validated_data["display_order"]

        if (
            isinstance(display_order, bool)
            or not isinstance(display_order, int)
            or display_order < 0
        ):
            raise ValidationError(
                {
                    "display_order": _(
                        "Display order must be a non-negative integer."
                    )
                }
            )

    if "metadata" in validated_data:
        metadata = validated_data["metadata"]

        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": _("Metadata must be a dictionary.")}
            )

    return validated_data


def _validate_provider_type_instance(
    provider_type: PaymentProviderType,
) -> PaymentProviderType:
    """Run Django model validation and return the validated instance."""
    if not isinstance(provider_type, PaymentProviderType):
        raise ValidationError(
            _("A valid payment provider type instance is required.")
        )

    provider_type.full_clean()
    return provider_type


def _get_provider_type_or_raise(
    identifier,
    *,
    lookup_field: str = "id",
    include_inactive: bool = True,
) -> PaymentProviderType:
    """Retrieve a provider type or raise a field-specific validation error."""
    lookup_functions = {
        "id": get_payment_provider_type_by_id,
        "code": get_payment_provider_type_by_code,
        "name": get_payment_provider_type_by_name,
        "type": get_payment_provider_type_by_value,
    }

    lookup_function = lookup_functions.get(lookup_field)

    if lookup_function is None:
        raise ValueError(
            f"Unsupported payment provider type lookup field: {lookup_field}"
        )

    provider_type = lookup_function(
        identifier,
        include_inactive=include_inactive,
    )

    if provider_type is None:
        raise ValidationError(
            {
                lookup_field: _(
                    "The requested payment provider type does not exist."
                )
            }
        )

    return provider_type


@transaction.atomic
def create_payment_provider_type(**data) -> PaymentProviderType:
    """
    Create a payment provider type after validating its supplied fields.

    The model normalizes the code and name during persistence. Full model
    validation is performed before the record is saved.
    """
    validated_data = _validate_provider_type_data(data)

    missing_fields = PAYMENT_PROVIDER_TYPE_REQUIRED_FIELDS - set(
        validated_data
    )

    if missing_fields:
        raise ValidationError(
            {
                field: _("This field is required.")
                for field in sorted(missing_fields)
            }
        )

    provider_type = PaymentProviderType(**validated_data)
    _validate_provider_type_instance(provider_type)
    provider_type.save()

    return provider_type


@transaction.atomic
def update_payment_provider_type(
    provider_type: PaymentProviderType,
    **data,
) -> PaymentProviderType:
    """
    Update a provider type using only explicitly supplied mutable fields.

    System-defined records may be updated, but their classification and
    identity fields are protected from modification.
    """
    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )
    validated_data = _validate_provider_type_data(data)

    if not validated_data:
        return provider_type

    protected_fields = {"code", "name", "type"}

    if provider_type.is_system:
        protected_changes = protected_fields.intersection(validated_data)

        for field in protected_changes:
            current_value = getattr(provider_type, field)
            new_value = validated_data[field]

            if field == "code" and isinstance(new_value, str):
                new_value = new_value.strip().upper()
            elif field == "name" and isinstance(new_value, str):
                new_value = new_value.strip()

            if current_value != new_value:
                raise ValidationError(
                    {
                        field: _(
                            "The identity and classification of a "
                            "system-defined provider type cannot be changed."
                        )
                    }
                )

    for field, value in validated_data.items():
        setattr(provider_type, field, value)

    _validate_provider_type_instance(provider_type)
    provider_type.save()

    return provider_type


@transaction.atomic
def update_payment_provider_type_fields(
    provider_type: PaymentProviderType,
    fields: Mapping,
) -> PaymentProviderType:
    """
    Update a provider type from a mapping of explicitly supplied fields.

    This is a convenience wrapper around the standard update operation.
    """
    if not isinstance(fields, Mapping):
        raise ValidationError(
            _("Provider type update fields must be supplied as a mapping.")
        )

    return update_payment_provider_type(provider_type, **dict(fields))


@transaction.atomic
def delete_payment_provider_type(
    provider_type: PaymentProviderType,
) -> bool:
    """
    Delete a custom provider type.

    System-defined provider types are protected from deletion.
    """
    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    if provider_type.is_system:
        raise ValidationError(
            _("System-defined payment provider types cannot be deleted.")
        )

    provider_type.delete()
    return True


@transaction.atomic
def activate_payment_provider_type(
    provider_type: PaymentProviderType,
) -> PaymentProviderType:
    """Activate a payment provider type."""
    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    if provider_type.is_active:
        return provider_type

    provider_type.is_active = True
    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["is_active", "updated_at"])

    return provider_type


@transaction.atomic
def deactivate_payment_provider_type(
    provider_type: PaymentProviderType,
) -> PaymentProviderType:
    """Deactivate a payment provider type."""
    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    if provider_type.is_system:
        raise ValidationError(
            _("System-defined payment provider types cannot be deactivated.")
        )

    if not provider_type.is_active:
        return provider_type

    provider_type.is_active = False
    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["is_active", "updated_at"])

    return provider_type


@transaction.atomic
def set_payment_provider_type_system_status(
    provider_type: PaymentProviderType,
    is_system: bool,
) -> PaymentProviderType:
    """Set whether a provider type is classified as system-defined."""
    if not isinstance(is_system, bool):
        raise ValidationError(
            {"is_system": _("System status must be a boolean value.")}
        )

    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    provider_type.is_system = is_system
    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["is_system", "updated_at"])

    return provider_type


@transaction.atomic
def update_payment_provider_type_metadata(
    provider_type: PaymentProviderType,
    metadata: Mapping,
    *,
    replace: bool = False,
) -> PaymentProviderType:
    """
    Merge metadata into a provider type or replace its metadata completely.

    By default, existing metadata keys not present in the supplied mapping
    are retained.
    """
    if not isinstance(metadata, Mapping):
        raise ValidationError(
            {"metadata": _("Metadata must be supplied as a mapping.")}
        )

    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    if not isinstance(replace, bool):
        raise ValidationError(
            {"replace": _("Replace must be a boolean value.")}
        )

    if replace:
        updated_metadata = dict(metadata)
    else:
        updated_metadata = {
            **provider_type.metadata,
            **dict(metadata),
        }

    provider_type.metadata = updated_metadata
    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["metadata", "updated_at"])

    return provider_type


@transaction.atomic
def remove_payment_provider_type_metadata_keys(
    provider_type: PaymentProviderType,
    keys: Iterable[str],
) -> PaymentProviderType:
    """Remove selected keys from a provider type's metadata."""
    if isinstance(keys, str):
        raise ValidationError(
            {"keys": _("Metadata keys must be supplied as an iterable.")}
        )

    try:
        keys = set(keys)
    except TypeError as exc:
        raise ValidationError(
            {"keys": _("Metadata keys must be supplied as an iterable.")}
        ) from exc

    if any(not isinstance(key, str) or not key for key in keys):
        raise ValidationError(
            {"keys": _("Every metadata key must be a non-empty string.")}
        )

    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )

    updated_metadata = dict(provider_type.metadata)

    for key in keys:
        updated_metadata.pop(key, None)

    provider_type.metadata = updated_metadata
    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["metadata", "updated_at"])

    return provider_type


@transaction.atomic
def clear_payment_provider_type_metadata(
    provider_type: PaymentProviderType,
) -> PaymentProviderType:
    """Remove all metadata from a provider type."""
    return update_payment_provider_type_metadata(
        provider_type,
        {},
        replace=True,
    )


@transaction.atomic
def update_payment_provider_type_display_order(
    provider_type: PaymentProviderType,
    display_order: int,
) -> PaymentProviderType:
    """Change the configured display order of a provider type."""
    validated_data = _validate_provider_type_data(
        {"display_order": display_order}
    )

    provider_type = _get_provider_type_or_raise(
        provider_type.pk,
        lookup_field="id",
        include_inactive=True,
    )
    provider_type.display_order = validated_data["display_order"]

    _validate_provider_type_instance(provider_type)
    provider_type.save(update_fields=["display_order", "updated_at"])

    return provider_type


@transaction.atomic
def bulk_activate_payment_provider_types(
    provider_types: Iterable[PaymentProviderType],
) -> int:
    """Activate multiple provider types atomically."""
    return _bulk_update_payment_provider_type_active_state(
        provider_types,
        is_active=True,
    )


@transaction.atomic
def bulk_deactivate_payment_provider_types(
    provider_types: Iterable[PaymentProviderType],
) -> int:
    """
    Deactivate multiple custom provider types atomically.

    The operation fails without persisting changes if any selected record is
    system-defined.
    """
    return _bulk_update_payment_provider_type_active_state(
        provider_types,
        is_active=False,
    )


def _bulk_update_payment_provider_type_active_state(
    provider_types: Iterable[PaymentProviderType],
    *,
    is_active: bool,
) -> int:
    """Lock, validate, and update the active state of selected records."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": _("Active state must be a boolean value.")}
        )

    if isinstance(provider_types, (str, bytes)):
        raise ValidationError(
            _("Provider types must be supplied as an iterable of instances.")
        )

    try:
        supplied_ids = {
            provider_type.pk
            for provider_type in provider_types
            if isinstance(provider_type, PaymentProviderType)
        }
    except TypeError as exc:
        raise ValidationError(
            _("Provider types must be supplied as an iterable of instances.")
        ) from exc

    if not supplied_ids:
        return 0

    provider_types_by_id = {
        provider_type.pk: provider_type
        for provider_type in PaymentProviderType.objects.select_for_update()
        .filter(pk__in=supplied_ids)
    }

    if len(provider_types_by_id) != len(supplied_ids):
        raise ValidationError(
            _("One or more selected payment provider types no longer exist.")
        )

    selected_types = list(provider_types_by_id.values())

    if not is_active:
        protected_types = [
            provider_type
            for provider_type in selected_types
            if provider_type.is_system
        ]

        if protected_types:
            raise ValidationError(
                _(
                    "System-defined payment provider types cannot be "
                    "deactivated."
                )
            )

    changed_types = [
        provider_type
        for provider_type in selected_types
        if provider_type.is_active != is_active
    ]

    if not changed_types:
        return 0

    for provider_type in changed_types:
        provider_type.is_active = is_active
        _validate_provider_type_instance(provider_type)

    PaymentProviderType.objects.bulk_update(
        changed_types,
        fields=["is_active", "updated_at"],
    )

    return len(changed_types)


def get_payment_provider_type_service_data(
    provider_type: PaymentProviderType,
) -> dict:
    """Return a serializable representation of a provider type."""
    if not isinstance(provider_type, PaymentProviderType):
        raise ValidationError(
            _("A valid payment provider type instance is required.")
        )

    return {
        "id": str(provider_type.pk),
        "code": provider_type.code,
        "name": provider_type.name,
        "description": provider_type.description,
        "type": provider_type.type,
        "type_display": provider_type.get_type_display(),
        "is_active": provider_type.is_active,
        "is_system": provider_type.is_system,
        "display_order": provider_type.display_order,
        "metadata": dict(provider_type.metadata),
        "created_at": provider_type.created_at,
        "updated_at": provider_type.updated_at,
    }


def get_payment_provider_type_by_id_or_raise(
    type_id,
    *,
    include_inactive: bool = True,
) -> PaymentProviderType:
    """Retrieve a provider type by UUID or raise ValidationError."""
    return _get_provider_type_or_raise(
        type_id,
        lookup_field="id",
        include_inactive=include_inactive,
    )


def get_payment_provider_type_by_code_or_raise(
    code: str,
    *,
    include_inactive: bool = True,
) -> PaymentProviderType:
    """Retrieve a provider type by code or raise ValidationError."""
    return _get_provider_type_or_raise(
        code,
        lookup_field="code",
        include_inactive=include_inactive,
    )


def get_payment_provider_type_by_name_or_raise(
    name: str,
    *,
    include_inactive: bool = True,
) -> PaymentProviderType:
    """Retrieve a provider type by name or raise ValidationError."""
    return _get_provider_type_or_raise(
        name,
        lookup_field="name",
        include_inactive=include_inactive,
    )


def get_payment_provider_type_by_value_or_raise(
    type_value: str,
    *,
    include_inactive: bool = True,
) -> PaymentProviderType:
    """Retrieve a provider type by classification value or raise."""
    return _get_provider_type_or_raise(
        type_value,
        lookup_field="type",
        include_inactive=include_inactive,
    )


def validate_payment_provider_type_data(**data) -> dict:
    """
    Validate provider type data without creating or updating a database row.

    Required fields are not enforced here, allowing callers to validate
    partial update payloads.
    """
    validated_data = _validate_provider_type_data(data)
    candidate = PaymentProviderType(**validated_data)
    candidate.full_clean(validate_unique=False, validate_constraints=False)

    return validated_data


def validate_payment_provider_type_instance(
    provider_type: PaymentProviderType,
) -> bool:
    """Validate a provider type instance without persisting changes."""
    _validate_provider_type_instance(provider_type)
    return True


def get_payment_provider_types_for_management(
    *,
    include_inactive: bool = True,
):
    """Return provider types for administrative management."""
    return get_all_payment_provider_types(
        include_inactive=include_inactive
    )


def get_payment_provider_types_for_assignment():
    """Return active provider types available for assignment."""
    return get_active_payment_provider_types()


def get_payment_provider_types_for_selection(
    *,
    include_inactive: bool = False,
) -> list[dict]:
    """Return provider type data suitable for selection interfaces."""
    return [
        {
            "id": str(provider_type.pk),
            "code": provider_type.code,
            "name": provider_type.name,
            "type": provider_type.type,
            "type_display": provider_type.get_type_display(),
        }
        for provider_type in get_payment_provider_types_ordered_for_display(
            include_inactive=include_inactive
        )
    ]


def get_payment_provider_types_for_export(
    *,
    include_inactive: bool = False,
):
    """Return provider types in export order."""
    return get_payment_provider_type_queryset_for_export(
        include_inactive=include_inactive
    )


def get_payment_provider_type_statistics_data(
    *,
    include_inactive: bool = False,
) -> dict:
    """Return aggregate provider type statistics."""
    return get_payment_provider_type_statistics(
        include_inactive=include_inactive
    )


def get_payment_provider_types_by_system_status(
    *,
    is_system: bool,
    include_inactive: bool = False,
):
    """Return provider types filtered by system/custom classification."""
    if not isinstance(is_system, bool):
        raise ValidationError(
            {"is_system": _("System status must be a boolean value.")}
        )

    if is_system:
        return get_system_payment_provider_types(
            include_inactive=include_inactive
        )

    return get_custom_payment_provider_types(
        include_inactive=include_inactive
    )


def get_payment_provider_types_by_active_status(
    *,
    is_active: bool,
):
    """Return provider types filtered by active state."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": _("Active state must be a boolean value.")}
        )

    if is_active:
        return get_active_payment_provider_types()

    return get_inactive_payment_provider_types()


def get_payment_provider_types_by_classification(
    type_value: str,
    *,
    include_inactive: bool = False,
):
    """Return provider types matching one classification choice."""
    return get_payment_provider_types_by_choice(
        type_value,
        include_inactive=include_inactive,
    )


def get_payment_provider_types_by_classifications(
    type_values: Iterable[str],
    *,
    include_inactive: bool = False,
):
    """Return provider types matching any supplied classification choices."""
    return get_payment_provider_types_by_choices(
        type_values,
        include_inactive=include_inactive,
    )


def get_payment_provider_types_by_display_order(
    minimum: int,
    maximum: int,
    *,
    include_inactive: bool = False,
):
    """Return provider types within an inclusive display-order range."""
    if (
        isinstance(minimum, bool)
        or isinstance(maximum, bool)
        or not isinstance(minimum, int)
        or not isinstance(maximum, int)
        or minimum < 0
        or maximum < 0
        or minimum > maximum
    ):
        raise ValidationError(
            {
                "display_order": _(
                    "Display-order bounds must be non-negative integers, "
                    "and the minimum cannot exceed the maximum."
                )
            }
        )

    return get_payment_provider_types_by_display_order_range(
        minimum,
        maximum,
        include_inactive=include_inactive,
    )


def get_payment_provider_types_created_in_period(
    start_date,
    end_date,
    *,
    include_inactive: bool = False,
):
    """Return provider types created within an inclusive datetime period."""
    if start_date is None or end_date is None or start_date > end_date:
        raise ValidationError(
            _("A valid creation date range is required.")
        )

    return get_payment_provider_types_created_between(
        start_date,
        end_date,
        include_inactive=include_inactive,
    )


def get_payment_provider_types_modified_since(
    timestamp=None,
    *,
    include_inactive: bool = False,
):
    """Return provider types updated since the supplied timestamp."""
    return get_payment_provider_types_updated_since(
        timestamp,
        include_inactive=include_inactive,
    )


def search_payment_provider_types_for_management(
    search_term: str,
    *,
    include_inactive: bool = False,
    is_system: bool | None = None,
):
    """Search provider types using their code, name, and description."""
    return search_payment_provider_types(
        search_term,
        include_inactive=include_inactive,
        is_system=is_system,
    )


def filter_payment_provider_types_for_management(**filters):
    """Apply the selector's supported provider type filters."""
    return filter_payment_provider_types(**filters)


def get_payment_provider_type_by_identifier(
    identifier: str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderType | None:
    """Resolve a provider type by code first, then by exact name."""
    return get_payment_provider_type_by_code_or_name(
        identifier,
        include_inactive=include_inactive,
    )


def get_payment_provider_type_choices_for_selection(
    *,
    include_inactive: bool = False,
) -> list[tuple[str, str]]:
    """Return classification and display-name pairs for selection fields."""
    return get_payment_provider_type_choices(
        include_inactive=include_inactive
    )


def get_payment_provider_type_codes_for_selection(
    *,
    include_inactive: bool = False,
) -> list[str]:
    """Return provider type codes for selection interfaces."""
    return get_payment_provider_type_codes(
        include_inactive=include_inactive
    )


def get_payment_provider_type_names_for_selection(
    *,
    include_inactive: bool = False,
) -> list[str]:
    """Return provider type names for selection interfaces."""
    return get_payment_provider_type_names(
        include_inactive=include_inactive
    )


def get_payment_provider_type_values_for_selection(
    *,
    include_inactive: bool = False,
) -> list[str]:
    """Return provider type classification values for selection interfaces."""
    return get_payment_provider_type_values(
        include_inactive=include_inactive
    )


def get_payment_provider_type_ids_for_selection(
    *,
    include_inactive: bool = False,
) -> list:
    """Return provider type UUIDs for selection interfaces."""
    return get_payment_provider_type_ids(
        include_inactive=include_inactive
    )


def get_payment_provider_type_count_for_management(
    *,
    include_inactive: bool = False,
    is_system: bool | None = None,
) -> int:
    """Return the number of provider types matching management filters."""
    return get_payment_provider_type_count(
        include_inactive=include_inactive,
        is_system=is_system,
    )


def payment_provider_type_exists_by_identifier(
    *,
    type_id=None,
    code: str | None = None,
    name: str | None = None,
    type: str | None = None,
) -> bool:
    """Check whether a provider type exists using supplied identifiers."""
    return payment_provider_type_exists(
        type_id=type_id,
        code=code,
        name=name,
        type=type,
    )


def payment_provider_type_code_exists(code: str) -> bool:
    """Check whether a provider type code is already registered."""
    if not isinstance(code, str) or not code.strip():
        return False

    return payment_provider_type_exists(code=code.strip())


def payment_provider_type_name_exists(name: str) -> bool:
    """Check whether a provider type name is already registered."""
    if not isinstance(name, str) or not name.strip():
        return False

    return payment_provider_type_exists(name=name.strip())


def payment_provider_type_value_exists(type_value: str) -> bool:
    """Check whether a provider type classification is already registered."""
    if not type_value:
        return False

    return payment_provider_type_exists(type=type_value)


def get_payment_provider_type_queryset_for_service():
    """Expose the base provider type queryset to internal service consumers."""
    return get_payment_provider_type_queryset()


def get_payment_provider_type_or_none(
    identifier,
    *,
    lookup_field: str = "id",
    include_inactive: bool = False,
) -> PaymentProviderType | None:
    """Retrieve a provider type without raising when it does not exist."""
    lookup_functions = {
        "id": get_payment_provider_type_by_id,
        "code": get_payment_provider_type_by_code,
        "name": get_payment_provider_type_by_name,
        "type": get_payment_provider_type_by_value,
    }

    lookup_function = lookup_functions.get(lookup_field)

    if lookup_function is None:
        raise ValueError(
            f"Unsupported payment provider type lookup field: {lookup_field}"
        )

    return lookup_function(
        identifier,
        include_inactive=include_inactive,
    )