from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)
from core.finance.payment_links.selectors.core.payment_link_version_selector import (
    get_latest_payment_link_version,
    get_payment_link_version,
    get_payment_link_version_by_id,
    get_payment_link_version_by_checksum,
    get_payment_link_version_history,
    get_payment_link_version_queryset_for_export,
    get_latest_payment_link_version_number,
    list_payment_link_versions,
    list_payment_link_versions_by_creator,
    list_payment_link_versions_for_organization,
)


@transaction.atomic
def create_payment_link_version(
    *,
    payment_link_id: Any,
    snapshot: dict[str, Any],
    changed_fields: list[str] | None = None,
    change_summary: str = "",
    change_reason: str = "",
    created_by_id: Any | None = None,
) -> PaymentLinkVersion:
    """
    Create the next immutable version of a payment link.

    The payment link row is locked before determining the next version
    number. This serializes concurrent version creation for the same
    payment link and prevents duplicate sequential version numbers.

    The database uniqueness constraint remains the final safeguard
    against concurrent writes from processes that do not follow this
    locking convention.
    """
    if not isinstance(snapshot, dict):
        raise ValidationError(
            {"snapshot": "The version snapshot must be a JSON object."}
        )

    if changed_fields is not None and not isinstance(changed_fields, list):
        raise ValidationError(
            {"changed_fields": "Changed fields must be provided as a list."}
        )

    payment_link = (
        PaymentLink.objects.select_for_update()
        .get(pk=payment_link_id)
    )

    version_number = (
        get_latest_payment_link_version_number(payment_link.pk) + 1
    )

    version = PaymentLinkVersion(
        payment_link=payment_link,
        version_number=version_number,
        snapshot=snapshot,
        changed_fields=(
            changed_fields if changed_fields is not None else []
        ),
        change_summary=change_summary,
        change_reason=change_reason,
        created_by_id=created_by_id,
    )

    version.full_clean()
    version.save()

    return version


def get_or_create_payment_link_version(
    *,
    payment_link_id: Any,
    snapshot: dict[str, Any],
    changed_fields: list[str] | None = None,
    change_summary: str = "",
    change_reason: str = "",
    created_by_id: Any | None = None,
) -> PaymentLinkVersion:
    """
    Return an existing version with the same snapshot checksum or create
    the next version when no matching snapshot exists for the payment link.

    The lookup and creation happen within one transaction while holding
    a lock on the payment link row.
    """
    if not isinstance(snapshot, dict):
        raise ValidationError(
            {"snapshot": "The version snapshot must be a JSON object."}
        )

    candidate = PaymentLinkVersion(snapshot=snapshot)
    checksum = candidate.calculate_checksum()

    with transaction.atomic():
        payment_link = (
            PaymentLink.objects.select_for_update()
            .get(pk=payment_link_id)
        )

        existing_version = get_payment_link_version_by_checksum(
            checksum,
            payment_link_id=payment_link.pk,
        )

        if existing_version is not None:
            return existing_version

        version_number = (
            get_latest_payment_link_version_number(payment_link.pk) + 1
        )

        version = PaymentLinkVersion(
            payment_link=payment_link,
            version_number=version_number,
            snapshot=snapshot,
            changed_fields=(
                changed_fields if changed_fields is not None else []
            ),
            change_summary=change_summary,
            change_reason=change_reason,
            created_by_id=created_by_id,
        )

        version.full_clean()
        version.save()

        return version


def get_payment_link_version_service(
    *,
    payment_link_id: Any,
    version_number: int,
) -> PaymentLinkVersion | None:
    """Retrieve a specific version belonging to a payment link."""
    return get_payment_link_version(
        payment_link_id=payment_link_id,
        version_number=version_number,
    )


def get_payment_link_version_by_id_service(
    version_id: int,
) -> PaymentLinkVersion | None:
    """Retrieve a payment link version by its primary key."""
    return get_payment_link_version_by_id(version_id)


def get_latest_payment_link_version_service(
    payment_link_id: Any,
) -> PaymentLinkVersion | None:
    """Retrieve the latest version belonging to a payment link."""
    return get_latest_payment_link_version(payment_link_id)


def get_payment_link_version_by_checksum_service(
    checksum: str,
    *,
    payment_link_id: Any | None = None,
) -> PaymentLinkVersion | None:
    """Retrieve a version using its snapshot checksum."""
    return get_payment_link_version_by_checksum(
        checksum,
        payment_link_id=payment_link_id,
    )


def list_payment_link_version_history_service(
    payment_link_id: Any,
):
    """Return the complete version history in chronological order."""
    return get_payment_link_version_history(payment_link_id)


def list_payment_link_versions_service(
    *,
    payment_link_id: Any,
    created_by_id: Any | None = None,
    checksum: str | None = None,
    version_number_min: int | None = None,
    version_number_max: int | None = None,
    created_after=None,
    created_before=None,
    changed_field: str | None = None,
    search: str | None = None,
):
    """List versions for a payment link using supported selector filters."""
    return list_payment_link_versions(
        payment_link_id=payment_link_id,
        created_by_id=created_by_id,
        checksum=checksum,
        version_number_min=version_number_min,
        version_number_max=version_number_max,
        created_after=created_after,
        created_before=created_before,
        changed_field=changed_field,
        search=search,
    )


def list_payment_link_versions_by_creator_service(
    created_by_id: Any,
    *,
    payment_link_id: Any | None = None,
):
    """List payment link versions created by a specific actor."""
    return list_payment_link_versions_by_creator(
        created_by_id,
        payment_link_id=payment_link_id,
    )


