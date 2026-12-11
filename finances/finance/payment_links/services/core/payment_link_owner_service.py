from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_owner import (
    PaymentLinkOwner,
)
from core.finance.payment_links.selectors.core.payment_link_owner_selector import (
    count_active_payment_links_for_owner,
    count_payment_link_owners,
    get_active_payment_link_owners,
    get_inactive_payment_link_owners,
    get_payment_link_owner_by_id,
    get_payment_link_owner_for_user,
    get_payment_link_owner_history,
    get_payment_link_owner_queryset,
    get_payment_link_owners,
    get_payment_link_owners_assigned_by,
    get_payment_link_owners_for_user,
    get_payment_link_primary_owner_history,
    get_primary_payment_link_owner,
    get_recent_payment_link_owner_assignments,
    has_active_payment_link_owner,
    has_primary_payment_link_owner,
    payment_link_owner_exists,
)


def _get_payment_link_for_update(
    payment_link_id: UUID | str,
) -> PaymentLink:
    """
    Retrieve and lock a payment link before changing its ownership.

    Locking the parent payment link serializes ownership mutations for
    that link, including primary-owner handoffs.
    """
    try:
        return PaymentLink.objects.select_for_update().get(
            pk=payment_link_id,
        )
    except PaymentLink.DoesNotExist as exc:
        raise ValidationError(
            {
                "payment_link_id": "The specified payment link does not exist."
            }
        ) from exc


def _get_owner_assignment_for_update(
    owner_assignment_id: UUID | str,
) -> PaymentLinkOwner:
    """Retrieve and lock an ownership assignment."""
    try:
        return (
            PaymentLinkOwner.objects.select_for_update()
            .select_related("payment_link")
            .get(pk=owner_assignment_id)
        )
    except PaymentLinkOwner.DoesNotExist as exc:
        raise ValidationError(
            {
                "owner_assignment_id": (
                    "The specified payment link ownership assignment does not exist."
                )
            }
        ) from exc


def _validate_assignment_time(
    assigned_at,
    revoked_at=None,
) -> None:
    """Validate ownership assignment and revocation timestamps."""
    if assigned_at is None:
        raise ValidationError(
            {"assigned_at": "An assignment timestamp is required."}
        )

    if revoked_at is not None and revoked_at < assigned_at:
        raise ValidationError(
            {
                "revoked_at": (
                    "Ownership cannot be revoked before it was assigned."
                )
            }
        )


def _demote_existing_primary_owner(
    payment_link_id: UUID | str,
    *,
    exclude_assignment_id: UUID | str | None = None,
) -> None:
    """
    Demote the current active primary owner before a primary-owner handoff.

    The payment link must already be locked by the calling service.
    """
    queryset = PaymentLinkOwner.objects.select_for_update().filter(
        payment_link_id=payment_link_id,
        is_active=True,
        is_primary=True,
    )

    if exclude_assignment_id is not None:
        queryset = queryset.exclude(pk=exclude_assignment_id)

    for assignment in queryset:
        assignment.is_primary = False
        assignment.save(update_fields=["is_primary", "updated_at"])


def _save_assignment(
    assignment: PaymentLinkOwner,
    *,
    update_fields: list[str] | None = None,
) -> PaymentLinkOwner:
    """Validate and persist an ownership assignment."""
    assignment.full_clean()

    if update_fields is None:
        assignment.save()
    else:
        assignment.save(update_fields=update_fields)

    return assignment


@transaction.atomic
def assign_payment_link_owner(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
    assigned_by_id: UUID | str | None = None,
    is_primary: bool = False,
    assigned_at=None,
    notes: str = "",
    metadata: dict[str, Any] | None = None,
) -> PaymentLinkOwner:
    """
    Assign a user as an owner of a payment link.

    A new assignment is created for each ownership period. Historical
    inactive assignments are retained rather than overwritten.

    If the new assignment is primary, any existing active primary owner
    is demoted within the same transaction.
    """
    payment_link = _get_payment_link_for_update(payment_link_id)

    if owner_id is None:
        raise ValidationError(
            {"owner_id": "An owner user ID is required."}
        )

    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Ownership metadata must be a dictionary."}
        )

    if PaymentLinkOwner.objects.filter(
        payment_link=payment_link,
        owner_id=owner_id,
        is_active=True,
    ).exists():
        raise ValidationError(
            {
                "owner_id": (
                    "This user already has an active ownership assignment "
                    "for the payment link."
                )
            }
        )

    assigned_at = assigned_at or timezone.now()

    assignment = PaymentLinkOwner(
        payment_link=payment_link,
        owner_id=owner_id,
        assigned_by_id=assigned_by_id,
        is_primary=False,
        is_active=True,
        assigned_at=assigned_at,
        notes=notes,
        metadata=metadata if metadata is not None else {},
    )

    _validate_assignment_time(assigned_at)

    if is_primary:
        _demote_existing_primary_owner(payment_link.pk)
        assignment.is_primary = True

    try:
        return _save_assignment(assignment)
    except IntegrityError as exc:
        raise ValidationError(
            {
                "owner_id": (
                    "The ownership assignment conflicts with an existing "
                    "active assignment."
                )
            }
        ) from exc


