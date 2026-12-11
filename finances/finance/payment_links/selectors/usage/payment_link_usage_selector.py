from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Count, Q, QuerySet, Sum
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)


def get_payment_link_usage_queryset(
    *,
    select_related: bool = True,
) -> QuerySet[PaymentLinkUsage]:
    """
    Return the base payment-link usage queryset.

    Related payment-link data is loaded by default to avoid additional
    queries when usage records are inspected.
    """
    queryset = PaymentLinkUsage.objects.all()

    if select_related:
        queryset = queryset.select_related("payment_link")

    return queryset


def get_payment_link_usage_by_id(
    usage_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkUsage] | None = None,
) -> PaymentLinkUsage | None:
    """Return a usage record by its primary key."""
    source = queryset if queryset is not None else get_payment_link_usage_queryset()
    return source.filter(pk=usage_id).first()


def get_payment_link_usage_by_id_or_raise(
    usage_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkUsage] | None = None,
) -> PaymentLinkUsage:
    """Return a usage record by primary key or raise DoesNotExist."""
    source = queryset if queryset is not None else get_payment_link_usage_queryset()
    return source.get(pk=usage_id)


def get_payment_link_usage_records(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    scope: str | None = None,
    scope_reference: str | None = None,
    status: str | None = None,
    statuses: list[str] | tuple[str, ...] | set[str] | None = None,
    currency: str | None = None,
    has_usage_limit: bool | None = None,
    has_quantity_limit: bool | None = None,
    has_amount_limit: bool | None = None,
    usage_limit_reached: bool | None = None,
    quantity_limit_reached: bool | None = None,
    amount_limit_reached: bool | None = None,
    is_limit_reached: bool | None = None,
    is_usable: bool | None = None,
    period_start_from: Any = None,
    period_start_to: Any = None,
    period_end_from: Any = None,
    period_end_to: Any = None,
    last_used_from: Any = None,
    last_used_to: Any = None,
    created_from: Any = None,
    created_to: Any = None,
    updated_from: Any = None,
    updated_to: Any = None,
    min_usage_count: int | None = None,
    max_usage_count: int | None = None,
    min_used_quantity: int | None = None,
    max_used_quantity: int | None = None,
    min_used_amount: Decimal | int | str | None = None,
    max_used_amount: Decimal | int | str | None = None,
    search: str | None = None,
    metadata: dict[str, Any] | None = None,
    metadata_contains: dict[str, Any] | None = None,
    ordering: str | list[str] | tuple[str, ...] | None = None,
    limit: int | None = None,
    queryset: QuerySet[PaymentLinkUsage] | None = None,
) -> QuerySet[PaymentLinkUsage]:
    """
    Return usage records matching the supplied criteria.

    All supplied filters are combined with AND semantics, except the
    search expression, which searches across the supported text fields.
    """
    records = queryset if queryset is not None else get_payment_link_usage_queryset()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if context_id is not None:
        records = records.filter(context_id=context_id)

    if scope is not None:
        records = records.filter(scope=scope)

    if scope_reference is not None:
        records = records.filter(scope_reference=scope_reference)

    if status is not None:
        records = records.filter(status=status)

    if statuses is not None:
        valid_statuses = [
            value for value in statuses
            if value in PaymentLinkUsage.Status.values
        ]
        records = records.filter(status__in=valid_statuses)

    if currency is not None:
        records = records.filter(currency=currency.upper())

    if has_usage_limit is not None:
        records = records.filter(
            usage_limit__isnull=not has_usage_limit,
        )

    if has_quantity_limit is not None:
        records = records.filter(
            quantity_limit__isnull=not has_quantity_limit,
        )

    if has_amount_limit is not None:
        records = records.filter(
            amount_limit__isnull=not has_amount_limit,
        )

    if usage_limit_reached is not None:
        if usage_limit_reached:
            records = records.filter(
                usage_limit__isnull=False,
                usage_count__gte=1,
            ).filter(
                usage_count__gte=__import__("django.db.models", fromlist=["F"]).F(
                    "usage_limit"
                )
            )
        else:
            records = records.filter(
                Q(usage_limit__isnull=True)
                | Q(
                    usage_limit__isnull=False,
                    usage_count__lt=__import__(
                        "django.db.models",
                        fromlist=["F"],
                    ).F("usage_limit"),
                )
            )

    if quantity_limit_reached is not None:
        from django.db.models import F

        if quantity_limit_reached:
            records = records.filter(
                quantity_limit__isnull=False,
                used_quantity__gte=F("quantity_limit"),
            )
        else:
            records = records.filter(
                Q(quantity_limit__isnull=True)
                | Q(used_quantity__lt=F("quantity_limit"))
            )

    if amount_limit_reached is not None:
        from django.db.models import F

        if amount_limit_reached:
            records = records.filter(
                amount_limit__isnull=False,
                used_amount__gte=F("amount_limit"),
            )
        else:
            records = records.filter(
                Q(amount_limit__isnull=True)
                | Q(used_amount__lt=F("amount_limit"))
            )

    if is_limit_reached is not None:
        from django.db.models import F

        reached_query = (
            Q(usage_limit__isnull=False)
            & Q(usage_count__gte=F("usage_limit"))
        ) | (
            Q(quantity_limit__isnull=False)
            & Q(used_quantity__gte=F("quantity_limit"))
        ) | (
            Q(amount_limit__isnull=False)
            & Q(used_amount__gte=F("amount_limit"))
        )

        records = records.filter(
            reached_query if is_limit_reached else ~reached_query
        )

    if is_usable is not None:
        now = timezone.now()

        usable_query = (
            Q(status=PaymentLinkUsage.Status.ACTIVE)
            & (Q(period_start__isnull=True) | Q(period_start__lte=now))
            & (Q(period_end__isnull=True) | Q(period_end__gt=now))
        )

        from django.db.models import F

        not_exhausted_query = (
            (Q(usage_limit__isnull=True) | Q(usage_count__lt=F("usage_limit")))
            & (
                Q(quantity_limit__isnull=True)
                | Q(used_quantity__lt=F("quantity_limit"))
            )
            & (
                Q(amount_limit__isnull=True)
                | Q(used_amount__lt=F("amount_limit"))
            )
        )

        usable_query &= not_exhausted_query
        records = records.filter(
            usable_query if is_usable else ~usable_query
        )

    if period_start_from is not None:
        records = records.filter(period_start__gte=period_start_from)

    if period_start_to is not None:
        records = records.filter(period_start__lte=period_start_to)

    if period_end_from is not None:
        records = records.filter(period_end__gte=period_end_from)

    if period_end_to is not None:
        records = records.filter(period_end__lte=period_end_to)

    if last_used_from is not None:
        records = records.filter(last_used_at__gte=last_used_from)

    if last_used_to is not None:
        records = records.filter(last_used_at__lte=last_used_to)

    if created_from is not None:
        records = records.filter(created_at__gte=created_from)

    if created_to is not None:
        records = records.filter(created_at__lte=created_to)

    if updated_from is not None:
        records = records.filter(updated_at__gte=updated_from)

    if updated_to is not None:
        records = records.filter(updated_at__lte=updated_to)

    if min_usage_count is not None:
        records = records.filter(usage_count__gte=min_usage_count)

    if max_usage_count is not None:
        records = records.filter(usage_count__lte=max_usage_count)

    if min_used_quantity is not None:
        records = records.filter(used_quantity__gte=min_used_quantity)

    if max_used_quantity is not None:
        records = records.filter(used_quantity__lte=max_used_quantity)

    if min_used_amount is not None:
        records = records.filter(
            used_amount__gte=Decimal(str(min_used_amount))
        )

    if max_used_amount is not None:
        records = records.filter(
            used_amount__lte=Decimal(str(max_used_amount))
        )

    if search:
        search_query = (
            Q(scope_reference__icontains=search)
            | Q(currency__icontains=search)
            | Q(metadata__icontains=search)
            | Q(payment_link__name__icontains=search)
        )
        records = records.filter(search_query)

    if metadata is not None:
        records = records.filter(metadata=metadata)

    if metadata_contains is not None:
        records = records.filter(metadata__contains=metadata_contains)

    if ordering:
        if isinstance(ordering, str):
            ordering_fields = [ordering]
        else:
            ordering_fields = list(ordering)
        records = records.order_by(*ordering_fields)

    if limit is not None:
        records = records[:max(int(limit), 0)]

    return records


