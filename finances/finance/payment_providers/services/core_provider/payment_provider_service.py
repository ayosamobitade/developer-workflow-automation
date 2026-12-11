from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_selector import (
    filter_payment_providers,
    get_active_payment_providers,
    get_custom_payment_providers,
    get_disabled_payment_providers,
    get_enabled_payment_providers,
    get_inactive_payment_providers,
    get_payment_provider_by_code,
    get_payment_provider_by_id,
    get_payment_provider_choices,
    get_payment_provider_codes,
    get_payment_provider_count,
    get_payment_provider_ids,
    get_payment_provider_names,
    get_payment_provider_or_none,
    get_payment_provider_queryset,
    get_payment_provider_statistics,
    get_payment_provider_type_statistics,
    get_payment_providers,
    get_payment_providers_by_codes,
    get_payment_providers_by_display_order,
    get_payment_providers_by_identifiers,
    get_payment_providers_by_integration_mode,
    get_payment_providers_by_names,
    get_payment_providers_by_processing_mode,
    get_payment_providers_by_type,
    get_payment_providers_created_in_period,
    get_payment_providers_for_assignment,
    get_payment_providers_for_export,
    get_payment_providers_for_management,
    get_payment_providers_for_selection,
    get_payment_providers_modified_since,
    get_payment_providers_supporting_both_modes,
    get_payment_providers_supporting_live_mode,
    get_payment_providers_supporting_test_mode,
    get_payment_providers_with_metadata,
    get_payment_providers_without_metadata,
    get_system_payment_providers,
    get_payment_provider_integration_mode_statistics,
    payment_provider_exists_by_code,
    payment_provider_exists_by_identifier,
    payment_provider_exists_by_id,
    payment_provider_exists_by_name,
    search_payment_providers,
)


PAYMENT_PROVIDER_MUTABLE_FIELDS = frozenset(
    {
        "code",
        "name",
        "legal_name",
        "description",
        "provider_type",
        "provider_type_id",
        "integration_mode",
        "website_url",
        "documentation_url",
        "support_email",
        "support_phone",
        "logo_url",
        "is_active",
        "is_enabled",
        "is_test_mode_supported",
        "is_live_mode_supported",
        "is_system",
        "display_order",
        "metadata",
    }
)

PAYMENT_PROVIDER_REQUIRED_FIELDS = frozenset(
    {
        "code",
        "name",
        "provider_type",
    }
)

PAYMENT_PROVIDER_BOOLEAN_FIELDS = frozenset(
    {
        "is_active",
        "is_enabled",
        "is_test_mode_supported",
        "is_live_mode_supported",
        "is_system",
    }
)

PAYMENT_PROVIDER_STRING_FIELDS = frozenset(
    {
        "code",
        "name",
        "legal_name",
        "description",
        "website_url",
        "documentation_url",
        "support_email",
        "support_phone",
        "logo_url",
    }
)

PAYMENT_PROVIDER_URL_FIELDS = frozenset(
    {
        "website_url",
        "documentation_url",
        "logo_url",
    }
)


def _validate_provider_data(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize payment provider input data."""
    if not isinstance(data, Mapping):
        raise ValidationError(
            _("Payment provider data must be supplied as a mapping.")
        )

    normalized = dict(data)
    unknown_fields = set(normalized) - PAYMENT_PROVIDER_MUTABLE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                "fields": _(
                    "Unsupported payment provider fields: %(fields)s."
                )
                % {"fields": ", ".join(sorted(unknown_fields))}
            }
        )

    if "provider_type" in normalized and "provider_type_id" in normalized:
        provider_type = normalized.pop("provider_type")
        provider_type_id = normalized["provider_type_id"]

        if (
            getattr(provider_type, "pk", provider_type)
            != provider_type_id
        ):
            raise ValidationError(
                {
                    "provider_type": _(
                        "Conflicting provider type values were supplied."
                    )
                }
            )

    for field in PAYMENT_PROVIDER_STRING_FIELDS:
        if field not in normalized:
            continue

        value = normalized[field]

        if value is None and field in {
            "legal_name",
            "description",
            "website_url",
            "documentation_url",
            "support_email",
            "support_phone",
            "logo_url",
        }:
            normalized[field] = ""
            continue

        if not isinstance(value, str):
            raise ValidationError(
                {field: _("This value must be a string.")}
            )

        value = value.strip()

        if field == "code":
            value = value.lower()

            if not value:
                raise ValidationError(
                    {field: _("A provider code is required.")}
                )

        if field == "name" and not value:
            raise ValidationError(
                {field: _("A provider name is required.")}
            )

        normalized[field] = value

    for field in PAYMENT_PROVIDER_BOOLEAN_FIELDS:
        if field in normalized and not isinstance(normalized[field], bool):
            raise ValidationError(
                {field: _("This value must be a boolean.")}
            )

    if "display_order" in normalized:
        display_order = normalized["display_order"]

        if (
            not isinstance(display_order, int)
            or isinstance(display_order, bool)
            or display_order < 0
        ):
            raise ValidationError(
                {
                    "display_order": _(
                        "Display order must be a non-negative integer."
                    )
                }
            )

    if "integration_mode" in normalized:
        integration_mode = normalized["integration_mode"]

        if (
            not isinstance(integration_mode, str)
            or integration_mode
            not in PaymentProvider.IntegrationMode.values
        ):
            raise ValidationError(
                {
                    "integration_mode": _(
                        "Select a valid payment provider integration mode."
                    )
                }
            )

    if "metadata" in normalized and not isinstance(
        normalized["metadata"], dict
    ):
        raise ValidationError(
            {"metadata": _("Metadata must be a dictionary.")}
        )

    if "provider_type" in normalized:
        provider_type = normalized["provider_type"]

        if not isinstance(provider_type, int) and not hasattr(
            provider_type, "_meta"
        ):
            raise ValidationError(
                {
                    "provider_type": _(
                        "A valid payment provider type is required."
                    )
                }
            )

    if "provider_type_id" in normalized:
        provider_type_id = normalized["provider_type_id"]

        if provider_type_id is None:
            raise ValidationError(
                {
                    "provider_type": _(
                        "A payment provider type is required."
                    )
                }
            )

    return normalized


def _validate_provider_instance(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Validate a persisted payment provider instance."""
    if not isinstance(provider, PaymentProvider):
        raise ValidationError(
            _("A valid payment provider instance is required.")
        )

    provider.full_clean()
    return provider


def _get_provider_or_raise(
    identifier: Any,
    *,
    lookup_field: str = "id",
) -> PaymentProvider:
    """Retrieve a provider or raise a field-specific validation error."""
    supported_fields = {
        "id": "id",
        "pk": "id",
        "code": "code",
    }

    if lookup_field not in supported_fields:
        raise ValueError(
            f"Unsupported payment provider lookup field: {lookup_field}"
        )

    if lookup_field in {"id", "pk"}:
        provider = get_payment_provider_by_id(identifier)
    else:
        provider = get_payment_provider_by_code(identifier)

    if provider is None:
        raise ValidationError(
            {
                supported_fields[lookup_field]: _(
                    "The requested payment provider does not exist."
                )
            }
        )

    return provider


def _get_persisted_provider(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Resolve a supplied provider instance to its current database record."""
    if not isinstance(provider, PaymentProvider):
        raise ValidationError(
            _("A valid payment provider instance is required.")
        )

    if not provider.pk:
        raise ValidationError(
            _("The payment provider must be saved before it can be modified.")
        )

    return _get_provider_or_raise(provider.pk)


def _ensure_not_protected(
    provider: PaymentProvider,
    *,
    fields: Iterable[str],
) -> None:
    """Prevent changes to protected system-provider attributes."""
    if not provider.is_system:
        return

    protected_fields = set(fields)

    if protected_fields:
        raise ValidationError(
            {
                "is_system": _(
                    "Protected system payment providers cannot have these "
                    "fields changed: %(fields)s."
                )
                % {"fields": ", ".join(sorted(protected_fields))}
            }
        )


def _get_changed_fields(
    provider: PaymentProvider,
    data: Mapping[str, Any],
) -> set[str]:
    """Return fields whose supplied values differ from persisted values."""
    changed_fields = set()

    for field, value in data.items():
        model_field = field

        if field == "provider_type_id":
            current_value = provider.provider_type_id
        elif field == "provider_type":
            current_value = provider.provider_type_id
            value = getattr(value, "pk", value)
            model_field = "provider_type"
        else:
            current_value = getattr(provider, model_field)

        if current_value != value:
            changed_fields.add(model_field)

    return changed_fields


@transaction.atomic
def create_payment_provider(**data: Any) -> PaymentProvider:
    """Validate and create a payment provider."""
    normalized_data = _validate_provider_data(data)

    missing_fields = PAYMENT_PROVIDER_REQUIRED_FIELDS - set(normalized_data)

    if missing_fields:
        raise ValidationError(
            {
                field: _("This field is required.")
                for field in sorted(missing_fields)
            }
        )

    provider = PaymentProvider(**normalized_data)
    provider.full_clean()
    provider.save()

    return provider


@transaction.atomic
def update_payment_provider(
    provider: PaymentProvider,
    **data: Any,
) -> PaymentProvider:
    """Update a payment provider after validating its changes."""
    current_provider = _get_persisted_provider(provider)
    normalized_data = _validate_provider_data(data)

    if not normalized_data:
        return current_provider

    changed_fields = _get_changed_fields(
        current_provider,
        normalized_data,
    )

    _ensure_not_protected(
        current_provider,
        fields=changed_fields,
    )

    for field, value in normalized_data.items():
        setattr(current_provider, field, value)

    current_provider.full_clean()
    current_provider.save()

    return current_provider


def update_payment_provider_fields(
    provider: PaymentProvider,
    fields: Mapping[str, Any],
) -> PaymentProvider:
    """Update a provider using a mapping of field names and values."""
    if not isinstance(fields, Mapping):
        raise ValidationError(
            _("Payment provider updates must be supplied as a mapping.")
        )

    return update_payment_provider(provider, **dict(fields))


@transaction.atomic
def delete_payment_provider(provider: PaymentProvider) -> bool:
    """Delete a custom payment provider."""
    current_provider = _get_persisted_provider(provider)

    if current_provider.is_system:
        raise ValidationError(
            {
                "is_system": _(
                    "Protected system payment providers cannot be deleted."
                )
            }
        )

    current_provider.delete()
    return True


@transaction.atomic
def activate_payment_provider(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Activate a payment provider."""
    current_provider = _get_persisted_provider(provider)

    if current_provider.is_active:
        return current_provider

    current_provider.is_active = True
    current_provider.full_clean()
    current_provider.save(update_fields=["is_active", "updated_at"])

    return current_provider


@transaction.atomic
def deactivate_payment_provider(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Deactivate a payment provider."""
    current_provider = _get_persisted_provider(provider)

    if current_provider.is_enabled:
        raise ValidationError(
            {
                "is_enabled": _(
                    "Disable payment processing before deactivating "
                    "this provider."
                )
            }
        )

    if not current_provider.is_active:
        return current_provider

    current_provider.is_active = False
    current_provider.full_clean()
    current_provider.save(update_fields=["is_active", "updated_at"])

    return current_provider


@transaction.atomic
def enable_payment_provider(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Enable a provider for actual payment processing."""
    current_provider = _get_persisted_provider(provider)

    if current_provider.is_enabled:
        return current_provider

    if not current_provider.is_active:
        raise ValidationError(
            {
                "is_active": _(
                    "An inactive provider cannot be enabled for processing."
                )
            }
        )

    if not (
        current_provider.is_test_mode_supported
        or current_provider.is_live_mode_supported
    ):
        raise ValidationError(
            {
                "is_test_mode_supported": _(
                    "The provider must support at least one processing mode."
                )
            }
        )

    current_provider.is_enabled = True
    current_provider.full_clean()
    current_provider.save(update_fields=["is_enabled", "updated_at"])

    return current_provider


@transaction.atomic
def disable_payment_provider(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Disable a provider for actual payment processing."""
    current_provider = _get_persisted_provider(provider)

    if not current_provider.is_enabled:
        return current_provider

    current_provider.is_enabled = False
    current_provider.full_clean()
    current_provider.save(update_fields=["is_enabled", "updated_at"])

    return current_provider


@transaction.atomic
def set_payment_provider_system_status(
    provider: PaymentProvider,
    is_system: bool,
) -> PaymentProvider:
    """Change whether a provider is a protected system provider."""
    if not isinstance(is_system, bool):
        raise ValidationError(
            {"is_system": _("System status must be a boolean.")}
        )

    current_provider = _get_persisted_provider(provider)

    if current_provider.is_system == is_system:
        return current_provider

    current_provider.is_system = is_system
    current_provider.full_clean()
    current_provider.save(update_fields=["is_system", "updated_at"])

    return current_provider


@transaction.atomic
def update_payment_provider_metadata(
    provider: PaymentProvider,
    metadata: Mapping[str, Any],
    *,
    replace: bool = False,
) -> PaymentProvider:
    """Merge metadata into a provider or replace its metadata entirely."""
    if not isinstance(metadata, Mapping):
        raise ValidationError(
            {"metadata": _("Metadata must be supplied as a mapping.")}
        )

    if not isinstance(replace, bool):
        raise ValidationError(
            {"replace": _("Replace must be a boolean.")}
        )

    current_provider = _get_persisted_provider(provider)
    updated_metadata = dict(metadata)

    if not replace:
        updated_metadata = {
            **current_provider.metadata,
            **updated_metadata,
        }

    current_provider.metadata = updated_metadata
    current_provider.full_clean()
    current_provider.save(update_fields=["metadata", "updated_at"])

    return current_provider


@transaction.atomic
def remove_payment_provider_metadata_keys(
    provider: PaymentProvider,
    keys: Iterable[str],
) -> PaymentProvider:
    """Remove selected keys from provider metadata."""
    if isinstance(keys, (str, bytes)):
        raise ValidationError(
            {"keys": _("Metadata keys must be supplied as an iterable.")}
        )

    try:
        normalized_keys = set(keys)
    except TypeError as exc:
        raise ValidationError(
            {"keys": _("Metadata keys must be iterable.")}
        ) from exc

    if any(
        not isinstance(key, str) or not key.strip()
        for key in normalized_keys
    ):
        raise ValidationError(
            {"keys": _("Every metadata key must be a non-empty string.")}
        )

    current_provider = _get_persisted_provider(provider)
    updated_metadata = dict(current_provider.metadata)

    for key in normalized_keys:
        updated_metadata.pop(key, None)

    current_provider.metadata = updated_metadata
    current_provider.full_clean()
    current_provider.save(update_fields=["metadata", "updated_at"])

    return current_provider


def clear_payment_provider_metadata(
    provider: PaymentProvider,
) -> PaymentProvider:
    """Remove all metadata from a provider."""
    return update_payment_provider_metadata(
        provider,
        {},
        replace=True,
    )


@transaction.atomic
def update_payment_provider_display_order(
    provider: PaymentProvider,
    display_order: int,
) -> PaymentProvider:
    """Update a provider's display order."""
    if (
        not isinstance(display_order, int)
        or isinstance(display_order, bool)
        or display_order < 0
    ):
        raise ValidationError(
            {
                "display_order": _(
                    "Display order must be a non-negative integer."
                )
            }
        )

    return update_payment_provider(
        provider,
        display_order=display_order,
    )


@transaction.atomic
def update_payment_provider_type(
    provider: PaymentProvider,
    provider_type: Any,
) -> PaymentProvider:
    """Change the classification assigned to a payment provider."""
    return update_payment_provider(
        provider,
        provider_type=provider_type,
    )


@transaction.atomic
def update_payment_provider_integration_mode(
    provider: PaymentProvider,
    integration_mode: str,
) -> PaymentProvider:
    """Change a provider's integration mode."""
    return update_payment_provider(
        provider,
        integration_mode=integration_mode,
    )


@transaction.atomic
def update_payment_provider_processing_mode_support(
    provider: PaymentProvider,
    *,
    supports_test_mode: bool | None = None,
    supports_live_mode: bool | None = None,
) -> PaymentProvider:
    """Update the test and live processing capabilities of a provider."""
    updates = {}

    if supports_test_mode is not None:
        if not isinstance(supports_test_mode, bool):
            raise ValidationError(
                {
                    "is_test_mode_supported": _(
                        "Test mode support must be a boolean."
                    )
                }
            )
        updates["is_test_mode_supported"] = supports_test_mode

    if supports_live_mode is not None:
        if not isinstance(supports_live_mode, bool):
            raise ValidationError(
                {
                    "is_live_mode_supported": _(
                        "Live mode support must be a boolean."
                    )
                }
            )
        updates["is_live_mode_supported"] = supports_live_mode

    if not updates:
        return _get_persisted_provider(provider)

    return update_payment_provider(provider, **updates)


@transaction.atomic
def bulk_activate_payment_providers(
    providers: Iterable[PaymentProvider],
) -> int:
    """Activate a collection of payment providers atomically."""
    return _bulk_update_provider_active_state(
        providers,
        is_active=True,
    )


@transaction.atomic
def bulk_deactivate_payment_providers(
    providers: Iterable[PaymentProvider],
) -> int:
    """Deactivate a collection of payment providers atomically."""
    return _bulk_update_provider_active_state(
        providers,
        is_active=False,
    )


def _bulk_update_provider_active_state(
    providers: Iterable[PaymentProvider],
    *,
    is_active: bool,
) -> int:
    """Apply an active-state change to a collection of providers."""
    if isinstance(providers, (str, bytes)):
        raise ValidationError(
            _("Payment providers must be supplied as an iterable.")
        )

    try:
        provider_items = list(providers)
    except TypeError as exc:
        raise ValidationError(
            _("Payment providers must be supplied as an iterable.")
        ) from exc

    provider_ids = {
        item.pk
        for item in provider_items
        if isinstance(item, PaymentProvider) and item.pk
    }

    if not provider_ids:
        return 0

    with transaction.atomic():
        locked_providers = list(
            PaymentProvider.objects.select_for_update().filter(
                pk__in=provider_ids
            )
        )

        if len(locked_providers) != len(provider_ids):
            raise ValidationError(
                _("One or more payment providers no longer exist.")
            )

        if not is_active and any(
            item.is_enabled for item in locked_providers
        ):
            raise ValidationError(
                {
                    "is_enabled": _(
                        "Disable payment processing before deactivating "
                        "providers."
                    )
                }
            )

        changed_providers = []

        for item in locked_providers:
            if item.is_active == is_active:
                continue

            item.is_active = is_active
            item.full_clean()
            changed_providers.append(item)

        if changed_providers:
            PaymentProvider.objects.bulk_update(
                changed_providers,
                ["is_active", "updated_at"],
            )

        return len(changed_providers)


def get_payment_provider_service_data(
    provider: PaymentProvider,
) -> dict[str, Any]:
    """Return a normalized dictionary representation of a provider."""
    if not isinstance(provider, PaymentProvider):
        raise ValidationError(
            _("A valid payment provider instance is required.")
        )

    return {
        "id": str(provider.pk),
        "code": provider.code,
        "name": provider.name,
        "legal_name": provider.legal_name,
        "description": provider.description,
        "provider_type_id": str(provider.provider_type_id),
        "provider_type_code": provider.provider_type.code,
        "provider_type_name": provider.provider_type.name,
        "integration_mode": provider.integration_mode,
        "integration_mode_display": provider.get_integration_mode_display(),
        "website_url": provider.website_url,
        "documentation_url": provider.documentation_url,
        "support_email": provider.support_email,
        "support_phone": provider.support_phone,
        "logo_url": provider.logo_url,
        "is_active": provider.is_active,
        "is_enabled": provider.is_enabled,
        "is_test_mode_supported": provider.is_test_mode_supported,
        "is_live_mode_supported": provider.is_live_mode_supported,
        "is_system": provider.is_system,
        "display_order": provider.display_order,
        "metadata": dict(provider.metadata),
        "created_at": provider.created_at,
        "updated_at": provider.updated_at,
    }


def validate_payment_provider_data(**data: Any) -> dict[str, Any]:
    """Validate and normalize provider data without persisting it."""
    normalized_data = _validate_provider_data(data)

    candidate = PaymentProvider(**normalized_data)
    candidate.full_clean(
        validate_unique=False,
        validate_constraints=False,
    )

    return normalized_data


def validate_payment_provider_instance(
    provider: PaymentProvider,
) -> bool:
    """Validate a payment provider instance."""
    _validate_provider_instance(provider)
    return True


def get_payment_provider_by_id_or_raise(
    provider_id: Any,
) -> PaymentProvider:
    """Retrieve a provider by primary key or raise ValidationError."""
    return _get_provider_or_raise(provider_id)


def get_payment_provider_by_code_or_raise(
    code: str,
) -> PaymentProvider:
    """Retrieve a provider by code or raise ValidationError."""
    return _get_provider_or_raise(code, lookup_field="code")


def get_payment_provider_by_identifier(
    identifier: Any,
    *,
    lookup_field: str = "id",
) -> PaymentProvider | None:
    """Retrieve a provider using its primary key or code."""
    return get_payment_provider_or_none(
        identifier,
        lookup_field=lookup_field,
    )


def get_payment_providers_for_management(
    *,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """Retrieve providers for administrative management."""
    return get_payment_providers_for_management_selector(
        include_inactive=include_inactive,
        optimize=optimize,
    )


def get_payment_providers_for_assignment_service(
    *,
    provider_type_id: Any = None,
):
    """Retrieve enabled active providers suitable for assignment."""
    return get_payment_providers_for_assignment(
        provider_type_id=provider_type_id,
    )


def get_payment_providers_for_selection_service(
    *,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
):
    """Retrieve providers available for payment selection."""
    return get_payment_providers_for_selection(
        provider_type_id=provider_type_id,
        integration_mode=integration_mode,
    )


def get_payment_providers_for_export_service(
    *,
    include_inactive: bool = False,
    provider_type_id: Any = None,
):
    """Retrieve providers for data export."""
    return get_payment_providers_for_export(
        include_inactive=include_inactive,
        provider_type_id=provider_type_id,
    )


def get_payment_provider_statistics_data(
    *,
    include_inactive: bool = False,
) -> dict[str, int]:
    """Return aggregate provider statistics."""
    return get_payment_provider_statistics(
        include_inactive=include_inactive,
    )


def get_payment_provider_type_statistics_data(
    *,
    include_inactive: bool = False,
):
    """Return provider counts grouped by provider type."""
    return get_payment_provider_type_statistics(
        include_inactive=include_inactive,
    )


def get_payment_provider_integration_mode_statistics_data(
    *,
    include_inactive: bool = False,
):
    """Return provider counts grouped by integration mode."""
    return get_payment_provider_integration_mode_statistics(
        include_inactive=include_inactive,
    )


def get_payment_providers_by_system_status(
    is_system: bool,
    *,
    is_active: bool | None = None,
):
    """Retrieve system or custom providers."""
    if not isinstance(is_system, bool):
        raise ValidationError(
            {"is_system": _("System status must be a boolean.")}
        )

    if is_system:
        return get_system_payment_providers(is_active=is_active)

    return get_custom_payment_providers(is_active=is_active)


def get_payment_providers_by_active_status(is_active: bool):
    """Retrieve providers matching an active status."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": _("Active status must be a boolean.")}
        )

    if is_active:
        return get_active_payment_providers()

    return get_inactive_payment_providers()


def get_payment_providers_by_enabled_status(is_enabled: bool):
    """Retrieve active providers matching an enabled status."""
    if not isinstance(is_enabled, bool):
        raise ValidationError(
            {"is_enabled": _("Enabled status must be a boolean.")}
        )

    if is_enabled:
        return get_enabled_payment_providers()

    return get_disabled_payment_providers()


def get_payment_providers_by_type_service(
    provider_type_id: Any,
    *,
    is_active: bool | None = None,
):
    """Retrieve providers belonging to a provider type."""
    return get_payment_providers_by_type(
        provider_type_id,
        is_active=is_active,
    )


def get_payment_providers_by_integration_mode_service(
    integration_mode: str,
    *,
    is_active: bool | None = None,
):
    """Retrieve providers using a specified integration mode."""
    return get_payment_providers_by_integration_mode(
        integration_mode,
        is_active=is_active,
    )


def get_payment_providers_by_processing_capabilities(
    *,
    test_mode: bool | None = None,
    live_mode: bool | None = None,
    is_active: bool | None = None,
):
    """Retrieve providers by their supported processing capabilities."""
    return get_payment_providers_by_processing_mode(
        test_mode=test_mode,
        live_mode=live_mode,
        is_active=is_active,
    )


def get_payment_providers_by_display_order_service(
    minimum: int | None = None,
    maximum: int | None = None,
    *,
    is_active: bool | None = None,
):
    """Retrieve providers within an inclusive display-order range."""
    return get_payment_providers_by_display_order(
        minimum,
        maximum,
        is_active=is_active,
    )


def get_payment_providers_created_in_period_service(
    start: date | datetime,
    end: date | datetime,
    *,
    is_active: bool | None = None,
):
    """Retrieve providers created within a date or datetime range."""
    return get_payment_providers_created_in_period(
        start,
        end,
        is_active=is_active,
    )


def get_payment_providers_modified_since_service(
    timestamp: datetime | None = None,
    *,
    is_active: bool | None = None,
):
    """Retrieve providers modified since a timestamp."""
    return get_payment_providers_modified_since(
        timestamp,
        is_active=is_active,
    )


def get_payment_providers_supporting_test_mode_service(
    *,
    is_active: bool | None = None,
):
    """Retrieve providers supporting test or sandbox processing."""
    return get_payment_providers_supporting_test_mode(
        is_active=is_active,
    )


def get_payment_providers_supporting_live_mode_service(
    *,
    is_active: bool | None = None,
):
    """Retrieve providers supporting live processing."""
    return get_payment_providers_supporting_live_mode(
        is_active=is_active,
    )


def get_payment_providers_supporting_both_modes_service(
    *,
    is_active: bool | None = None,
):
    """Retrieve providers supporting both test and live processing."""
    return get_payment_providers_supporting_both_modes(
        is_active=is_active,
    )


def get_payment_providers_with_metadata_service(
    *,
    is_active: bool | None = None,
):
    """Retrieve providers with non-empty metadata."""
    return get_payment_providers_with_metadata(is_active=is_active)


def get_payment_providers_without_metadata_service(
    *,
    is_active: bool | None = None,
):
    """Retrieve providers with empty metadata."""
    return get_payment_providers_without_metadata(is_active=is_active)


def search_payment_providers_for_management(
    search_term: str | None,
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
):
    """Search providers using their identifying and contact information."""
    return search_payment_providers(
        search_term,
        is_active=is_active,
        is_enabled=is_enabled,
        is_system=is_system,
        provider_type_id=provider_type_id,
        integration_mode=integration_mode,
    )


def filter_payment_providers_for_management(**filters: Any):
    """Filter providers using supported management criteria."""
    allowed_filters = {
        "code",
        "name",
        "legal_name",
        "provider_type_id",
        "integration_mode",
        "is_active",
        "is_enabled",
        "is_system",
        "is_test_mode_supported",
        "is_live_mode_supported",
        "display_order_min",
        "display_order_max",
        "created_after",
        "created_before",
        "updated_after",
        "updated_before",
        "optimize",
    }

    unknown_filters = set(filters) - allowed_filters

    if unknown_filters:
        raise ValidationError(
            {
                "filters": _(
                    "Unsupported payment provider filters: %(filters)s."
                )
                % {"filters": ", ".join(sorted(unknown_filters))}
            }
        )

    return filter_payment_providers(**filters)


def get_payment_provider_choices_for_selection(
    *,
    is_active: bool = True,
) -> list[tuple[str, str]]:
    """Return provider identifier and display-name choices."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": _("Active status must be a boolean.")}
        )

    return get_payment_provider_choices(is_active=is_active)


def get_payment_provider_codes_for_selection(
    *,
    is_active: bool = True,
) -> list[str]:
    """Return provider codes for the requested active state."""
    return get_payment_provider_codes(is_active=is_active)


def get_payment_provider_names_for_selection(
    *,
    is_active: bool = True,
) -> list[str]:
    """Return provider names for the requested active state."""
    return get_payment_provider_names(is_active=is_active)


def get_payment_provider_ids_for_selection(
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
) -> list[Any]:
    """Return provider identifiers matching the supplied state filters."""
    return get_payment_provider_ids(
        is_active=is_active,
        is_enabled=is_enabled,
    )


def get_payment_provider_count_for_management(
    *,
    is_active: bool | None = None,
    is_enabled: bool | None = None,
    is_system: bool | None = None,
    provider_type_id: Any = None,
    integration_mode: str | None = None,
) -> int:
    """Return the number of providers matching management filters."""
    return get_payment_provider_count(
        is_active=is_active,
        is_enabled=is_enabled,
        is_system=is_system,
        provider_type_id=provider_type_id,
        integration_mode=integration_mode,
    )


def payment_provider_exists_by_identifier(
    *,
    provider_id: Any = None,
    code: str | None = None,
) -> bool:
    """Check whether a provider exists by primary key or code."""
    return payment_provider_exists_by_identifier_selector(
        provider_id=provider_id,
        code=code,
    )


def payment_provider_exists_by_id(provider_id: Any) -> bool:
    """Check whether a provider exists by primary key."""
    return payment_provider_exists_by_id_selector(provider_id)


def payment_provider_exists_by_code(code: str | None) -> bool:
    """Check whether a provider exists by code."""
    return payment_provider_exists_by_code_selector(code)


def payment_provider_exists_by_name(name: str | None) -> bool:
    """Check whether a provider exists by name."""
    return payment_provider_exists_by_name_selector(name)


def get_payment_provider_queryset_for_service():
    """Return the base payment provider queryset."""
    return get_payment_provider_queryset()


def get_payment_provider_or_none_service(
    identifier: Any,
    *,
    lookup_field: str = "id",
):
    """Retrieve a provider without raising an exception when it is absent."""
    return get_payment_provider_or_none(
        identifier,
        lookup_field=lookup_field,
    )


def get_payment_providers_by_identifiers_service(
    identifiers: Iterable[Any],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """Retrieve providers matching a collection of primary keys."""
    return get_payment_providers_by_identifiers(
        identifiers,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def get_payment_providers_by_codes_service(
    codes: Iterable[str],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """Retrieve providers matching a collection of codes."""
    return get_payment_providers_by_codes(
        codes,
        include_inactive=include_inactive,
        optimize=optimize,
    )


def get_payment_providers_by_names_service(
    names: Iterable[str],
    *,
    include_inactive: bool = True,
    optimize: bool = True,
):
    """Retrieve providers matching a collection of names."""
    return get_payment_providers_by_names(
        names,
        include_inactive=include_inactive,
        optimize=optimize,
    )