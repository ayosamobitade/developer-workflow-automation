from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_coverage.payment_provider_coverage import (
    PaymentProviderCoverage,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_coverage_selector import (
    filter_payment_provider_coverages,
    get_active_payment_provider_coverages,
    get_available_payment_provider_coverages,
    get_effective_payment_provider_coverages,
    get_expired_payment_provider_coverages,
    get_future_payment_provider_coverages,
    get_payment_provider_coverage_by_code,
    get_payment_provider_coverage_by_id,
    get_payment_provider_coverage_by_provider_and_code,
    get_payment_provider_coverage_count,
    get_payment_provider_coverage_count_by_provider,
    get_payment_provider_coverage_count_by_status,
    get_payment_provider_coverage_count_by_type,
    get_payment_provider_coverage_display_list,
    get_payment_provider_coverage_operation_counts,
    get_payment_provider_coverage_queryset,
    get_payment_provider_coverage_status_counts,
    get_payment_provider_coverage_type_counts,
    get_payment_provider_coverages,
    get_payment_provider_coverages_by_provider,
    get_payment_provider_coverages_by_status,
    get_payment_provider_coverages_by_type,
    get_payment_provider_coverages_for_operation,
    get_payment_provider_coverages_supporting_collections,
    get_payment_provider_coverages_supporting_cross_border,
    get_payment_provider_coverages_supporting_payouts,
    get_payment_provider_coverages_supporting_refunds,
    payment_provider_coverage_exists,
    payment_provider_coverage_is_available,
    search_payment_provider_coverages,
)


PAYMENT_PROVIDER_COVERAGE_MUTABLE_FIELDS = frozenset(
    {
        "provider",
        "provider_id",
        "name",
        "code",
        "description",
        "coverage_type",
        "status",
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "effective_from",
        "effective_until",
        "display_order",
        "metadata",
    }
)

PAYMENT_PROVIDER_COVERAGE_REQUIRED_FIELDS = frozenset(
    {"provider", "name", "code"}
)

PAYMENT_PROVIDER_COVERAGE_BOOLEAN_FIELDS = frozenset(
    {
        "is_active",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
    }
)

PAYMENT_PROVIDER_COVERAGE_STRING_FIELDS = frozenset(
    {"name", "code", "description"}
)

PAYMENT_PROVIDER_COVERAGE_DATETIME_FIELDS = frozenset(
    {"effective_from", "effective_until"}
)

PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS = {
    "collections": "supports_collections",
    "payouts": "supports_payouts",
    "refunds": "supports_refunds",
    "cross_border": "supports_cross_border",
}


def _validate_payment_provider_coverage_data(
    data: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate and normalize payment provider coverage input data."""
    if not isinstance(data, Mapping):
        raise ValidationError(
            _("Payment provider coverage data must be supplied as a mapping.")
        )

    normalized = dict(data)
    unknown_fields = set(normalized) - PAYMENT_PROVIDER_COVERAGE_MUTABLE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                "fields": _(
                    "Unsupported payment provider coverage fields: %(fields)s."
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

    for field in PAYMENT_PROVIDER_COVERAGE_STRING_FIELDS:
        if field not in normalized:
            continue

        value = normalized[field]

        if not isinstance(value, str):
            raise ValidationError(
                {field: _("This value must be a string.")}
            )

        value = value.strip()

        if field in {"name", "code"} and not value:
            raise ValidationError(
                {field: _("This field cannot be empty.")}
            )

        if field == "code":
            value = value.upper()

        normalized[field] = value

    for field in PAYMENT_PROVIDER_COVERAGE_BOOLEAN_FIELDS:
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

    if "coverage_type" in normalized:
        coverage_type = normalized["coverage_type"]

        if (
            not isinstance(coverage_type, str)
            or coverage_type not in PaymentProviderCoverage.CoverageType.values
        ):
            raise ValidationError(
                {
                    "coverage_type": _(
                        "Select a valid payment provider coverage type."
                    )
                }
            )

    if "status" in normalized:
        status = normalized["status"]

        if (
            not isinstance(status, str)
            or status not in PaymentProviderCoverage.CoverageStatus.values
        ):
            raise ValidationError(
                {
                    "status": _(
                        "Select a valid payment provider coverage status."
                    )
                }
            )

    for field in PAYMENT_PROVIDER_COVERAGE_DATETIME_FIELDS:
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
            {"metadata": _("Coverage metadata must be a dictionary.")}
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
                        "be assigned to coverage."
                    )
                }
            )

    if "provider_id" in normalized and normalized["provider_id"] is None:
        raise ValidationError(
            {"provider": _("A payment provider is required.")}
        )

    return normalized


def _validate_payment_provider_coverage_instance(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Validate a payment provider coverage instance."""
    if not isinstance(coverage, PaymentProviderCoverage):
        raise ValidationError(
            _("A valid payment provider coverage instance is required.")
        )

    coverage.full_clean()
    return coverage


def _get_payment_provider_coverage_or_raise(
    identifier: Any,
) -> PaymentProviderCoverage:
    """Retrieve a coverage record or raise ValidationError."""
    coverage = get_payment_provider_coverage_by_id(identifier)

    if coverage is None:
        raise ValidationError(
            {
                "id": _(
                    "The requested payment provider coverage record "
                    "does not exist."
                )
            }
        )

    return coverage


def _get_persisted_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Resolve a supplied coverage instance to its current database record."""
    if not isinstance(coverage, PaymentProviderCoverage):
        raise ValidationError(
            _("A valid payment provider coverage instance is required.")
        )

    if not coverage.pk:
        raise ValidationError(
            _(
                "The payment provider coverage must be saved before it "
                "can be modified."
            )
        )

    return _get_payment_provider_coverage_or_raise(coverage.pk)


def _validate_coverage_activation(
    coverage: PaymentProviderCoverage,
) -> None:
    """Validate all conditions required to activate provider coverage."""
    if coverage.status != PaymentProviderCoverage.CoverageStatus.ACTIVE:
        raise ValidationError(
            {
                "status": _(
                    "Coverage must have an ACTIVE status before "
                    "it can be activated."
                )
            }
        )

    now = timezone.now()

    if coverage.effective_until and coverage.effective_until <= now:
        raise ValidationError(
            {"effective_until": _("Expired coverage cannot be activated.")}
        )

    if coverage.effective_from and coverage.effective_from > now:
        raise ValidationError(
            {
                "effective_from": _(
                    "Coverage cannot be activated before its effective "
                    "start date."
                )
            }
        )

    if not coverage.provider.is_active:
        raise ValidationError(
            {
                "provider": _(
                    "Coverage cannot be activated for an inactive "
                    "payment provider."
                )
            }
        )

    if not coverage.provider.is_enabled:
        raise ValidationError(
            {
                "provider": _(
                    "Coverage cannot be activated for a provider "
                    "that is not enabled for processing."
                )
            }
        )


@transaction.atomic
def create_payment_provider_coverage(
    **data: Any,
) -> PaymentProviderCoverage:
    """Validate and create a payment provider coverage record."""
    normalized_data = _validate_payment_provider_coverage_data(data)

    missing_fields = (
        PAYMENT_PROVIDER_COVERAGE_REQUIRED_FIELDS - set(normalized_data)
    )

    if missing_fields:
        raise ValidationError(
            {
                field: _("This field is required.")
                for field in sorted(missing_fields)
            }
        )

    coverage = PaymentProviderCoverage(**normalized_data)
    coverage.full_clean()
    coverage.save()

    return coverage


@transaction.atomic
def update_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
    **data: Any,
) -> PaymentProviderCoverage:
    """Update a coverage record after validating its changes."""
    current_coverage = _get_persisted_payment_provider_coverage(coverage)
    normalized_data = _validate_payment_provider_coverage_data(data)

    if not normalized_data:
        return current_coverage

    for field, value in normalized_data.items():
        setattr(current_coverage, field, value)

    current_coverage.full_clean()
    current_coverage.save()

    return current_coverage


def update_payment_provider_coverage_fields(
    coverage: PaymentProviderCoverage,
    fields: Mapping[str, Any],
) -> PaymentProviderCoverage:
    """Update a coverage record using a mapping of field names."""
    if not isinstance(fields, Mapping):
        raise ValidationError(
            _("Payment provider coverage updates must be supplied as a mapping.")
        )

    return update_payment_provider_coverage(coverage, **dict(fields))


@transaction.atomic
def delete_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> bool:
    """Delete a payment provider coverage record."""
    current_coverage = _get_persisted_payment_provider_coverage(coverage)
    current_coverage.delete()
    return True


@transaction.atomic
def activate_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Activate a coverage record for payment operations."""
    current_coverage = _get_persisted_payment_provider_coverage(coverage)

    if current_coverage.is_active:
        return current_coverage

    current_coverage.is_active = True
    _validate_coverage_activation(current_coverage)
    current_coverage.full_clean()
    current_coverage.save(update_fields=["is_active", "updated_at"])

    return current_coverage


@transaction.atomic
def deactivate_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Deactivate a provider coverage record."""
    current_coverage = _get_persisted_payment_provider_coverage(coverage)

    if not current_coverage.is_active:
        return current_coverage

    current_coverage.is_active = False
    current_coverage.full_clean()
    current_coverage.save(update_fields=["is_active", "updated_at"])

    return current_coverage


@transaction.atomic
def set_payment_provider_coverage_status(
    coverage: PaymentProviderCoverage,
    status: str,
) -> PaymentProviderCoverage:
    """Change the status of a provider coverage record."""
    if (
        not isinstance(status, str)
        or status not in PaymentProviderCoverage.CoverageStatus.values
    ):
        raise ValidationError(
            {"status": _("Select a valid payment provider coverage status.")}
        )

    current_coverage = _get_persisted_payment_provider_coverage(coverage)

    if current_coverage.status == status:
        return current_coverage

    current_coverage.status = status

    if status != PaymentProviderCoverage.CoverageStatus.ACTIVE:
        current_coverage.is_active = False

    current_coverage.full_clean()
    current_coverage.save(
        update_fields=["status", "is_active", "updated_at"]
    )

    return current_coverage


@transaction.atomic
def approve_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
    *,
    activate: bool = False,
) -> PaymentProviderCoverage:
    """Approve pending coverage and optionally activate it."""
    if not isinstance(activate, bool):
        raise ValidationError(
            {"activate": _("Activate must be a boolean.")}
        )

    current_coverage = _get_persisted_payment_provider_coverage(coverage)
    current_coverage.status = PaymentProviderCoverage.CoverageStatus.ACTIVE

    if activate:
        current_coverage.is_active = True
        _validate_coverage_activation(current_coverage)

    current_coverage.full_clean()
    current_coverage.save(
        update_fields=["status", "is_active", "updated_at"]
    )

    return current_coverage


@transaction.atomic
def suspend_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Suspend coverage and make it unavailable for payment use."""
    return set_payment_provider_coverage_status(
        coverage,
        PaymentProviderCoverage.CoverageStatus.SUSPENDED,
    )


@transaction.atomic
def restrict_payment_provider_coverage(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Restrict coverage and make it unavailable for payment use."""
    return set_payment_provider_coverage_status(
        coverage,
        PaymentProviderCoverage.CoverageStatus.RESTRICTED,
    )


@transaction.atomic
def set_payment_provider_coverage_operation_support(
    coverage: PaymentProviderCoverage,
    *,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
) -> PaymentProviderCoverage:
    """Update the payment operations supported by a coverage record."""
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
        return _get_persisted_payment_provider_coverage(coverage)

    return update_payment_provider_coverage(coverage, **updates)


@transaction.atomic
def update_payment_provider_coverage_effective_period(
    coverage: PaymentProviderCoverage,
    *,
    effective_from: datetime | None = None,
    effective_until: datetime | None = None,
) -> PaymentProviderCoverage:
    """Update the effective start and expiration dates for coverage."""
    return update_payment_provider_coverage(
        coverage,
        effective_from=effective_from,
        effective_until=effective_until,
    )


@transaction.atomic
def update_payment_provider_coverage_metadata(
    coverage: PaymentProviderCoverage,
    metadata: Mapping[str, Any],
    *,
    replace: bool = False,
) -> PaymentProviderCoverage:
    """Merge metadata into a coverage record or replace it entirely."""
    if not isinstance(metadata, Mapping):
        raise ValidationError(
            {"metadata": _("Metadata must be supplied as a mapping.")}
        )

    if not isinstance(replace, bool):
        raise ValidationError(
            {"replace": _("Replace must be a boolean.")}
        )

    current_coverage = _get_persisted_payment_provider_coverage(coverage)
    updated_metadata = dict(metadata)

    if not replace:
        updated_metadata = {
            **current_coverage.metadata,
            **updated_metadata,
        }

    current_coverage.metadata = updated_metadata
    current_coverage.full_clean()
    current_coverage.save(update_fields=["metadata", "updated_at"])

    return current_coverage


@transaction.atomic
def remove_payment_provider_coverage_metadata_keys(
    coverage: PaymentProviderCoverage,
    keys: Iterable[str],
) -> PaymentProviderCoverage:
    """Remove selected keys from provider coverage metadata."""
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

    current_coverage = _get_persisted_payment_provider_coverage(coverage)
    updated_metadata = dict(current_coverage.metadata)

    for key in normalized_keys:
        updated_metadata.pop(key, None)

    current_coverage.metadata = updated_metadata
    current_coverage.full_clean()
    current_coverage.save(update_fields=["metadata", "updated_at"])

    return current_coverage


def clear_payment_provider_coverage_metadata(
    coverage: PaymentProviderCoverage,
) -> PaymentProviderCoverage:
    """Remove all metadata from a provider coverage record."""
    return update_payment_provider_coverage_metadata(
        coverage,
        {},
        replace=True,
    )


@transaction.atomic
def update_payment_provider_coverage_display_order(
    coverage: PaymentProviderCoverage,
    display_order: int,
) -> PaymentProviderCoverage:
    """Update a provider coverage record's display order."""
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

    return update_payment_provider_coverage(
        coverage,
        display_order=display_order,
    )


@transaction.atomic
def update_payment_provider_coverage_provider(
    coverage: PaymentProviderCoverage,
    provider: Any,
) -> PaymentProviderCoverage:
    """Assign coverage to another persisted payment provider."""
    return update_payment_provider_coverage(
        coverage,
        provider=provider,
    )


@transaction.atomic
def update_payment_provider_coverage_type(
    coverage: PaymentProviderCoverage,
    coverage_type: str,
) -> PaymentProviderCoverage:
    """Change the geographic scope type of a coverage record."""
    if (
        not isinstance(coverage_type, str)
        or coverage_type not in PaymentProviderCoverage.CoverageType.values
    ):
        raise ValidationError(
            {"coverage_type": _("Select a valid coverage type.")}
        )

    return update_payment_provider_coverage(
        coverage,
        coverage_type=coverage_type,
    )


@transaction.atomic
def bulk_activate_payment_provider_coverages(
    coverages: Iterable[PaymentProviderCoverage],
) -> int:
    """Activate multiple provider coverage records atomically."""
    return _bulk_update_payment_provider_coverage_active_state(
        coverages,
        is_active=True,
    )


@transaction.atomic
def bulk_deactivate_payment_provider_coverages(
    coverages: Iterable[PaymentProviderCoverage],
) -> int:
    """Deactivate multiple provider coverage records atomically."""
    return _bulk_update_payment_provider_coverage_active_state(
        coverages,
        is_active=False,
    )


def _bulk_update_payment_provider_coverage_active_state(
    coverages: Iterable[PaymentProviderCoverage],
    *,
    is_active: bool,
) -> int:
    """Apply an active-state change to a collection of coverage records."""
    if isinstance(coverages, (str, bytes)):
        raise ValidationError(
            _("Payment provider coverages must be supplied as an iterable.")
        )

    try:
        coverage_items = list(coverages)
    except TypeError as exc:
        raise ValidationError(
            _("Payment provider coverages must be supplied as an iterable.")
        ) from exc

    if any(
        not isinstance(item, PaymentProviderCoverage)
        for item in coverage_items
    ):
        raise ValidationError(
            _("Every item must be a payment provider coverage instance.")
        )

    coverage_ids = {
        item.pk
        for item in coverage_items
        if item.pk is not None
    }

    if not coverage_ids:
        return 0

    with transaction.atomic():
        locked_coverages = list(
            PaymentProviderCoverage.objects.select_for_update()
            .select_related("provider", "provider__provider_type")
            .filter(pk__in=coverage_ids)
        )

        if len(locked_coverages) != len(coverage_ids):
            raise ValidationError(
                _(
                    "One or more payment provider coverage records "
                    "no longer exist."
                )
            )

        changed_coverages = []

        for coverage in locked_coverages:
            if coverage.is_active == is_active:
                continue

            coverage.is_active = is_active

            if is_active:
                _validate_coverage_activation(coverage)

            coverage.full_clean()
            changed_coverages.append(coverage)

        if changed_coverages:
            PaymentProviderCoverage.objects.bulk_update(
                changed_coverages,
                ["is_active", "updated_at"],
            )

        return len(changed_coverages)


def get_payment_provider_coverage_service_data(
    coverage: PaymentProviderCoverage,
) -> dict[str, Any]:
    """Return a normalized dictionary representation of provider coverage."""
    if not isinstance(coverage, PaymentProviderCoverage):
        raise ValidationError(
            _("A valid payment provider coverage instance is required.")
        )

    return {
        "id": str(coverage.pk),
        "provider_id": str(coverage.provider_id),
        "provider_code": coverage.provider.code,
        "provider_name": coverage.provider.name,
        "name": coverage.name,
        "code": coverage.code,
        "description": coverage.description,
        "coverage_type": coverage.coverage_type,
        "coverage_type_display": coverage.get_coverage_type_display(),
        "status": coverage.status,
        "status_display": coverage.get_status_display(),
        "is_active": coverage.is_active,
        "is_currently_effective": coverage.is_currently_effective,
        "is_available": coverage.is_available,
        "supports_collections": coverage.supports_collections,
        "supports_payouts": coverage.supports_payouts,
        "supports_refunds": coverage.supports_refunds,
        "supports_cross_border": coverage.supports_cross_border,
        "supported_operations": list(coverage.supported_operations),
        "display_order": coverage.display_order,
        "effective_from": coverage.effective_from,
        "effective_until": coverage.effective_until,
        "metadata": dict(coverage.metadata),
        "created_at": coverage.created_at,
        "updated_at": coverage.updated_at,
    }


def validate_payment_provider_coverage_data(
    **data: Any,
) -> dict[str, Any]:
    """Validate and normalize coverage data without persisting it."""
    normalized_data = _validate_payment_provider_coverage_data(data)

    candidate = PaymentProviderCoverage(**normalized_data)
    candidate.full_clean(
        validate_unique=False,
        validate_constraints=False,
    )

    return normalized_data


def validate_payment_provider_coverage_instance(
    coverage: PaymentProviderCoverage,
) -> bool:
    """Validate a payment provider coverage instance."""
    _validate_payment_provider_coverage_instance(coverage)
    return True


def get_payment_provider_coverage_by_id_or_raise(
    coverage_id: Any,
) -> PaymentProviderCoverage:
    """Retrieve coverage by primary key or raise ValidationError."""
    return _get_payment_provider_coverage_or_raise(coverage_id)


def get_payment_provider_coverage_by_provider_and_code_or_raise(
    provider_id: Any,
    coverage_code: str,
) -> PaymentProviderCoverage:
    """Retrieve provider coverage by code or raise ValidationError."""
    coverage = get_payment_provider_coverage_by_provider_and_code(
        provider_id,
        coverage_code,
    )

    if coverage is None:
        raise ValidationError(
            {
                "code": _(
                    "The requested coverage does not exist for "
                    "this payment provider."
                )
            }
        )

    return coverage


def get_payment_provider_coverage_by_code_or_none(
    coverage_code: str,
) -> PaymentProviderCoverage | None:
    """Retrieve the first coverage record matching a code."""
    return get_payment_provider_coverage_by_code(coverage_code)


def get_payment_provider_coverages_for_management(
    *,
    include_inactive: bool = True,
    provider_id: Any = None,
):
    """Retrieve provider coverage records for administrative management."""
    if not isinstance(include_inactive, bool):
        raise ValidationError(
            {"include_inactive": _("Include-inactive must be a boolean.")}
        )

    queryset = get_payment_provider_coverages()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
        )

    return queryset


def get_payment_provider_coverages_for_selection(
    *,
    provider_id: Any = None,
    coverage_type: str | None = None,
    operation: str | None = None,
):
    """Retrieve currently available provider coverage for payment selection."""
    if (
        operation is not None
        and operation not in PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS
    ):
        return get_payment_provider_coverages().none()

    if (
        coverage_type is not None
        and coverage_type not in PaymentProviderCoverage.CoverageType.values
    ):
        return get_payment_provider_coverages().none()

    return get_available_payment_provider_coverages(
        provider_id=provider_id,
        coverage_type=coverage_type,
        operation=operation,
    )


def get_payment_provider_coverages_for_export(
    *,
    include_inactive: bool = False,
    provider_id: Any = None,
):
    """Retrieve provider coverage records for data export."""
    if not isinstance(include_inactive, bool):
        raise ValidationError(
            {"include_inactive": _("Include-inactive must be a boolean.")}
        )

    queryset = get_payment_provider_coverages()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if not include_inactive:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
        )

    return queryset


def get_payment_provider_coverage_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, Any]:
    """Return aggregate provider coverage statistics."""
    return {
        "total": get_payment_provider_coverage_count(provider_id),
        "by_status": get_payment_provider_coverage_status_counts(provider_id),
        "by_type": get_payment_provider_coverage_type_counts(provider_id),
        "by_operation": get_payment_provider_coverage_operation_counts(
            provider_id
        ),
    }


