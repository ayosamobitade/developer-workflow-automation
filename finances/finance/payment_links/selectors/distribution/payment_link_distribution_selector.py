from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)


PAYMENT_LINK_DISTRIBUTION_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "scheduled_at",
    "-scheduled_at",
    "started_at",
    "-started_at",
    "sent_at",
    "-sent_at",
    "delivered_at",
    "-delivered_at",
    "failed_at",
    "-failed_at",
    "cancelled_at",
    "-cancelled_at",
    "attempt_number",
    "-attempt_number",
    "status",
    "-status",
    "distribution_type",
    "-distribution_type",
    "provider",
    "-provider",
}

PAYMENT_LINK_DISTRIBUTION_SEARCH_FIELDS = (
    "destination",
    "provider",
    "provider_reference",
    "error_code",
    "error_message",
)

PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES = (
    PaymentLinkDistribution.Status.DELIVERED,
    PaymentLinkDistribution.Status.FAILED,
    PaymentLinkDistribution.Status.CANCELLED,
)


def get_payment_link_distribution_queryset() -> QuerySet[PaymentLinkDistribution]:
    """
    Return the base queryset for payment link distributions.

    The share and its payment link are selected eagerly because distribution
    consumers commonly need the associated share, recipient, channel, and
    payment-link information.
    """
    return PaymentLinkDistribution.objects.select_related(
        "share",
        "share__payment_link",
    )


