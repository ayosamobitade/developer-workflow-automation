from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink


PAYMENT_LINK_ORDERING_FIELDS = {
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
    "name",
    "-name",
    "title",
    "-title",
    "amount",
    "-amount",
    "expires_at",
    "-expires_at",
    "usage_count",
    "-usage_count",
}

PAYMENT_LINK_SEARCH_FIELDS = (
    "name",
    "title",
    "description",
    "slug",
)


def get_payment_link_queryset() -> QuerySet[PaymentLink]:
    """
    Return the base queryset for payment links.

    PaymentLink currently has no ORM relationship fields, so select_related
    and prefetch_related are not necessary.
    """
    return PaymentLink.objects.all()


def get_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    created_by_id: UUID | str | None = None,
    status: str | None = None,
    link_type: str | None = None,
    purpose: str | None = None,
    amount_type: str | None = None,
    currency: str | None = None,
    is_active: bool | None = None,
    is_public: bool | None = None,
    requires_authentication: bool | None = None,
    allow_partial_payment: bool | None = None,
    allow_overpayment: bool | None = None,
    search: str | None = None,
    starts_after: datetime | None = None,
    starts_before: datetime | None = None,
    expires_after: datetime | None = None,
    expires_before: datetime | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    minimum_amount: Decimal | None = None,
    maximum_amount: Decimal | None = None,
    has_expiration: bool | None = None,
    has_usage_limit: bool | None = None,
    has_remaining_uses: bool | None = None,
    ordering: str | None = None,
) -> QuerySet[PaymentLink]:
    """
    Return payment links matching the supplied filters.

    Organization scoping is optional here so callers can use this selector
    for platform-level queries. Organization-facing services should always
    provide organization_id and enforce authorization before returning data.
    """
    queryset = get_payment_link_queryset()

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if created_by_id is not None:
        queryset = queryset.filter(created_by_id=created_by_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    if link_type is not None:
        queryset = queryset.filter(link_type=link_type)

    if purpose is not None:
        queryset = queryset.filter(purpose=purpose)

    if amount_type is not None:
        queryset = queryset.filter(amount_type=amount_type)

    if currency is not None:
        queryset = queryset.filter(currency=currency.upper())

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_public is not None:
        queryset = queryset.filter(is_public=is_public)

    if requires_authentication is not None:
        queryset = queryset.filter(
            requires_authentication=requires_authentication
        )

    if allow_partial_payment is not None:
        queryset = queryset.filter(
            allow_partial_payment=allow_partial_payment
        )

    if allow_overpayment is not None:
        queryset = queryset.filter(allow_overpayment=allow_overpayment)

    if search:
        search_query = Q()

        for field in PAYMENT_LINK_SEARCH_FIELDS:
            search_query |= Q(**{f"{field}__icontains": search})

        queryset = queryset.filter(search_query)

    if starts_after is not None:
        queryset = queryset.filter(
            Q(starts_at__isnull=True) | Q(starts_at__gte=starts_after)
        )

    if starts_before is not None:
        queryset = queryset.filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=starts_before)
        )

    if expires_after is not None:
        queryset = queryset.filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=expires_after)
        )

    if expires_before is not None:
        queryset = queryset.filter(
            Q(expires_at__isnull=True) | Q(expires_at__lte=expires_before)
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if minimum_amount is not None:
        queryset = queryset.filter(
            Q(amount__gte=minimum_amount)
            | Q(minimum_amount__gte=minimum_amount)
        )

    if maximum_amount is not None:
        queryset = queryset.filter(
            Q(amount__lte=maximum_amount)
            | Q(maximum_amount__lte=maximum_amount)
        )

    if has_expiration is True:
        queryset = queryset.filter(expires_at__isnull=False)
    elif has_expiration is False:
        queryset = queryset.filter(expires_at__isnull=True)

    if has_usage_limit is True:
        queryset = queryset.filter(max_uses__isnull=False)
    elif has_usage_limit is False:
        queryset = queryset.filter(max_uses__isnull=True)

    if has_remaining_uses is True:
        queryset = queryset.filter(
            Q(max_uses__isnull=True) | Q(usage_count__lt=models_f("max_uses"))
        )
    elif has_remaining_uses is False:
        queryset = queryset.filter(
            max_uses__isnull=False,
            usage_count__gte=models_f("max_uses"),
        )

    if ordering in PAYMENT_LINK_ORDERING_FIELDS:
        queryset = queryset.order_by(ordering)

    return queryset


def get_payment_link_by_id(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLink | None:
    """Return a payment link by its primary key."""
    queryset = get_payment_link_queryset().filter(pk=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset.first()


def get_payment_link_by_public_id(
    public_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
) -> PaymentLink | None:
    """Return a payment link by its public UUID."""
    queryset = get_payment_link_queryset().filter(public_id=public_id)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    return queryset.first()


def get_payment_link_by_public_token(
    public_token: str,
    *,
    require_public: bool = False,
    require_payment_acceptance: bool = False,
) -> PaymentLink | None:
    """
    Return a payment link by its public access token.

    Public visibility and payment acceptance are optional filters. Callers
    should use require_public for customer-facing access and
    require_payment_acceptance when retrieving a link for a new payment.
    """
    queryset = get_payment_link_queryset().filter(
        public_token=public_token
    )

    if require_public:
        queryset = queryset.filter(is_public=True)

    if require_payment_acceptance:
        queryset = get_payment_links_accepting_payments(
            queryset=queryset,
            public_only=require_public,
        )

    return queryset.first()


def get_payment_links_for_organization(
    organization_id: UUID | str,
    *,
    context_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLink]:
    """Return payment links belonging to an organization."""
    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_links_for_context(
    organization_id: UUID | str,
    context_id: UUID | str,
    **filters: Any,
) -> QuerySet[PaymentLink]:
    """Return payment links belonging to an organization context."""
    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        **filters,
    )


def get_payment_links_created_by(
    created_by_id: UUID | str,
    *,
    organization_id: UUID | str | None = None,
    **filters: Any,
) -> QuerySet[PaymentLink]:
    """Return payment links created by a particular user."""
    return get_payment_links(
        created_by_id=created_by_id,
        organization_id=organization_id,
        **filters,
    )


def get_active_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    public_only: bool = False,
) -> QuerySet[PaymentLink]:
    """Return links marked active in the database."""
    filters: dict[str, Any] = {
        "status": PaymentLink.Status.ACTIVE,
        "is_active": True,
        "organization_id": organization_id,
        "context_id": context_id,
    }

    if public_only:
        filters["is_public"] = True

    return get_payment_links(**filters)


def get_payment_links_accepting_payments(
    *,
    queryset: QuerySet[PaymentLink] | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    public_only: bool = False,
    at: datetime | None = None,
) -> QuerySet[PaymentLink]:
    """
    Return links that satisfy the database conditions for accepting payments.

    This selector mirrors the PaymentLink.can_accept_payments property using
    database filters. Payment services must still enforce usage limits
    transactionally when recording redemptions.
    """
    current_time = at or timezone.now()

    if queryset is None:
        queryset = get_payment_link_queryset()

    queryset = queryset.filter(
        status=PaymentLink.Status.ACTIVE,
        is_active=True,
    ).filter(
        Q(starts_at__isnull=True) | Q(starts_at__lte=current_time)
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=current_time)
    ).filter(
        Q(max_uses__isnull=True) | Q(usage_count__lt=models_f("max_uses"))
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if public_only:
        queryset = queryset.filter(is_public=True)

    return queryset


def get_public_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    accepting_payments_only: bool = False,
) -> QuerySet[PaymentLink]:
    """Return payment links available for public access."""
    queryset = get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        is_public=True,
    )

    if accepting_payments_only:
        queryset = get_payment_links_accepting_payments(
            queryset=queryset,
            public_only=True,
        )

    return queryset


