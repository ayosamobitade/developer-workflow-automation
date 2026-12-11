from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)


def get_bank_account_ownership_verification_queryset(
    *,
    pk=None,
    ids=None,
    bank_account_verification_id=None,
    bank_account_verification_ids=None,
    payment_method_id=None,
    shared_verification_id=None,
    ownership_type=None,
    ownership_types=None,
    ownership_result=None,
    ownership_results=None,
    evidence_type=None,
    evidence_types=None,
    min_ownership_percentage=None,
    max_ownership_percentage=None,
    has_ownership_percentage=None,
    has_evidence=None,
    determined_from=None,
    determined_to=None,
    valid_until_from=None,
    valid_until_to=None,
    created_from=None,
    created_to=None,
    updated_from=None,
    updated_to=None,
    is_confirmed=None,
    is_pending=None,
    is_final=None,
    is_current=None,
    is_expired=None,
    search=None,
    select_related=True,
    ordering=None,
) -> QuerySet:
    """
    Return a filtered queryset of bank account ownership verifications.

    The queryset remains lazy. Related bank-account, payment-method, and
    shared-verification records are selected by default to avoid repeated
    database queries when accessing the model's relationship properties.

    Args:
        pk: Filter by the ownership verification primary key.
        ids: Filter by a collection of ownership verification primary keys.
        bank_account_verification_id: Filter by the related bank-account
            verification primary key.
        bank_account_verification_ids: Filter by related bank-account
            verification primary keys.
        payment_method_id: Filter by the canonical payment method primary key.
        shared_verification_id: Filter by the shared payment-method
            verification primary key.
        ownership_type: Filter by one ownership type.
        ownership_types: Filter by a collection of ownership types.
        ownership_result: Filter by one ownership result.
        ownership_results: Filter by a collection of ownership results.
        evidence_type: Filter by one evidence type.
        evidence_types: Filter by a collection of evidence types.
        min_ownership_percentage: Include records with at least this
            ownership percentage.
        max_ownership_percentage: Include records with at most this
            ownership percentage.
        has_ownership_percentage: Filter records according to whether an
            ownership percentage is present.
        has_evidence: Filter records according to whether an evidence
            reference is present.
        determined_from: Include determinations at or after this datetime.
        determined_to: Include determinations at or before this datetime.
        valid_until_from: Include validity dates at or after this datetime.
        valid_until_to: Include validity dates at or before this datetime.
        created_from: Include records created at or after this datetime.
        created_to: Include records created at or before this datetime.
        updated_from: Include records updated at or after this datetime.
        updated_to: Include records updated at or before this datetime.
        is_confirmed: Filter confirmed ownership determinations.
        is_pending: Filter pending ownership determinations.
        is_final: Filter final ownership determinations.
        is_current: Filter confirmed determinations that have not expired.
        is_expired: Filter determinations whose validity date has passed.
        search: Search evidence references and determination reasons.
        select_related: Whether to select related bank-account verification,
            payment-method, and shared-verification records.
        ordering: Optional ordering fields. Defaults to the model ordering.

    Returns:
        QuerySet[BankAccountOwnershipVerification]: A lazy filtered queryset.
    """
    queryset = BankAccountOwnershipVerification.objects.all()

    if select_related:
        queryset = queryset.select_related(
            "bank_account_verification",
            "bank_account_verification__bank_account_payment_method",
            (
                "bank_account_verification__bank_account_payment_method"
                "__payment_method"
            ),
            "bank_account_verification__payment_method_verification",
        )

    if pk is not None:
        queryset = queryset.filter(pk=pk)

    if ids is not None:
        queryset = queryset.filter(pk__in=ids)

    if bank_account_verification_id is not None:
        queryset = queryset.filter(
            bank_account_verification_id=bank_account_verification_id
        )

    if bank_account_verification_ids is not None:
        queryset = queryset.filter(
            bank_account_verification_id__in=bank_account_verification_ids
        )

    if payment_method_id is not None:
        queryset = queryset.filter(
            (
                "bank_account_verification__bank_account_payment_method"
                "__payment_method_id"
            )=payment_method_id
        )

    if shared_verification_id is not None:
        queryset = queryset.filter(
            (
                "bank_account_verification__payment_method_verification_id"
            )=shared_verification_id
        )

    if ownership_type is not None:
        queryset = queryset.filter(ownership_type=ownership_type)

    if ownership_types is not None:
        queryset = queryset.filter(ownership_type__in=ownership_types)

    if ownership_result is not None:
        queryset = queryset.filter(ownership_result=ownership_result)

    if ownership_results is not None:
        queryset = queryset.filter(ownership_result__in=ownership_results)

    if evidence_type is not None:
        queryset = queryset.filter(evidence_type=evidence_type)

    if evidence_types is not None:
        queryset = queryset.filter(evidence_type__in=evidence_types)

    if min_ownership_percentage is not None:
        queryset = queryset.filter(
            ownership_percentage__gte=min_ownership_percentage
        )

    if max_ownership_percentage is not None:
        queryset = queryset.filter(
            ownership_percentage__lte=max_ownership_percentage
        )

    if has_ownership_percentage is True:
        queryset = queryset.filter(ownership_percentage__isnull=False)
    elif has_ownership_percentage is False:
        queryset = queryset.filter(ownership_percentage__isnull=True)

    if has_evidence is True:
        queryset = queryset.exclude(evidence_reference="")
    elif has_evidence is False:
        queryset = queryset.filter(evidence_reference="")

    if determined_from is not None:
        queryset = queryset.filter(determined_at__gte=determined_from)

    if determined_to is not None:
        queryset = queryset.filter(determined_at__lte=determined_to)

    if valid_until_from is not None:
        queryset = queryset.filter(valid_until__gte=valid_until_from)

    if valid_until_to is not None:
        queryset = queryset.filter(valid_until__lte=valid_until_to)

    if created_from is not None:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_to is not None:
        queryset = queryset.filter(created_at__lte=created_to)

    if updated_from is not None:
        queryset = queryset.filter(updated_at__gte=updated_from)

    if updated_to is not None:
        queryset = queryset.filter(updated_at__lte=updated_to)

    if is_confirmed is True:
        queryset = queryset.filter(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )
    elif is_confirmed is False:
        queryset = queryset.exclude(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )

    if is_pending is True:
        queryset = queryset.filter(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.PENDING
            )
        )
    elif is_pending is False:
        queryset = queryset.exclude(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.PENDING
            )
        )

    if is_final is True:
        queryset = queryset.filter(
            ownership_result__in=(
                BankAccountOwnershipVerification.FINAL_RESULTS
            )
        )
    elif is_final is False:
        queryset = queryset.exclude(
            ownership_result__in=(
                BankAccountOwnershipVerification.FINAL_RESULTS
            )
        )

    now = timezone.now()

    if is_current is True:
        queryset = queryset.filter(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        ).filter(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )
    elif is_current is False:
        queryset = queryset.exclude(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        ).exclude(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )

    if is_expired is True:
        queryset = queryset.filter(valid_until__lte=now)
    elif is_expired is False:
        queryset = queryset.filter(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(evidence_reference__icontains=search)
                | Q(determination_reason__icontains=search)
                | Q(bank_account_verification__bank_response_message__icontains=search)
                | Q(
                    bank_account_verification__bank_account_payment_method__bank__name__icontains=search
                )
            )

    if ordering is not None:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_bank_account_ownership_verification_by_id(
    verification_id,
    *,
    select_related=True,
):
    """
    Return one ownership verification by primary key, or None.
    """
    return get_bank_account_ownership_verification_queryset(
        pk=verification_id,
        select_related=select_related,
    ).first()


