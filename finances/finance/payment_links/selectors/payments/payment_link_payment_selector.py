from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable

from django.db.models import Count, Q, QuerySet, Sum

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)


DEFAULT_ORDERING = ("-created_at",)
ALLOWED_ORDERING_FIELDS = {
    "amount",
    "created_at",
    "updated_at",
    "paid_at",
    "failed_at",
    "cancelled_at",
    "expires_at",
    "reference",
    "provider_reference",
    "status",
    "currency",
    "customer_email",
}
SEARCH_FIELDS = (
    "reference",
    "provider_reference",
    "customer_name",
    "customer_email",
    "customer_phone",
    "description",
    "failure_code",
    "failure_message",
    "provider_response_code",
    "provider_response_message",
)


def get_payment_link_payment_queryset(
    *,
    select_related: bool = True,
    prefetch_related: bool = False,
) -> QuerySet[PaymentLinkPayment]:
    """
    Return the base payment queryset with optional relationship loading.
    """
    queryset = PaymentLinkPayment.objects.all()

    if select_related:
        queryset = queryset.select_related(
            "payment_link",
            "payment_method",
            "provider",
        )

    if prefetch_related:
        queryset = queryset.prefetch_related(
            "allocations",
        )

    return queryset


def get_payment_link_payment_by_id(
    payment_id: Any,
) -> PaymentLinkPayment | None:
    if payment_id is None:
        return None

    return get_payment_link_payment_queryset().filter(pk=payment_id).first()


def get_payment_link_payment_by_id_or_raise(
    payment_id: Any,
) -> PaymentLinkPayment:
    return get_payment_link_payment_queryset().get(pk=payment_id)


def get_payment_link_payment_by_reference(
    reference: str,
) -> PaymentLinkPayment | None:
    if not reference:
        return None

    return get_payment_link_payment_queryset().filter(
        reference=reference,
    ).first()


