from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.selectors.core.payment_link_selector import (
    get_payment_link_by_id,
    get_payment_link_by_public_id,
    get_payment_link_by_public_token,
    get_payment_link_for_update,
    get_payment_links,
    get_payment_links_accepting_payments,
)


PAYMENT_LINK_UPDATABLE_FIELDS = frozenset(
    {
        "name",
        "title",
        "description",
        "slug",
        "link_type",
        "purpose",
        "amount_type",
        "amount",
        "minimum_amount",
        "maximum_amount",
        "currency",
        "is_public",
        "requires_authentication",
        "allow_partial_payment",
        "allow_overpayment",
        "max_uses",
        "max_uses_per_customer",
        "starts_at",
        "expires_at",
        "metadata",
        "internal_notes",
    }
)

PAYMENT_LINK_TERMINAL_STATUSES = frozenset(
    {
        PaymentLink.Status.COMPLETED,
        PaymentLink.Status.CANCELLED,
        PaymentLink.Status.ARCHIVED,
    }
)


def _validate_organization_id(organization_id: UUID | str) -> None:
    if not organization_id:
        raise ValidationError(
            {"organization_id": "An organization is required."}
        )


def _validate_payment_link_values(
    payment_link: PaymentLink,
    *,
    exclude: set[str] | None = None,
) -> None:
    payment_link.full_clean(exclude=exclude)


def create_payment_link(
    *,
    organization_id: UUID | str,
    name: str,
    title: str,
    created_by_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    description: str = "",
    slug: str = "",
    link_type: str = PaymentLink.LinkType.ONE_TIME,
    purpose: str = PaymentLink.Purpose.GENERAL,
    amount_type: str = PaymentLink.AmountType.FIXED,
    amount: Decimal | None = None,
    minimum_amount: Decimal | None = None,
    maximum_amount: Decimal | None = None,
    currency: str = "NGN",
    is_public: bool = True,
    requires_authentication: bool = False,
    allow_partial_payment: bool = False,
    allow_overpayment: bool = False,
    max_uses: int | None = None,
    max_uses_per_customer: int | None = None,
    starts_at: datetime | None = None,
    expires_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
    internal_notes: str = "",
) -> PaymentLink:
    """
    Create and validate a payment link in the draft state.

    Creating a link does not activate it or create a financial transaction.
    """
    _validate_organization_id(organization_id)

    payment_link = PaymentLink(
        organization_id=organization_id,
        context_id=context_id,
        created_by_id=created_by_id,
        name=name,
        title=title,
        description=description,
        slug=slug,
        link_type=link_type,
        purpose=purpose,
        amount_type=amount_type,
        amount=amount,
        minimum_amount=minimum_amount,
        maximum_amount=maximum_amount,
        currency=currency.upper(),
        status=PaymentLink.Status.DRAFT,
        is_active=False,
        is_public=is_public,
        requires_authentication=requires_authentication,
        allow_partial_payment=allow_partial_payment,
        allow_overpayment=allow_overpayment,
        max_uses=max_uses,
        max_uses_per_customer=max_uses_per_customer,
        starts_at=starts_at,
        expires_at=expires_at,
        metadata=metadata or {},
        internal_notes=internal_notes,
    )

    _validate_payment_link_values(payment_link)

    try:
        payment_link.save()
    except IntegrityError as exc:
        raise ValidationError(
            "The payment link could not be created because one or more "
            "values conflict with an existing record."
        ) from exc

    return payment_link


def update_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    updates: dict[str, Any],
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """
    Update an organization-owned payment link.

    Only explicitly supported configuration fields can be changed through
    this operation. Lifecycle state and usage counters have dedicated
    service operations.
    """
    _validate_organization_id(organization_id)

    if not updates:
        raise ValidationError("At least one update value must be provided.")

    unsupported_fields = set(updates) - PAYMENT_LINK_UPDATABLE_FIELDS
    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be changed through the update service."
                for field in sorted(unsupported_fields)
            }
        )

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if payment_link.status in PAYMENT_LINK_TERMINAL_STATUSES:
            raise ValidationError(
                "A completed, cancelled, or archived payment link "
                "cannot be updated."
            )

        for field, value in updates.items():
            if field == "currency" and isinstance(value, str):
                value = value.upper()

            setattr(payment_link, field, value)

        _validate_payment_link_values(payment_link)
        payment_link.save(update_fields=[*updates.keys(), "updated_at"])

    return payment_link


