Pythonfrom collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_country_selector import (
    filter_payment_provider_countries,
    get_active_payment_provider_countries,
    get_available_payment_provider_countries,
    get_effective_payment_provider_countries,
    get_expired_payment_provider_countries,
    get_future_payment_provider_countries,
    get_payment_provider_countries,
    get_payment_provider_countries_by_country_code,
    get_payment_provider_countries_by_provider,
    get_payment_provider_countries_by_status,
    get_payment_provider_countries_for_operation,
    get_payment_provider_countries_supporting_collections,
    get_payment_provider_countries_supporting_cross_border,
    get_payment_provider_countries_supporting_payouts,
    get_payment_provider_countries_supporting_refunds,
    get_payment_provider_country_by_code,
    get_payment_provider_country_by_id,
    get_payment_provider_country_by_provider_and_code,
    get_payment_provider_country_count,
    get_payment_provider_country_count_by_country,
    get_payment_provider_country_count_by_provider,
    get_payment_provider_country_count_by_status,
    get_payment_provider_country_display_list,
    get_payment_provider_country_operation_counts,
    get_payment_provider_country_queryset,
    get_payment_provider_country_status_counts,
    payment_provider_country_exists,
    payment_provider_country_is_available,
    search_payment_provider_countries,
)


PAYMENT_PROVIDER_COUNTRY_MUTABLE_FIELDS = frozenset(
    {
        "provider",
        "provider_id",
        "country_code",
        "country_name",
        "alpha3_code",
        "numeric_code",
        "status",
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "display_order",
        "effective_from",
        "effective_until",
        "metadata",
    }
)

PAYMENT_PROVIDER_COUNTRY_REQUIRED_FIELDS = frozenset(
    {
        "provider",
        "country_code",
        "country_name",
    }
)

PAYMENT_PROVIDER_COUNTRY_BOOLEAN_FIELDS = frozenset(
    {
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
    }
)

PAYMENT_PROVIDER_COUNTRY_STRING_FIELDS = frozenset(
    {
        "country_code",
        "country_name",
        "alpha3_code",
        "numeric_code",
    }
)

PAYMENT_PROVIDER_COUNTRY_OPTIONAL_STRING_FIELDS = frozenset(
    {
        "alpha3_code",
        "numeric_code",
    }
)

PAYMENT_PROVIDER_COUNTRY_DATETIME_FIELDS = frozenset(
    {
        "effective_from",
        "effective_until",
    }
)

PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS = {
    "collections": "supports_collections",
    "payouts": "supports_payouts",
    "refunds": "supports_refunds",
    "cross_border": "supports_cross_border",
}


