import uuid
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.services.core_payment_method.payment_method_category_service import (
    activate_payment_method_category,
    bulk_update_payment_method_category_active_status,
    create_payment_method_category,
    deactivate_payment_method_category,
    delete_payment_method_category,
    get_or_create_payment_method_category,
    reorder_payment_method_categories,
    set_payment_method_category_active_status,
    set_payment_method_category_display_name,
    set_payment_method_category_display_order,
    update_payment_method_category,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)

pytestmark = pytest.mark.django_db


class TestCreatePaymentMethodCategory:
    def test_creates_category_with_required_fields(self):
        category = create_payment_method_category(
            name="Card Payments",
            code="card_payments",
        )

        assert isinstance(category, PaymentMethodCategory)
        assert isinstance(category.pk, uuid.UUID)
        assert category.name == "Card Payments"
        assert category.code == "card_payments"
        assert category.slug == "card-payments"
        assert category.display_name == "Card Payments"
        assert category.description == ""
        assert category.display_order == 0
        assert category.is_active is True
        assert PaymentMethodCategory.objects.filter(pk=category.pk).exists()

    def test_creates_category_with_all_optional_fields(self):
        category = create_payment_method_category(
            name="Bank Transfers",
            code="bank_transfers",
            slug="bank-transfer-options",
            description="Payments made directly from bank accounts.",
            display_name="Bank Transfer",
            display_order=5,
            is_active=False,
        )

        assert category.slug == "bank-transfer-options"
        assert category.description == (
            "Payments made directly from bank accounts."
        )
        assert category.display_name == "Bank Transfer"
        assert category.display_order == 5
        assert category.is_active is False

    def test_generates_unique_slug_when_name_slug_already_exists(self):
        PaymentMethodCategoryFactory(
            name="Mobile Money",
            code="mobile_money",
        )

        category = create_payment_method_category(
            name="Mobile Money",
            code="mobile_money_alt",
        )

        assert category.slug == "mobile-money-mobile_money_alt"

    def test_uses_code_when_name_cannot_generate_slug(self):
        category = create_payment_method_category(
            name="---",
            code="other_payments",
        )

        assert category.slug == "other_payments"

    def test_rejects_invalid_code(self):
        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="Invalid Category",
                code="Invalid-Code",
            )

        assert not PaymentMethodCategory.objects.filter(
            name="Invalid Category",
        ).exists()

    def test_rejects_duplicate_name(self):
        PaymentMethodCategoryFactory(name="Card Payments")

        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="Card Payments",
                code="another_card_code",
            )

    def test_rejects_duplicate_code(self):
        PaymentMethodCategoryFactory(code="card_payments")

        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="Another Category",
                code="card_payments",
            )

    def test_rejects_negative_display_order(self):
        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="Negative Order",
                code="negative_order",
                display_order=-1,
            )

    def test_rejects_name_exceeding_max_length(self):
        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="N" * 101,
                code="long_name",
            )

    def test_rejects_display_name_exceeding_max_length(self):
        with pytest.raises(ValidationError):
            create_payment_method_category(
                name="Long Display Name",
                code="long_display_name",
                display_name="D" * 121,
            )

    def test_sets_creation_and_update_timestamps(self):
        category = create_payment_method_category(
            name="Timestamp Category",
            code="timestamp_category",
        )

        assert category.created_at is not None
        assert category.updated_at is not None
        assert category.updated_at >= category.created_at


