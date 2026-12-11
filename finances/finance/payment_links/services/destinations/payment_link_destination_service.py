PythonRunfrom __future__ import annotations

from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)
from core.finance.payment_links.selectors.destinations.payment_link_destination_selector import (
    get_payment_link_destination_by_id,
    get_payment_link_destination_for_update,
    get_payment_link_destinations,
    get_payment_link_destinations_for_update,
)


DESTINATION_UPDATE_FIELDS = {
    "name",
    "destination_type",
    "url",
    "resource_type",
    "resource_id",
    "description",
    "open_in_new_tab",
    "display_order",
    "metadata",
}

DESTINATION_STATUSES = {
    PaymentLinkDestination.Status.ACTIVE,
    PaymentLinkDestination.Status.INACTIVE,
    PaymentLinkDestination.Status.ARCHIVED,
}


def _get_destination_or_raise(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str | None = None,
    for_update: bool = False,
) -> PaymentLinkDestination:
    if for_update:
        if payment_link_id is None:
            raise ValueError(
                "payment_link_id is required when retrieving a destination for update."
            )

        destination = get_payment_link_destination_for_update(
            destination_id,
            payment_link_id=payment_link_id,
        )
    else:
        destination = get_payment_link_destination_by_id(
            destination_id,
            payment_link_id=payment_link_id,
        )

    if destination is None:
        raise PaymentLinkDestination.DoesNotExist(
            "Payment link destination does not exist."
        )

    return destination


def _validate_and_save(
    destination: PaymentLinkDestination,
    *,
    update_fields: Iterable[str] | None = None,
) -> PaymentLinkDestination:
    destination.full_clean()

    try:
        if update_fields is None:
            destination.save()
        else:
            fields = set(update_fields)
            fields.add("updated_at")
            destination.save(update_fields=fields)
    except IntegrityError as exc:
        raise ValidationError(
            "The destination could not be saved because it conflicts with "
            "an existing destination configuration."
        ) from exc

    return destination


def create_payment_link_destination(
    *,
    payment_link_id: UUID | str,
    name: str,
    destination_type: str = PaymentLinkDestination.DestinationType.WEBSITE,
    url: str = "",
    resource_type: str = "",
    resource_id: str = "",
    description: str = "",
    status: str = PaymentLinkDestination.Status.ACTIVE,
    is_default: bool = False,
    open_in_new_tab: bool = False,
    display_order: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentLinkDestination:
    """
    Create a destination for a payment link.

    When no display order is supplied, the destination is appended after the
    existing destinations for that payment link.
    """
    if display_order is not None and display_order < 0:
        raise ValidationError(
            {"display_order": "Display order cannot be negative."}
        )

    with transaction.atomic():
        existing_destinations = get_payment_link_destinations_for_update(
            payment_link_id=payment_link_id,
        )

        if display_order is None:
            maximum_order = existing_destinations.aggregate(
                maximum=Max("display_order")
            )["maximum"]
            display_order = (maximum_order if maximum_order is not None else -1) + 1

        if is_default:
            existing_destinations.filter(is_default=True).update(
                is_default=False
            )

        destination = PaymentLinkDestination(
            payment_link_id=payment_link_id,
            name=name,
            destination_type=destination_type,
            url=url,
            resource_type=resource_type,
            resource_id=resource_id,
            description=description,
            status=status,
            is_default=is_default,
            open_in_new_tab=open_in_new_tab,
            display_order=display_order,
            metadata={} if metadata is None else metadata,
        )

        return _validate_and_save(destination)


def update_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
    **changes: Any,
) -> PaymentLinkDestination:
    """
    Update editable destination configuration.

    Payment-link ownership, lifecycle status, and default selection are
    deliberately managed through dedicated service operations.
    """
    unsupported_fields = set(changes) - DESTINATION_UPDATE_FIELDS
    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be changed through the destination update operation."
                for field in sorted(unsupported_fields)
            }
        )

    if not changes:
        return _get_destination_or_raise(
            destination_id,
            payment_link_id=payment_link_id,
        )

    if (
        "display_order" in changes
        and changes["display_order"] is not None
        and changes["display_order"] < 0
    ):
        raise ValidationError(
            {"display_order": "Display order cannot be negative."}
        )

    with transaction.atomic():
        destination = _get_destination_or_raise(
            destination_id,
            payment_link_id=payment_link_id,
            for_update=True,
        )

        for field, value in changes.items():
            setattr(destination, field, value)

        return _validate_and_save(
            destination,
            update_fields=changes.keys(),
        )


