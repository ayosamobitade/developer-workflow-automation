from __future__ import annotations

from datetime import datetime
from typing import Any

from django.db.models import QuerySet

from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)


def get_payment_link_version_queryset() -> QuerySet[PaymentLinkVersion]:
    """
    Return the base queryset for payment link versions.

    The related payment link is selected eagerly because version
    representations commonly access its name and other identifying fields.
    """
    return PaymentLinkVersion.objects.select_related("payment_link")


def get_payment_link_version_by_id(
    version_id: int,
) -> PaymentLinkVersion | None:
    """Retrieve a payment link version by its primary key."""
    return get_payment_link_version_queryset().filter(
        pk=version_id,
    ).first()


def get_payment_link_version_by_id_or_raise(
    version_id: int,
) -> PaymentLinkVersion:
    """Retrieve a payment link version or raise DoesNotExist."""
    return get_payment_link_version_queryset().get(
        pk=version_id,
    )


def get_payment_link_version(
    *,
    payment_link_id: Any,
    version_number: int,
) -> PaymentLinkVersion | None:
    """Retrieve a specific version belonging to a payment link."""
    return get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
        version_number=version_number,
    ).first()


def get_payment_link_version_or_raise(
    *,
    payment_link_id: Any,
    version_number: int,
) -> PaymentLinkVersion:
    """Retrieve a specific payment link version or raise DoesNotExist."""
    return get_payment_link_version_queryset().get(
        payment_link_id=payment_link_id,
        version_number=version_number,
    )


def list_payment_link_versions(
    *,
    payment_link_id: Any,
    created_by_id: Any | None = None,
    checksum: str | None = None,
    version_number_min: int | None = None,
    version_number_max: int | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    changed_field: str | None = None,
    search: str | None = None,
) -> QuerySet[PaymentLinkVersion]:
    """
    Return versions for a payment link with optional filters.

    Results use the model's default descending version-number ordering.
    """
    queryset = get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    )

    if created_by_id is not None:
        queryset = queryset.filter(
            created_by_id=created_by_id,
        )

    if checksum:
        queryset = queryset.filter(
            checksum=checksum,
        )

    if version_number_min is not None:
        queryset = queryset.filter(
            version_number__gte=version_number_min,
        )

    if version_number_max is not None:
        queryset = queryset.filter(
            version_number__lte=version_number_max,
        )

    if created_after is not None:
        queryset = queryset.filter(
            created_at__gte=created_after,
        )

    if created_before is not None:
        queryset = queryset.filter(
            created_at__lte=created_before,
        )

    if changed_field:
        queryset = queryset.filter(
            changed_fields__contains=[changed_field],
        )

    if search:
        queryset = queryset.filter(
            change_summary__icontains=search,
        ) | queryset.filter(
            change_reason__icontains=search,
        )

    return queryset.distinct()


def get_latest_payment_link_version(
    payment_link_id: Any,
) -> PaymentLinkVersion | None:
    """Return the most recent version number for a payment link."""
    return get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    ).order_by("-version_number").first()


def get_latest_payment_link_version_or_raise(
    payment_link_id: Any,
) -> PaymentLinkVersion:
    """Return the latest version or raise DoesNotExist."""
    return get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    ).order_by("-version_number").first() or (
        PaymentLinkVersion.DoesNotExist(
            "No versions exist for this payment link."
        )
    )


def get_first_payment_link_version(
    payment_link_id: Any,
) -> PaymentLinkVersion | None:
    """Return the earliest numbered version for a payment link."""
    return get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    ).order_by("version_number").first()


