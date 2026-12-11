import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.virtual_account_payment_method_factory import (
    VirtualAccountPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


def _create_virtual_account(**overrides):
    return VirtualAccountPaymentMethodFactory(**overrides)


class TestVirtualAccountPaymentMethodCreation:
    def test_factory_creates_valid_virtual_account(self):
        account = _create_virtual_account()

        assert account.pk is not None
        assert isinstance(account.pk, uuid.UUID)
        assert account.payment_method_id is not None
        assert account.account_type == VirtualAccountPaymentMethod.AccountType.STATIC
        assert account.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert account.is_available is True
        assert account.is_reusable is True
        assert account.metadata == {}

    def test_model_can_be_created_with_minimum_required_fields(self):
        account = VirtualAccountPaymentMethod.objects.create(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
        )

        assert account.pk is not None
        assert account.account_type == VirtualAccountPaymentMethod.AccountType.STATIC
        assert account.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert account.metadata == {}

    def test_payment_method_relationship_is_one_to_one(self):
        payment_method = PaymentMethodFactory()

        account = _create_virtual_account(payment_method=payment_method)

        assert account.payment_method == payment_method
        assert payment_method.virtual_account_details == account

        with pytest.raises(ValidationError):
            VirtualAccountPaymentMethod.objects.create(
                payment_method=payment_method,
                account_number="9876543210",
                account_name="Jane Doe",
                bank_name="Zenith Bank",
            )

    def test_payment_method_is_required(self):
        account = VirtualAccountPaymentMethod(
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_payment_method_deletion_cascades_to_virtual_account(self):
        account = _create_virtual_account()
        payment_method = account.payment_method
        account_id = account.pk

        payment_method.delete()

        assert not VirtualAccountPaymentMethod.objects.filter(
            pk=account_id
        ).exists()

    def test_uuid_is_generated_automatically(self):
        account = _create_virtual_account()

        assert isinstance(account.pk, uuid.UUID)


class TestVirtualAccountPaymentMethodFields:
    def test_account_type_choices_are_available(self):
        assert VirtualAccountPaymentMethod.AccountType.STATIC == "STATIC"
        assert VirtualAccountPaymentMethod.AccountType.DYNAMIC == "DYNAMIC"
        assert VirtualAccountPaymentMethod.AccountType.RESERVED == "RESERVED"
        assert VirtualAccountPaymentMethod.AccountType.OTHER == "OTHER"

    def test_account_status_choices_are_available(self):
        assert VirtualAccountPaymentMethod.AccountStatus.PENDING == "PENDING"
        assert VirtualAccountPaymentMethod.AccountStatus.ACTIVE == "ACTIVE"
        assert VirtualAccountPaymentMethod.AccountStatus.INACTIVE == "INACTIVE"
        assert VirtualAccountPaymentMethod.AccountStatus.EXPIRED == "EXPIRED"
        assert VirtualAccountPaymentMethod.AccountStatus.CLOSED == "CLOSED"

    def test_default_values(self):
        account = VirtualAccountPaymentMethod.objects.create(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
        )

        assert account.account_type == VirtualAccountPaymentMethod.AccountType.STATIC
        assert account.status == VirtualAccountPaymentMethod.AccountStatus.PENDING
        assert account.is_available is True
        assert account.is_reusable is True
        assert account.expires_at is None
        assert account.instructions == ""
        assert account.metadata == {}

    def test_metadata_uses_independent_default_dictionary(self):
        first = _create_virtual_account()
        second = _create_virtual_account()

        first.metadata["source"] = "mobile_app"

        assert second.metadata == {}

    def test_created_at_and_updated_at_are_populated(self):
        account = _create_virtual_account()

        assert account.created_at is not None
        assert account.updated_at is not None
        assert account.updated_at >= account.created_at

    def test_updated_at_changes_when_record_is_saved(self):
        account = _create_virtual_account()
        original_updated_at = account.updated_at

        account.account_name = "Updated Account Name"
        account.save()

        account.refresh_from_db()

        assert account.updated_at >= original_updated_at
        assert account.account_name == "Updated Account Name"


class TestVirtualAccountPaymentMethodNormalization:
    def test_account_number_whitespace_is_removed(self):
        account = _create_virtual_account(account_number="  1234 5678 90  ")

        assert account.account_number == "1234567890"

    def test_country_code_is_normalized_to_uppercase(self):
        account = _create_virtual_account(country_code=" ng ")

        assert account.country_code == "NG"

    def test_currency_is_normalized_to_uppercase(self):
        account = _create_virtual_account(currency=" ngn ")

        assert account.currency == "NGN"

    def test_text_fields_are_stripped(self):
        account = _create_virtual_account(
            account_name="  John Doe  ",
            bank_name="  Access Bank  ",
            bank_code=" 044 ",
            provider_reference=" VA-REF-001 ",
            provider_name=" Provider One ",
            instructions="  Transfer to this account.  ",
        )

        assert account.account_name == "John Doe"
        assert account.bank_name == "Access Bank"
        assert account.bank_code == "044"
        assert account.provider_reference == "VA-REF-001"
        assert account.provider_name == "Provider One"
        assert account.instructions == "Transfer to this account."


class TestVirtualAccountPaymentMethodValidation:
    @pytest.mark.parametrize(
        "account_number",
        [
            "",
            "123",
            "1234 5678",
            "1234/5678",
            "1234.5678",
            "1234@5678",
            "A" * 35,
        ],
    )
    def test_invalid_account_number_is_rejected(self, account_number):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number=account_number,
            account_name="John Doe",
            bank_name="Access Bank",
        )

        with pytest.raises(ValidationError):
            account.save()

    @pytest.mark.parametrize(
        "account_number",
        [
            "1234",
            "1234567890",
            "12345678901234567890123456789012",
            "ABCD1234",
            "1234-5678",
        ],
    )
    def test_valid_account_number_is_accepted(self, account_number):
        account = _create_virtual_account(account_number=account_number)

        assert account.account_number == account_number

    @pytest.mark.parametrize(
        "country_code",
        [
            "N",
            "NGA",
            "12",
            "N1",
            "NG!",
        ],
    )
    def test_invalid_country_code_is_rejected(self, country_code):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            country_code=country_code,
        )

        with pytest.raises(ValidationError):
            account.save()

    @pytest.mark.parametrize(
        "currency",
        [
            "N",
            "NG",
            "NGNA",
            "12A",
            "N!N",
        ],
    )
    def test_invalid_currency_is_rejected(self, currency):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            currency=currency,
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_blank_country_code_is_allowed(self):
        account = _create_virtual_account(country_code="")

        assert account.country_code == ""

    def test_blank_currency_is_allowed(self):
        account = _create_virtual_account(currency="")

        assert account.currency == ""

    @pytest.mark.parametrize(
        "field,value",
        [
            ("account_name", "   "),
            ("bank_name", "   "),
        ],
    )
    def test_blank_required_text_fields_are_rejected(self, field, value):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
        )
        setattr(account, field, value)

        with pytest.raises(ValidationError):
            account.save()

    def test_non_dictionary_metadata_is_rejected(self):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_past_expiration_is_rejected_for_pending_account(self):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            expires_at=timezone.now() - timedelta(days=1),
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_past_expiration_is_allowed_for_expired_account(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert account.status == VirtualAccountPaymentMethod.AccountStatus.EXPIRED

    def test_past_expiration_is_allowed_for_closed_account(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.CLOSED,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert account.status == VirtualAccountPaymentMethod.AccountStatus.CLOSED

    def test_active_account_must_be_available(self):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=False,
        )

        with pytest.raises(ValidationError):
            account.save()

    @pytest.mark.parametrize(
        "status",
        [
            VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            VirtualAccountPaymentMethod.AccountStatus.CLOSED,
        ],
    )
    def test_unavailable_statuses_cannot_be_available(self, status):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            status=status,
            is_available=True,
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_expired_date_cannot_be_used_with_active_status(self):
        account = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            account_number="1234567890",
            account_name="John Doe",
            bank_name="Access Bank",
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            account.save()

    def test_future_expiration_is_allowed_for_active_account(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() + timedelta(days=30),
        )

        assert account.expires_at is not None


class TestVirtualAccountPaymentMethodConstraints:
    def test_duplicate_bank_code_and_account_number_are_rejected(self):
        first = _create_virtual_account(
            bank_code="044",
            account_number="1234567890",
        )

        duplicate = VirtualAccountPaymentMethod(
            payment_method=PaymentMethodFactory(),
            bank_code=first.bank_code,
            account_number=first.account_number,
            account_name="Jane Doe",
            bank_name="Access Bank",
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_same_account_number_with_different_bank_code_is_allowed(self):
        first = _create_virtual_account(
            bank_code="044",
            account_number="1234567890",
        )

        second = _create_virtual_account(
            bank_code="057",
            account_number=first.account_number,
        )

        assert first.account_number == second.account_number
        assert first.bank_code != second.bank_code

    def test_duplicate_account_number_without_bank_code_is_allowed(self):
        first = _create_virtual_account(
            bank_code="",
            account_number="1234567890",
        )

        second = _create_virtual_account(
            bank_code="",
            account_number=first.account_number,
        )

        assert first.account_number == second.account_number

    def test_database_unique_constraint_protects_bank_account_pair(self):
        first = _create_virtual_account(
            bank_code="044",
            account_number="1234567890",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                VirtualAccountPaymentMethod.objects.bulk_create(
                    [
                        VirtualAccountPaymentMethod(
                            payment_method=PaymentMethodFactory(),
                            bank_code=first.bank_code,
                            account_number=first.account_number,
                            account_name="Jane Doe",
                            bank_name="Access Bank",
                        )
                    ]
                )


class TestVirtualAccountPaymentMethodProperties:
    def test_masked_account_number_hides_all_but_last_four_characters(self):
        account = _create_virtual_account(account_number="1234567890")

        assert account.masked_account_number == "******7890"

    def test_masked_account_number_handles_four_character_account(self):
        account = _create_virtual_account(account_number="1234")

        assert account.masked_account_number == "****"

    def test_masked_account_number_handles_short_account_number(self):
        account = VirtualAccountPaymentMethod(
            account_number="123",
        )

        assert account.masked_account_number == "***"

    def test_masked_account_number_handles_empty_account_number(self):
        account = VirtualAccountPaymentMethod(account_number="")

        assert account.masked_account_number == ""

    def test_is_expired_is_false_for_non_expired_account(self):
        account = _create_virtual_account()

        assert account.is_expired is False

    def test_is_expired_is_true_for_expired_status(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            is_available=False,
            expires_at=None,
        )

        assert account.is_expired is True

    def test_is_expired_is_true_when_expiration_date_has_passed(self):
        account = VirtualAccountPaymentMethod(
            account_number="1234567890",
            status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert account.is_expired is True

    def test_has_instructions_is_true_when_instructions_exist(self):
        account = _create_virtual_account(
            instructions="Transfer to this account."
        )

        assert account.has_instructions is True

    def test_has_instructions_is_false_when_instructions_are_empty(self):
        account = _create_virtual_account(instructions="")

        assert account.has_instructions is False

    def test_is_usable_for_active_available_non_expired_account(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
        )

        assert account.is_usable is True

    def test_is_not_usable_when_pending(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.PENDING,
            is_available=True,
        )

        assert account.is_usable is False

    def test_is_not_usable_when_unavailable(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.INACTIVE,
            is_available=False,
        )

        assert account.is_usable is False

    def test_is_not_usable_when_expired(self):
        account = _create_virtual_account(
            status=VirtualAccountPaymentMethod.AccountStatus.EXPIRED,
            is_available=False,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert account.is_usable is False

    def test_is_not_usable_when_active_account_has_expired_by_date(self):
        account = VirtualAccountPaymentMethod(
            account_number="1234567890",
            status=VirtualAccountPaymentMethod.AccountStatus.ACTIVE,
            is_available=True,
            expires_at=timezone.now() - timedelta(days=1),
        )

        assert account.is_expired is True
        assert account.is_usable is False


class TestVirtualAccountPaymentMethodStringRepresentation:
    def test_string_representation_contains_bank_name(self):
        account = _create_virtual_account(bank_name="Access Bank")

        assert "Access Bank" in str(account)

    def test_string_representation_contains_masked_account_number(self):
        account = _create_virtual_account(account_number="1234567890")

        assert "******7890" in str(account)
        assert "1234567890" not in str(account)

    def test_string_representation_contains_payment_method_id(self):
        account = _create_virtual_account()

        assert str(account.payment_method_id) in str(account)


class TestVirtualAccountPaymentMethodQueryBehavior:
    def test_default_ordering_is_newest_first(self):
        older = _create_virtual_account()
        newer = _create_virtual_account()

        accounts = list(VirtualAccountPaymentMethod.objects.all())

        assert accounts.index(newer) < accounts.index(older)

    def test_account_can_be_retrieved_by_account_number(self):
        account = _create_virtual_account(account_number="1234567890")

        result = VirtualAccountPaymentMethod.objects.get(
            account_number="1234567890"
        )

        assert result == account

    def test_account_can_be_retrieved_by_payment_method(self):
        account = _create_virtual_account()

        result = VirtualAccountPaymentMethod.objects.get(
            payment_method=account.payment_method
        )

        assert result == account