def set_payment_link_destination_default(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> PaymentLinkDestination:
    """
    Make a destination the sole default destination for its payment link.

    Existing default selections are cleared in the same transaction.
    """
    with transaction.atomic():
        destinations = get_payment_link_destinations_for_update(
            payment_link_id=payment_link_id,
        )

        destination = destinations.filter(pk=destination_id).first()
        if destination is None:
            raise PaymentLinkDestination.DoesNotExist(
                "Payment link destination does not exist."
            )

        destinations.exclude(pk=destination.pk).filter(
            is_default=True
        ).update(is_default=False)

        destination.is_default = True
        return _validate_and_save(
            destination,
            update_fields={"is_default"},
        )


def clear_payment_link_destination_default(
    *,
    payment_link_id: UUID | str,
) -> int:
    """Clear the default destination for a payment link."""
    with transaction.atomic():
        destinations = get_payment_link_destinations_for_update(
            payment_link_id=payment_link_id,
        )
        return destinations.filter(is_default=True).update(
            is_default=False
        )


def set_payment_link_destination_status(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
    status: str,
) -> PaymentLinkDestination:
    """Set a destination's lifecycle status."""
    if status not in DESTINATION_STATUSES:
        raise ValidationError(
            {"status": "Invalid payment link destination status."}
        )

    with transaction.atomic():
        destination = _get_destination_or_raise(
            destination_id,
            payment_link_id=payment_link_id,
            for_update=True,
        )

        destination.status = status
        return _validate_and_save(
            destination,
            update_fields={"status"},
        )


def activate_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> PaymentLinkDestination:
    """Activate a destination."""
    return set_payment_link_destination_status(
        destination_id,
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.ACTIVE,
    )


def deactivate_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> PaymentLinkDestination:
    """Deactivate a destination without deleting its configuration."""
    return set_payment_link_destination_status(
        destination_id,
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.INACTIVE,
    )


def archive_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> PaymentLinkDestination:
    """Archive a destination without deleting its configuration."""
    return set_payment_link_destination_status(
        destination_id,
        payment_link_id=payment_link_id,
        status=PaymentLinkDestination.Status.ARCHIVED,
    )


def restore_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
    activate: bool = True,
) -> PaymentLinkDestination:
    """Restore an archived destination as active or inactive."""
    destination = _get_destination_or_raise(
        destination_id,
        payment_link_id=payment_link_id,
    )

    if destination.status != PaymentLinkDestination.Status.ARCHIVED:
        raise ValidationError(
            {"status": "Only archived destinations can be restored."}
        )

    target_status = (
        PaymentLinkDestination.Status.ACTIVE
        if activate
        else PaymentLinkDestination.Status.INACTIVE
    )

    return set_payment_link_destination_status(
        destination_id,
        payment_link_id=payment_link_id,
        status=target_status,
    )


