from datetime import timedelta
from typing import Optional
from uuid import UUID

from django.db.models import (
    Count,
    F,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
)
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)

Verification = PaymentProviderAccountVerification


def get_payment_provider_account_verifications(
    *,
    account=None,
    account_id: Optional[UUID] = None,
    verification_type: Optional[str] = None,
    status: Optional[str] = None,
    verification_method: Optional[str] = None,
    initiated_by: Optional[str] = None,
    requested_by=None,
    requested_by_id: Optional[UUID] = None,
    reviewed_by=None,
    reviewed_by_id: Optional[UUID] = None,
    external_reference: Optional[str] = None,
    provider_reference: Optional[str] = None,
    is_terminal: Optional[bool] = None,
    is_expired: Optional[bool] = None,
    requested_from=None,
    requested_to=None,
    completed_from=None,
    completed_to=None,
    expires_before=None,
    expires_after=None,
    search: Optional[str] = None,
    queryset: Optional[QuerySet] = None,
) -> QuerySet:
    """
    Return payment provider account verifications matching the supplied filters.

    Related account and user objects are selected in the same query to avoid
    unnecessary database round trips when rendering verification records.
    """
    qs = queryset if queryset is not None else Verification.objects.all()

    qs = qs.select_related(
        "payment_provider_account",
        "payment_provider_account__payment_provider",
        "payment_provider_account__organization",
        "requested_by",
        "reviewed_by",
    )

    if account is not None:
        qs = qs.filter(payment_provider_account=account)

    if account_id is not None:
        qs = qs.filter(payment_provider_account_id=account_id)

    if verification_type:
        qs = qs.filter(verification_type=verification_type)

    if status:
        qs = qs.filter(status=status)

    if verification_method:
        qs = qs.filter(verification_method=verification_method)

    if initiated_by:
        qs = qs.filter(initiated_by=initiated_by)

    if requested_by is not None:
        qs = qs.filter(requested_by=requested_by)

    if requested_by_id is not None:
        qs = qs.filter(requested_by_id=requested_by_id)

    if reviewed_by is not None:
        qs = qs.filter(reviewed_by=reviewed_by)

    if reviewed_by_id is not None:
        qs = qs.filter(reviewed_by_id=reviewed_by_id)

    if external_reference:
        qs = qs.filter(external_reference=external_reference.strip())

    if provider_reference:
        qs = qs.filter(provider_reference=provider_reference.strip())

    terminal_statuses = (
        Verification.Status.APPROVED,
        Verification.Status.REJECTED,
        Verification.Status.EXPIRED,
        Verification.Status.CANCELLED,
        Verification.Status.FAILED,
    )

    if is_terminal is True:
        qs = qs.filter(status__in=terminal_statuses)
    elif is_terminal is False:
        qs = qs.exclude(status__in=terminal_statuses)

    if is_expired is True:
        qs = qs.filter(
            expires_at__isnull=False,
            expires_at__lte=timezone.now(),
        )
    elif is_expired is False:
        qs = qs.filter(
            Q(expires_at__isnull=True)
            | Q(expires_at__gt=timezone.now())
        )

    if requested_from is not None:
        qs = qs.filter(requested_at__gte=requested_from)

    if requested_to is not None:
        qs = qs.filter(requested_at__lte=requested_to)

    if completed_from is not None:
        qs = qs.filter(completed_at__gte=completed_from)

    if completed_to is not None:
        qs = qs.filter(completed_at__lte=completed_to)

    if expires_before is not None:
        qs = qs.filter(expires_at__lte=expires_before)

    if expires_after is not None:
        qs = qs.filter(expires_at__gte=expires_after)

    if search:
        term = search.strip()

        if term:
            qs = qs.filter(
                Q(title__icontains=term)
                | Q(description__icontains=term)
                | Q(external_reference__icontains=term)
                | Q(provider_reference__icontains=term)
                | Q(evidence_reference__icontains=term)
                | Q(rejection_reason__icontains=term)
                | Q(failure_reason__icontains=term)
                | Q(information_requested__icontains=term)
                | Q(payment_provider_account__account_name__icontains=term)
                | Q(payment_provider_account__account_reference__icontains=term)
            )

    return qs.order_by("-requested_at", "-created_at")


def get_payment_provider_account_verification_by_id(
    verification_id: UUID,
) -> Optional[Verification]:
    """Return a verification by its UUID, or None when it does not exist."""
    return (
        get_payment_provider_account_verifications()
        .filter(pk=verification_id)
        .first()
    )