def activate_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> PaymentLink:
    """
    Activate a draft or paused payment link.

    A future starts_at value is permitted; the link becomes eligible for
    payment acceptance when its configured start time is reached.
    """
    current_time = at or timezone.now()
    _validate_organization_id(organization_id)

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if payment_link.status not in {
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.PAUSED,
        }:
            raise ValidationError(
                "Only draft or paused payment links can be activated."
            )

        if payment_link.is_expired:
            payment_link.status = PaymentLink.Status.EXPIRED
            payment_link.is_active = False
            payment_link.save(
                update_fields=["status", "is_active", "updated_at"]
            )
            raise ValidationError("An expired payment link cannot be activated.")

        if not payment_link.has_remaining_uses:
            raise ValidationError(
                "A payment link that has reached its usage limit "
                "cannot be activated."
            )

        payment_link.status = PaymentLink.Status.ACTIVE
        payment_link.is_active = True

        if payment_link.activated_at is None:
            payment_link.activated_at = current_time

        _validate_payment_link_values(payment_link)
        payment_link.save(
            update_fields=[
                "status",
                "is_active",
                "activated_at",
                "updated_at",
            ]
        )

    return payment_link


def pause_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """Pause an active payment link without changing its configuration."""
    return _change_payment_link_status(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        allowed_statuses={PaymentLink.Status.ACTIVE},
        new_status=PaymentLink.Status.PAUSED,
        is_active=False,
    )


def cancel_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> PaymentLink:
    """Cancel a payment link and prevent further payment acceptance."""
    return _change_payment_link_status(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        allowed_statuses={
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.ACTIVE,
            PaymentLink.Status.PAUSED,
            PaymentLink.Status.EXPIRED,
        },
        new_status=PaymentLink.Status.CANCELLED,
        is_active=False,
        timestamp_field="cancelled_at",
        timestamp=at or timezone.now(),
    )


def archive_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """Archive a payment link and prevent further payment acceptance."""
    return _change_payment_link_status(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        allowed_statuses={
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.ACTIVE,
            PaymentLink.Status.PAUSED,
            PaymentLink.Status.EXPIRED,
            PaymentLink.Status.COMPLETED,
            PaymentLink.Status.CANCELLED,
        },
        new_status=PaymentLink.Status.ARCHIVED,
        is_active=False,
    )


def complete_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> PaymentLink:
    """
    Mark a payment link as completed.

    This operation is intended for explicit completion workflows. It does
    not create, settle, or modify a financial transaction.
    """
    return _change_payment_link_status(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        allowed_statuses={
            PaymentLink.Status.ACTIVE,
            PaymentLink.Status.PAUSED,
        },
        new_status=PaymentLink.Status.COMPLETED,
        is_active=False,
        timestamp_field="completed_at",
        timestamp=at or timezone.now(),
    )


def expire_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> PaymentLink:
    """Mark a payment link as expired."""
    current_time = at or timezone.now()

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if payment_link.status in PAYMENT_LINK_TERMINAL_STATUSES:
            raise ValidationError(
                "A completed, cancelled, or archived payment link "
                "cannot be expired."
            )

        if (
            payment_link.expires_at is not None
            and current_time < payment_link.expires_at
        ):
            raise ValidationError(
                "The payment link expiration time has not been reached."
            )

        payment_link.status = PaymentLink.Status.EXPIRED
        payment_link.is_active = False
        payment_link.save(
            update_fields=["status", "is_active", "updated_at"]
        )

    return payment_link


