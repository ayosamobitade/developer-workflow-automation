from typing import Any
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)


def get_bank_account_verification_queryset(
    *,
    bank_account_payment_method_id: UUID | None = None,
    payment_method_id: UUID | None = None,
    payment_method_verification_id: UUID | None = None,
    verification_method: str | None = None,
    account_name_match: str | None = None,
    account_number_match: str | None = None,
    account_holder_match_score_min: int | None = None,
    account_holder_match_score_max: int | None = None,
    bank_response_code: str | None = None,
    evidence_reference: str | None = None,
    verified_bank_code: str | None = None,
    verified_at_isnull: bool | None = None,
    created_after: Any | None = None,
    created_before: Any | None = None,
    verified_after: Any | None = None,
    verified_before: Any | None = None,
    shared_verification_status: str | None = None,
    shared_verification_type: str | None = None,
    provider_name: str | None = None,
    provider_reference: str | None = None,
    verification_reference: str | None = None,
    is_verified: bool | None = None,
    search: str | None = None,
    order_by: tuple[str, ...] | None = None,
) -> QuerySet[BankAccountVerification]:
    """
    Return bank-account verification records with related objects loaded.

    Supports filtering by bank-account payment method, canonical payment
    method, shared verification lifecycle, verification results, timestamps,
    evidence references, and non-sensitive search terms.
    """
    queryset = BankAccountVerification.objects.select_related(
        "bank_account_payment_method",
        "bank_account_payment_method__payment_method",
        "bank_account_payment_method__bank",
        "payment_method_verification",
        "payment_method_verification__payment_method",
    )

    if bank_account_payment_method_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method_id=bank_account_payment_method_id
        )

    if payment_method_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method__payment_method_id=payment_method_id
        )

    if payment_method_verification_id is not None:
        queryset = queryset.filter(
            payment_method_verification_id=payment_method_verification_id
        )

    if verification_method is not None:
        queryset = queryset.filter(
            verification_method=verification_method
        )

    if account_name_match is not None:
        queryset = queryset.filter(
            account_name_match=account_name_match
        )

    if account_number_match is not None:
        queryset = queryset.filter(
            account_number_match=account_number_match
        )

    if account_holder_match_score_min is not None:
        queryset = queryset.filter(
            account_holder_match_score__gte=account_holder_match_score_min
        )

    if account_holder_match_score_max is not None:
        queryset = queryset.filter(
            account_holder_match_score__lte=account_holder_match_score_max
        )

    if bank_response_code is not None:
        queryset = queryset.filter(
            bank_response_code=bank_response_code
        )

    if evidence_reference is not None:
        queryset = queryset.filter(
            evidence_reference=evidence_reference
        )

    if verified_bank_code is not None:
        queryset = queryset.filter(
            verified_bank_code=verified_bank_code
        )

    if verified_at_isnull is not None:
        queryset = queryset.filter(
            verified_at__isnull=verified_at_isnull
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if verified_after is not None:
        queryset = queryset.filter(verified_at__gte=verified_after)

    if verified_before is not None:
        queryset = queryset.filter(verified_at__lte=verified_before)

    if shared_verification_status is not None:
        queryset = queryset.filter(
            payment_method_verification__status=shared_verification_status
        )

    if shared_verification_type is not None:
        queryset = queryset.filter(
            payment_method_verification__verification_type=(
                shared_verification_type
            )
        )

    if provider_name is not None:
        queryset = queryset.filter(
            payment_method_verification__provider_name=provider_name
        )

    if provider_reference is not None:
        queryset = queryset.filter(
            payment_method_verification__provider_reference=provider_reference
        )

    if verification_reference is not None:
        queryset = queryset.filter(
            payment_method_verification__verification_reference=(
                verification_reference
            )
        )

    if is_verified is True:
        queryset = queryset.filter(
            verified_at__isnull=False,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            payment_method_verification__status="VERIFIED",
        )
    elif is_verified is False:
        queryset = queryset.exclude(
            verified_at__isnull=False,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            payment_method_verification__status="VERIFIED",
        )

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(verified_account_name__icontains=search_term)
                | Q(verified_bank_code__icontains=search_term)
                | Q(bank_response_code__icontains=search_term)
                | Q(bank_response_message__icontains=search_term)
                | Q(evidence_reference__icontains=search_term)
                | Q(
                    payment_method_verification__provider_name__icontains=(
                        search_term
                    )
                )
                | Q(
                    payment_method_verification__provider_reference__icontains=(
                        search_term
                    )
                )
                | Q(
                    payment_method_verification__verification_reference__icontains=(
                        search_term
                    )
                )
                | Q(
                    bank_account_payment_method__bank__name__icontains=(
                        search_term
                    )
                )
                | Q(
                    bank_account_payment_method__bank__display_name__icontains=(
                        search_term
                    )
                )
            )

    if order_by is not None:
        queryset = queryset.order_by(*order_by)

    return queryset


