from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable
from uuid import UUID

from django.db import models
from django.db.models import Count, Q, QuerySet

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)


REFERENCE_ORDERING_FIELDS = {
    "name",
    "reference_type",
    "reference_code",
    "status",
    "is_primary",
    "display_order",
    "created_at",
    "updated_at",
}

REFERENCE_SEARCH_FIELDS = (
    "name",
    "reference_code",
    "resource_type",
    "resource_id",
    "external_reference",
    "description",
)

RESOURCE_REFERENCE_TYPES = {
    PaymentLinkReference.ReferenceType.PRODUCT,
    PaymentLinkReference.ReferenceType.COURSE,
    PaymentLinkReference.ReferenceType.EXAMINATION,
    PaymentLinkReference.ReferenceType.ENROLLMENT,
    PaymentLinkReference.ReferenceType.INVOICE,
    PaymentLinkReference.ReferenceType.DOCUMENT,
}


def get_payment_link_reference_queryset(
    queryset: QuerySet[PaymentLinkReference] | None = None,
    *,
    for_update: bool = False,
) -> QuerySet[PaymentLinkReference]:
    """
    Return the base queryset for payment link references.

    The associated payment link is selected eagerly to avoid additional
    database queries when accessing the relationship.
    """
    if queryset is None:
        queryset = PaymentLinkReference.objects.all()

    queryset = queryset.select_related("payment_link")

    if for_update:
        queryset = queryset.select_for_update()

    return queryset


def _normalize_values(
    values: Iterable[Any] | Any | None,
) -> list[Any]:
    if values is None:
        return []

    if isinstance(values, (str, bytes, UUID)):
        return [values]

    try:
        return list(values)
    except TypeError:
        return [values]


def _valid_target_query() -> Q:
    """
    Build a query matching PaymentLinkReference.has_valid_target.

    External references require an external identifier. Resource-based
    reference types require both resource_type and resource_id. Other
    reference types accept a reference code, external identifier, or
    complete internal resource identifier.
    """
    return (
        Q(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference__gt="",
        )
        | (
            Q(reference_type__in=RESOURCE_REFERENCE_TYPES)
            & Q(resource_type__gt="")
            & Q(resource_id__gt="")
        )
        | (
            ~Q(reference_type=PaymentLinkReference.ReferenceType.EXTERNAL)
            & ~Q(reference_type__in=RESOURCE_REFERENCE_TYPES)
            & (
                Q(reference_code__gt="")
                | Q(external_reference__gt="")
                | (
                    Q(resource_type__gt="")
                    & Q(resource_id__gt="")
                )
            )
        )
    )


def _apply_reference_ordering(
    queryset: QuerySet[PaymentLinkReference],
    ordering: str | Iterable[str] | None,
) -> QuerySet[PaymentLinkReference]:
    if ordering is None:
        return queryset

    ordering_fields = _normalize_values(ordering)
    valid_fields = []

    for field in ordering_fields:
        if not isinstance(field, str):
            continue

        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name in REFERENCE_ORDERING_FIELDS:
            valid_fields.append(field)

    if valid_fields:
        return queryset.order_by(*valid_fields)

    return queryset


