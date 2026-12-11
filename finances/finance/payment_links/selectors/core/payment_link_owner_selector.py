from __future__ import annotations

from typing import Any
from uuid import UUID

from django.db.models import QuerySet

from core.finance.payment_links.models.core.payment_link_owner import (
    PaymentLinkOwner,
)


def get_payment_link_owner_queryset(
    *,
    select_related: bool = True,
    prefetch_related: bool = False,
) -> QuerySet[PaymentLinkOwner]:
    """
    Return the base queryset for payment link ownership assignments.

    Related payment links are selected by default to avoid additional
    database queries when accessing payment_link on returned instances.
    """
    queryset = PaymentLinkOwner.objects.all()

    if select_related:
        queryset = queryset.select_related("payment_link")

    if prefetch_related:
        queryset = queryset.prefetch_related("payment_link__owners")

    return queryset


def get_payment_link_owner_by_id(
    owner_assignment_id: UUID | str,
) -> PaymentLinkOwner | None:
    """
    Retrieve an ownership assignment by its primary key.

    Returns None when no matching assignment exists.
    """
    return (
        get_payment_link_owner_queryset()
        .filter(pk=owner_assignment_id)
        .first()
    )


def get_payment_link_owners(
    *,
    payment_link_id: UUID | str | None = None,
    owner_id: UUID | str | None = None,
    assigned_by_id: UUID | str | None = None,
    is_active: bool | None = None,
    is_primary: bool | None = None,
    is_revoked: bool | None = None,
    assigned_after: Any = None,
    assigned_before: Any = None,
    revoked_after: Any = None,
    revoked_before: Any = None,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve ownership assignments using optional filters.

    Results include their related payment link to reduce query count.
    The model's default ordering is preserved.
    """
    queryset = get_payment_link_owner_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if owner_id is not None:
        queryset = queryset.filter(owner_id=owner_id)

    if assigned_by_id is not None:
        queryset = queryset.filter(assigned_by_id=assigned_by_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    if is_revoked is not None:
        queryset = queryset.filter(is_active=not is_revoked)

    if assigned_after is not None:
        queryset = queryset.filter(assigned_at__gte=assigned_after)

    if assigned_before is not None:
        queryset = queryset.filter(assigned_at__lte=assigned_before)

    if revoked_after is not None:
        queryset = queryset.filter(revoked_at__gte=revoked_after)

    if revoked_before is not None:
        queryset = queryset.filter(revoked_at__lte=revoked_before)

    return queryset


def get_active_payment_link_owners(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve all active ownership assignments for a payment link.
    """
    return get_payment_link_owners(
        payment_link_id=payment_link_id,
        is_active=True,
    )


def get_inactive_payment_link_owners(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve inactive ownership assignments for a payment link.

    Inactive assignments are retained as ownership history.
    """
    return get_payment_link_owners(
        payment_link_id=payment_link_id,
        is_active=False,
    )


def get_primary_payment_link_owner(
    payment_link_id: UUID | str,
) -> PaymentLinkOwner | None:
    """
    Retrieve the active primary owner of a payment link.

    The database constraint guarantees at most one active primary
    assignment per payment link.
    """
    return (
        get_payment_link_owner_queryset()
        .filter(
            payment_link_id=payment_link_id,
            is_active=True,
            is_primary=True,
        )
        .first()
    )


def get_payment_link_owner_for_user(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
    is_active: bool | None = None,
) -> PaymentLinkOwner | None:
    """
    Retrieve an ownership assignment for a specific user and payment link.

    When is_active is omitted, the most relevant assignment is returned
    according to the model's default ordering.
    """
    queryset = get_payment_link_owner_queryset().filter(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.first()


def get_payment_link_owners_for_user(
    owner_id: UUID | str,
    *,
    is_active: bool | None = None,
    is_primary: bool | None = None,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve ownership assignments belonging to a user across payment links.
    """
    return get_payment_link_owners(
        owner_id=owner_id,
        is_active=is_active,
        is_primary=is_primary,
    )


def get_payment_link_owners_assigned_by(
    assigned_by_id: UUID | str,
    *,
    is_active: bool | None = None,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve ownership assignments created by a specific user.
    """
    return get_payment_link_owners(
        assigned_by_id=assigned_by_id,
        is_active=is_active,
    )


def get_payment_link_owner_history(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve all ownership assignments for a payment link, including
    inactive and revoked assignments.
    """
    return get_payment_link_owner_queryset().filter(
        payment_link_id=payment_link_id,
    )


def get_payment_link_primary_owner_history(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve all assignments that have been marked as primary for a
    payment link, including inactive historical assignments.
    """
    return get_payment_link_owner_queryset().filter(
        payment_link_id=payment_link_id,
        is_primary=True,
    )


def get_recent_payment_link_owner_assignments(
    *,
    limit: int = 20,
    payment_link_id: UUID | str | None = None,
    owner_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkOwner]:
    """
    Retrieve the most recently assigned ownership records.

    A non-positive limit returns an empty queryset.
    """
    queryset = get_payment_link_owner_queryset().order_by(
        "-assigned_at",
        "-created_at",
        "-pk",
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if owner_id is not None:
        queryset = queryset.filter(owner_id=owner_id)

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def payment_link_owner_exists(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
    is_active: bool | None = None,
) -> bool:
    """
    Check whether an ownership assignment exists for a user and payment link.

    When is_active is omitted, assignments in any state are considered.
    """
    queryset = PaymentLinkOwner.objects.filter(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.exists()


def has_active_payment_link_owner(
    *,
    payment_link_id: UUID | str,
    owner_id: UUID | str,
) -> bool:
    """
    Check whether a user currently owns a payment link.
    """
    return payment_link_owner_exists(
        payment_link_id=payment_link_id,
        owner_id=owner_id,
        is_active=True,
    )


def has_primary_payment_link_owner(
    payment_link_id: UUID | str,
) -> bool:
    """
    Check whether a payment link currently has an active primary owner.
    """
    return PaymentLinkOwner.objects.filter(
        payment_link_id=payment_link_id,
        is_active=True,
        is_primary=True,
    ).exists()


def count_payment_link_owners(
    *,
    payment_link_id: UUID | str,
    is_active: bool | None = None,
    is_primary: bool | None = None,
) -> int:
    """
    Count ownership assignments for a payment link using optional filters.
    """
    queryset = PaymentLinkOwner.objects.filter(
        payment_link_id=payment_link_id,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    return queryset.count()


def count_active_payment_links_for_owner(
    owner_id: UUID | str,
) -> int:
    """
    Count distinct payment links currently owned by a user.
    """
    return (
        PaymentLinkOwner.objects.filter(
            owner_id=owner_id,
            is_active=True,
        )
        .values("payment_link_id")
        .distinct()
        .count()
    )