def get_bank_account_ownership_verification_by_bank_account_verification(
    bank_account_verification_id,
    *,
    select_related=True,
):
    """
    Return the ownership assessment for a bank-account verification, or None.
    """
    return get_bank_account_ownership_verification_queryset(
        bank_account_verification_id=bank_account_verification_id,
        select_related=select_related,
    ).first()


def get_bank_account_ownership_verification_by_payment_method(
    payment_method_id,
    *,
    select_related=True,
):
    """
    Return the ownership assessment associated with a canonical payment
    method, or None.
    """
    return get_bank_account_ownership_verification_queryset(
        payment_method_id=payment_method_id,
        select_related=select_related,
    ).first()


def get_bank_account_ownership_verification_by_shared_verification(
    shared_verification_id,
    *,
    select_related=True,
):
    """
    Return the ownership assessment associated with a shared verification
    record, or None.
    """
    return get_bank_account_ownership_verification_queryset(
        shared_verification_id=shared_verification_id,
        select_related=select_related,
    ).first()


def get_confirmed_bank_account_ownership_verifications(
    *,
    select_related=True,
):
    """
    Return all ownership assessments with a confirmed result.
    """
    return get_bank_account_ownership_verification_queryset(
        is_confirmed=True,
        select_related=select_related,
    )


def get_pending_bank_account_ownership_verifications(
    *,
    select_related=True,
):
    """
    Return all ownership assessments awaiting determination.
    """
    return get_bank_account_ownership_verification_queryset(
        is_pending=True,
        select_related=select_related,
    )


def get_final_bank_account_ownership_verifications(
    *,
    select_related=True,
):
    """
    Return all ownership assessments that have reached a final result.
    """
    return get_bank_account_ownership_verification_queryset(
        is_final=True,
        select_related=select_related,
    )


def get_current_bank_account_ownership_verifications(
    *,
    select_related=True,
):
    """
    Return confirmed ownership assessments that have not expired.
    """
    return get_bank_account_ownership_verification_queryset(
        is_current=True,
        select_related=select_related,
    )


def get_expired_bank_account_ownership_verifications(
    *,
    select_related=True,
):
    """
    Return ownership assessments whose validity date has passed.
    """
    return get_bank_account_ownership_verification_queryset(
        is_expired=True,
        select_related=select_related,
    )


def get_latest_bank_account_ownership_verification(
    *,
    bank_account_verification_id=None,
    payment_method_id=None,
    select_related=True,
):
    """
    Return the latest ownership assessment matching the supplied relationship
    filter, or None.

    Since the model has a one-to-one relationship with BankAccountVerification,
    a bank-account verification can have at most one ownership assessment.
    """
    queryset = get_bank_account_ownership_verification_queryset(
        bank_account_verification_id=bank_account_verification_id,
        payment_method_id=payment_method_id,
        select_related=select_related,
        ordering=("-created_at", "-pk"),
    )

    return queryset.first()


def count_bank_account_ownership_verifications(
    **filters,
) -> int:
    """
    Return the count of ownership assessments matching the supplied filters.

    Accepts the same keyword-only filters as the main queryset selector.
    """
    return get_bank_account_ownership_verification_queryset(
        **filters
    ).count()


def bank_account_ownership_verification_exists(
    **filters,
) -> bool:
    """
    Return whether an ownership assessment matching the supplied filters
    exists.

    Accepts the same keyword-only filters as the main queryset selector.
    """
    return get_bank_account_ownership_verification_queryset(
        **filters
    ).exists()