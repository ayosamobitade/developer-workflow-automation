import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderEnvironmentCreation:
    def test_factory_creates_valid_environment(self):
        environment = PaymentProviderEnvironmentFactory()

        assert environment.pk is not None
        assert environment.code.startswith("payment-environment-")
        assert environment.name.startswith("Payment Environment ")
        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.TEST
        assert environment.is_test is True
        assert environment.is_live is False
        assert environment.is_active is True
        assert environment.is_system is False
        assert isinstance(environment.metadata, dict)

    def test_default_field_values(self):
        environment = PaymentProviderEnvironmentFactory()

        assert environment.environment_type == PaymentProviderEnvironment.EnvironmentType.TEST
        assert environment.is_test is True
        assert environment.is_live is False
        assert environment.is_active is True
        assert environment.is_system is False
        assert environment.display_order >= 0
        assert environment.metadata == {}

    def test_uuid_primary_key_is_generated(self):
        environment = PaymentProviderEnvironmentFactory()

        assert environment.pk is not None
        assert len(str(environment.pk)) == 36

    def test_created_and_updated_timestamps_are_populated(self):
        environment = PaymentProviderEnvironmentFactory()

        assert environment.created_at is not None
        assert environment.updated_at is not None

    def test_string_representation_returns_name(self):
        environment = PaymentProviderEnvironmentFactory(name="Production")

        assert str(environment) == "Production"

    def test_factory_generates_unique_codes_and_names(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        assert first.code != second.code
        assert first.name != second.name


class TestPaymentProviderEnvironmentNormalization:
    def test_code_is_stripped_and_lowercased_on_save(self):
        environment = PaymentProviderEnvironmentFactory(
            code="  TEST-ENVIRONMENT  ",
        )

        assert environment.code == "test-environment"

    def test_name_is_stripped_on_save(self):
        environment = PaymentProviderEnvironmentFactory(
            name="  Test Environment  ",
        )

        assert environment.name == "Test Environment"

    def test_clean_normalizes_code_and_name(self):
        environment = PaymentProviderEnvironment(
            code="  CUSTOM-ENV  ",
            name="  Custom Environment  ",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        environment.clean()

        assert environment.code == "custom-env"
        assert environment.name == "Custom Environment"

    def test_clean_converts_none_metadata_to_empty_dictionary(self):
        environment = PaymentProviderEnvironmentFactory.build(metadata=None)

        environment.clean()

        assert environment.metadata == {}

    def test_save_persists_normalized_values(self):
        environment = PaymentProviderEnvironmentFactory.build(
            code="  STAGING-ENV  ",
            name="  Staging Environment  ",
        )

        environment.save()

        environment.refresh_from_db()

        assert environment.code == "staging-env"
        assert environment.name == "Staging Environment"


class TestPaymentProviderEnvironmentTypes:
    @pytest.mark.parametrize(
        ("environment_type", "is_test", "is_live"),
        [
            (
                PaymentProviderEnvironment.EnvironmentType.DEVELOPMENT,
                True,
                False,
            ),
            (
                PaymentProviderEnvironment.EnvironmentType.TEST,
                True,
                False,
            ),
            (
                PaymentProviderEnvironment.EnvironmentType.SANDBOX,
                True,
                False,
            ),
            (
                PaymentProviderEnvironment.EnvironmentType.STAGING,
                True,
                False,
            ),
            (
                PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
                False,
                True,
            ),
        ],
    )
    def test_valid_environment_type_and_processing_mode(
        self,
        environment_type,
        is_test,
        is_live,
    ):
        environment = PaymentProviderEnvironmentFactory(
            environment_type=environment_type,
            is_test=is_test,
            is_live=is_live,
        )

        assert environment.environment_type == environment_type
        assert environment.is_test is is_test
        assert environment.is_live is is_live

    @pytest.mark.parametrize(
        "environment_type",
        [
            PaymentProviderEnvironment.EnvironmentType.DEVELOPMENT,
            PaymentProviderEnvironment.EnvironmentType.TEST,
            PaymentProviderEnvironment.EnvironmentType.SANDBOX,
            PaymentProviderEnvironment.EnvironmentType.STAGING,
        ],
    )
    def test_non_production_types_reject_live_processing(
        self,
        environment_type,
    ):
        environment = PaymentProviderEnvironment(
            code="non-production",
            name="Non Production",
            environment_type=environment_type,
            is_test=False,
            is_live=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "is_test" in exc_info.value.message_dict
        assert "is_live" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("is_test", "is_live"),
        [
            (False, False),
            (True, True),
        ],
    )
    def test_non_production_types_require_test_only_mode(
        self,
        is_test,
        is_live,
    ):
        environment = PaymentProviderEnvironment(
            code="invalid-test-mode",
            name="Invalid Test Mode",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=is_test,
            is_live=is_live,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "is_test" in exc_info.value.message_dict
        assert "is_live" in exc_info.value.message_dict

    def test_production_rejects_test_processing_mode(self):
        environment = PaymentProviderEnvironment(
            code="invalid-production",
            name="Invalid Production",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "is_test" in exc_info.value.message_dict
        assert "is_live" in exc_info.value.message_dict

    def test_production_rejects_both_processing_modes_enabled(self):
        environment = PaymentProviderEnvironment(
            code="invalid-production-mode",
            name="Invalid Production Mode",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=True,
            is_live=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "is_test" in exc_info.value.message_dict
        assert "is_live" in exc_info.value.message_dict

    def test_production_requires_live_processing(self):
        environment = PaymentProviderEnvironment(
            code="production-without-live",
            name="Production Without Live",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "is_live" in exc_info.value.message_dict

    def test_unknown_environment_type_is_rejected(self):
        environment = PaymentProviderEnvironment(
            code="unknown-environment",
            name="Unknown Environment",
            environment_type="UNKNOWN",
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "environment_type" in exc_info.value.message_dict


class TestPaymentProviderEnvironmentValidation:
    def test_empty_code_is_rejected(self):
        environment = PaymentProviderEnvironment(
            code="",
            name="Environment Without Code",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.clean()

        assert "code" in exc_info.value.message_dict

    def test_whitespace_only_code_is_rejected(self):
        environment = PaymentProviderEnvironment(
            code="   ",
            name="Environment With Blank Code",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.clean()

        assert "code" in exc_info.value.message_dict

    def test_empty_name_is_rejected(self):
        environment = PaymentProviderEnvironment(
            code="environment-without-name",
            name="",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.clean()

        assert "name" in exc_info.value.message_dict

    def test_whitespace_only_name_is_rejected(self):
        environment = PaymentProviderEnvironment(
            code="environment-with-blank-name",
            name="   ",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_test=True,
            is_live=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.clean()

        assert "name" in exc_info.value.message_dict

    def test_non_dictionary_metadata_is_rejected(self):
        environment = PaymentProviderEnvironmentFactory.build(
            metadata=["not", "a", "dictionary"],
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_metadata_accepts_nested_json_values(self):
        metadata = {
            "region": "africa",
            "features": {
                "supports_refunds": True,
                "supported_methods": ["card", "transfer"],
            },
            "priority": 2,
        }
        environment = PaymentProviderEnvironmentFactory(metadata=metadata)

        assert environment.metadata == metadata

    def test_code_exceeding_maximum_length_is_rejected(self):
        environment = PaymentProviderEnvironmentFactory.build(
            code="a" * 51,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_name_exceeding_maximum_length_is_rejected(self):
        environment = PaymentProviderEnvironmentFactory.build(
            name="a" * 101,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_negative_display_order_is_rejected(self):
        environment = PaymentProviderEnvironmentFactory.build(
            display_order=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            environment.full_clean()

        assert "display_order" in exc_info.value.message_dict


class TestPaymentProviderEnvironmentUniqueness:
    def test_code_must_be_unique(self):
        existing = PaymentProviderEnvironmentFactory()

        duplicate = PaymentProviderEnvironmentFactory.build(
            code=existing.code,
            name="Different Environment Name",
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_name_must_be_unique(self):
        existing = PaymentProviderEnvironmentFactory()

        duplicate = PaymentProviderEnvironmentFactory.build(
            code="different-environment-code",
            name=existing.name,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_database_rejects_duplicate_code(self):
        existing = PaymentProviderEnvironmentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderEnvironment.objects.create(
                    code=existing.code,
                    name="Another Environment",
                    environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                    is_test=True,
                    is_live=False,
                )

    def test_database_rejects_duplicate_name(self):
        existing = PaymentProviderEnvironmentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderEnvironment.objects.create(
                    code="another-environment-code",
                    name=existing.name,
                    environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
                    is_test=True,
                    is_live=False,
                )


class TestPaymentProviderEnvironmentPersistence:
    def test_environment_can_be_retrieved_from_database(self):
        environment = PaymentProviderEnvironmentFactory()

        retrieved = PaymentProviderEnvironment.objects.get(pk=environment.pk)

        assert retrieved.code == environment.code
        assert retrieved.name == environment.name
        assert retrieved.environment_type == environment.environment_type

    def test_environment_can_be_updated(self):
        environment = PaymentProviderEnvironmentFactory(
            name="Original Environment",
        )

        environment.name = "Updated Environment"
        environment.description = "Updated description"
        environment.save()

        environment.refresh_from_db()

        assert environment.name == "Updated Environment"
        assert environment.description == "Updated description"

    def test_updated_at_changes_after_save(self):
        environment = PaymentProviderEnvironmentFactory()
        original_updated_at = environment.updated_at

        environment.description = "A changed description"
        environment.save()
        environment.refresh_from_db()

        assert environment.updated_at >= original_updated_at

    def test_environment_can_be_deactivated(self):
        environment = PaymentProviderEnvironmentFactory(is_active=False)

        assert environment.is_active is False

        environment.refresh_from_db()

        assert environment.is_active is False

    def test_system_environment_flag_is_persisted(self):
        environment = PaymentProviderEnvironmentFactory(is_system=True)

        environment.refresh_from_db()

        assert environment.is_system is True

    def test_metadata_is_persisted(self):
        metadata = {
            "region": "west-africa",
            "supports_recurring": True,
            "supported_methods": ["card", "transfer"],
        }
        environment = PaymentProviderEnvironmentFactory(metadata=metadata)

        environment.refresh_from_db()

        assert environment.metadata == metadata

    def test_display_order_is_persisted(self):
        environment = PaymentProviderEnvironmentFactory(display_order=25)

        environment.refresh_from_db()

        assert environment.display_order == 25


class TestPaymentProviderEnvironmentOrdering:
    def test_default_ordering_uses_display_order_then_name(self):
        later = PaymentProviderEnvironmentFactory(
            code="later-environment",
            name="Zulu Environment",
            display_order=10,
        )
        first_alphabetically = PaymentProviderEnvironmentFactory(
            code="first-environment",
            name="Alpha Environment",
            display_order=10,
        )
        first_by_order = PaymentProviderEnvironmentFactory(
            code="lowest-order-environment",
            name="Zulu Lowest Environment",
            display_order=1,
        )

        environments = list(PaymentProviderEnvironment.objects.all())

        assert environments.index(first_by_order) < environments.index(
            first_alphabetically
        )
        assert environments.index(first_alphabetically) < environments.index(later)

    def test_environments_with_different_display_orders_are_ordered_correctly(self):
        high = PaymentProviderEnvironmentFactory(
            code="high-order",
            name="High Order",
            display_order=100,
        )
        low = PaymentProviderEnvironmentFactory(
            code="low-order",
            name="Low Order",
            display_order=1,
        )

        environments = list(PaymentProviderEnvironment.objects.all())

        assert environments.index(low) < environments.index(high)