def get_payment_link_references(
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
    payment_link_id: UUID | str | None = None,
    payment_link_ids: Iterable[UUID | str] | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    ids: Iterable[UUID | str] | None = None,
    reference_type: str | None = None,
    reference_types: Iterable[str] | None = None,
    reference_code: str | None = None,
    reference_code__iexact: str | None = None,
    status: str | None = None,
    statuses: Iterable[str] | None = None,
    is_primary: bool | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    external_reference: str | None = None,
    has_resource: bool | None = None,
    has_external_reference: bool | None = None,
    has_valid_target: bool | None = None,
    search: str | None = None,
    metadata: dict[str, Any] | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    updated_from: datetime | None = None,
    updated_to: datetime | None = None,
    ordering: str | Iterable[str] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """
    Return payment link references matching the supplied filters.

    All filters are optional. The returned queryset remains lazy and
    eagerly loads the associated payment link.
    """
    queryset = get_payment_link_reference_queryset(queryset)

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    normalized_payment_link_ids = _normalize_values(payment_link_ids)
    if normalized_payment_link_ids:
        queryset = queryset.filter(
            payment_link_id__in=normalized_payment_link_ids
        )

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(
            payment_link__context_id=context_id
        )

    normalized_ids = _normalize_values(ids)
    if normalized_ids:
        queryset = queryset.filter(id__in=normalized_ids)

    if reference_type is not None:
        queryset = queryset.filter(reference_type=reference_type)

    normalized_reference_types = _normalize_values(reference_types)
    if normalized_reference_types:
        queryset = queryset.filter(
            reference_type__in=normalized_reference_types
        )

    if reference_code is not None:
        queryset = queryset.filter(reference_code=reference_code)

    if reference_code__iexact is not None:
        queryset = queryset.filter(
            reference_code__iexact=reference_code__iexact
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    normalized_statuses = _normalize_values(statuses)
    if normalized_statuses:
        queryset = queryset.filter(status__in=normalized_statuses)

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    if resource_type is not None:
        queryset = queryset.filter(resource_type=resource_type)

    if resource_id is not None:
        queryset = queryset.filter(resource_id=resource_id)

    if external_reference is not None:
        queryset = queryset.filter(
            external_reference=external_reference
        )

    if has_resource is True:
        queryset = queryset.filter(
            resource_type__gt="",
            resource_id__gt="",
        )
    elif has_resource is False:
        queryset = queryset.filter(
            Q(resource_type="")
            | Q(resource_id="")
        )

    if has_external_reference is True:
        queryset = queryset.filter(external_reference__gt="")
    elif has_external_reference is False:
        queryset = queryset.filter(external_reference="")

    if has_valid_target is True:
        queryset = queryset.filter(_valid_target_query())
    elif has_valid_target is False:
        queryset = queryset.exclude(_valid_target_query())

    if search:
        search_query = Q()

        for field in REFERENCE_SEARCH_FIELDS:
            search_query |= Q(**{f"{field}__icontains": search})

        queryset = queryset.filter(search_query)

    if metadata is not None:
        queryset = queryset.filter(metadata__contains=metadata)

    if created_from is not None:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_to is not None:
        queryset = queryset.filter(created_at__lte=created_to)

    if updated_from is not None:
        queryset = queryset.filter(updated_at__gte=updated_from)

    if updated_to is not None:
        queryset = queryset.filter(updated_at__lte=updated_to)

    return _apply_reference_ordering(queryset, ordering)


def get_payment_link_reference_by_id(
    reference_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> PaymentLinkReference | None:
    """Return a payment link reference by its primary key."""
    return get_payment_link_reference_queryset(queryset).filter(
        id=reference_id
    ).first()


def get_payment_link_references_for_payment_link(
    payment_link_id: UUID | str,
    *,
    status: str | None = None,
    reference_type: str | None = None,
    is_primary: bool | None = None,
    ordering: str | Iterable[str] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references belonging to a specific payment link."""
    return get_payment_link_references(
        payment_link_id=payment_link_id,
        status=status,
        reference_type=reference_type,
        is_primary=is_primary,
        ordering=ordering,
    )


def get_payment_link_references_for_payment_links(
    payment_link_ids: Iterable[UUID | str],
    *,
    status: str | None = None,
    reference_type: str | None = None,
    ordering: str | Iterable[str] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references belonging to multiple payment links."""
    return get_payment_link_references(
        payment_link_ids=payment_link_ids,
        status=status,
        reference_type=reference_type,
        ordering=ordering,
    )


def get_active_payment_link_references(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return active payment link references."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=PaymentLinkReference.Status.ACTIVE,
    )


def get_inactive_payment_link_references(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return inactive payment link references."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=PaymentLinkReference.Status.INACTIVE,
    )


def get_archived_payment_link_references(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return archived payment link references."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=PaymentLinkReference.Status.ARCHIVED,
    )


def get_primary_payment_link_reference(
    payment_link_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> PaymentLinkReference | None:
    """Return the primary reference for a payment link, if one exists."""
    return get_payment_link_reference_queryset(queryset).filter(
        payment_link_id=payment_link_id,
        is_primary=True,
    ).first()


def get_payment_link_references_by_type(
    reference_type: str,
    *,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references matching a reference type."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        reference_type=reference_type,
        status=status,
    )


def get_payment_link_references_by_status(
    status: str,
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references matching a status."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
    )


def get_internal_payment_link_references(
    *,
    payment_link_id: UUID | str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references with both resource type and resource identifier."""
    queryset = get_payment_link_reference_queryset(queryset).filter(
        resource_type__gt="",
        resource_id__gt="",
    )

    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        resource_type=resource_type,
        resource_id=resource_id,
    )


def get_external_payment_link_references(
    *,
    payment_link_id: UUID | str | None = None,
    external_reference: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references containing an external reference identifier."""
    queryset = get_payment_link_reference_queryset(queryset).filter(
        external_reference__gt=""
    )

    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        external_reference=external_reference,
    )


def get_payment_link_references_with_valid_targets(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references whose target satisfies the model's validity rules."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        has_valid_target=True,
    )


def get_payment_link_references_without_valid_targets(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references without a valid target."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        has_valid_target=False,
    )


def get_payment_link_references_by_resource(
    resource_type: str,
    resource_id: str,
    *,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references pointing to a specific internal resource."""
    return get_payment_link_references(
        queryset=queryset,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
    )


def get_payment_link_references_by_external_reference(
    external_reference: str,
    *,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references matching an external identifier."""
    return get_payment_link_references(
        queryset=queryset,
        external_reference=external_reference,
        status=status,
    )


def get_payment_link_references_with_metadata(
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references with non-empty metadata."""
    queryset = get_payment_link_reference_queryset(queryset).exclude(
        metadata={}
    )

    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
    )


def get_primary_payment_link_references(
    *,
    payment_link_ids: Iterable[UUID | str] | None = None,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return primary references, optionally limited to payment links."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_ids=payment_link_ids,
        status=status,
        is_primary=True,
    )


def get_latest_payment_link_reference(
    payment_link_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> PaymentLinkReference | None:
    """Return the most recently created reference for a payment link."""
    return (
        get_payment_link_reference_queryset(queryset)
        .filter(payment_link_id=payment_link_id)
        .order_by("-created_at")
        .first()
    )


def get_first_payment_link_reference(
    payment_link_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> PaymentLinkReference | None:
    """Return the first reference according to the model's default ordering."""
    return (
        get_payment_link_reference_queryset(queryset)
        .filter(payment_link_id=payment_link_id)
        .first()
    )


def get_recent_payment_link_references(
    *,
    limit: int = 10,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return the most recently created references, limited to a given count."""
    if limit <= 0:
        return get_payment_link_reference_queryset(queryset).none()

    queryset = get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
        ordering="-created_at",
    )

    return queryset[:limit]


def get_payment_link_reference_count(
    *,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    reference_type: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> int:
    """Return the number of references matching the supplied filters."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
        reference_type=reference_type,
    ).count()


def get_payment_link_reference_counts_by_type(
    *,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet:
    """Return reference counts grouped by reference type."""
    queryset = get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
    )

    return queryset.values("reference_type").annotate(
        reference_count=Count("id")
    ).order_by("reference_type")


def get_payment_link_reference_counts_by_status(
    *,
    payment_link_id: UUID | str | None = None,
    reference_type: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet:
    """Return reference counts grouped by status."""
    queryset = get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        reference_type=reference_type,
    )

    return queryset.values("status").annotate(
        reference_count=Count("id")
    ).order_by("status")


def payment_link_has_references(
    payment_link_id: UUID | str,
    *,
    status: str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> bool:
    """Check whether a payment link has any matching references."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
    ).exists()


def payment_link_has_primary_reference(
    payment_link_id: UUID | str,
    *,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> bool:
    """Check whether a payment link has a primary reference."""
    return get_primary_payment_link_reference(
        payment_link_id,
        queryset=queryset,
    ) is not None


def get_payment_link_references_created_between(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references created within an inclusive datetime range."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        created_from=start,
        created_to=end,
    )


def get_payment_link_references_updated_between(
    start: datetime,
    end: datetime,
    *,
    payment_link_id: UUID | str | None = None,
    queryset: QuerySet[PaymentLinkReference] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """Return references updated within an inclusive datetime range."""
    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        updated_from=start,
        updated_to=end,
    )


def get_payment_link_references_for_update(
    payment_link_id: UUID | str,
    *,
    status: str | None = None,
    ordering: str | Iterable[str] | None = None,
) -> QuerySet[PaymentLinkReference]:
    """
    Return references for a payment link with row-level locking enabled.

    Evaluate this queryset inside a transaction.atomic() block.
    """
    queryset = get_payment_link_reference_queryset(for_update=True)

    return get_payment_link_references(
        queryset=queryset,
        payment_link_id=payment_link_id,
        status=status,
        ordering=ordering,
    )


def get_payment_link_reference_for_update(
    reference_id: UUID | str,
) -> PaymentLinkReference | None:
    """
    Return a single reference with row-level locking enabled.

    Evaluate this selector inside a transaction.atomic() block.
    """
    return (
        get_payment_link_reference_queryset(for_update=True)
        .filter(id=reference_id)
        .first()
    )