def reorder_payment_link_destinations(
    *,
    payment_link_id: UUID | str,
    destination_ids: list[UUID | str],
) -> list[PaymentLinkDestination]:
    """
    Set the display order of all destinations for a payment link.

    The supplied identifiers must contain every destination belonging to the
    payment link exactly once. Positions are assigned consecutively from zero.
    """
    if len(destination_ids) != len(set(destination_ids)):
        raise ValidationError(
            {"destination_ids": "Duplicate destination identifiers are not allowed."}
        )

    with transaction.atomic():
        destinations = list(
            get_payment_link_destinations_for_update(
                payment_link_id=payment_link_id,
            )
        )

        destinations_by_id = {
            str(destination.pk): destination
            for destination in destinations
        }
        requested_ids = {str(destination_id) for destination_id in destination_ids}

        if requested_ids != set(destinations_by_id):
            raise ValidationError(
                {
                    "destination_ids": (
                        "The supplied identifiers must match all destinations "
                        "belonging to the payment link."
                    )
                }
            )

        reordered = []
        for position, destination_id in enumerate(destination_ids):
            destination = destinations_by_id[str(destination_id)]
            if destination.display_order != position:
                destination.display_order = position
                destination.save(update_fields={"display_order", "updated_at"})
            reordered.append(destination)

        return reordered


def move_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
    display_order: int,
) -> list[PaymentLinkDestination]:
    """
    Move one destination to a requested position and normalize sibling order.
    """
    if display_order < 0:
        raise ValidationError(
            {"display_order": "Display order cannot be negative."}
        )

    with transaction.atomic():
        destinations = list(
            get_payment_link_destinations_for_update(
                payment_link_id=payment_link_id,
            )
        )

        destination = next(
            (
                item
                for item in destinations
                if item.pk == destination_id
                or str(item.pk) == str(destination_id)
            ),
            None,
        )

        if destination is None:
            raise PaymentLinkDestination.DoesNotExist(
                "Payment link destination does not exist."
            )

        destinations.remove(destination)
        target_position = min(display_order, len(destinations))
        destinations.insert(target_position, destination)

        for position, item in enumerate(destinations):
            if item.display_order != position:
                item.display_order = position
                item.save(update_fields={"display_order", "updated_at"})

        return destinations


def delete_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
) -> None:
    """Permanently delete a destination belonging to the specified payment link."""
    with transaction.atomic():
        destination = _get_destination_or_raise(
            destination_id,
            payment_link_id=payment_link_id,
            for_update=True,
        )
        destination.delete()


def delete_payment_link_destinations(
    *,
    payment_link_id: UUID | str,
    destination_ids: list[UUID | str] | None = None,
) -> int:
    """Permanently delete selected destinations belonging to a payment link."""
    with transaction.atomic():
        destinations = get_payment_link_destinations_for_update(
            payment_link_id=payment_link_id,
            destination_ids=destination_ids,
        )
        count, _ = destinations.delete()
        return count


def get_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str | None = None,
) -> PaymentLinkDestination:
    """Retrieve a destination, optionally scoped to its payment link."""
    return _get_destination_or_raise(
        destination_id,
        payment_link_id=payment_link_id,
    )


def list_payment_link_destinations(
    *,
    payment_link_id: UUID | str,
    **filters: Any,
):
    """List destinations for a payment link using supported selector filters."""
    return get_payment_link_destinations(
        payment_link_id=payment_link_id,
        **filters,
    )


def duplicate_payment_link_destination(
    destination_id: UUID | str,
    *,
    payment_link_id: UUID | str,
    name: str | None = None,
    display_order: int | None = None,
) -> PaymentLinkDestination:
    """
    Duplicate a destination's configuration without copying its default state.

    The duplicate is created as active and is assigned the next available
    display position unless one is explicitly supplied.
    """
    with transaction.atomic():
        source = _get_destination_or_raise(
            destination_id,
            payment_link_id=payment_link_id,
            for_update=True,
        )

        return create_payment_link_destination(
            payment_link_id=payment_link_id,
            name=name if name is not None else f"{source.name} (Copy)",
            destination_type=source.destination_type,
            url=source.url,
            resource_type=source.resource_type,
            resource_id=source.resource_id,
            description=source.description,
            status=PaymentLinkDestination.Status.ACTIVE,
            is_default=False,
            open_in_new_tab=source.open_in_new_tab,
            display_order=display_order,
            metadata=source.metadata.copy(),
        )