from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)
from core.finance.payment_links.selectors.core.payment_link_status_history_selector import (
    get_first_payment_link_status_history,
    get_initial_payment_link_status_history,
    get_latest_payment_link_status_by_status,
    get_latest_payment_link_status_history,
    get_latest_payment_link_status_history_for_organization,
    get_payment_link_status_changes,
    get_payment_link_status_histories,
    get_payment_link_status_history_by_actor,
    get_payment_link_status_history_by_id,
    get_payment_link_status_history_by_source,
    get_payment_link_status_history_by_status,
    get_payment_link_status_history_by_transition,
    get_payment_link_status_history_changed_between,
    get_payment_link_status_history_count,
    get_payment_link_status_history_created_between,
    get_payment_link_status_history_for_context,
    get_payment_link_status_history_for_date,
    get_payment_link_status_history_for_payment_link,
    get_payment_link_status_history_for_payment_links,
    get_payment_link_status_history_for_source,
    get_payment_link_status_history_for_status_pair,
    get_payment_link_status_history_for_organization,
    get_payment_link_status_history_for_update,
    get_payment_link_status_history_since,
    get_payment_link_status_history_before,
    get_payment_link_status_history_with_metadata,
    get_payment_link_status_history_without_actor,
    get_recent_payment_link_status_history,
    payment_link_status_history_exists,
)


def _validate_status(status: str, *, field: str = "new_status") -> None:
    """Validate a payment-link status against the model's supported choices."""
    valid_statuses = {
        choice.value for choice in PaymentLink.Status
    }

    if status not in valid_statuses:
        raise ValidationError(
            {field: "A valid payment link status is required."}
        )


def _validate_change_source(change_source: str) -> None:
    """Validate the origin of a status transition."""
    valid_sources = {
        choice.value for choice in PaymentLinkStatusHistory.ChangeSource
    }

    if change_source not in valid_sources:
        raise ValidationError(
            {
                "change_source": (
                    "A valid payment link status history source is required."
                )
            }
        )


def _validate_transition_metadata(metadata: dict[str, Any] | None) -> None:
    """Ensure transition metadata is a JSON object."""
    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Status history metadata must be a JSON object."}
        )


