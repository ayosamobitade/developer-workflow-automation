import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodTypeCreation:
    def test_factory_creates_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert isinstance(payment_method_type, PaymentMethodType)
        assert payment_method_type.pk is not None
        assert isinstance(payment_method_type.pk, uuid.UUID)

    def test_factory_creates_unique_codes_and_names(self):
        first = PaymentMethodTypeFactory()
        second = PaymentMethodTypeFactory()

        assert first.code != second.code
        assert first.name != second.name

    def test_default_field_values(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type.display_name == payment_method_type.name
        assert payment_method_type.display_order >= 0
        assert payment_method_type.is_active is True
        assert payment_method_type.slug

    def test_factory_assigns_category(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type.category is not None
        assert payment_method_type.category_id is not None

    def test_explicit_values_are_preserved(self):
        category = PaymentMethodCategoryFactory()
        payment_method_type = PaymentMethodTypeFactory(
            category=category,
            name="Bank Transfer",
            code="bank_transfer",
            slug="bank-transfer-custom",
            display_name="Bank Transfer",
            description="Transfer funds directly from a bank account.",
            display_order=5,
            is_active=False,
        )

        assert payment_method_type.category == category
        assert payment_method_type.name == "Bank Transfer"
        assert payment_method_type.code == "bank_transfer"
        assert payment_method_type.slug == "bank-transfer-custom"
        assert payment_method_type.display_name == "Bank Transfer"
        assert payment_method_type.description == (
            "Transfer funds directly from a bank account."
        )
        assert payment_method_type.display_order == 5
        assert payment_method_type.is_active is False

    def test_created_and_updated_timestamps_are_populated(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type.created_at is not None
        assert payment_method_type.updated_at is not None
        assert payment_method_type.created_at <= timezone.now()
        assert payment_method_type.updated_at <= timezone.now()

    def test_factory_can_create_inactive_type(self):
        payment_method_type = PaymentMethodTypeFactory(is_active=False)

        assert payment_method_type.is_active is False


class TestPaymentMethodTypeSlugGeneration:
    def test_slug_is_generated_from_category_code_and_type_code(self):
        payment_method_type = PaymentMethodTypeFactory(
            code="bank_transfer",
            slug="",
        )

        expected_slug = slugify(
            f"{payment_method_type.category.code}-bank_transfer"
        )

        assert payment_method_type.slug == expected_slug

    def test_explicit_slug_is_not_overwritten(self):
        payment_method_type = PaymentMethodTypeFactory(
            slug="custom-payment-type-slug",
        )

        assert payment_method_type.slug == "custom-payment-type-slug"

    def test_slug_is_generated_when_name_contains_special_characters(self):
        category = PaymentMethodCategoryFactory()
        payment_method_type = PaymentMethodType(
            category=category,
            name="Credit & Debit Cards",
            code="credit_debit_cards",
        )

        payment_method_type.save()

        assert payment_method_type.slug == slugify(
            f"{category.code}-credit_debit_cards"
        )

    def test_slug_collision_generates_a_unique_fallback_slug(self):
        first = PaymentMethodTypeFactory(
            code="shared_code",
            slug="shared-payment-type-slug",
        )
        second = PaymentMethodTypeFactory(
            category=first.category,
            code="another_code",
            slug="",
        )

        second.slug = first.slug
        second.save()

        second.refresh_from_db()

        assert second.slug != first.slug

    def test_slug_is_not_regenerated_when_already_set(self):
        payment_method_type = PaymentMethodTypeFactory(
            slug="original-payment-type-slug",
        )

        payment_method_type.name = "Updated Payment Type"
        payment_method_type.save()
        payment_method_type.refresh_from_db()

        assert payment_method_type.slug == "original-payment-type-slug"


class TestPaymentMethodTypeDisplayName:
    def test_display_name_defaults_to_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Virtual Account",
            display_name="",
        )

        assert payment_method_type.display_name == "Virtual Account"

    def test_explicit_display_name_is_preserved(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Debit Card",
            display_name="Debit Card Payment",
        )

        assert payment_method_type.display_name == "Debit Card Payment"

    def test_empty_display_name_is_repopulated_on_save(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Mobile Money",
        )

        payment_method_type.display_name = ""
        payment_method_type.save()
        payment_method_type.refresh_from_db()

        assert payment_method_type.display_name == payment_method_type.name


class TestPaymentMethodTypeValidation:
    @pytest.mark.parametrize(
        "invalid_code",
        [
            "",
            "BankTransfer",
            "1bank_transfer",
            "_bank_transfer",
            "bank-transfer",
            "bank transfer",
            "bank.transfer",
        ],
    )
    def test_invalid_code_fails_validation(self, invalid_code):
        payment_method_type = PaymentMethodTypeFactory.build(
            code=invalid_code,
        )

        with pytest.raises(ValidationError):
            payment_method_type.full_clean()

    @pytest.mark.parametrize(
        "valid_code",
        [
            "bank",
            "bank_transfer",
            "card2",
            "ussd_payment",
            "wallet123",
        ],
    )
    def test_valid_code_passes_field_validation(self, valid_code):
        payment_method_type = PaymentMethodTypeFactory.build(
            code=valid_code,
        )

        payment_method_type.full_clean(
            validate_unique=False,
            validate_constraints=False,
        )

    def test_name_is_required(self):
        payment_method_type = PaymentMethodTypeFactory.build(name="")

        with pytest.raises(ValidationError):
            payment_method_type.full_clean()

    def test_category_is_required(self):
        payment_method_type = PaymentMethodType(
            category=None,
            name="Bank Transfer",
            code="bank_transfer",
        )

        with pytest.raises(ValidationError):
            payment_method_type.full_clean()

    def test_negative_display_order_fails_model_validation(self):
        payment_method_type = PaymentMethodTypeFactory.build(
            display_order=-1,
        )

        with pytest.raises(ValidationError):
            payment_method_type.full_clean()

    def test_duplicate_name_in_same_category_fails_validation(self):
        existing = PaymentMethodTypeFactory(
            name="Bank Transfer",
            code="bank_transfer",
        )
        duplicate = PaymentMethodTypeFactory.build(
            category=existing.category,
            name=existing.name,
            code="another_transfer_code",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_duplicate_code_in_same_category_fails_validation(self):
        existing = PaymentMethodTypeFactory(
            name="Bank Transfer",
            code="bank_transfer",
        )
        duplicate = PaymentMethodTypeFactory.build(
            category=existing.category,
            name="Different Transfer",
            code=existing.code,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_name_and_code_are_allowed_in_different_categories(self):
        first_category = PaymentMethodCategoryFactory()
        second_category = PaymentMethodCategoryFactory()

        first = PaymentMethodTypeFactory(
            category=first_category,
            name="Bank Transfer",
            code="bank_transfer",
        )
        second = PaymentMethodTypeFactory(
            category=second_category,
            name="Bank Transfer",
            code="bank_transfer",
        )

        assert first.pk != second.pk
        assert first.category_id != second.category_id


class TestPaymentMethodTypeDatabaseConstraints:
    def test_category_and_name_combination_is_unique(self):
        existing = PaymentMethodTypeFactory(
            name="Credit Card",
            code="credit_card",
        )

        duplicate = PaymentMethodType(
            category=existing.category,
            name=existing.name,
            code="another_card_code",
            slug="another-card-slug",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_category_and_code_combination_is_unique(self):
        existing = PaymentMethodTypeFactory(
            name="Credit Card",
            code="credit_card",
        )

        duplicate = PaymentMethodType(
            category=existing.category,
            name="Debit Card",
            code=existing.code,
            slug="another-card-slug",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_slug_is_globally_unique(self):
        existing = PaymentMethodTypeFactory(
            slug="globally-unique-payment-type",
        )
        category = PaymentMethodCategoryFactory()

        duplicate = PaymentMethodType(
            category=category,
            name="Another Payment Type",
            code="another_payment_type",
            slug=existing.slug,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_negative_display_order_is_rejected_by_database(self):
        payment_method_type = PaymentMethodTypeFactory.build(
            display_order=-1,
        )

        with pytest.raises((IntegrityError, ValueError)):
            with transaction.atomic():
                payment_method_type.save()

    def test_primary_key_is_unique(self):
        first = PaymentMethodTypeFactory()
        duplicate = PaymentMethodType(
            id=first.pk,
            category=PaymentMethodCategoryFactory(),
            name="Another Type",
            code="another_type",
            slug="another-type-unique",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save(force_insert=True)


class TestPaymentMethodTypeOrdering:
    def test_queryset_uses_model_default_ordering(self):
        category = PaymentMethodCategoryFactory()
        later = PaymentMethodTypeFactory(
            category=category,
            name="Later Type",
            code="later_type",
            display_order=10,
        )
        earlier = PaymentMethodTypeFactory(
            category=category,
            name="Earlier Type",
            code="earlier_type",
            display_order=1,
        )

        results = list(
            PaymentMethodType.objects.filter(category=category)
        )

        assert results.index(earlier) < results.index(later)

    def test_ordering_uses_category_display_order_first(self):
        first_category = PaymentMethodCategoryFactory(display_order=1)
        second_category = PaymentMethodCategoryFactory(display_order=5)

        second_category_type = PaymentMethodTypeFactory(
            category=second_category,
            name="A Type",
            code="second_category_type",
            display_order=0,
        )
        first_category_type = PaymentMethodTypeFactory(
            category=first_category,
            name="Z Type",
            code="first_category_type",
            display_order=100,
        )

        results = list(
            PaymentMethodType.objects.filter(
                pk__in=[
                    first_category_type.pk,
                    second_category_type.pk,
                ]
            )
        )

        assert results.index(first_category_type) < results.index(
            second_category_type
        )

    def test_ordering_uses_name_after_matching_category_and_display_order(self):
        category = PaymentMethodCategoryFactory()

        z_type = PaymentMethodTypeFactory(
            category=category,
            name="Zebra Payment",
            code="zebra_payment",
            display_order=2,
        )
        a_type = PaymentMethodTypeFactory(
            category=category,
            name="Alpha Payment",
            code="alpha_payment",
            display_order=2,
        )

        results = list(
            PaymentMethodType.objects.filter(
                pk__in=[z_type.pk, a_type.pk]
            )
        )

        assert results.index(a_type) < results.index(z_type)


class TestPaymentMethodTypeRelationships:
    def test_category_reverse_relation_contains_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        assert payment_method_type in list(
            payment_method_type.category.payment_method_types.all()
        )

    def test_category_is_protected_from_deletion(self):
        payment_method_type = PaymentMethodTypeFactory()
        category = payment_method_type.category

        with pytest.raises(ProtectedError):
            category.delete()

    def test_category_can_be_changed(self):
        payment_method_type = PaymentMethodTypeFactory()
        new_category = PaymentMethodCategoryFactory()

        payment_method_type.category = new_category
        payment_method_type.save()
        payment_method_type.refresh_from_db()

        assert payment_method_type.category_id == new_category.pk


class TestPaymentMethodTypeMethods:
    def test_string_representation_uses_category_and_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Bank Transfer",
            display_name="",
        )

        assert str(payment_method_type) == (
            f"{payment_method_type.category.name}: Bank Transfer"
        )

    def test_string_representation_uses_display_name_when_available(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Bank Transfer",
            display_name="Bank Transfer Payment",
        )

        assert str(payment_method_type) == (
            f"{payment_method_type.category.name}: "
            "Bank Transfer Payment"
        )

    def test_string_representation_reflects_updated_display_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Credit Card",
            display_name="",
        )

        payment_method_type.display_name = "Card Payment"
        payment_method_type.save()

        assert str(payment_method_type) == (
            f"{payment_method_type.category.name}: Card Payment"
        )


class TestPaymentMethodTypePersistence:
    def test_saved_fields_persist_after_refresh(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Direct Debit",
            code="direct_debit",
            display_name="Direct Debit Payment",
            description="Debit from a linked account.",
            display_order=7,
            is_active=False,
        )

        payment_method_type.refresh_from_db()

        assert payment_method_type.name == "Direct Debit"
        assert payment_method_type.code == "direct_debit"
        assert payment_method_type.display_name == "Direct Debit Payment"
        assert payment_method_type.description == "Debit from a linked account."
        assert payment_method_type.display_order == 7
        assert payment_method_type.is_active is False

    def test_updated_at_changes_after_save(self):
        payment_method_type = PaymentMethodTypeFactory()
        original_updated_at = payment_method_type.updated_at

        payment_method_type.description = "Updated description"
        payment_method_type.save()
        payment_method_type.refresh_from_db()

        assert payment_method_type.updated_at >= original_updated_at

    def test_category_deletion_is_blocked_while_types_exist(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ProtectedError):
            payment_method_type.category.delete()

        assert PaymentMethodType.objects.filter(
            pk=payment_method_type.pk
        ).exists()

    def test_type_can_be_deleted_without_deleting_category(self):
        payment_method_type = PaymentMethodTypeFactory()
        category = payment_method_type.category

        payment_method_type.delete()

        assert not PaymentMethodType.objects.filter(
            pk=payment_method_type.pk
        ).exists()
        assert category.__class__.objects.filter(pk=category.pk).exists()