def get_payment_provider_account_verification_by_id_or_raise(
    verification_id: UUID,
) -> Verification:
    """Return a verification by UUID or raise the model's DoesNotExist error."""
    return get_payment_provider_account_verifications().get(pk=verification_id)


def get_payment_provider_account_verification_for_account(
    account,
    verification_id: UUID,
) -> Optional[Verification]:
    """Return a verification only when it belongs to the supplied account."""
    return (
        get_payment_provider_account_verifications(account=account)
        .filter(pk=verification_id)
        .first()
    )


def get_payment_provider_account_verification_by_external_reference_or_none(
    external_reference: str,
    *,
    verification_type: Optional[str] = None,
    account=None,
    account_id: Optional[UUID] = None,
) -> Optional[Verification]:
    """Find a verification by its external reference."""
    if not external_reference:
        return None

    qs = get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        external_reference=external_reference,
    )

    if verification_type:
        qs = qs.filter(verification_type=verification_type)

    return qs.first()


def get_latest_payment_provider_account_verification(
    account,
    *,
    verification_type: Optional[str] = None,
    status: Optional[str] = None,
) -> Optional[Verification]:
    """Return the most recently requested verification for an account."""
    qs = get_payment_provider_account_verifications(account=account)

    if verification_type:
        qs = qs.filter(verification_type=verification_type)

    if status:
        qs = qs.filter(status=status)

    return qs.first()


def get_latest_payment_provider_account_verification_for_type(
    account,
    verification_type: str,
) -> Optional[Verification]:
    """Return the latest verification for a specific account and type."""
    return get_latest_payment_provider_account_verification(
        account,
        verification_type=verification_type,
    )


def get_latest_approved_payment_provider_account_verification(
    account,
    *,
    verification_type: Optional[str] = None,
) -> Optional[Verification]:
    """Return the latest approved verification for an account."""
    return get_latest_payment_provider_account_verification(
        account,
        verification_type=verification_type,
        status=Verification.Status.APPROVED,
    )


def get_pending_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return verifications that have not entered processing or completion."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        status=Verification.Status.PENDING,
    )


def get_in_progress_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return verifications currently being processed."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        status=Verification.Status.IN_PROGRESS,
    )


def get_verifications_requiring_information(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return verification requests awaiting additional information."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        status=Verification.Status.REQUIRES_INFORMATION,
    )


def get_terminal_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return completed verifications with a terminal status."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        is_terminal=True,
    )


def get_expired_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
    at=None,
) -> QuerySet:
    """Return verifications whose expiration timestamp has passed."""
    reference_time = at or timezone.now()

    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        expires_before=reference_time,
    ).filter(expires_at__isnull=False)


def get_approved_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
    verification_type: Optional[str] = None,
) -> QuerySet:
    """Return approved verification records."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        verification_type=verification_type,
        status=Verification.Status.APPROVED,
    )


def get_rejected_payment_provider_account_verifications(
    account=None,
    *,
    account_id: Optional[UUID] = None,
    verification_type: Optional[str] = None,
) -> QuerySet:
    """Return rejected verification records."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        verification_type=verification_type,
        status=Verification.Status.REJECTED,
    )


def get_payment_provider_account_verifications_expiring_soon(
    *,
    account=None,
    account_id: Optional[UUID] = None,
    within: timedelta = timedelta(days=7),
    at=None,
) -> QuerySet:
    """Return non-terminal verifications expiring within the given interval."""
    reference_time = at or timezone.now()
    deadline = reference_time + within

    terminal_statuses = (
        Verification.Status.APPROVED,
        Verification.Status.REJECTED,
        Verification.Status.EXPIRED,
        Verification.Status.CANCELLED,
        Verification.Status.FAILED,
    )

    return (
        get_payment_provider_account_verifications(
            account=account,
            account_id=account_id,
        )
        .filter(
            expires_at__gt=reference_time,
            expires_at__lte=deadline,
        )
        .exclude(status__in=terminal_statuses)
    )


def get_payment_provider_account_verifications_without_expiration(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return verifications that do not have an expiration timestamp."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
    ).filter(expires_at__isnull=True)