def list_payment_link_versions_for_organization_service(
    organization_id: Any,
    *,
    context_id: Any | None = None,
    payment_link_id: Any | None = None,
    created_by_id: Any | None = None,
):
    """List versions belonging to payment links in an organization."""
    return list_payment_link_versions_for_organization(
        organization_id,
        context_id=context_id,
        payment_link_id=payment_link_id,
        created_by_id=created_by_id,
    )


def get_payment_link_version_export_queryset(
    *,
    payment_link_id: Any | None = None,
    organization_id: Any | None = None,
):
    """Return the optimized queryset used for version-history exports."""
    return get_payment_link_version_queryset_for_export(
        payment_link_id=payment_link_id,
        organization_id=organization_id,
    )


def build_payment_link_version_snapshot(
    payment_link: PaymentLink,
) -> dict[str, Any]:
    """
    Build a configuration snapshot from a payment link instance.

    Only configuration fields are included. Identity, ownership,
    lifecycle timestamps, and internal notes are excluded from the
    snapshot so that it represents the payment link's public and
    operational configuration rather than its database record.
    """
    field_names = (
        "name",
        "title",
        "description",
        "slug",
        "public_token",
        "link_type",
        "purpose",
        "amount_type",
        "amount",
        "minimum_amount",
        "maximum_amount",
        "currency",
        "status",
        "is_active",
        "is_public",
        "requires_authentication",
        "allow_partial_payment",
        "allow_overpayment",
        "payment_limit",
        "per_customer_limit",
        "starts_at",
        "expires_at",
        "metadata",
    )

    snapshot: dict[str, Any] = {}

    for field_name in field_names:
        try:
            value = getattr(payment_link, field_name)
        except AttributeError:
            continue

        if hasattr(value, "isoformat"):
            value = value.isoformat()
        elif value is not None and hasattr(value, "as_tuple"):
            value = str(value)
        elif hasattr(value, "value"):
            value = value.value

        snapshot[field_name] = value

    return snapshot


def create_payment_link_version_from_instance(
    *,
    payment_link: PaymentLink,
    changed_fields: list[str] | None = None,
    change_summary: str = "",
    change_reason: str = "",
    created_by_id: Any | None = None,
) -> PaymentLinkVersion:
    """
    Capture the current payment link configuration as a new version.

    The instance must already be persisted. The actual version creation
    is delegated to the transactional creation service.
    """
    if not payment_link.pk:
        raise ValidationError(
            {"payment_link": "A persisted payment link is required."}
        )

    snapshot = build_payment_link_version_snapshot(payment_link)

    return create_payment_link_version(
        payment_link_id=payment_link.pk,
        snapshot=snapshot,
        changed_fields=changed_fields,
        change_summary=change_summary,
        change_reason=change_reason,
        created_by_id=created_by_id,
    )


def validate_payment_link_version_snapshot(
    snapshot: dict[str, Any],
) -> str:
    """
    Validate a snapshot and return its normalized SHA-256 checksum.

    This performs validation without persisting a version.
    """
    version = PaymentLinkVersion(
        version_number=1,
        snapshot=snapshot,
        changed_fields=[],
    )
    version.full_clean(
        exclude=["payment_link"],
        validate_unique=False,
        validate_constraints=False,
    )

    return version.calculate_checksum()


def compare_payment_link_version_snapshots(
    *,
    previous_snapshot: dict[str, Any],
    current_snapshot: dict[str, Any],
) -> list[str]:
    """
    Return the sorted field names whose values differ between snapshots.

    Keys present in only one snapshot are treated as changed fields.
    """
    if not isinstance(previous_snapshot, dict):
        raise ValidationError(
            {"previous_snapshot": "The snapshot must be a JSON object."}
        )

    if not isinstance(current_snapshot, dict):
        raise ValidationError(
            {"current_snapshot": "The snapshot must be a JSON object."}
        )

    all_fields = set(previous_snapshot) | set(current_snapshot)

    return sorted(
        field_name
        for field_name in all_fields
        if previous_snapshot.get(field_name)
        != current_snapshot.get(field_name)
        or (
            field_name in previous_snapshot
            and field_name not in current_snapshot
        )
        or (
            field_name not in previous_snapshot
            and field_name in current_snapshot
        )
    )


def create_payment_link_version_if_changed(
    *,
    payment_link_id: Any,
    snapshot: dict[str, Any],
    change_summary: str = "",
    change_reason: str = "",
    created_by_id: Any | None = None,
) -> PaymentLinkVersion | None:
    """
    Create a new version only when the configuration differs from the
    latest recorded snapshot.

    Returns None when the supplied snapshot is identical to the latest
    version. The payment link row is locked for the comparison and
    creation so concurrent callers using this service cannot create
    duplicate sequential versions for the same payment link.
    """
    if not isinstance(snapshot, dict):
        raise ValidationError(
            {"snapshot": "The version snapshot must be a JSON object."}
        )

    with transaction.atomic():
        payment_link = (
            PaymentLink.objects.select_for_update()
            .get(pk=payment_link_id)
        )

        latest_version = get_latest_payment_link_version(
            payment_link.pk,
        )

        if latest_version is None:
            changed_fields = sorted(snapshot)
        else:
            changed_fields = compare_payment_link_version_snapshots(
                previous_snapshot=latest_version.snapshot,
                current_snapshot=snapshot,
            )

            if not changed_fields:
                return None

        version_number = (
            get_latest_payment_link_version_number(payment_link.pk) + 1
        )

        version = PaymentLinkVersion(
            payment_link=payment_link,
            version_number=version_number,
            snapshot=snapshot,
            changed_fields=changed_fields,
            change_summary=change_summary,
            change_reason=change_reason,
            created_by_id=created_by_id,
        )

        version.full_clean()
        version.save()

        return version