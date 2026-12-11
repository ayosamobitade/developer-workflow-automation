import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_category import (
    PaymentProviderCategory,
)
from core.finance.payment_providers.tests.factories.payment_provider_category_factory import (
    PaymentProviderCategoryFactory,
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCategoryFactory:
    def test_factory_creates_valid_category(self):
        category = PaymentProviderCategoryFactory()

        assert category.pk is not None
        assert category.code
        assert category.name
        assert category.is_active is True
        assert category.is_system is False
        assert category.display_order == 0
        assert category.metadata == {}

    def test_factory_supports_overrides(self):
        category = PaymentProviderCategoryFactory(
            code="mobile-money",
            name="Mobile Money",
            description="Mobile money payment providers.",
            is_active=False,
            is_system=True,
            display_order=5,
            metadata={"region": "west-africa"},
        )

        assert category.code == "mobile-money"
        assert category.name == "Mobile Money"
        assert category.description == "Mobile money payment providers."
        assert category.is_active is False
        assert category.is_system is True
        assert category.display_order == 5
        assert category.metadata == {"region": "west-africa"}

    def test_factory_can_assign_providers(self):
        providers = PaymentProviderFactory.create_batch(2)

        category = PaymentProviderCategoryFactory(providers=providers)

        assert category.providers.count() == 2
        assert set(category.providers.all()) == set(providers)


class TestPaymentProviderCategoryFields:
    def test_primary_key_is_uuid(self):
        category = PaymentProviderCategoryFactory()

        assert category.pk is not None
        assert category.pk.version == 4

    def test_code_is_unique(self):
        first = PaymentProviderCategoryFactory(code="gateway")
        second = PaymentProviderCategoryFactory(code="processor")

        assert first.code != second.code

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCategoryFactory(code="gateway")

    def test_name_is_unique(self):
        PaymentProviderCategoryFactory(name="Payment Gateways")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCategoryFactory(name="Payment Gateways")

    def test_default_field_values(self):
        category = PaymentProviderCategoryFactory()

        assert category.description
        assert category.is_active is True
        assert category.is_system is False
        assert category.display_order == 0
        assert category.metadata == {}

    def test_blank_description_is_allowed(self):
        category = PaymentProviderCategoryFactory(description="")

        assert category.description == ""

    def test_blank_metadata_is_allowed(self):
        category = PaymentProviderCategoryFactory(metadata={})

        assert category.metadata == {}

    def test_created_at_and_updated_at_are_populated(self):
        category = PaymentProviderCategoryFactory()

        assert category.created_at is not None
        assert category.updated_at is not None

    def test_updated_at_changes_when_category_is_saved(self):
        category = PaymentProviderCategoryFactory()
        original_updated_at = category.updated_at

        category.name = "Updated Category"
        category.save()

        category.refresh_from_db()

        assert category.updated_at >= original_updated_at


class TestPaymentProviderCategoryNormalization:
    def test_save_normalizes_code_to_lowercase(self):
        category = PaymentProviderCategoryFactory(code="CARD-PAYMENTS")

        assert category.code == "card-payments"

    def test_save_strips_code_whitespace(self):
        category = PaymentProviderCategoryFactory(code="  card-payments  ")

        assert category.code == "card-payments"

    def test_save_strips_name_whitespace(self):
        category = PaymentProviderCategoryFactory(name="  Card Payments  ")

        assert category.name == "Card Payments"

    def test_save_normalizes_code_and_name_together(self):
        category = PaymentProviderCategoryFactory(
            code="  BANK-TRANSFER  ",
            name="  Bank Transfer  ",
        )

        assert category.code == "bank-transfer"
        assert category.name == "Bank Transfer"


class TestPaymentProviderCategoryValidation:
    def test_clean_accepts_valid_category(self):
        category = PaymentProviderCategoryFactory.build(
            code="valid-category",
            name="Valid Category",
            metadata={"key": "value"},
        )

        category.full_clean()

    def test_clean_rejects_non_dictionary_metadata(self):
        category = PaymentProviderCategoryFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            category.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_rejects_string_metadata(self):
        category = PaymentProviderCategoryFactory.build(
            metadata="invalid",
        )

        with pytest.raises(ValidationError) as exc_info:
            category.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_code(self):
        category = PaymentProviderCategoryFactory.build(code="   ")

        with pytest.raises(ValidationError):
            category.clean()

    def test_clean_rejects_whitespace_only_name(self):
        category = PaymentProviderCategoryFactory.build(name="   ")

        with pytest.raises(ValidationError):
            category.clean()

    def test_full_clean_rejects_invalid_metadata(self):
        category = PaymentProviderCategoryFactory.build(
            metadata=["not", "a", "dictionary"],
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_full_clean_rejects_duplicate_code(self):
        existing = PaymentProviderCategoryFactory()

        duplicate = PaymentProviderCategoryFactory.build(
            code=existing.code,
            name="Different Category",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_full_clean_rejects_duplicate_name(self):
        existing = PaymentProviderCategoryFactory()

        duplicate = PaymentProviderCategoryFactory.build(
            code="different-category",
            name=existing.name,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_save_does_not_automatically_call_full_clean(self):
        category = PaymentProviderCategoryFactory.build(
            metadata=["not", "a", "dictionary"],
        )

        category.save()

        category.refresh_from_db()
        assert category.metadata == ["not", "a", "dictionary"]


class TestPaymentProviderCategoryStringRepresentation:
    def test_string_representation_returns_name(self):
        category = PaymentProviderCategoryFactory(name="Payment Gateways")

        assert str(category) == "Payment Gateways"


class TestPaymentProviderCategoryRelationships:
    def test_category_can_have_multiple_providers(self):
        category = PaymentProviderCategoryFactory()
        providers = PaymentProviderFactory.create_batch(3)

        category.providers.add(*providers)

        assert category.providers.count() == 3
        assert set(category.providers.all()) == set(providers)

    def test_provider_can_belong_to_multiple_categories(self):
        provider = PaymentProviderFactory()
        first_category = PaymentProviderCategoryFactory()
        second_category = PaymentProviderCategoryFactory()

        first_category.providers.add(provider)
        second_category.providers.add(provider)

        assert provider.categories.count() == 2
        assert set(provider.categories.all()) == {
            first_category,
            second_category,
        }

    def test_category_can_exist_without_providers(self):
        category = PaymentProviderCategoryFactory()

        assert category.providers.count() == 0
        assert category.has_providers is False

    def test_removing_provider_does_not_delete_category(self):
        category = PaymentProviderCategoryFactory()
        provider = PaymentProviderFactory()
        category.providers.add(provider)

        category.providers.remove(provider)

        assert PaymentProviderCategory.objects.filter(pk=category.pk).exists()
        assert category.providers.count() == 0

    def test_deleting_provider_removes_many_to_many_relationship(self):
        category = PaymentProviderCategoryFactory()
        provider = PaymentProviderFactory()
        category.providers.add(provider)

        provider_id = provider.pk
        provider.delete()

        category.refresh_from_db()

        assert category.providers.count() == 0
        assert not category.providers.filter(pk=provider_id).exists()


class TestPaymentProviderCategoryProperties:
    def test_provider_count_returns_number_of_assigned_providers(self):
        category = PaymentProviderCategoryFactory()
        providers = PaymentProviderFactory.create_batch(3)
        category.providers.add(*providers)

        assert category.provider_count == 3

    def test_provider_count_returns_zero_without_providers(self):
        category = PaymentProviderCategoryFactory()

        assert category.provider_count == 0

    def test_active_provider_count_includes_active_and_enabled_providers(self):
        category = PaymentProviderCategoryFactory()

        active_provider = PaymentProviderFactory(
            is_active=True,
            is_enabled=True,
        )
        inactive_provider = PaymentProviderFactory(
            is_active=False,
            is_enabled=True,
        )
        disabled_provider = PaymentProviderFactory(
            is_active=True,
            is_enabled=False,
        )
        inactive_and_disabled_provider = PaymentProviderFactory(
            is_active=False,
            is_enabled=False,
        )

        category.providers.add(
            active_provider,
            inactive_provider,
            disabled_provider,
            inactive_and_disabled_provider,
        )

        assert category.active_provider_count == 1

    def test_active_provider_count_returns_zero_without_active_providers(self):
        category = PaymentProviderCategoryFactory()
        provider = PaymentProviderFactory(
            is_active=False,
            is_enabled=True,
        )
        category.providers.add(provider)

        assert category.active_provider_count == 0

    def test_has_providers_returns_true_when_providers_are_assigned(self):
        category = PaymentProviderCategoryFactory()
        category.providers.add(PaymentProviderFactory())

        assert category.has_providers is True

    def test_has_providers_returns_false_when_no_providers_are_assigned(self):
        category = PaymentProviderCategoryFactory()

        assert category.has_providers is False


class TestPaymentProviderCategoryOrderingAndMetadata:
    def test_categories_are_ordered_by_display_order_then_name(self):
        later = PaymentProviderCategoryFactory(
            display_order=2,
            name="Later Category",
        )
        second_alphabetically = PaymentProviderCategoryFactory(
            display_order=1,
            name="Zulu Category",
        )
        first_alphabetically = PaymentProviderCategoryFactory(
            display_order=1,
            name="Alpha Category",
        )

        categories = list(PaymentProviderCategory.objects.all())

        assert categories.index(first_alphabetically) < categories.index(
            second_alphabetically
        )
        assert categories.index(second_alphabetically) < categories.index(later)

    def test_metadata_stores_nested_json_values(self):
        metadata = {
            "regions": ["NG", "GH", "KE"],
            "settings": {
                "requires_review": True,
                "priority": 3,
            },
        }
        category = PaymentProviderCategoryFactory(metadata=metadata)

        category.refresh_from_db()

        assert category.metadata == metadata

    def test_metadata_uses_independent_default_dictionary(self):
        first = PaymentProviderCategoryFactory()
        second = PaymentProviderCategoryFactory()

        first.metadata["custom"] = True
        first.save(update_fields=["metadata"])

        second.refresh_from_db()

        assert second.metadata == {}

    def test_display_order_accepts_zero(self):
        category = PaymentProviderCategoryFactory(display_order=0)

        assert category.display_order == 0

    def test_display_order_accepts_positive_integer(self):
        category = PaymentProviderCategoryFactory(display_order=25)

        assert category.display_order == 25


class TestPaymentProviderCategoryDatabaseConstraints:
    def test_database_rejects_empty_code(self):
        category = PaymentProviderCategoryFactory.build(code="")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                category.save()

    def test_database_rejects_empty_name(self):
        category = PaymentProviderCategoryFactory.build(name="")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                category.save()

    def test_database_rejects_duplicate_code(self):
        existing = PaymentProviderCategoryFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCategory.objects.create(
                    code=existing.code,
                    name="Another Category",
                )

    def test_database_rejects_duplicate_name(self):
        existing = PaymentProviderCategoryFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCategory.objects.create(
                    code="another-category",
                    name=existing.name,
                )


class TestPaymentProviderCategoryModelMetadata:
    def test_model_ordering(self):
        assert PaymentProviderCategory._meta.ordering == (
            "display_order",
            "name",
        )

    def test_verbose_names(self):
        assert PaymentProviderCategory._meta.verbose_name == (
            "Payment Provider Category"
        )
        assert PaymentProviderCategory._meta.verbose_name_plural == (
            "Payment Provider Categories"
        )

    def test_expected_database_indexes_exist(self):
        index_names = {
            index.name
            for index in PaymentProviderCategory._meta.indexes
        }

        assert "pp_cat_active_order_idx" in index_names
        assert "pp_cat_system_active_idx" in index_names

    def test_expected_database_constraints_exist(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderCategory._meta.constraints
        }

        assert "pp_cat_code_not_empty" in constraint_names
        assert "pp_cat_name_not_empty" in constraint_names

    def test_provider_relationship_configuration(self):
        field = PaymentProviderCategory._meta.get_field("providers")

        assert field.many_to_many is True
        assert field.remote_field.related_name == "categories"
        assert field.blank is True