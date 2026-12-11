from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_status_selector import (
    filter_payment_provider_statuses,
    get_active_payment_provider_statuses,
    get_all_payment_provider_statuses,
    get_available_payment_provider_statuses,
    get_custom_payment_provider_statuses,
    get_inactive_payment_provider_statuses,
    get_non_terminal_payment_provider_statuses,
    get_payment_provider_status_by_code,
    get_payment_provider_status_by_id,
    get_payment_provider_status_by_name,
    get_payment_provider_status_by_value,
    get_payment_provider_status_count,
    get_payment_provider_status_queryset_for_export,
    get_payment_provider_statuses_by_choice,
    get_payment_provider_statuses_by_choices,
    get_system_payment_provider_statuses,
    get_terminal_payment_provider_statuses,
    get_unavailable_payment_provider_statuses,
    payment_provider_status_exists,
    search_payment_provider_statuses,
)


STATUS_MUTABLE_FIELDS = {
    "code",
    "name",
    "status",
    "description",
    "is_active",
    "is_system",
    "is_available",
    "is_terminal",
    "display_order",
    "metadata",
}


def _validate_status_data(data, *, instance=None, partial=False):
    """
    Validate status attributes before creating or updating a status.

    Only explicitly mutable model fields are accepted. Model-level validation
    is performed separately by the caller through full_clean().
    """
    if not isinstance(data, dict):
        raise ValidationError(
            _("Payment provider status data must be a dictionary.")
        )

    validated_data = {}

    for field_name, value in data.items():
        if field_name not in STATUS_MUTABLE_FIELDS:
            raise ValidationError(
                {
                    field_name: _(
                        "This field cannot be modified through the status service."
                    )
                }
            )

        try:
            field = PaymentProviderStatus._meta.get_field(field_name)
        except FieldDoesNotExist:
            raise ValidationError(
                {
                    field_name: _(
                        "Unknown payment provider status field."
                    )
                }
            )

        if field.primary_key or field.auto_created:
            raise ValidationError(
                {
                    field_name: _(
                        "This field cannot be modified through the status service."
                    )
                }
            )

        validated_data[field_name] = value

    if instance is not None and not partial:
        for field_name in STATUS_MUTABLE_FIELDS:
            if field_name not in validated_data:
                continue

    return validated_data


def _validate_status_instance(instance):
    """Run complete model validation and return the validated instance."""
    instance.full_clean()
    return instance


@transaction.atomic
def create_payment_provider_status(**data):
    """
    Create a payment provider status.

    The model's normalization and validation rules are applied before the
    record is persisted. Unique fields and database constraints remain
    enforced by Django and the database.
    """
    validated_data = _validate_status_data(data)

    status = PaymentProviderStatus(**validated_data)
    _validate_status_instance(status)
    status.save()

    return status


@transaction.atomic
def update_payment_provider_status(
    status_id,
    *,
    data=None,
    **updates,
):
    """
    Update an existing payment provider status.

    Accepts either a data dictionary or keyword updates. When both are
    supplied, keyword updates take precedence for duplicate keys.
    """
    status = get_payment_provider_status_by_id(status_id)

    if status is None:
        raise ValidationError(
            _("Payment provider status does not exist.")
        )

    update_data = {}

    if data is not None:
        if not isinstance(data, dict):
            raise ValidationError(
                _("Payment provider status data must be a dictionary.")
            )
        update_data.update(data)

    update_data.update(updates)

    if not update_data:
        return status

    validated_data = _validate_status_data(
        update_data,
        instance=status,
        partial=True,
    )

    for field_name, value in validated_data.items():
        setattr(status, field_name, value)

    _validate_status_instance(status)
    status.save()

    return status


@transaction.atomic
def update_payment_provider_status_fields(status_id, **updates):
    """Update selected mutable fields on an existing status."""
    return update_payment_provider_status(
        status_id,
        **updates,
    )


@transaction.atomic
def delete_payment_provider_status(status_id):
    """
    Delete a payment provider status.

    System statuses are protected from deletion to prevent removal of
    platform-managed lifecycle definitions.
    """
    status = get_payment_provider_status_by_id(status_id)

    if status is None:
        return False

    if status.is_system:
        raise ValidationError(
            _("System payment provider statuses cannot be deleted.")
        )

    status.delete()
    return True


