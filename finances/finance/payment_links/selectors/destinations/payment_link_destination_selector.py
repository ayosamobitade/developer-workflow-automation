from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)


PAYMENT_LINK_DESTINATION_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "name",
    "-name",
    "destination_type",
    "-destination_type",
    "status",
    "-status",
    "display_order",
    "-display_order",
}

PAYMENT_LINK_DESTINATION_SEARCH_FIELDS = (
    "name",
    "description",
    "url",
    "resource_type",
    "resource_id",
)

INTERNAL_DESTINATION_TYPES = (
    PaymentLinkDestination.DestinationType.PRODUCT,
    PaymentLinkDestination.DestinationType.COURSE,
    PaymentLinkDestination.DestinationType.EXAMINATION,
    PaymentLinkDestination.DestinationType.ENROLLMENT,
    PaymentLinkDestination.DestinationType.INVOICE,
    PaymentLinkDestination.DestinationType.DOCUMENT,
)


def get_payment_link_destination_queryset() -> QuerySet[PaymentLinkDestination]:
    """
    Return the base queryset for payment link destinations.

    The payment_link foreign key is selected eagerly because destination
    consumers commonly need information about the associated payment link.
    """
    return PaymentLinkDestination.objects.select_related("payment_link")


def _valid_target_query() -> Q:
    """Build the database equivalent of the model's has_valid_target property."""
    return (
        Q(
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url__gt="",
        )
        | Q(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url__gt="",
        )
        | Q(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            resource_type__gt="",
            resource_id__gt="",
        )
        | Q(
            destination_type__in=INTERNAL_DESTINATION_TYPES,
            resource_type__gt="",
            resource_id__gt="",
        )
    )