@transaction.atomic
def revoke_payment_link_owner(
    owner_assignment_id: UUID | str,
    *,
    revoked_at=None,
) -> PaymentLinkOwner:
    """
    Revoke an ownership assignment.

    Revocation is idempotent. An already inactive assignment is returned
    without changing its original revocation timestamp.
    """
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    _get_payment_link_for_update(assignment.payment_link_id)

    if not assignment.is_active:
        return assignment

    revoked_at = revoked_at or timezone.now()
    _validate_assignment_time(assignment.assigned_at, revoked_at)

    assignment.revoke(revoked_at=revoked_at)
    return assignment


@transaction.atomic
def activate_payment_link_owner(
    owner_assignment_id: UUID | str,
) -> PaymentLinkOwner:
    """
    Reactivate a previously revoked ownership assignment.

    An assignment cannot be reactivated while another active assignment
    exists for the same user and payment link.
    """
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    _get_payment_link_for_update(assignment.payment_link_id)

    if assignment.is_active:
        return assignment

    duplicate_exists = PaymentLinkOwner.objects.filter(
        payment_link_id=assignment.payment_link_id,
        owner_id=assignment.owner_id,
        is_active=True,
    ).exclude(pk=assignment.pk).exists()

    if duplicate_exists:
        raise ValidationError(
            {
                "owner_id": (
                    "This user already has another active ownership "
                    "assignment for the payment link."
                )
            }
        )

    assignment.activate(save=False)

    try:
        return _save_assignment(
            assignment,
            update_fields=[
                "is_active",
                "revoked_at",
                "updated_at",
            ],
        )
    except IntegrityError as exc:
        raise ValidationError(
            {
                "owner_id": (
                    "The ownership assignment conflicts with an existing "
                    "active assignment."
                )
            }
        ) from exc


@transaction.atomic
def set_payment_link_primary_owner(
    owner_assignment_id: UUID | str,
) -> PaymentLinkOwner:
    """
    Set an active ownership assignment as the payment link's primary owner.

    Any existing active primary owner is demoted before the new primary
    assignment is saved.
    """
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    _get_payment_link_for_update(assignment.payment_link_id)

    if not assignment.is_active:
        raise ValidationError(
            {
                "is_active": (
                    "Only an active ownership assignment can be primary."
                )
            }
        )

    if assignment.is_primary:
        return assignment

    _demote_existing_primary_owner(
        assignment.payment_link_id,
        exclude_assignment_id=assignment.pk,
    )

    assignment.is_primary = True

    try:
        return _save_assignment(
            assignment,
            update_fields=["is_primary", "updated_at"],
        )
    except IntegrityError as exc:
        raise ValidationError(
            {
                "is_primary": (
                    "Another active primary owner is already assigned "
                    "to this payment link."
                )
            }
        ) from exc


@transaction.atomic
def remove_payment_link_owner(
    owner_assignment_id: UUID | str,
) -> None:
    """
    Permanently delete an ownership assignment.

    Use revoke_payment_link_owner when ownership history must be retained.
    """
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    _get_payment_link_for_update(assignment.payment_link_id)

    assignment.delete()


@transaction.atomic
def update_payment_link_owner_notes(
    owner_assignment_id: UUID | str,
    *,
    notes: str,
) -> PaymentLinkOwner:
    """Update the internal notes associated with an ownership assignment."""
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    if not isinstance(notes, str):
        raise ValidationError(
            {"notes": "Ownership notes must be a string."}
        )

    assignment.notes = notes

    return _save_assignment(
        assignment,
        update_fields=["notes", "updated_at"],
    )