def _change_payment_link_status(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None,
    allowed_statuses: set[str],
    new_status: str,
    is_active: bool,
    timestamp_field: str | None = None,
    timestamp: datetime | None = None,
) -> PaymentLink:
    """Apply a validated lifecycle transition under a row-level lock."""
    _validate_organization_id(organization_id)

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if payment_link.status not in allowed_statuses:
            raise ValidationError(
                f"A payment link with status '{payment_link.status}' "
                f"cannot transition to '{new_status}'."
            )

        payment_link.status = new_status
        payment_link.is_active = is_active

        update_fields = ["status", "is_active", "updated_at"]

        if timestamp_field is not None:
            setattr(payment_link, timestamp_field, timestamp)
            update_fields.append(timestamp_field)

        payment_link.save(update_fields=update_fields)

    return payment_link


def record_payment_link_redemption(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    payment_amount: Decimal,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> PaymentLink:
    """
    Record one successful redemption after its payment has succeeded.

    The payment transaction itself must be created and confirmed by the
    payments application. This operation locks the payment link, checks
    its current acceptance state and amount configuration, then increments
    its successful redemption count atomically.
    """
    _validate_organization_id(organization_id)

    if not isinstance(payment_amount, Decimal):
        raise ValidationError(
            "Payment amount must be provided as a Decimal value."
        )

    current_time = at or timezone.now()

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if not payment_link.can_accept_payments:
            raise ValidationError(
                "This payment link is not currently accepting payments."
            )

        payment_link.validate_payment_amount(payment_amount)

        if (
            payment_link.amount_type == PaymentLink.AmountType.FIXED
            and payment_link.allow_partial_payment
            and payment_amount < payment_link.amount
        ):
            if payment_amount <= 0:
                raise ValidationError(
                    "Partial payment amount must be greater than zero."
                )

        if (
            payment_link.amount_type == PaymentLink.AmountType.FIXED
            and not payment_link.allow_overpayment
            and payment_amount > payment_link.amount
        ):
            raise ValidationError(
                "Overpayment is not allowed for this payment link."
            )

        if (
            payment_link.max_uses is not None
            and payment_link.usage_count >= payment_link.max_uses
        ):
            raise ValidationError(
                "The payment link has reached its maximum usage limit."
            )

        payment_link.usage_count = F("usage_count") + 1
        payment_link.save(update_fields=["usage_count", "updated_at"])
        payment_link.refresh_from_db()

        if (
            payment_link.max_uses is not None
            and payment_link.usage_count >= payment_link.max_uses
        ):
            payment_link.status = PaymentLink.Status.COMPLETED
            payment_link.is_active = False
            payment_link.completed_at = current_time
            payment_link.save(
                update_fields=[
                    "status",
                    "is_active",
                    "completed_at",
                    "updated_at",
                ]
            )

    return payment_link


def validate_payment_link_payment(
    payment_link: PaymentLink,
    *,
    payment_amount: Decimal,
    at: datetime | None = None,
) -> None:
    """
    Validate whether a payment can currently be initiated for a link.

    This function does not reserve a usage slot. Call
    record_payment_link_redemption only after successful payment confirmation.
    """
    current_time = at or timezone.now()

    if not payment_link.can_accept_payments:
        raise ValidationError(
            "This payment link is not currently accepting payments."
        )

    if (
        payment_link.starts_at is not None
        and current_time < payment_link.starts_at
    ):
        raise ValidationError("This payment link is not available yet.")

    if (
        payment_link.expires_at is not None
        and current_time >= payment_link.expires_at
    ):
        raise ValidationError("This payment link has expired.")

    payment_link.validate_payment_amount(payment_amount)

    if (
        payment_link.amount_type == PaymentLink.AmountType.FIXED
        and payment_amount < payment_link.amount
        and not payment_link.allow_partial_payment
    ):
        raise ValidationError(
            "Partial payment is not allowed for this payment link."
        )

    if (
        payment_link.amount_type == PaymentLink.AmountType.FIXED
        and payment_amount > payment_link.amount
        and not payment_link.allow_overpayment
    ):
        raise ValidationError(
            "Overpayment is not allowed for this payment link."
        )


def get_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> PaymentLink | None:
    """Retrieve one payment link within an organization scope."""
    _validate_organization_id(organization_id)

    return get_payment_link_by_id(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_by_public_identifier(
    public_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
) -> PaymentLink | None:
    """Retrieve a payment link by its public UUID."""
    return get_payment_link_by_public_id(
        public_id,
        organization_id=organization_id,
    )


def get_payment_link_by_token(
    public_token: str,
    *,
    require_public: bool = False,
    require_payment_acceptance: bool = False,
) -> PaymentLink | None:
    """Retrieve a payment link using its public access token."""
    return get_payment_link_by_public_token(
        public_token,
        require_public=require_public,
        require_payment_acceptance=require_payment_acceptance,
    )


def list_payment_links(
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    **filters: Any,
):
    """List payment links within the required organization scope."""
    _validate_organization_id(organization_id)

    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_links_accepting_new_payments(
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    public_only: bool = False,
    at: datetime | None = None,
):
    """Return organization-scoped links currently eligible for payments."""
    _validate_organization_id(organization_id)

    return get_payment_links_accepting_payments(
        organization_id=organization_id,
        context_id=context_id,
        public_only=public_only,
        at=at,
    )


def set_payment_link_public_visibility(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    is_public: bool,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """Change whether a payment link can be accessed publicly."""
    return update_payment_link(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        updates={"is_public": is_public},
    )


def rotate_payment_link_public_token(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """
    Replace a payment link's public token.

    Previously distributed URLs containing the old token will stop resolving.
    """
    _validate_organization_id(organization_id)

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        payment_link.public_token = PaymentLink.generate_public_token()
        payment_link.save(update_fields=["public_token", "updated_at"])

    return payment_link


def update_payment_link_metadata(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    metadata: dict[str, Any],
    merge: bool = True,
    context_id: UUID | str | None = None,
) -> PaymentLink:
    """Replace or merge structured metadata for an organization-owned link."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Metadata must be provided as a dictionary."}
        )

    _validate_organization_id(organization_id)

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if merge:
            updated_metadata = {
                **payment_link.metadata,
                **metadata,
            }
        else:
            updated_metadata = metadata

        payment_link.metadata = updated_metadata
        payment_link.save(update_fields=["metadata", "updated_at"])

    return payment_link


def expire_due_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
    batch_size: int = 500,
) -> int:
    """
    Expire active or paused links whose expiration time has passed.

    Returns the number of links updated. This operation can be called by a
    scheduled task; it does not create or modify payment transactions.
    """
    if batch_size < 1:
        raise ValidationError(
            {"batch_size": "Batch size must be greater than zero."}
        )

    current_time = at or timezone.now()

    queryset = PaymentLink.objects.filter(
        expires_at__lte=current_time,
        status__in=[
            PaymentLink.Status.DRAFT,
            PaymentLink.Status.ACTIVE,
            PaymentLink.Status.PAUSED,
        ],
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    expired_count = 0

    while True:
        with transaction.atomic():
            payment_link_ids = list(
                queryset.order_by("expires_at")
                .select_for_update(skip_locked=True)
                .values_list("pk", flat=True)[:batch_size]
            )

            if not payment_link_ids:
                break

            updated_count = queryset.filter(
                pk__in=payment_link_ids
            ).update(
                status=PaymentLink.Status.EXPIRED,
                is_active=False,
                updated_at=current_time,
            )

            expired_count += updated_count

            if len(payment_link_ids) < batch_size:
                break

    return expired_count


def delete_payment_link(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> None:
    """
    Delete a draft payment link.

    Active, paused, expired, completed, cancelled, and archived links are
    retained for financial traceability and must use lifecycle operations.
    """
    _validate_organization_id(organization_id)

    with transaction.atomic():
        payment_link = get_payment_link_for_update(
            payment_link_id,
            organization_id=organization_id,
        )

        if payment_link is None:
            raise ValidationError("Payment link was not found.")

        if context_id is not None and payment_link.context_id != context_id:
            raise ValidationError("Payment link was not found.")

        if payment_link.status != PaymentLink.Status.DRAFT:
            raise ValidationError(
                "Only draft payment links can be deleted."
            )

        if payment_link.usage_count > 0:
            raise ValidationError(
                "A payment link with recorded usage cannot be deleted."
            )

        payment_link.delete()