def get_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
    payment_link_ids: list[UUID | str] | None = None,
    destination_type: str | None = None,
    status: str | None = None,
    is_default: bool | None = None,
    open_in_new_tab: bool | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    has_url: bool | None = None,
    has_internal_resource: bool | None = None,
    has_valid_target: bool | None = None,
    has_metadata: bool | None = None,
    search: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    updated_after: datetime | None = None,
    updated_before: datetime | None = None,
    ordering: str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """
    Return destinations matching the supplied filters.

    Payment-link scoping is optional to support platform-level queries.
    Organization-facing and customer-facing services must enforce
    authorization and scope access to the parent payment link.
    """
    queryset = get_payment_link_destination_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if payment_link_ids is not None:
        if not payment_link_ids:
            return queryset.none()

        queryset = queryset.filter(payment_link_id__in=payment_link_ids)

    if destination_type is not None:
        queryset = queryset.filter(destination_type=destination_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if open_in_new_tab is not None:
        queryset = queryset.filter(open_in_new_tab=open_in_new_tab)

    if resource_type is not None:
        queryset = queryset.filter(resource_type=resource_type)

    if resource_id is not None:
        queryset = queryset.filter(resource_id=resource_id)

    if has_url is True:
        queryset = queryset.exclude(url="")
    elif has_url is False:
        queryset = queryset.filter(url="")

    if has_internal_resource is True:
        queryset = queryset.exclude(
            resource_type=""
        ).exclude(resource_id="")
    elif has_internal_resource is False:
        queryset = queryset.filter(
            Q(resource_type="") | Q(resource_id="")
        )

    if has_valid_target is True:
        queryset = queryset.filter(_valid_target_query())
    elif has_valid_target is False:
        queryset = queryset.exclude(_valid_target_query())

    if has_metadata is True:
        queryset = queryset.exclude(metadata={})
    elif has_metadata is False:
        queryset = queryset.filter(metadata={})

    if search:
        search_query = Q()

        for field in PAYMENT_LINK_DESTINATION_SEARCH_FIELDS:
            search_query |= Q(**{f"{field}__icontains": search})

        queryset = queryset.filter(search_query)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if ordering in PAYMENT_LINK_DESTINATION_ORDERING_FIELDS:
        queryset = queryset.order_by(ordering)

    return queryset


def get_payment_link_destination_by_id(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str | None = None,
) -> PaymentLinkDestination | None:
    """Return a destination by primary key, optionally scoped to a payment link."""
    queryset = get_payment_link_destination_queryset().filter(
        pk=destination_id
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    return queryset.first()


def get_payment_link_destinations_for_payment_link(
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations belonging to a specific payment link."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        **filters,
    )


def get_payment_link_destinations_for_payment_links(
    payment_link_ids: list[UUID | str],
    **filters: Any,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations belonging to any of the supplied payment links."""
    return get_payment_link_destinations(
        payment_link_ids=payment_link_ids,
        **filters,
    )


def get_active_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations marked active in the database."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.ACTIVE,
    )


def get_inactive_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations marked inactive in the database."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.INACTIVE,
    )


def get_archived_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return archived destinations."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.ARCHIVED,
    )


def get_default_payment_link_destination(
    payment_link_id: UUID | str,
    *,
    active_only: bool = False,
) -> PaymentLinkDestination | None:
    """Return the default destination configured for a payment link."""
    queryset = get_payment_link_destination_queryset().filter(
        payment_link_id=payment_link_id,
        is_default=True,
    )

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkDestination.Status.ACTIVE
        )

    return queryset.first()


def get_payment_link_destinations_by_type(
    destination_type: str,
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations matching a destination type."""
    filters: dict[str, Any] = {
        "destination_type": destination_type,
        "payment_link_id": payment_link_id,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_payment_link_destinations_by_status(
    status: str,
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations matching a status."""
    return get_payment_link_destinations(
        status=status,
        payment_link_id=payment_link_id,
    )


def get_external_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations configured with an external URL."""
    filters: dict[str, Any] = {
        "payment_link_id": payment_link_id,
        "has_url": True,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_internal_payment_link_destinations(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations configured with an internal resource."""
    filters: dict[str, Any] = {
        "payment_link_id": payment_link_id,
        "has_internal_resource": True,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_payment_link_destinations_with_valid_targets(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations with targets valid for their destination types."""
    filters: dict[str, Any] = {
        "payment_link_id": payment_link_id,
        "has_valid_target": True,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_payment_link_destinations_with_invalid_targets(
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations without a target valid for their destination type."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        has_valid_target=False,
    )


def get_payment_link_destinations_opening_in_new_tab(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations configured to open in a new browser tab."""
    filters: dict[str, Any] = {
        "payment_link_id": payment_link_id,
        "open_in_new_tab": True,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_payment_link_destinations_with_metadata(
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations with non-empty metadata."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        has_metadata=True,
    )


def get_payment_link_destinations_by_resource(
    resource_type: str,
    resource_id: str,
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations referencing a particular internal resource."""
    filters: dict[str, Any] = {
        "resource_type": resource_type,
        "resource_id": resource_id,
        "payment_link_id": payment_link_id,
    }

    if active_only:
        filters["status"] = PaymentLinkDestination.Status.ACTIVE

    return get_payment_link_destinations(**filters)


def get_payment_link_destination_count(
    *,
    payment_link_id: UUID | str | None = None,
    destination_type: str | None = None,
    status: str | None = None,
    is_default: bool | None = None,
) -> int:
    """Return the number of destinations matching the supplied filters."""
    queryset = PaymentLinkDestination.objects.all()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if destination_type is not None:
        queryset = queryset.filter(destination_type=destination_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    return queryset.count()


def payment_link_destination_exists(
    *,
    destination_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    is_default: bool | None = None,
) -> bool:
    """Check whether a destination exists for the supplied identifiers."""
    queryset = PaymentLinkDestination.objects.all()

    if destination_id is not None:
        queryset = queryset.filter(pk=destination_id)

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if resource_type is not None:
        queryset = queryset.filter(resource_type=resource_type)

    if resource_id is not None:
        queryset = queryset.filter(resource_id=resource_id)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if not any(
        value is not None
        for value in (
            destination_id,
            payment_link_id,
            resource_type,
            resource_id,
            is_default,
        )
    ):
        return False

    return queryset.exists()


def get_payment_link_destinations_created_between(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations created within an inclusive datetime range."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        created_after=start,
        created_before=end,
    )


def get_payment_link_destinations_updated_since(
    since: datetime,
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """Return destinations updated at or after the supplied datetime."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        updated_after=since,
    )


def get_payment_link_destinations_for_update(
    *,
    payment_link_id: UUID | str,
    destination_ids: list[UUID | str] | None = None,
) -> QuerySet[PaymentLinkDestination]:
    """
    Return destinations for a payment link with row-level write locks.

    Evaluate this queryset inside transaction.atomic() when a service needs
    to coordinate destination changes, display ordering, or default selection.
    """
    queryset = PaymentLinkDestination.objects.select_for_update().filter(
        payment_link_id=payment_link_id
    )

    if destination_ids is not None:
        queryset = queryset.filter(pk__in=destination_ids)

    return queryset


def get_payment_link_destination_for_update(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> PaymentLinkDestination | None:
    """
    Return one destination with a row-level write lock.

    The caller must evaluate this selector inside transaction.atomic().
    """
    return get_payment_link_destinations_for_update(
        payment_link_id=payment_link_id,
        destination_ids=[destination_id],
    ).first()