def get_payment_link_version_by_checksum(
    checksum: str,
    *,
    payment_link_id: Any | None = None,
) -> PaymentLinkVersion | None:
    """Retrieve a version by its snapshot checksum."""
    queryset = get_payment_link_version_queryset().filter(
        checksum=checksum,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(
            payment_link_id=payment_link_id,
        )

    return queryset.first()


def list_payment_link_versions_by_creator(
    created_by_id: Any,
    *,
    payment_link_id: Any | None = None,
) -> QuerySet[PaymentLinkVersion]:
    """Return versions created by a specific user or system actor."""
    queryset = get_payment_link_version_queryset().filter(
        created_by_id=created_by_id,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(
            payment_link_id=payment_link_id,
        )

    return queryset.order_by("-created_at")


def get_payment_link_version_count(
    payment_link_id: Any,
) -> int:
    """Return the number of versions belonging to a payment link."""
    return PaymentLinkVersion.objects.filter(
        payment_link_id=payment_link_id,
    ).count()


def get_latest_payment_link_version_number(
    payment_link_id: Any,
) -> int:
    """
    Return the latest version number, or zero if no version exists.

    This is useful when calculating the next version number. Callers
    creating versions concurrently should still enforce uniqueness
    transactionally at the database level.
    """
    latest_version_number = (
        PaymentLinkVersion.objects.filter(
            payment_link_id=payment_link_id,
        )
        .order_by("-version_number")
        .values_list("version_number", flat=True)
        .first()
    )

    return latest_version_number or 0


def payment_link_version_exists(
    *,
    payment_link_id: Any,
    version_number: int | None = None,
    checksum: str | None = None,
) -> bool:
    """Check whether a matching version exists for a payment link."""
    queryset = PaymentLinkVersion.objects.filter(
        payment_link_id=payment_link_id,
    )

    if version_number is not None:
        queryset = queryset.filter(
            version_number=version_number,
        )

    if checksum is not None:
        queryset = queryset.filter(
            checksum=checksum,
        )

    return queryset.exists()


def list_payment_link_versions_for_organization(
    organization_id: Any,
    *,
    context_id: Any | None = None,
    payment_link_id: Any | None = None,
    created_by_id: Any | None = None,
) -> QuerySet[PaymentLinkVersion]:
    """
    Return payment link versions belonging to an organization.

    Organization and context ownership are resolved through the related
    PaymentLink record. The related object is selected to avoid additional
    queries when consumers access payment link details.
    """
    queryset = get_payment_link_version_queryset().filter(
        payment_link__organization_id=organization_id,
    )

    if context_id is not None:
        queryset = queryset.filter(
            payment_link__context_id=context_id,
        )

    if payment_link_id is not None:
        queryset = queryset.filter(
            payment_link_id=payment_link_id,
        )

    if created_by_id is not None:
        queryset = queryset.filter(
            created_by_id=created_by_id,
        )

    return queryset


def list_payment_link_versions_for_payment_links(
    payment_link_ids: list[Any],
) -> QuerySet[PaymentLinkVersion]:
    """Return versions belonging to a collection of payment links."""
    if not payment_link_ids:
        return get_payment_link_version_queryset().none()

    return get_payment_link_version_queryset().filter(
        payment_link_id__in=payment_link_ids,
    )


def get_payment_link_version_history(
    payment_link_id: Any,
) -> QuerySet[PaymentLinkVersion]:
    """
    Return the complete version history for a payment link.

    Versions are ordered from oldest to newest for chronological
    history presentation.
    """
    return get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    ).order_by("version_number")


def get_payment_link_version_snapshot(
    *,
    payment_link_id: Any,
    version_number: int,
) -> dict[str, Any] | None:
    """Return the snapshot for a specific payment link version."""
    snapshot = (
        PaymentLinkVersion.objects.filter(
            payment_link_id=payment_link_id,
            version_number=version_number,
        )
        .values_list("snapshot", flat=True)
        .first()
    )

    return snapshot


def get_payment_link_version_changed_fields(
    *,
    payment_link_id: Any,
    version_number: int,
) -> list[str] | None:
    """Return the changed field names for a specific version."""
    changed_fields = (
        PaymentLinkVersion.objects.filter(
            payment_link_id=payment_link_id,
            version_number=version_number,
        )
        .values_list("changed_fields", flat=True)
        .first()
    )

    return changed_fields


def list_payment_link_versions_with_field_changes(
    payment_link_id: Any,
    field_names: list[str],
) -> QuerySet[PaymentLinkVersion]:
    """
    Return versions that include at least one of the specified changes.

    JSON containment lookups are supported by PostgreSQL. An empty list
    returns an empty queryset rather than an unrestricted result.
    """
    if not field_names:
        return get_payment_link_version_queryset().none()

    queryset = get_payment_link_version_queryset().filter(
        payment_link_id=payment_link_id,
    )

    for field_name in field_names:
        queryset = queryset.filter(
            changed_fields__contains=[field_name],
        )

    return queryset


def list_payment_link_versions_created_between(
    *,
    created_after: datetime,
    created_before: datetime,
    payment_link_id: Any | None = None,
    created_by_id: Any | None = None,
) -> QuerySet[PaymentLinkVersion]:
    """Return versions created within an inclusive datetime interval."""
    queryset = get_payment_link_version_queryset().filter(
        created_at__gte=created_after,
        created_at__lte=created_before,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(
            payment_link_id=payment_link_id,
        )

    if created_by_id is not None:
        queryset = queryset.filter(
            created_by_id=created_by_id,
        )

    return queryset.order_by("-created_at")


def get_payment_link_version_queryset_for_export(
    *,
    payment_link_id: Any | None = None,
    organization_id: Any | None = None,
) -> QuerySet[PaymentLinkVersion]:
    """
    Return an optimized queryset for exporting version history.

    Only fields required for version history and snapshot export are
    loaded from the database.
    """
    queryset = PaymentLinkVersion.objects.select_related(
        "payment_link",
    ).only(
        "id",
        "payment_link_id",
        "payment_link__id",
        "payment_link__name",
        "payment_link__public_id",
        "version_number",
        "snapshot",
        "changed_fields",
        "change_summary",
        "change_reason",
        "created_by_id",
        "checksum",
        "created_at",
    )

    if payment_link_id is not None:
        queryset = queryset.filter(
            payment_link_id=payment_link_id,
        )

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id,
        )

    return queryset.order_by(
        "payment_link_id",
        "version_number",
    )