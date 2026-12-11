from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_providers.models.provider_coverage.payment_provider_region import (
    PaymentProviderRegion,
)
from core.finance.payment_providers.selectors.provider_coverage import (
    payment_provider_region_selector as selector,
)


PaymentProviderRegionModel = PaymentProviderRegion

UPDATE_FIELDS = frozenset(
    {
        "region_code",
        "region_name",
        "region_type",
        "description",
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

OPERATION_FIELDS = {
    "collections": "supports_collections",
    "payouts": "supports_payouts",
    "refunds": "supports_refunds",
    "cross_border": "supports_cross_border",
}

REQUIREMENT_FIELDS = frozenset(
    {
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
    }
)


def _validation_error(field: str, message: str) -> ValidationError:
    return ValidationError({field: message})


def _normalize_region_id(region_id: Any) -> UUID:
    if isinstance(region_id, UUID):
        return region_id

    try:
        return UUID(str(region_id))
    except (TypeError, ValueError, AttributeError):
        raise _validation_error("id", "A valid payment provider region ID is required.")


def _get_region(
    region: PaymentProviderRegion | UUID | str,
    *,
    for_update: bool = False,
) -> PaymentProviderRegion:
    if isinstance(region, PaymentProviderRegion):
        region_id = region.pk
    else:
        region_id = region

    if not region_id:
        raise _validation_error("id", "A payment provider region ID is required.")

    normalized_id = _normalize_region_id(region_id)
    queryset = selector.get_payment_provider_region_queryset()

    if for_update:
        queryset = queryset.select_for_update()

    instance = queryset.filter(pk=normalized_id).first()

    if instance is None:
        raise _validation_error(
            "id",
            "The requested payment provider region does not exist.",
        )

    return instance


def _save_region(region: PaymentProviderRegion) -> PaymentProviderRegion:
    try:
        region.full_clean()
        region.save()
    except IntegrityError as exc:
        raise ValidationError(
            "The payment provider region could not be saved because it conflicts "
            "with an existing record."
        ) from exc

    return region


def _validate_metadata(metadata: Any) -> dict:
    if not isinstance(metadata, dict):
        raise _validation_error(
            "metadata",
            "Region coverage metadata must be a JSON object.",
        )

    return metadata


@transaction.atomic
def create_payment_provider_region(
    *,
    provider=None,
    provider_id=None,
    region_code: str,
    region_name: str,
    region_type: str = PaymentProviderRegion.RegionType.OTHER,
    description: str = "",
    status: str = PaymentProviderRegion.CoverageStatus.PENDING,
    is_active: bool = False,
    supports_collections: bool = True,
    supports_payouts: bool = False,
    supports_refunds: bool = True,
    supports_cross_border: bool = False,
    display_order: int = 0,
    effective_from=None,
    effective_until=None,
    metadata: dict | None = None,
) -> PaymentProviderRegion:
    """Create and validate a payment provider region coverage record."""
    if provider is not None and provider_id is not None:
        if str(provider.pk) != str(provider_id):
            raise _validation_error(
                "provider",
                "The provider and provider_id arguments identify different providers.",
            )

    if provider is None and provider_id is None:
        raise _validation_error(
            "provider",
            "A payment provider or provider ID is required.",
        )

    if metadata is None:
        metadata = {}

    _validate_metadata(metadata)

    region = PaymentProviderRegion(
        provider=provider,
        provider_id=provider_id if provider is None else provider.pk,
        region_code=region_code,
        region_name=region_name,
        region_type=region_type,
        description=description,
        status=status,
        is_active=is_active,
        supports_collections=supports_collections,
        supports_payouts=supports_payouts,
        supports_refunds=supports_refunds,
        supports_cross_border=supports_cross_border,
        display_order=display_order,
        effective_from=effective_from,
        effective_until=effective_until,
        metadata=metadata,
    )

    return _save_region(region)


@transaction.atomic
def update_payment_provider_region(
    region: PaymentProviderRegion | UUID | str,
    update_data: dict | None = None,
    **kwargs,
) -> PaymentProviderRegion:
    """
    Update an existing region using explicitly supported mutable fields.

    Values supplied as keyword arguments take precedence over values in
    update_data. Provider reassignment is intentionally not supported.
    """
    if update_data is not None and not isinstance(update_data, dict):
        raise _validation_error("update_data", "Update data must be a dictionary.")

    changes = dict(update_data or {})
    changes.update(kwargs)

    unsupported_fields = set(changes) - UPDATE_FIELDS
    if unsupported_fields:
        raise _validation_error(
            "update_data",
            "Unsupported payment provider region fields: "
            + ", ".join(sorted(unsupported_fields)),
        )

    if "metadata" in changes:
        _validate_metadata(changes["metadata"])

    instance = _get_region(region, for_update=True)

    for field_name, value in changes.items():
        setattr(instance, field_name, value)

    if not changes:
        return instance

    return _save_region(instance)


@transaction.atomic
def activate_payment_provider_region(
    region: PaymentProviderRegion | UUID | str,
) -> PaymentProviderRegion:
    """Activate region coverage after validating its provider and effective period."""
    instance = _get_region(region, for_update=True)
    instance.status = PaymentProviderRegion.CoverageStatus.ACTIVE
    instance.is_active = True

    return _save_region(instance)


@transaction.atomic
def deactivate_payment_provider_region(
    region: PaymentProviderRegion | UUID | str,
    *,
    status: str = PaymentProviderRegion.CoverageStatus.INACTIVE,
) -> PaymentProviderRegion:
    """Deactivate region coverage and assign a non-active coverage status."""
    allowed_statuses = {
        PaymentProviderRegion.CoverageStatus.INACTIVE,
        PaymentProviderRegion.CoverageStatus.PENDING,
        PaymentProviderRegion.CoverageStatus.SUSPENDED,
        PaymentProviderRegion.CoverageStatus.RESTRICTED,
    }

    if status not in allowed_statuses:
        raise _validation_error(
            "status",
            "Deactivation requires an INACTIVE, PENDING, SUSPENDED, or "
            "RESTRICTED status.",
        )

    instance = _get_region(region, for_update=True)
    instance.status = status
    instance.is_active = False

    return _save_region(instance)


@transaction.atomic
def set_payment_provider_region_status(
    region: PaymentProviderRegion | UUID | str,
    status: str,
) -> PaymentProviderRegion:
    """Set the coverage status while keeping is_active consistent."""
    if status not in PaymentProviderRegion.CoverageStatus.values:
        raise _validation_error("status", "Invalid payment provider region status.")

    if status == PaymentProviderRegion.CoverageStatus.ACTIVE:
        return activate_payment_provider_region(region)

    return deactivate_payment_provider_region(region, status=status)


@transaction.atomic
def delete_payment_provider_region(
    region: PaymentProviderRegion | UUID | str,
) -> None:
    """Delete a region coverage record."""
    instance = _get_region(region, for_update=True)

    try:
        instance.delete()
    except IntegrityError as exc:
        raise ValidationError(
            "The payment provider region cannot be deleted because it is "
            "referenced by other records."
        ) from exc


@transaction.atomic
def update_payment_provider_region_metadata(
    region: PaymentProviderRegion | UUID | str,
    metadata: dict,
    *,
    merge: bool = False,
) -> PaymentProviderRegion:
    """Replace or merge a region's JSON metadata."""
    _validate_metadata(metadata)
    instance = _get_region(region, for_update=True)

    if merge:
        current_metadata = dict(instance.metadata or {})
        current_metadata.update(metadata)
        instance.metadata = current_metadata
    else:
        instance.metadata = dict(metadata)

    return _save_region(instance)


@transaction.atomic
def update_payment_provider_region_effective_period(
    region: PaymentProviderRegion | UUID | str,
    *,
    effective_from=None,
    effective_until=None,
) -> PaymentProviderRegion:
    """Update the effective start and expiration boundaries."""
    instance = _get_region(region, for_update=True)
    instance.effective_from = effective_from
    instance.effective_until = effective_until

    return _save_region(instance)


@transaction.atomic
def update_payment_provider_region_operations(
    region: PaymentProviderRegion | UUID | str,
    *,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
) -> PaymentProviderRegion:
    """Update the payment operations supported in a region."""
    changes = {
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
    }

    return update_payment_provider_region(
        region,
        **{
            field_name: value
            for field_name, value in changes.items()
            if value is not None
        },
    )


@transaction.atomic
def set_payment_provider_region_display_order(
    region: PaymentProviderRegion | UUID | str,
    display_order: int,
) -> PaymentProviderRegion:
    """Set a region's non-negative display order."""
    if isinstance(display_order, bool) or not isinstance(display_order, int):
        raise _validation_error("display_order", "Display order must be an integer.")

    if display_order < 0:
        raise _validation_error(
            "display_order",
            "Display order cannot be negative.",
        )

    instance = _get_region(region, for_update=True)
    instance.display_order = display_order

    return _save_region(instance)


def get_payment_provider_region_queryset() -> QuerySet:
    return selector.get_payment_provider_region_queryset()


def get_payment_provider_region_by_id(region_id) -> PaymentProviderRegion | None:
    return selector.get_payment_provider_region_by_id(region_id)


def get_payment_provider_region_by_code(
    provider_id,
    region_code: str,
) -> PaymentProviderRegion | None:
    return selector.get_payment_provider_region_by_code(provider_id, region_code)


def get_payment_provider_region_by_name(
    provider_id,
    region_name: str,
) -> PaymentProviderRegion | None:
    return selector.get_payment_provider_region_by_name(provider_id, region_name)


def list_payment_provider_regions() -> QuerySet:
    return selector.list_payment_provider_regions()


def list_payment_provider_regions_by_provider(provider_id) -> QuerySet:
    return selector.list_payment_provider_regions_by_provider(provider_id)


def list_active_payment_provider_regions() -> QuerySet:
    return selector.list_active_payment_provider_regions()


def list_inactive_payment_provider_regions() -> QuerySet:
    return selector.list_inactive_payment_provider_regions()


def list_available_payment_provider_regions() -> QuerySet:
    return selector.list_available_payment_provider_regions()


def list_unavailable_payment_provider_regions() -> QuerySet:
    return selector.list_unavailable_payment_provider_regions()


def list_payment_provider_regions_by_status(status: str) -> QuerySet:
    return selector.list_payment_provider_regions_by_status(status)


def list_payment_provider_regions_by_type(region_type: str) -> QuerySet:
    return selector.list_payment_provider_regions_by_type(region_type)


def list_payment_provider_regions_supporting_collections() -> QuerySet:
    return selector.list_payment_provider_regions_supporting_collections()


def list_payment_provider_regions_supporting_payouts() -> QuerySet:
    return selector.list_payment_provider_regions_supporting_payouts()


def list_payment_provider_regions_supporting_refunds() -> QuerySet:
    return selector.list_payment_provider_regions_supporting_refunds()


def list_payment_provider_regions_supporting_cross_border() -> QuerySet:
    return selector.list_payment_provider_regions_supporting_cross_border()


def list_payment_provider_regions_effective_now() -> QuerySet:
    return selector.list_payment_provider_regions_effective_now()


def list_payment_provider_regions_not_yet_effective() -> QuerySet:
    return selector.list_payment_provider_regions_not_yet_effective()


def list_expired_payment_provider_regions() -> QuerySet:
    return selector.list_expired_payment_provider_regions()


def list_payment_provider_regions_without_effective_period() -> QuerySet:
    return selector.list_payment_provider_regions_without_effective_period()


def list_payment_provider_regions_by_operation(operation: str) -> QuerySet:
    return selector.list_payment_provider_regions_by_operation(operation)


def filter_payment_provider_regions(
    queryset: QuerySet | None = None,
    *,
    provider_id=None,
    region_code: str | None = None,
    region_name: str | None = None,
    region_type: str | None = None,
    status: str | None = None,
    is_active: bool | None = None,
    supports_collections: bool | None = None,
    supports_payouts: bool | None = None,
    supports_refunds: bool | None = None,
    supports_cross_border: bool | None = None,
    effective_now: bool | None = None,
    search: str | None = None,
) -> QuerySet:
    return selector.filter_payment_provider_regions(
        queryset,
        provider_id=provider_id,
        region_code=region_code,
        region_name=region_name,
        region_type=region_type,
        status=status,
        is_active=is_active,
        supports_collections=supports_collections,
        supports_payouts=supports_payouts,
        supports_refunds=supports_refunds,
        supports_cross_border=supports_cross_border,
        effective_now=effective_now,
        search=search,
    )


def search_payment_provider_regions(search_term: str) -> QuerySet:
    return selector.search_payment_provider_regions(search_term)


def list_payment_provider_regions_by_display_order(
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_display_order(provider_id)


def list_payment_provider_regions_by_country_code(
    country_code: str,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_country_code(country_code)


def list_payment_provider_regions_by_currency_code(
    currency_code: str,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_currency_code(currency_code)


def get_payment_provider_region_codes(provider_id=None) -> list[str]:
    return selector.get_payment_provider_region_codes(provider_id)


def get_payment_provider_region_names(provider_id=None) -> list[str]:
    return selector.get_payment_provider_region_names(provider_id)


def get_payment_provider_region_types() -> list[str]:
    return selector.get_payment_provider_region_types()


def get_payment_provider_region_statuses() -> list[str]:
    return selector.get_payment_provider_region_statuses()


def get_payment_provider_region_count(provider_id=None) -> int:
    return selector.get_payment_provider_region_count(provider_id)


def get_payment_provider_region_count_by_status(
    provider_id=None,
) -> dict[str, int]:
    return selector.get_payment_provider_region_count_by_status(provider_id)


def get_payment_provider_region_count_by_type(
    provider_id=None,
) -> dict[str, int]:
    return selector.get_payment_provider_region_count_by_type(provider_id)


def get_payment_provider_region_count_by_provider() -> QuerySet:
    return selector.get_payment_provider_region_count_by_provider()


def get_payment_provider_region_operation_counts(
    provider_id=None,
) -> dict[str, int]:
    return selector.get_payment_provider_region_operation_counts(provider_id)


def payment_provider_region_exists(
    provider_id,
    region_code: str,
) -> bool:
    return selector.payment_provider_region_exists(provider_id, region_code)


def payment_provider_region_is_available(
    provider_id,
    region_code: str,
) -> bool:
    return selector.payment_provider_region_is_available(provider_id, region_code)


def get_payment_provider_region_metadata(region_id) -> dict:
    return selector.get_payment_provider_region_metadata(region_id)


def get_payment_provider_region_display_order(provider_id) -> QuerySet:
    return selector.get_payment_provider_region_display_order(provider_id)


def get_payment_provider_region_effective_period(region_id) -> dict | None:
    return selector.get_payment_provider_region_effective_period(region_id)


def list_payment_provider_regions_with_effective_start(
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_with_effective_start(provider_id)


def list_payment_provider_regions_with_expiration(
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_with_expiration(provider_id)


def list_payment_provider_regions_by_effective_expiration_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_effective_expiration_range(
        start,
        end,
        provider_id,
    )


def list_payment_provider_regions_by_created_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_created_range(
        start,
        end,
        provider_id,
    )


def list_payment_provider_regions_by_updated_range(
    start,
    end,
    provider_id=None,
) -> QuerySet:
    return selector.list_payment_provider_regions_by_updated_range(
        start,
        end,
        provider_id,
    )


__all__ = [
    "PaymentProviderRegion",
    "create_payment_provider_region",
    "update_payment_provider_region",
    "activate_payment_provider_region",
    "deactivate_payment_provider_region",
    "set_payment_provider_region_status",
    "delete_payment_provider_region",
    "update_payment_provider_region_metadata",
    "update_payment_provider_region_effective_period",
    "update_payment_provider_region_operations",
    "set_payment_provider_region_display_order",
    "get_payment_provider_region_queryset",
    "get_payment_provider_region_by_id",
    "get_payment_provider_region_by_code",
    "get_payment_provider_region_by_name",
    "list_payment_provider_regions",
    "list_payment_provider_regions_by_provider",
    "list_active_payment_provider_regions",
    "list_inactive_payment_provider_regions",
    "list_available_payment_provider_regions",
    "list_unavailable_payment_provider_regions",
    "list_payment_provider_regions_by_status",
    "list_payment_provider_regions_by_type",
    "list_payment_provider_regions_supporting_collections",
    "list_payment_provider_regions_supporting_payouts",
    "list_payment_provider_regions_supporting_refunds",
    "list_payment_provider_regions_supporting_cross_border",
    "list_payment_provider_regions_effective_now",
    "list_payment_provider_regions_not_yet_effective",
    "list_expired_payment_provider_regions",
    "list_payment_provider_regions_without_effective_period",
    "list_payment_provider_regions_by_operation",
    "filter_payment_provider_regions",
    "search_payment_provider_regions",
    "list_payment_provider_regions_by_display_order",
    "list_payment_provider_regions_by_country_code",
    "list_payment_provider_regions_by_currency_code",
    "get_payment_provider_region_codes",
    "get_payment_provider_region_names",
    "get_payment_provider_region_types",
    "get_payment_provider_region_statuses",
    "get_payment_provider_region_count",
    "get_payment_provider_region_count_by_status",
    "get_payment_provider_region_count_by_type",
    "get_payment_provider_region_count_by_provider",
    "get_payment_provider_region_operation_counts",
    "payment_provider_region_exists",
    "payment_provider_region_is_available",
    "get_payment_provider_region_metadata",
    "get_payment_provider_region_display_order",
    "get_payment_provider_region_effective_period",
    "list_payment_provider_regions_with_effective_start",
    "list_payment_provider_regions_with_expiration",
    "list_payment_provider_regions_by_effective_expiration_range",
    "list_payment_provider_regions_by_created_range",
    "list_payment_provider_regions_by_updated_range",
]