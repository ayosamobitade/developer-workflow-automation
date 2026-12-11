from uuid import UUID

from django.db.models import QuerySet

from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)


def get_bank_account_payment_method_queryset() -> QuerySet:
    """
    Return the base queryset for bank account payment methods.

    Related bank and canonical payment method data are loaded eagerly to
    prevent additional database queries when accessing the model's related
    objects and availability information.
    """
    return (
        BankAccountPaymentMethod.objects
        .select_related(
            "bank",
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__payment_method_type__category",
            "payment_method__provider",
        )
        .order_by("-created_at")
    )


def get_bank_account_payment_method(
    payment_method_id: UUID,
) -> BankAccountPaymentMethod | None:
    """
    Retrieve a bank account payment method by its canonical payment method ID.

    Args:
        payment_method_id: UUID of the associated PaymentMethod.

    Returns:
        The matching bank account payment method, or None if it does not exist.
    """
    return (
        get_bank_account_payment_method_queryset()
        .filter(payment_method_id=payment_method_id)
        .first()
    )


def get_bank_account_payment_method_by_id(
    bank_account_payment_method_id: UUID,
) -> BankAccountPaymentMethod | None:
    """
    Retrieve a bank account payment method by its own UUID.

    Args:
        bank_account_payment_method_id: UUID of the bank account payment
            method.

    Returns:
        The matching instance, or None if it does not exist.
    """
    return (
        get_bank_account_payment_method_queryset()
        .filter(pk=bank_account_payment_method_id)
        .first()
    )


def get_bank_account_payment_methods(
    *,
    bank_id: UUID | None = None,
    payment_method_id: UUID | None = None,
    is_available: bool | None = None,
    bank_is_active: bool | None = None,
    bank_is_verified: bool | None = None,
    payment_method_is_active: bool | None = None,
    payment_method_status: str | None = None,
    payment_method_verification_status: str | None = None,
) -> QuerySet:
    """
    Return bank account payment methods matching the supplied filters.

    Availability is evaluated using the same conditions as the related
    Bank.is_available and PaymentMethod.is_available properties.

    Args:
        bank_id: Restrict results to a particular bank.
        payment_method_id: Restrict results to a canonical payment method.
        is_available: Filter by the combined availability of the bank and
            canonical payment method.
        bank_is_active: Filter by the bank's active state.
        bank_is_verified: Filter by the bank's verification state.
        payment_method_is_active: Filter by the canonical payment method's
            active state.
        payment_method_status: Filter by the canonical payment method status.
        payment_method_verification_status: Filter by the canonical payment
            method verification status.

    Returns:
        An optimized queryset ordered by newest first.
    """
    queryset = get_bank_account_payment_method_queryset()

    if bank_id is not None:
        queryset = queryset.filter(bank_id=bank_id)

    if payment_method_id is not None:
        queryset = queryset.filter(payment_method_id=payment_method_id)

    if bank_is_active is not None:
        queryset = queryset.filter(bank__is_active=bank_is_active)

    if bank_is_verified is not None:
        queryset = queryset.filter(bank__is_verified=bank_is_verified)

    if payment_method_is_active is not None:
        queryset = queryset.filter(
            payment_method__is_active=payment_method_is_active,
        )

    if payment_method_status is not None:
        queryset = queryset.filter(
            payment_method__status=payment_method_status,
        )

    if payment_method_verification_status is not None:
        queryset = queryset.filter(
            payment_method__verification_status=(
                payment_method_verification_status
            ),
        )

    if is_available is True:
        queryset = queryset.filter(
            bank__is_active=True,
            bank__is_verified=True,
            payment_method__is_active=True,
            payment_method__status="ACTIVE",
            payment_method__verification_status__in=(
                "NOT_REQUIRED",
                "VERIFIED",
            ),
        )
    elif is_available is False:
        queryset = queryset.exclude(
            bank__is_active=True,
            bank__is_verified=True,
            payment_method__is_active=True,
            payment_method__status="ACTIVE",
            payment_method__verification_status__in=(
                "NOT_REQUIRED",
                "VERIFIED",
            ),
        )

    return queryset


def get_bank_account_payment_methods_for_bank(
    bank_id: UUID,
) -> QuerySet:
    """
    Return all bank account payment methods associated with a bank.
    """
    return get_bank_account_payment_methods(bank_id=bank_id)


def get_bank_account_payment_methods_for_payment_method_type(
    payment_method_type_id: UUID,
) -> QuerySet:
    """
    Return bank account payment methods belonging to a payment method type.
    """
    return (
        get_bank_account_payment_method_queryset()
        .filter(
            payment_method__payment_method_type_id=payment_method_type_id,
        )
    )


def get_available_bank_account_payment_methods(
    *,
    bank_id: UUID | None = None,
) -> QuerySet:
    """
    Return bank account payment methods whose bank and payment method
    are both available.
    """
    return get_bank_account_payment_methods(
        bank_id=bank_id,
        is_available=True,
    )


def get_unavailable_bank_account_payment_methods(
    *,
    bank_id: UUID | None = None,
) -> QuerySet:
    """
    Return bank account payment methods whose bank or payment method
    is unavailable.
    """
    return get_bank_account_payment_methods(
        bank_id=bank_id,
        is_available=False,
    )


def bank_account_payment_method_exists(
    payment_method_id: UUID,
) -> bool:
    """
    Check whether a canonical payment method has a bank account association.
    """
    return BankAccountPaymentMethod.objects.filter(
        payment_method_id=payment_method_id,
    ).exists()