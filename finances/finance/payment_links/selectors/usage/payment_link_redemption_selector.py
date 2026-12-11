from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Count, QuerySet, Sum, Q
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
)


def get_payment_link_redemption_queryset(
    *,
    select_related: bool = True,
) -> QuerySet[PaymentLinkRedemption]:
    """
    Return the base redemption queryset with commonly accessed relationships
    selected to avoid unnecessary database queries.
    """
    queryset = PaymentLinkRedemption.objects.all()

    if select_related:
        queryset = queryset.select_related("payment_link", "payment")

    return queryset


def get_payment_link_redemption_by_id(
    redemption_id: UUID | str,
    *,
    select_related: bool = True,
) -> PaymentLinkRedemption | None:
    if not redemption_id:
        return None

    return get_payment_link_redemption_queryset(
        select_related=select_related,
    ).filter(pk=redemption_id).first()


def get_payment_link_redemption_by_id_or_raise(
    redemption_id: UUID | str,
    *,
    select_related: bool = True,
) -> PaymentLinkRedemption:
    return get_payment_link_redemption_queryset(
        select_related=select_related,
    ).get(pk=redemption_id)


def get_payment_link_redemption_by_reference(
    reference: str,
    *,
    select_related: bool = True,
) -> PaymentLinkRedemption | None:
    if not reference:
        return None

    return get_payment_link_redemption_queryset(
        select_related=select_related,
    ).filter(reference=reference).first()


def get_payment_link_redemption_by_external_reference(
    external_reference: str,
    *,
    organization_id: UUID | str | None = None,
    select_related: bool = True,
) -> PaymentLinkRedemption | None:
    if not external_reference:
        return None

    queryset = get_payment_link_redemption_queryset(
        select_related=select_related,
    ).filter(external_reference=external_reference)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    return queryset.first()


def get_payment_link_redemption_by_idempotency_key(
    idempotency_key: str,
    *,
    organization_id: UUID | str,
    select_related: bool = True,
) -> PaymentLinkRedemption | None:
    if not idempotency_key or organization_id is None:
        return None

    return get_payment_link_redemption_queryset(
        select_related=select_related,
    ).filter(
        organization_id=organization_id,
        idempotency_key=idempotency_key,
    ).first()


def get_payment_link_redemptions(
    *,
    payment_link_id: UUID | str | None = None,
    payment_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    reference: str | None = None,
    external_reference: str | None = None,
    idempotency_key: str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    currency: str | None = None,
    redeemed_by: str | None = None,
    beneficiary_reference: str | None = None,
    beneficiary_name: str | None = None,
    customer_email: str | None = None,
    customer_phone: str | None = None,
    min_amount: Decimal | int | str | None = None,
    max_amount: Decimal | int | str | None = None,
    min_quantity: int | None = None,
    max_quantity: int | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    updated_after: datetime | None = None,
    updated_before: datetime | None = None,
    redeemed_after: datetime | None = None,
    redeemed_before: datetime | None = None,
    failed_after: datetime | None = None,
    failed_before: datetime | None = None,
    reversed_after: datetime | None = None,
    reversed_before: datetime | None = None,
    cancelled_after: datetime | None = None,
    cancelled_before: datetime | None = None,
    search: str | None = None,
    metadata: dict[str, Any] | None = None,
    metadata_contains: dict[str, Any] | None = None,
    ordering: str | list[str] | tuple[str, ...] | None = None,
    select_related: bool = True,
    limit: int | None = None,
) -> QuerySet[PaymentLinkRedemption]:
    """
    Return redemptions filtered by ownership, relationships, lifecycle,
    customer details, amount, dates, metadata, and free-text search.
    """
    queryset = get_payment_link_redemption_queryset(
        select_related=select_related,
    )

    filters: dict[str, Any] = {}

    exact_filters = {
        "payment_link_id": payment_link_id,
        "payment_id": payment_id,
        "organization_id": organization_id,
        "context_id": context_id,
        "reference": reference,
        "external_reference": external_reference,
        "idempotency_key": idempotency_key,
        "status": status,
        "currency": currency.upper() if currency else None,
        "redeemed_by": redeemed_by,
        "beneficiary_reference": beneficiary_reference,
        "beneficiary_name": beneficiary_name,
        "customer_email": customer_email,
        "customer_phone": customer_phone,
    }

    for field, value in exact_filters.items():
        if value is not None:
            filters[field] = value

    if filters:
        queryset = queryset.filter(**filters)

    if statuses is not None:
        normalized_statuses = [
            item for item in statuses if item in PaymentLinkRedemption.Status.values
        ]
        queryset = queryset.filter(status__in=normalized_statuses)

    if min_amount is not None:
        queryset = queryset.filter(amount__gte=Decimal(str(min_amount)))

    if max_amount is not None:
        queryset = queryset.filter(amount__lte=Decimal(str(max_amount)))

    if min_quantity is not None:
        queryset = queryset.filter(quantity__gte=min_quantity)

    if max_quantity is not None:
        queryset = queryset.filter(quantity__lte=max_quantity)

    date_filters = {
        "created_at__gte": created_after,
        "created_at__lte": created_before,
        "updated_at__gte": updated_after,
        "updated_at__lte": updated_before,
        "redeemed_at__gte": redeemed_after,
        "redeemed_at__lte": redeemed_before,
        "failed_at__gte": failed_after,
        "failed_at__lte": failed_before,
        "reversed_at__gte": reversed_after,
        "reversed_at__lte": reversed_before,
        "cancelled_at__gte": cancelled_after,
        "cancelled_at__lte": cancelled_before,
    }

    queryset = queryset.filter(
        **{
            field: value
            for field, value in date_filters.items()
            if value is not None
        }
    )

    if metadata:
        queryset = queryset.filter(metadata__contains=metadata)

    if metadata_contains:
        queryset = queryset.filter(metadata__contains=metadata_contains)

    if search:
        search_query = Q(reference__icontains=search)
        search_query |= Q(external_reference__icontains=search)
        search_query |= Q(beneficiary_reference__icontains=search)
        search_query |= Q(beneficiary_name__icontains=search)
        search_query |= Q(redeemed_by__icontains=search)
        search_query |= Q(customer_email__icontains=search)
        search_query |= Q(customer_phone__icontains=search)
        search_query |= Q(description__icontains=search)
        search_query |= Q(failure_code__icontains=search)
        search_query |= Q(failure_message__icontains=search)

        queryset = queryset.filter(search_query)

    if ordering:
        ordering_fields = (
            [ordering]
            if isinstance(ordering, str)
            else list(ordering)
        )
        valid_fields = {
            "created_at",
            "updated_at",
            "amount",
            "quantity",
            "status",
            "currency",
            "redeemed_at",
            "failed_at",
            "reversed_at",
            "cancelled_at",
            "reference",
        }
        normalized_ordering = []

        for field in ordering_fields:
            descending = field.startswith("-")
            field_name = field[1:] if descending else field

            if field_name in valid_fields:
                normalized_ordering.append(
                    f"-{field_name}" if descending else field_name
                )

        if normalized_ordering:
            queryset = queryset.order_by(*normalized_ordering)

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset


def get_pending_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        status=PaymentLinkRedemption.Status.PENDING,
        **filters,
    )


def get_redeemed_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        status=PaymentLinkRedemption.Status.REDEEMED,
        **filters,
    )


def get_successful_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_redeemed_payment_link_redemptions(**filters)


def get_failed_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        status=PaymentLinkRedemption.Status.FAILED,
        **filters,
    )


def get_reversed_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        status=PaymentLinkRedemption.Status.REVERSED,
        **filters,
    )


def get_cancelled_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        status=PaymentLinkRedemption.Status.CANCELLED,
        **filters,
    )


def get_terminal_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        statuses=[
            PaymentLinkRedemption.Status.REDEEMED,
            PaymentLinkRedemption.Status.FAILED,
            PaymentLinkRedemption.Status.REVERSED,
            PaymentLinkRedemption.Status.CANCELLED,
        ],
        **filters,
    )


def get_active_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_pending_payment_link_redemptions(**filters)


def get_reversible_payment_link_redemptions(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_redeemed_payment_link_redemptions(**filters)


def get_payment_link_redemptions_for_payment_link(
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        **filters,
    )


def get_payment_link_redemptions_for_payment(
    payment_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        payment_id=payment_id,
        **filters,
    )


def get_payment_link_redemptions_for_organization(
    organization_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        organization_id=organization_id,
        **filters,
    )


def get_payment_link_redemptions_for_context(
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        context_id=context_id,
        **filters,
    )


def get_payment_link_redemptions_for_customer(
    *,
    customer_email: str | None = None,
    customer_phone: str | None = None,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    if not customer_email and not customer_phone:
        return get_payment_link_redemptions(
            organization_id=organization_id,
            **filters,
        ).none()

    queryset = get_payment_link_redemption_queryset()

    customer_query = Q()
    if customer_email:
        customer_query |= Q(customer_email__iexact=customer_email)
    if customer_phone:
        customer_query |= Q(customer_phone=customer_phone)

    queryset = queryset.filter(customer_query)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if filters:
        queryset = queryset.filter(**filters)

    return queryset


def get_payment_link_redemptions_for_beneficiary(
    beneficiary_reference: str,
    *,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    if not beneficiary_reference:
        return get_payment_link_redemptions(
            organization_id=organization_id,
            **filters,
        ).none()

    queryset = get_payment_link_redemptions(
        beneficiary_reference=beneficiary_reference,
        organization_id=organization_id,
        **filters,
    )

    return queryset


def get_payment_link_redemptions_by_currency(
    currency: str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        currency=currency,
        **filters,
    )


def get_payment_link_redemptions_by_amount_range(
    minimum: Decimal | int | str,
    maximum: Decimal | int | str,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        min_amount=minimum,
        max_amount=maximum,
        **filters,
    )


def get_payment_link_redemptions_created_between(
    start: datetime,
    end: datetime,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        created_after=start,
        created_before=end,
        **filters,
    )


def get_recent_payment_link_redemptions(
    *,
    days: int = 30,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    from datetime import timedelta

    cutoff = timezone.now() - timedelta(days=max(0, days))

    return get_payment_link_redemptions(
        organization_id=organization_id,
        created_after=cutoff,
        **filters,
    )


def get_payment_link_redemption_count(
    *,
    payment_link_id: UUID | str | None = None,
    payment_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    currency: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
) -> int:
    return get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        payment_id=payment_id,
        organization_id=organization_id,
        context_id=context_id,
        status=status,
        statuses=statuses,
        currency=currency,
        created_after=created_after,
        created_before=created_before,
        select_related=False,
    ).count()


def get_payment_link_redemption_amount_total(
    *,
    payment_link_id: UUID | str | None = None,
    payment_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    currency: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
) -> Decimal:
    result = get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        payment_id=payment_id,
        organization_id=organization_id,
        context_id=context_id,
        status=status,
        statuses=statuses,
        currency=currency,
        created_after=created_after,
        created_before=created_before,
        select_related=False,
    ).aggregate(total=Sum("amount"))

    return result["total"] or Decimal("0.00")


def get_payment_link_redemption_quantity_total(
    *,
    payment_link_id: UUID | str | None = None,
    payment_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
) -> int:
    result = get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        payment_id=payment_id,
        organization_id=organization_id,
        context_id=context_id,
        status=status,
        statuses=statuses,
        select_related=False,
    ).aggregate(total=Sum("quantity"))

    return result["total"] or 0


def get_payment_link_redemption_status_counts(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> dict[str, int]:
    queryset = get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        select_related=False,
    )

    return {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(count=Count("id"))
    }


def get_payment_link_redemption_currency_totals(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> dict[str, Decimal]:
    queryset = get_payment_link_redemptions(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        select_related=False,
    )

    return {
        item["currency"]: item["total"] or Decimal("0.00")
        for item in queryset.values("currency").annotate(
            total=Sum("amount")
        )
    }


def payment_link_redemption_exists(
    *,
    redemption_id: UUID | str | None = None,
    reference: str | None = None,
    idempotency_key: str | None = None,
    organization_id: UUID | str | None = None,
    external_reference: str | None = None,
) -> bool:
    filters: dict[str, Any] = {}

    if redemption_id is not None:
        filters["pk"] = redemption_id
    if reference is not None:
        filters["reference"] = reference
    if external_reference is not None:
        filters["external_reference"] = external_reference
    if idempotency_key is not None:
        filters["idempotency_key"] = idempotency_key
    if organization_id is not None:
        filters["organization_id"] = organization_id

    if not filters:
        return False

    return PaymentLinkRedemption.objects.filter(**filters).exists()


def get_payment_link_redemption_choices() -> list[tuple[str, str]]:
    return list(PaymentLinkRedemption.Status.choices)


def get_payment_link_redemption_status_counts_by_organization(
    organization_id: UUID | str,
) -> dict[str, int]:
    return get_payment_link_redemption_status_counts(
        organization_id=organization_id,
    )


def get_payment_link_redemptions_with_failures(
    *,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_failed_payment_link_redemptions(
        organization_id=organization_id,
        **filters,
    )


def get_payment_link_redemptions_with_external_references(
    *,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    queryset = get_payment_link_redemptions(
        organization_id=organization_id,
        **filters,
    ).exclude(external_reference="")

    return queryset


def get_payment_link_redemptions_without_payment(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        **filters,
    ).filter(payment__isnull=True)


def get_payment_link_redemptions_with_payment(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        **filters,
    ).filter(payment__isnull=False)


def get_payment_link_redemptions_with_beneficiary(
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    return get_payment_link_redemptions(
        **filters,
    ).exclude(beneficiary_reference="").exclude(beneficiary_name="")


def get_payment_link_redemptions_for_email_domain(
    domain: str,
    *,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkRedemption]:
    if not domain:
        return get_payment_link_redemptions(
            organization_id=organization_id,
            **filters,
        ).none()

    normalized_domain = domain.lstrip("@").lower()

    queryset = get_payment_link_redemption_queryset().filter(
        customer_email__iendswith=f"@{normalized_domain}"
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if filters:
        queryset = queryset.filter(**filters)

    return queryset