def get_payment_provider_coverage_status_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return provider coverage counts grouped by status."""
    return get_payment_provider_coverage_status_counts(provider_id)


def get_payment_provider_coverage_type_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return provider coverage counts grouped by type."""
    return get_payment_provider_coverage_type_counts(provider_id)


def get_payment_provider_coverage_operation_statistics_data(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return provider coverage counts grouped by supported operation."""
    return get_payment_provider_coverage_operation_counts(provider_id)


def get_payment_provider_coverage_counts_by_status(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return counts for statuses represented in the database."""
    return get_payment_provider_coverage_count_by_status(provider_id)


def get_payment_provider_coverage_counts_by_type(
    *,
    provider_id: Any = None,
) -> dict[str, int]:
    """Return counts for coverage types represented in the database."""
    return get_payment_provider_coverage_count_by_type(provider_id)


def get_payment_provider_coverage_counts_by_provider():
    """Return coverage record counts grouped by payment provider."""
    return get_payment_provider_coverage_count_by_provider()


def get_payment_provider_coverages_by_provider_service(
    provider_id: Any,
):
    """Retrieve all coverage records belonging to a provider."""
    return get_payment_provider_coverages_by_provider(provider_id)


def get_payment_provider_coverages_by_status_service(
    status: str,
):
    """Retrieve coverage records matching a valid status."""
    if (
        not isinstance(status, str)
        or status not in PaymentProviderCoverage.CoverageStatus.values
    ):
        raise ValidationError(
            {"status": _("Select a valid payment provider coverage status.")}
        )

    return get_payment_provider_coverages_by_status(status)


def get_payment_provider_coverages_by_type_service(
    coverage_type: str,
):
    """Retrieve coverage records matching a valid coverage type."""
    if (
        not isinstance(coverage_type, str)
        or coverage_type not in PaymentProviderCoverage.CoverageType.values
    ):
        raise ValidationError(
            {"coverage_type": _("Select a valid payment provider coverage type.")}
        )

    return get_payment_provider_coverages_by_type(coverage_type)


def get_active_payment_provider_coverages_service():
    """Retrieve coverage records marked active with ACTIVE status."""
    return get_active_payment_provider_coverages()


def get_available_payment_provider_coverages_service(
    *,
    provider_id: Any = None,
    coverage_type: str | None = None,
    operation: str | None = None,
):
    """Retrieve currently available provider coverage records."""
    if (
        operation is not None
        and operation not in PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS
    ):
        return get_payment_provider_coverages().none()

    if (
        coverage_type is not None
        and coverage_type not in PaymentProviderCoverage.CoverageType.values
    ):
        return get_payment_provider_coverages().none()

    return get_available_payment_provider_coverages(
        provider_id=provider_id,
        coverage_type=coverage_type,
        operation=operation,
    )


def get_effective_payment_provider_coverages_service(
    *,
    provider_id: Any = None,
):
    """Retrieve records whose effective period includes the current time."""
    return get_effective_payment_provider_coverages(provider_id)


def get_expired_payment_provider_coverages_service(
    *,
    provider_id: Any = None,
):
    """Retrieve provider coverage records whose expiration has passed."""
    return get_expired_payment_provider_coverages(provider_id)


def get_future_payment_provider_coverages_service(
    *,
    provider_id: Any = None,
):
    """Retrieve provider coverage records whose effective start is in future."""
    return get_future_payment_provider_coverages(provider_id)


def get_payment_provider_coverages_supporting_operation(
    operation: str,
    *,
    provider_id: Any = None,
):
    """Retrieve coverage records configured for a payment operation."""
    if operation not in PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS:
        return get_payment_provider_coverages().none()

    return get_payment_provider_coverages_for_operation(
        operation,
        provider_id=provider_id,
    )


def get_payment_provider_coverages_supporting_collections_service(
    *,
    provider_id: Any = None,
):
    """Retrieve coverage configured to support collections."""
    return get_payment_provider_coverages_supporting_collections(provider_id)


def get_payment_provider_coverages_supporting_payouts_service(
    *,
    provider_id: Any = None,
):
    """Retrieve coverage configured to support payouts."""
    return get_payment_provider_coverages_supporting_payouts(provider_id)


def get_payment_provider_coverages_supporting_refunds_service(
    *,
    provider_id: Any = None,
):
    """Retrieve coverage configured to support refunds."""
    return get_payment_provider_coverages_supporting_refunds(provider_id)


def get_payment_provider_coverages_supporting_cross_border_service(
    *,
    provider_id: Any = None,
):
    """Retrieve coverage configured for cross-border payments."""
    return get_payment_provider_coverages_supporting_cross_border(provider_id)


def get_payment_provider_coverages_for_operation_service(
    operation: str,
    *,
    provider_id: Any = None,
    available_only: bool = False,
):
    """Retrieve coverage configured for a payment operation."""
    if not isinstance(available_only, bool):
        raise ValidationError(
            {"available_only": _("Available-only must be a boolean.")}
        )

    if operation not in PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS:
        return get_payment_provider_coverages().none()

    return get_payment_provider_coverages_for_operation(
        operation,
        provider_id=provider_id,
        available_only=available_only,
    )


def search_payment_provider_coverages_for_management(
    search_term: str | None,
):
    """Search coverage by name, code, description, type, or provider details."""
    return search_payment_provider_coverages(search_term)


def filter_payment_provider_coverages_for_management(
    queryset=None,
    **filters: Any,
):
    """Filter provider coverage using supported management criteria."""
    allowed_filters = {
        "provider_id",
        "code",
        "name",
        "coverage_type",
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
                    "Unsupported payment provider coverage filters: %(filters)s."
                )
                % {"filters": ", ".join(sorted(unknown_filters))}
            }
        )

    for field in PAYMENT_PROVIDER_COVERAGE_BOOLEAN_FIELDS:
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
            or status not in PaymentProviderCoverage.CoverageStatus.values
        ):
            raise ValidationError(
                {"status": _("Select a valid payment provider coverage status.")}
            )

    if "coverage_type" in filters and filters["coverage_type"] is not None:
        coverage_type = filters["coverage_type"]

        if (
            not isinstance(coverage_type, str)
            or coverage_type not in PaymentProviderCoverage.CoverageType.values
        ):
            raise ValidationError(
                {
                    "coverage_type": _(
                        "Select a valid payment provider coverage type."
                    )
                }
            )

    return filter_payment_provider_coverages(
        queryset,
        **filters,
    )