class TestUpdatePaymentMethodCategory:
    def test_updates_multiple_fields(self):
        category = PaymentMethodCategoryFactory()

        updated = update_payment_method_category(
            category.pk,
            name="Updated Category",
            code="updated_category",
            description="Updated description.",
            display_name="Updated Display",
            display_order=10,
            is_active=False,
        )

        category.refresh_from_db()

        assert updated.pk == category.pk
        assert category.name == "Updated Category"
        assert category.code == "updated_category"
        assert category.description == "Updated description."
        assert category.display_name == "Updated Display"
        assert category.display_order == 10
        assert category.is_active is False

    def test_leaves_none_fields_unchanged(self):
        category = PaymentMethodCategoryFactory(
            name="Original Category",
            description="Original description.",
            display_order=4,
        )
        original_values = {
            "name": category.name,
            "code": category.code,
            "slug": category.slug,
            "description": category.description,
            "display_name": category.display_name,
            "display_order": category.display_order,
            "is_active": category.is_active,
        }

        update_payment_method_category(category.pk)

        category.refresh_from_db()

        for field, value in original_values.items():
            assert getattr(category, field) == value

    def test_returns_existing_category_when_no_values_are_supplied(self):
        category = PaymentMethodCategoryFactory()

        updated = update_payment_method_category(category.pk)

        assert updated.pk == category.pk

    def test_returns_existing_category_when_values_are_unchanged(self):
        category = PaymentMethodCategoryFactory()
        original_updated_at = category.updated_at

        updated = update_payment_method_category(
            category.pk,
            name=category.name,
            code=category.code,
            slug=category.slug,
            description=category.description,
            display_name=category.display_name,
            display_order=category.display_order,
            is_active=category.is_active,
        )

        category.refresh_from_db()

        assert updated.pk == category.pk
        assert category.updated_at == original_updated_at

    def test_empty_slug_is_regenerated_by_model(self):
        category = PaymentMethodCategoryFactory(
            name="Original Name",
        )

        updated = update_payment_method_category(
            category.pk,
            slug="",
        )

        category.refresh_from_db()

        assert updated.slug == "original-name"
        assert category.slug == "original-name"

    def test_empty_display_name_defaults_to_category_name(self):
        category = PaymentMethodCategoryFactory(
            name="Display Name Category",
            display_name="Custom Display",
        )

        updated = update_payment_method_category(
            category.pk,
            display_name="",
        )

        category.refresh_from_db()

        assert updated.display_name == "Display Name Category"
        assert category.display_name == "Display Name Category"

    def test_rejects_duplicate_name(self):
        existing = PaymentMethodCategoryFactory(name="Existing Category")
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            update_payment_method_category(
                category.pk,
                name=existing.name,
            )

        category.refresh_from_db()
        assert category.name != existing.name

    def test_rejects_duplicate_code(self):
        existing = PaymentMethodCategoryFactory(code="existing_code")
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            update_payment_method_category(
                category.pk,
                code=existing.code,
            )

        category.refresh_from_db()
        assert category.code != existing.code

    def test_rejects_invalid_code(self):
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            update_payment_method_category(
                category.pk,
                code="Invalid-Code",
            )

        category.refresh_from_db()
        assert category.code != "Invalid-Code"

    def test_rejects_negative_display_order(self):
        category = PaymentMethodCategoryFactory(display_order=3)

        with pytest.raises(ValidationError):
            update_payment_method_category(
                category.pk,
                display_order=-1,
            )

        category.refresh_from_db()
        assert category.display_order == 3

    def test_rejects_duplicate_slug(self):
        existing = PaymentMethodCategoryFactory()
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            update_payment_method_category(
                category.pk,
                slug=existing.slug,
            )

        category.refresh_from_db()
        assert category.slug != existing.slug

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            update_payment_method_category(uuid.uuid4())

    def test_accepts_string_uuid_as_identifier(self):
        category = PaymentMethodCategoryFactory()

        updated = update_payment_method_category(
            str(category.pk),
            description="Updated using a string UUID.",
        )

        assert updated.pk == category.pk
        assert updated.description == "Updated using a string UUID."


class TestPaymentMethodCategoryActivation:
    def test_activates_inactive_category(self):
        category = PaymentMethodCategoryFactory(is_active=False)

        updated = activate_payment_method_category(category.pk)

        category.refresh_from_db()

        assert updated.is_active is True
        assert category.is_active is True

    def test_deactivates_active_category(self):
        category = PaymentMethodCategoryFactory(is_active=True)

        updated = deactivate_payment_method_category(category.pk)

        category.refresh_from_db()

        assert updated.is_active is False
        assert category.is_active is False

    def test_set_active_status_activates_category(self):
        category = PaymentMethodCategoryFactory(is_active=False)

        updated = set_payment_method_category_active_status(
            category.pk,
            is_active=True,
        )

        assert updated.is_active is True

    def test_set_active_status_deactivates_category(self):
        category = PaymentMethodCategoryFactory(is_active=True)

        updated = set_payment_method_category_active_status(
            category.pk,
            is_active=False,
        )

        assert updated.is_active is False

    def test_same_status_does_not_update_timestamp(self):
        category = PaymentMethodCategoryFactory(is_active=True)
        original_updated_at = category.updated_at

        set_payment_method_category_active_status(
            category.pk,
            is_active=True,
        )

        category.refresh_from_db()

        assert category.updated_at == original_updated_at

    def test_status_change_updates_timestamp(self):
        category = PaymentMethodCategoryFactory(is_active=True)
        original_updated_at = category.updated_at

        set_payment_method_category_active_status(
            category.pk,
            is_active=False,
        )

        category.refresh_from_db()

        assert category.updated_at >= original_updated_at

    @pytest.mark.parametrize(
        "service",
        [
            activate_payment_method_category,
            deactivate_payment_method_category,
        ],
    )
    def test_activation_helpers_raise_for_unknown_category(self, service):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            service(uuid.uuid4())

    def test_set_active_status_raises_for_unknown_category(self):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            set_payment_method_category_active_status(
                uuid.uuid4(),
                is_active=True,
            )