@transaction.atomic
def update_payment_link_owner_metadata(
    owner_assignment_id: UUID | str,
    *,
    metadata: dict[str, Any],
) -> PaymentLinkOwner:
    """Replace the structured metadata associated with an assignment."""
    assignment = _get_owner_assignment_for_update(owner_assignment_id)

    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Ownership metadata must be a dictionary."}
        )

    assignment.metadata = metadata

    return _save_assignment(
        assignment,
        update_fields=["metadata", "updated_at"],
    )


def get_payment_link_owner_service(
    owner_assignment_id: UUID | str,
) -> PaymentLinkOwner | None:
    """Retrieve an ownership assignment by its primary key."""
    return get_payment_link_owner_by_id(owner_assignment_id)


def get_payment_link_owners_service(
    **filters: Any,
):
    """Retrieve ownership assignments using the supported selector filters."""
    return get_payment_link_owners(**filters)


def get_active_payment_link_owners_service(
    payment_link_id: UUID | str,
):
    """Retrieve active owners assigned to a payment link."""
    return get_active_payment_link_owners(payment_link_id)


def get_inactive_payment_link_owners_service(
    payment_link_id: UUID | str,
):
    """Retrieve inactive ownership assignments for a payment link."""
    return get_inactive_payment_link_owners(payment_link_id)


def get_primary_payment_link_owner_service(
    payment_link_id: UUID | str,
) -> PaymentLinkOwner | None:
    """Retrieve the active primary owner of a payment link."""
    return get_primary_payment_link_owner(payment_link_id)


def get_payment_link_owner_for_user_service(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
    is_active: bool | None = None,
) -> PaymentLinkOwner | None:
    """Retrieve a user's ownership assignment for a specific payment link."""
    return get_payment_link_owner_for_user(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
        is_active=is_active,
    )


def get_payment_link_owners_for_user_service(
    owner_id: UUID | str,
    *,
    is_active: bool | None = None,
    is_primary: bool | None = None,
):
    """Retrieve ownership assignments belonging to a user."""
    return get_payment_link_owners_for_user(
        owner_id,
        is_active=is_active,
        is_primary=is_primary,
    )


def get_payment_link_owners_assigned_by_service(
    assigned_by_id: UUID | str,
    *,
    is_active: bool | None = None,
):
    """Retrieve ownership assignments created by a specific user."""
    return get_payment_link_owners_assigned_by(
        assigned_by_id,
        is_active=is_active,
    )


def get_payment_link_owner_history_service(
    payment_link_id: UUID | str,
):
    """Retrieve all ownership assignments for a payment link."""
    return get_payment_link_owner_history(payment_link_id)


def get_payment_link_primary_owner_history_service(
    payment_link_id: UUID | str,
):
    """Retrieve all historical assignments that were marked as primary."""
    return get_payment_link_primary_owner_history(payment_link_id)


def get_recent_payment_link_owner_assignments_service(
    *,
    limit: int = 20,
    payment_link_id: UUID | str | None = None,
    owner_id: UUID | str | None = None,
):
    """Retrieve the most recently assigned ownership records."""
    return get_recent_payment_link_owner_assignments(
        limit=limit,
        payment_link_id=payment_link_id,
        owner_id=owner_id,
    )


def payment_link_owner_exists_service(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
    is_active: bool | None = None,
) -> bool:
    """Check whether an ownership assignment exists."""
    return payment_link_owner_exists(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
        is_active=is_active,
    )


def has_active_payment_link_owner_service(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
) -> bool:
    """Check whether a user currently owns a payment link."""
    return has_active_payment_link_owner(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
    )


def has_primary_payment_link_owner_service(
    payment_link_id: UUID | str,
) -> bool:
    """Check whether a payment link has an active primary owner."""
    return has_primary_payment_link_owner(payment_link_id)


def count_payment_link_owners_service(
    *,
    payment_link_id: UUID | str,
    is_active: bool | None = None,
    is_primary: bool | None = None,
) -> int:
    """Count ownership assignments for a payment link."""
    return count_payment_link_owners(
        payment_link_id=payment_link_id,
        is_active=is_active,
        is_primary=is_primary,
    )


def count_active_payment_links_for_owner_service(
    owner_id: UUID | str,
) -> int:
    """Count distinct payment links currently owned by a user."""
    return count_active_payment_links_for_owner(owner_id)


def get_payment_link_owner_queryset_service(
    *,
    select_related: bool = True,
    prefetch_related: bool = False,
):
    """Return the base ownership queryset with configurable related loading."""
    return get_payment_link_owner_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )