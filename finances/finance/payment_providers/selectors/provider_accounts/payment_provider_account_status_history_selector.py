from datetime import datetime
from typing import Optional
from uuid import UUID

from django.db.models import QuerySet

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_status_history import (
    PaymentProviderAccountStatusHistory,
)


def get_payment_provider_account_status_history_queryset() -> QuerySet:
    """
    Return the optimized base queryset for payment provider account
    status history records.

    Related account and actor objects are selected eagerly to avoid
    unnecessary database queries when displaying audit history.
    """
    return (
        PaymentProviderAccountStatusHistory.objects.select_related(
            "payment_provider_account",
            "payment_provider_account__organization",
            "payment_provider_account__payment_provider",
            "changed_by",
        )
        .order_by("-changed_at", "-created_at")
    )


def get_payment_provider_account_status_history_by_id(
    history_id: UUID,
) -> Optional[PaymentProviderAccountStatusHistory]:
    """Retrieve a status history record by its UUID."""
    return (
        get_payment_provider_account_status_history_queryset()
        .filter(id=history_id)
        .first()
    )


def get_payment_provider_account_status_history_by_id_or_raise(
    history_id: UUID,
) -> PaymentProviderAccountStatusHistory:
    """Retrieve a status history record or raise DoesNotExist."""
    return get_payment_provider_account_status_history_queryset().get(
        id=history_id
    )


def get_payment_provider_account_status_history_for_account(
    payment_provider_account_id: UUID,
) -> QuerySet:
    """Return all status history records belonging to a provider account."""
    return get_payment_provider_account_status_history_queryset().filter(
        payment_provider_account_id=payment_provider_account_id
    )


def get_latest_payment_provider_account_status_history(
    payment_provider_account_id: UUID,
) -> Optional[PaymentProviderAccountStatusHistory]:
    """Return the most recent status transition for a provider account."""
    return (
        get_payment_provider_account_status_history_for_account(
            payment_provider_account_id
        )
        .order_by("-changed_at", "-created_at")
        .first()
    )


def get_latest_payment_provider_account_status_history_for_accounts(
    payment_provider_account_ids,
) -> QuerySet:
    """
    Return history records for the supplied provider accounts.

    Results are ordered newest first. This selector does not restrict the
    queryset to one record per account.
    """
    return (
        get_payment_provider_account_status_history_queryset()
        .filter(
            payment_provider_account_id__in=payment_provider_account_ids
        )
    )


def get_payment_provider_account_status_history_by_new_status(
    new_status: str,
) -> QuerySet:
    """Return status history records matching the resulting status."""
    return get_payment_provider_account_status_history_queryset().filter(
        new_status=new_status
    )


def get_payment_provider_account_status_history_by_previous_status(
    previous_status: str,
) -> QuerySet:
    """Return status history records matching the previous status."""
    return get_payment_provider_account_status_history_queryset().filter(
        previous_status=previous_status
    )


def get_payment_provider_account_status_history_by_transition(
    previous_status: Optional[str],
    new_status: str,
) -> QuerySet:
    """Return records matching a specific status transition."""
    return get_payment_provider_account_status_history_queryset().filter(
        previous_status=previous_status,
        new_status=new_status,
    )


def get_payment_provider_account_status_history_by_change_source(
    change_source: str,
) -> QuerySet:
    """Return records created from a specific transition source."""
    return get_payment_provider_account_status_history_queryset().filter(
        change_source=change_source
    )


def get_payment_provider_account_status_history_by_actor(
    user_id,
) -> QuerySet:
    """Return status transitions attributed to a particular user."""
    return get_payment_provider_account_status_history_queryset().filter(
        changed_by_id=user_id
    )


def get_system_generated_payment_provider_account_status_history() -> QuerySet:
    """Return automatically generated status transition records."""
    return get_payment_provider_account_status_history_queryset().filter(
        is_system_generated=True
    )


def get_user_generated_payment_provider_account_status_history() -> QuerySet:
    """Return status transition records not marked as system generated."""
    return get_payment_provider_account_status_history_queryset().filter(
        is_system_generated=False
    )


def get_payment_provider_account_status_history_by_external_reference(
    external_reference: str,
) -> QuerySet:
    """Return records associated with an external event or request."""
    return get_payment_provider_account_status_history_queryset().filter(
        external_reference=external_reference
    )


def get_payment_provider_account_status_history_by_external_reference_or_none(
    external_reference: str,
) -> Optional[PaymentProviderAccountStatusHistory]:
    """Return the first record associated with an external reference."""
    return (
        get_payment_provider_account_status_history_by_external_reference(
            external_reference
        ).first()
    )


def get_payment_provider_account_status_history_changed_between(
    start_datetime: datetime,
    end_datetime: datetime,
) -> QuerySet:
    """Return records whose transition timestamps fall within a date range."""
    return get_payment_provider_account_status_history_queryset().filter(
        changed_at__gte=start_datetime,
        changed_at__lte=end_datetime,
    )


def get_payment_provider_account_status_history_changed_since(
    start_datetime: datetime,
) -> QuerySet:
    """Return records created by transitions at or after the given time."""
    return get_payment_provider_account_status_history_queryset().filter(
        changed_at__gte=start_datetime
    )


