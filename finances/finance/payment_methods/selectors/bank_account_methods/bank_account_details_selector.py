from datetime import date, datetime
from typing import Optional
from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.bank_account_methods.bank_account_details import (
    BankAccountDetails,
)


DEFAULT_ORDERING = ("-created_at", "-id")

ALLOWED_ORDERING_FIELDS = {
    "account_holder_name",
    "account_type",
    "currency_code",
    "created_at",
    "updated_at",
    "branch_name",
    "business_name",
}


def get_bank_account_details_queryset(
    *,
    bank_account_payment_method_id: Optional[UUID] = None,
    bank_id: Optional[UUID] = None,
    payment_method_id: Optional[UUID] = None,
    account_type: Optional[str] = None,
    currency_code: Optional[str] = None,
    is_business_account: Optional[bool] = None,
    business_name: Optional[str] = None,
    account_holder_name: Optional[str] = None,
    account_number_fingerprint: Optional[str] = None,
    account_number_last4: Optional[str] = None,
    branch_name: Optional[str] = None,
    branch_code: Optional[str] = None,
    search: Optional[str] = None,
    created_after: Optional[date | datetime] = None,
    created_before: Optional[date | datetime] = None,
    updated_after: Optional[date | datetime] = None,
    updated_before: Optional[date | datetime] = None,
    metadata_filters: Optional[dict] = None,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Return bank account details with their frequently accessed relations loaded.

    Filters are optional and are combined with AND semantics. The search
    parameter performs a case-insensitive partial match across account holder,
    business, and branch names.

    Account-number fingerprints are intended for exact matching only. The
    encrypted account number is deliberately excluded from filtering and
    search operations.

    The result is ordered newest-first by default.
    """
    queryset = (
        BankAccountDetails.objects.select_related(
            "bank_account_payment_method",
            "bank_account_payment_method__bank",
            "bank_account_payment_method__payment_method",
        )
    )

    if bank_account_payment_method_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method_id=bank_account_payment_method_id
        )

    if bank_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method__bank_id=bank_id
        )

    if payment_method_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method__payment_method_id=payment_method_id
        )

    if account_type:
        queryset = queryset.filter(account_type=account_type)

    if currency_code:
        queryset = queryset.filter(currency_code=currency_code.strip().upper())

    if is_business_account is not None:
        queryset = queryset.filter(
            is_business_account=is_business_account
        )

    if business_name:
        queryset = queryset.filter(
            business_name__icontains=business_name.strip()
        )

    if account_holder_name:
        queryset = queryset.filter(
            account_holder_name__icontains=account_holder_name.strip()
        )

    if account_number_fingerprint:
        queryset = queryset.filter(
            account_number_fingerprint=account_number_fingerprint.strip().lower()
        )

    if account_number_last4:
        queryset = queryset.filter(
            account_number_last4=account_number_last4.strip()
        )

    if branch_name:
        queryset = queryset.filter(
            branch_name__icontains=branch_name.strip()
        )

    if branch_code:
        queryset = queryset.filter(
            branch_code__iexact=branch_code.strip()
        )

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(account_holder_name__icontains=search_term)
                | Q(business_name__icontains=search_term)
                | Q(branch_name__icontains=search_term)
                | Q(branch_code__icontains=search_term)
                | Q(account_number_last4__icontains=search_term)
            )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if metadata_filters:
        for key, value in metadata_filters.items():
            queryset = queryset.filter(
                **{f"metadata__{key}": value}
            )

    if ordering is None:
        ordering_fields = DEFAULT_ORDERING
    elif isinstance(ordering, str):
        ordering_fields = (ordering,)
    else:
        ordering_fields = tuple(ordering)

    validated_ordering = []

    for field in ordering_fields:
        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in ALLOWED_ORDERING_FIELDS:
            raise ValueError(
                f"Unsupported bank account details ordering field: {field}"
            )

        validated_ordering.append(
            f"-{field_name}" if descending else field_name
        )

    if validated_ordering:
        queryset = queryset.order_by(*validated_ordering)

    if limit is not None:
        if limit < 0:
            raise ValueError("The queryset limit cannot be negative.")

        queryset = queryset[:limit]

    return queryset


def get_bank_account_details_by_id(
    details_id: UUID,
) -> Optional[BankAccountDetails]:
    """
    Retrieve a bank account details record by its primary key.

    Returns None when no matching record exists.
    """
    return (
        get_bank_account_details_queryset()
        .filter(pk=details_id)
        .first()
    )


def get_bank_account_details_by_fingerprint(
    fingerprint: str,
) -> Optional[BankAccountDetails]:
    """
    Retrieve account details using an exact account-number fingerprint.

    Fingerprints must be generated by the application's approved
    fingerprinting service using its separately managed HMAC secret.
    """
    if not fingerprint:
        return None

    return (
        get_bank_account_details_queryset(
            account_number_fingerprint=fingerprint,
        )
        .first()
    )


def get_bank_account_details_by_payment_method_id(
    payment_method_id: UUID,
) -> Optional[BankAccountDetails]:
    """
    Retrieve account details associated with a canonical payment method.
    """
    return (
        get_bank_account_details_queryset(
            payment_method_id=payment_method_id,
        )
        .first()
    )


def get_bank_account_details_by_bank_account_payment_method_id(
    bank_account_payment_method_id: UUID,
) -> Optional[BankAccountDetails]:
    """
    Retrieve account details associated with a bank account payment method.
    """
    return (
        get_bank_account_details_queryset(
            bank_account_payment_method_id=bank_account_payment_method_id,
        )
        .first()
    )


def get_bank_account_details_by_bank_id(
    bank_id: UUID,
    *,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve account details associated with a specific bank.
    """
    return get_bank_account_details_queryset(
        bank_id=bank_id,
        limit=limit,
    )


def get_business_bank_account_details(
    *,
    currency_code: Optional[str] = None,
    bank_id: Optional[UUID] = None,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve business bank account details with optional bank and currency
    filters.
    """
    return get_bank_account_details_queryset(
        is_business_account=True,
        currency_code=currency_code,
        bank_id=bank_id,
        ordering=ordering,
        limit=limit,
    )


def get_personal_bank_account_details(
    *,
    currency_code: Optional[str] = None,
    bank_id: Optional[UUID] = None,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve personal bank account details with optional bank and currency
    filters.
    """
    return get_bank_account_details_queryset(
        is_business_account=False,
        currency_code=currency_code,
        bank_id=bank_id,
        ordering=ordering,
        limit=limit,
    )


def get_bank_account_details_by_account_type(
    account_type: str,
    *,
    currency_code: Optional[str] = None,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve bank account details filtered by account type.
    """
    return get_bank_account_details_queryset(
        account_type=account_type,
        currency_code=currency_code,
        ordering=ordering,
        limit=limit,
    )


def get_bank_account_details_by_currency(
    currency_code: str,
    *,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve bank account details using an ISO 4217 currency code.
    """
    if not currency_code or len(currency_code.strip()) != 3:
        return BankAccountDetails.objects.none()

    return get_bank_account_details_queryset(
        currency_code=currency_code,
        ordering=ordering,
        limit=limit,
    )


def get_available_bank_account_details(
    *,
    bank_id: Optional[UUID] = None,
    currency_code: Optional[str] = None,
    account_type: Optional[str] = None,
    is_business_account: Optional[bool] = None,
    ordering: Optional[str | tuple[str, ...] | list[str]] = None,
    limit: Optional[int] = None,
) -> QuerySet[BankAccountDetails]:
    """
    Retrieve bank account details whose associated bank account payment
    method reports itself as available.

    Availability is determined by the related payment-method and bank
    state through BankAccountPaymentMethod.is_available and is not
    duplicated as a local database field.
    """
    queryset = get_bank_account_details_queryset(
        bank_id=bank_id,
        currency_code=currency_code,
        account_type=account_type,
        is_business_account=is_business_account,
        ordering=ordering,
        limit=limit,
    )

    return queryset.filter(
        bank_account_payment_method__bank__is_active=True,
        bank_account_payment_method__bank__is_verified=True,
        bank_account_payment_method__payment_method__is_active=True,
        bank_account_payment_method__payment_method__status="ACTIVE",
    )


def get_bank_account_details_count(
    **filters,
) -> int:
    """
    Return the count of bank account details matching the supplied filters.

    Ordering and result limits are intentionally excluded from count queries.
    """
    filters.pop("ordering", None)
    filters.pop("limit", None)

    return get_bank_account_details_queryset(**filters).count()


def bank_account_details_exists(
    *,
    bank_account_payment_method_id: Optional[UUID] = None,
    account_number_fingerprint: Optional[str] = None,
    exclude_id: Optional[UUID] = None,
) -> bool:
    """
    Check whether account details exist for the supplied relationship or
    fingerprint.

    The fingerprint lookup is exact and does not expose encrypted account
    number data.
    """
    queryset = BankAccountDetails.objects.all()

    if bank_account_payment_method_id is not None:
        queryset = queryset.filter(
            bank_account_payment_method_id=bank_account_payment_method_id
        )

    if account_number_fingerprint:
        queryset = queryset.filter(
            account_number_fingerprint=account_number_fingerprint.strip().lower()
        )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()