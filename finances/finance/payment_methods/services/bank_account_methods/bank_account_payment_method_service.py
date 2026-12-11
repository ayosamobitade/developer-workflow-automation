from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_payment_method_selector import (
    get_bank_account_payment_method,
    get_bank_account_payment_method_by_id,
    get_bank_account_payment_methods,
)


@transaction.atomic
def create_bank_account_payment_method(
    *,
    payment_method: PaymentMethod,
    bank: Bank,
) -> BankAccountPaymentMethod:
    """
    Associate a canonical payment method with a bank.

    The model's full_clean() validation is executed by save(), ensuring that
    only bank-related payment method types and active banks can be associated.

    Args:
        payment_method: Canonical payment method to associate.
        bank: Financial institution for the bank account instrument.

    Returns:
        The newly created bank account payment method.

    Raises:
        django.core.exceptions.ValidationError: If either relationship
            violates the model's validation rules.
        django.db.IntegrityError: If the payment method already has a
            bank account association or a database constraint is violated.
    """
    return BankAccountPaymentMethod.objects.create(
        payment_method=payment_method,
        bank=bank,
    )


@transaction.atomic
def update_bank_account_payment_method(
    bank_account_payment_method_id: UUID,
    *,
    bank: Bank | None = None,
) -> BankAccountPaymentMethod:
    """
    Update the bank associated with an existing bank account payment method.

    The canonical payment method relationship is intentionally immutable
    through this operation because it is a OneToOneField identifying the
    instrument represented by this association.

    Args:
        bank_account_payment_method_id: UUID of the association to update.
        bank: Replacement bank. If omitted, the association is unchanged.

    Returns:
        The updated bank account payment method.

    Raises:
        BankAccountPaymentMethod.DoesNotExist: If the association does not
            exist.
        django.core.exceptions.ValidationError: If the replacement bank
            violates model validation.
    """
    instance = (
        BankAccountPaymentMethod.objects
        .select_for_update()
        .get(pk=bank_account_payment_method_id)
    )

    if bank is not None:
        instance.bank = bank
        instance.save(update_fields=["bank", "updated_at"])

    return instance


@transaction.atomic
def change_bank_account_payment_method_bank(
    bank_account_payment_method_id: UUID,
    bank: Bank,
) -> BankAccountPaymentMethod:
    """
    Change the financial institution associated with a bank account method.

    Args:
        bank_account_payment_method_id: UUID of the association to update.
        bank: New financial institution.

    Returns:
        The updated bank account payment method.

    Raises:
        BankAccountPaymentMethod.DoesNotExist: If the association does not
            exist.
        django.core.exceptions.ValidationError: If the new bank is inactive.
    """
    return update_bank_account_payment_method(
        bank_account_payment_method_id,
        bank=bank,
    )


@transaction.atomic
def delete_bank_account_payment_method(
    bank_account_payment_method_id: UUID,
) -> tuple[int, dict[str, int]]:
    """
    Delete a bank account payment method association.

    This operation deletes only the association. It does not delete the
    canonical PaymentMethod or the associated Bank.

    Args:
        bank_account_payment_method_id: UUID of the association to delete.

    Returns:
        Django's deletion result containing the number of deleted objects
        and per-model deletion counts.

    Raises:
        BankAccountPaymentMethod.DoesNotExist: If the association does not
            exist.
    """
    instance = (
        BankAccountPaymentMethod.objects
        .select_for_update()
        .get(pk=bank_account_payment_method_id)
    )
    return instance.delete()


def get_bank_account_payment_method_for_payment_method(
    payment_method_id: UUID,
) -> BankAccountPaymentMethod | None:
    """
    Retrieve the bank account association for a canonical payment method.

    Args:
        payment_method_id: UUID of the canonical PaymentMethod.

    Returns:
        The matching association, or None if no association exists.
    """
    return get_bank_account_payment_method(payment_method_id)


def get_bank_account_payment_method_by_identifier(
    bank_account_payment_method_id: UUID,
) -> BankAccountPaymentMethod | None:
    """
    Retrieve a bank account association by its own UUID.

    Args:
        bank_account_payment_method_id: UUID of the association.

    Returns:
        The matching association, or None if it does not exist.
    """
    return get_bank_account_payment_method_by_id(
        bank_account_payment_method_id,
    )


def list_bank_account_payment_methods(
    *,
    bank_id: UUID | None = None,
    payment_method_id: UUID | None = None,
    is_available: bool | None = None,
    bank_is_active: bool | None = None,
    bank_is_verified: bool | None = None,
    payment_method_is_active: bool | None = None,
    payment_method_status: str | None = None,
    payment_method_verification_status: str | None = None,
):
    """
    List bank account payment method associations using supported filters.

    The returned queryset uses the selector's eager-loading strategy.

    Args:
        bank_id: Optional bank UUID.
        payment_method_id: Optional canonical payment method UUID.
        is_available: Optional combined availability filter.
        bank_is_active: Optional bank active-state filter.
        bank_is_verified: Optional bank verification-state filter.
        payment_method_is_active: Optional payment method active-state filter.
        payment_method_status: Optional payment method status filter.
        payment_method_verification_status: Optional payment method
            verification-status filter.

    Returns:
        An optimized queryset of matching bank account payment methods.
    """
    return get_bank_account_payment_methods(
        bank_id=bank_id,
        payment_method_id=payment_method_id,
        is_available=is_available,
        bank_is_active=bank_is_active,
        bank_is_verified=bank_is_verified,
        payment_method_is_active=payment_method_is_active,
        payment_method_status=payment_method_status,
        payment_method_verification_status=(
            payment_method_verification_status
        ),
    )


@transaction.atomic
def get_or_create_bank_account_payment_method(
    *,
    payment_method: PaymentMethod,
    bank: Bank,
) -> tuple[BankAccountPaymentMethod, bool]:
    """
    Retrieve an existing association or create one for a payment method.

    The payment method's OneToOne relationship guarantees that at most one
    association can exist for it. The operation is atomic so that creation
    and lookup occur within one database transaction.

    Args:
        payment_method: Canonical payment method to associate.
        bank: Financial institution for the bank account instrument.

    Returns:
        A tuple containing the association and a boolean indicating whether
        it was created.

    Raises:
        django.core.exceptions.ValidationError: If a new association fails
            model validation.
        django.db.IntegrityError: If a concurrent operation creates the
            association after the initial lookup.
    """
    existing = (
        BankAccountPaymentMethod.objects
        .select_for_update()
        .filter(payment_method=payment_method)
        .first()
    )

    if existing is not None:
        return existing, False

    instance = BankAccountPaymentMethod(
        payment_method=payment_method,
        bank=bank,
    )
    instance.save()

    return instance, True


def bank_account_payment_method_is_available(
    payment_method_id: UUID,
) -> bool:
    """
    Determine whether a canonical payment method's bank account association
    exists and is available.

    Args:
        payment_method_id: UUID of the canonical PaymentMethod.

    Returns:
        True if an association exists and both its bank and payment method
        are available; otherwise False.
    """
    instance = get_bank_account_payment_method(payment_method_id)

    return instance.is_available if instance is not None else False


def bank_account_payment_method_exists(
    payment_method_id: UUID,
) -> bool:
    """
    Check whether a canonical payment method has a bank account association.

    Args:
        payment_method_id: UUID of the canonical PaymentMethod.

    Returns:
        True if the association exists; otherwise False.
    """
    return BankAccountPaymentMethod.objects.filter(
        payment_method_id=payment_method_id,
    ).exists()