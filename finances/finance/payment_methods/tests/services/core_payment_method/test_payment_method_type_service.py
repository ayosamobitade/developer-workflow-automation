import uuid
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.services.core_payment_method.payment_method_type_service import (
    activate_payment_method_type,
    bulk_update_payment_method_type_active_status,
    create_payment_method_type,
    deactivate_payment_method_type,
    delete_payment_method_type,
    get_or_create_payment_method_type,
    reorder_payment_method_types,
    set_payment_method_type_active_status,
    set_payment_method_type_display_order,
    update_payment_method_type,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestCreatePaymentMethodType:
    def test_creates_payment_method_type_with_required_fields(self):
        category = PaymentMethodCategoryFactory()

        payment_method_type = create_payment_method_type(
            category=category,
            name="Credit Card",
            code="credit_card",
        )

        assert isinstance(payment_method_type, PaymentMethodType)
        assert payment_method_type.pk is not None
        assert payment_method_type.category == category
        assert payment_method_type.name == "Credit Card"
        assert payment_method_type.code == "credit_card"
        assert payment_method_type.slug == (
            f"{category.code}-credit-card"
        )
        assert payment_method_type.display_name == "Credit Card"
        assert payment_method_type.description == ""
        assert payment_method_type.display_order == 0
        assert payment_method_type.is_active is True
        assert PaymentMethodType.objects.filter(
            pk=payment_method_type.pk
        ).exists()

    def test_creates_payment_method_type_with_all_optional_fields(self):
        category = PaymentMethodCategoryFactory()

        payment_method_type = create_payment_method_type(
            category=category,
            name="Mobile Money",
            code="mobile_money",
            slug="mobile-money-payments",
            display_name="Mobile Money Payments",
            description="Payments made through mobile money services.",
            display_order=5,
            is_active=False,
        )

        assert payment_method_type.slug == "mobile-money-payments"
        assert payment_method_type.display_name == "Mobile Money Payments"
        assert payment_method_type.description == (
            "Payments made through mobile money services."
        )
        assert payment_method_type.display_order == 5
        assert payment_method_type.is_active is False

    def test_generates_display_name_when_blank(self):
        category = PaymentMethodCategoryFactory()

        payment_method_type = create_payment_method_type(
            category=category,
            name="Bank Transfer",
            code="bank_transfer",
            display_name="",
        )

        assert payment_method_type.display_name == "Bank Transfer"

    def test_generates_unique_slug_when_base_slug_already_exists(self):
        category = PaymentMethodCategoryFactory()

        existing_type = PaymentMethodTypeFactory(
            category=category,
            code="bank_transfer",
            slug=f"{category.code}-bank-transfer",
        )

        payment_method_type = create_payment_method_type(
            category=category,
            name="Bank Transfer Alternative",
            code="bank_transfer_alternative",
        )

        assert payment_method_type.slug != existing_type.slug
        assert payment_method_type.slug.startswith(
            f"{category.code}-bank-transfer-alternative"
        )

    def test_rejects_invalid_code(self):
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            create_payment_method_type(
                category=category,
                name="Invalid Code",
                code="Invalid-Code",
            )

        assert not PaymentMethodType.objects.filter(
            category=category,
            name="Invalid Code",
        ).exists()

    def test_rejects_duplicate_name_within_category(self):
        category = PaymentMethodCategoryFactory()
        PaymentMethodTypeFactory(
            category=category,
            name="Credit Card",
            code="credit_card",
        )

        with pytest.raises(ValidationError):
            create_payment_method_type(
                category=category,
                name="Credit Card",
                code="credit_card_alternative",
            )

    def test_rejects_duplicate_code_within_category(self):
        category = PaymentMethodCategoryFactory()
        PaymentMethodTypeFactory(
            category=category,
            name="Credit Card",
            code="credit_card",
        )

        with pytest.raises(ValidationError):
            create_payment_method_type(
                category=category,
                name="Alternative Credit Card",
                code="credit_card",
            )

    def test_allows_same_name_and_code_in_different_categories(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first_type = create_payment_method_type(
            category=first_category,
            name="Bank Transfer",
            code="bank_transfer",
        )
        second_type = create_payment_method_type(
            category=second_category,
            name="Bank Transfer",
            code="bank_transfer",
        )

        assert first_type.pk != second_type.pk
        assert first_type.category != second_type.category


class TestUpdatePaymentMethodType:
    def test_updates_multiple_fields(self):
        payment_method_type = PaymentMethodTypeFactory()
        new_category = PaymentMethodCategoryFactory()

        updated_type = update_payment_method_type(
            payment_method_type.pk,
            category=new_category,
            name="Updated Name",
            code="updated_code",
            display_name="Updated Display Name",
            description="Updated description.",
            display_order=10,
            is_active=False,
        )

        payment_method_type.refresh_from_db()

        assert updated_type.pk == payment_method_type.pk
        assert payment_method_type.category == new_category
        assert payment_method_type.name == "Updated Name"
        assert payment_method_type.code == "updated_code"
        assert payment_method_type.display_name == "Updated Display Name"
        assert payment_method_type.description == "Updated description."
        assert payment_method_type.display_order == 10
        assert payment_method_type.is_active is False

    def test_leaves_fields_unchanged_when_values_are_none(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Original Name",
            code="original_code",
            description="Original description.",
            display_order=3,
            is_active=True,
        )

        updated_type = update_payment_method_type(
            payment_method_type.pk,
        )

        payment_method_type.refresh_from_db()

        assert updated_type.pk == payment_method_type.pk
        assert payment_method_type.name == "Original Name"
        assert payment_method_type.code == "original_code"
        assert payment_method_type.description == "Original description."
        assert payment_method_type.display_order == 3
        assert payment_method_type.is_active is True

    def test_returns_existing_instance_when_no_fields_change(self):
        payment_method_type = PaymentMethodTypeFactory()

        updated_type = update_payment_method_type(
            payment_method_type.pk,
            name=payment_method_type.name,
            code=payment_method_type.code,
        )

        assert updated_type.pk == payment_method_type.pk

    def test_allows_explicit_empty_string_updates(self):
        payment_method_type = PaymentMethodTypeFactory(
            description="Existing description.",
        )

        updated_type = update_payment_method_type(
            payment_method_type.pk,
            description="",
        )

        payment_method_type.refresh_from_db()

        assert updated_type.description == ""
        assert payment_method_type.description == ""

    def test_blank_display_name_is_replaced_with_name_on_save(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Existing Name",
            display_name="Existing Display Name",
        )

        updated_type = update_payment_method_type(
            payment_method_type.pk,
            name="New Name",
            display_name="",
        )

        payment_method_type.refresh_from_db()

        assert updated_type.display_name == "New Name"
        assert payment_method_type.display_name == "New Name"

    def test_rejects_invalid_updated_code(self):
        payment_method_type = PaymentMethodTypeFactory()
        original_code = payment_method_type.code

        with pytest.raises(ValidationError):
            update_payment_method_type(
                payment_method_type.pk,
                code="Invalid-Code",
            )

        payment_method_type.refresh_from_db()
        assert payment_method_type.code == original_code

    def test_rejects_duplicate_name_in_same_category(self):
        category = PaymentMethodCategoryFactory()
        first_type = PaymentMethodTypeFactory(
            category=category,
            name="First Type",
            code="first_type",
        )
        second_type = PaymentMethodTypeFactory(
            category=category,
            name="Second Type",
            code="second_type",
        )

        with pytest.raises(ValidationError):
            update_payment_method_type(
                second_type.pk,
                name=first_type.name,
            )

        second_type.refresh_from_db()
        assert second_type.name == "Second Type"

    def test_rejects_duplicate_code_in_same_category(self):
        category = PaymentMethodCategoryFactory()
        first_type = PaymentMethodTypeFactory(
            category=category,
            name="First Type",
            code="first_type",
        )
        second_type = PaymentMethodTypeFactory(
            category=category,
            name="Second Type",
            code="second_type",
        )

        with pytest.raises(ValidationError):
            update_payment_method_type(
                second_type.pk,
                code=first_type.code,
            )

        second_type.refresh_from_db()
        assert second_type.code == "second_type"

    def test_raises_does_not_exist_for_unknown_id(self):
        unknown_id = uuid.uuid4()

        with pytest.raises(PaymentMethodType.DoesNotExist):
            update_payment_method_type(
                unknown_id,
                name="Updated Name",
            )


class TestPaymentMethodTypeActiveStatus:
    def test_sets_active_status_to_true(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        updated_type = set_payment_method_type_active_status(
            payment_method_type.pk,
            is_active=True,
        )

        payment_method_type.refresh_from_db()

        assert updated_type.is_active is True
        assert payment_method_type.is_active is True

    def test_sets_active_status_to_false(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=True)

        updated_type = set_payment_method_type_active_status(
            payment_method_type.pk,
            is_active=False,
        )

        payment_method_type.refresh_from_db()

        assert updated_type.is_active is False
        assert payment_method_type.is_active is False

    def test_returns_existing_instance_when_status_is_unchanged(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=True)

        updated_type = set_payment_method_type_active_status(
            payment_method_type.pk,
            is_active=True,
        )

        assert updated_type.pk == payment_method_type.pk
        assert updated_type.is_active is True

    def test_activate_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        updated_type = activate_payment_method_type(payment_method_type.pk)

        payment_method_type.refresh_from_db()

        assert updated_type.is_active is True
        assert payment_method_type.is_active is True

    def test_deactivate_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=True)

        updated_type = deactivate_payment_method_type(
            payment_method_type.pk
        )

        payment_method_type.refresh_from_db()

        assert updated_type.is_active is False
        assert payment_method_type.is_active is False

    def test_active_status_functions_raise_for_unknown_id(self):
        unknown_id = uuid.uuid4()

        with pytest.raises(PaymentMethodType.DoesNotExist):
            set_payment_method_type_active_status(
                unknown_id,
                is_active=True,
            )

        with pytest.raises(PaymentMethodType.DoesNotExist):
            activate_payment_method_type(unknown_id)

        with pytest.raises(PaymentMethodType.DoesNotExist):
            deactivate_payment_method_type(unknown_id)


class TestSetPaymentMethodTypeDisplayOrder:
    def test_updates_display_order(self):
        payment_method_type = PaymentMethodTypeFactory(display_order=1)

        updated_type = set_payment_method_type_display_order(
            payment_method_type.pk,
            display_order=8,
        )

        payment_method_type.refresh_from_db()

        assert updated_type.display_order == 8
        assert payment_method_type.display_order == 8

    def test_returns_existing_instance_when_order_is_unchanged(self):
        payment_method_type = PaymentMethodTypeFactory(display_order=4)

        updated_type = set_payment_method_type_display_order(
            payment_method_type.pk,
            display_order=4,
        )

        assert updated_type.pk == payment_method_type.pk
        assert updated_type.display_order == 4

    def test_rejects_negative_display_order(self):
        payment_method_type = PaymentMethodTypeFactory(display_order=2)

        with pytest.raises(ValidationError):
            set_payment_method_type_display_order(
                payment_method_type.pk,
                display_order=-1,
            )

        payment_method_type.refresh_from_db()
        assert payment_method_type.display_order == 2

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentMethodType.DoesNotExist):
            set_payment_method_type_display_order(
                uuid.uuid4(),
                display_order=5,
            )


class TestDeletePaymentMethodType:
    def test_deletes_existing_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        payment_method_type_id = payment_method_type.pk

        delete_payment_method_type(payment_method_type_id)

        assert not PaymentMethodType.objects.filter(
            pk=payment_method_type_id
        ).exists()

    def test_raises_for_unknown_id(self):
        with pytest.raises(PaymentMethodType.DoesNotExist):
            delete_payment_method_type(uuid.uuid4())


class TestGetOrCreatePaymentMethodType:
    def test_creates_payment_method_type_when_it_does_not_exist(self):
        category = PaymentMethodCategoryFactory()

        payment_method_type, created = get_or_create_payment_method_type(
            category=category,
            name="Direct Debit",
            code="direct_debit",
        )

        assert created is True
        assert payment_method_type.category == category
        assert payment_method_type.name == "Direct Debit"
        assert payment_method_type.code == "direct_debit"
        assert PaymentMethodType.objects.filter(
            pk=payment_method_type.pk
        ).exists()

    def test_returns_existing_payment_method_type(self):
        existing_type = PaymentMethodTypeFactory()

        payment_method_type, created = get_or_create_payment_method_type(
            category=existing_type.category,
            name="Replacement Name",
            code=existing_type.code,
        )

        assert created is False
        assert payment_method_type.pk == existing_type.pk
        assert payment_method_type.name == existing_type.name

    def test_uses_defaults_for_optional_creation_values(self):
        category = PaymentMethodCategoryFactory()

        payment_method_type, created = get_or_create_payment_method_type(
            category=category,
            name="USSD",
            code="ussd",
            defaults={
                "description": "Payments initiated through USSD.",
                "display_name": "USSD Payments",
                "display_order": 7,
                "is_active": False,
            },
        )

        assert created is True
        assert payment_method_type.description == (
            "Payments initiated through USSD."
        )
        assert payment_method_type.display_name == "USSD Payments"
        assert payment_method_type.display_order == 7
        assert payment_method_type.is_active is False

    def test_required_arguments_take_precedence_over_defaults(self):
        category = PaymentMethodCategoryFactory()
        other_category = PaymentMethodCategoryFactory()

        payment_method_type, created = get_or_create_payment_method_type(
            category=category,
            name="Required Name",
            code="required_code",
            defaults={
                "category": other_category,
                "name": "Default Name",
                "code": "default_code",
            },
        )

        assert created is True
        assert payment_method_type.category == category
        assert payment_method_type.name == "Required Name"
        assert payment_method_type.code == "required_code"

    def test_does_not_return_record_from_another_category(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first_type = PaymentMethodTypeFactory(
            category=first_category,
            name="Wallet",
            code="wallet",
        )

        second_type, created = get_or_create_payment_method_type(
            category=second_category,
            name="Wallet",
            code="wallet",
        )

        assert created is True
        assert second_type.pk != first_type.pk
        assert second_type.category == second_category

    def test_rejects_invalid_creation_values(self):
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            get_or_create_payment_method_type(
                category=category,
                name="Invalid Type",
                code="Invalid-Code",
            )

        assert not PaymentMethodType.objects.filter(
            category=category,
            name="Invalid Type",
        ).exists()

    def test_recovers_from_integrity_error_when_matching_record_exists(
        self,
    ):
        category = PaymentMethodCategoryFactory()
        existing_type = PaymentMethodTypeFactory(
            category=category,
            name="Existing Type",
            code="existing_type",
        )

        with patch(
            "core.finance.payment_methods.services.core_payment_method."
            "payment_method_type_service.get_payment_method_type_by_code",
            side_effect=[None, existing_type],
        ):
            payment_method_type, created = get_or_create_payment_method_type(
                category=category,
                name="Concurrent Type",
                code="concurrent_type",
            )

        assert created is False
        assert payment_method_type.pk == existing_type.pk

    def test_reraises_integrity_error_when_no_matching_record_exists(self):
        category = PaymentMethodCategoryFactory()

        with patch.object(
            PaymentMethodType,
            "save",
            side_effect=IntegrityError("Unexpected integrity error."),
        ):
            with pytest.raises(IntegrityError):
                get_or_create_payment_method_type(
                    category=category,
                    name="Concurrent Type",
                    code="concurrent_type",
                )


class TestBulkUpdatePaymentMethodTypeActiveStatus:
    def test_activates_multiple_payment_method_types(self):
        first_type = PaymentMethodTypeFactory(is_active=False)
        second_type = PaymentMethodTypeFactory(is_active=False)
        third_type = PaymentMethodTypeFactory(is_active=True)

        updated_count = bulk_update_payment_method_type_active_status(
            [first_type.pk, second_type.pk, third_type.pk],
            is_active=True,
        )

        first_type.refresh_from_db()
        second_type.refresh_from_db()
        third_type.refresh_from_db()

        assert updated_count == 2
        assert first_type.is_active is True
        assert second_type.is_active is True
        assert third_type.is_active is True

    def test_deactivates_multiple_payment_method_types(self):
        first_type = PaymentMethodTypeFactory(is_active=True)
        second_type = PaymentMethodTypeFactory(is_active=True)

        updated_count = bulk_update_payment_method_type_active_status(
            [first_type.pk, second_type.pk],
            is_active=False,
        )

        first_type.refresh_from_db()
        second_type.refresh_from_db()

        assert updated_count == 2
        assert first_type.is_active is False
        assert second_type.is_active is False

    def test_ignores_duplicate_ids(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        updated_count = bulk_update_payment_method_type_active_status(
            [
                payment_method_type.pk,
                payment_method_type.pk,
                payment_method_type.pk,
            ],
            is_active=True,
        )

        assert updated_count == 1

    def test_returns_zero_for_empty_ids(self):
        assert bulk_update_payment_method_type_active_status(
            [],
            is_active=True,
        ) == 0

    def test_returns_zero_when_all_records_already_have_requested_status(
        self,
    ):
        payment_method_type = PaymentMethodTypeFactory(is_active=True)

        updated_count = bulk_update_payment_method_type_active_status(
            [payment_method_type.pk],
            is_active=True,
        )

        assert updated_count == 0

    def test_ignores_unknown_ids(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        updated_count = bulk_update_payment_method_type_active_status(
            [payment_method_type.pk, uuid.uuid4()],
            is_active=True,
        )

        payment_method_type.refresh_from_db()

        assert updated_count == 1
        assert payment_method_type.is_active is True


class TestReorderPaymentMethodTypes:
    def test_reorders_payment_method_types(self):
        first_type = PaymentMethodTypeFactory(display_order=5)
        second_type = PaymentMethodTypeFactory(display_order=8)
        third_type = PaymentMethodTypeFactory(display_order=12)

        updated_count = reorder_payment_method_types(
            [
                third_type.pk,
                first_type.pk,
                second_type.pk,
            ]
        )

        first_type.refresh_from_db()
        second_type.refresh_from_db()
        third_type.refresh_from_db()

        assert updated_count == 3
        assert third_type.display_order == 0
        assert first_type.display_order == 1
        assert second_type.display_order == 2

    def test_leaves_unlisted_payment_method_types_unchanged(self):
        first_type = PaymentMethodTypeFactory(display_order=4)
        second_type = PaymentMethodTypeFactory(display_order=7)
        unlisted_type = PaymentMethodTypeFactory(display_order=10)

        updated_count = reorder_payment_method_types(
            [second_type.pk, first_type.pk]
        )

        unlisted_type.refresh_from_db()

        assert updated_count == 2
        assert unlisted_type.display_order == 10

    def test_ignores_duplicate_ids(self):
        first_type = PaymentMethodTypeFactory(display_order=5)
        second_type = PaymentMethodTypeFactory(display_order=8)

        updated_count = reorder_payment_method_types(
            [
                first_type.pk,
                first_type.pk,
                second_type.pk,
                second_type.pk,
            ]
        )

        first_type.refresh_from_db()
        second_type.refresh_from_db()

        assert updated_count == 2
        assert first_type.display_order == 0
        assert second_type.display_order == 1

    def test_returns_zero_for_empty_sequence(self):
        assert reorder_payment_method_types([]) == 0

    def test_returns_zero_when_order_is_already_correct(self):
        first_type = PaymentMethodTypeFactory(display_order=0)
        second_type = PaymentMethodTypeFactory(display_order=1)

        updated_count = reorder_payment_method_types(
            [first_type.pk, second_type.pk]
        )

        assert updated_count == 0

    def test_raises_when_any_id_does_not_exist(self):
        first_type = PaymentMethodTypeFactory(display_order=5)
        missing_id = uuid.uuid4()

        with pytest.raises(PaymentMethodType.DoesNotExist) as exc_info:
            reorder_payment_method_types(
                [first_type.pk, missing_id]
            )

        assert str(missing_id) in str(exc_info.value)

        first_type.refresh_from_db()
        assert first_type.display_order == 5

    def test_does_not_update_any_records_when_an_id_is_missing(self):
        first_type = PaymentMethodTypeFactory(display_order=5)
        second_type = PaymentMethodTypeFactory(display_order=8)

        with pytest.raises(PaymentMethodType.DoesNotExist):
            reorder_payment_method_types(
                [first_type.pk, second_type.pk, uuid.uuid4()]
            )

        first_type.refresh_from_db()
        second_type.refresh_from_db()

        assert first_type.display_order == 5
        assert second_type.display_order == 8