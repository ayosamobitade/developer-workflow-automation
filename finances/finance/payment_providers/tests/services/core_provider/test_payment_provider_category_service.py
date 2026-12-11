import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.core_provider.payment_provider_category import (
    PaymentProviderCategory,
)
from core.finance.payment_providers.services.core_provider import (
    payment_provider_category_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_category_factory import (
    PaymentProviderCategoryFactory,
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def category():
    return PaymentProviderCategoryFactory()


@pytest.fixture
def second_category():
    return PaymentProviderCategoryFactory()


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def second_provider():
    return PaymentProviderFactory()


class TestCreatePaymentProviderCategory:
    def test_creates_category_with_required_fields(self):
        category = service.create_payment_provider_category(
            code="new-gateway",
            name="New Gateway",
        )

        assert isinstance(category, PaymentProviderCategory)
        assert category.pk is not None
        assert category.code == "new-gateway"
        assert category.name == "New Gateway"
        assert category.is_active is True
        assert category.is_system is False
        assert category.display_order == 0
        assert category.metadata == {}

    def test_normalizes_code_and_name(self):
        category = service.create_payment_provider_category(
            code="  NEW-GATEWAY  ",
            name="  New Gateway  ",
        )

        assert category.code == "new-gateway"
        assert category.name == "New Gateway"

    def test_accepts_additional_mutable_fields(self):
        category = service.create_payment_provider_category(
            code="mobile-money",
            name="Mobile Money",
            description="Mobile money providers.",
            is_active=False,
            is_system=True,
            display_order=10,
            metadata={"region": "west-africa"},
        )

        assert category.description == "Mobile money providers."
        assert category.is_active is False
        assert category.is_system is True
        assert category.display_order == 10
        assert category.metadata == {"region": "west-africa"}

    def test_rejects_missing_code(self):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.create_payment_provider_category(name="Missing Code")

    def test_rejects_missing_name(self):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.create_payment_provider_category(code="missing-name")

    def test_rejects_duplicate_code(self, category):
        with pytest.raises((ValidationError, IntegrityError)):
            with transaction.atomic():
                service.create_payment_provider_category(
                    code=category.code,
                    name="Another Category",
                )

    def test_rejects_duplicate_name(self, category):
        with pytest.raises((ValidationError, IntegrityError)):
            with transaction.atomic():
                service.create_payment_provider_category(
                    code="another-category",
                    name=category.name,
                )

    def test_rejects_unknown_fields(self):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.create_payment_provider_category(
                code="unknown-field",
                name="Unknown Field",
                unsupported_attribute=True,
            )

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.create_payment_provider_category(
                code="invalid-metadata",
                name="Invalid Metadata",
                metadata=["not", "a", "dictionary"],
            )

    def test_can_create_category_without_providers(self):
        category = service.create_payment_provider_category(
            code="empty-category",
            name="Empty Category",
        )

        assert category.providers.count() == 0
        assert category.has_providers is False


class TestUpdatePaymentProviderCategory:
    def test_updates_category_fields(self, category):
        updated = service.update_payment_provider_category(
            category,
            {
                "code": "updated-category",
                "name": "Updated Category",
                "description": "Updated description.",
                "is_active": False,
                "is_system": True,
                "display_order": 5,
                "metadata": {"updated": True},
            },
        )

        category.refresh_from_db()

        assert updated.pk == category.pk
        assert category.code == "updated-category"
        assert category.name == "Updated Category"
        assert category.description == "Updated description."
        assert category.is_active is False
        assert category.is_system is True
        assert category.display_order == 5
        assert category.metadata == {"updated": True}

    def test_normalizes_updated_code_and_name(self, category):
        service.update_payment_provider_category(
            category,
            {
                "code": "  UPDATED-CODE  ",
                "name": "  Updated Name  ",
            },
        )

        category.refresh_from_db()

        assert category.code == "updated-code"
        assert category.name == "Updated Name"

    def test_updates_only_supplied_fields(self, category):
        original_name = category.name
        original_description = category.description

        service.update_payment_provider_category(
            category,
            {"description": "Changed description."},
        )

        category.refresh_from_db()

        assert category.description == "Changed description."
        assert category.name == original_name
        assert category.code
        assert category.is_active is True
        assert category.is_system is False
        assert category.metadata == {}

    def test_accepts_empty_update_data(self, category):
        original_name = category.name

        updated = service.update_payment_provider_category(category, {})

        category.refresh_from_db()

        assert updated.pk == category.pk
        assert category.name == original_name

    def test_rejects_unknown_update_fields(self, category):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.update_payment_provider_category(
                category,
                {"unknown_field": "value"},
            )

    def test_rejects_invalid_metadata(self, category):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.update_payment_provider_category(
                category,
                {"metadata": ["invalid"]},
            )

    def test_rejects_duplicate_code(self, category, second_category):
        with pytest.raises((ValidationError, IntegrityError)):
            with transaction.atomic():
                service.update_payment_provider_category(
                    category,
                    {"code": second_category.code},
                )

    def test_rejects_duplicate_name(self, category, second_category):
        with pytest.raises((ValidationError, IntegrityError)):
            with transaction.atomic():
                service.update_payment_provider_category(
                    category,
                    {"name": second_category.name},
                )

    def test_persists_updated_instance(self, category):
        service.update_payment_provider_category(
            category,
            {"description": "Persisted update."},
        )

        assert PaymentProviderCategory.objects.get(pk=category.pk).description == (
            "Persisted update."
        )

    def test_updates_by_id(self, category):
        updated = service.update_payment_provider_category_by_id(
            category.pk,
            {"name": "Updated Through ID"},
        )

        category.refresh_from_db()

        assert updated.pk == category.pk
        assert category.name == "Updated Through ID"

    def test_update_by_id_rejects_missing_category(self):
        with pytest.raises(PaymentProviderCategory.DoesNotExist):
            service.update_payment_provider_category_by_id(
                "00000000-0000-0000-0000-000000000001",
                {"name": "Missing"},
            )


class TestDeletePaymentProviderCategory:
    def test_deletes_category_instance(self, category):
        category_id = category.pk

        result = service.delete_payment_provider_category(category)

        assert result is True
        assert not PaymentProviderCategory.objects.filter(pk=category_id).exists()

    def test_deletes_category_by_id(self, category):
        category_id = category.pk

        result = service.delete_payment_provider_category_by_id(category_id)

        assert result is True
        assert not PaymentProviderCategory.objects.filter(pk=category_id).exists()

    def test_delete_by_id_handles_missing_category(self):
        result = service.delete_payment_provider_category_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is False

    def test_deleting_category_does_not_delete_assigned_providers(
        self,
        category,
        provider,
    ):
        category.providers.add(provider)

        service.delete_payment_provider_category(category)

        assert provider.__class__.objects.filter(pk=provider.pk).exists()


class TestPaymentProviderCategoryRetrieval:
    def test_gets_category_by_id(self, category):
        result = service.get_payment_provider_category(category.pk)

        assert result.pk == category.pk

    def test_gets_category_by_code(self, category):
        result = service.get_payment_provider_category_by_code(category.code)

        assert result.pk == category.pk

    def test_gets_category_by_name(self, category):
        result = service.get_payment_provider_category_by_name(category.name)

        assert result.pk == category.pk

    def test_returns_none_for_unknown_code(self):
        result = service.get_payment_provider_category_by_code(
            "category-that-does-not-exist"
        )

        assert result is None

    def test_returns_none_for_unknown_name(self):
        result = service.get_payment_provider_category_by_name(
            "Category That Does Not Exist"
        )

        assert result is None

    def test_returns_none_for_unknown_id(self):
        result = service.get_payment_provider_category(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_gets_all_categories(self, category, second_category):
        result = service.get_all_payment_provider_categories()

        assert category in result
        assert second_category in result

    def test_gets_active_categories(self, category):
        inactive = PaymentProviderCategoryFactory(is_active=False)

        result = service.get_active_payment_provider_categories()

        assert category in result
        assert inactive not in result

    def test_gets_inactive_categories(self):
        inactive = PaymentProviderCategoryFactory(is_active=False)
        active = PaymentProviderCategoryFactory(is_active=True)

        result = service.get_inactive_payment_provider_categories()

        assert inactive in result
        assert active not in result

    def test_gets_system_categories(self):
        system = PaymentProviderCategoryFactory(is_system=True)
        custom = PaymentProviderCategoryFactory(is_system=False)

        result = service.get_system_payment_provider_categories()

        assert system in result
        assert custom not in result

    def test_gets_custom_categories(self):
        system = PaymentProviderCategoryFactory(is_system=True)
        custom = PaymentProviderCategoryFactory(is_system=False)

        result = service.get_custom_payment_provider_categories()

        assert custom in result
        assert system not in result

    def test_filters_categories(self, category, second_category):
        result = service.filter_payment_provider_categories(
            {"is_active": True}
        )

        assert category in result
        assert second_category in result

    def test_counts_categories(self, category, second_category):
        assert service.get_payment_provider_category_count() >= 2

    def test_searches_categories(self, category):
        result = service.search_payment_provider_categories(category.name)

        assert category in result

    def test_search_returns_empty_queryset_for_no_match(self):
        result = service.search_payment_provider_categories(
            "no-category-should-match-this-search"
        )

        assert not result.exists()

    def test_export_returns_queryset(self, category):
        result = service.get_payment_provider_categories_for_export()

        assert category in result
        assert hasattr(result, "iterator")


class TestPaymentProviderCategoryProviderAssignments:
    def test_assigns_providers_to_category(self, category, provider, second_provider):
        result = service.assign_payment_providers_to_category(
            category,
            [provider, second_provider],
        )

        category.refresh_from_db()

        assert provider in category.providers.all()
        assert second_provider in category.providers.all()
        assert result is not None

    def test_replaces_category_providers(
        self,
        category,
        provider,
        second_provider,
    ):
        category.providers.add(provider)

        service.replace_payment_providers_for_category(
            category,
            [second_provider],
        )

        assert list(category.providers.all()) == [second_provider]

    def test_removes_selected_providers(
        self,
        category,
        provider,
        second_provider,
    ):
        category.providers.add(provider, second_provider)

        service.remove_payment_providers_from_category(
            category,
            [provider],
        )

        assert provider not in category.providers.all()
        assert second_provider in category.providers.all()

    def test_clears_all_category_providers(
        self,
        category,
        provider,
        second_provider,
    ):
        category.providers.add(provider, second_provider)

        service.clear_payment_provider_category_providers(category)

        assert category.providers.count() == 0

    def test_gets_categories_for_provider(self, category, second_category, provider):
        category.providers.add(provider)

        result = service.get_payment_provider_categories_for_provider(provider)

        assert category in result
        assert second_category not in result

    def test_gets_categories_with_providers(self, category, provider):
        category.providers.add(provider)
        empty_category = PaymentProviderCategoryFactory()

        result = service.get_payment_provider_categories_with_providers()

        assert category in result
        assert empty_category not in result

    def test_gets_categories_without_providers(self, category, provider):
        category.providers.add(provider)
        empty_category = PaymentProviderCategoryFactory()

        result = service.get_payment_provider_categories_without_providers()

        assert empty_category in result
        assert category not in result

    def test_gets_categories_with_active_providers(self, category, provider):
        provider.is_active = True
        provider.is_enabled = True
        provider.save(update_fields=["is_active", "is_enabled"])
        category.providers.add(provider)

        result = service.get_payment_provider_categories_with_active_providers()

        assert category in result

    def test_gets_categories_without_active_providers(self, category, provider):
        provider.is_active = False
        provider.save(update_fields=["is_active"])
        category.providers.add(provider)
        empty_category = PaymentProviderCategoryFactory()

        result = service.get_payment_provider_categories_without_active_providers()

        assert category in result
        assert empty_category in result


class TestPaymentProviderCategoryStateChanges:
    def test_activates_category(self, category):
        category.is_active = False
        category.save(update_fields=["is_active"])

        result = service.activate_payment_provider_category(category)

        category.refresh_from_db()

        assert result.is_active is True
        assert category.is_active is True

    def test_deactivates_category(self, category):
        result = service.deactivate_payment_provider_category(category)

        category.refresh_from_db()

        assert result.is_active is False
        assert category.is_active is False

    def test_marks_category_as_system(self, category):
        result = service.mark_payment_provider_category_as_system(category)

        category.refresh_from_db()

        assert result.is_system is True
        assert category.is_system is True

    def test_marks_category_as_custom(self, category):
        category.is_system = True
        category.save(update_fields=["is_system"])

        result = service.mark_payment_provider_category_as_custom(category)

        category.refresh_from_db()

        assert result.is_system is False
        assert category.is_system is False

    def test_updates_display_order(self, category):
        result = service.update_payment_provider_category_display_order(
            category,
            25,
        )

        category.refresh_from_db()

        assert result.display_order == 25
        assert category.display_order == 25

    def test_rejects_negative_display_order(self, category):
        with pytest.raises((ValidationError, ValueError, IntegrityError)):
            with transaction.atomic():
                service.update_payment_provider_category_display_order(
                    category,
                    -1,
                )


class TestPaymentProviderCategoryMetadata:
    def test_replaces_metadata(self, category):
        metadata = {"region": "africa", "priority": 2}

        result = service.update_payment_provider_category_metadata(
            category,
            metadata,
        )

        category.refresh_from_db()

        assert result.metadata == metadata
        assert category.metadata == metadata

    def test_merges_metadata(self, category):
        category.metadata = {"existing": True, "shared": "old"}
        category.save(update_fields=["metadata"])

        result = service.merge_payment_provider_category_metadata(
            category,
            {"added": "value", "shared": "new"},
        )

        category.refresh_from_db()

        assert result.metadata == {
            "existing": True,
            "shared": "new",
            "added": "value",
        }
        assert category.metadata == result.metadata

    def test_rejects_non_dictionary_metadata(self, category):
        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.update_payment_provider_category_metadata(
                category,
                ["not", "a", "dictionary"],
            )

    def test_metadata_merge_preserves_existing_values(self, category):
        category.metadata = {"existing": "value"}
        category.save(update_fields=["metadata"])

        service.merge_payment_provider_category_metadata(
            category,
            {"additional": "value"},
        )

        category.refresh_from_db()

        assert category.metadata == {
            "existing": "value",
            "additional": "value",
        }


class TestPaymentProviderCategoryCountsAndExistence:
    def test_returns_provider_count(self, category, provider, second_provider):
        category.providers.add(provider, second_provider)

        assert service.get_payment_provider_category_provider_count(category) == 2

    def test_returns_active_provider_count(self, category, provider, second_provider):
        provider.is_active = True
        provider.is_enabled = True
        provider.save(update_fields=["is_active", "is_enabled"])

        second_provider.is_active = False
        second_provider.save(update_fields=["is_active"])

        category.providers.add(provider, second_provider)

        assert (
            service.get_payment_provider_category_active_provider_count(category)
            == 1
        )

    def test_reports_category_has_providers(self, category, provider):
        category.providers.add(provider)

        assert service.payment_provider_category_has_providers(category) is True

    def test_reports_category_without_providers(self, category):
        assert service.payment_provider_category_has_providers(category) is False

    def test_checks_category_existence_by_code(self, category):
        assert service.payment_provider_category_exists(code=category.code) is True

    def test_checks_category_existence_by_name(self, category):
        assert service.payment_provider_category_exists(name=category.name) is True

    def test_reports_nonexistent_category(self):
        assert (
            service.payment_provider_category_exists(
                code="missing-category-code"
            )
            is False
        )

    def test_exists_with_multiple_filters_uses_all_filters(self, category):
        assert (
            service.payment_provider_category_exists(
                code=category.code,
                name=category.name,
            )
            is True
        )

        assert (
            service.payment_provider_category_exists(
                code=category.code,
                name="Different Name",
            )
            is False
        )


class TestPaymentProviderCategoryTransactions:
    def test_failed_update_does_not_persist_invalid_data(self, category):
        original_name = category.name

        with pytest.raises((ValidationError, IntegrityError, ValueError)):
            with transaction.atomic():
                service.update_payment_provider_category(
                    category,
                    {
                        "name": " ",
                        "metadata": ["invalid"],
                    },
                )

        category.refresh_from_db()

        assert category.name == original_name
        assert category.metadata == {}

    def test_failed_provider_assignment_does_not_remove_existing_assignments(
        self,
        category,
        provider,
    ):
        category.providers.add(provider)

        with pytest.raises((ValidationError, TypeError, ValueError)):
            service.replace_payment_providers_for_category(
                category,
                [object()],
            )

        assert provider in category.providers.all()

    def test_multiple_categories_can_share_a_provider(
        self,
        category,
        second_category,
        provider,
    ):
        category.providers.add(provider)
        second_category.providers.add(provider)

        assert provider.categories.filter(pk=category.pk).exists()
        assert provider.categories.filter(pk=second_category.pk).exists()