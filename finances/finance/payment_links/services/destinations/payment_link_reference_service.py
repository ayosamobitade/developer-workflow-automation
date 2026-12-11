from __future__ import annotations

from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)
from core.finance.payment_links.selectors.destinations.payment_link_reference_selector import (
    get_payment_link_reference_by_id,
    get_payment_link_reference_for_update,
    get_payment_link_reference_queryset,
    get_payment_link_references,
    get_payment_link_references_for_update,
    get_primary_payment_link_reference,
)


REFERENCE_UPDATE_FIELDS = {
    "name",
    "reference_type",
    "reference_code",
    "resource_type",
    "resource_id",
    "external_reference",
    "description",
    "status",
    "display_order",
    "metadata",
}

REFERENCE_STATUS_VALUES = {
    PaymentLinkReference.Status.ACTIVE,
    PaymentLinkReference.Status.INACTIVE,
    PaymentLinkReference.Status.ARCHIVED,
}


def _validate_reference_data(
    reference: PaymentLinkReference,
    *,
    exclude: Iterable[str] | None = None,
) -> None:
    reference.full_clean(exclude=exclude)


def _save_reference(
    reference: PaymentLinkReference,
    *,
    update_fields: Iterable[str] | None = None,
) -> PaymentLinkReference:
    try:
        reference.save(update_fields=update_fields)
    except IntegrityError as exc:
        raise ValidationError(
            "The payment link reference conflicts with an existing reference."
        ) from exc

    return reference


@transaction.atomic
def create_payment_link_reference(
    *,
    payment_link: Any,
    name: str,
    reference_code: str,
    reference_type: str = PaymentLinkReference.ReferenceType.GENERAL,
    resource_type: str = "",
    resource_id: str = "",
    external_reference: str = "",
    description: str = "",
    status: str = PaymentLinkReference.Status.ACTIVE,
    is_primary: bool = False,
    display_order: int = 0,
    metadata: dict[str, Any] | None = None,
) -> PaymentLinkReference:
    """
    Create a payment link reference after validating its target and fields.

    When the new reference is primary, any existing primary reference for
    the same payment link is demoted in the same transaction.
    """
    if payment_link is None or payment_link.pk is None:
        raise ValidationError(
            {"payment_link": "A saved payment link is required."}
        )

    reference = PaymentLinkReference(
        payment_link=payment_link,
        name=name,
        reference_code=reference_code,
        reference_type=reference_type,
        resource_type=resource_type,
        resource_id=resource_id,
        external_reference=external_reference,
        description=description,
        status=status,
        is_primary=False,
        display_order=display_order,
        metadata={} if metadata is None else metadata,
    )

    _validate_reference_data(reference)

    if is_primary:
        _set_primary_reference(reference)

    reference.is_primary = is_primary
    _validate_reference_data(reference)
    return _save_reference(reference)


def _set_primary_reference(
    reference: PaymentLinkReference,
) -> None:
    """
    Demote the existing primary reference before promoting another one.

    The caller must execute this operation inside a transaction.
    """
    if reference.payment_link_id is None:
        raise ValidationError(
            {"payment_link": "A payment link is required."}
        )

    existing_primary = (
        get_payment_link_references_for_update(
            reference.payment_link_id,
            is_primary=True,
        )
        .exclude(pk=reference.pk)
    )

    existing_primary.update(is_primary=False)


@transaction.atomic
def update_payment_link_reference(
    reference_id: UUID | str,
    *,
    changes: dict[str, Any] | None = None,
    **field_changes: Any,
) -> PaymentLinkReference:
    """
    Update an existing reference using explicitly supported model fields.

    The payment link relationship, primary flag, identifiers, and timestamps
    cannot be changed through this operation.
    """
    updates = dict(changes or {})
    updates.update(field_changes)

    unsupported_fields = set(updates) - REFERENCE_UPDATE_FIELDS
    if unsupported_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported reference fields: "
                    + ", ".join(sorted(unsupported_fields))
                )
            }
        )

    reference = get_payment_link_reference_for_update(reference_id)
    if reference is None:
        raise ValidationError(
            {"reference": "The payment link reference does not exist."}
        )

    for field, value in updates.items():
        setattr(reference, field, value)

    _validate_reference_data(reference)

    update_fields = set(updates)
    if update_fields:
        update_fields.add("updated_at")
        _save_reference(reference, update_fields=update_fields)

    return reference


@transaction.atomic
def set_primary_payment_link_reference(
    reference_id: UUID | str,
) -> PaymentLinkReference:
    """
    Set a reference as the primary reference for its payment link.

    Any existing primary reference is demoted atomically.
    """
    reference = get_payment_link_reference_for_update(reference_id)
    if reference is None:
        raise ValidationError(
            {"reference": "The payment link reference does not exist."}
        )

    _set_primary_reference(reference)

    if not reference.is_primary:
        reference.is_primary = True
        _validate_reference_data(reference)
        _save_reference(reference, update_fields=["is_primary", "updated_at"])

    return reference


@transaction.atomic
def clear_primary_payment_link_reference(
    payment_link_id: UUID | str,
) -> PaymentLinkReference | None:
    """Remove the primary designation from a payment link's reference."""
    primary_reference = get_primary_payment_link_reference(
        payment_link_id,
    )

    if primary_reference is None:
        return None

    primary_reference = get_payment_link_reference_for_update(
        primary_reference.pk,
    )
    if primary_reference is None:
        return None

    primary_reference.is_primary = False
    return _save_reference(
        primary_reference,
        update_fields=["is_primary", "updated_at"],
    )