class TestPaymentMethodCategoryDisplaySettings:
    def test_sets_display_order(self):
        category = PaymentMethodCategoryFactory(display_order=1)

        updated = set_payment_method_category_display_order(
            category.pk,
            display_order=8,
        )

        category.refresh_from_db()

        assert updated.display_order == 8
        assert category.display_order == 8

    def test_same_display_order_does_not_update_timestamp(self):
        category = PaymentMethodCategoryFactory(display_order=3)
        original_updated_at = category.updated_at

        set_payment_method_category_display_order(
            category.pk,
            display_order=3,
        )

        category.refresh_from_db()

        assert category.updated_at == original_updated_at

    def test_rejects_negative_display_order(self):
        category = PaymentMethodCategoryFactory(display_order=2)

        with pytest.raises(ValidationError):
            set_payment_method_category_display_order(
                category.pk,
                display_order=-1,
            )

        category.refresh_from_db()
        assert category.display_order == 2

    def test_display_order_raises_for_unknown_category(self):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            set_payment_method_category_display_order(
                uuid.uuid4(),
                display_order=2,
            )

    def test_sets_display_name(self):
        category = PaymentMethodCategoryFactory(
            name="Card Category",
            display_name="Cards",
        )

        updated = set_payment_method_category_display_name(
            category.pk,
            display_name="Card Payments",
        )

        category.refresh_from_db()

        assert updated.display_name == "Card Payments"
        assert category.display_name == "Card Payments"

    def test_empty_display_name_defaults_to_name(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Category",
            display_name="Bank Options",
        )

        updated = set_payment_method_category_display_name(
            category.pk,
            display_name="",
        )

        category.refresh_from_db()

        assert updated.display_name == "Bank Category"
        assert category.display_name == "Bank Category"

    def test_same_display_name_does_not_update_timestamp(self):
        category = PaymentMethodCategoryFactory(
            display_name="Cards",
        )
        original_updated_at = category.updated_at

        set_payment_method_category_display_name(
            category.pk,
            display_name="Cards",
        )

        category.refresh_from_db()

        assert category.updated_at == original_updated_at

    def test_rejects_display_name_exceeding_max_length(self):
        category = PaymentMethodCategoryFactory()

        with pytest.raises(ValidationError):
            set_payment_method_category_display_name(
                category.pk,
                display_name="D" * 121,
            )

    def test_display_name_raises_for_unknown_category(self):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            set_payment_method_category_display_name(
                uuid.uuid4(),
                display_name="Cards",
            )


class TestDeletePaymentMethodCategory:
    def test_deletes_existing_category(self):
        category = PaymentMethodCategoryFactory()
        category_id = category.pk

        result = delete_payment_method_category(category_id)

        assert result is None
        assert not PaymentMethodCategory.objects.filter(
            pk=category_id,
        ).exists()

    def test_raises_for_unknown_category(self):
        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            delete_payment_method_category(uuid.uuid4())


