from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_configuration.payment_provider_setting import (
    PaymentProviderSetting,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_setting_selector import (
    count_payment_provider_settings,
    get_active_payment_provider_settings,
    get_active_payment_provider_settings_by_type,
    get_active_required_payment_provider_settings,
    get_active_system_payment_provider_settings,
    get_inactive_payment_provider_settings,
    get_latest_payment_provider_settings,
    get_payment_provider_setting,
    get_payment_provider_setting_by_id,
    get_payment_provider_setting_by_key,
    get_payment_provider_settings,
    get_payment_provider_settings_by_display_order,
    get_payment_provider_settings_by_environment,
    get_payment_provider_settings_by_keys,
    get_payment_provider_settings_by_provider,
    get_payment_provider_settings_by_status,
    get_payment_provider_settings_by_type,
    get_payment_provider_settings_ordered,
    get_payment_provider_settings_with_filters,
    get_required_payment_provider_settings,
    get_system_payment_provider_settings,
    get_payment_provider_setting_type_counts,
    payment_provider_has_setting,
    payment_provider_setting_exists,
    search_payment_provider_settings,
)


SETTING_MUTABLE_FIELDS = frozenset({
    "key",
    "value",
    "setting_type",
    "description",
    "is_active",
    "is_required",
    "display_order",
    "metadata",
})

_SETTING_VALUE_UNSET = object()


def _get_setting_or_raise(setting_id) -> PaymentProviderSetting:
    """
    Retrieve a setting or raise a validation error when it does not exist.
    """
    setting = get_payment_provider_setting_by_id(setting_id)

    if setting is None:
        raise ValidationError({
            "setting": _("The requested payment provider setting does not exist.")
        })

    return setting


def _ensure_setting_is_mutable(
    setting: PaymentProviderSetting,
) -> None:
    """
    Prevent modification of platform-defined system settings.
    """
    if setting.is_system:
        raise ValidationError({
            "is_system": _(
                "Platform-defined payment provider settings cannot be modified."
            )
        })


def _validate_mutable_fields(fields: dict[str, Any]) -> None:
    """
    Reject unsupported or protected fields before applying an update.
    """
    invalid_fields = set(fields) - SETTING_MUTABLE_FIELDS

    if invalid_fields:
        raise ValidationError({
            field: _("This field cannot be modified through the setting service.")
            for field in sorted(invalid_fields)
        })


def _validate_setting(
    setting: PaymentProviderSetting,
) -> PaymentProviderSetting:
    """
    Run model validation before persisting a setting.
    """
    setting.full_clean()
    return setting


@transaction.atomic
def create_payment_provider_setting(
    *,
    provider,
    environment,
    key: str,
    value: Any = _SETTING_VALUE_UNSET,
    setting_type: str = PaymentProviderSetting.SettingType.JSON,
    description: str = "",
    is_active: bool = True,
    is_required: bool = False,
    is_system: bool = False,
    display_order: int = 0,
    metadata: dict | None = None,
) -> PaymentProviderSetting:
    """
    Create a non-sensitive setting for a payment provider environment.

    Model validation enforces value types, sensitive-data restrictions,
    provider and environment availability, and provider/environment/key
    uniqueness.
    """
    setting_data = {
        "provider": provider,
        "environment": environment,
        "key": key,
        "setting_type": setting_type,
        "description": description,
        "is_active": is_active,
        "is_required": is_required,
        "is_system": is_system,
        "display_order": display_order,
        "metadata": {} if metadata is None else metadata,
    }

    if value is not _SETTING_VALUE_UNSET:
        setting_data["value"] = value

    setting = PaymentProviderSetting(**setting_data)
    _validate_setting(setting)
    setting.save()

    return setting


@transaction.atomic
def update_payment_provider_setting(
    setting_id,
    **fields,
) -> PaymentProviderSetting:
    """
    Update an existing non-system payment provider setting.

    Only explicitly supported setting fields can be changed. The model's
    validation is applied before the update is persisted.
    """
    _validate_mutable_fields(fields)

    setting = _get_setting_or_raise(setting_id)
    _ensure_setting_is_mutable(setting)

    for field, value in fields.items():
        setattr(setting, field, value)

    _validate_setting(setting)
    setting.save()

    return setting


@transaction.atomic
def delete_payment_provider_setting(setting_id) -> bool:
    """
    Delete a non-system payment provider setting.

    Returns False when the setting does not exist. Platform-defined system
    settings cannot be deleted.
    """
    setting = get_payment_provider_setting_by_id(setting_id)

    if setting is None:
        return False

    _ensure_setting_is_mutable(setting)
    setting_id = setting.pk
    setting.delete()

    return True


@transaction.atomic
def activate_payment_provider_setting(
    setting_id,
) -> PaymentProviderSetting:
    """
    Activate a setting after validating its provider and environment.
    """
    return update_payment_provider_setting(
        setting_id,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_provider_setting(
    setting_id,
) -> PaymentProviderSetting:
    """
    Deactivate an existing non-system setting.
    """
    return update_payment_provider_setting(
        setting_id,
        is_active=False,
    )


@transaction.atomic
def mark_payment_provider_setting_required(
    setting_id,
) -> PaymentProviderSetting:
    """
    Mark an existing non-system setting as required.
    """
    return update_payment_provider_setting(
        setting_id,
        is_required=True,
    )


@transaction.atomic
def mark_payment_provider_setting_optional(
    setting_id,
) -> PaymentProviderSetting:
    """
    Mark an existing non-system setting as optional.
    """
    return update_payment_provider_setting(
        setting_id,
        is_required=False,
    )


@transaction.atomic
def update_payment_provider_setting_value(
    setting_id,
    value: Any,
    *,
    setting_type: str | None = None,
) -> PaymentProviderSetting:
    """
    Update a setting's value and optionally its declared value type.

    The model validates that the value matches the resulting setting type
    and rejects sensitive credential or payment data.
    """
    fields = {"value": value}

    if setting_type is not None:
        fields["setting_type"] = setting_type

    return update_payment_provider_setting(
        setting_id,
        **fields,
    )


@transaction.atomic
def update_payment_provider_setting_metadata(
    setting_id,
    metadata: dict,
    *,
    merge: bool = False,
) -> PaymentProviderSetting:
    """
    Replace or merge a setting's metadata.

    Metadata must remain a dictionary and must not contain sensitive keys.
    """
    if not isinstance(metadata, dict):
        raise ValidationError({
            "metadata": _("Setting metadata must be a JSON object.")
        })

    setting = _get_setting_or_raise(setting_id)
    _ensure_setting_is_mutable(setting)

    if merge:
        current_metadata = (
            setting.metadata.copy()
            if isinstance(setting.metadata, dict)
            else {}
        )
        current_metadata.update(metadata)
        metadata = current_metadata

    return update_payment_provider_setting(
        setting_id,
        metadata=metadata,
    )


@transaction.atomic
def update_payment_provider_setting_display_order(
    setting_id,
    display_order: int,
) -> PaymentProviderSetting:
    """
    Change the display priority of a non-system setting.
    """
    return update_payment_provider_setting(
        setting_id,
        display_order=display_order,
    )


@transaction.atomic
def bulk_update_payment_provider_setting_status(
    setting_ids,
    *,
    is_active: bool | None = None,
    is_required: bool | None = None,
) -> list[PaymentProviderSetting]:
    """
    Update active and required status for multiple non-system settings.

    Each setting is validated and saved individually. The transaction
    ensures that no partial update is committed if any setting is invalid.
    """
    if is_active is None and is_required is None:
        raise ValidationError({
            "status": _(
                "At least one of is_active or is_required must be supplied."
            )
        })

    if isinstance(setting_ids, (str, bytes)):
        raise ValidationError({
            "setting_ids": _("Provide a collection of setting identifiers.")
        })

    setting_ids = list(dict.fromkeys(setting_ids))

    if not setting_ids:
        return []

    settings_by_id = {
        setting.pk: setting
        for setting in get_payment_provider_settings().filter(
            pk__in=setting_ids,
        )
    }

    missing_ids = set(setting_ids) - set(settings_by_id)

    if missing_ids:
        raise ValidationError({
            "setting_ids": _(
                "One or more payment provider settings do not exist."
            )
        })

    updated_settings = []

    for setting_id in setting_ids:
        setting = settings_by_id[setting_id]
        _ensure_setting_is_mutable(setting)

        if is_active is not None:
            setting.is_active = is_active

        if is_required is not None:
            setting.is_required = is_required

        _validate_setting(setting)
        setting.save()
        updated_settings.append(setting)

    return updated_settings


@transaction.atomic
def clone_payment_provider_setting(
    setting_id,
    *,
    target_provider=None,
    target_environment=None,
    key: str | None = None,
    is_active: bool = False,
) -> PaymentProviderSetting:
    """
    Clone a setting into a provider environment.

    The cloned setting receives a new primary key and timestamps. It is
    created as a non-system setting and is inactive by default so that
    copied configuration is not enabled without an explicit activation.
    """
    source = _get_setting_or_raise(setting_id)

    if target_provider is None:
        target_provider = source.provider

    if target_environment is None:
        target_environment = source.environment

    cloned_setting = PaymentProviderSetting(
        provider=target_provider,
        environment=target_environment,
        key=key if key is not None else source.key,
        value=source.value,
        setting_type=source.setting_type,
        description=source.description,
        is_active=is_active,
        is_required=source.is_required,
        is_system=False,
        display_order=source.display_order,
        metadata=source.metadata.copy(),
    )

    _validate_setting(cloned_setting)
    cloned_setting.save()

    return cloned_setting


def retrieve_payment_provider_setting(
    setting_id,
) -> PaymentProviderSetting:
    """
    Retrieve a setting by its primary key.

    Raises ValidationError when the setting does not exist.
    """
    return _get_setting_or_raise(setting_id)


def retrieve_payment_provider_setting_by_key(
    provider_id,
    environment_id,
    key: str,
) -> PaymentProviderSetting:
    """
    Retrieve a setting by provider, environment, and key.

    Raises ValidationError when no matching setting exists.
    """
    setting = get_payment_provider_setting_by_key(
        provider_id,
        environment_id,
        key,
    )

    if setting is None:
        raise ValidationError({
            "setting": _("No payment provider setting matches the supplied key.")
        })

    return setting


def list_payment_provider_settings():
    """
    Return all payment provider settings with related objects loaded.
    """
    return get_payment_provider_settings()


def list_active_payment_provider_settings():
    """
    Return settings that are active and belong to usable providers
    and environments.
    """
    return get_active_payment_provider_settings()


def list_inactive_payment_provider_settings():
    """
    Return explicitly deactivated payment provider settings.
    """
    return get_inactive_payment_provider_settings()


def list_required_payment_provider_settings():
    """
    Return settings marked as required.
    """
    return get_required_payment_provider_settings()


def list_system_payment_provider_settings():
    """
    Return platform-defined system settings.
    """
    return get_system_payment_provider_settings()


def list_active_required_payment_provider_settings():
    """
    Return required settings that are currently usable.
    """
    return get_active_required_payment_provider_settings()


def list_active_system_payment_provider_settings():
    """
    Return active platform-defined settings.
    """
    return get_active_system_payment_provider_settings()


def list_payment_provider_settings_by_provider(provider_id):
    """
    Return settings belonging to a specific provider.
    """
    return get_payment_provider_settings_by_provider(provider_id)


def list_payment_provider_settings_by_environment(environment_id):
    """
    Return settings belonging to a specific environment.
    """
    return get_payment_provider_settings_by_environment(environment_id)


def list_payment_provider_settings_by_type(setting_type: str):
    """
    Return settings matching a declared value type.
    """
    return get_payment_provider_settings_by_type(setting_type)


def list_payment_provider_settings_by_status(
    *,
    is_active=None,
    is_required=None,
    is_system=None,
):
    """
    Return settings filtered by their active, required, and system status.
    """
    return get_payment_provider_settings_by_status(
        is_active=is_active,
        is_required=is_required,
        is_system=is_system,
    )


def filter_payment_provider_settings(
    *,
    provider_id=None,
    environment_id=None,
    setting_type=None,
    key=None,
    is_active=None,
    is_required=None,
    is_system=None,
    created_after=None,
    created_before=None,
):
    """
    Return settings matching the supplied optional filters.
    """
    return get_payment_provider_settings_with_filters(
        provider_id=provider_id,
        environment_id=environment_id,
        setting_type=setting_type,
        key=key,
        is_active=is_active,
        is_required=is_required,
        is_system=is_system,
        created_after=created_after,
        created_before=created_before,
    )


def search_provider_settings(
    search_term: str,
    *,
    provider_id=None,
    environment_id=None,
):
    """
    Search settings by key, description, provider name, or environment name.
    """
    return search_payment_provider_settings(
        search_term,
        provider_id=provider_id,
        environment_id=environment_id,
    )


def list_payment_provider_settings_by_keys(
    provider_id,
    environment_id,
    keys,
    *,
    is_active=None,
):
    """
    Return settings matching a collection of keys in a provider environment.
    """
    return get_payment_provider_settings_by_keys(
        provider_id,
        environment_id,
        keys,
        is_active=is_active,
    )


def list_active_payment_provider_settings_by_type(
    provider_id,
    environment_id,
    setting_type: str,
):
    """
    Return usable settings of a specific type for a provider environment.
    """
    return get_active_payment_provider_settings_by_type(
        provider_id,
        environment_id,
        setting_type,
    )


def list_payment_provider_settings_by_display_order(
    provider_id,
    environment_id,
    *,
    is_active=None,
):
    """
    Return provider environment settings in display order.
    """
    return get_payment_provider_settings_by_display_order(
        provider_id,
        environment_id,
        is_active=is_active,
    )


def list_latest_payment_provider_settings(
    *,
    provider_id=None,
    environment_id=None,
    limit=None,
):
    """
    Return the newest settings, optionally scoped to a provider or environment.
    """
    return get_latest_payment_provider_settings(
        provider_id=provider_id,
        environment_id=environment_id,
        limit=limit,
    )


def list_payment_provider_settings_ordered(
    *,
    order_by=None,
):
    """
    Return settings using the requested ordering.
    """
    return get_payment_provider_settings_ordered(
        order_by=order_by,
    )


def payment_provider_setting_key_exists(
    *,
    provider_id,
    environment_id,
    key,
    exclude_id=None,
) -> bool:
    """
    Check whether a setting key is already registered for a provider
    environment.
    """
    return payment_provider_setting_exists(
        provider_id=provider_id,
        environment_id=environment_id,
        key=key,
        exclude_id=exclude_id,
    )


def provider_environment_has_setting(
    provider_id,
    environment_id,
    key,
    *,
    active_only=False,
) -> bool:
    """
    Check whether a provider environment contains a setting with the key.
    """
    return payment_provider_has_setting(
        provider_id,
        environment_id,
        key,
        active_only=active_only,
    )


def get_payment_provider_settings_count(
    *,
    provider_id=None,
    environment_id=None,
    setting_type=None,
    is_active=None,
    is_required=None,
    is_system=None,
) -> int:
    """
    Count settings matching the supplied optional filters.
    """
    return count_payment_provider_settings(
        provider_id=provider_id,
        environment_id=environment_id,
        setting_type=setting_type,
        is_active=is_active,
        is_required=is_required,
        is_system=is_system,
    )


def get_payment_provider_settings_type_counts(
    *,
    provider_id=None,
    environment_id=None,
    is_active=None,
) -> dict:
    """
    Return setting counts grouped by setting type.
    """
    return get_payment_provider_setting_type_counts(
        provider_id=provider_id,
        environment_id=environment_id,
        is_active=is_active,
    )