def get_expired_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> QuerySet[PaymentLink]:
    """Return links whose expiration time has passed or status is expired."""
    current_time = at or timezone.now()

    queryset = get_payment_link_queryset().filter(
        Q(status=PaymentLink.Status.EXPIRED)
        | Q(expires_at__lte=current_time)
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_scheduled_payment_links(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    at: datetime | None = None,
) -> QuerySet[PaymentLink]:
    """Return links whose configured start time is still in the future."""
    current_time = at or timezone.now()

    queryset = get_payment_link_queryset().filter(
        starts_at__gt=current_time
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_with_remaining_uses(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return links that have not reached their configured usage limit."""
    queryset = get_payment_link_queryset().filter(
        Q(max_uses__isnull=True) | Q(usage_count__lt=models_f("max_uses"))
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_at_usage_limit(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return links that have reached or exceeded their usage limit."""
    queryset = get_payment_link_queryset().filter(
        max_uses__isnull=False,
        usage_count__gte=models_f("max_uses"),
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_by_purpose(
    purpose: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links matching a particular payment purpose."""
    return get_payment_links(
        purpose=purpose,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_links_by_type(
    link_type: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links matching a particular link type."""
    return get_payment_links(
        link_type=link_type,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_links_by_status(
    status: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links matching a particular status."""
    return get_payment_links(
        status=status,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_by_slug(
    slug: str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
    public_only: bool = False,
) -> PaymentLink | None:
    """Return a payment link by its organization-scoped slug."""
    queryset = get_payment_link_queryset().filter(
        organization_id=organization_id,
        slug=slug,
    )

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if public_only:
        queryset = queryset.filter(is_public=True)

    return queryset.first()


def get_payment_link_by_name(
    name: str,
    *,
    organization_id: UUID | str,
    context_id: UUID | str | None = None,
) -> PaymentLink | None:
    """Return the first payment link matching an organization-scoped name."""
    queryset = get_payment_link_queryset().filter(
        organization_id=organization_id,
        name=name,
    )

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset.first()


def get_payment_links_requiring_authentication(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links that require customer authentication."""
    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        requires_authentication=True,
    )


def get_payment_links_with_partial_payments(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links configured to allow partial payments."""
    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        allow_partial_payment=True,
    )


def get_payment_links_with_overpayment(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links configured to allow overpayments."""
    return get_payment_links(
        organization_id=organization_id,
        context_id=context_id,
        allow_overpayment=True,
    )


def get_payment_links_by_currency(
    currency: str,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links configured for a currency."""
    return get_payment_links(
        currency=currency,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_count(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    purpose: str | None = None,
    link_type: str | None = None,
) -> int:
    """Return the number of payment links matching the supplied scope."""
    queryset = get_payment_link_queryset()

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    if purpose is not None:
        queryset = queryset.filter(purpose=purpose)

    if link_type is not None:
        queryset = queryset.filter(link_type=link_type)

    return queryset.count()


def payment_link_exists(
    *,
    payment_link_id: UUID | str | None = None,
    public_id: UUID | str | None = None,
    public_token: str | None = None,
    slug: str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> bool:
    """Check whether a payment link exists for the supplied identifiers."""
    queryset = get_payment_link_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(pk=payment_link_id)

    if public_id is not None:
        queryset = queryset.filter(public_id=public_id)

    if public_token is not None:
        queryset = queryset.filter(public_token=public_token)

    if slug is not None:
        queryset = queryset.filter(slug=slug)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if not any(
        value is not None
        for value in (
            payment_link_id,
            public_id,
            public_token,
            slug,
        )
    ):
        return False

    return queryset.exists()


def get_payment_link_amount_range(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    amount_type: str | None = None,
) -> QuerySet[PaymentLink]:
    """
    Return payment links that define at least one amount boundary.

    This includes fixed, customer-defined, and range-based configurations.
    """
    queryset = get_payment_link_queryset().filter(
        Q(amount__isnull=False)
        | Q(minimum_amount__isnull=False)
        | Q(maximum_amount__isnull=False)
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if amount_type is not None:
        queryset = queryset.filter(amount_type=amount_type)

    return queryset


def get_payment_links_with_metadata(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links with non-empty metadata."""
    queryset = get_payment_link_queryset().exclude(metadata={})

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_updated_since(
    since: datetime,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links updated at or after the supplied datetime."""
    queryset = get_payment_link_queryset().filter(updated_at__gte=since)

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_created_between(
    start: datetime,
    end: datetime,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links created within an inclusive datetime range."""
    queryset = get_payment_link_queryset().filter(
        created_at__gte=start,
        created_at__lte=end,
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_expiring_between(
    start: datetime,
    end: datetime,
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links expiring within an inclusive datetime range."""
    queryset = get_payment_link_queryset().filter(
        expires_at__gte=start,
        expires_at__lte=end,
    )

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    return queryset


def get_payment_links_with_usage(
    *,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    minimum_usage: int | None = None,
    maximum_usage: int | None = None,
) -> QuerySet[PaymentLink]:
    """Return payment links filtered by their redemption usage count."""
    queryset = get_payment_link_queryset()

    if organization_id is not None:
        queryset = queryset.filter(organization_id=organization_id)

    if context_id is not None:
        queryset = queryset.filter(context_id=context_id)

    if minimum_usage is not None:
        queryset = queryset.filter(usage_count__gte=minimum_usage)

    if maximum_usage is not None:
        queryset = queryset.filter(usage_count__lte=maximum_usage)

    return queryset


def get_payment_links_for_update(
    *,
    organization_id: UUID | str,
    payment_link_ids: list[UUID | str] | None = None,
) -> QuerySet[PaymentLink]:
    """
    Return organization-scoped payment links with row-level write locks.

    Call this selector inside transaction.atomic() when a service needs to
    coordinate a payment-link update or enforce usage limits.
    """
    queryset = get_payment_link_queryset().select_for_update().filter(
        organization_id=organization_id
    )

    if payment_link_ids is not None:
        queryset = queryset.filter(pk__in=payment_link_ids)

    return queryset


def get_payment_link_for_update(
    payment_link_id: UUID | str,
    *,
    organization_id: UUID | str,
) -> PaymentLink | None:
    """
    Return one organization-scoped payment link with a row-level write lock.

    The caller must evaluate this selector inside transaction.atomic().
    """
    return get_payment_links_for_update(
        organization_id=organization_id,
        payment_link_ids=[payment_link_id],
    ).first()


def models_f(field_name: str):
    """
    Return a Django F expression for comparing model fields in the database.

    Kept as a small helper to make field-to-field comparisons explicit in
    selector filters.
    """
    from django.db.models import F

    return F(field_name)