def get_payment_link_distributions(
    *,
    share_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    created_by_id: UUID | str | None = None,
    distribution_type: str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | None = None,
    attempt_number: int | None = None,
    minimum_attempt_number: int | None = None,
    maximum_attempt_number: int | None = None,
    destination: str | None = None,
    provider: str | None = None,
    provider_reference: str | None = None,
    idempotency_key: str | None = None,
    search: str | None = None,
    scheduled_after: datetime | None = None,
    scheduled_before: datetime | None = None,
    started_after: datetime | None = None,
    started_before: datetime | None = None,
    sent_after: datetime | None = None,
    sent_before: datetime | None = None,
    delivered_after: datetime | None = None,
    delivered_before: datetime | None = None,
    failed_after: datetime | None = None,
    failed_before: datetime | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    updated_after: datetime | None = None,
    updated_before: datetime | None = None,
    has_provider: bool | None = None,
    has_provider_reference: bool | None = None,
    has_error: bool | None = None,
    has_scheduled_time: bool | None = None,
    has_started: bool | None = None,
    has_been_sent: bool | None = None,
    has_been_delivered: bool | None = None,
    is_terminal: bool | None = None,
    can_be_retried: bool | None = None,
    ordering: str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """
    Return payment link distributions matching the supplied filters.

    Organization and context scoping are applied through the associated
    payment link. Organization-facing services should provide organization_id
    and enforce authorization before exposing results.
    """
    queryset = get_payment_link_distribution_queryset()

    if share_id is not None:
        queryset = queryset.filter(share_id=share_id)

    if payment_link_id is not None:
        queryset = queryset.filter(share__payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            share__payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(
            share__payment_link__context_id=context_id
        )

    if created_by_id is not None:
        queryset = queryset.filter(share__created_by_id=created_by_id)

    if distribution_type is not None:
        queryset = queryset.filter(distribution_type=distribution_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        queryset = queryset.filter(status__in=statuses)

    if attempt_number is not None:
        queryset = queryset.filter(attempt_number=attempt_number)

    if minimum_attempt_number is not None:
        queryset = queryset.filter(
            attempt_number__gte=minimum_attempt_number
        )

    if maximum_attempt_number is not None:
        queryset = queryset.filter(
            attempt_number__lte=maximum_attempt_number
        )

    if destination:
        queryset = queryset.filter(destination__iexact=destination)

    if provider:
        queryset = queryset.filter(provider__iexact=provider)

    if provider_reference:
        queryset = queryset.filter(provider_reference=provider_reference)

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if search:
        search_query = Q()

        for field in PAYMENT_LINK_DISTRIBUTION_SEARCH_FIELDS:
            search_query |= Q(**{f"{field}__icontains": search})

        queryset = queryset.filter(search_query)

    if scheduled_after is not None:
        queryset = queryset.filter(scheduled_at__gte=scheduled_after)

    if scheduled_before is not None:
        queryset = queryset.filter(scheduled_at__lte=scheduled_before)

    if started_after is not None:
        queryset = queryset.filter(started_at__gte=started_after)

    if started_before is not None:
        queryset = queryset.filter(started_at__lte=started_before)

    if sent_after is not None:
        queryset = queryset.filter(sent_at__gte=sent_after)

    if sent_before is not None:
        queryset = queryset.filter(sent_at__lte=sent_before)

    if delivered_after is not None:
        queryset = queryset.filter(delivered_at__gte=delivered_after)

    if delivered_before is not None:
        queryset = queryset.filter(delivered_at__lte=delivered_before)

    if failed_after is not None:
        queryset = queryset.filter(failed_at__gte=failed_after)

    if failed_before is not None:
        queryset = queryset.filter(failed_at__lte=failed_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if has_provider is True:
        queryset = queryset.exclude(provider="")
    elif has_provider is False:
        queryset = queryset.filter(provider="")

    if has_provider_reference is True:
        queryset = queryset.exclude(provider_reference="")
    elif has_provider_reference is False:
        queryset = queryset.filter(provider_reference="")

    if has_error is True:
        queryset = queryset.filter(
            Q(error_code__gt="") | Q(error_message__gt="")
        )
    elif has_error is False:
        queryset = queryset.filter(error_code="", error_message="")

    if has_scheduled_time is True:
        queryset = queryset.filter(scheduled_at__isnull=False)
    elif has_scheduled_time is False:
        queryset = queryset.filter(scheduled_at__isnull=True)

    if has_started is True:
        queryset = queryset.filter(started_at__isnull=False)
    elif has_started is False:
        queryset = queryset.filter(started_at__isnull=True)

    if has_been_sent is True:
        queryset = queryset.filter(sent_at__isnull=False)
    elif has_been_sent is False:
        queryset = queryset.filter(sent_at__isnull=True)

    if has_been_delivered is True:
        queryset = queryset.filter(
            status=PaymentLinkDistribution.Status.DELIVERED,
            delivered_at__isnull=False,
        )
    elif has_been_delivered is False:
        queryset = queryset.exclude(
            status=PaymentLinkDistribution.Status.DELIVERED,
            delivered_at__isnull=False,
        )

    if is_terminal is True:
        queryset = queryset.filter(
            status__in=PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES
        )
    elif is_terminal is False:
        queryset = queryset.exclude(
            status__in=PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES
        )

    if can_be_retried is True:
        queryset = queryset.filter(
            status=PaymentLinkDistribution.Status.FAILED
        )
    elif can_be_retried is False:
        queryset = queryset.exclude(
            status=PaymentLinkDistribution.Status.FAILED
        )

    if ordering in PAYMENT_LINK_DISTRIBUTION_ORDERING_FIELDS:
        queryset = queryset.order_by(ordering)

    return queryset


def get_payment_link_distribution_by_id(
    distribution_id: UUID | str,
    *,
    share_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkDistribution | None:
    """Return a distribution by primary key within the optional supplied scope."""
    queryset = get_payment_link_distribution_queryset().filter(
        pk=distribution_id
    )

    if share_id is not None:
        queryset = queryset.filter(share_id=share_id)

    if payment_link_id is not None:
        queryset = queryset.filter(share__payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            share__payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(
            share__payment_link__context_id=context_id
        )

    return queryset.first()


def get_payment_link_distribution_by_idempotency_key(
    idempotency_key: str,
) -> PaymentLinkDistribution | None:
    """Return a distribution by its unique idempotency key."""
    if not idempotency_key:
        return None

    return get_payment_link_distribution_queryset().filter(
        idempotency_key=idempotency_key
    ).first()


def get_payment_link_distribution_by_provider_reference(
    provider_reference: str,
    *,
    provider: str | None = None,
) -> PaymentLinkDistribution | None:
    """Return a distribution by its provider-assigned reference."""
    if not provider_reference:
        return None

    queryset = get_payment_link_distribution_queryset().filter(
        provider_reference=provider_reference
    )

    if provider is not None:
        queryset = queryset.filter(provider=provider)

    return queryset.first()


def get_payment_link_distributions_for_share(
    share_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkDistribution]:
    """Return all distribution attempts associated with a payment link share."""
    return get_payment_link_distributions(
        share_id=share_id,
        **filters,
    )


def get_payment_link_distributions_for_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distribution attempts associated with a payment link."""
    return get_payment_link_distributions(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_link_distributions_for_organization(
    organization_id: UUID | str,
    *,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distribution attempts belonging to an organization."""
    return get_payment_link_distributions(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_link_distributions_for_context(
    organization_id: UUID | str,
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distribution attempts belonging to an organization context."""
    return get_payment_link_distributions(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_pending_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    share_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions awaiting queueing or processing."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.PENDING,
        organization_id=organization_id,
        context_id=context_id,
        share_id=share_id,
    )


def get_queued_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    due_at: datetime | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return queued distributions, optionally limited to those due for dispatch."""
    queryset = get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.QUEUED,
        organization_id=organization_id,
        context_id=context_id,
    )

    if due_at is not None:
        queryset = queryset.filter(
            Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=due_at)
        )

    return queryset


def get_processing_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions currently being processed."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.PROCESSING,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_active_processing_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return queued and processing distributions."""
    return get_payment_link_distributions(
        statuses=[
            PaymentLinkDistribution.Status.QUEUED,
            PaymentLinkDistribution.Status.PROCESSING,
        ],
        organization_id=organization_id,
        context_id=context_id,
    )


def get_sent_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions successfully sent to a provider."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.SENT,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_delivered_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    delivered_after: datetime | None = None,
    delivered_before: datetime | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions with confirmed delivery."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.DELIVERED,
        organization_id=organization_id,
        context_id=context_id,
        delivered_after=delivered_after,
        delivered_before=delivered_before,
    )


def get_failed_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    failed_after: datetime | None = None,
    failed_before: datetime | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return failed distribution attempts."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.FAILED,
        organization_id=organization_id,
        context_id=context_id,
        failed_after=failed_after,
        failed_before=failed_before,
    )


def get_cancelled_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return cancelled distribution attempts."""
    return get_payment_link_distributions(
        status=PaymentLinkDistribution.Status.CANCELLED,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_terminal_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions that have reached a terminal status."""
    return get_payment_link_distributions(
        statuses=list(PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES),
        organization_id=organization_id,
        context_id=context_id,
    )


def get_retryable_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return failed distributions eligible for a retry attempt."""
    return get_failed_payment_link_distributions(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_scheduled_payment_link_distributions(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    due_at: datetime | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return pending or queued distributions with a scheduled dispatch time."""
    queryset = get_payment_link_distributions(
        organization_id=organization_id,
        context_id=context_id,
        has_scheduled_time=True,
        statuses=[
            PaymentLinkDistribution.Status.PENDING,
            PaymentLinkDistribution.Status.QUEUED,
        ],
    )

    if due_at is not None:
        queryset = queryset.filter(scheduled_at__lte=due_at)

    return queryset


def get_payment_link_distribution_attempts(
    share_id: UUID | str,
) -> QuerySet[PaymentLinkDistribution]:
    """Return all attempts for a share in ascending attempt-number order."""
    return get_payment_link_distribution_queryset().filter(
        share_id=share_id
    ).order_by("attempt_number")


def get_latest_payment_link_distribution_attempt(
    share_id: UUID | str,
) -> PaymentLinkDistribution | None:
    """Return the most recent attempt for a share by attempt number."""
    return get_payment_link_distribution_queryset().filter(
        share_id=share_id
    ).order_by("-attempt_number").first()


def get_next_payment_link_distribution_attempt_number(
    share_id: UUID | str,
) -> int:
    """
    Return the next sequential attempt number for a share.

    Callers creating attempts concurrently should lock the share or otherwise
    serialize creation in a transaction. This read alone does not reserve the
    returned attempt number.
    """
    latest_attempt = get_latest_payment_link_distribution_attempt(share_id)

    if latest_attempt is None:
        return 1

    return latest_attempt.attempt_number + 1


def get_payment_link_distribution_count(
    *,
    share_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    distribution_type: str | None = None,
) -> int:
    """Return the number of distribution attempts matching the supplied scope."""
    queryset = PaymentLinkDistribution.objects.all()

    if share_id is not None:
        queryset = queryset.filter(share_id=share_id)

    if payment_link_id is not None:
        queryset = queryset.filter(share__payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            share__payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(
            share__payment_link__context_id=context_id
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if distribution_type is not None:
        queryset = queryset.filter(distribution_type=distribution_type)

    return queryset.count()


def payment_link_distribution_exists(
    *,
    distribution_id: UUID | str | None = None,
    share_id: UUID | str | None = None,
    idempotency_key: str | None = None,
    provider_reference: str | None = None,
) -> bool:
    """Check whether a distribution exists for any supplied identifier."""
    identifiers = (
        distribution_id,
        share_id,
        idempotency_key,
        provider_reference,
    )

    if not any(value is not None for value in identifiers):
        return False

    queryset = PaymentLinkDistribution.objects.all()

    if distribution_id is not None:
        queryset = queryset.filter(pk=distribution_id)

    if share_id is not None:
        queryset = queryset.filter(share_id=share_id)

    if idempotency_key is not None:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if provider_reference is not None:
        queryset = queryset.filter(provider_reference=provider_reference)

    return queryset.exists()


def get_payment_link_distributions_with_errors(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions containing provider error information."""
    return get_payment_link_distributions(
        organization_id=organization_id,
        context_id=context_id,
        has_error=True,
    )


def get_payment_link_distributions_by_provider(
    provider: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions handled by a particular provider."""
    return get_payment_link_distributions(
        provider=provider,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_distributions_created_between(
    start: datetime,
    end: datetime,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions created within an inclusive datetime range."""
    return get_payment_link_distributions(
        created_after=start,
        created_before=end,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_distributions_updated_since(
    since: datetime,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """Return distributions updated at or after the supplied datetime."""
    return get_payment_link_distributions(
        updated_after=since,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_distributions_for_update(
    *,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    distribution_ids: list[UUID | str] | None = None,
) -> QuerySet[PaymentLinkDistribution]:
    """
    Return distribution rows with row-level write locks.

    Call this selector inside transaction.atomic() when a service needs to
    coordinate distribution attempts or update delivery state safely.
    """
    queryset = PaymentLinkDistribution.objects.select_for_update().select_related(
        "share",
        "share__payment_link",
    )

    if share_id is not None:
        queryset = queryset.filter(share_id=share_id)

    if organization_id is not None:
        queryset = queryset.filter(
            share__payment_link__organization_id=organization_id
        )

    if distribution_ids is not None:
        queryset = queryset.filter(pk__in=distribution_ids)

    return queryset


def get_payment_link_distribution_for_update(
    distribution_id: UUID | str,
    *,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution | None:
    """
    Return one distribution with a row-level write lock.

    The caller must evaluate this selector inside transaction.atomic().
    """
    queryset = get_payment_link_distributions_for_update(
        share_id=share_id,
        organization_id=organization_id,
        distribution_ids=[distribution_id],
    )

    return queryset.first()