def _validate_payment_provider_country_data(
    data: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate and normalize payment provider country input data."""
    if not isinstance(data, Mapping):
        raise ValidationError(
            _("Payment provider country data must be supplied as a mapping.")
        )

    normalized = dict(data)
    unknown_fields = set(normalized) - PAYMENT_PROVIDER_COUNTRY_MUTABLE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                "fields": _(
                    "Unsupported payment provider country fields: %(fields)s."
                )
                % {"fields": ", ".join(sorted(unknown_fields))}
            }
        )

    if "provider" in normalized and "provider_id" in normalized:
        provider = normalized.pop("provider")
        provider_id = normalized["provider_id"]

        if getattr(provider, "pk", provider) != provider_id:
            raise ValidationError(
                {
                    "provider": _(
                        "Conflicting payment provider values were supplied."
                    )
                }
            )

    for field in PAYMENT_PROVIDER_COUNTRY_STRING_FIELDS:
        if field not in normalized:
            continue

        value = normalized[field]

        if value is None and field in PAYMENT_PROVIDER_COUNTRY_OPTIONAL_STRING_FIELDS:
            normalized[field] = ""
            continue

        if not isinstance(value, str):
            raise ValidationError(
                {field: _("This value must be a string.")}
            )

        value = value.strip()

        if field in {"country_code", "alpha3_code"}:
            value = value.upper()

        if field == "country_code" and not value:
            raise ValidationError(
                {field: _("A country code is required.")}
            )

        if field == "country_name" and not value:
            raise ValidationError(
                {field: _("A country name is required.")}
            )

        normalized[field] = value

    for field in PAYMENT_PROVIDER_COUNTRY_BOOLEAN_FIELDS:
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

    if "status" in normalized:
        status = normalized["status"]

        if (
            not isinstance(status, str)
            or status not in PaymentProviderCountry.CoverageStatus.values
        ):
            raise ValidationError(
                {
                    "status": _(
                        "Select a valid payment provider country coverage status."
                    )
                }
            )

    for field in PAYMENT_PROVIDER_COUNTRY_DATETIME_FIELDS:
        if field not in normalized:
            continue

        value = normalized[field]

        if value is not None and not isinstance(value, datetime):
            raise ValidationError(
                {field: _("This value must be a datetime or None.")}
            )

        if (
            value is not None
            and timezone.is_naive(value)
            and timezone.is_aware(timezone.now())
        ):
            raise ValidationError(
                {field: _("Datetime values must be timezone-aware.")}
            )

    if "effective_from" in normalized and "effective_until" in normalized:
        effective_from = normalized["effective_from"]
        effective_until = normalized["effective_until"]

        if (
            effective_from is not None
            and effective_until is not None
            and effective_until <= effective_from
        ):
            raise ValidationError(
                {
                    "effective_until": _(
                        "Coverage expiration must be later than its start date."
                    )
                }
            )

    if "metadata" in normalized and not isinstance(
        normalized["metadata"], dict
    ):
        raise ValidationError(
            {"metadata": _("Country coverage metadata must be a dictionary.")}
        )

    if "provider" in normalized:
        provider = normalized["provider"]

        if not hasattr(provider, "_meta") or not hasattr(provider, "pk"):
            raise ValidationError(
                {
                    "provider": _(
                        "A valid payment provider instance is required."
                    )
                }
            )

        if provider.pk is None:
            raise ValidationError(
                {
                    "provider": _(
                        "The payment provider must be saved before it can "
                        "be assigned to country coverage."
                    )
                }
            )

    if "provider_id" in normalized and normalized["provider_id"] is None:
        raise ValidationError(
            {"provider": _("A payment provider is required.")}
        )

    return normalized


def _validate_payment_provider_country_instance(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Validate a payment provider country instance."""
    if not isinstance(country, PaymentProviderCountry):
        raise ValidationError(
            _("A valid payment provider country instance is required.")
        )

    country.full_clean()
    return country


def _get_payment_provider_country_or_raise(
    identifier: Any,
) -> PaymentProviderCountry:
    """Retrieve a country coverage record or raise ValidationError."""
    country = get_payment_provider_country_by_id(identifier)

    if country is None:
        raise ValidationError(
            {
                "id": _(
                    "The requested payment provider country coverage "
                    "record does not exist."
                )
            }
        )

    return country


def _get_persisted_payment_provider_country(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Resolve a supplied country instance to its current database record."""
    if not isinstance(country, PaymentProviderCountry):
        raise ValidationError(
            _("A valid payment provider country instance is required.")
        )

    if not country.pk:
        raise ValidationError(
            _(
                "The payment provider country must be saved before it "
                "can be modified."
            )
        )

    return _get_payment_provider_country_or_raise(country.pk)


def _get_changed_payment_provider_country_fields(
    country: PaymentProviderCountry,
    data: Mapping[str, Any],
) -> set[str]:
    """Return fields whose supplied values differ from persisted values."""
    changed_fields = set()

    for field, value in data.items():
        if field == "provider_id":
            current_value = country.provider_id
        elif field == "provider":
            current_value = country.provider_id
            value = getattr(value, "pk", value)
            field = "provider"
        else:
            current_value = getattr(country, field)

        if current_value != value:
            changed_fields.add(field)

    return changed_fields


def _validate_country_activation(
    country: PaymentProviderCountry,
) -> None:
    """Validate all conditions required to activate country coverage."""
    if country.status != PaymentProviderCountry.CoverageStatus.ACTIVE:
        raise ValidationError(
            {
                "status": _(
                    "Country coverage must have an ACTIVE status before "
                    "it can be activated."
                )
            }
        )

    now = timezone.now()

    if country.effective_until and country.effective_until <= now:
        raise ValidationError(
            {"effective_until": _("Expired country coverage cannot be activated.")}
        )

    if country.effective_from and country.effective_from > now:
        raise ValidationError(
            {
                "effective_from": _(
                    "Country coverage cannot be activated before its "
                    "effective start date."
                )
            }
        )

    if not country.provider.is_active:
        raise ValidationError(
            {
                "provider": _(
                    "Country coverage cannot be activated for an inactive "
                    "payment provider."
                )
            }
        )

    if not country.provider.is_enabled:
        raise ValidationError(
            {
                "provider": _(
                    "Country coverage cannot be activated for a provider "
                    "that is not enabled for processing."
                )
            }
        )


@transaction.atomic
def create_payment_provider_country(
    **data: Any,
) -> PaymentProviderCountry:
    """Validate and create a payment provider country coverage record."""
    normalized_data = _validate_payment_provider_country_data(data)

    missing_fields = (
        PAYMENT_PROVIDER_COUNTRY_REQUIRED_FIELDS - set(normalized_data)
    )

    if missing_fields:
        raise ValidationError(
            {
                field: _("This field is required.")
                for field in sorted(missing_fields)
            }
        )

    country = PaymentProviderCountry(**normalized_data)
    country.full_clean()
    country.save()

    return country


@transaction.atomic
def update_payment_provider_country(
    country: PaymentProviderCountry,
    **data: Any,
) -> PaymentProviderCountry:
    """Update a country coverage record after validating its changes."""
    current_country = _get_persisted_payment_provider_country(country)
    normalized_data = _validate_payment_provider_country_data(data)

    if not normalized_data:
        return current_country

    for field, value in normalized_data.items():
        setattr(current_country, field, value)

    current_country.full_clean()
    current_country.save()

    return current_country


def update_payment_provider_country_fields(
    country: PaymentProviderCountry,
    fields: Mapping[str, Any],
) -> PaymentProviderCountry:
    """Update a country coverage record using a mapping of field names."""
    if not isinstance(fields, Mapping):
        raise ValidationError(
            _("Payment provider country updates must be supplied as a mapping.")
        )

    return update_payment_provider_country(country, **dict(fields))


@transaction.atomic
def delete_payment_provider_country(
    country: PaymentProviderCountry,
) -> bool:
    """Delete a payment provider country coverage record."""
    current_country = _get_persisted_payment_provider_country(country)
    current_country.delete()
    return True


@transaction.atomic
def activate_payment_provider_country(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Activate a country coverage record for payment operations."""
    current_country = _get_persisted_payment_provider_country(country)

    if current_country.is_active:
        return current_country

    current_country.is_active = True
    _validate_country_activation(current_country)
    current_country.full_clean()
    current_country.save(update_fields=["is_active", "updated_at"])

    return current_country


@transaction.atomic
def deactivate_payment_provider_country(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Deactivate a country coverage record."""
    current_country = _get_persisted_payment_provider_country(country)

    if not current_country.is_active:
        return current_country

    current_country.is_active = False
    current_country.full_clean()
    current_country.save(update_fields=["is_active", "updated_at"])

    return current_country


@transaction.atomic
def set_payment_provider_country_status(
    country: PaymentProviderCountry,
    status: str,
) -> PaymentProviderCountry:
    """Change the status of a country coverage record."""
    if (
        not isinstance(status, str)
        or status not in PaymentProviderCountry.CoverageStatus.values
    ):
        raise ValidationError(
            {"status": _("Select a valid country coverage status.")}
        )

    current_country = _get_persisted_payment_provider_country(country)

    if current_country.status == status:
        return current_country

    current_country.status = status

    if status != PaymentProviderCountry.CoverageStatus.ACTIVE:
        current_country.is_active = False

    current_country.full_clean()
    current_country.save(update_fields=["status", "is_active", "updated_at"])

    return current_country


@transaction.atomic
def approve_payment_provider_country(
    country: PaymentProviderCountry,
    *,
    activate: bool = False,
) -> PaymentProviderCountry:
    """Approve pending country coverage and optionally activate it."""
    if not isinstance(activate, bool):
        raise ValidationError(
            {"activate": _("Activate must be a boolean.")}
        )

    current_country = _get_persisted_payment_provider_country(country)
    current_country.status = PaymentProviderCountry.CoverageStatus.ACTIVE

    if activate:
        current_country.is_active = True
        _validate_country_activation(current_country)

    current_country.full_clean()
    current_country.save(update_fields=["status", "is_active", "updated_at"])

    return current_country


@transaction.atomic
def suspend_payment_provider_country(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Suspend country coverage and make it unavailable for payment use."""
    return set_payment_provider_country_status(
        country,
        PaymentProviderCountry.CoverageStatus.SUSPENDED,
    )


@transaction.atomic
def restrict_payment_provider_country(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Restrict country coverage and make it unavailable for payment use."""
    return set_payment_provider_country_status(
        country,
        PaymentProviderCountry.CoverageStatus.RESTRICTED,
    )


@transaction.atomic
def set_payment_provider_country_operation_support(
    country: PaymentProviderCountry,
    *,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
) -> PaymentProviderCountry:
    """Update the payment operations supported in a country."""
    updates = {
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
    }

    updates = {
        field: value
        for field, value in updates.items()
        if value is not None
    }

    if not updates:
        return _get_persisted_payment_provider_country(country)

    return update_payment_provider_country(country, **updates)


@transaction.atomic
def update_payment_provider_country_effective_period(
    country: PaymentProviderCountry,
    *,
    effective_from: datetime | None = None,
    effective_until: datetime | None = None,
) -> PaymentProviderCountry:
    """Update the effective start and expiration dates for country coverage."""
    return update_payment_provider_country(
        country,
        effective_from=effective_from,
        effective_until=effective_until,
    )


@transaction.atomic
def update_payment_provider_country_metadata(
    country: PaymentProviderCountry,
    metadata: Mapping[str, Any],
    *,
    replace: bool = False,
) -> PaymentProviderCountry:
    """Merge metadata into a country record or replace it entirely."""
    if not isinstance(metadata, Mapping):
        raise ValidationError(
            {"metadata": _("Metadata must be supplied as a mapping.")}
        )

    if not isinstance(replace, bool):
        raise ValidationError(
            {"replace": _("Replace must be a boolean.")}
        )

    current_country = _get_persisted_payment_provider_country(country)
    updated_metadata = dict(metadata)

    if not replace:
        updated_metadata = {
            **current_country.metadata,
            **updated_metadata,
        }

    current_country.metadata = updated_metadata
    current_country.full_clean()
    current_country.save(update_fields=["metadata", "updated_at"])

    return current_country


@transaction.atomic
def remove_payment_provider_country_metadata_keys(
    country: PaymentProviderCountry,
    keys: Iterable[str],
) -> PaymentProviderCountry:
    """Remove selected keys from country coverage metadata."""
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

    current_country = _get_persisted_payment_provider_country(country)
    updated_metadata = dict(current_country.metadata)

    for key in normalized_keys:
        updated_metadata.pop(key, None)

    current_country.metadata = updated_metadata
    current_country.full_clean()
    current_country.save(update_fields=["metadata", "updated_at"])

    return current_country


def clear_payment_provider_country_metadata(
    country: PaymentProviderCountry,
) -> PaymentProviderCountry:
    """Remove all metadata from a country coverage record."""
    return update_payment_provider_country_metadata(
        country,
        {},
        replace=True,
    )


@transaction.atomic
def update_payment_provider_country_display_order(
    country: PaymentProviderCountry,
    display_order: int,
) -> PaymentProviderCountry:
    """Update a country coverage record's display order."""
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

    return update_payment_provider_country(
        country,
        display_order=display_order,
    )


@transaction.atomic
def update_payment_provider_country_provider(
    country: PaymentProviderCountry,
    provider: Any,
) -> PaymentProviderCountry:
    """Assign country coverage to another persisted payment provider."""
    return update_payment_provider_country(
        country,
        provider=provider,
    )


@transaction.atomic
def bulk_activate_payment_provider_countries(
    countries: Iterable[PaymentProviderCountry],
) -> int:
    """Activate multiple country coverage records atomically."""
    return _bulk_update_payment_provider_country_active_state(
        countries,
        is_active=True,
    )


@transaction.atomic
def bulk_deactivate_payment_provider_countries(
    countries: Iterable[PaymentProviderCountry],
) -> int:
    """Deactivate multiple country coverage records atomically."""
    return _bulk_update_payment_provider_country_active_state(
        countries,
        is_active=False,
    )


def _bulk_update_payment_provider_country_active_state(
    countries: Iterable[PaymentProviderCountry],
    *,
    is_active: bool,
) -> int:
    """Apply an active-state change to a collection of country records."""
    if isinstance(countries, (str, bytes)):
        raise ValidationError(
            _("Payment provider countries must be supplied as an iterable.")
        )

    try:
        country_items = list(countries)
    except TypeError as exc:
        raise ValidationError(
            _("Payment provider countries must be supplied as an iterable.")
        ) from exc

    if any(
        not isinstance(item, PaymentProviderCountry)
        for item in country_items
    ):
        raise ValidationError(
            _("Every item must be a payment provider country instance.")
        )

    country_ids = {
        item.pk
        for item in country_items
        if item.pk is not None
    }

    if not country_ids:
        return 0

    with transaction.atomic():
        locked_countries = list(
            PaymentProviderCountry.objects.select_for_update()
            .select_related("provider", "provider__provider_type")
            .filter(pk__in=country_ids)
        )

        if len(locked_countries) != len(country_ids):
            raise ValidationError(
                _("One or more payment provider country records no longer exist.")
            )

        changed_countries = []

        for country in locked_countries:
            if country.is_active == is_active:
                continue

            country.is_active = is_active

            if is_active:
                _validate_country_activation(country)

            country.full_clean()
            changed_countries.append(country)

        if changed_countries:
            PaymentProviderCountry.objects.bulk_update(
                changed_countries,
                ["is_active", "updated_at"],
            )

        return len(changed_countries)


def get_payment_provider_country_service_data(
    country: PaymentProviderCountry,
) -> dict[str, Any]:
    """Return a normalized dictionary representation of country coverage."""
    if not isinstance(country, PaymentProviderCountry):
        raise ValidationError(
            _("A valid payment provider country instance is required.")
        )

    return {
        "id": str(country.pk),
        "provider_id": str(country.provider_id),
        "provider_code": country.provider.code,
        "provider_name": country.provider.name,
        "country_code": country.country_code,
        "country_name": country.country_name,
        "alpha3_code": country.alpha3_code,
        "numeric_code": country.numeric_code,
        "status": country.status,
        "status_display": country.get_status_display(),
        "is_active": country.is_active,
        "is_currently_effective": country.is_currently_effective,
        "is_available": country.is_available,
        "supports_collections": country.supports_collections,
        "supports_payouts": country.supports_payouts,
        "supports_refunds": country.supports_refunds,
        "supports_cross_border": country.supports_cross_border,
        "display_order": country.display_order,
        "effective_from": country.effective_from,
        "effective_until": country.effective_until,
        "metadata": dict(country.metadata),
        "created_at": country.created_at,
        "updated_at": country.updated_at,
    }


def validate_payment_provider_country_data(
    **data: Any,
) -> dict[str, Any]:
    """Validate and normalize country coverage data without persisting it."""
    normalized_data = _validate_payment_provider_country_data(data)

    candidate = PaymentProviderCountry(**normalized_data)
    candidate.full_clean(
        validate_unique=False,
        validate_constraints=False,
    )

    return normalized_data


def validate_payment_provider_country_instance(
    country: PaymentProviderCountry,
) -> bool:
    """Validate a payment provider country coverage instance."""
    _validate_payment_provider_country_instance(country)
    return True


def get_payment_provider_country_by_id_or_raise(
    country_id: Any,
) -> PaymentProviderCountry:
    """Retrieve country coverage by primary key or raise ValidationError."""
    return _get_payment_provider_country_or_raise(country_id)


def get_payment_provider_country_by_provider_and_code_or_raise(
    provider_id: Any,
    country_code: str,
) -> PaymentProviderCountry:
    """Retrieve provider coverage by country code or raise ValidationError."""
    country = get_payment_provider_country_by_provider_and_code(
        provider_id,
        country_code,
    )

    if country is None:
        raise ValidationError(
            {
                "country_code": _(
                    "The requested country coverage does not exist for "
                    "this payment provider."
                )
            }
        )

    return country


def get_payment_provider_country_by_code_or_none(
    country_code: str,
) -> PaymentProviderCountry | None:
    """Retrieve the first country coverage record matching a country code."""
    return get_payment_provider_country_by_code(country_code)


def get_payment_provider_countries_for_management(
    *,
    include_inactive: bool = True,
    provider_id: Any = None,
):
    """Retrieve country coverage records for administrative management."""
    queryset = get_payment_provider_countries()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

    return queryset


def get_payment_provider_countries_for_selection(
    *,
    provider_id: Any = None,
    operation: str | None = None,
):
    """Retrieve currently available countries for payment selection."""
    if operation is not None and operation not in PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS:
        return get_payment_provider_countries().none()

    return get_available_payment_provider_countries(
        provider_id=provider_id,
        operation=operation,
    )


def get_payment_provider_countries_for_export(
    *,
    include_inactive: bool = False,
    provider_id: Any = None,
):
    """Retrieve country coverage records for data export."""
    queryset = get_payment_provider_countries()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

    return queryset


def get_payment_provider_country_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, Any]:
    """Return aggregate country coverage statistics."""
    return {
        "total": get_payment_provider_country_count(provider_id),
        "by_status": get_payment_provider_country_status_counts(provider_id),
        "by_operation": get_payment_provider_country_operation_counts(
            provider_id
        ),
    }


def get_payment_provider_country_status_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return country coverage counts grouped by status."""
    return get_payment_provider_country_status_counts(provider_id)


def get_payment_provider_country_operation_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return country coverage counts grouped by supported operation."""
    return get_payment_provider_country_operation_counts(provider_id)


def get_payment_provider_country_counts_by_status(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return counts for statuses represented in the database."""
    return get_payment_provider_country_count_by_status(provider_id)


def get_payment_provider_country_counts_by_country():
    """Return coverage record counts grouped by country code and name."""
    return get_payment_provider_country_count_by_country()


def get_payment_provider_country_counts_by_provider():
    """Return coverage record counts grouped by payment provider."""
    return get_payment_provider_country_count_by_provider()


def get_payment_provider_countries_by_provider_service(
    provider_id: Any,
):
    """Retrieve all country coverage records belonging to a provider."""
    return get_payment_provider_countries_by_provider(provider_id)


def get_payment_provider_countries_by_status_service(
    status: str,
):
    """Retrieve country coverage records matching a status."""
    if (
        not isinstance(status, str)
        or status not in PaymentProviderCountry.CoverageStatus.values
    ):
        raise ValidationError(
            {"status": _("Select a valid country coverage status.")}
        )

    return get_payment_provider_countries_by_status(status)


def get_payment_provider_countries_by_country_code_service(
    country_code: str,
):
    """Retrieve all provider coverage records matching a country code."""
    if not isinstance(country_code, str) or not country_code.strip():
        return get_payment_provider_countries().none()

    return get_payment_provider_countries_by_country_code(country_code)


def get_active_payment_provider_countries_service():
    """Retrieve country coverage records marked active with ACTIVE status."""
    return get_active_payment_provider_countries()


def get_available_payment_provider_countries_service(
    *,
    provider_id: Any = None,
    country_code: str | None = None,
    operation: str | None = None,
):
    """Retrieve currently available country coverage records."""
    if operation is not None and operation not in PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS:
        return get_payment_provider_countries().none()

    return get_available_payment_provider_countries(
        provider_id=provider_id,
        country_code=country_code,
        operation=operation,
    )


def get_effective_payment_provider_countries_service(
    *,
    provider_id: Any = None,
):
    """Retrieve records whose effective period includes the current time."""
    return get_effective_payment_provider_countries(provider_id)


def get_expired_payment_provider_countries_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage records whose expiration has passed."""
    return get_expired_payment_provider_countries(provider_id)


def get_future_payment_provider_countries_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage records whose effective start is in future."""
    return get_future_payment_provider_countries(provider_id)


def get_payment_provider_countries_supporting_operation(
    operation: str,
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage records configured for a payment operation."""
    if operation not in PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS:
        return get_payment_provider_countries().none()

    return get_payment_provider_countries_for_operation(
        operation,
        provider_id=provider_id,
    )


def get_payment_provider_countries_supporting_collections_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage configured to support collections."""
    return get_payment_provider_countries_supporting_collections(provider_id)


def get_payment_provider_countries_supporting_payouts_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage configured to support payouts."""
    return get_payment_provider_countries_supporting_payouts(provider_id)


def get_payment_provider_countries_supporting_refunds_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage configured to support refunds."""
    return get_payment_provider_countries_supporting_refunds(provider_id)


def get_payment_provider_countries_supporting_cross_border_service(
    *,
    provider_id: Any = None,
):
    """Retrieve country coverage configured for cross-border payments."""
    return get_payment_provider_countries_supporting_cross_border(provider_id)


def get_payment_provider_countries_for_operation_service(
    operation: str,
    *,
    provider_id: Any = None,
    available_only: bool = False,
):
    """Retrieve country coverage configured for a payment operation."""
    if not isinstance(available_only, bool):
        raise ValidationError(
            {"available_only": _("Available-only must be a boolean.")}
        )

    if operation not in PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS:
        return get_payment_provider_countries().none()

    return get_payment_provider_countries_for_operation(
        operation,
        provider_id=provider_id,
        available_only=available_only,
    )


def search_payment_provider_countries_for_management(
    search_term: str | None,
):
    """Search coverage by country identifiers, name, or provider details."""
    return search_payment_provider_countries(search_term)


def filter_payment_provider_countries_for_management(
    queryset=None,
    **filters: Any,
):
    """Filter country coverage using supported management criteria."""
    allowed_filters = {
        "provider_id",
        "country_code",
        "country_name",
        "status",
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "effective_only",
        "available_only",
    }

    unknown_filters = set(filters) - allowed_filters

    if unknown_filters:
        raise ValidationError(
            {
                "filters": _(
                    "Unsupported payment provider country filters: %(filters)s."
                )
                % {"filters": ", ".join(sorted(unknown_filters))}
            }
        )

    for field in PAYMENT_PROVIDER_COUNTRY_BOOLEAN_FIELDS:
        if field in filters and not isinstance(filters[field], bool):
            raise ValidationError(
                {field: _("This value must be a boolean.")}
            )

    for field in {"effective_only", "available_only"}:
        if field in filters and not isinstance(filters[field], bool):
            raise ValidationError(
                {field: _("This value must be a boolean.")}
            )

    if "status" in filters and filters["status"] is not None:
        status = filters["status"]

        if (
            not isinstance(status, str)
            or status not in PaymentProviderCountry.CoverageStatus.values
        ):
            raise ValidationError(
                {"status": _("Select a valid country coverage status.")}
            )

    return filter_payment_provider_countries(
        queryset,
        **filters,
    )


def get_payment_provider_country_display_list_service(
    *,
    provider_id: Any = None,
    active_only: bool = False,
):
    """Retrieve country coverage records ordered for display."""
    if not isinstance(active_only, bool):
        raise ValidationError(
            {"active_only": _("Active-only must be a boolean.")}
        )

    return get_payment_provider_country_display_list(
        provider_id,
        active_only=active_only,
    )


def get_payment_provider_country_count_service(
    *,
    provider_id: Any = None,
) -> int:
    """Return the number of country coverage records."""
    return get_payment_provider_country_count(provider_id)


def payment_provider_country_exists_service(
    provider_id: Any,
    country_code: str,
) -> bool:
    """Check whether a provider already has coverage for a country."""
    return payment_provider_country_exists(
        provider_id,
        country_code,
    )


def payment_provider_country_is_available_service(
    provider_id: Any,
    country_code: str,
    *,
    operation: str | None = None,
) -> bool:
    """Check whether a provider can perform an operation in a country."""
    if operation is not None and operation not in PAYMENT_PROVIDER_COUNTRY_OPERATION_FIELDS:
        return False

    return payment_provider_country_is_available(
        provider_id,
        country_code,
        operation=operation,
    )


def get_payment_provider_country_queryset_for_service():
    """Return the optimized base country coverage queryset."""
    return get_payment_provider_country_queryset()


def get_payment_provider_countries_queryset_for_service():
    """Return all country coverage records using the optimized selector."""
    return get_payment_provider_countries()


def get_payment_provider_country_by_identifier(
    identifier: Any,
) -> PaymentProviderCountry | None:
    """Retrieve country coverage by primary key without raising an error."""
    return get_payment_provider_country_by_id(identifier)