def get_payment_provider_coverage_display_list_service(
    *,
    provider_id: Any = None,
    active_only: bool = False,
):
    """Retrieve provider coverage records ordered for display."""
    if not isinstance(active_only, bool):
        raise ValidationError(
            {"active_only": _("Active-only must be a boolean.")}
        )

    return get_payment_provider_coverage_display_list(
        provider_id,
        active_only=active_only,
    )


def get_payment_provider_coverage_count_service(
    *,
    provider_id: Any = None,
) -> int:
    """Return the number of provider coverage records."""
    return get_payment_provider_coverage_count(provider_id)


def payment_provider_coverage_exists_service(
    provider_id: Any,
    coverage_code: str,
) -> bool:
    """Check whether a provider already has a coverage code configured."""
    return payment_provider_coverage_exists(
        provider_id,
        coverage_code,
    )


def payment_provider_coverage_is_available_service(
    provider_id: Any,
    coverage_code: str,
    *,
    operation: str | None = None,
) -> bool:
    """Check whether a provider can perform an operation within a coverage."""
    if (
        operation is not None
        and operation not in PAYMENT_PROVIDER_COVERAGE_OPERATION_FIELDS
    ):
        return False

    return payment_provider_coverage_is_available(
        provider_id,
        coverage_code,
        operation=operation,
    )


def get_payment_provider_coverage_queryset_for_service():
    """Return the optimized base provider coverage queryset."""
    return get_payment_provider_coverage_queryset()


def get_payment_provider_coverages_queryset_for_service():
    """Return all coverage records using the optimized selector."""
    return get_payment_provider_coverages()


def get_payment_provider_coverage_by_identifier(
    identifier: Any,
) -> PaymentProviderCoverage | None:
    """Retrieve provider coverage by primary key without raising an error."""
    return get_payment_provider_coverage_by_id(identifier)