def _get_locked_payment_link(
    *,
    payment_link_id: UUID | str,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """
    Retrieve and lock a payment link for a status-history operation.

    Optional organization and context identifiers constrain the lookup.
    A link outside the requested scope is treated as not found.
    """
    queryset = PaymentLink.objects.select_for_update().filter(
        pk=payment_link_id
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset.get()


@transaction.atomic
def create_payment_link_status_history(
    *,
    payment_link_id: UUID | str,
    new_status: str,
    changed_by_id: UUID | None = None,
    change_source: str = PaymentLinkStatusHistory.ChangeSource.USER,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
    changed_at: datetime | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    expected_previous_status: str | None = None,
    update_payment_link: bool = True,
) -> PaymentLinkStatusHistory:
    """
    Record a payment-link status transition.

    The payment-link row is locked before its current status is read. This
    serializes transitions performed through this service for the same link.

    By default, the payment link's status is updated in the same transaction
    as the history record. Set update_payment_link=False when recording an
    externally managed or historical transition that must not change the
    current payment-link status.

    The optional expected_previous_status provides optimistic concurrency
    protection for callers that know which status they expect to replace.
    """
    _validate_status(new_status)
    _validate_change_source(change_source)
    _validate_transition_metadata(metadata)

    payment_link = _get_locked_payment_link(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    previous_status = payment_link.status

    if expected_previous_status is not None:
        _validate_status(
            expected_previous_status,
            field="expected_previous_status",
        )

        if previous_status != expected_previous_status:
            raise ValidationError(
                {
                    "expected_previous_status": (
                        "The payment link status has changed. "
                        "Reload the payment link before retrying."
                    )
                }
            )

    if previous_status == new_status:
        raise ValidationError(
            {
                "new_status": (
                    "The payment link is already in the requested status."
                )
            }
        )

    history = PaymentLinkStatusHistory.record_transition(
        payment_link=payment_link,
        new_status=new_status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata,
        changed_at=changed_at,
    )

    history.full_clean()
    history.save(force_insert=True)

    if update_payment_link:
        payment_link.status = new_status
        payment_link.save(update_fields=["status"])

    return history


@transaction.atomic
def record_payment_link_initial_status(
    *,
    payment_link_id: UUID | str,
    changed_by_id: UUID | None = None,
    change_source: str = PaymentLinkStatusHistory.ChangeSource.SYSTEM,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
    changed_at: datetime | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkStatusHistory:
    """
    Record the payment link's current status as its initial history entry.

    This operation does not change the payment link's status. It is intended
    for initial history capture when a payment link is created or when
    history tracking is introduced for an existing payment link.

    An existing initial entry prevents a second initial entry from being
    recorded through this service.
    """
    _validate_change_source(change_source)
    _validate_transition_metadata(metadata)

    payment_link = _get_locked_payment_link(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    if get_initial_payment_link_status_history(
        payment_link_id=payment_link.pk
    ).exists():
        raise ValidationError(
            {
                "payment_link": (
                    "An initial status history record already exists."
                )
            }
        )

    history = PaymentLinkStatusHistory(
        payment_link=payment_link,
        previous_status=None,
        new_status=payment_link.status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata if metadata is not None else {},
        changed_at=changed_at,
    )

    history.full_clean()
    history.save(force_insert=True)

    return history


@transaction.atomic
def record_payment_link_status_transition(
    *,
    payment_link_id: UUID | str,
    new_status: str,
    changed_by_id: UUID | None = None,
    change_source: str = PaymentLinkStatusHistory.ChangeSource.USER,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
    changed_at: datetime | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    expected_previous_status: str | None = None,
) -> PaymentLinkStatusHistory:
    """
    Record and apply a status transition to a payment link.

    This is the standard service entry point for changing a payment link's
    status while retaining an immutable audit record.
    """
    return create_payment_link_status_history(
        payment_link_id=payment_link_id,
        new_status=new_status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata,
        changed_at=changed_at,
        organization_id=organization_id,
        context_id=context_id,
        expected_previous_status=expected_previous_status,
        update_payment_link=True,
    )


@transaction.atomic
def record_external_payment_link_status_transition(
    *,
    payment_link_id: UUID | str,
    previous_status: str | None,
    new_status: str,
    changed_by_id: UUID | None = None,
    change_source: str = PaymentLinkStatusHistory.ChangeSource.PAYMENT,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
    changed_at: datetime | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    synchronize_payment_link: bool = False,
) -> PaymentLinkStatusHistory:
    """
    Record a transition reported by an external system.

    The supplied previous status is checked against the current payment-link
    status while the payment-link row is locked. By default, this operation
    records the external event without changing the payment link.

    Set synchronize_payment_link=True to apply the reported new status
    atomically with the history record.
    """
    _validate_status(new_status)

    if previous_status is not None:
        _validate_status(
            previous_status,
            field="previous_status",
        )

    if previous_status == new_status:
        raise ValidationError(
            {
                "new_status": (
                    "A status transition must change the current status."
                )
            }
        )

    _validate_change_source(change_source)
    _validate_transition_metadata(metadata)

    payment_link = _get_locked_payment_link(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    if payment_link.status != previous_status:
        raise ValidationError(
            {
                "previous_status": (
                    "The supplied previous status does not match "
                    "the payment link's current status."
                )
            }
        )

    history = PaymentLinkStatusHistory.record_transition(
        payment_link=payment_link,
        new_status=new_status,
        changed_by_id=changed_by_id,
        change_source=change_source,
        reason=reason,
        metadata=metadata,
        changed_at=changed_at,
    )

    history.full_clean()
    history.save(force_insert=True)

    if synchronize_payment_link:
        payment_link.status = new_status
        payment_link.save(update_fields=["status"])

    return history


@transaction.atomic
def delete_payment_link_status_history(
    history_id: int | str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> bool:
    """
    Delete a status-history record within the supplied scope.

    Status history is intended to be immutable audit data. This operation is
    provided for controlled retention, cleanup, or administrative workflows.
    Callers must enforce the appropriate authorization and retention policy.
    """
    history = get_payment_link_status_history_by_id(
        history_id,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    if history is None:
        return False

    history.delete()
    return True


def get_payment_link_status_history_service(
    history_id: int | str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkStatusHistory | None:
    """Retrieve a status-history record by its primary key and optional scope."""
    return get_payment_link_status_history_by_id(
        history_id,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_histories_service(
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
    """List status-history records using the supported selector filters."""
    return get_payment_link_status_histories(
        payment_link_id=payment_link_id,
        payment_link_ids=payment_link_ids,
        organization_id=organization_id,
        context_id=context_id,
        previous_status=previous_status,
        new_status=new_status,
        status=status,
        change_source=change_source,
        changed_by_id=changed_by_id,
        actor_id=actor_id,
        is_initial_status=is_initial_status,
        is_status_change=is_status_change,
        has_actor=has_actor,
        search=search,
        changed_after=changed_after,
        changed_before=changed_before,
        created_after=created_after,
        created_before=created_before,
        ordering=ordering,
    )


def list_payment_link_status_history_for_payment_link_service(
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records for one payment link."""
    return get_payment_link_status_history_for_payment_link(
        payment_link_id,
        **filters,
    )


def list_payment_link_status_history_for_payment_links_service(
    payment_link_ids: list[UUID | str],
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records for a collection of payment links."""
    return get_payment_link_status_history_for_payment_links(
        payment_link_ids,
        **filters,
    )


def list_payment_link_status_history_for_organization_service(
    organization_id: UUID | str,
    *,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records belonging to an organization."""
    return get_payment_link_status_history_for_organization(
        organization_id,
        context_id=context_id,
        **filters,
    )


def list_payment_link_status_history_for_context_service(
    organization_id: UUID | str,
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records belonging to an organization context."""
    return get_payment_link_status_history_for_context(
        organization_id,
        context_id,
        **filters,
    )


def list_payment_link_status_history_by_actor_service(
    changed_by_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records attributed to a particular actor."""
    return get_payment_link_status_history_by_actor(
        changed_by_id,
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def list_payment_link_status_history_by_status_service(
    status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records by their resulting payment-link status."""
    _validate_status(status)

    return get_payment_link_status_history_by_status(
        status,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_by_source_service(
    change_source: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records created by a particular source."""
    _validate_change_source(change_source)

    return get_payment_link_status_history_by_source(
        change_source,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_initial_payment_link_status_history_service(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List initial status-history records within an optional scope."""
    return get_initial_payment_link_status_history(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_changes_service(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List actual status transitions, optionally filtered by status pair."""
    if previous_status is not None:
        _validate_status(
            previous_status,
            field="previous_status",
        )

    if new_status is not None:
        _validate_status(new_status)

    return get_payment_link_status_changes(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        previous_status=previous_status,
        new_status=new_status,
    )


def list_payment_link_status_history_by_transition_service(
    previous_status: str | None,
    new_status: str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List records matching a specific previous-to-new status transition."""
    if previous_status is not None:
        _validate_status(
            previous_status,
            field="previous_status",
        )

    _validate_status(new_status)

    if previous_status == new_status:
        raise ValidationError(
            {
                "new_status": (
                    "A status transition must change the current status."
                )
            }
        )

    return get_payment_link_status_history_by_transition(
        previous_status,
        new_status,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_latest_payment_link_status_history_service(
    payment_link_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Retrieve the latest status-history record for a payment link."""
    return get_latest_payment_link_status_history(payment_link_id)


def get_latest_payment_link_status_history_for_organization_service(
    payment_link_id: UUID | str,
    organization_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Retrieve the latest history record within an organization scope."""
    return get_latest_payment_link_status_history_for_organization(
        payment_link_id,
        organization_id,
    )


def get_latest_payment_link_status_by_status_service(
    status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkStatusHistory | None:
    """Retrieve the latest record whose resulting status matches the status."""
    _validate_status(status)

    return get_latest_payment_link_status_by_status(
        status,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_first_payment_link_status_history_service(
    payment_link_id: UUID | str,
) -> PaymentLinkStatusHistory | None:
    """Retrieve the earliest recorded status-history entry for a link."""
    return get_first_payment_link_status_history(payment_link_id)


def count_payment_link_status_history_service(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    new_status: str | None = None,
    change_source: str | None = None,
    changed_by_id: UUID | str | None = None,
) -> int:
    """Count status-history records matching the supplied scope and filters."""
    if new_status is not None:
        _validate_status(new_status)

    if change_source is not None:
        _validate_change_source(change_source)

    return get_payment_link_status_history_count(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        new_status=new_status,
        change_source=change_source,
        changed_by_id=changed_by_id,
    )


def payment_link_status_history_exists_service(
    *,
    history_id: int | str | None = None,
    payment_link_id: UUID | str | None = None,
    changed_by_id: UUID | str | None = None,
    new_status: str | None = None,
    change_source: str | None = None,
) -> bool:
    """Check whether a status-history record exists for supplied criteria."""
    if new_status is not None:
        _validate_status(new_status)

    if change_source is not None:
        _validate_change_source(change_source)

    return payment_link_status_history_exists(
        history_id=history_id,
        payment_link_id=payment_link_id,
        changed_by_id=changed_by_id,
        new_status=new_status,
        change_source=change_source,
    )


def list_payment_link_status_history_changed_between_service(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records changed within an inclusive datetime range."""
    if start > end:
        raise ValidationError(
            {"end": "The end datetime must not be earlier than the start."}
        )

    return get_payment_link_status_history_changed_between(
        start,
        end,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_created_between_service(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records created within an inclusive datetime range."""
    if start > end:
        raise ValidationError(
            {"end": "The end datetime must not be earlier than the start."}
        )

    return get_payment_link_status_history_created_between(
        start,
        end,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_recent_payment_link_status_history_service(
    *,
    limit: int = 10,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List the most recent status-history records within an optional scope."""
    if limit < 0:
        raise ValidationError(
            {"limit": "The result limit cannot be negative."}
        )

    return get_recent_payment_link_status_history(
        limit=limit,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_status_history_for_update_service(
    *,
    payment_link_id: UUID | str,
    organization_id: UUID | str,
) -> QuerySet[PaymentLinkStatusHistory]:
    """
    Return locked status-history records for a payment link in an organization.

    Evaluate the returned queryset inside transaction.atomic().
    """
    return get_payment_link_status_history_for_update(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def list_payment_link_status_history_with_metadata_service(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records containing non-empty metadata."""
    return get_payment_link_status_history_with_metadata(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_without_actor_service(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records without an associated actor UUID."""
    return get_payment_link_status_history_without_actor(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_for_source_service(
    change_source: str,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records for a particular source and scope."""
    _validate_change_source(change_source)

    return get_payment_link_status_history_for_source(
        change_source,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_for_status_pair_service(
    previous_status: str | None,
    new_status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List records matching a previous and resulting status pair."""
    if previous_status is not None:
        _validate_status(
            previous_status,
            field="previous_status",
        )

    _validate_status(new_status)

    if previous_status == new_status:
        raise ValidationError(
            {
                "new_status": (
                    "A status transition must change the current status."
                )
            }
        )

    return get_payment_link_status_history_for_status_pair(
        previous_status,
        new_status,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_for_date_service(
    history_date: date,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records whose transition timestamp falls on a date."""
    return get_payment_link_status_history_for_date(
        history_date,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_since_service(
    since: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records changed at or after a datetime."""
    return get_payment_link_status_history_since(
        since,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_status_history_before_service(
    before: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkStatusHistory]:
    """List status-history records changed at or before a datetime."""
    return get_payment_link_status_history_before(
        before,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )