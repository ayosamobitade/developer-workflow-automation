import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)
from core.finance.payment_methods.services.bank_account_methods.bank_account_payment_method_service import (
    bank_account_payment_method_exists,
    bank_account_payment_method_is_available,
    change_bank_account_payment_method_bank,
    create_bank_account_payment_method,
    delete_bank_account_payment_method,
    get_bank_account_payment_method_by_identifier,
    get_bank_account_payment_method_for_payment_method,
    get_or_create_bank_account_payment_method,
    list_bank_account_payment_methods,
    update_bank_account_payment_method,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
    BankFactory,
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


class TestCreateBankAccountPaymentMethod:
    def test_creates_bank_account_payment_method(self):
        payment_method = PaymentMethodFactory()
        bank = BankFactory(is_active=True)

        result = create_bank_account_payment_method(
            payment_method=payment_method,
            bank=bank,
        )

        assert isinstance(result, BankAccountPaymentMethod)
        assert result.pk is not None
        assert result.payment_method == payment_method
        assert result.bank == bank
        assert BankAccountPaymentMethod.objects.filter(pk=result.pk).exists()

    def test_creates_association_with_expected_relationships(self):
        payment_method = PaymentMethodFactory()
        bank = BankFactory(is_active=True)

        result = create_bank_account_payment_method(
            payment_method=payment_method,
            bank=bank,
        )

        assert result.payment_method_id == payment_method.pk
        assert result.bank_id == bank.pk
        assert payment_method.bank_account_method == result
        assert result in bank.bank_account_payment_methods.all()

    def test_rejects_inactive_bank(self):
        payment_method = PaymentMethodFactory()
        bank = BankFactory(is_active=False)

        with pytest.raises(ValidationError) as exc_info:
            create_bank_account_payment_method(
                payment_method=payment_method,
                bank=bank,
            )

        assert "bank" in exc_info.value.message_dict
        assert not BankAccountPaymentMethod.objects.filter(
            payment_method=payment_method,
        ).exists()

    def test_rejects_payment_method_already_associated(self):
        association = BankAccountPaymentMethodFactory()
        another_bank = BankFactory(is_active=True)

        with pytest.raises(ValidationError):
            create_bank_account_payment_method(
                payment_method=association.payment_method,
                bank=another_bank,
            )

        assert BankAccountPaymentMethod.objects.filter(
            payment_method=association.payment_method,
        ).count() == 1


class TestUpdateBankAccountPaymentMethod:
    def test_updates_associated_bank(self):
        association = BankAccountPaymentMethodFactory()
        replacement_bank = BankFactory(is_active=True)

        result = update_bank_account_payment_method(
            association.pk,
            bank=replacement_bank,
        )

        association.refresh_from_db()

        assert result.pk == association.pk
        assert result.bank_id == replacement_bank.pk
        assert association.bank_id == replacement_bank.pk

    def test_preserves_bank_when_no_replacement_is_supplied(self):
        association = BankAccountPaymentMethodFactory()
        original_bank_id = association.bank_id

        result = update_bank_account_payment_method(association.pk)

        association.refresh_from_db()

        assert result.pk == association.pk
        assert result.bank_id == original_bank_id
        assert association.bank_id == original_bank_id

    def test_does_not_change_canonical_payment_method(self):
        association = BankAccountPaymentMethodFactory()
        payment_method_id = association.payment_method_id
        replacement_bank = BankFactory(is_active=True)

        result = update_bank_account_payment_method(
            association.pk,
            bank=replacement_bank,
        )

        assert result.payment_method_id == payment_method_id

    def test_rejects_inactive_replacement_bank(self):
        association = BankAccountPaymentMethodFactory()
        inactive_bank = BankFactory(is_active=False)
        original_bank_id = association.bank_id

        with pytest.raises(ValidationError) as exc_info:
            update_bank_account_payment_method(
                association.pk,
                bank=inactive_bank,
            )

        assert "bank" in exc_info.value.message_dict

        association.refresh_from_db()
        assert association.bank_id == original_bank_id

    def test_raises_does_not_exist_for_unknown_identifier(self):
        unknown_id = BankAccountPaymentMethodFactory.build().pk

        with pytest.raises(BankAccountPaymentMethod.DoesNotExist):
            update_bank_account_payment_method(unknown_id)

    def test_updates_timestamp_when_bank_changes(self):
        association = BankAccountPaymentMethodFactory()
        replacement_bank = BankFactory(is_active=True)
        original_updated_at = association.updated_at

        result = update_bank_account_payment_method(
            association.pk,
            bank=replacement_bank,
        )

        assert result.updated_at >= original_updated_at


class TestChangeBankAccountPaymentMethodBank:
    def test_changes_bank(self):
        association = BankAccountPaymentMethodFactory()
        replacement_bank = BankFactory(is_active=True)

        result = change_bank_account_payment_method_bank(
            association.pk,
            replacement_bank,
        )

        association.refresh_from_db()

        assert result.pk == association.pk
        assert association.bank_id == replacement_bank.pk

    def test_rejects_inactive_bank(self):
        association = BankAccountPaymentMethodFactory()
        inactive_bank = BankFactory(is_active=False)
        original_bank_id = association.bank_id

        with pytest.raises(ValidationError):
            change_bank_account_payment_method_bank(
                association.pk,
                inactive_bank,
            )

        association.refresh_from_db()
        assert association.bank_id == original_bank_id

    def test_raises_does_not_exist_for_unknown_association(self):
        unknown_id = BankAccountPaymentMethodFactory.build().pk
        bank = BankFactory(is_active=True)

        with pytest.raises(BankAccountPaymentMethod.DoesNotExist):
            change_bank_account_payment_method_bank(
                unknown_id,
                bank,
            )


class TestDeleteBankAccountPaymentMethod:
    def test_deletes_association(self):
        association = BankAccountPaymentMethodFactory()
        association_id = association.pk

        deleted_count, deleted_objects = delete_bank_account_payment_method(
            association_id,
        )

        assert deleted_count == 1
        assert not BankAccountPaymentMethod.objects.filter(
            pk=association_id,
        ).exists()
        assert deleted_objects

    def test_does_not_delete_canonical_payment_method(self):
        association = BankAccountPaymentMethodFactory()
        payment_method = association.payment_method

        delete_bank_account_payment_method(association.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method.pk,
        ).exists()

    def test_does_not_delete_associated_bank(self):
        association = BankAccountPaymentMethodFactory()
        bank = association.bank

        delete_bank_account_payment_method(association.pk)

        assert bank.__class__.objects.filter(pk=bank.pk).exists()

    def test_raises_does_not_exist_for_unknown_association(self):
        unknown_id = BankAccountPaymentMethodFactory.build().pk

        with pytest.raises(BankAccountPaymentMethod.DoesNotExist):
            delete_bank_account_payment_method(unknown_id)


class TestGetBankAccountPaymentMethodForPaymentMethod:
    def test_returns_association_for_payment_method(self):
        association = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method_for_payment_method(
            association.payment_method_id,
        )

        assert result == association

    def test_returns_none_when_association_does_not_exist(self):
        payment_method = PaymentMethodFactory()

        result = get_bank_account_payment_method_for_payment_method(
            payment_method.pk,
        )

        assert result is None


class TestGetBankAccountPaymentMethodByIdentifier:
    def test_returns_association_by_its_identifier(self):
        association = BankAccountPaymentMethodFactory()

        result = get_bank_account_payment_method_by_identifier(
            association.pk,
        )

        assert result == association

    def test_returns_none_for_unknown_identifier(self):
        unknown_id = BankAccountPaymentMethodFactory.build().pk

        result = get_bank_account_payment_method_by_identifier(unknown_id)

        assert result is None


class TestListBankAccountPaymentMethods:
    def test_returns_all_associations(self):
        associations = BankAccountPaymentMethodFactory.create_batch(3)

        result = list_bank_account_payment_methods()

        assert result.count() == 3
        assert set(result) == set(associations)

    def test_returns_queryset(self):
        BankAccountPaymentMethodFactory()

        result = list_bank_account_payment_methods()

        assert hasattr(result, "filter")
        assert hasattr(result, "order_by")

    def test_filters_by_bank(self):
        target = BankAccountPaymentMethodFactory()
        BankAccountPaymentMethodFactory()

        result = list_bank_account_payment_methods(
            bank_id=target.bank_id,
        )

        assert list(result) == [target]

    def test_filters_by_payment_method(self):
        target = BankAccountPaymentMethodFactory()
        BankAccountPaymentMethodFactory()

        result = list_bank_account_payment_methods(
            payment_method_id=target.payment_method_id,
        )

        assert list(result) == [target]

    def test_filters_by_bank_active_state(self):
        active_association = BankAccountPaymentMethodFactory()
        inactive_bank_association = BankAccountPaymentMethodFactory()

        inactive_bank_association.bank.is_active = False
        inactive_bank_association.bank.save(update_fields=["is_active"])

        active_results = list(
            list_bank_account_payment_methods(bank_is_active=True)
        )
        inactive_results = list(
            list_bank_account_payment_methods(bank_is_active=False)
        )

        assert active_association in active_results
        assert inactive_bank_association not in active_results
        assert inactive_bank_association in inactive_results

    def test_filters_by_bank_verification_state(self):
        verified_association = BankAccountPaymentMethodFactory()
        unverified_association = BankAccountPaymentMethodFactory()

        verified_association.bank.is_verified = True
        verified_association.bank.save(update_fields=["is_verified"])

        unverified_association.bank.is_verified = False
        unverified_association.bank.save(update_fields=["is_verified"])

        verified_results = list(
            list_bank_account_payment_methods(bank_is_verified=True)
        )
        unverified_results = list(
            list_bank_account_payment_methods(bank_is_verified=False)
        )

        assert verified_association in verified_results
        assert unverified_association not in verified_results
        assert unverified_association in unverified_results

    def test_filters_by_payment_method_active_state(self):
        active_association = BankAccountPaymentMethodFactory()
        inactive_association = BankAccountPaymentMethodFactory()

        inactive_association.payment_method.is_active = False
        inactive_association.payment_method.status = "INACTIVE"
        inactive_association.payment_method.save(
            update_fields=["is_active", "status"],
        )

        active_results = list(
            list_bank_account_payment_methods(
                payment_method_is_active=True,
            )
        )
        inactive_results = list(
            list_bank_account_payment_methods(
                payment_method_is_active=False,
            )
        )

        assert active_association in active_results
        assert inactive_association not in active_results
        assert inactive_association in inactive_results

    def test_filters_by_payment_method_status(self):
        active_association = BankAccountPaymentMethodFactory()
        pending_association = BankAccountPaymentMethodFactory()

        pending_association.payment_method.status = "PENDING"
        pending_association.payment_method.save(update_fields=["status"])

        active_results = list(
            list_bank_account_payment_methods(
                payment_method_status="ACTIVE",
            )
        )
        pending_results = list(
            list_bank_account_payment_methods(
                payment_method_status="PENDING",
            )
        )

        assert active_association in active_results
        assert pending_association not in active_results
        assert pending_association in pending_results

    def test_filters_by_payment_method_verification_status(self):
        verified_association = BankAccountPaymentMethodFactory()
        pending_association = BankAccountPaymentMethodFactory()

        verified_association.payment_method.verification_status = "VERIFIED"
        verified_association.payment_method.is_verified = True
        verified_association.payment_method.save(
            update_fields=["verification_status", "is_verified"],
        )

        pending_association.payment_method.verification_status = "PENDING"
        pending_association.payment_method.is_verified = False
        pending_association.payment_method.save(
            update_fields=["verification_status", "is_verified"],
        )

        verified_results = list(
            list_bank_account_payment_methods(
                payment_method_verification_status="VERIFIED",
            )
        )
        pending_results = list(
            list_bank_account_payment_methods(
                payment_method_verification_status="PENDING",
            )
        )

        assert verified_association in verified_results
        assert pending_association not in verified_results
        assert pending_association in pending_results

    def test_filters_available_associations(self):
        available_association = BankAccountPaymentMethodFactory()
        unavailable_association = BankAccountPaymentMethodFactory()

        available_association.bank.is_active = True
        available_association.bank.is_verified = True
        available_association.bank.save(
            update_fields=["is_active", "is_verified"],
        )
        available_association.payment_method.is_active = True
        available_association.payment_method.status = "ACTIVE"
        available_association.payment_method.verification_status = (
            "NOT_REQUIRED"
        )
        available_association.payment_method.is_verified = False
        available_association.payment_method.save(
            update_fields=[
                "is_active",
                "status",
                "verification_status",
                "is_verified",
            ],
        )

        unavailable_association.bank.is_verified = False
        unavailable_association.bank.save(update_fields=["is_verified"])

        available_results = list(
            list_bank_account_payment_methods(is_available=True)
        )

        assert available_association in available_results
        assert unavailable_association not in available_results

    def test_filters_unavailable_associations(self):
        available_association = BankAccountPaymentMethodFactory()
        unavailable_association = BankAccountPaymentMethodFactory()

        available_association.bank.is_active = True
        available_association.bank.is_verified = True
        available_association.bank.save(
            update_fields=["is_active", "is_verified"],
        )
        available_association.payment_method.is_active = True
        available_association.payment_method.status = "ACTIVE"
        available_association.payment_method.verification_status = (
            "NOT_REQUIRED"
        )
        available_association.payment_method.is_verified = False
        available_association.payment_method.save(
            update_fields=[
                "is_active",
                "status",
                "verification_status",
                "is_verified",
            ],
        )

        unavailable_association.bank.is_verified = False
        unavailable_association.bank.save(update_fields=["is_verified"])

        unavailable_results = list(
            list_bank_account_payment_methods(is_available=False)
        )

        assert unavailable_association in unavailable_results
        assert available_association not in unavailable_results

    def test_combines_multiple_filters(self):
        target = BankAccountPaymentMethodFactory()
        BankAccountPaymentMethodFactory()

        result = list(
            list_bank_account_payment_methods(
                bank_id=target.bank_id,
                payment_method_id=target.payment_method_id,
            )
        )

        assert result == [target]

    def test_orders_results_newest_first(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()
        third = BankAccountPaymentMethodFactory()

        result = list(list_bank_account_payment_methods())

        assert result == sorted(
            [first, second, third],
            key=lambda item: item.created_at,
            reverse=True,
        )


class TestGetOrCreateBankAccountPaymentMethod:
    def test_creates_association_when_one_does_not_exist(self):
        payment_method = PaymentMethodFactory()
        bank = BankFactory(is_active=True)

        result, created = get_or_create_bank_account_payment_method(
            payment_method=payment_method,
            bank=bank,
        )

        assert created is True
        assert isinstance(result, BankAccountPaymentMethod)
        assert result.payment_method == payment_method
        assert result.bank == bank
        assert BankAccountPaymentMethod.objects.filter(
            payment_method=payment_method,
        ).count() == 1

    def test_returns_existing_association_without_creating_another(self):
        association = BankAccountPaymentMethodFactory()
        another_bank = BankFactory(is_active=True)

        result, created = get_or_create_bank_account_payment_method(
            payment_method=association.payment_method,
            bank=another_bank,
        )

        assert created is False
        assert result.pk == association.pk
        assert result.bank_id == association.bank_id
        assert BankAccountPaymentMethod.objects.filter(
            payment_method=association.payment_method,
        ).count() == 1

    def test_rejects_inactive_bank_when_creating(self):
        payment_method = PaymentMethodFactory()
        inactive_bank = BankFactory(is_active=False)

        with pytest.raises(ValidationError):
            get_or_create_bank_account_payment_method(
                payment_method=payment_method,
                bank=inactive_bank,
            )

        assert not BankAccountPaymentMethod.objects.filter(
            payment_method=payment_method,
        ).exists()

    def test_existing_association_is_returned_even_if_supplied_bank_is_inactive(
        self,
    ):
        association = BankAccountPaymentMethodFactory()
        inactive_bank = BankFactory(is_active=False)

        result, created = get_or_create_bank_account_payment_method(
            payment_method=association.payment_method,
            bank=inactive_bank,
        )

        assert created is False
        assert result.pk == association.pk
        assert result.bank_id == association.bank_id


class TestBankAccountPaymentMethodIsAvailable:
    def test_returns_false_when_association_does_not_exist(self):
        payment_method = PaymentMethodFactory()

        result = bank_account_payment_method_is_available(
            payment_method.pk,
        )

        assert result is False

    def test_returns_true_when_bank_and_payment_method_are_available(self):
        association = BankAccountPaymentMethodFactory()

        association.bank.is_active = True
        association.bank.is_verified = True
        association.bank.save(
            update_fields=["is_active", "is_verified"],
        )

        association.payment_method.is_active = True
        association.payment_method.status = "ACTIVE"
        association.payment_method.verification_status = "NOT_REQUIRED"
        association.payment_method.is_verified = False
        association.payment_method.save(
            update_fields=[
                "is_active",
                "status",
                "verification_status",
                "is_verified",
            ],
        )

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is True

    def test_returns_false_when_bank_is_inactive(self):
        association = BankAccountPaymentMethodFactory()

        association.bank.is_active = False
        association.bank.save(update_fields=["is_active"])

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is False

    def test_returns_false_when_bank_is_unverified(self):
        association = BankAccountPaymentMethodFactory()

        association.bank.is_verified = False
        association.bank.save(update_fields=["is_verified"])

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is False

    def test_returns_false_when_payment_method_is_inactive(self):
        association = BankAccountPaymentMethodFactory()

        association.payment_method.is_active = False
        association.payment_method.status = "INACTIVE"
        association.payment_method.save(
            update_fields=["is_active", "status"],
        )

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is False

    def test_returns_false_when_payment_method_is_not_active(self):
        association = BankAccountPaymentMethodFactory()

        association.payment_method.status = "PENDING"
        association.payment_method.save(update_fields=["status"])

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is False

    def test_returns_false_when_payment_method_verification_is_pending(self):
        association = BankAccountPaymentMethodFactory()

        association.payment_method.verification_status = "PENDING"
        association.payment_method.is_verified = False
        association.payment_method.save(
            update_fields=["verification_status", "is_verified"],
        )

        result = bank_account_payment_method_is_available(
            association.payment_method_id,
        )

        assert result is False


class TestBankAccountPaymentMethodExists:
    def test_returns_true_when_association_exists(self):
        association = BankAccountPaymentMethodFactory()

        result = bank_account_payment_method_exists(
            association.payment_method_id,
        )

        assert result is True

    def test_returns_false_when_association_does_not_exist(self):
        payment_method = PaymentMethodFactory()

        result = bank_account_payment_method_exists(payment_method.pk)

        assert result is False

    def test_returns_false_after_association_is_deleted(self):
        association = BankAccountPaymentMethodFactory()
        payment_method_id = association.payment_method_id

        delete_bank_account_payment_method(association.pk)

        assert bank_account_payment_method_exists(payment_method_id) is False