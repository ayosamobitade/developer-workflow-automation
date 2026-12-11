from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import QuerySet, Sum

from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)


def get_payment_link_payment_allocation_queryset(
    *,
    select_related: bool = True,
    prefetch_related: bool = False,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """
    Return the base allocation queryset with optional relationship loading.
    """
    queryset = PaymentLinkPaymentAllocation.objects.all()

    if select_related:
        queryset = queryset.select_related("payment")

    if prefetch_related:
        queryset = queryset.prefetch_related("payment__allocations")

    return queryset


def get_payment_link_payment_allocation_by_id(
    allocation_id: Any,
) -> PaymentLinkPaymentAllocation | None:
    """Retrieve an allocation by its primary key."""
    if allocation_id is None:
        return None

    return get_payment_link_payment_allocation_queryset().filter(
        pk=allocation_id,
    ).first()


def get_payment_link_payment_allocation_by_id_or_raise(
    allocation_id: Any,
) -> PaymentLinkPaymentAllocation:
    """Retrieve an allocation by primary key or raise DoesNotExist."""
    return get_payment_link_payment_allocation_queryset().get(
        pk=allocation_id,
    )


def get_payment_link_payment_allocation_by_reference(
    reference: str,
) -> PaymentLinkPaymentAllocation | None:
    """Retrieve an allocation using its unique reference."""
    if not reference:
        return None

    return get_payment_link_payment_allocation_queryset().filter(
        reference=reference,
    ).first()


def get_payment_link_payment_allocation_by_external_reference(
    external_reference: str,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Retrieve allocations matching an external settlement reference."""
    if not external_reference:
        return get_payment_link_payment_allocation_queryset().none()

    return get_payment_link_payment_allocation_queryset().filter(
        external_reference=external_reference,
    )


def get_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
    payment_reference: str | None = None,
    organization_id: Any = None,
    context_id: Any = None,
    reference: str | None = None,
    allocation_type: str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    beneficiary_reference: str | None = None,
    beneficiary_name: str | None = None,
    destination_reference: str | None = None,
    external_reference: str | None = None,
    idempotency_key: str | None = None,
    currency: str | None = None,
    min_amount: Decimal | int | str | None = None,
    max_amount: Decimal | int | str | None = None,
    created_after: Any = None,
    created_before: Any = None,
    allocated_after: Any = None,
    allocated_before: Any = None,
    settled_after: Any = None,
    settled_before: Any = None,
    failed_after: Any = None,
    failed_before: Any = None,
    search: str | None = None,
    metadata_filters: dict[str, Any] | None = None,
    ordering: str | list[str] | tuple[str, ...] | None = None,
    select_related: bool = True,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """
    Return allocations matching the supplied filters.

    Organization and context filters are resolved through the associated
    payment because allocation records inherit their ownership scope from it.
    """
    queryset = get_payment_link_payment_allocation_queryset(
        select_related=select_related,
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    if payment_reference:
        queryset = queryset.filter(payment__reference=payment_reference)

    if organization_id is not None:
        queryset = queryset.filter(
            payment__organization_id=organization_id,
        )

    if context_id is not None:
        queryset = queryset.filter(payment__context_id=context_id)

    if reference:
        queryset = queryset.filter(reference=reference)

    if allocation_type:
        queryset = queryset.filter(allocation_type=allocation_type)

    if status:
        queryset = queryset.filter(status=status)

    if statuses:
        queryset = queryset.filter(status__in=statuses)

    if beneficiary_reference:
        queryset = queryset.filter(
            beneficiary_reference__iexact=beneficiary_reference,
        )

    if beneficiary_name:
        queryset = queryset.filter(
            beneficiary_name__icontains=beneficiary_name,
        )

    if destination_reference:
        queryset = queryset.filter(
            destination_reference__iexact=destination_reference,
        )

    if external_reference:
        queryset = queryset.filter(
            external_reference__iexact=external_reference,
        )

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if currency:
        queryset = queryset.filter(currency=currency.upper())

    if min_amount is not None:
        queryset = queryset.filter(amount__gte=Decimal(str(min_amount)))

    if max_amount is not None:
        queryset = queryset.filter(amount__lte=Decimal(str(max_amount)))

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if allocated_after is not None:
        queryset = queryset.filter(allocated_at__gte=allocated_after)

    if allocated_before is not None:
        queryset = queryset.filter(allocated_at__lte=allocated_before)

    if settled_after is not None:
        queryset = queryset.filter(settled_at__gte=settled_after)

    if settled_before is not None:
        queryset = queryset.filter(settled_at__lte=settled_before)

    if failed_after is not None:
        queryset = queryset.filter(failed_at__gte=failed_after)

    if failed_before is not None:
        queryset = queryset.filter(failed_at__lte=failed_before)

    if search:
        queryset = queryset.filter(
            models_q_search(search),
        )

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(
                **{f"metadata__{key}": value},
            )

    if ordering:
        ordering_fields = (
            [ordering]
            if isinstance(ordering, str)
            else list(ordering)
        )
        queryset = queryset.order_by(*ordering_fields)

    return queryset


def models_q_search(search: str):
    """Build a case-insensitive search condition across allocation text fields."""
    from django.db.models import Q

    return (
        Q(reference__icontains=search)
        | Q(beneficiary_reference__icontains=search)
        | Q(beneficiary_name__icontains=search)
        | Q(destination_reference__icontains=search)
        | Q(external_reference__icontains=search)
        | Q(description__icontains=search)
        | Q(failure_code__icontains=search)
        | Q(failure_message__icontains=search)
        | Q(payment__reference__icontains=search)
        | Q(payment__provider_reference__icontains=search)
    )


def get_pending_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return pending allocations, optionally for one payment."""
    filters = {"status": PaymentLinkPaymentAllocation.Status.PENDING}

    if payment_id is not None:
        filters["payment_id"] = payment_id

    return get_payment_link_payment_allocation_queryset().filter(**filters)


def get_committed_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations that have been allocated or settled."""
    queryset = get_payment_link_payment_allocation_queryset().filter(
        status__in=[
            PaymentLinkPaymentAllocation.Status.ALLOCATED,
            PaymentLinkPaymentAllocation.Status.SETTLED,
        ],
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    return queryset


def get_settled_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return settled allocations."""
    queryset = get_payment_link_payment_allocation_queryset().filter(
        status=PaymentLinkPaymentAllocation.Status.SETTLED,
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    return queryset


def get_failed_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return failed allocations."""
    queryset = get_payment_link_payment_allocation_queryset().filter(
        status=PaymentLinkPaymentAllocation.Status.FAILED,
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    return queryset


def get_active_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return pending, allocated, and settled allocations."""
    queryset = get_payment_link_payment_allocation_queryset().filter(
        status__in=[
            PaymentLinkPaymentAllocation.Status.PENDING,
            PaymentLinkPaymentAllocation.Status.ALLOCATED,
            PaymentLinkPaymentAllocation.Status.SETTLED,
        ],
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    return queryset


def get_terminal_payment_link_payment_allocations(
    *,
    payment_id: Any = None,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return settled, failed, cancelled, and reversed allocations."""
    queryset = get_payment_link_payment_allocation_queryset().filter(
        status__in=[
            PaymentLinkPaymentAllocation.Status.SETTLED,
            PaymentLinkPaymentAllocation.Status.FAILED,
            PaymentLinkPaymentAllocation.Status.CANCELLED,
            PaymentLinkPaymentAllocation.Status.REVERSED,
        ],
    )

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    return queryset


def get_payment_link_payment_allocations_by_type(
    allocation_type: str,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations of a particular type."""
    return get_payment_link_payment_allocation_queryset().filter(
        allocation_type=allocation_type,
    )


def get_payment_link_payment_allocations_by_beneficiary(
    beneficiary_reference: str,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations belonging to a beneficiary reference."""
    if not beneficiary_reference:
        return get_payment_link_payment_allocation_queryset().none()

    return get_payment_link_payment_allocation_queryset().filter(
        beneficiary_reference__iexact=beneficiary_reference,
    )


def get_payment_link_payment_allocations_by_currency(
    currency: str,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations denominated in a currency."""
    if not currency:
        return get_payment_link_payment_allocation_queryset().none()

    return get_payment_link_payment_allocation_queryset().filter(
        currency=currency.upper(),
    )


def get_payment_link_payment_allocations_for_organization(
    organization_id: Any,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations belonging to an organization through their payment."""
    if organization_id is None:
        return get_payment_link_payment_allocation_queryset().none()

    return get_payment_link_payment_allocation_queryset().filter(
        payment__organization_id=organization_id,
    )


def get_payment_link_payment_allocations_for_context(
    context_id: Any,
) -> QuerySet[PaymentLinkPaymentAllocation]:
    """Return allocations belonging to a context through their payment."""
    if context_id is None:
        return get_payment_link_payment_allocation_queryset().none()

    return get_payment_link_payment_allocation_queryset().filter(
        payment__context_id=context_id,
    )


def get_payment_link_payment_allocation_count(
    *,
    payment_id: Any = None,
    organization_id: Any = None,
    context_id: Any = None,
    allocation_type: str | None = None,
    status: str | None = None,
    currency: str | None = None,
) -> int:
    """Count allocations matching common scope and classification filters."""
    queryset = PaymentLinkPaymentAllocation.objects.all()

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment__organization_id=organization_id,
        )

    if context_id is not None:
        queryset = queryset.filter(payment__context_id=context_id)

    if allocation_type:
        queryset = queryset.filter(allocation_type=allocation_type)

    if status:
        queryset = queryset.filter(status=status)

    if currency:
        queryset = queryset.filter(currency=currency.upper())

    return queryset.count()


def get_payment_link_payment_allocation_amounts(
    *,
    payment_id: Any = None,
    organization_id: Any = None,
    context_id: Any = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    allocation_type: str | None = None,
    currency: str | None = None,
) -> dict[str, Decimal]:
    """Return aggregate allocation amounts and count for the selected scope."""
    queryset = PaymentLinkPaymentAllocation.objects.all()

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment__organization_id=organization_id,
        )

    if context_id is not None:
        queryset = queryset.filter(payment__context_id=context_id)

    if statuses:
        queryset = queryset.filter(status__in=statuses)

    if allocation_type:
        queryset = queryset.filter(allocation_type=allocation_type)

    if currency:
        queryset = queryset.filter(currency=currency.upper())

    result = queryset.aggregate(
        total_amount=Sum("amount"),
    )

    return {
        "total_amount": result["total_amount"] or Decimal("0.00"),
        "count": Decimal(queryset.count()),
    }


def get_payment_link_payment_allocated_amount(
    payment_id: Any,
) -> Decimal:
    """Return the total amount committed to allocated or settled records."""
    if payment_id is None:
        return Decimal("0.00")

    result = get_committed_payment_link_payment_allocations(
        payment_id=payment_id,
    ).aggregate(total=Sum("amount"))

    return result["total"] or Decimal("0.00")


def get_payment_link_payment_remaining_allocatable_amount(
    payment_id: Any,
) -> Decimal:
    """
    Return the payment's remaining net amount after committed allocations.

    A missing payment returns zero. This selector performs the aggregate in
    the database and avoids loading individual allocation rows.
    """
    if payment_id is None:
        return Decimal("0.00")

    from core.finance.payment_links.models.payments.payment_link_payment import (
        PaymentLinkPayment,
    )

    payment = PaymentLinkPayment.objects.filter(
        pk=payment_id,
    ).only(
        "id",
        "net_amount",
    ).first()

    if payment is None:
        return Decimal("0.00")

    allocated_amount = get_payment_link_payment_allocated_amount(
        payment_id,
    )

    return max(
        Decimal("0.00"),
        payment.net_amount - allocated_amount,
    )


def payment_link_payment_allocation_exists(
    *,
    allocation_id: Any = None,
    reference: str | None = None,
    payment_id: Any = None,
    idempotency_key: str | None = None,
    external_reference: str | None = None,
) -> bool:
    """Check whether an allocation exists using supplied identifying fields."""
    queryset = PaymentLinkPaymentAllocation.objects.all()

    if allocation_id is not None:
        queryset = queryset.filter(pk=allocation_id)

    if reference:
        queryset = queryset.filter(reference=reference)

    if payment_id is not None:
        queryset = queryset.filter(payment_id=payment_id)

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if external_reference:
        queryset = queryset.filter(
            external_reference=external_reference,
        )

    if not any(
        value is not None and value != ""
        for value in (
            allocation_id,
            reference,
            payment_id,
            idempotency_key,
            external_reference,
        )
    ):
        return False

    return queryset.exists()


def get_payment_link_payment_allocation_choices() -> list[tuple[str, str]]:
    """Return allocation status choices."""
    return list(PaymentLinkPaymentAllocation.Status.choices)


def get_payment_link_payment_allocation_type_choices() -> list[tuple[str, str]]:
    """Return allocation type choices."""
    return list(PaymentLinkPaymentAllocation.AllocationType.choices)