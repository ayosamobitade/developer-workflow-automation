import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodCategoryFactory:
    def test_factory_creates_persisted_category(self):
        category = PaymentMethodCategoryFactory()

        assert isinstance(category, PaymentMethodCategory)
        assert category.pk is not None
        assert PaymentMethodCategory.objects.filter(pk=category.pk).exists()

    def test_factory_generates_unique_names_and_codes(self):
        first = PaymentMethodCategoryFactory()
        second = PaymentMethodCategoryFactory()

        assert first.name != second.name
        assert first.code != second.code

    def test_factory_generates_slug_and_display_name(self):
        category = PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        assert category.slug == "digital-wallets"
        assert category.display_name == "Digital Wallets"


class TestPaymentMethodCategoryFields:
    def test_primary_key_is_uuid(self):
        category = PaymentMethodCategoryFactory()

        assert isinstance(category.pk, uuid.UUID)

    def test_default_field_values(self):
        category = PaymentMethodCategoryFactory()

        assert category.display_order >= 0
        assert category.is_active is True

    def test_default_display_name_is_category_name(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            display_name="",
        )

        assert category.display_name == "Bank Payments"

    def test_explicit_display_name_is_preserved(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            display_name="Bank Transfer Options",
        )

        assert category.display_name == "Bank Transfer Options"

    def test_explicit_slug_is_preserved(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            slug="custom-bank-slug",
        )

        assert category.slug == "custom-bank-slug"

    def test_blank_description_is_allowed(self):
        category = PaymentMethodCategoryFactory(description="")

        assert category.description == ""

    def test_timestamps_are_populated(self):
        category = PaymentMethodCategoryFactory()

        assert category.created_at is not None
        assert category.updated_at is not None

    def test_database_table_name(self):
        assert PaymentMethodCategory._meta.db_table == (
            "finance_payment_method_categories"
        )

    def test_model_ordering(self):
        assert PaymentMethodCategory._meta.ordering == (
            "display_order",
            "name",
        )

    def test_verbose_names(self):
        assert PaymentMethodCategory._meta.verbose_name == (
            "Payment Method Category"
        )
        assert PaymentMethodCategory._meta.verbose_name_plural == (
            "Payment Method Categories"
        )

    def test_active_order_index_is_defined(self):
        index_names = {
            index.name
            for index in PaymentMethodCategory._meta.indexes
        }

        assert "pmcat_active_order_idx" in index_names

    def test_display_order_check_constraint_is_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethodCategory._meta.constraints
        }

        assert "pmcat_display_order_gte_0" in constraint_names


class TestPaymentMethodCategorySave:
    def test_generates_slug_from_name(self):
        category = PaymentMethodCategoryFactory(
            name="Mobile Money Payments",
            code="mobile_money",
        )

        assert category.slug == "mobile-money-payments"

    def test_generates_slug_from_code_when_name_has_no_slug_characters(self):
        category = PaymentMethodCategoryFactory(
            name="!!!",
            code="special_category",
        )

        assert category.slug == "special_category"

    def test_generates_display_name_from_name_when_blank(self):
        category = PaymentMethodCategoryFactory(
            name="Card Payments",
            display_name="",
        )

        assert category.display_name == "Card Payments"

    def test_does_not_replace_nonempty_display_name(self):
        category = PaymentMethodCategoryFactory(
            name="Card Payments",
            display_name="Cards",
        )

        assert category.display_name == "Cards"

    def test_resolves_duplicate_slug_using_category_code(self):
        first = PaymentMethodCategoryFactory(
            name="Bank Payments",
            code="bank_payments",
        )
        second = PaymentMethodCategoryFactory(
            name="Bank Payments",
            code="bank_transfers",
        )

        assert first.slug == "bank-payments"
        assert second.slug == "bank-payments-bank_transfers"

    def test_does_not_change_existing_slug_on_subsequent_save(self):
        category = PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )
        original_slug = category.slug

        category.name = "Updated Wallet Category"
        category.save()

        category.refresh_from_db()

        assert category.slug == original_slug
        assert category.name == "Updated Wallet Category"

    def test_generates_slug_again_when_existing_slug_is_cleared(self):
        category = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
        )

        category.slug = ""
        category.save()
        category.refresh_from_db()

        assert category.slug == "mobile-payments"

    def test_duplicate_slug_fallback_is_applied_when_updating_record(self):
        first = PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
        )
        second = PaymentMethodCategoryFactory(
            name="Bank Payments",
            code="bank_payments",
        )

        second.name = first.name
        second.slug = ""
        second.save()
        second.refresh_from_db()

        assert second.slug == "card-payments-bank_payments"

    def test_slug_generation_does_not_change_explicit_slug(self):
        category = PaymentMethodCategoryFactory(
            name="Mobile Payments",
            code="mobile_payments",
            slug="mobile-money",
        )

        category.name = "Updated Mobile Payments"
        category.save()
        category.refresh_from_db()

        assert category.slug == "mobile-money"


class TestPaymentMethodCategoryStringRepresentation:
    def test_string_representation_uses_display_name(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            display_name="Bank Transfer",
        )

        assert str(category) == "Bank Transfer"

    def test_string_representation_falls_back_to_name(self):
        category = PaymentMethodCategoryFactory(
            name="Bank Payments",
            display_name="",
        )

        assert str(category) == "Bank Payments"