class TestGetOrCreatePaymentMethodCategory:
    def test_creates_category_when_code_does_not_exist(self):
        category, created = get_or_create_payment_method_category(
            name="Card Payments",
            code="card_payments",
        )

        assert created is True
        assert category.name == "Card Payments"
        assert category.code == "card_payments"
        assert category.slug == "card-payments"
        assert PaymentMethodCategory.objects.filter(
            pk=category.pk,
        ).exists()

    def test_returns_existing_category_when_code_matches(self):
        existing = PaymentMethodCategoryFactory(
            name="Existing Cards",
            code="card_payments",
        )

        category, created = get_or_create_payment_method_category(
            name="Different Name",
            code="card_payments",
        )

        assert created is False
        assert category.pk == existing.pk
        assert category.name == existing.name

    def test_applies_defaults_when_creating(self):
        category, created = get_or_create_payment_method_category(
            name="Mobile Payments",
            code="mobile_payments",
            defaults={
                "description": "Mobile payment services.",
                "display_name": "Mobile",
                "display_order": 4,
                "is_active": False,
            },
        )

        assert created is True
        assert category.description == "Mobile payment services."
        assert category.display_name == "Mobile"
        assert category.display_order == 4
        assert category.is_active is False

    def test_name_and_code_override_defaults(self):
        category, created = get_or_create_payment_method_category(
            name="Authoritative Name",
            code="authoritative_code",
            defaults={
                "name": "Ignored Name",
                "code": "ignored_code",
            },
        )

        assert created is True
        assert category.name == "Authoritative Name"
        assert category.code == "authoritative_code"

    def test_does_not_apply_defaults_to_existing_category(self):
        existing = PaymentMethodCategoryFactory(
            name="Existing Category",
            code="existing_category",
            description="Original description.",
        )

        category, created = get_or_create_payment_method_category(
            name="Replacement Name",
            code="existing_category",
            defaults={
                "description": "Replacement description.",
                "is_active": False,
            },
        )

        assert created is False
        assert category.pk == existing.pk
        assert category.name == "Existing Category"
        assert category.description == "Original description."
        assert category.is_active is True

    def test_rejects_invalid_creation_values(self):
        with pytest.raises(ValidationError):
            get_or_create_payment_method_category(
                name="Invalid Category",
                code="Invalid-Code",
            )

        assert not PaymentMethodCategory.objects.filter(
            name="Invalid Category",
        ).exists()

    def test_propagates_integrity_error_when_code_conflict_is_not_found(self):
        with patch(
            "core.finance.payment_methods.services.core_payment_method."
            "payment_method_category_service.PaymentMethodCategory.objects.filter"
        ) as filter_mock:
            filter_mock.return_value.first.side_effect = [None, None]

            with patch(
                "core.finance.payment_methods.services.core_payment_method."
                "payment_method_category_service.PaymentMethodCategory.save",
                side_effect=IntegrityError("database integrity error"),
            ):
                with pytest.raises(IntegrityError):
                    get_or_create_payment_method_category(
                        name="Conflict Category",
                        code="conflict_category",
                    )