def get_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return bank-account verifications using the supported filters."""
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verification_by_id(
    verification_id: UUID,
) -> BankAccountVerification | None:
    """Return a bank-account verification by its primary key."""
    return get_bank_account_verification_queryset().filter(
        pk=verification_id
    ).first()


def get_bank_account_verifications_by_payment_method(
    payment_method_id: UUID,
) -> QuerySet[BankAccountVerification]:
    """Return all bank-account verifications for a canonical payment method."""
    return get_bank_account_verification_queryset(
        payment_method_id=payment_method_id
    )


def get_bank_account_verifications_by_bank_account_payment_method(
    bank_account_payment_method_id: UUID,
) -> QuerySet[BankAccountVerification]:
    """Return verification records for a bank-account payment method."""
    return get_bank_account_verification_queryset(
        bank_account_payment_method_id=bank_account_payment_method_id
    )


def get_bank_account_verification_by_shared_verification(
    payment_method_verification_id: UUID,
) -> BankAccountVerification | None:
    """Return the bank-account record linked to a shared verification."""
    return get_bank_account_verification_queryset(
        payment_method_verification_id=payment_method_verification_id
    ).first()


def get_latest_bank_account_verification(
    *,
    bank_account_payment_method_id: UUID | None = None,
    payment_method_id: UUID | None = None,
) -> BankAccountVerification | None:
    """Return the most recently created matching bank-account verification."""
    queryset = get_bank_account_verification_queryset(
        bank_account_payment_method_id=bank_account_payment_method_id,
        payment_method_id=payment_method_id,
    )

    return queryset.order_by("-created_at", "-id").first()


def get_verified_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records whose shared and bank-account verification succeeded."""
    filters["is_verified"] = True
    return get_bank_account_verification_queryset(**filters)


def get_unverified_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records that have not completed a successful verification."""
    filters["is_verified"] = False
    return get_bank_account_verification_queryset(**filters)


def get_pending_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return bank-account records whose shared verification is pending."""
    filters["shared_verification_status"] = "PENDING"
    return get_bank_account_verification_queryset(**filters)


def get_in_progress_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return bank-account records currently being processed."""
    filters["shared_verification_status"] = "IN_PROGRESS"
    return get_bank_account_verification_queryset(**filters)


def get_failed_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return bank-account records whose shared verification failed."""
    filters["shared_verification_status"] = "FAILED"
    return get_bank_account_verification_queryset(**filters)


def get_expired_bank_account_verifications(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return bank-account records whose shared verification has expired."""
    filters["shared_verification_status"] = "EXPIRED"
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verifications_with_matching_account_name(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records where the account name matched."""
    filters["account_name_match"] = BankAccountVerification.MatchResult.MATCH
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verifications_with_matching_account_number(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records where the account number matched."""
    filters["account_number_match"] = (
        BankAccountVerification.MatchResult.MATCH
    )
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verifications_with_complete_match(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records where both account name and number matched."""
    filters["account_name_match"] = BankAccountVerification.MatchResult.MATCH
    filters["account_number_match"] = (
        BankAccountVerification.MatchResult.MATCH
    )
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verifications_needing_review(
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """
    Return records with inconclusive, partial, or unmatched account results.

    Records that have not yet been checked are included because they also
    require a verification decision.
    """
    review_results = [
        BankAccountVerification.MatchResult.PARTIAL_MATCH,
        BankAccountVerification.MatchResult.NO_MATCH,
        BankAccountVerification.MatchResult.INCONCLUSIVE,
        BankAccountVerification.MatchResult.NOT_CHECKED,
    ]

    queryset = get_bank_account_verification_queryset(**filters)

    return queryset.filter(
        Q(account_name_match__in=review_results)
        | Q(account_number_match__in=review_results)
    )


def get_bank_account_verifications_by_method(
    verification_method: str,
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records created using a particular bank verification method."""
    filters["verification_method"] = verification_method
    return get_bank_account_verification_queryset(**filters)


def get_recent_bank_account_verifications(
    *,
    days: int = 30,
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records created within the requested number of recent days."""
    if days < 0:
        raise ValueError("days must be greater than or equal to zero.")

    filters["created_after"] = timezone.now() - timezone.timedelta(
        days=days
    )
    return get_bank_account_verification_queryset(**filters)


def get_bank_account_verifications_by_verified_date(
    *,
    start: Any | None = None,
    end: Any | None = None,
    **filters: Any,
) -> QuerySet[BankAccountVerification]:
    """Return records verified within an optional timestamp range."""
    filters["verified_at_isnull"] = False

    if start is not None:
        filters["verified_after"] = start

    if end is not None:
        filters["verified_before"] = end

    return get_bank_account_verification_queryset(**filters)