def get_payment_link_payment_by_provider_reference(
    provider_reference: str,
    *,
    provider_id: Any = None,
) -> PaymentLinkPayment | None:
    if not provider_reference:
        return None

    queryset = get_payment_link_payment_queryset().filter(
        provider_reference=provider_reference,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.first()


def get_payment_link_payment_by_idempotency_key(
    idempotency_key: str,
    *,
    organization_id: Any,
) -> PaymentLinkPayment | None:
    if not idempotency_key or organization_id is None:
        return None

    return get_payment_link_payment_queryset().filter(
        organization_id=organization_id,
        idempotency_key=idempotency_key,
    ).first()


def get_payment_link_payments(
    *,
    payment_link_id: Any = None,
    payment_method_id: Any = None,
    provider_id: Any = None,
    organization_id: Any = None,
    context_id: Any = None,
    reference: str | None = None,
    provider_reference: str | None = None,
    idempotency_key: str | None = None,
    status: str | None = None,
    statuses: Iterable[str] | None = None,
    payment_channel: str | None = None,
    currency: str | None = None,
    customer_name: str | None = None,
    customer_email: str | None = None,
    customer_phone: str | None = None,
    min_amount: Decimal | int | str | None = None,
    max_amount: Decimal | int | str | None = None,
    min_refunded_amount: Decimal | int | str | None = None,
    max_refunded_amount: Decimal | int | str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    updated_from: datetime | None = None,
    updated_to: datetime | None = None,
    paid_from: datetime | None = None,
    paid_to: datetime | None = None,
    expires_from: datetime | None = None,
    expires_to: datetime | None = None,
    is_expired: bool | None = None,
    is_refundable: bool | None = None,
    search: str | None = None,
    metadata: dict[str, Any] | None = None,
    ordering: str | Iterable[str] | None = None,
    select_related: bool = True,
    prefetch_related: bool = False,
) -> QuerySet[PaymentLinkPayment]:
    """
    Retrieve payments using the supported payment, customer, amount,
    lifecycle, date, and metadata filters.
    """
    queryset = get_payment_link_payment_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if payment_method_id is not None:
        queryset = queryset.filter(payment_method_id=payment_method_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if reference:
        queryset = queryset.filter(reference=reference)

    if provider_reference:
        queryset = queryset.filter(
            provider_reference=provider_reference,
        )

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if status:
        queryset = queryset.filter(status=status)

    if statuses is not None:
        status_values = list(statuses)
        queryset = queryset.filter(status__in=status_values)

    if payment_channel:
        queryset = queryset.filter(payment_channel=payment_channel)

    if currency:
        queryset = queryset.filter(currency=currency.upper())

    if customer_name:
        queryset = queryset.filter(
            customer_name__icontains=customer_name,
        )

    if customer_email:
        queryset = queryset.filter(
            customer_email__iexact=customer_email,
        )

    if customer_phone:
        queryset = queryset.filter(
            customer_phone__icontains=customer_phone,
        )

    if min_amount is not None:
        queryset = queryset.filter(amount__gte=min_amount)

    if max_amount is not None:
        queryset = queryset.filter(amount__lte=max_amount)

    if min_refunded_amount is not None:
        queryset = queryset.filter(
            refunded_amount__gte=min_refunded_amount,
        )

    if max_refunded_amount is not None:
        queryset = queryset.filter(
            refunded_amount__lte=max_refunded_amount,
        )

    if created_from is not None:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_to is not None:
        queryset = queryset.filter(created_at__lte=created_to)

    if updated_from is not None:
        queryset = queryset.filter(updated_at__gte=updated_from)

    if updated_to is not None:
        queryset = queryset.filter(updated_at__lte=updated_to)

    if paid_from is not None:
        queryset = queryset.filter(paid_at__gte=paid_from)

    if paid_to is not None:
        queryset = queryset.filter(paid_at__lte=paid_to)

    if expires_from is not None:
        queryset = queryset.filter(expires_at__gte=expires_from)

    if expires_to is not None:
        queryset = queryset.filter(expires_at__lte=expires_to)

    if is_expired is True:
        queryset = queryset.filter(
            expires_at__isnull=False,
            expires_at__lte=datetime.now().astimezone(),
            status__in=[
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            ],
        )
    elif is_expired is False:
        queryset = queryset.exclude(
            expires_at__isnull=False,
            expires_at__lte=datetime.now().astimezone(),
            status__in=[
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            ],
        )

    if is_refundable is True:
        queryset = queryset.filter(
            status__in=[
                PaymentLinkPayment.Status.SUCCEEDED,
                PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            ],
            refunded_amount__lt=models_f_amount(),
        )
    elif is_refundable is False:
        queryset = queryset.exclude(
            status__in=[
                PaymentLinkPayment.Status.SUCCEEDED,
                PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            ],
            refunded_amount__lt=models_f_amount(),
        )

    if search:
        queryset = queryset.filter(models_q_search(search))

    if metadata:
        for key, value in metadata.items():
            queryset = queryset.filter(
                **{f"metadata__{key}": value},
            )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_pending_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.PENDING,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_processing_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.PROCESSING,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_successful_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.SUCCEEDED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_failed_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.FAILED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_cancelled_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.CANCELLED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_expired_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.EXPIRED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_refunded_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.REFUNDED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_partially_refunded_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return _get_payments_by_status(
        PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def get_terminal_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        statuses=[
            PaymentLinkPayment.Status.SUCCEEDED,
            PaymentLinkPayment.Status.FAILED,
            PaymentLinkPayment.Status.CANCELLED,
            PaymentLinkPayment.Status.EXPIRED,
            PaymentLinkPayment.Status.REFUNDED,
        ],
    )


def get_refundable_payment_link_payments(
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        statuses=[
            PaymentLinkPayment.Status.SUCCEEDED,
            PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        ],
    ).filter(
        refunded_amount__lt=models_f_amount(),
    )


def get_payment_link_payments_by_channel(
    payment_channel: str,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_channel=payment_channel,
    )


def get_payment_link_payments_by_currency(
    currency: str,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(currency=currency)


def get_payment_link_payments_for_payment_link(
    payment_link_id: Any,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_link_id=payment_link_id,
    )


def get_payment_link_payments_for_payment_method(
    payment_method_id: Any,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_method_id=payment_method_id,
    )


def get_payment_link_payments_for_provider(
    provider_id: Any,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(provider_id=provider_id)


def get_payment_link_payments_for_organization(
    organization_id: Any,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        organization_id=organization_id,
    )


def get_payment_link_payments_for_context(
    context_id: Any,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(context_id=context_id)


def get_payment_link_payments_for_customer(
    *,
    customer_email: str | None = None,
    customer_phone: str | None = None,
) -> QuerySet[PaymentLinkPayment]:
    queryset = get_payment_link_payment_queryset()

    if customer_email:
        queryset = queryset.filter(
            customer_email__iexact=customer_email,
        )

    if customer_phone:
        queryset = queryset.filter(
            customer_phone=customer_phone,
        )

    return queryset


def get_payment_link_payment_count(**filters) -> int:
    return get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    ).count()


def get_payment_link_payment_amounts(
    **filters,
) -> dict[str, Decimal | int]:
    """
    Return aggregate transaction amounts and the number of matching records.
    """
    queryset = get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    )

    aggregates = queryset.aggregate(
        total_amount=Sum("amount"),
        total_provider_fee=Sum("provider_fee"),
        total_platform_fee=Sum("platform_fee"),
        total_fees=Sum("total_fee"),
        total_net_amount=Sum("net_amount"),
        total_refunded_amount=Sum("refunded_amount"),
    )

    return {
        "total_amount": aggregates["total_amount"] or Decimal("0.00"),
        "total_provider_fee": (
            aggregates["total_provider_fee"] or Decimal("0.00")
        ),
        "total_platform_fee": (
            aggregates["total_platform_fee"] or Decimal("0.00")
        ),
        "total_fees": aggregates["total_fees"] or Decimal("0.00"),
        "total_net_amount": (
            aggregates["total_net_amount"] or Decimal("0.00")
        ),
        "total_refunded_amount": (
            aggregates["total_refunded_amount"] or Decimal("0.00")
        ),
        "count": queryset.count(),
    }


def get_payment_link_payment_total_amount(
    **filters,
) -> Decimal:
    return get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


def get_payment_link_payment_total_net_amount(
    **filters,
) -> Decimal:
    return get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    ).aggregate(total=Sum("net_amount"))["total"] or Decimal("0.00")


def get_payment_link_payment_total_refunded_amount(
    **filters,
) -> Decimal:
    return get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    ).aggregate(total=Sum("refunded_amount"))["total"] or Decimal("0.00")


def payment_link_payment_exists(
    *,
    payment_id: Any = None,
    reference: str | None = None,
    provider_reference: str | None = None,
    idempotency_key: str | None = None,
    organization_id: Any = None,
) -> bool:
    """
    Check whether a payment exists using the supplied identity filters.

    Multiple supplied identifiers are combined with AND semantics.
    """
    queryset = PaymentLinkPayment.objects.all()

    if payment_id is not None:
        queryset = queryset.filter(pk=payment_id)

    if reference:
        queryset = queryset.filter(reference=reference)

    if provider_reference:
        queryset = queryset.filter(
            provider_reference=provider_reference,
        )

    if idempotency_key:
        queryset = queryset.filter(idempotency_key=idempotency_key)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if not any(
        (
            payment_id is not None,
            bool(reference),
            bool(provider_reference),
            bool(idempotency_key),
            organization_id is not None,
        )
    ):
        return False

    return queryset.exists()


def get_payment_link_payment_status_choices() -> list[tuple[str, str]]:
    return list(PaymentLinkPayment.Status.choices)


def get_payment_link_payment_channel_choices() -> list[tuple[str, str]]:
    return list(PaymentLinkPayment.PaymentChannel.choices)


def get_payment_link_payment_status_counts(
    **filters,
) -> dict[str, int]:
    queryset = get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    )

    rows = queryset.values("status").annotate(
        total=Count("id"),
    )

    counts = {
        status: 0
        for status, _label in PaymentLinkPayment.Status.choices
    }

    counts.update(
        {
            row["status"]: row["total"]
            for row in rows
        },
    )

    return counts