class TestBulkUpdatePaymentMethodCategoryActiveStatus:
    def test_updates_multiple_categories(self):
        first = PaymentMethodCategoryFactory(is_active=True)
        second = PaymentMethodCategoryFactory(is_active=True)
        third = PaymentMethodCategoryFactory(is_active=False)

        updated_count = bulk_update_payment_method_category_active_status(
            [first.pk, second.pk, third.pk],
            is_active=False,
        )

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert updated_count == 2
        assert first.is_active is False
        assert second.is_active is False
        assert third.is_active is False

    def test_activates_multiple_inactive_categories(self):
        first = PaymentMethodCategoryFactory(is_active=False)
        second = PaymentMethodCategoryFactory(is_active=False)

        updated_count = bulk_update_payment_method_category_active_status(
            [first.pk, second.pk],
            is_active=True,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert first.is_active is True
        assert second.is_active is True

    def test_returns_zero_for_empty_ids(self):
        assert bulk_update_payment_method_category_active_status(
            [],
            is_active=False,
        ) == 0

    def test_returns_zero_when_status_already_matches(self):
        first = PaymentMethodCategoryFactory(is_active=False)
        second = PaymentMethodCategoryFactory(is_active=False)

        updated_count = bulk_update_payment_method_category_active_status(
            [first.pk, second.pk],
            is_active=False,
        )

        assert updated_count == 0

    def test_ignores_duplicate_ids(self):
        category = PaymentMethodCategoryFactory(is_active=True)

        updated_count = bulk_update_payment_method_category_active_status(
            [category.pk, category.pk, category.pk],
            is_active=False,
        )

        category.refresh_from_db()

        assert updated_count == 1
        assert category.is_active is False

    def test_ignores_unknown_ids(self):
        category = PaymentMethodCategoryFactory(is_active=True)

        updated_count = bulk_update_payment_method_category_active_status(
            [category.pk, uuid.uuid4()],
            is_active=False,
        )

        category.refresh_from_db()

        assert updated_count == 1
        assert category.is_active is False

    def test_does_not_update_categories_outside_supplied_ids(self):
        target = PaymentMethodCategoryFactory(is_active=True)
        unrelated = PaymentMethodCategoryFactory(is_active=True)

        bulk_update_payment_method_category_active_status(
            [target.pk],
            is_active=False,
        )

        target.refresh_from_db()
        unrelated.refresh_from_db()

        assert target.is_active is False
        assert unrelated.is_active is True

    def test_accepts_generator_of_category_ids(self):
        first = PaymentMethodCategoryFactory(is_active=True)
        second = PaymentMethodCategoryFactory(is_active=True)

        updated_count = bulk_update_payment_method_category_active_status(
            (category_id for category_id in [first.pk, second.pk]),
            is_active=False,
        )

        assert updated_count == 2


class TestReorderPaymentMethodCategories:
    def test_assigns_sequential_display_order(self):
        first = PaymentMethodCategoryFactory(display_order=10)
        second = PaymentMethodCategoryFactory(display_order=20)
        third = PaymentMethodCategoryFactory(display_order=30)

        updated_count = reorder_payment_method_categories(
            [second.pk, third.pk, first.pk],
        )

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert updated_count == 3
        assert second.display_order == 0
        assert third.display_order == 1
        assert first.display_order == 2

    def test_returns_zero_for_empty_order(self):
        assert reorder_payment_method_categories([]) == 0

    def test_returns_zero_when_order_is_already_correct(self):
        first = PaymentMethodCategoryFactory(display_order=0)
        second = PaymentMethodCategoryFactory(display_order=1)

        updated_count = reorder_payment_method_categories(
            [first.pk, second.pk],
        )

        assert updated_count == 0

    def test_ignores_duplicate_ids_preserving_first_occurrence(self):
        first = PaymentMethodCategoryFactory(display_order=5)
        second = PaymentMethodCategoryFactory(display_order=5)

        updated_count = reorder_payment_method_categories(
            [second.pk, first.pk, second.pk],
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert second.display_order == 0
        assert first.display_order == 1

    def test_leaves_unsupplied_categories_unchanged(self):
        first = PaymentMethodCategoryFactory(display_order=5)
        second = PaymentMethodCategoryFactory(display_order=6)
        unrelated = PaymentMethodCategoryFactory(display_order=9)

        updated_count = reorder_payment_method_categories(
            [second.pk, first.pk],
        )

        unrelated.refresh_from_db()

        assert updated_count == 2
        assert unrelated.display_order == 9

    def test_raises_when_any_category_id_is_missing(self):
        category = PaymentMethodCategoryFactory(display_order=7)
        missing_id = uuid.uuid4()

        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            reorder_payment_method_categories(
                [category.pk, missing_id],
            )

        category.refresh_from_db()
        assert category.display_order == 7

    def test_error_includes_missing_category_id(self):
        missing_id = uuid.uuid4()

        with pytest.raises(
            PaymentMethodCategory.DoesNotExist,
            match=str(missing_id),
        ):
            reorder_payment_method_categories([missing_id])

    def test_does_not_partially_update_when_an_id_is_missing(self):
        first = PaymentMethodCategoryFactory(display_order=5)
        second = PaymentMethodCategoryFactory(display_order=6)

        with pytest.raises(PaymentMethodCategory.DoesNotExist):
            reorder_payment_method_categories(
                [first.pk, uuid.uuid4(), second.pk],
            )

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.display_order == 5
        assert second.display_order == 6

    def test_accepts_string_uuid_values(self):
        first = PaymentMethodCategoryFactory(display_order=4)
        second = PaymentMethodCategoryFactory(display_order=5)

        updated_count = reorder_payment_method_categories(
            [str(second.pk), str(first.pk)],
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert updated_count == 2
        assert second.display_order == 0
        assert first.display_order == 1