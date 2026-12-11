import uuid
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)
from core.finance.payment_providers.services.provider_configuration import (
    payment_provider_environment_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)


pytestmark = pytest.mark.django_db


class TestEnvironmentDataValidation:
    def test_normalizes_code_and_name(self):
        data = service._validate_environment_data({
            "code": "  TEST-ENVIRONMENT  ",
            "name": "  Test Environment  ",
        })

        assert data["code"] == "test-environment"
        assert data["name"] == "Test Environment"

    def test_rejects_non_dictionary_data(self):
        with pytest.raises(ValidationError):
            service._validate_environment_data([("code", "test")])

    @pytest.mark.parametrize("code", [None, 123, [], {}])
    def test_rejects_non_string_code(self, code):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_environment_data({"code": code})

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize("code", ["", " ", "   "])
    def test_rejects_empty_code(self, code):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_environment_data({"code": code})

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize("name", [None, 123, [], {}])
    def test_rejects_non_string_name(self, name):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_environment_data({"name": name})

        assert "name" in exc_info.value.message_dict

    @pytest.mark.parametrize("name", ["", " ", "   "])
    def test_rejects_empty_name(self, name):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_environment_data({"name": name})

        assert "name" in exc_info.value.message_dict

    def test_normalizes_none_metadata_to_empty_dictionary(self):
        data = service._validate_environment_data({"metadata": None})

        assert data["metadata"] == {}

    def test_preserves_dictionary_metadata(self):
        metadata = {"region": "africa", "priority": 2}

        data = service._validate_environment_data({"metadata": metadata})

        assert data["metadata"] == metadata

    @pytest.mark.parametrize("metadata", ["invalid", [], 123, True])
    def test_rejects_non_dictionary_metadata(self, metadata):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_environment_data({"metadata": metadata})

        assert "metadata" in exc_info.value.message_dict

    def test_does_not_mutate_input_dictionary(self):
        original = {
            "code": " TEST ",
            "name": " Test ",
            "metadata": None,
        }

        service._validate_environment_data(original)

        assert original == {
            "code": " TEST ",
            "name": " Test ",
            "metadata": None,
        }