def get_payment_provider_account_status_history_changed_before(
    end_datetime: datetime,
) -> QuerySet:
    """Return records created by transitions at or before the given time."""
    return get_payment_provider_account_status_history_queryset().filter(
        changed_at__lte=end_datetime
    )


def get_payment_provider_account_status_history_for_organization(
    organization_id: UUID,
) -> QuerySet:
    """Return status history records for accounts owned by an organization."""
    return get_payment_provider_account_status_history_queryset().filter(
        payment_provider_account__organization_id=organization_id
    )


def get_payment_provider_account_status_history_for_provider(
    payment_provider_id: UUID,
) -> QuerySet:
    """Return status history records for accounts belonging to a provider."""
    return get_payment_provider_account_status_history_queryset().filter(
        payment_provider_account__payment_provider_id=payment_provider_id
    )


def get_payment_provider_account_status_history_for_account_and_source(
    payment_provider_account_id: UUID,
    change_source: str,
) -> QuerySet:
    """Return account history records originating from a specific source."""
    return get_payment_provider_account_status_history_queryset().filter(
        payment_provider_account_id=payment_provider_account_id,
        change_source=change_source,
    )


def get_payment_provider_account_status_history_for_account_and_status(
    payment_provider_account_id: UUID,
    new_status: str,
) -> QuerySet:
    """Return account history records that resulted in a specific status."""
    return get_payment_provider_account_status_history_queryset().filter(
        payment_provider_account_id=payment_provider_account_id,
        new_status=new_status,
    )


def search_payment_provider_account_status_history(
    search_term: str,
) -> QuerySet:
    """
    Search status history using its reason, external reference, and
    transition statuses.

    Account names and account references are included through the related
    payment provider account.
    """
    if not search_term:
        return get_payment_provider_account_status_history_queryset().none()

    from django.db.models import Q

    return (
        get_payment_provider_account_status_history_queryset()
        .filter(
            Q(change_reason__icontains=search_term)
            | Q(external_reference__icontains=search_term)
            | Q(previous_status__icontains=search_term)
            | Q(new_status__icontains=search_term)
            | Q(
                payment_provider_account__account_name__icontains=search_term
            )
            | Q(
                payment_provider_account__account_reference__icontains=search_term
            )
        )
        .distinct()
    )


def filter_payment_provider_account_status_history(
    queryset: Optional[QuerySet] = None,
    *,
    payment_provider_account_id: Optional[UUID] = None,
    organization_id: Optional[UUID] = None,
    payment_provider_id: Optional[UUID] = None,
    previous_status: Optional[str] = None,
    new_status: Optional[str] = None,
    change_source: Optional[str] = None,
    changed_by_id=None,
    is_system_generated: Optional[bool] = None,
    external_reference: Optional[str] = None,
    changed_after: Optional[datetime] = None,
    changed_before: Optional[datetime] = None,
) -> QuerySet:
    """
    Apply optional filters to a payment provider account status history
    queryset.

    A caller may supply an existing queryset to compose additional
    restrictions without discarding previously applied filters.
    """
    if queryset is None:
        queryset = get_payment_provider_account_status_history_queryset()

    if payment_provider_account_id is not None:
        queryset = queryset.filter(
            payment_provider_account_id=payment_provider_account_id
        )

    if organization_id is not None:
        queryset = queryset.filter(
            payment_provider_account__organization_id=organization_id
        )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider_id=payment_provider_id
        )

    if previous_status is not None:
        queryset = queryset.filter(previous_status=previous_status)

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    if change_source is not None:
        queryset = queryset.filter(change_source=change_source)

    if changed_by_id is not None:
        queryset = queryset.filter(changed_by_id=changed_by_id)

    if is_system_generated is not None:
        queryset = queryset.filter(
            is_system_generated=is_system_generated
        )

    if external_reference is not None:
        queryset = queryset.filter(
            external_reference=external_reference
        )

    if changed_after is not None:
        queryset = queryset.filter(changed_at__gte=changed_after)

    if changed_before is not None:
        queryset = queryset.filter(changed_at__lte=changed_before)

    return queryset


def get_payment_provider_account_status_history_count(
    payment_provider_account_id: Optional[UUID] = None,
    *,
    new_status: Optional[str] = None,
    change_source: Optional[str] = None,
    is_system_generated: Optional[bool] = None,
) -> int:
    """Return the number of matching status history records."""
    queryset = PaymentProviderAccountStatusHistory.objects.all()

    if payment_provider_account_id is not None:
        queryset = queryset.filter(
            payment_provider_account_id=payment_provider_account_id
        )

    if new_status is not None:
        queryset = queryset.filter(new_status=new_status)

    if change_source is not None:
        queryset = queryset.filter(change_source=change_source)

    if is_system_generated is not None:
        queryset = queryset.filter(
            is_system_generated=is_system_generated
        )

    return queryset.count()


def get_payment_provider_account_status_history_sources() -> list:
    """Return distinct change sources represented in the history records."""
    return list(
        PaymentProviderAccountStatusHistory.objects.order_by()
        .values_list("change_source", flat=True)
        .distinct()
    )


def get_payment_provider_account_status_history_statuses() -> list:
    """Return distinct resulting statuses represented in the history records."""
    return list(
        PaymentProviderAccountStatusHistory.objects.order_by()
        .values_list("new_status", flat=True)
        .distinct()
    )