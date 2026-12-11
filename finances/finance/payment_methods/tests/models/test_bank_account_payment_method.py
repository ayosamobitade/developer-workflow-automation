import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError

from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
    BankFactory,
    PaymentMethodCategoryFactory,
    PaymentMethodFactory,
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestBankAccountPaymentMethodFactory:
    def test_factory_creates_persisted_instance(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.pk is not None
        assert isinstance(instance.pk, uuid.UUID)
        assert BankAccountPaymentMethod.objects.filter(pk=instance.pk).exists()

    def test_factory_creates_required_relationships(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.payment_method_id is not None
        assert instance.bank_id is not None
        assert instance.payment_method.payment_method_type is not None
        assert "BANK" in (
            instance.payment_method.payment_method_type.category.code.upper()
        )

    def test_factory_creates_available_related_objects(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.bank.is_available is True
        assert instance.payment_method.is_available is True
        assert instance.is_available is True


class TestBankAccountPaymentMethodModel:
    def test_creates_instance_with_uuid_primary_key(self):
        instance = BankAccountPaymentMethodFactory()

        assert isinstance(instance.pk, uuid.UUID)

    def test_persists_payment_method_and_bank_relationships(self):
        instance = BankAccountPaymentMethodFactory()

        instance.refresh_from_db()

        assert instance.payment_method_id is not None
        assert instance.bank_id is not None
        assert instance.payment_method.bank_account_method == instance

    def test_payment_method_relationship_is_one_to_one(self):
        instance = BankAccountPaymentMethodFactory()

        with pytest.raises(ValidationError):
            BankAccountPaymentMethodFactory(
                payment_method=instance.payment_method,
            )

    def test_bank_relationship_allows_multiple_payment_methods(self):
        bank = BankFactory()

        first = BankAccountPaymentMethodFactory(bank=bank)
        second = BankAccountPaymentMethodFactory(bank=bank)

        assert first.bank_id == second.bank_id
        assert first.pk != second.pk
        assert bank.bank_account_payment_methods.count() == 2

    def test_created_at_is_populated_on_creation(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.created_at is not None

    def test_updated_at_is_populated_on_creation(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.updated_at is not None

    def test_updated_at_changes_when_instance_is_saved(self):
        instance = BankAccountPaymentMethodFactory()
        original_updated_at = instance.updated_at

        instance.bank = BankFactory()
        instance.save()
        instance.refresh_from_db()

        assert instance.updated_at >= original_updated_at

    def test_clean_accepts_bank_payment_category(self):
        instance = BankAccountPaymentMethodFactory()

        instance.full_clean()

    def test_clean_accepts_bank_payment_type_when_category_is_not_bank(self):
        category = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Bank Transfer",
            code="bank_transfer",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=method_type,
        )
        instance = BankAccountPaymentMethodFactory(
            payment_method=payment_method,
        )

        instance.full_clean()

    def test_clean_accepts_category_name_containing_bank(self):
        category = PaymentMethodCategoryFactory(
            name="Banking",
            code="financial_services",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Account",
            code="account",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=method_type,
        )
        instance = BankAccountPaymentMethodFactory(
            payment_method=payment_method,
        )

        instance.full_clean()

    def test_clean_rejects_non_bank_payment_method_type(self):
        category = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Digital Wallet",
            code="digital_wallet",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=method_type,
        )
        instance = BankAccountPaymentMethodFactory.build(
            payment_method=payment_method,
        )

        with pytest.raises(ValidationError) as exc_info:
            instance.full_clean()

        assert "payment_method" in exc_info.value.message_dict
        assert (
            "The selected payment method type must represent a bank account."
            in exc_info.value.message_dict["payment_method"]
        )

    def test_clean_rejects_inactive_bank(self):
        bank = BankFactory(is_active=False)
        instance = BankAccountPaymentMethodFactory.build(bank=bank)

        with pytest.raises(ValidationError) as exc_info:
            instance.full_clean()

        assert "bank" in exc_info.value.message_dict
        assert (
            "An inactive bank cannot be assigned to a bank account "
            "payment method."
            in exc_info.value.message_dict["bank"]
        )

    def test_clean_reports_both_invalid_relationships(self):
        category = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Digital Wallet",
            code="digital_wallet",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=method_type,
        )
        bank = BankFactory(is_active=False)
        instance = BankAccountPaymentMethodFactory.build(
            payment_method=payment_method,
            bank=bank,
        )

        with pytest.raises(ValidationError) as exc_info:
            instance.full_clean()

        assert set(exc_info.value.message_dict) == {
            "payment_method",
            "bank",
        }

    def test_save_runs_model_validation(self):
        category = PaymentMethodCategoryFactory(
            name="Alternative Payments",
            code="alternative_payments",
        )
        method_type = PaymentMethodTypeFactory(
            category=category,
            name="Digital Wallet",
            code="digital_wallet",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=method_type,
        )
        instance = BankAccountPaymentMethodFactory.build(
            payment_method=payment_method,
        )

        with pytest.raises(ValidationError) as exc_info:
            instance.save()

        assert "payment_method" in exc_info.value.message_dict
        assert instance.pk is not None
        assert not BankAccountPaymentMethod.objects.filter(
            payment_method=payment_method,
        ).exists()

    def test_save_rejects_inactive_bank(self):
        bank = BankFactory(is_active=False)
        instance = BankAccountPaymentMethodFactory.build(bank=bank)

        with pytest.raises(ValidationError) as exc_info:
            instance.save()

        assert "bank" in exc_info.value.message_dict
        assert not BankAccountPaymentMethod.objects.filter(
            bank=bank,
        ).exists()

    def test_is_available_when_bank_and_payment_method_are_available(self):
        instance = BankAccountPaymentMethodFactory()

        assert instance.bank.is_available is True
        assert instance.payment_method.is_available is True
        assert instance.is_available is True

    def test_is_unavailable_when_bank_is_inactive(self):
        instance = BankAccountPaymentMethodFactory()
        instance.bank.is_active = False

        assert instance.is_available is False

    def test_is_unavailable_when_bank_is_not_verified(self):
        instance = BankAccountPaymentMethodFactory()
        instance.bank.is_verified = False

        assert instance.is_available is False

    def test_is_unavailable_when_payment_method_is_inactive(self):
        instance = BankAccountPaymentMethodFactory()
        instance.payment_method.is_active = False

        assert instance.is_available is False

    def test_is_unavailable_when_payment_method_status_is_not_active(self):
        instance = BankAccountPaymentMethodFactory()
        instance.payment_method.status = (
            instance.payment_method.Status.PENDING
        )

        assert instance.is_available is False

    def test_is_unavailable_when_payment_method_verification_failed(self):
        instance = BankAccountPaymentMethodFactory()
        instance.payment_method.verification_status = (
            instance.payment_method.VerificationStatus.FAILED
        )

        assert instance.is_available is False

    def test_str_includes_payment_method_id_and_bank(self):
        instance = BankAccountPaymentMethodFactory()

        result = str(instance)

        assert str(instance.payment_method_id) in result
        assert str(instance.bank) in result
        assert result.startswith("Bank account payment method (")

    def test_model_metadata(self):
        instance = BankAccountPaymentMethodFactory()
        opts = instance._meta

        assert opts.db_table == "finance_bank_account_payment_methods"
        assert opts.verbose_name == "Bank Account Payment Method"
        assert opts.verbose_name_plural == "Bank Account Payment Methods"
        assert opts.ordering == ("-created_at",)

    def test_bank_and_created_at_index_exists(self):
        indexes = BankAccountPaymentMethod._meta.indexes

        assert any(
            index.name == "bapm_bank_created_idx"
            and index.fields == ["bank", "created_at"]
            for index in indexes
        )

    def test_payment_method_deletion_cascades_to_association(self):
        instance = BankAccountPaymentMethodFactory()
        payment_method = instance.payment_method
        instance_id = instance.pk

        payment_method.delete()

        assert not BankAccountPaymentMethod.objects.filter(
            pk=instance_id,
        ).exists()

    def test_bank_deletion_is_protected(self):
        instance = BankAccountPaymentMethodFactory()
        bank = instance.bank

        with pytest.raises(ProtectedError):
            bank.delete()

        assert BankAccountPaymentMethod.objects.filter(
            pk=instance.pk,
        ).exists()

    def test_ordering_is_newest_first(self):
        first = BankAccountPaymentMethodFactory()
        second = BankAccountPaymentMethodFactory()

        records = list(BankAccountPaymentMethod.objects.all())

        assert records[0].created_at >= records[1].created_at
        assert set(record.pk for record in records) == {
            first.pk,
            second.pk,
        }

    def test_database_enforces_one_to_one_uniqueness(self):
        instance = BankAccountPaymentMethodFactory()

        duplicate = BankAccountPaymentMethod(
            payment_method=instance.payment_method,
            bank=BankFactory(),
        )

        with pytest.raises(IntegrityError):
            duplicate.save(force_insert=True)