class TestEnvironmentIdentifierHelpers:
    def test_normalizes_uuid_instance(self):
        environment_id = uuid.uuid4()

        assert service._normalize_environment_id(environment_id) == environment_id

    def test_normalizes_uuid_string(self):
        environment_id = uuid.uuid4()

        assert service._normalize_environment_id(str(environment_id)) == environment_id

    @pytest.mark.parametrize("environment_id", [None, "", "invalid", 123, []])
    def test_rejects_invalid_environment_identifier(self, environment_id):
        with pytest.raises(ValidationError) as exc_info:
            service._normalize_environment_id(environment_id)

        assert "environment_id" in exc_info.value.message_dict

    def test_get_environment_returns_matching_instance(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service._get_environment(environment.id)

        assert result == environment

    def test_get_environment_accepts_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service._get_environment(str(environment.id))

        assert result == environment

    def test_get_environment_raises_for_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            service._get_environment(uuid.uuid4())

        assert "environment_id" in exc_info.value.message_dict

    def test_get_environment_uses_select_for_update_when_requested(self):
        environment = PaymentProviderEnvironmentFactory()

        with patch.object(
            service,
            "get_payment_provider_environment_queryset",
            wraps=service.get_payment_provider_environment_queryset,
        ) as queryset_factory:
            result = service._get_environment(
                environment.id,
                for_update=True,
            )

        assert result == environment
        queryset_factory.assert_called_once_with()


class TestCreatePaymentProviderEnvironment:
    def test_creates_environment_with_supplied_values(self):
        environment = service.create_payment_provider_environment(
            code="  custom-test  ",
            name="  Custom Test Environment  ",
            description="Used for integration testing.",
            display_order=5,
            metadata={"region": "africa"},
        )

        assert environment.pk is not None
        assert environment.code == "custom-test"
        assert environment.name == "Custom Test Environment"
        assert environment.description == "Used for integration testing."
        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.TEST
        assert environment.is_test is True
        assert environment.is_live is False
        assert environment.is_active is True
        assert environment.is_system is False
        assert environment.display_order == 5
        assert environment.metadata == {"region": "africa"}

    def test_creates_environment_with_default_values(self):
        environment = service.create_payment_provider_environment(
            code="default-environment",
            name="Default Environment",
        )

        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.TEST
        assert environment.description == ""
        assert environment.is_test is True
        assert environment.is_live is False
        assert environment.is_active is True
        assert environment.is_system is False
        assert environment.display_order == 0
        assert environment.metadata == {}

    def test_creates_environment_with_none_metadata_as_empty_dictionary(self):
        environment = service.create_payment_provider_environment(
            code="none-metadata",
            name="None Metadata",
            metadata=None,
        )

        assert environment.metadata == {}

    def test_creates_production_environment(self):
        environment = service.create_payment_provider_environment(
            code="production",
            name="Production",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.PRODUCTION
        assert environment.is_test is False
        assert environment.is_live is True

    @pytest.mark.parametrize(
        "environment_type",
        [
            PaymentProviderEnvironment.EnvironmentType.DEVELOPMENT,
            PaymentProviderEnvironment.EnvironmentType.TEST,
            PaymentProviderEnvironment.EnvironmentType.SANDBOX,
            PaymentProviderEnvironment.EnvironmentType.STAGING,
        ],
    )
    def test_creates_non_live_environment_types(self, environment_type):
        environment = service.create_payment_provider_environment(
            code=f"{environment_type.lower()}-environment",
            name=f"{environment_type.title()} Environment",
            environment_type=environment_type,
            is_test=True,
            is_live=False,
        )

        assert environment.environment_type == environment_type
        assert environment.is_test is True
        assert environment.is_live is False

    def test_normalizes_code_to_lowercase(self):
        environment = service.create_payment_provider_environment(
            code="UPPERCASE-CODE",
            name="Uppercase Code",
        )

        assert environment.code == "uppercase-code"

    def test_rejects_invalid_processing_mode_for_test_environment(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider_environment(
                code="invalid-test-mode",
                name="Invalid Test Mode",
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=False,
                is_live=True,
            )

    def test_rejects_invalid_processing_mode_for_production_environment(self):
        with pytest.raises(ValidationError):
            service.create_payment_provider_environment(
                code="invalid-production-mode",
                name="Invalid Production Mode",
                environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
                is_test=True,
                is_live=False,
            )

    def test_rejects_duplicate_code(self):
        PaymentProviderEnvironmentFactory(code="duplicate-code")

        with pytest.raises(ValidationError):
            service.create_payment_provider_environment(
                code="duplicate-code",
                name="Another Environment",
            )

    def test_rejects_duplicate_name(self):
        PaymentProviderEnvironmentFactory(name="Duplicate Environment")

        with pytest.raises(ValidationError):
            service.create_payment_provider_environment(
                code="another-code",
                name="Duplicate Environment",
            )

    def test_rejects_invalid_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_environment(
                code="invalid-metadata",
                name="Invalid Metadata",
                metadata=["not", "an", "object"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_non_string_code(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_environment(
                code=123,
                name="Invalid Code",
            )

        assert "code" in exc_info.value.message_dict

    def test_rejects_non_string_name(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_environment(
                code="invalid-name",
                name=123,
            )

        assert "name" in exc_info.value.message_dict

    def test_returns_saved_model_instance(self):
        environment = service.create_payment_provider_environment(
            code="saved-instance",
            name="Saved Instance",
        )

        assert isinstance(environment, PaymentProviderEnvironment)
        assert PaymentProviderEnvironment.objects.filter(pk=environment.pk).exists()


class TestUpdatePaymentProviderEnvironment:
    def test_updates_single_field(self):
        environment = PaymentProviderEnvironmentFactory(
            name="Original Name",
        )

        updated = service.update_payment_provider_environment(
            environment.id,
            name="Updated Name",
        )

        environment.refresh_from_db()

        assert updated.pk == environment.pk
        assert environment.name == "Updated Name"

    def test_updates_multiple_fields_from_dictionary(self):
        environment = PaymentProviderEnvironmentFactory()

        updated = service.update_payment_provider_environment(
            environment.id,
            {
                "code": "  updated-code  ",
                "name": "  Updated Name  ",
                "description": "Updated description.",
                "display_order": 12,
                "metadata": {"updated": True},
            },
        )

        environment.refresh_from_db()

        assert updated.pk == environment.pk
        assert environment.code == "updated-code"
        assert environment.name == "Updated Name"
        assert environment.description == "Updated description."
        assert environment.display_order == 12
        assert environment.metadata == {"updated": True}

    def test_keyword_arguments_override_dictionary_values(self):
        environment = PaymentProviderEnvironmentFactory(
            name="Original Name",
        )

        updated = service.update_payment_provider_environment(
            environment.id,
            {"name": "Dictionary Name"},
            name="Keyword Name",
        )

        assert updated.name == "Keyword Name"

    def test_accepts_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        updated = service.update_payment_provider_environment(
            str(environment.id),
            description="Updated through UUID string.",
        )

        assert updated.description == "Updated through UUID string."

    def test_normalizes_updated_code_and_name(self):
        environment = PaymentProviderEnvironmentFactory()

        updated = service.update_payment_provider_environment(
            environment.id,
            code="  NEW-CODE  ",
            name="  New Name  ",
        )

        assert updated.code == "new-code"
        assert updated.name == "New Name"

    def test_updates_environment_type_and_processing_mode_together(self):
        environment = PaymentProviderEnvironmentFactory()

        updated = service.update_payment_provider_environment(
            environment.id,
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        assert updated.environment_type == PaymentProviderEnvironment.EnvironmentType.PRODUCTION
        assert updated.is_test is False
        assert updated.is_live is True

    def test_rejects_empty_update(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(environment.id)

        assert "updates" in exc_info.value.message_dict

    def test_rejects_non_dictionary_updates(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                environment.id,
                updates=["invalid"],
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                environment.id,
                unsupported_field="value",
            )

        assert "updates" in exc_info.value.message_dict
        assert "unsupported_field" in str(exc_info.value)

    @pytest.mark.parametrize(
        "field,value",
        [
            ("id", uuid.uuid4()),
            ("pk", uuid.uuid4()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
        ],
    )
    def test_rejects_immutable_fields(self, field, value):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                **{field: value},
            )

    def test_rejects_invalid_metadata(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                environment.id,
                metadata="invalid",
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_invalid_environment_type_processing_mode(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            )

        environment.refresh_from_db()
        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.TEST
        assert environment.is_test is True
        assert environment.is_live is False

    def test_rejects_invalid_environment_identifier(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                "invalid-id",
                name="Updated",
            )

        assert "environment_id" in exc_info.value.message_dict

    def test_rejects_missing_environment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                uuid.uuid4(),
                name="Updated",
            )

        assert "environment_id" in exc_info.value.message_dict

    def test_rejects_duplicate_code(self):
        PaymentProviderEnvironmentFactory(code="existing-code")
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                code="existing-code",
            )

    def test_rejects_duplicate_name(self):
        PaymentProviderEnvironmentFactory(name="Existing Name")
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                name="Existing Name",
            )

    def test_allows_unchanged_unique_values(self):
        environment = PaymentProviderEnvironmentFactory()

        updated = service.update_payment_provider_environment(
            environment.id,
            code=environment.code,
            name=environment.name,
        )

        assert updated.pk == environment.pk

    def test_update_does_not_change_unprovided_fields(self):
        environment = PaymentProviderEnvironmentFactory(
            description="Original description",
            display_order=7,
            metadata={"original": True},
            is_system=True,
        )

        updated = service.update_payment_provider_environment(
            environment.id,
            name="Changed Name",
        )

        assert updated.description == "Original description"
        assert updated.display_order == 7
        assert updated.metadata == {"original": True}
        assert updated.is_system is True


class TestDeletePaymentProviderEnvironment:
    def test_deletes_existing_environment(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service.delete_payment_provider_environment(environment.id)

        assert result is True
        assert not PaymentProviderEnvironment.objects.filter(pk=environment.id).exists()

    def test_accepts_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service.delete_payment_provider_environment(str(environment.id))

        assert result is True
        assert not PaymentProviderEnvironment.objects.filter(pk=environment.id).exists()

    def test_rejects_invalid_identifier(self):
        with pytest.raises(ValidationError) as exc_info:
            service.delete_payment_provider_environment("invalid-id")

        assert "environment_id" in exc_info.value.message_dict

    def test_rejects_missing_environment(self):
        with pytest.raises(ValidationError) as exc_info:
            service.delete_payment_provider_environment(uuid.uuid4())

        assert "environment_id" in exc_info.value.message_dict

    def test_deletes_only_requested_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        other_environment = PaymentProviderEnvironmentFactory()

        service.delete_payment_provider_environment(environment.id)

        assert not PaymentProviderEnvironment.objects.filter(pk=environment.id).exists()
        assert PaymentProviderEnvironment.objects.filter(pk=other_environment.id).exists()


class TestEnvironmentActivation:
    def test_activates_inactive_environment(self):
        environment = PaymentProviderEnvironmentFactory(is_active=False)

        activated = service.activate_payment_provider_environment(environment.id)

        environment.refresh_from_db()

        assert activated.is_active is True
        assert environment.is_active is True

    def test_activation_is_idempotent(self):
        environment = PaymentProviderEnvironmentFactory(is_active=True)
        original_updated_at = environment.updated_at

        activated = service.activate_payment_provider_environment(environment.id)

        environment.refresh_from_db()

        assert activated.is_active is True
        assert environment.updated_at == original_updated_at

    def test_deactivates_active_environment(self):
        environment = PaymentProviderEnvironmentFactory(is_active=True)

        deactivated = service.deactivate_payment_provider_environment(environment.id)

        environment.refresh_from_db()

        assert deactivated.is_active is False
        assert environment.is_active is False

    def test_deactivation_is_idempotent(self):
        environment = PaymentProviderEnvironmentFactory(is_active=False)
        original_updated_at = environment.updated_at

        deactivated = service.deactivate_payment_provider_environment(environment.id)

        environment.refresh_from_db()

        assert deactivated.is_active is False
        assert environment.updated_at == original_updated_at

    def test_activation_rejects_invalid_identifier(self):
        with pytest.raises(ValidationError):
            service.activate_payment_provider_environment("invalid-id")

    def test_activation_rejects_missing_environment(self):
        with pytest.raises(ValidationError):
            service.activate_payment_provider_environment(uuid.uuid4())

    def test_deactivation_rejects_invalid_identifier(self):
        with pytest.raises(ValidationError):
            service.deactivate_payment_provider_environment("invalid-id")

    def test_deactivation_rejects_missing_environment(self):
        with pytest.raises(ValidationError):
            service.deactivate_payment_provider_environment(uuid.uuid4())


class TestEnvironmentRetrievalServices:
    def test_get_environment_returns_matching_record(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service.get_environment(environment.id)

        assert result == environment

    def test_get_environment_returns_none_for_invalid_identifier(self):
        assert service.get_environment("invalid-id") is None

    def test_get_environment_returns_none_for_missing_record(self):
        assert service.get_environment(uuid.uuid4()) is None

    def test_get_environment_by_id(self):
        environment = PaymentProviderEnvironmentFactory()

        assert service.get_environment_by_id(environment.id) == environment

    def test_get_environment_by_id_returns_none_for_missing_record(self):
        assert service.get_environment_by_id(uuid.uuid4()) is None

    def test_get_environment_by_code_is_case_insensitive(self):
        environment = PaymentProviderEnvironmentFactory(code="custom-code")

        assert service.get_environment_by_code("CUSTOM-CODE") == environment

    def test_get_environment_by_code_returns_none_for_missing_code(self):
        assert service.get_environment_by_code("missing-code") is None

    @pytest.mark.parametrize("code", [None, "", " "])
    def test_get_environment_by_code_returns_none_for_invalid_code(self, code):
        assert service.get_environment_by_code(code) is None

    def test_get_environment_by_name_is_case_insensitive(self):
        environment = PaymentProviderEnvironmentFactory(name="Custom Environment")

        assert service.get_environment_by_name("custom environment") == environment

    def test_get_environment_by_name_returns_none_for_missing_name(self):
        assert service.get_environment_by_name("Missing Environment") is None

    @pytest.mark.parametrize("name", [None, "", " "])
    def test_get_environment_by_name_returns_none_for_invalid_name(self, name):
        assert service.get_environment_by_name(name) is None

    def test_get_environment_passes_optimize_argument(self):
        environment = PaymentProviderEnvironmentFactory()

        with patch.object(
            service,
            "get_payment_provider_environment",
            return_value=environment,
        ) as selector:
            result = service.get_environment(environment.id, optimize=False)

        assert result == environment
        selector.assert_called_once_with(environment.id, optimize=False)

    def test_get_environment_by_id_passes_optimize_argument(self):
        environment = PaymentProviderEnvironmentFactory()

        with patch.object(
            service,
            "get_payment_provider_environment_by_id",
            return_value=environment,
        ) as selector:
            result = service.get_environment_by_id(
                environment.id,
                optimize=False,
            )

        assert result == environment
        selector.assert_called_once_with(environment.id, optimize=False)

    def test_get_environment_by_code_passes_optimize_argument(self):
        environment = PaymentProviderEnvironmentFactory()

        with patch.object(
            service,
            "get_payment_provider_environment_by_code",
            return_value=environment,
        ) as selector:
            result = service.get_environment_by_code(
                environment.code,
                optimize=False,
            )

        assert result == environment
        selector.assert_called_once_with(environment.code, optimize=False)

    def test_get_environment_by_name_passes_optimize_argument(self):
        environment = PaymentProviderEnvironmentFactory()

        with patch.object(
            service,
            "get_payment_provider_environment_by_name",
            return_value=environment,
        ) as selector:
            result = service.get_environment_by_name(
                environment.name,
                optimize=False,
            )

        assert result == environment
        selector.assert_called_once_with(environment.name, optimize=False)


class TestEnvironmentListServices:
    def test_get_environments_returns_all_matching_records(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        results = service.get_environments()

        assert set(results) == {first, second}

    def test_get_environments_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=True,
        )

        results = service.get_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=False,
        )

        assert list(results) == [matching]

    def test_get_environments_passes_all_filter_arguments(self):
        filters = {
            "code": "test-code",
            "name": "Test Name",
            "environment_type": PaymentProviderEnvironment.EnvironmentType.TEST,
            "is_test": True,
            "is_live": False,
            "is_active": True,
            "is_system": False,
            "display_order": 3,
            "min_display_order": 1,
            "max_display_order": 5,
            "search": "term",
            "created_after": timezone.now(),
            "created_before": timezone.now(),
            "updated_after": timezone.now(),
            "updated_before": timezone.now(),
            "order_by": ("name",),
            "limit": 10,
            "optimize": False,
        }

        with patch.object(
            service,
            "get_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_environments(**filters)

        assert result == []
        selector.assert_called_once_with(**filters)

    def test_get_environments_by_type_filters_records(self):
        matching = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=True,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=False,
        )

        results = service.get_environments_by_type(
            PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=True,
        )

        assert list(results) == [matching]

    def test_get_environments_by_type_passes_arguments(self):
        with patch.object(
            service,
            "get_payment_provider_environments_by_type",
            return_value=[],
        ) as selector:
            result = service.get_environments_by_type(
                PaymentProviderEnvironment.EnvironmentType.TEST,
                is_active=False,
                order_by="-name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
            order_by="-name",
            optimize=False,
        )

    def test_get_environments_supports_limit(self):
        PaymentProviderEnvironmentFactory.create_batch(3)

        results = service.get_environments(limit=2)

        assert len(results) == 2

    def test_get_environments_supports_explicit_ordering(self):
        second = PaymentProviderEnvironmentFactory(
            code="second-order",
            name="Second Order",
            display_order=2,
        )
        first = PaymentProviderEnvironmentFactory(
            code="first-order",
            name="First Order",
            display_order=1,
        )

        results = service.get_environments(order_by="display_order")

        assert list(results)[:2] == [first, second]


class TestEnvironmentCategoryServices:
    def test_get_active_environments(self):
        active = PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        assert list(service.get_active_environments()) == [active]

    def test_get_active_environments_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )
        PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )
        PaymentProviderEnvironmentFactory(is_active=False)

        results = service.get_active_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        assert list(results) == [matching]

    def test_get_active_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_active_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_active_environments(
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=True,
                is_live=False,
                order_by="name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
            order_by="name",
            optimize=False,
        )

    def test_get_inactive_environments(self):
        inactive = PaymentProviderEnvironmentFactory(is_active=False)
        PaymentProviderEnvironmentFactory(is_active=True)

        assert list(service.get_inactive_environments()) == [inactive]

    def test_get_inactive_environments_filters_by_type(self):
        matching = PaymentProviderEnvironmentFactory(
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )
        PaymentProviderEnvironmentFactory(
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )

        results = service.get_inactive_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        assert list(results) == [matching]

    def test_get_inactive_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_inactive_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_inactive_environments(
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                order_by="-name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            order_by="-name",
            optimize=False,
        )

    def test_get_test_environments(self):
        test_environment = PaymentProviderEnvironmentFactory()
        PaymentProviderEnvironmentFactory.production()

        assert list(service.get_test_environments()) == [test_environment]

    def test_get_test_environments_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(is_active=False)
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        results = service.get_test_environments(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )

        assert list(results) == [matching]

    def test_get_test_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_test_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_test_environments(
                is_active=False,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                order_by="name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            order_by="name",
            optimize=False,
        )

    def test_get_live_environments(self):
        live = PaymentProviderEnvironmentFactory.production()
        PaymentProviderEnvironmentFactory()

        assert list(service.get_live_environments()) == [live]

    def test_get_live_environments_filters_active_status(self):
        active_live = PaymentProviderEnvironmentFactory.production()
        PaymentProviderEnvironmentFactory.production(is_active=False)

        assert list(service.get_live_environments(is_active=True)) == [active_live]

    def test_get_live_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_live_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_live_environments(
                is_active=False,
                order_by="-name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            is_active=False,
            order_by="-name",
            optimize=False,
        )

    def test_get_system_environments(self):
        system = PaymentProviderEnvironmentFactory(is_system=True)
        PaymentProviderEnvironmentFactory(is_system=False)

        assert list(service.get_system_environments()) == [system]

    def test_get_system_environments_filters_active_status(self):
        active_system = PaymentProviderEnvironmentFactory(
            is_system=True,
            is_active=True,
        )
        PaymentProviderEnvironmentFactory(
            is_system=True,
            is_active=False,
        )

        assert list(service.get_system_environments(is_active=True)) == [active_system]

    def test_get_system_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_system_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_system_environments(
                is_active=True,
                order_by="name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            is_active=True,
            order_by="name",
            optimize=False,
        )

    def test_get_custom_environments(self):
        custom = PaymentProviderEnvironmentFactory(is_system=False)
        PaymentProviderEnvironmentFactory(is_system=True)

        assert list(service.get_custom_environments()) == [custom]

    def test_get_custom_environments_filters_active_status(self):
        active_custom = PaymentProviderEnvironmentFactory(
            is_system=False,
            is_active=True,
        )
        PaymentProviderEnvironmentFactory(
            is_system=False,
            is_active=False,
        )

        assert list(service.get_custom_environments(is_active=True)) == [active_custom]

    def test_get_custom_environments_passes_arguments(self):
        with patch.object(
            service,
            "get_custom_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.get_custom_environments(
                is_active=False,
                order_by="-name",
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            is_active=False,
            order_by="-name",
            optimize=False,
        )


class TestEnvironmentSearchService:
    def test_searches_by_code(self):
        matching = PaymentProviderEnvironmentFactory(
            code="gateway-sandbox",
        )
        PaymentProviderEnvironmentFactory(code="unrelated")

        results = service.search_environments("gateway")

        assert list(results) == [matching]

    def test_searches_by_name(self):
        matching = PaymentProviderEnvironmentFactory(
            name="Gateway Sandbox Environment",
        )
        PaymentProviderEnvironmentFactory(name="Unrelated Environment")

        results = service.search_environments("sandbox")

        assert list(results) == [matching]

    def test_searches_by_description(self):
        matching = PaymentProviderEnvironmentFactory(
            description="Dedicated gateway integration environment",
        )
        PaymentProviderEnvironmentFactory(
            description="Unrelated description",
        )

        results = service.search_environments("gateway integration")

        assert list(results) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentProviderEnvironmentFactory(
            code="case-search",
            name="Case Search",
        )

        results = service.search_environments("CASE SEARCH")

        assert list(results) == [matching]

    def test_search_returns_empty_for_blank_term(self):
        PaymentProviderEnvironmentFactory()

        assert list(service.search_environments("")) == []
        assert list(service.search_environments("   ")) == []

    @pytest.mark.parametrize("search_term", [None, 123, [], {}])
    def test_search_returns_empty_for_non_string_term(self, search_term):
        PaymentProviderEnvironmentFactory()

        assert list(service.search_environments(search_term)) == []

    def test_search_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            code="matching-search",
            is_active=True,
            is_system=True,
        )
        PaymentProviderEnvironmentFactory(
            code="matching-search-inactive",
            is_active=False,
            is_system=True,
        )
        PaymentProviderEnvironmentFactory(
            code="matching-search-custom",
            is_active=True,
            is_system=False,
        )

        results = service.search_environments(
            "matching-search",
            is_active=True,
            is_system=True,
        )

        assert list(results) == [matching]

    def test_search_supports_limit(self):
        PaymentProviderEnvironmentFactory(code="limited-search-one")
        PaymentProviderEnvironmentFactory(code="limited-search-two")
        PaymentProviderEnvironmentFactory(code="limited-search-three")

        results = service.search_environments("limited-search", limit=2)

        assert len(results) == 2

    def test_search_passes_arguments(self):
        with patch.object(
            service,
            "search_payment_provider_environments",
            return_value=[],
        ) as selector:
            result = service.search_environments(
                "term",
                is_active=True,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=True,
                is_live=False,
                is_system=False,
                order_by="name",
                limit=5,
                optimize=False,
            )

        assert result == []
        selector.assert_called_once_with(
            "term",
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
            is_system=False,
            order_by="name",
            limit=5,
            optimize=False,
        )


class TestEnvironmentExistenceService:
    def test_exists_by_id(self):
        environment = PaymentProviderEnvironmentFactory()

        assert service.environment_exists(environment_id=environment.id) is True

    def test_exists_by_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        assert service.environment_exists(environment_id=str(environment.id)) is True

    def test_exists_by_code_case_insensitively(self):
        PaymentProviderEnvironmentFactory(code="unique-code")

        assert service.environment_exists(code="UNIQUE-CODE") is True

    def test_exists_by_name_case_insensitively(self):
        PaymentProviderEnvironmentFactory(name="Unique Name")

        assert service.environment_exists(name="unique name") is True

    def test_combines_supplied_identifiers(self):
        environment = PaymentProviderEnvironmentFactory(
            code="combined-code",
            name="Combined Name",
        )

        assert service.environment_exists(
            environment_id=environment.id,
            code="COMBINED-CODE",
            name="combined name",
        ) is True

    def test_combined_identifiers_must_match_same_record(self):
        first = PaymentProviderEnvironmentFactory(code="first-code")
        second = PaymentProviderEnvironmentFactory(name="Second Name")

        assert service.environment_exists(
            code=first.code,
            name=second.name,
        ) is False

    def test_returns_false_when_no_identifier_is_supplied(self):
        PaymentProviderEnvironmentFactory()

        assert service.environment_exists() is False

    def test_returns_false_for_invalid_environment_id(self):
        assert service.environment_exists(environment_id="invalid-id") is False

    @pytest.mark.parametrize("code", ["", " ", None])
    def test_returns_false_for_invalid_code(self, code):
        assert service.environment_exists(code=code) is False

    @pytest.mark.parametrize("name", ["", " ", None])
    def test_returns_false_for_invalid_name(self, name):
        assert service.environment_exists(name=name) is False

    def test_excludes_matching_environment_id(self):
        environment = PaymentProviderEnvironmentFactory()

        assert service.environment_exists(
            code=environment.code,
            exclude_id=environment.id,
        ) is False

    def test_exclusion_does_not_hide_another_matching_record(self):
        first = PaymentProviderEnvironmentFactory(code="shared-search")
        second = PaymentProviderEnvironmentFactory(code="shared-search")

        assert service.environment_exists(
            code=first.code,
            exclude_id=first.id,
        ) is True
        assert PaymentProviderEnvironment.objects.filter(pk=second.id).exists()

    def test_returns_false_for_invalid_exclusion_id(self):
        environment = PaymentProviderEnvironmentFactory()

        assert service.environment_exists(
            code=environment.code,
            exclude_id="invalid-id",
        ) is False


class TestEnvironmentAggregateAndProjectionServices:
    def test_count_environments_returns_total(self):
        PaymentProviderEnvironmentFactory.create_batch(3)

        assert service.count_environments() == 3

    def test_count_environments_applies_filters(self):
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
            is_system=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=True,
            is_system=False,
        )

        assert service.count_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=False,
        ) == 1

    def test_count_environments_passes_arguments(self):
        with patch.object(
            service,
            "count_payment_provider_environments",
            return_value=7,
        ) as selector:
            result = service.count_environments(
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=True,
                is_live=False,
                is_active=True,
                is_system=False,
            )

        assert result == 7
        selector.assert_called_once_with(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
            is_active=True,
            is_system=False,
        )

    def test_get_environment_types_returns_model_choices(self):
        assert service.get_environment_types() == PaymentProviderEnvironment.EnvironmentType.choices

    def test_get_environment_types_delegates_to_selector(self):
        choices = [("CUSTOM", "Custom")]

        with patch.object(
            service,
            "get_payment_provider_environment_types",
            return_value=choices,
        ) as selector:
            result = service.get_environment_types()

        assert result == choices
        selector.assert_called_once_with()

    def test_get_environment_ids_returns_all_matching_ids(self):
        first = PaymentProviderEnvironmentFactory(is_active=True)
        second = PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        results = set(service.get_environment_ids(is_active=True))

        assert results == {first.id, second.id}

    def test_get_environment_ids_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )
        PaymentProviderEnvironmentFactory(
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory.production()

        results = set(
            service.get_environment_ids(
                is_active=True,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=True,
                is_live=False,
            )
        )

        assert results == {matching.id}

    def test_get_environment_ids_passes_arguments(self):
        with patch.object(
            service,
            "get_payment_provider_environment_ids",
            return_value=[],
        ) as selector:
            result = service.get_environment_ids(
                is_active=True,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                is_test=True,
                is_live=False,
            )

        assert result == []
        selector.assert_called_once_with(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

    def test_get_environment_values_returns_default_projection(self):
        environment = PaymentProviderEnvironmentFactory(
            code="projection-code",
            name="Projection Environment",
            is_active=True,
        )

        results = list(service.get_environment_values())

        assert len(results) == 1
        assert results[0] == {
            "id": environment.id,
            "code": environment.code,
            "name": environment.name,
            "environment_type": environment.environment_type,
            "is_test": environment.is_test,
            "is_live": environment.is_live,
            "is_active": environment.is_active,
            "is_system": environment.is_system,
            "display_order": environment.display_order,
        }

    def test_get_environment_values_supports_custom_fields(self):
        environment = PaymentProviderEnvironmentFactory(
            code="custom-projection",
            name="Custom Projection",
            description="Projection description",
        )

        results = list(
            service.get_environment_values(
                fields=("code", "name", "description"),
            )
        )

        assert results == [{
            "code": environment.code,
            "name": environment.name,
            "description": environment.description,
        }]

    def test_get_environment_values_applies_filters(self):
        matching = PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(is_active=False)
        PaymentProviderEnvironmentFactory(
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        results = list(
            service.get_environment_values(
                fields=("id", "code"),
                is_active=True,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            )
        )

        assert results == [{
            "id": matching.id,
            "code": matching.code,
        }]

    def test_get_environment_values_passes_arguments(self):
        values = [{"code": "test"}]

        with patch.object(
            service,
            "get_payment_provider_environment_values",
            return_value=values,
        ) as selector:
            result = service.get_environment_values(
                fields=("code", "name"),
                is_active=True,
                environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            )

        assert result == values
        selector.assert_called_once_with(
            fields=("code", "name"),
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )


class TestEnvironmentServiceTransactionsAndPersistence:
    def test_create_persists_created_and_updated_timestamps(self):
        before_creation = timezone.now()

        environment = service.create_payment_provider_environment(
            code="timestamped-environment",
            name="Timestamped Environment",
        )

        after_creation = timezone.now()

        assert before_creation <= environment.created_at <= after_creation
        assert before_creation <= environment.updated_at <= after_creation

    def test_update_refreshes_updated_at(self):
        environment = PaymentProviderEnvironmentFactory()
        original_updated_at = environment.updated_at

        updated = service.update_payment_provider_environment(
            environment.id,
            description="Timestamp update",
        )

        assert updated.updated_at >= original_updated_at

    def test_failed_update_does_not_persist_changes(self):
        environment = PaymentProviderEnvironmentFactory(
            name="Original Environment",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                name="   ",
            )

        environment.refresh_from_db()
        assert environment.name == "Original Environment"

    def test_failed_update_does_not_persist_invalid_processing_mode(self):
        environment = PaymentProviderEnvironmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_environment(
                environment.id,
                is_test=False,
                is_live=False,
            )

        environment.refresh_from_db()
        assert environment.is_test is True
        assert environment.is_live is False

    def test_delete_returns_true_only_after_deletion(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service.delete_payment_provider_environment(environment.id)

        assert result is True
        assert PaymentProviderEnvironment.objects.count() == 0

    def test_activation_persists_active_state(self):
        environment = PaymentProviderEnvironmentFactory(is_active=False)

        service.activate_payment_provider_environment(environment.id)

        assert PaymentProviderEnvironment.objects.get(pk=environment.id).is_active is True

    def test_deactivation_persists_inactive_state(self):
        environment = PaymentProviderEnvironmentFactory(is_active=True)

        service.deactivate_payment_provider_environment(environment.id)

        assert PaymentProviderEnvironment.objects.get(pk=environment.id).is_active is False


class TestEnvironmentServiceInternalSaveHelper:
    def test_save_validated_calls_full_clean_and_save(self):
        environment = PaymentProviderEnvironmentFactory.build()

        with (
            patch.object(environment, "full_clean") as full_clean,
            patch.object(environment, "save") as save,
        ):
            result = service._save_validated(environment)

        assert result is environment
        full_clean.assert_called_once_with()
        save.assert_called_once_with()

    def test_save_validated_returns_environment(self):
        environment = PaymentProviderEnvironmentFactory()

        result = service._save_validated(environment)

        assert result is environment


class TestEnvironmentServiceErrorHandling:
    def test_create_converts_integrity_error_to_validation_error(self, monkeypatch):
        def raise_integrity_error(environment):
            raise IntegrityError("database integrity failure")

        monkeypatch.setattr(service, "_save_validated", raise_integrity_error)

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_environment(
                code="integrity-create",
                name="Integrity Create",
            )

        assert "environment" in exc_info.value.message_dict

    def test_update_converts_integrity_error_to_validation_error(self, monkeypatch):
        environment = PaymentProviderEnvironmentFactory()

        def raise_integrity_error(instance):
            raise IntegrityError("database integrity failure")

        monkeypatch.setattr(service, "_save_validated", raise_integrity_error)

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_environment(
                environment.id,
                description="Updated description",
            )

        assert "environment" in exc_info.value.message_dict