@transaction.atomic
def activate_payment_link_reference(
    reference_id: UUID | str,
) -> PaymentLinkReference:
    """Activate an existing payment link reference."""
    return _change_reference_status(
        reference_id,
        PaymentLinkReference.Status.ACTIVE,
    )


@transaction.atomic
def deactivate_payment_link_reference(
    reference_id: UUID | str,
) -> PaymentLinkReference:
    """Deactivate an existing payment link reference."""
    reference = _change_reference_status(
        reference_id,
        PaymentLinkReference.Status.INACTIVE,
    )

    if reference.is_primary:
        reference.is_primary = False
        _save_reference(
            reference,
            update_fields=["is_primary", "updated_at"],
        )

    return reference


@transaction.atomic
def archive_payment_link_reference(
    reference_id: UUID | str,
) -> PaymentLinkReference:
    """Archive an existing payment link reference."""
    reference = _change_reference_status(
        reference_id,
        PaymentLinkReference.Status.ARCHIVED,
    )

    if reference.is_primary:
        reference.is_primary = False
        _save_reference(
            reference,
            update_fields=["is_primary", "updated_at"],
        )

    return reference


def _change_reference_status(
    reference_id: UUID | str,
    status: str,
) -> PaymentLinkReference:
    if status not in REFERENCE_STATUS_VALUES:
        raise ValidationError({"status": "Invalid reference status."})

    reference = get_payment_link_reference_for_update(reference_id)
    if reference is None:
        raise ValidationError(
            {"reference": "The payment link reference does not exist."}
        )

    if reference.status == status:
        return reference

    reference.status = status
    _validate_reference_data(reference)
    return _save_reference(
        reference,
        update_fields=["status", "updated_at"],
    )


@transaction.atomic
def delete_payment_link_reference(
    reference_id: UUID | str,
) -> bool:
    """Delete a payment link reference and report whether it existed."""
    reference = get_payment_link_reference_for_update(reference_id)
    if reference is None:
        return False

    reference.delete()
    return True


def get_payment_link_reference(
    reference_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> PaymentLinkReference | None:
    """Retrieve a payment link reference by its identifier."""
    return get_payment_link_reference_by_id(
        reference_id,
        queryset=queryset,
    )


def list_payment_link_references(
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkReference]:
    """Return references matching the supplied selector filters."""
    return get_payment_link_references(
        queryset=queryset,
        **filters,
    )


def get_payment_link_reference_target(
    reference_id: UUID | str,
) -> str | None:
    """Return the resolved target identifier for a reference."""
    reference = get_payment_link_reference(reference_id)
    if reference is None:
        return None

    return reference.get_target()


@transaction.atomic
def reorder_payment_link_references(
    payment_link_id: UUID | str,
    reference_ids: Iterable[UUID | str],
) -> list[PaymentLinkReference]:
    """
    Assign consecutive display positions to the supplied references.

    Every supplied reference must belong to the specified payment link.
    References omitted from the supplied sequence retain their positions.
    """
    normalized_ids = list(dict.fromkeys(reference_ids))

    if not normalized_ids:
        return []

    references = list(
        get_payment_link_references_for_update(
            payment_link_id,
        ).filter(pk__in=normalized_ids)
    )

    references_by_id = {reference.pk: reference for reference in references}

    missing_ids = [
        reference_id
        for reference_id in normalized_ids
        if reference_id not in references_by_id
    ]
    if missing_ids:
        raise ValidationError(
            {
                "reference_ids": (
                    "One or more references do not belong to the payment link "
                    "or do not exist."
                )
            }
        )

    ordered_references = [
        references_by_id[reference_id]
        for reference_id in normalized_ids
    ]

    for position, reference in enumerate(ordered_references):
        if reference.display_order == position:
            continue

        reference.display_order = position
        _save_reference(
            reference,
            update_fields=["display_order", "updated_at"],
        )

    return ordered_references


@transaction.atomic
def replace_payment_link_reference_metadata(
    reference_id: UUID | str,
    metadata: dict[str, Any],
) -> PaymentLinkReference:
    """Replace all metadata stored on a payment link reference."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Reference metadata must be a dictionary."}
        )

    return update_payment_link_reference(
        reference_id,
        metadata=metadata,
    )


@transaction.atomic
def merge_payment_link_reference_metadata(
    reference_id: UUID | str,
    metadata: dict[str, Any],
) -> PaymentLinkReference:
    """Merge supplied metadata keys into the reference's existing metadata."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Reference metadata must be a dictionary."}
        )

    reference = get_payment_link_reference_for_update(reference_id)
    if reference is None:
        raise ValidationError(
            {"reference": "The payment link reference does not exist."}
        )

    merged_metadata = {
        **reference.metadata,
        **metadata,
    }

    return update_payment_link_reference(
        reference_id,
        metadata=merged_metadata,
    )


def payment_link_reference_exists(
    reference_id: UUID | str,
) -> bool:
    """Check whether a payment link reference exists."""
    return get_payment_link_reference_queryset().filter(
        pk=reference_id,
    ).exists()


def get_payment_link_primary_reference(
    payment_link_id: UUID | str,
) -> PaymentLinkReference | None:
    """Retrieve the primary reference associated with a payment link."""
    return get_primary_payment_link_reference(payment_link_id)