class TestPaymentMethodCategoryValidation:
    def test_valid_code_is_accepted(self):
        category = PaymentMethodCategoryFactory.build(
            code="bank_transfer_2",
        )

        category.full_clean(
            exclude=["slug", "display_name"],
        )

    @pytest.mark.parametrize(
        "invalid_code",
        [
            "Bank",
            "2bank",
            "bank-transfer",
            "bank transfer",
            "bank.transfer",
            "_bank",
            "",
        ],
    )
    def test_invalid_code_fails_validation(self, invalid_code):
        category = PaymentMethodCategoryFactory.build(
            code=invalid_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["slug", "display_name"],
            )

        assert "code" in exc_info.value.message_dict

    def test_name_max_length_is_enforced_by_model_validation(self):
        category = PaymentMethodCategoryFactory.build(
            name="N" * 101,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["slug", "display_name"],
            )

        assert "name" in exc_info.value.message_dict

    def test_code_max_length_is_enforced_by_model_validation(self):
        category = PaymentMethodCategoryFactory.build(
            code="a" * 51,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["slug", "display_name"],
            )

        assert "code" in exc_info.value.message_dict

    def test_display_name_max_length_is_enforced_by_model_validation(self):
        category = PaymentMethodCategoryFactory.build(
            display_name="D" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["slug"],
            )

        assert "display_name" in exc_info.value.message_dict

    def test_slug_max_length_is_enforced_by_model_validation(self):
        category = PaymentMethodCategoryFactory.build(
            slug="s" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["display_name"],
            )

        assert "slug" in exc_info.value.message_dict

    def test_negative_display_order_fails_field_validation(self):
        category = PaymentMethodCategoryFactory.build(
            display_order=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean(
                exclude=["slug", "display_name"],
            )

        assert "display_order" in exc_info.value.message_dict


class TestPaymentMethodCategoryUniqueness:
    def test_name_must_be_unique(self):
        PaymentMethodCategoryFactory(name="Card Payments")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCategory.objects.create(
                    name="Card Payments",
                    code="another_category",
                )

    def test_code_must_be_unique(self):
        PaymentMethodCategoryFactory(code="card_payments")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCategory.objects.create(
                    name="Another Category",
                    code="card_payments",
                )

    def test_slug_must_be_unique(self):
        PaymentMethodCategoryFactory(
            name="Card Payments",
            code="card_payments",
            slug="shared-slug",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCategory.objects.create(
                    name="Another Category",
                    code="another_category",
                    slug="shared-slug",
                )

    def test_same_name_is_not_allowed_even_with_different_codes(self):
        PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCategory.objects.create(
                    name="Digital Wallets",
                    code="mobile_wallets",
                )

    def test_same_code_is_not_allowed_even_with_different_names(self):
        PaymentMethodCategoryFactory(
            name="Digital Wallets",
            code="digital_wallets",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCategory.objects.create(
                    name="Mobile Wallets",
                    code="digital_wallets",
                )


class TestPaymentMethodCategoryPersistence:
    def test_updates_category_fields(self):
        category = PaymentMethodCategoryFactory()
        new_name = "Updated Payment Category"

        category.name = new_name
        category.description = "Updated category description."
        category.display_name = "Updated Display Name"
        category.display_order = 12
        category.is_active = False
        category.save()
        category.refresh_from_db()

        assert category.name == new_name
        assert category.description == "Updated category description."
        assert category.display_name == "Updated Display Name"
        assert category.display_order == 12
        assert category.is_active is False

    def test_created_at_remains_unchanged_after_update(self):
        category = PaymentMethodCategoryFactory()
        original_created_at = category.created_at

        category.description = "Changed description."
        category.save()
        category.refresh_from_db()

        assert category.created_at == original_created_at

    def test_updated_at_changes_after_update(self):
        category = PaymentMethodCategoryFactory()
        original_updated_at = category.updated_at

        category.name = "Changed Category Name"
        category.save()
        category.refresh_from_db()

        assert category.updated_at >= original_updated_at

    def test_can_create_inactive_category(self):
        category = PaymentMethodCategoryFactory(
            is_active=False,
        )

        assert category.is_active is False

    def test_can_create_multiple_categories(self):
        categories = PaymentMethodCategoryFactory.create_batch(5)

        assert len(categories) == 5
        assert PaymentMethodCategory.objects.count() == 5

    def test_queryset_uses_model_ordering(self):
        PaymentMethodCategoryFactory(
            name="Zeta",
            code="zeta",
            display_order=2,
        )
        PaymentMethodCategoryFactory(
            name="Beta",
            code="beta",
            display_order=1,
        )
        PaymentMethodCategoryFactory(
            name="Alpha",
            code="alpha",
            display_order=1,
        )

        result = list(PaymentMethodCategory.objects.all())

        assert [category.name for category in result] == [
            "Alpha",
            "Beta",
            "Zeta",
        ]

    def test_can_filter_by_active_status(self):
        active = PaymentMethodCategoryFactory(is_active=True)
        PaymentMethodCategoryFactory(is_active=False)

        result = PaymentMethodCategory.objects.filter(is_active=True)

        assert list(result) == [active]

    def test_can_filter_by_display_order(self):
        matching = PaymentMethodCategoryFactory(display_order=4)
        PaymentMethodCategoryFactory(display_order=8)

        result = PaymentMethodCategory.objects.filter(display_order=4)

        assert list(result) == [matching]

    def test_delete_removes_category(self):
        category = PaymentMethodCategoryFactory()
        category_id = category.pk

        category.delete()

        assert not PaymentMethodCategory.objects.filter(
            pk=category_id,
        ).exists()


class TestPaymentMethodCategoryDatabaseConstraints:
    def test_database_rejects_negative_display_order(self):
        category = PaymentMethodCategoryFactory.build(
            display_order=-1,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                category.save()

    def test_database_accepts_zero_display_order(self):
        category = PaymentMethodCategoryFactory(
            display_order=0,
        )

        assert category.display_order == 0

    def test_database_accepts_maximum_positive_small_integer(self):
        category = PaymentMethodCategoryFactory(
            display_order=65535,
        )

        assert category.display_order == 65535