def get_payment_link_payment_channel_counts(
    **filters,
) -> dict[str, int]:
    queryset = get_payment_link_payments(
        select_related=False,
        prefetch_related=False,
        **filters,
    )

    rows = queryset.values("payment_channel").annotate(
        total=Count("id"),
    )

    counts = {
        channel: 0
        for channel, _label in PaymentLinkPayment.PaymentChannel.choices
    }

    counts.update(
        {
            row["payment_channel"]: row["total"]
            for row in rows
        },
    )

    return counts


def models_q_search(search: str) -> Q:
    """
    Build a case-insensitive search expression across payment text fields.
    """
    query = Q()

    if not search:
        return query

    for field in SEARCH_FIELDS:
        query |= Q(**{f"{field}__icontains": search})

    return query


def _get_payments_by_status(
    status: str,
    *,
    payment_link_id: Any = None,
    organization_id: Any = None,
) -> QuerySet[PaymentLinkPayment]:
    return get_payment_link_payments(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        status=status,
    )


def _normalize_ordering(
    ordering: str | Iterable[str] | None,
) -> tuple[str, ...]:
    if ordering is None:
        return DEFAULT_ORDERING

    if isinstance(ordering, str):
        ordering_fields = (ordering,)
    else:
        ordering_fields = tuple(ordering)

    if not ordering_fields:
        return DEFAULT_ORDERING

    normalized = []

    for field in ordering_fields:
        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in ALLOWED_ORDERING_FIELDS:
            raise ValueError(
                f"Unsupported payment ordering field: {field}",
            )

        normalized.append(
            f"-{field_name}" if descending else field_name,
        )

    return tuple(normalized)


def models_f_amount():
    """
    Return an F expression for comparing refunded and original amounts.
    """
    from django.db.models import F

    return F("amount")