def get_payment_provider_account_verification_counts_by_status(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> dict:
    """Return verification counts grouped by lifecycle status."""
    return {
        row["status"]: row["count"]
        for row in get_payment_provider_account_verifications(
            account=account,
            account_id=account_id,
        )
        .values("status")
        .annotate(count=Count("id"))
    }


def get_payment_provider_account_verification_counts_by_type(
    account=None,
    *,
    account_id: Optional[UUID] = None,
) -> dict:
    """Return verification counts grouped by verification type."""
    return {
        row["verification_type"]: row["count"]
        for row in get_payment_provider_account_verifications(
            account=account,
            account_id=account_id,
        )
        .values("verification_type")
        .annotate(count=Count("id"))
    }


def get_accounts_with_pending_verifications() -> QuerySet:
    """Return provider accounts with at least one pending verification."""
    accounts = (
        Verification.objects.filter(status=Verification.Status.PENDING)
        .order_by()
        .values("payment_provider_account_id")
    )

    from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
        PaymentProviderAccount,
    )

    return (
        PaymentProviderAccount.objects.filter(pk__in=Subquery(accounts))
        .select_related("payment_provider", "organization")
        .distinct()
    )


def get_latest_verification_per_account(
    *,
    verification_type: Optional[str] = None,
    status: Optional[str] = None,
) -> QuerySet:
    """
    Return each account's latest verification.

    The returned queryset contains verification records, not account objects.
    """
    latest_ids = Verification.objects.filter(
        payment_provider_account_id=OuterRef("payment_provider_account_id")
    )

    if verification_type:
        latest_ids = latest_ids.filter(verification_type=verification_type)

    if status:
        latest_ids = latest_ids.filter(status=status)

    latest_ids = latest_ids.order_by(
        "-requested_at",
        "-created_at",
    ).values("pk")[:1]

    qs = Verification.objects.filter(pk=Subquery(latest_ids))

    if verification_type:
        qs = qs.filter(verification_type=verification_type)

    if status:
        qs = qs.filter(status=status)

    return qs.select_related(
        "payment_provider_account",
        "payment_provider_account__payment_provider",
        "payment_provider_account__organization",
        "requested_by",
        "reviewed_by",
    ).order_by("-requested_at", "-created_at")


def get_payment_provider_account_verifications_with_related_users() -> QuerySet:
    """Return verification records with requester and reviewer preloaded."""
    return Verification.objects.select_related(
        "requested_by",
        "reviewed_by",
        "payment_provider_account",
        "payment_provider_account__payment_provider",
        "payment_provider_account__organization",
    ).order_by("-requested_at", "-created_at")


def get_payment_provider_account_verifications_with_evidence() -> QuerySet:
    """Return verifications that have at least one evidence reference."""
    return (
        get_payment_provider_account_verifications()
        .exclude(evidence_reference="")
        .order_by("-requested_at", "-created_at")
    )


def get_payment_provider_account_verifications_for_review(
    *,
    account=None,
    account_id: Optional[UUID] = None,
) -> QuerySet:
    """Return verification records requiring human or external follow-up."""
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
    ).filter(
        Q(status=Verification.Status.REQUIRES_INFORMATION)
        | Q(status=Verification.Status.PENDING)
    )


def get_payment_provider_account_verifications_queryset_for_account(
    account,
) -> QuerySet:
    """Return the complete ordered verification history for an account."""
    return get_payment_provider_account_verifications(account=account)


def get_payment_provider_account_verification_summary(
    account,
) -> dict:
    """Return a compact summary of verification activity for an account."""
    qs = get_payment_provider_account_verifications(account=account)

    aggregates = qs.aggregate(
        total=Count("id"),
        approved=Count(
            "id",
            filter=Q(status=Verification.Status.APPROVED),
        ),
        rejected=Count(
            "id",
            filter=Q(status=Verification.Status.REJECTED),
        ),
        pending=Count(
            "id",
            filter=Q(status=Verification.Status.PENDING),
        ),
        in_progress=Count(
            "id",
            filter=Q(status=Verification.Status.IN_PROGRESS),
        ),
        requires_information=Count(
            "id",
            filter=Q(status=Verification.Status.REQUIRES_INFORMATION),
        ),
        terminal=Count(
            "id",
            filter=Q(status__in=[
                Verification.Status.APPROVED,
                Verification.Status.REJECTED,
                Verification.Status.EXPIRED,
                Verification.Status.CANCELLED,
                Verification.Status.FAILED,
            ]),
        ),
    )

    latest = qs.values(
        "id",
        "verification_type",
        "status",
        "requested_at",
        "completed_at",
    ).first()

    return {
        **aggregates,
        "latest": latest,
    }