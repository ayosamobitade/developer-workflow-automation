from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)
from core.finance.payment_providers.services.core_provider import (
    payment_provider_service as service,
)


pytestmark = pytest.mark.django_db


def create_provider(**overrides):
    provider_type = overrides.pop(
        "provider_type",
        PaymentProviderTypeFactory(),
    )
    defaults = {
        "code": f"provider-{uuid4().hex[:12]}",
        "name": "Test Payment Provider",
        "provider_type": provider_type,
        "integration_mode": PaymentProvider.IntegrationMode.API,
        "is_active": True,
        "is_enabled": False,
        "is_test_mode_supported": True,
        "is_live_mode_supported": True,
        "is_system": False,
        "display_order": 0,
        "metadata": {},
    }
    defaults.update(overrides)
    return PaymentProvider.objects.create(**defaults)


def provider_ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestCreatePaymentProvider:
    def test_creates_provider_with_valid_data(self):
        provider_type = PaymentProviderTypeFactory()

        provider = service.create_payment_provider(
            code="  TEST-GATEWAY  ",
            name="  Test Gateway  ",
            legal_name="  Test Gateway Limited  ",
            provider_type=provider_type,
        )

        assert provider.pk is not None
        assert provider.code == "test-gateway"
        assert provider.name == "Test Gateway"
        assert provider.legal_name == "Test Gateway Limited"
        assert provider.provider_type == provider_type
        assert PaymentProvider.objects.filter(pk=provider.pk).exists()

    def test_normalizes_optional_none_values_to_empty_strings(self):
        provider = service.create_payment_provider(
            code="optional-fields",
            name="Optional Fields",
            provider_type=PaymentProviderTypeFactory(),
            legal_name=None,
            description=None,
            website_url=None,
            documentation_url=None,
            support_email=None,
            support_phone=None,
            logo_url=None,
        )

        assert provider.legal_name == ""
        assert provider.description == ""
        assert provider.website_url == ""
        assert provider.documentation_url == ""
        assert provider.support_email == ""
        assert provider.support_phone == ""
        assert provider.logo_url == ""

    def test_accepts_provider_type_id(self):
        provider_type = PaymentProviderTypeFactory()

        provider = service.create_payment_provider(
            code="type-id-provider",
            name="Type ID Provider",
            provider_type_id=provider_type.pk,
        )

        assert provider.provider_type_id == provider_type.pk

    def test_accepts_matching_provider_type_and_provider_type_id(self):
        provider_type = PaymentProviderTypeFactory()

        provider = service.create_payment_provider(
            code="matching-type-provider",
            name="Matching Type Provider",
            provider_type=provider_type,
            provider_type_id=provider_type.pk,
        )

        assert provider.provider_type_id == provider_type.pk

    def test_rejects_conflicting_provider_type_values(self):
        first_type = PaymentProviderTypeFactory()
        second_type = PaymentProviderTypeFactory()

        with pytest.raises(ValidationError, match="Conflicting"):
            service.create_payment_provider(
                code="conflicting-type-provider",
                name="Conflicting Type Provider",
                provider_type=first_type,
                provider_type_id=second_type.pk,
            )

    @pytest.mark.parametrize(
        "data",
        [
            {},
            {"code": "missing-name"},
            {"name": "Missing Code"},
        ],
    )
    def test_rejects_missing_required_fields(self, data):
        with pytest.raises(ValidationError):
            service.create_payment_provider(**data)

    def test_rejects_non_mapping_input(self):
        with pytest.raises(ValidationError):
            service._validate_provider_data(["invalid"])

    def test_rejects_unknown_fields(self):
        with pytest.raises(ValidationError, match="Unsupported"):
            service.create_payment_provider(
                code="unknown-field",
                name="Unknown Field",
                provider_type=PaymentProviderTypeFactory(),
                unsupported_field="value",
            )

    @pytest.mark.parametrize("code", ["", "   "])
    def test_rejects_empty_provider_code(self, code):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code=code,
                name="Empty Code",
                provider_type=PaymentProviderTypeFactory(),
            )

    @pytest.mark.parametrize("name", ["", "   "])
    def test_rejects_empty_provider_name(self, name):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code=f"empty-name-{uuid4().hex[:8]}",
                name=name,
                provider_type=PaymentProviderTypeFactory(),
            )

    def test_rejects_non_string_string_fields(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="invalid-name-type",
                name=123,
                provider_type=PaymentProviderTypeFactory(),
            )

    @pytest.mark.parametrize(
        "field",
        [
            "is_active",
            "is_enabled",
            "is_test_mode_supported",
            "is_live_mode_supported",
            "is_system",
        ],
    )
    def test_rejects_non_boolean_boolean_fields(self, field):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code=f"invalid-{field}",
                name="Invalid Boolean",
                provider_type=PaymentProviderTypeFactory(),
                **{field: "true"},
            )

    @pytest.mark.parametrize("display_order", [-1, 1.5, True, "2"])
    def test_rejects_invalid_display_order(self, display_order):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code=f"invalid-order-{uuid4().hex[:8]}",
                name="Invalid Display Order",
                provider_type=PaymentProviderTypeFactory(),
                display_order=display_order,
            )

    def test_rejects_invalid_integration_mode(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="invalid-integration-mode",
                name="Invalid Integration Mode",
                provider_type=PaymentProviderTypeFactory(),
                integration_mode="INVALID",
            )

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="invalid-metadata",
                name="Invalid Metadata",
                provider_type=PaymentProviderTypeFactory(),
                metadata=["invalid"],
            )

    def test_rejects_invalid_provider_type_value(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="invalid-provider-type",
                name="Invalid Provider Type",
                provider_type="not-a-provider-type",
            )

    def test_rejects_null_provider_type_id(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="null-provider-type",
                name="Null Provider Type",
                provider_type_id=None,
            )

    def test_rejects_inactive_provider_type(self):
        provider_type = PaymentProviderTypeFactory(is_active=False)

        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="inactive-provider-type",
                name="Inactive Provider Type",
                provider_type=provider_type,
            )

    def test_rejects_duplicate_provider_code(self):
        create_provider(code="duplicate-provider")

        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="duplicate-provider",
                name="Duplicate Provider",
                provider_type=PaymentProviderTypeFactory(),
            )

    def test_rejects_enabled_inactive_provider(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="enabled-inactive-provider",
                name="Enabled Inactive Provider",
                provider_type=PaymentProviderTypeFactory(),
                is_active=False,
                is_enabled=True,
            )

    def test_rejects_provider_without_any_processing_mode(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider(
                code="no-processing-mode",
                name="No Processing Mode",
                provider_type=PaymentProviderTypeFactory(),
                is_test_mode_supported=False,
                is_live_mode_supported=False,
            )


class TestUpdatePaymentProvider:
    def test_updates_multiple_fields(self):
        provider = create_provider()

        updated = service.update_payment_provider(
            provider,
            name="Updated Provider",
            description="Updated description",
            website_url="https://example.com",
            display_order=10,
        )

        provider.refresh_from_db()

        assert updated.pk == provider.pk
        assert provider.name == "Updated Provider"
        assert provider.description == "Updated description"
        assert provider.website_url == "https://example.com"
        assert provider.display_order == 10

    def test_updates_using_provider_type_instance(self):
        provider = create_provider()
        new_type = PaymentProviderTypeFactory()

        updated = service.update_payment_provider(
            provider,
            provider_type=new_type,
        )

        assert updated.provider_type_id == new_type.pk

    def test_updates_using_provider_type_id(self):
        provider = create_provider()
        new_type = PaymentProviderTypeFactory()

        updated = service.update_payment_provider(
            provider,
            provider_type_id=new_type.pk,
        )

        assert updated.provider_type_id == new_type.pk

    def test_returns_current_record_when_no_fields_are_supplied(self):
        provider = create_provider()

        updated = service.update_payment_provider(provider)

        assert updated.pk == provider.pk
        assert updated.name == provider.name

    def test_returns_current_record_when_values_are_unchanged(self):
        provider = create_provider(name="Unchanged Provider")

        updated = service.update_payment_provider(
            provider,
            name="Unchanged Provider",
        )

        assert updated.pk == provider.pk
        assert updated.name == "Unchanged Provider"

    def test_rejects_unsaved_provider_instance(self):
        provider = PaymentProvider(
            code="unsaved-provider",
            name="Unsaved Provider",
            provider_type=PaymentProviderTypeFactory(),
        )

        with pytest.raises(ValidationError, match="saved"):
            service.update_payment_provider(provider, name="Updated")

    def test_rejects_non_provider_instance(self):
        with pytest.raises(ValidationError):
            service.update_payment_provider(object(), name="Updated")

    def test_rejects_missing_persisted_provider(self):
        provider = create_provider()
        provider.delete()

        with pytest.raises(ValidationError):
            service.update_payment_provider(provider, name="Updated")

    def test_rejects_unknown_update_field(self):
        provider = create_provider()

        with pytest.raises(ValidationError, match="Unsupported"):
            service.update_payment_provider(
                provider,
                unsupported_field="value",
            )

    def test_rejects_invalid_updated_data(self):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider(provider, name="   ")

        provider.refresh_from_db()
        assert provider.name == "Test Payment Provider"

    def test_protects_system_provider_from_changes(self):
        provider = create_provider(is_system=True)

        with pytest.raises(ValidationError, match="Protected"):
            service.update_payment_provider(
                provider,
                name="Changed System Provider",
            )

        provider.refresh_from_db()
        assert provider.name == "Test Payment Provider"

    def test_allows_unchanged_fields_on_system_provider(self):
        provider = create_provider(
            is_system=True,
            name="System Provider",
        )

        updated = service.update_payment_provider(
            provider,
            name="System Provider",
        )

        assert updated.name == "System Provider"

    def test_rejects_conflicting_provider_type_fields(self):
        provider = create_provider()
        another_type = PaymentProviderTypeFactory()

        with pytest.raises(ValidationError, match="Conflicting"):
            service.update_payment_provider(
                provider,
                provider_type=provider.provider_type,
                provider_type_id=another_type.pk,
            )

    def test_update_fields_requires_mapping(self):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_fields(provider, ["name"])

    def test_update_fields_accepts_mapping(self):
        provider = create_provider()

        updated = service.update_payment_provider_fields(
            provider,
            {"name": "Updated Through Mapping"},
        )

        assert updated.name == "Updated Through Mapping"


class TestDeletePaymentProvider:
    def test_deletes_custom_provider(self):
        provider = create_provider()

        result = service.delete_payment_provider(provider)

        assert result is True
        assert not PaymentProvider.objects.filter(pk=provider.pk).exists()

    def test_rejects_deleting_system_provider(self):
        provider = create_provider(is_system=True)

        with pytest.raises(ValidationError, match="Protected"):
            service.delete_payment_provider(provider)

        assert PaymentProvider.objects.filter(pk=provider.pk).exists()

    def test_rejects_deleting_unsaved_provider(self):
        provider = PaymentProvider(
            code="unsaved-delete",
            name="Unsaved Delete",
            provider_type=PaymentProviderTypeFactory(),
        )

        with pytest.raises(ValidationError):
            service.delete_payment_provider(provider)


class TestProviderActivationAndProcessing:
    def test_activates_inactive_provider(self):
        provider = create_provider(is_active=False)

        updated = service.activate_payment_provider(provider)

        assert updated.is_active is True

    def test_activation_is_idempotent(self):
        provider = create_provider(is_active=True)

        updated = service.activate_payment_provider(provider)

        assert updated.is_active is True

    def test_deactivates_active_disabled_provider(self):
        provider = create_provider(is_active=True, is_enabled=False)

        updated = service.deactivate_payment_provider(provider)

        assert updated.is_active is False

    def test_rejects_deactivating_enabled_provider(self):
        provider = create_provider(is_active=True, is_enabled=True)

        with pytest.raises(ValidationError, match="Disable payment"):
            service.deactivate_payment_provider(provider)

        provider.refresh_from_db()
        assert provider.is_active is True

    def test_deactivation_is_idempotent(self):
        provider = create_provider(is_active=False, is_enabled=False)

        updated = service.deactivate_payment_provider(provider)

        assert updated.is_active is False

    def test_enables_active_provider(self):
        provider = create_provider(is_active=True, is_enabled=False)

        updated = service.enable_payment_provider(provider)

        assert updated.is_enabled is True

    def test_enable_is_idempotent(self):
        provider = create_provider(is_active=True, is_enabled=True)

        updated = service.enable_payment_provider(provider)

        assert updated.is_enabled is True

    def test_rejects_enabling_inactive_provider(self):
        provider = create_provider(is_active=False, is_enabled=False)

        with pytest.raises(ValidationError, match="inactive"):
            service.enable_payment_provider(provider)

        provider.refresh_from_db()
        assert provider.is_enabled is False

    def test_disables_enabled_provider(self):
        provider = create_provider(is_active=True, is_enabled=True)

        updated = service.disable_payment_provider(provider)

        assert updated.is_enabled is False

    def test_disabling_is_idempotent(self):
        provider = create_provider(is_enabled=False)

        updated = service.disable_payment_provider(provider)

        assert updated.is_enabled is False

    def test_sets_system_status(self):
        provider = create_provider()

        updated = service.set_payment_provider_system_status(
            provider,
            True,
        )

        assert updated.is_system is True

    def test_removes_system_status(self):
        provider = create_provider(is_system=True)

        updated = service.set_payment_provider_system_status(
            provider,
            False,
        )

        assert updated.is_system is False

    def test_system_status_update_is_idempotent(self):
        provider = create_provider(is_system=True)

        updated = service.set_payment_provider_system_status(
            provider,
            True,
        )

        assert updated.is_system is True

    @pytest.mark.parametrize("value", [None, 0, 1, "true"])
    def test_rejects_non_boolean_system_status(self, value):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.set_payment_provider_system_status(provider, value)


class TestProviderMetadata:
    def test_merges_metadata_by_default(self):
        provider = create_provider(
            metadata={"existing": "value", "shared": "old"},
        )

        updated = service.update_payment_provider_metadata(
            provider,
            {"new": "value", "shared": "new"},
        )

        assert updated.metadata == {
            "existing": "value",
            "shared": "new",
            "new": "value",
        }

    def test_replaces_metadata_when_requested(self):
        provider = create_provider(metadata={"old": "value"})

        updated = service.update_payment_provider_metadata(
            provider,
            {"new": "value"},
            replace=True,
        )

        assert updated.metadata == {"new": "value"}

    def test_rejects_non_mapping_metadata(self):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_metadata(provider, ["invalid"])

    @pytest.mark.parametrize("replace", [None, 0, 1, "true"])
    def test_rejects_non_boolean_replace_value(self, replace):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_metadata(
                provider,
                {"key": "value"},
                replace=replace,
            )

    def test_removes_selected_metadata_keys(self):
        provider = create_provider(
            metadata={
                "first": 1,
                "second": 2,
                "third": 3,
            },
        )

        updated = service.remove_payment_provider_metadata_keys(
            provider,
            ["first", "third"],
        )

        assert updated.metadata == {"second": 2}

    def test_ignores_metadata_keys_that_do_not_exist(self):
        provider = create_provider(metadata={"existing": True})

        updated = service.remove_payment_provider_metadata_keys(
            provider,
            ["missing"],
        )

        assert updated.metadata == {"existing": True}

    @pytest.mark.parametrize(
        "keys",
        [
            "single-key",
            b"single-key",
            None,
            [""],
            ["   "],
            [None],
            [1],
        ],
    )
    def test_rejects_invalid_metadata_keys(self, keys):
        provider = create_provider(metadata={"existing": True})

        with pytest.raises(ValidationError):
            service.remove_payment_provider_metadata_keys(provider, keys)

    def test_clear_metadata_removes_every_key(self):
        provider = create_provider(metadata={"first": 1, "second": 2})

        updated = service.clear_payment_provider_metadata(provider)

        assert updated.metadata == {}

    def test_metadata_changes_are_persisted(self):
        provider = create_provider(metadata={"initial": True})

        service.update_payment_provider_metadata(
            provider,
            {"added": True},
        )

        provider.refresh_from_db()
        assert provider.metadata == {"initial": True, "added": True}


class TestProviderFieldUpdates:
    def test_updates_display_order(self):
        provider = create_provider(display_order=1)

        updated = service.update_payment_provider_display_order(
            provider,
            20,
        )

        assert updated.display_order == 20

    @pytest.mark.parametrize("value", [-1, 1.5, True, "2", None])
    def test_rejects_invalid_display_order(self, value):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_display_order(
                provider,
                value,
            )

    def test_updates_provider_type(self):
        provider = create_provider()
        new_type = PaymentProviderTypeFactory()

        updated = service.update_payment_provider_type(
            provider,
            new_type,
        )

        assert updated.provider_type_id == new_type.pk

    def test_rejects_inactive_provider_type(self):
        provider = create_provider()
        inactive_type = PaymentProviderTypeFactory(is_active=False)

        with pytest.raises(ValidationError):
            service.update_payment_provider_type(
                provider,
                inactive_type,
            )

    def test_updates_integration_mode(self):
        provider = create_provider()

        updated = service.update_payment_provider_integration_mode(
            provider,
            PaymentProvider.IntegrationMode.HOSTED_CHECKOUT,
        )

        assert (
            updated.integration_mode
            == PaymentProvider.IntegrationMode.HOSTED_CHECKOUT
        )

    def test_rejects_invalid_integration_mode(self):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_integration_mode(
                provider,
                "INVALID",
            )

    def test_updates_test_mode_support(self):
        provider = create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        updated = service.update_payment_provider_processing_mode_support(
            provider,
            supports_test_mode=False,
        )

        assert updated.is_test_mode_supported is False
        assert updated.is_live_mode_supported is True

    def test_updates_live_mode_support(self):
        provider = create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        updated = service.update_payment_provider_processing_mode_support(
            provider,
            supports_live_mode=False,
        )

        assert updated.is_test_mode_supported is True
        assert updated.is_live_mode_supported is False

    def test_updates_both_processing_modes(self):
        provider = create_provider()

        updated = service.update_payment_provider_processing_mode_support(
            provider,
            supports_test_mode=False,
            supports_live_mode=True,
        )

        assert updated.is_test_mode_supported is False
        assert updated.is_live_mode_supported is True

    def test_rejects_disabling_both_processing_modes(self):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_processing_mode_support(
                provider,
                supports_test_mode=False,
                supports_live_mode=False,
            )

        provider.refresh_from_db()
        assert provider.is_test_mode_supported is True
        assert provider.is_live_mode_supported is True

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"supports_test_mode": "yes"},
            {"supports_live_mode": 1},
        ],
    )
    def test_rejects_non_boolean_processing_support(self, kwargs):
        provider = create_provider()

        with pytest.raises(ValidationError):
            service.update_payment_provider_processing_mode_support(
                provider,
                **kwargs,
            )

    def test_no_processing_support_arguments_returns_persisted_provider(self):
        provider = create_provider()

        updated = service.update_payment_provider_processing_mode_support(
            provider,
        )

        assert updated.pk == provider.pk
        assert updated.is_test_mode_supported is True
        assert updated.is_live_mode_supported is True


class TestBulkProviderActivation:
    def test_bulk_activates_inactive_providers(self):
        first = create_provider(is_active=False)
        second = create_provider(is_active=False)

        count = service.bulk_activate_payment_providers([first, second])

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.is_active is True
        assert second.is_active is True

    def test_bulk_deactivates_disabled_active_providers(self):
        first = create_provider(is_active=True, is_enabled=False)
        second = create_provider(is_active=True, is_enabled=False)

        count = service.bulk_deactivate_payment_providers([first, second])

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.is_active is False
        assert second.is_active is False

    def test_bulk_operation_counts_only_changed_records(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        count = service.bulk_activate_payment_providers(
            [active, inactive],
        )

        assert count == 1

    def test_bulk_operation_returns_zero_for_empty_iterable(self):
        assert service.bulk_activate_payment_providers([]) == 0
        assert service.bulk_deactivate_payment_providers([]) == 0

    def test_bulk_operation_returns_zero_for_invalid_objects_only(self):
        assert service.bulk_activate_payment_providers(
            [object(), None],
        ) == 0

    @pytest.mark.parametrize(
        "providers",
        [
            "invalid",
            b"invalid",
            None,
        ],
    )
    def test_bulk_operation_rejects_invalid_iterable(self, providers):
        with pytest.raises(ValidationError):
            service.bulk_activate_payment_providers(providers)

    def test_bulk_deactivation_rejects_enabled_provider(self):
        enabled = create_provider(is_active=True, is_enabled=True)
        disabled = create_provider(is_active=True, is_enabled=False)

        with pytest.raises(ValidationError):
            service.bulk_deactivate_payment_providers(
                [enabled, disabled],
            )

        enabled.refresh_from_db()
        disabled.refresh_from_db()
        assert enabled.is_active is True
        assert disabled.is_active is True

    def test_bulk_activation_rejects_deleted_provider(self):
        provider = create_provider()
        provider.delete()

        with pytest.raises(ValidationError, match="no longer exist"):
            service.bulk_activate_payment_providers([provider])

    def test_bulk_activation_ignores_duplicate_instances(self):
        provider = create_provider(is_active=False)

        count = service.bulk_activate_payment_providers(
            [provider, provider],
        )

        assert count == 1
        provider.refresh_from_db()
        assert provider.is_active is True


class TestProviderValidationAndSerialization:
    def test_validates_provider_data_without_persisting(self):
        provider_type = PaymentProviderTypeFactory()

        normalized = service.validate_payment_provider_data(
            code="  VALIDATION-PROVIDER  ",
            name="  Validation Provider  ",
            provider_type=provider_type,
        )

        assert normalized["code"] == "validation-provider"
        assert normalized["name"] == "Validation Provider"
        assert not PaymentProvider.objects.filter(
            code="validation-provider",
        ).exists()

    def test_rejects_invalid_provider_data(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_data(
                code="",
                name="Invalid Provider",
                provider_type=PaymentProviderTypeFactory(),
            )

    def test_validates_persisted_provider_instance(self):
        provider = create_provider()

        assert service.validate_payment_provider_instance(provider) is True

    def test_rejects_invalid_provider_instance(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_instance(object())

    def test_rejects_invalid_model_instance(self):
        provider = create_provider()
        provider.name = ""

        with pytest.raises(ValidationError):
            service.validate_payment_provider_instance(provider)

    def test_serializes_provider_to_service_data(self):
        provider = create_provider(
            code="serialized-provider",
            name="Serialized Provider",
            legal_name="Serialized Provider Limited",
            description="Provider description",
            website_url="https://example.com",
            documentation_url="https://docs.example.com",
            support_email="support@example.com",
            support_phone="+2348000000000",
            logo_url="https://example.com/logo.png",
            is_active=True,
            is_enabled=True,
            is_system=True,
            display_order=5,
            metadata={"region": "NG"},
        )

        data = service.get_payment_provider_service_data(provider)

        assert data["id"] == str(provider.pk)
        assert data["code"] == "serialized-provider"
        assert data["name"] == "Serialized Provider"
        assert data["legal_name"] == "Serialized Provider Limited"
        assert data["description"] == "Provider description"
        assert data["provider_type_id"] == str(provider.provider_type_id)
        assert data["provider_type_code"] == provider.provider_type.code
        assert data["provider_type_name"] == provider.provider_type.name
        assert data["integration_mode"] == provider.integration_mode
        assert data["integration_mode_display"]
        assert data["website_url"] == "https://example.com"
        assert data["documentation_url"] == "https://docs.example.com"
        assert data["support_email"] == "support@example.com"
        assert data["support_phone"] == "+2348000000000"
        assert data["logo_url"] == "https://example.com/logo.png"
        assert data["is_active"] is True
        assert data["is_enabled"] is True
        assert data["is_system"] is True
        assert data["display_order"] == 5
        assert data["metadata"] == {"region": "NG"}
        assert data["created_at"] == provider.created_at
        assert data["updated_at"] == provider.updated_at

    def test_serialization_rejects_non_provider_instance(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_service_data(object())


class TestProviderRetrieval:
    def test_gets_provider_by_id_or_raise(self):
        provider = create_provider()

        result = service.get_payment_provider_by_id_or_raise(provider.pk)

        assert result.pk == provider.pk

    def test_gets_provider_by_code_or_raise_case_insensitively(self):
        provider = create_provider(code="lookup-provider")

        result = service.get_payment_provider_by_code_or_raise(
            "LOOKUP-PROVIDER",
        )

        assert result.pk == provider.pk

    def test_by_id_or_raise_rejects_missing_provider(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_by_id_or_raise(uuid4())

    def test_by_code_or_raise_rejects_missing_provider(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_by_code_or_raise(
                "missing-provider",
            )

    def test_gets_provider_by_identifier(self):
        provider = create_provider()

        assert (
            service.get_payment_provider_by_identifier(provider.pk).pk
            == provider.pk
        )
        assert (
            service.get_payment_provider_by_identifier(
                provider.code,
                lookup_field="code",
            ).pk
            == provider.pk
        )

    def test_returns_none_for_missing_identifier(self):
        assert (
            service.get_payment_provider_by_identifier(uuid4())
            is None
        )

    def test_gets_provider_or_none_by_id(self):
        provider = create_provider()

        result = service.get_payment_provider_or_none_service(provider.pk)

        assert result.pk == provider.pk

    def test_gets_provider_or_none_by_code(self):
        provider = create_provider(code="optional-lookup")

        result = service.get_payment_provider_or_none_service(
            "OPTIONAL-LOOKUP",
            lookup_field="code",
        )

        assert result.pk == provider.pk

    def test_returns_none_for_unknown_provider(self):
        assert (
            service.get_payment_provider_or_none_service(uuid4())
            is None
        )

    def test_rejects_unsupported_lookup_field_when_raising(self):
        with pytest.raises(ValueError, match="Unsupported"):
            service._get_provider_or_raise(
                "provider",
                lookup_field="name",
            )

    def test_gets_base_queryset(self):
        provider = create_provider()

        queryset = service.get_payment_provider_queryset_for_service()

        assert provider.pk in provider_ids(queryset)


class TestProviderManagementQueries:
    def test_gets_providers_for_management_including_inactive(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        queryset = service.get_payment_providers_for_management(
            include_inactive=True,
        )

        assert {active.pk, inactive.pk}.issubset(provider_ids(queryset))

    def test_management_query_can_exclude_inactive_providers(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        queryset = service.get_payment_providers_for_management(
            include_inactive=False,
        )

        assert active.pk in provider_ids(queryset)
        assert inactive.pk not in provider_ids(queryset)

    def test_gets_providers_for_assignment(self):
        provider = create_provider(is_active=True, is_enabled=True)

        queryset = service.get_payment_providers_for_assignment_service()

        assert provider.pk in provider_ids(queryset)

    def test_assignment_query_can_filter_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = create_provider(
            provider_type=provider_type,
            is_enabled=True,
        )
        create_provider(is_enabled=True)

        queryset = service.get_payment_providers_for_assignment_service(
            provider_type_id=provider_type.pk,
        )

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_for_selection(self):
        provider = create_provider(is_active=True, is_enabled=True)

        queryset = service.get_payment_providers_for_selection_service()

        assert provider.pk in provider_ids(queryset)

    def test_selection_query_filters_by_integration_mode(self):
        matching = create_provider(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
            is_enabled=True,
        )
        create_provider(
            integration_mode=PaymentProvider.IntegrationMode.API,
            is_enabled=True,
        )

        queryset = service.get_payment_providers_for_selection_service(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_for_export(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        queryset = service.get_payment_providers_for_export_service()

        assert active.pk in provider_ids(queryset)
        assert inactive.pk not in provider_ids(queryset)

    def test_export_can_include_inactive_providers(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        queryset = service.get_payment_providers_for_export_service(
            include_inactive=True,
        )

        assert {active.pk, inactive.pk}.issubset(provider_ids(queryset))

    def test_export_can_filter_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = create_provider(provider_type=provider_type)
        create_provider()

        queryset = service.get_payment_providers_for_export_service(
            provider_type_id=provider_type.pk,
            include_inactive=True,
        )

        assert provider_ids(queryset) == {matching.pk}


class TestProviderManagementFilters:
    def test_gets_providers_by_system_status(self):
        system = create_provider(is_system=True)
        create_provider(is_system=False)

        queryset = service.get_payment_providers_by_system_status(True)

        assert provider_ids(queryset) == {system.pk}

    def test_gets_custom_providers_by_system_status(self):
        custom = create_provider(is_system=False)
        create_provider(is_system=True)

        queryset = service.get_payment_providers_by_system_status(False)

        assert provider_ids(queryset) == {custom.pk}

    def test_rejects_invalid_system_status(self):
        with pytest.raises(ValidationError):
            service.get_payment_providers_by_system_status("yes")

    def test_gets_providers_by_active_status(self):
        active = create_provider(is_active=True)
        create_provider(is_active=False)

        queryset = service.get_payment_providers_by_active_status(True)

        assert provider_ids(queryset) == {active.pk}

    def test_gets_providers_by_inactive_status(self):
        inactive = create_provider(is_active=False)
        create_provider(is_active=True)

        queryset = service.get_payment_providers_by_active_status(False)

        assert provider_ids(queryset) == {inactive.pk}

    def test_rejects_invalid_active_status(self):
        with pytest.raises(ValidationError):
            service.get_payment_providers_by_active_status(1)

    def test_gets_providers_by_enabled_status(self):
        enabled = create_provider(is_active=True, is_enabled=True)
        create_provider(is_active=True, is_enabled=False)

        queryset = service.get_payment_providers_by_enabled_status(True)

        assert provider_ids(queryset) == {enabled.pk}

    def test_gets_providers_by_disabled_status(self):
        disabled = create_provider(is_active=True, is_enabled=False)
        create_provider(is_active=True, is_enabled=True)

        queryset = service.get_payment_providers_by_enabled_status(False)

        assert provider_ids(queryset) == {disabled.pk}

    def test_rejects_invalid_enabled_status(self):
        with pytest.raises(ValidationError):
            service.get_payment_providers_by_enabled_status("false")

    def test_gets_providers_by_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = create_provider(provider_type=provider_type)
        create_provider()

        queryset = service.get_payment_providers_by_type_service(
            provider_type.pk,
        )

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_by_integration_mode(self):
        matching = create_provider(
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )
        create_provider(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        queryset = service.get_payment_providers_by_integration_mode_service(
            PaymentProvider.IntegrationMode.WEBHOOK,
        )

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_by_processing_capabilities(self):
        matching = create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        create_provider(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        queryset = service.get_payment_providers_by_processing_capabilities(
            test_mode=True,
            live_mode=False,
        )

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_by_display_order(self):
        first = create_provider(display_order=2)
        second = create_provider(display_order=5)
        create_provider(display_order=8)

        queryset = service.get_payment_providers_by_display_order_service(
            minimum=2,
            maximum=5,
        )

        assert provider_ids(queryset) == {first.pk, second.pk}

    def test_gets_providers_created_in_period(self):
        provider = create_provider()
        start = provider.created_at - timedelta(seconds=1)
        end = provider.created_at + timedelta(seconds=1)

        queryset = service.get_payment_providers_created_in_period_service(
            start,
            end,
        )

        assert provider.pk in provider_ids(queryset)

    def test_gets_providers_modified_since_timestamp(self):
        provider = create_provider()
        timestamp = provider.updated_at - timedelta(seconds=1)

        queryset = service.get_payment_providers_modified_since_service(
            timestamp,
        )

        assert provider.pk in provider_ids(queryset)

    def test_gets_providers_supporting_test_mode(self):
        matching = create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        create_provider(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        queryset = service.get_payment_providers_supporting_test_mode_service()

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_supporting_live_mode(self):
        matching = create_provider(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )
        create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        queryset = service.get_payment_providers_supporting_live_mode_service()

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_supporting_both_modes(self):
        matching = create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )
        create_provider(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        queryset = service.get_payment_providers_supporting_both_modes_service()

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_with_metadata(self):
        matching = create_provider(metadata={"configured": True})
        create_provider(metadata={})

        queryset = service.get_payment_providers_with_metadata_service()

        assert provider_ids(queryset) == {matching.pk}

    def test_gets_providers_without_metadata(self):
        matching = create_provider(metadata={})
        create_provider(metadata={"configured": True})

        queryset = service.get_payment_providers_without_metadata_service()

        assert provider_ids(queryset) == {matching.pk}

    def test_searches_provider_management_fields(self):
        matching = create_provider(
            code="distinctive-gateway",
            name="Distinctive Gateway",
            legal_name="Distinctive Financial Services",
            description="Specialized payment processing",
            support_email="distinctive@example.com",
            support_phone="+2348012345678",
        )

        for term in (
            "distinctive",
            "Distinctive Financial",
            "Specialized payment",
            "distinctive@example.com",
            "+2348012345678",
        ):
            queryset = service.search_payment_providers_for_management(term)
            assert matching.pk in provider_ids(queryset)

    def test_search_can_filter_by_active_status(self):
        active = create_provider(
            code="search-active",
            is_active=True,
        )
        create_provider(
            code="search-inactive",
            is_active=False,
        )

        queryset = service.search_payment_providers_for_management(
            "search",
            is_active=True,
        )

        assert provider_ids(queryset) == {active.pk}

    def test_filters_providers_for_management(self):
        provider = create_provider(
            code="filtered-gateway",
            name="Filtered Gateway",
            legal_name="Filtered Limited",
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
            is_active=True,
            is_enabled=True,
            is_system=False,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
            display_order=10,
        )

        queryset = service.filter_payment_providers_for_management(
            code="filtered",
            name="Gateway",
            legal_name="Limited",
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
            is_active=True,
            is_enabled=True,
            is_system=False,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
            display_order_min=5,
            display_order_max=15,
        )

        assert provider_ids(queryset) == {provider.pk}

    def test_filter_rejects_unknown_filter_names(self):
        with pytest.raises(ValidationError, match="Unsupported"):
            service.filter_payment_providers_for_management(
                unsupported_filter=True,
            )


class TestProviderSelectionListsAndStatistics:
    def test_gets_provider_choices(self):
        provider = create_provider(name="Choice Provider")

        choices = service.get_payment_provider_choices_for_selection()

        assert (provider.pk, "Choice Provider") in choices

    def test_rejects_non_boolean_choice_active_filter(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_choices_for_selection(
                is_active="yes",
            )

    def test_gets_provider_codes(self):
        provider = create_provider(code="code-list-provider")

        codes = service.get_payment_provider_codes_for_selection()

        assert provider.code in codes

    def test_gets_provider_names(self):
        provider = create_provider(name="Name List Provider")

        names = service.get_payment_provider_names_for_selection()

        assert provider.name in names

    def test_gets_provider_ids_with_filters(self):
        active = create_provider(is_active=True, is_enabled=True)
        create_provider(is_active=True, is_enabled=False)

        ids = service.get_payment_provider_ids_for_selection(
            is_active=True,
            is_enabled=True,
        )

        assert set(ids) == {active.pk}

    def test_gets_provider_count(self):
        provider_type = PaymentProviderTypeFactory()
        create_provider(provider_type=provider_type)
        create_provider(provider_type=provider_type)
        create_provider()

        count = service.get_payment_provider_count_for_management(
            provider_type_id=provider_type.pk,
        )

        assert count == 2

    def test_gets_provider_statistics(self):
        create_provider(is_active=True, is_enabled=True, is_system=True)
        create_provider(is_active=True, is_enabled=False, is_system=False)
        create_provider(is_active=False, is_enabled=False, is_system=False)

        statistics = service.get_payment_provider_statistics_data(
            include_inactive=True,
        )

        assert statistics["total"] == 3
        assert statistics["enabled"] == 1
        assert statistics["disabled"] == 1
        assert statistics["active"] == 2
        assert statistics["inactive"] == 1
        assert statistics["system"] == 1
        assert statistics["custom"] == 2
        assert statistics["test_mode_supported"] == 3
        assert statistics["live_mode_supported"] == 3

    def test_statistics_exclude_inactive_by_default(self):
        create_provider(is_active=True)
        create_provider(is_active=False)

        statistics = service.get_payment_provider_statistics_data()

        assert statistics["total"] == 1
        assert statistics["active"] == 1
        assert statistics["inactive"] == 0

    def test_gets_provider_type_statistics(self):
        provider_type = PaymentProviderTypeFactory()
        create_provider(provider_type=provider_type)
        create_provider(provider_type=provider_type)

        statistics = list(
            service.get_payment_provider_type_statistics_data()
        )

        matching = next(
            item
            for item in statistics
            if item["provider_type_id"] == provider_type.pk
        )

        assert matching["provider_count"] == 2
        assert matching["provider_type_code"] == provider_type.code
        assert matching["provider_type_name"] == provider_type.name

    def test_gets_integration_mode_statistics(self):
        create_provider(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        create_provider(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        create_provider(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        statistics = list(
            service.get_payment_provider_integration_mode_statistics_data()
        )

        counts = {
            item["integration_mode"]: item["provider_count"]
            for item in statistics
        }

        assert counts[PaymentProvider.IntegrationMode.API] == 2
        assert counts[PaymentProvider.IntegrationMode.REDIRECT] == 1


class TestProviderExistenceAndBatchRetrieval:
    def test_checks_provider_exists_by_identifier(self):
        provider = create_provider()

        assert service.payment_provider_exists_by_identifier(
            provider_id=provider.pk,
        ) is True

    def test_checks_provider_exists_by_code(self):
        provider = create_provider(code="exists-by-code")

        assert service.payment_provider_exists_by_identifier(
            code="EXISTS-BY-CODE",
        ) is True

    def test_returns_false_when_identifier_does_not_exist(self):
        assert service.payment_provider_exists_by_identifier(
            provider_id=uuid4(),
        ) is False

    def test_checks_provider_exists_by_id(self):
        provider = create_provider()

        assert service.payment_provider_exists_by_id(provider.pk) is True

    def test_checks_provider_exists_by_code(self):
        create_provider(code="exists-code")

        assert service.payment_provider_exists_by_code("EXISTS-CODE") is True

    def test_checks_provider_exists_by_name(self):
        create_provider(name="Existing Provider Name")

        assert (
            service.payment_provider_exists_by_name("existing provider name")
            is True
        )

    def test_gets_providers_by_identifiers(self):
        first = create_provider()
        second = create_provider()
        create_provider()

        queryset = service.get_payment_providers_by_identifiers_service(
            [first.pk, second.pk],
        )

        assert provider_ids(queryset) == {first.pk, second.pk}

    def test_gets_providers_by_codes_case_insensitively(self):
        first = create_provider(code="first-batch-code")
        second = create_provider(code="second-batch-code")
        create_provider()

        queryset = service.get_payment_providers_by_codes_service(
            ["FIRST-BATCH-CODE", "second-batch-code"],
        )

        assert provider_ids(queryset) == {first.pk, second.pk}

    def test_gets_providers_by_names(self):
        first = create_provider(name="First Batch Provider")
        second = create_provider(name="Second Batch Provider")
        create_provider(name="Other Provider")

        queryset = service.get_payment_providers_by_names_service(
            ["First Batch Provider", "Second Batch Provider"],
        )

        assert provider_ids(queryset) == {first.pk, second.pk}

    def test_batch_identifier_query_can_exclude_inactive(self):
        active = create_provider(is_active=True)
        inactive = create_provider(is_active=False)

        queryset = service.get_payment_providers_by_identifiers_service(
            [active.pk, inactive.pk],
            include_inactive=False,
        )

        assert provider_ids(queryset) == {active.pk}

    def test_batch_code_query_can_exclude_inactive(self):
        active = create_provider(
            code="active-batch-provider",
            is_active=True,
        )
        inactive = create_provider(
            code="inactive-batch-provider",
            is_active=False,
        )

        queryset = service.get_payment_providers_by_codes_service(
            [active.code, inactive.code],
            include_inactive=False,
        )

        assert provider_ids(queryset) == {active.pk}

    def test_batch_name_query_can_exclude_inactive(self):
        active = create_provider(
            name="Active Batch Provider",
            is_active=True,
        )
        inactive = create_provider(
            name="Inactive Batch Provider",
            is_active=False,
        )

        queryset = service.get_payment_providers_by_names_service(
            [active.name, inactive.name],
            include_inactive=False,
        )

        assert provider_ids(queryset) == {active.pk}

    @pytest.mark.parametrize(
        "identifiers",
        [
            "not-an-iterable",
            b"not-an-iterable",
            None,
            [],
        ],
    )
    def test_batch_identifier_query_handles_invalid_input(self, identifiers):
        queryset = service.get_payment_providers_by_identifiers_service(
            identifiers,
        )

        assert list(queryset) == []

    @pytest.mark.parametrize(
        "codes",
        [
            "single-code",
            b"single-code",
            None,
            [],
        ],
    )
    def test_batch_code_query_handles_invalid_input(self, codes):
        queryset = service.get_payment_providers_by_codes_service(codes)

        assert list(queryset) == []

    @pytest.mark.parametrize(
        "names",
        [
            "single-name",
            b"single-name",
            None,
            [],
        ],
    )
    def test_batch_name_query_handles_invalid_input(self, names):
        queryset = service.get_payment_providers_by_names_service(names)

        assert list(queryset) == []


class TestPrivateProviderValidationHelpers:
    def test_validate_provider_data_returns_normalized_copy(self):
        original = {
            "code": "  PRIVATE-HELPER  ",
            "name": "  Private Helper  ",
        }

        normalized = service._validate_provider_data(original)

        assert normalized == {
            "code": "private-helper",
            "name": "Private Helper",
        }
        assert original["code"] == "  PRIVATE-HELPER  "

    def test_validate_provider_data_rejects_non_mapping(self):
        with pytest.raises(ValidationError):
            service._validate_provider_data(None)

    def test_get_changed_fields_detects_provider_type_change(self):
        provider = create_provider()
        new_type = PaymentProviderTypeFactory()

        changed = service._get_changed_fields(
            provider,
            {"provider_type": new_type},
        )

        assert changed == {"provider_type"}

    def test_get_changed_fields_detects_provider_type_id_change(self):
        provider = create_provider()
        new_type = PaymentProviderTypeFactory()

        changed = service._get_changed_fields(
            provider,
            {"provider_type_id": new_type.pk},
        )

        assert changed == {"provider_type_id"}

    def test_ensure_not_protected_allows_custom_provider(self):
        provider = create_provider(is_system=False)

        service._ensure_not_protected(
            provider,
            fields={"name"},
        )

    def test_ensure_not_protected_rejects_system_provider_changes(self):
        provider = create_provider(is_system=True)

        with pytest.raises(ValidationError, match="Protected"):
            service._ensure_not_protected(
                provider,
                fields={"name", "description"},
            )

    def test_get_persisted_provider_returns_current_database_record(self):
        provider = create_provider(name="Persisted Name")
        provider.name = "Unsaved Local Name"

        persisted = service._get_persisted_provider(provider)

        assert persisted.pk == provider.pk
        assert persisted.name == "Persisted Name"