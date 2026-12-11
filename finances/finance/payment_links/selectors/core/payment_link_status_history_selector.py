from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from django.db.models import F, Q, QuerySet

from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)


PAYMENT_LINK_STATUS_HISTORY_ORDERING_FIELDS = {
    "changed_at",
    "-changed_at",
    "created_at",
    "-created_at",
    "new_status",
    "-new_status",
    "previous_status",
    "-previous_status",
    "change_source",
    "-change_source",
}

PAYMENT_LINK_STATUS_HISTORY_SEARCH_FIELDS = (
    "reason",
    "payment_link__name",
    "payment_link__title",
    "payment_link__description",
    "payment_link__slug",
)


def get_payment_link_status_history_queryset() -> QuerySet[
    PaymentLinkStatusHistory
]:
    """
    Return the base queryset for payment-link status history.

    PaymentLink is selected eagerly because history consumers commonly need
    the related payment-link details when displaying or auditing transitions.
    """
    return PaymentLinkStatusHistory.objects.select_related("payment_link")


def get_payment_link_status_histories(
    *,
    payment_link_id: UUID | str | None = None,
    payment_link_ids: list[UUID | str] | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
    status: str | None = None,
    change_source: str | None = None,
    changed_by_id: UUID | str | None = None,
    actor_id: UUID | str | None = None,
    is_initial_status: bool | None = None,
    is_status_change: bool | None = None,
    has_actor: bool | None = None,
    search: str | None = None,
    changed_after: datetime | None = None,
    changed_before: datetime | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    ordering: str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """
    Return status-history records matching the supplied filters.

    Organization and context filters are applied through the related payment
    link. Callers handling organization data should provide the appropriate
    scope and enforce authorization before returning records.
    """
    queryset = get_payment_link_status_history_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if payment_link_ids is not None:
        queryset = queryset.filter(payment_link_id__in=payment_link_ids)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    if previous_status is not None:
        queryset = queryset.filter(previous_status=previous_status)

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    if status is not None:
        queryset = queryset.filter(new_status=status)

    if change_source is not None:
        queryset = queryset.filter(change_source=change_source)

    if changed_by_id is not None:
        queryset = queryset.filter(changed_by_id=changed_by_id)

    if actor_id is not None:
        queryset = queryset.filter(changed_by_id=actor_id)

    if is_initial_status is True:
        queryset = queryset.filter(previous_status__isnull=True)
    elif is_initial_status is False:
        queryset = queryset.filter(previous_status__isnull=False)

    if is_status_change is True:
        queryset = queryset.exclude(previous_status__isnull=True).exclude(
            previous_status=F("new_status")
        )
    elif is_status_change is False:
        queryset = queryset.filter(previous_status__isnull=True)

    if has_actor is True:
        queryset = queryset.filter(changed_by_id__isnull=False)
    elif has_actor is False:
        queryset = queryset.filter(changed_by_id__isnull=True)

    if search:
        search_query = Q()

        for field in PAYMENT_LINK_STATUS_HISTORY_SEARCH_FIELDS:
            search_query |= Q(**{f"{field}__icontains": search})

        queryset = queryset.filter(search_query)

    if changed_after is not None:
        queryset = queryset.filter(changed_at__gte=changed_after)

    if changed_before is not None:
        queryset = queryset.filter(changed_at__lte=changed_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if ordering in PAYMENT_LINK_STATUS_HISTORY_ORDERING_FIELDS:
        queryset = queryset.order_by(ordering)

    return queryset


def get_payment_link_status_history_by_id(
    history_id: int | str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkStatusHistory | None:
    """Return one status-history record by its primary key."""
    queryset = get_payment_link_status_history_queryset().filter(
        pk=history_id
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    return queryset.first()


def get_payment_link_status_history_for_payment_link(
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records for a particular payment link."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        **filters,
    )


def get_payment_link_status_history_for_payment_links(
    payment_link_ids: list[UUID | str],
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records for a collection of payment links."""
    return get_payment_link_status_histories(
        payment_link_ids=payment_link_ids,
        **filters,
    )


def get_payment_link_status_history_for_organization(
    organization_id: UUID | str,
    *,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records belonging to an organization."""
    return get_payment_link_status_histories(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_link_status_history_for_context(
    organization_id: UUID | str,
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records belonging to an organization context."""
    return get_payment_link_status_histories(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_link_status_history_by_actor(
    changed_by_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records created by a particular actor."""
    return get_payment_link_status_histories(
        changed_by_id=changed_by_id,
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_link_status_history_by_status(
    status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records whose resulting status matches the supplied status."""
    return get_payment_link_status_histories(
        new_status=status,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_status_history_by_source(
    change_source: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records created by a particular source."""
    return get_payment_link_status_histories(
        change_source=change_source,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_initial_payment_link_status_history(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return initial status records, identified by a null previous status."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        is_initial_status=True,
    )


def get_payment_link_status_changes(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records representing actual status transitions."""
    queryset = get_payment_link_status_history_queryset().exclude(
        previous_status__isnull=True
    ).exclude(previous_status=F("new_status"))

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    if previous_status is not None:
        queryset = queryset.filter(previous_status=previous_status)

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    return queryset


def get_payment_link_status_history_by_transition(
    previous_status: str | None,
    new_status: str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records matching a specific previous-to-new status transition."""
    queryset = get_payment_link_status_history_queryset().filter(
        previous_status=previous_status,
        new_status=new_status,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    return queryset


def get_latest_payment_link_status_history(
    payment_link_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Return the most recent status-history record for a payment link."""
    return (
        get_payment_link_status_history_queryset()
        .filter(payment_link_id=payment_link_id)
        .order_by("-changed_at", "-pk")
        .first()
    )


def get_latest_payment_link_status_history_for_organization(
    payment_link_id: UUID | str,
    organization_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Return the latest history record within an organization scope."""
    return (
        get_payment_link_status_history_queryset()
        .filter(
            payment_link_id=payment_link_id,
            payment_link__organization_id=organization_id,
        )
        .order_by("-changed_at", "-pk")
        .first()
    )


def get_latest_payment_link_status_by_status(
    status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkStatusHistory | None:
    """Return the latest record whose resulting status matches the status."""
    return (
        get_payment_link_status_histories(
            new_status=status,
            organization_id=organization_id,
            context_id=context_id,
        )
        .order_by("-changed_at", "-pk")
        .first()
    )


def get_first_payment_link_status_history(
    payment_link_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Return the earliest recorded status-history entry for a payment link."""
    return (
        get_payment_link_status_history_queryset()
        .filter(payment_link_id=payment_link_id)
        .order_by("changed_at", "pk")
        .first()
    )


def get_payment_link_status_history_count(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    new_status: str | None = None,
    change_source: str | None = None,
    changed_by_id: UUID | str | None = None,
) -> int:
    """Return the number of history records matching the supplied scope."""
    queryset = PaymentLinkStatusHistory.objects.all()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    if change_source is not None:
        queryset = queryset.filter(change_source=change_source)

    if changed_by_id is not None:
        queryset = queryset.filter(changed_by_id=changed_by_id)

    return queryset.count()


def payment_link_status_history_exists(
    *,
    history_id: int | str | None = None,
    payment_link_id: UUID | str | None = None,
    changed_by_id: UUID | str | None = None,
    new_status: str | None = None,
    change_source: str | None = None,
) -> bool:
    """Check whether a status-history record exists for supplied criteria."""
    queryset = PaymentLinkStatusHistory.objects.all()

    if history_id is not None:
        queryset = queryset.filter(pk=history_id)

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if changed_by_id is not None:
        queryset = queryset.filter(changed_by_id=changed_by_id)

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    if change_source is not None:
        queryset = queryset.filter(change_source=change_source)

    if not any(
        value is not None
        for value in (
            history_id,
            payment_link_id,
            changed_by_id,
            new_status,
            change_source,
        )
    ):
        return False

    return queryset.exists()


def get_payment_link_status_history_changed_between(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records changed within an inclusive datetime range."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        changed_after=start,
        changed_before=end,
    )


def get_payment_link_status_history_created_between(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records created within an inclusive datetime range."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        created_after=start,
        created_before=end,
    )


def get_recent_payment_link_status_history(
    *,
    limit: int = 10,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return the most recent status-history records, optionally scoped."""
    queryset = get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    if limit <= 0:
        return queryset.none()

    return queryset.order_by("-changed_at", "-pk")[:limit]


def get_payment_link_status_history_for_update(
    *,
    payment_link_id: UUID | str,
    organization_id: UUID | str,
) -> QuerySet[PaymentLinkStatusHistory]:
    """
    Return history records for a payment link with row-level write locks.

    Evaluate this selector inside transaction.atomic() when a service needs
    to coordinate operations involving the payment link's history records.
    """
    return (
        PaymentLinkStatusHistory.objects.select_for_update()
        .filter(
            payment_link_id=payment_link_id,
            payment_link__organization_id=organization_id,
        )
        .order_by("-changed_at", "-pk")
    )


def get_payment_link_status_history_with_metadata(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return status-history records with non-empty metadata."""
    queryset = get_payment_link_status_history_queryset().exclude(metadata={})

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    return queryset


def get_payment_link_status_history_without_actor(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return history records that have no associated actor UUID."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        has_actor=False,
    )


def get_payment_link_status_history_for_source(
    change_source: str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return history records for a particular source and scope."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        change_source=change_source,
    )


def get_payment_link_status_history_for_status_pair(
    previous_status: str | None,
    new_status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records for a previous/new status pair."""
    return get_payment_link_status_histories(
        previous_status=previous_status,
        new_status=new_status,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_status_history_for_date(
    history_date: date,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records whose transition timestamp falls on a given date."""
    queryset = get_payment_link_status_history_queryset().filter(
        changed_at__date=history_date
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(payment_link__context_id=context_id)

    return queryset


def get_payment_link_status_history_since(
    since: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records changed at or after the supplied datetime."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        changed_after=since,
    )


def get_payment_link_status_history_before(
    before: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """Return records changed at or before the supplied datetime."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        changed_before=before,
    )