@transaction.atomic
def activate_payment_provider_status(status_id):
    """Activate a payment provider status."""
    return update_payment_provider_status(
        status_id,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_provider_status(status_id):
    """Deactivate a payment provider status."""
    return update_payment_provider_status(
        status_id,
        is_active=False,
    )


@transaction.atomic
def set_payment_provider_status_availability(
    status_id,
    *,
    is_available,
):
    """
    Set whether a provider assigned this status is considered available.

    Terminal statuses cannot be marked as available; model validation
    enforces this invariant.
    """
    if not isinstance(is_available, bool):
        raise ValidationError(
            {
                "is_available": _(
                    "Availability must be a boolean value."
                )
            }
        )

    return update_payment_provider_status(
        status_id,
        is_available=is_available,
    )


@transaction.atomic
def mark_payment_provider_status_terminal(
    status_id,
    *,
    is_terminal=True,
):
    """
    Set or clear the terminal lifecycle flag.

    A status cannot be terminal while it is marked as available.
    """
    if not isinstance(is_terminal, bool):
        raise ValidationError(
            {
                "is_terminal": _(
                    "Terminal state must be a boolean value."
                )
            }
        )

    return update_payment_provider_status(
        status_id,
        is_terminal=is_terminal,
    )


@transaction.atomic
def mark_payment_provider_status_as_system(status_id):
    """Mark a payment provider status as platform-managed."""
    return update_payment_provider_status(
        status_id,
        is_system=True,
    )


@transaction.atomic
def mark_payment_provider_status_as_custom(status_id):
    """Mark a payment provider status as application-managed."""
    return update_payment_provider_status(
        status_id,
        is_system=False,
    )


@transaction.atomic
def update_payment_provider_status_metadata(
    status_id,
    metadata,
    *,
    merge=True,
):
    """
    Update status metadata.

    By default, the supplied dictionary is merged with existing metadata.
    Set merge=False to replace the existing metadata entirely.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {
                "metadata": _(
                    "Status metadata must be a dictionary."
                )
            }
        )

    status = get_payment_provider_status_by_id(status_id)

    if status is None:
        raise ValidationError(
            _("Payment provider status does not exist.")
        )

    if merge:
        current_metadata = (
            status.metadata.copy()
            if isinstance(status.metadata, dict)
            else {}
        )
        current_metadata.update(metadata)
        metadata = current_metadata

    return update_payment_provider_status(
        status_id,
        metadata=metadata,
    )


@transaction.atomic
def remove_payment_provider_status_metadata(status_id, *keys):
    """Remove selected keys from a status's metadata."""
    status = get_payment_provider_status_by_id(status_id)

    if status is None:
        raise ValidationError(
            _("Payment provider status does not exist.")
        )

    if not keys:
        return status

    metadata = (
        status.metadata.copy()
        if isinstance(status.metadata, dict)
        else {}
    )

    for key in keys:
        metadata.pop(key, None)

    return update_payment_provider_status(
        status_id,
        metadata=metadata,
    )


@transaction.atomic
def update_payment_provider_status_display_order(
    status_id,
    display_order,
):
    """Update the display priority of a payment provider status."""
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

    return update_payment_provider_status(
        status_id,
        display_order=display_order,
    )


@transaction.atomic
def bulk_activate_payment_provider_statuses(status_ids):
    """Activate multiple payment provider statuses atomically."""
    return _bulk_update_payment_provider_statuses(
        status_ids,
        is_active=True,
    )


@transaction.atomic
def bulk_deactivate_payment_provider_statuses(status_ids):
    """Deactivate multiple payment provider statuses atomically."""
    return _bulk_update_payment_provider_statuses(
        status_ids,
        is_active=False,
    )


def _bulk_update_payment_provider_statuses(status_ids, **updates):
    """Apply validated updates to a collection of status records."""
    if not status_ids:
        return 0

    unique_ids = list(dict.fromkeys(status_ids))

    statuses = list(
        PaymentProviderStatus.objects.select_for_update().filter(
            pk__in=unique_ids,
        )
    )

    if len(statuses) != len(unique_ids):
        raise ValidationError(
            _("One or more payment provider statuses do not exist.")
        )

    validated_data = _validate_status_data(updates)

    for status in statuses:
        for field_name, value in validated_data.items():
            setattr(status, field_name, value)

        _validate_status_instance(status)

    for status in statuses:
        status.save()

    return len(statuses)


def get_payment_provider_status_service_data(status):
    """
    Return a normalized dictionary representation of a status.

    This function does not expose or modify the model instance.
    """
    if not isinstance(status, PaymentProviderStatus):
        raise ValidationError(
            _("A valid payment provider status instance is required.")
        )

    return {
        "id": str(status.pk),
        "code": status.code,
        "name": status.name,
        "status": status.status,
        "description": status.description,
        "is_active": status.is_active,
        "is_system": status.is_system,
        "is_available": status.is_available,
        "is_terminal": status.is_terminal,
        "display_order": status.display_order,
        "metadata": status.metadata,
        "created_at": status.created_at,
        "updated_at": status.updated_at,
    }


def get_payment_provider_status_or_raise(status_id):
    """Retrieve a status by ID or raise a validation error."""
    status = get_payment_provider_status_by_id(status_id)

    if status is None:
        raise ValidationError(
            _("Payment provider status does not exist.")
        )

    return status


def get_payment_provider_status_by_code_or_raise(
    code,
    *,
    include_inactive=False,
):
    """Retrieve a status by code or raise a validation error."""
    status = get_payment_provider_status_by_code(
        code,
        include_inactive=include_inactive,
    )

    if status is None:
        raise ValidationError(
            _("Payment provider status with the supplied code does not exist.")
        )

    return status


def get_payment_provider_status_by_name_or_raise(
    name,
    *,
    include_inactive=False,
):
    """Retrieve a status by name or raise a validation error."""
    status = get_payment_provider_status_by_name(
        name,
        include_inactive=include_inactive,
    )

    if status is None:
        raise ValidationError(
            _("Payment provider status with the supplied name does not exist.")
        )

    return status


def get_payment_provider_status_by_value_or_raise(
    status_value,
    *,
    include_inactive=False,
):
    """Retrieve a status by standardized value or raise a validation error."""
    status = get_payment_provider_status_by_value(
        status_value,
        include_inactive=include_inactive,
    )

    if status is None:
        raise ValidationError(
            _("Payment provider status with the supplied value does not exist.")
        )

    return status


def validate_payment_provider_status_data(data, *, instance=None):
    """
    Validate status data without persisting changes.

    Returns a validated, unsaved instance for creation or the supplied
    instance with validated changes applied for updates.
    """
    validated_data = _validate_status_data(
        data,
        instance=instance,
        partial=instance is not None,
    )

    status = instance or PaymentProviderStatus()

    for field_name, value in validated_data.items():
        setattr(status, field_name, value)

    _validate_status_instance(status)

    return status


def get_payment_provider_statuses(
    *,
    include_inactive=False,
):
    """Return payment provider statuses using the default active filter."""
    return get_all_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_for_management(
    *,
    include_inactive=True,
):
    """Return statuses for administrative management workflows."""
    return get_all_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_for_classification():
    """Return active statuses suitable for provider classification."""
    return get_active_payment_provider_statuses()


def get_payment_provider_statuses_for_available_providers(
    *,
    include_inactive=False,
):
    """Return statuses representing operational provider availability."""
    return get_available_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_for_unavailable_providers(
    *,
    include_inactive=False,
):
    """Return statuses representing operational unavailability."""
    return get_unavailable_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_for_terminal_lifecycle(
    *,
    include_inactive=False,
):
    """Return terminal lifecycle statuses."""
    return get_terminal_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_for_non_terminal_lifecycle(
    *,
    include_inactive=False,
):
    """Return non-terminal lifecycle statuses."""
    return get_non_terminal_payment_provider_statuses(
        include_inactive=include_inactive,
    )


def search_payment_provider_statuses_for_management(
    search_term,
    *,
    include_inactive=True,
    is_system=None,
    is_available=None,
    is_terminal=None,
):
    """Search payment provider statuses for administrative workflows."""
    return search_payment_provider_statuses(
        search_term,
        include_inactive=include_inactive,
        is_system=is_system,
        is_available=is_available,
        is_terminal=is_terminal,
    )


def filter_payment_provider_statuses_for_management(
    **filters,
):
    """Apply the selector's supported filters for management workflows."""
    return filter_payment_provider_statuses(**filters)


def get_payment_provider_status_statistics(
    *,
    include_inactive=False,
):
    """Return aggregate counts for provider status classifications."""
    return {
        "total": get_payment_provider_status_count(
            include_inactive=include_inactive,
        ),
        "system": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_system=True,
        ),
        "custom": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_system=False,
        ),
        "available": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_available=True,
        ),
        "unavailable": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_available=False,
        ),
        "terminal": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_terminal=True,
        ),
        "non_terminal": get_payment_provider_status_count(
            include_inactive=include_inactive,
            is_terminal=False,
        ),
    }


def get_payment_provider_statuses_for_export(
    *,
    include_inactive=False,
):
    """Return statuses ordered for export and reporting."""
    return get_payment_provider_status_queryset_for_export(
        include_inactive=include_inactive,
    )


def payment_provider_status_code_exists(code):
    """Check whether a status code is already registered."""
    if not code:
        return False

    return payment_provider_status_exists(code=code)


def payment_provider_status_name_exists(name):
    """Check whether a status name is already registered."""
    if not name:
        return False

    return payment_provider_status_exists(name=name)


def payment_provider_status_value_exists(status_value):
    """Check whether a standardized status value is already registered."""
    if not status_value:
        return False

    return payment_provider_status_exists(status=status_value)


def ensure_payment_provider_status_available(status_id):
    """
    Validate that a status exists, is active, and represents availability.

    Returns the status when all conditions are satisfied.
    """
    status = get_payment_provider_status_or_raise(status_id)

    if not status.is_active:
        raise ValidationError(
            _("The payment provider status is inactive.")
        )

    if not status.is_available or status.is_terminal:
        raise ValidationError(
            _("The payment provider status does not represent availability.")
        )

    return status


def ensure_payment_provider_status_is_assignable(status_id):
    """
    Validate that a status is active and can be assigned to a provider.

    Terminal statuses remain assignable because they represent valid
    provider lifecycle states.
    """
    status = get_payment_provider_status_or_raise(status_id)

    if not status.is_active:
        raise ValidationError(
            _("Inactive payment provider statuses cannot be assigned.")
        )

    return status


def get_active_system_payment_provider_statuses():
    """Return active platform-managed provider statuses."""
    return get_system_payment_provider_statuses()


def get_active_custom_payment_provider_statuses():
    """Return active application-managed provider statuses."""
    return get_custom_payment_provider_statuses()


def get_inactive_system_payment_provider_statuses():
    """Return inactive platform-managed provider statuses."""
    return get_system_payment_provider_statuses(
        include_inactive=True,
    ).filter(is_active=False)


def get_inactive_custom_payment_provider_statuses():
    """Return inactive application-managed provider statuses."""
    return get_custom_payment_provider_statuses(
        include_inactive=True,
    ).filter(is_active=False)


def get_payment_provider_statuses_by_values(
    status_values,
    *,
    include_inactive=False,
):
    """Return statuses matching any supplied standardized values."""
    return get_payment_provider_statuses_by_choices(
        status_values,
        include_inactive=include_inactive,
    )


def get_payment_provider_status_by_choice(
    status_value,
    *,
    include_inactive=False,
):
    """Return a queryset containing the requested standardized value."""
    return get_payment_provider_statuses_by_choice(
        status_value,
        include_inactive=include_inactive,
    )


def get_payment_provider_statuses_by_lifecycle_state(
    *,
    is_terminal,
    include_inactive=False,
):
    """Return statuses filtered by terminal lifecycle state."""
    if not isinstance(is_terminal, bool):
        raise ValidationError(
            {
                "is_terminal": _(
                    "Terminal state must be a boolean value."
                )
            }
        )

    queryset = get_all_payment_provider_statuses(
        include_inactive=include_inactive,
    )

    return queryset.filter(is_terminal=is_terminal)


def get_payment_provider_statuses_by_availability(
    *,
    is_available,
    include_inactive=False,
):
    """Return statuses filtered by operational availability."""
    if not isinstance(is_available, bool):
        raise ValidationError(
            {
                "is_available": _(
                    "Availability must be a boolean value."
                )
            }
        )

    queryset = get_all_payment_provider_statuses(
        include_inactive=include_inactive,
    )

    return queryset.filter(is_available=is_available)