def get_active_payment_link_usage_records(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return active usage buckets."""
    return get_payment_link_usage_records(
        status=PaymentLinkUsage.Status.ACTIVE,
        **filters,
    )


def get_exhausted_payment_link_usage_records(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return exhausted usage buckets."""
    return get_payment_link_usage_records(
        status=PaymentLinkUsage.Status.EXHAUSTED,
        **filters,
    )


def get_inactive_payment_link_usage_records(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return inactive usage buckets."""
    return get_payment_link_usage_records(
        status=PaymentLinkUsage.Status.INACTIVE,
        **filters,
    )


def get_payment_link_usage_records_for_scope(
    scope: str,
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets for a specific scope."""
    return get_payment_link_usage_records(
        scope=scope,
        payment_link_id=payment_link_id,
        **filters,
    )


def get_global_payment_link_usage_records(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return global usage buckets."""
    return get_payment_link_usage_records(
        scope=PaymentLinkUsage.Scope.GLOBAL,
        **filters,
    )


def get_customer_payment_link_usage_records(
    scope_reference: str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return customer-scoped usage buckets."""
    if not scope_reference:
        return get_payment_link_usage_queryset().none()

    return get_payment_link_usage_records(
        scope=PaymentLinkUsage.Scope.CUSTOMER,
        scope_reference=scope_reference,
        **filters,
    )


def get_beneficiary_payment_link_usage_records(
    scope_reference: str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return beneficiary-scoped usage buckets."""
    if not scope_reference:
        return get_payment_link_usage_queryset().none()

    return get_payment_link_usage_records(
        scope=PaymentLinkUsage.Scope.BENEFICIARY,
        scope_reference=scope_reference,
        **filters,
    )


def get_payment_link_usage_records_for_organization(
    organization_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets belonging to an organization."""
    return get_payment_link_usage_records(
        organization_id=organization_id,
        **filters,
    )


def get_payment_link_usage_records_for_context(
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets belonging to a context."""
    return get_payment_link_usage_records(
        context_id=context_id,
        **filters,
    )


def get_payment_link_usage_records_with_limits(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets with at least one configured limit."""
    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        Q(usage_limit__isnull=False)
        | Q(quantity_limit__isnull=False)
        | Q(amount_limit__isnull=False)
    )


def get_payment_link_usage_records_without_limits(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets without configured limits."""
    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        usage_limit__isnull=True,
        quantity_limit__isnull=True,
        amount_limit__isnull=True,
    )


def get_payment_link_usage_records_with_usage(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return buckets that have recorded at least one usage event."""
    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        Q(usage_count__gt=0)
        | Q(used_quantity__gt=0)
        | Q(used_amount__gt=Decimal("0.00"))
    )


def get_payment_link_usage_records_without_usage(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return buckets with no recorded usage."""
    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        usage_count=0,
        used_quantity=0,
        used_amount=Decimal("0.00"),
    )


def get_payment_link_usage_records_within_period(
    *,
    at: Any = None,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets whose configured period contains a timestamp."""
    timestamp = at if at is not None else timezone.now()

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        Q(period_start__isnull=True) | Q(period_start__lte=timestamp),
        Q(period_end__isnull=True) | Q(period_end__gt=timestamp),
    )


def get_payment_link_usage_records_outside_period(
    *,
    at: Any = None,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets outside their configured period."""
    timestamp = at if at is not None else timezone.now()

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        Q(period_start__gt=timestamp)
        | Q(period_end__lte=timestamp)
    )


def get_payment_link_usage_records_reaching_any_limit(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets that have reached at least one configured limit."""
    from django.db.models import F

    reached_query = (
        Q(usage_limit__isnull=False)
        & Q(usage_count__gte=F("usage_limit"))
    ) | (
        Q(quantity_limit__isnull=False)
        & Q(used_quantity__gte=F("quantity_limit"))
    ) | (
        Q(amount_limit__isnull=False)
        & Q(used_amount__gte=F("amount_limit"))
    )

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(reached_query)


def get_payment_link_usage_records_not_reaching_any_limit(
    *,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets that have not reached any configured limit."""
    from django.db.models import F

    not_reached_query = (
        Q(usage_limit__isnull=True)
        | Q(usage_count__lt=F("usage_limit"))
    ) & (
        Q(quantity_limit__isnull=True)
        | Q(used_quantity__lt=F("quantity_limit"))
    ) & (
        Q(amount_limit__isnull=True)
        | Q(used_amount__lt=F("amount_limit"))
    )

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(not_reached_query)


def get_payment_link_usage_records_for_currency(
    currency: str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets for a currency."""
    return get_payment_link_usage_records(
        currency=currency,
        **filters,
    )


def get_recent_payment_link_usage_records(
    *,
    days: int = 30,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets updated within the last specified number of days."""
    if days < 0:
        raise ValueError("days must be zero or greater.")

    cutoff = timezone.now() - timedelta(days=days)

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        updated_from=cutoff,
        **filters,
    )


def get_payment_link_usage_count(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    scope: str | None = None,
    status: str | None = None,
) -> int:
    """Return the number of usage buckets matching the supplied filters."""
    records = PaymentLinkUsage.objects.all()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if context_id is not None:
        records = records.filter(context_id=context_id)

    if scope is not None:
        records = records.filter(scope=scope)

    if status is not None:
        records = records.filter(status=status)

    return records.count()


def get_payment_link_usage_totals(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    scope: str | None = None,
    status: str | None = None,
) -> dict[str, int | Decimal]:
    """Aggregate usage counts, quantities and monetary totals."""
    records = PaymentLinkUsage.objects.all()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if context_id is not None:
        records = records.filter(context_id=context_id)

    if scope is not None:
        records = records.filter(scope=scope)

    if status is not None:
        records = records.filter(status=status)

    totals = records.aggregate(
        total_usage_count=Sum("usage_count"),
        total_used_quantity=Sum("used_quantity"),
        total_used_amount=Sum("used_amount"),
    )

    return {
        "total_usage_count": totals["total_usage_count"] or 0,
        "total_used_quantity": totals["total_used_quantity"] or 0,
        "total_used_amount": totals["total_used_amount"] or Decimal("0.00"),
    }


def get_payment_link_usage_status_counts(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> dict[str, int]:
    """Return usage bucket counts grouped by status."""
    records = PaymentLinkUsage.objects.all()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if context_id is not None:
        records = records.filter(context_id=context_id)

    return {
        item["status"]: item["count"]
        for item in records.values("status").annotate(count=Count("id"))
    }


def get_payment_link_usage_scope_counts(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> dict[str, int]:
    """Return usage bucket counts grouped by scope."""
    records = PaymentLinkUsage.objects.all()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    return {
        item["scope"]: item["count"]
        for item in records.values("scope").annotate(count=Count("id"))
    }


def get_payment_link_usage_exists(
    *,
    usage_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    scope: str | None = None,
    scope_reference: str | None = None,
    status: str | None = None,
) -> bool:
    """Check whether a matching usage bucket exists."""
    records = PaymentLinkUsage.objects.all()

    if usage_id is not None:
        records = records.filter(pk=usage_id)

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if scope is not None:
        records = records.filter(scope=scope)

    if scope_reference is not None:
        records = records.filter(scope_reference=scope_reference)

    if status is not None:
        records = records.filter(status=status)

    return records.exists()


def get_payment_link_usage_choices() -> dict[str, list[tuple[str, str]]]:
    """Return available scope and status choices."""
    return {
        "scopes": list(PaymentLinkUsage.Scope.choices),
        "statuses": list(PaymentLinkUsage.Status.choices),
    }


def get_payment_link_usage_records_by_status(
    status: str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets for a specific status."""
    if status not in PaymentLinkUsage.Status.values:
        return get_payment_link_usage_queryset().none()

    return get_payment_link_usage_records(
        status=status,
        **filters,
    )


def get_payment_link_usage_records_by_scope(
    scope: str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets for a specific scope."""
    if scope not in PaymentLinkUsage.Scope.values:
        return get_payment_link_usage_queryset().none()

    return get_payment_link_usage_records(
        scope=scope,
        **filters,
    )


def get_payment_link_usage_records_for_payment_link(
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return all usage buckets belonging to a payment link."""
    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    )


def get_payment_link_usage_records_for_organization_and_link(
    organization_id: UUID | str,
    payment_link_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets scoped to an organization and payment link."""
    return get_payment_link_usage_records(
        organization_id=organization_id,
        payment_link_id=payment_link_id,
        **filters,
    )


def get_payment_link_usage_records_by_scope_reference(
    scope_reference: str,
    *,
    scope: str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets matching a customer or beneficiary reference."""
    if not scope_reference:
        return get_payment_link_usage_queryset().none()

    return get_payment_link_usage_records(
        scope_reference=scope_reference,
        scope=scope,
        **filters,
    )


def get_payment_link_usage_records_with_exhaustion_timestamp(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets that have an exhaustion timestamp."""
    return get_payment_link_usage_records(
        status=PaymentLinkUsage.Status.EXHAUSTED,
        **filters,
    ).filter(exhausted_at__isnull=False)


def get_payment_link_usage_records_never_used(
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets without first or last usage timestamps."""
    return get_payment_link_usage_records(
        **filters,
    ).filter(
        usage_count=0,
        first_used_at__isnull=True,
        last_used_at__isnull=True,
    )


def get_payment_link_usage_records_within_usage_window(
    *,
    start: Any,
    end: Any,
    payment_link_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLinkUsage]:
    """Return usage buckets whose configured periods overlap a time window."""
    if end <= start:
        raise ValueError("end must be later than start.")

    return get_payment_link_usage_records(
        payment_link_id=payment_link_id,
        **filters,
    ).filter(
        Q(period_start__isnull=True) | Q(period_start__lt=end),
        Q(period_end__isnull=True) | Q(period_end__gt=start),
    )


def get_payment_link_usage_amount_by_currency(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    status: str | None = None,
) -> dict[str, Decimal]:
    """Return monetary usage totals grouped by currency."""
    records = PaymentLinkUsage.objects.all()

    if payment_link_id is not None:
        records = records.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        records = records.filter(organization_id=organization_id)

    if status is not None:
        records = records.filter(status=status)

    return {
        item["currency"]: item["total"] or Decimal("0.00")
        for item in records.values("currency").annotate(
            total=Sum("used_amount")
        )
    }