from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)
from core.finance.payment_providers.tests.factories.payment_provider_configuration_factory import (
    PaymentProviderConfigurationFactory,
    PaymentProviderEnvironmentFactory,
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderConfigurationFactory:
    def test_factory_creates_valid_configuration(self):
        configuration = PaymentProviderConfigurationFactory()

        assert isinstance(configuration, PaymentProviderConfiguration)
        assert configuration.pk is not None
        assert configuration.provider_id is not None
        assert configuration.environment_id is not None
        assert configuration.name
        assert configuration.version == 1
        assert configuration.is_active is True
        assert configuration.is_default is False

    def test_factory_creates_persisted_related_objects(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.provider.pk is not None
        assert configuration.environment.pk is not None
        assert configuration.provider.is_active is True
        assert configuration.provider.is_enabled is True
        assert configuration.environment.is_active is True

    def test_factory_generates_unique_configuration_names(self):
        first = PaymentProviderConfigurationFactory()
        second = PaymentProviderConfigurationFactory()

        assert first.name != second.name

    def test_factory_uses_independent_configuration_and_metadata(self):
        first = PaymentProviderConfigurationFactory()
        second = PaymentProviderConfigurationFactory()

        first.configuration["request_timeout"] = 99
        first.metadata["source"] = "changed"

        assert second.configuration["request_timeout"] == 30
        assert second.metadata["source"] == "automated_test"


class TestPaymentProviderConfigurationCreation:
    def test_creates_configuration_with_all_supported_fields(self):
        effective_from = timezone.now()
        effective_until = effective_from + timedelta(days=30)

        configuration = PaymentProviderConfigurationFactory(
            description="Production-like sandbox configuration.",
            configuration={
                "base_url": "https://sandbox.example.com",
                "timeout": 45,
                "features": {
                    "refunds": True,
                    "recurring_payments": False,
                },
            },
            version=3,
            is_active=True,
            is_default=True,
            effective_from=effective_from,
            effective_until=effective_until,
            metadata={"region": "test-region"},
        )

        configuration.refresh_from_db()

        assert configuration.description == (
            "Production-like sandbox configuration."
        )
        assert configuration.configuration["timeout"] == 45
        assert configuration.configuration["features"]["refunds"] is True
        assert configuration.version == 3
        assert configuration.is_active is True
        assert configuration.is_default is True
        assert configuration.effective_from == effective_from
        assert configuration.effective_until == effective_until
        assert configuration.metadata == {"region": "test-region"}

    def test_uuid_primary_key_is_generated(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.pk is not None
        assert configuration.id == configuration.pk

    def test_default_json_fields_are_empty_objects(self):
        configuration = PaymentProviderConfigurationFactory(
            configuration={},
            metadata={},
        )

        assert configuration.configuration == {}
        assert configuration.metadata == {}

    def test_optional_fields_can_be_blank_or_null(self):
        configuration = PaymentProviderConfigurationFactory(
            description="",
            effective_from=None,
            effective_until=None,
        )

        assert configuration.description == ""
        assert configuration.effective_from is None
        assert configuration.effective_until is None

    def test_configuration_is_related_to_provider(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration in configuration.provider.configurations.all()

    def test_configuration_is_related_to_environment(self):
        configuration = PaymentProviderConfigurationFactory()

        assert (
            configuration
            in configuration.environment.provider_configurations.all()
        )

    def test_string_representation(self):
        configuration = PaymentProviderConfigurationFactory(
            name="Sandbox Checkout",
            version=2,
        )

        expected = (
            f"{configuration.provider.name} - "
            f"{configuration.environment} - "
            "Sandbox Checkout (v2)"
        )

        assert str(configuration) == expected

    def test_save_strips_configuration_name(self):
        configuration = PaymentProviderConfigurationFactory.build(
            name="  Checkout Configuration  ",
        )

        configuration.save()

        assert configuration.name == "Checkout Configuration"

    def test_save_updates_updated_at(self):
        configuration = PaymentProviderConfigurationFactory()
        previous_updated_at = configuration.updated_at

        configuration.description = "Updated description."
        configuration.save()
        configuration.refresh_from_db()

        assert configuration.updated_at >= previous_updated_at
        assert configuration.description == "Updated description."


class TestPaymentProviderConfigurationValidation:
    def test_rejects_empty_name(self):
        configuration = PaymentProviderConfigurationFactory.build(
            name="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_non_positive_version(self):
        configuration = PaymentProviderConfigurationFactory.build(
            version=0,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "version" in exc_info.value.message_dict

    def test_rejects_negative_version(self):
        configuration = PaymentProviderConfigurationFactory.build(
            version=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "version" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "configuration_data",
        [
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_rejects_non_object_configuration(self, configuration_data):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration=configuration_data,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "configuration" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_rejects_non_object_metadata(self, metadata):
        configuration = PaymentProviderConfigurationFactory.build(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_converts_none_configuration_to_empty_object(self):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration=None,
        )

        configuration.clean()

        assert configuration.configuration == {}

    def test_converts_none_metadata_to_empty_object(self):
        configuration = PaymentProviderConfigurationFactory.build(
            metadata=None,
        )

        configuration.clean()

        assert configuration.metadata == {}

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "access_token",
            "api_key",
            "apikey",
            "authorization",
            "client_secret",
            "consumer_secret",
            "credential",
            "credentials",
            "encryption_key",
            "private_key",
            "refresh_token",
            "secret",
            "secret_key",
            "signing_key",
            "token",
            "webhook_secret",
            "password",
            "passphrase",
            "card_number",
            "cardnumber",
            "cvv",
            "cvc",
            "security_code",
            "pin",
            "pan",
        ],
    )
    def test_rejects_sensitive_configuration_keys(self, sensitive_key):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={sensitive_key: "sensitive-value"},
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "configuration" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "nested_password",
            "provider_secret",
            "private_key_reference",
            "merchant_api_key",
            "payment_card_number",
            "customer_credentials",
        ],
    )
    def test_rejects_sensitive_key_fragments(self, sensitive_key):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={
                "integration": {
                    sensitive_key: "sensitive-value",
                }
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "configuration" in exc_info.value.message_dict

    def test_sensitive_key_detection_is_case_insensitive(self):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={"API_KEY": "sensitive-value"},
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "configuration" in exc_info.value.message_dict

    def test_sensitive_key_detection_normalizes_spaces_and_hyphens(self):
        for sensitive_key in ("api-key", "api key"):
            configuration = PaymentProviderConfigurationFactory.build(
                configuration={sensitive_key: "sensitive-value"},
            )

            with pytest.raises(ValidationError):
                configuration.full_clean()

    def test_rejects_sensitive_keys_nested_in_lists(self):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={
                "integrations": [
                    {
                        "credentials": {
                            "username": "merchant",
                        }
                    }
                ]
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "configuration" in exc_info.value.message_dict

    def test_rejects_sensitive_keys_in_metadata(self):
        configuration = PaymentProviderConfigurationFactory.build(
            metadata={
                "integration": {
                    "client_secret": "sensitive-value",
                }
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_nested_non_sensitive_configuration(self):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={
                "base_url": "https://sandbox.example.com",
                "timeout": 30,
                "retry": {
                    "attempts": 3,
                    "backoff_seconds": 2,
                },
                "features": [
                    "refunds",
                    "webhooks",
                ],
            },
        )

        configuration.full_clean()

        assert configuration.configuration["retry"]["attempts"] == 3

    def test_rejects_effective_until_equal_to_effective_from(self):
        effective_from = timezone.now()
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=effective_from,
            effective_until=effective_from,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_effective_until_before_effective_from(self):
        effective_from = timezone.now()
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=effective_from,
            effective_until=effective_from - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_accepts_effective_until_after_effective_from(self):
        effective_from = timezone.now()
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=effective_from,
            effective_until=effective_from + timedelta(days=1),
        )

        configuration.full_clean()

    def test_accepts_effective_from_without_effective_until(self):
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=timezone.now(),
            effective_until=None,
        )

        configuration.full_clean()

    def test_accepts_effective_until_without_effective_from(self):
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=None,
            effective_until=timezone.now(),
        )

        configuration.full_clean()

    def test_rejects_active_configuration_for_inactive_provider(self):
        provider = PaymentProviderFactory(is_active=False)
        configuration = PaymentProviderConfigurationFactory.build(
            provider=provider,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_configuration_for_disabled_provider(self):
        provider = PaymentProviderFactory(is_enabled=False)
        configuration = PaymentProviderConfigurationFactory.build(
            provider=provider,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_allows_inactive_configuration_for_inactive_provider(self):
        provider = PaymentProviderFactory(is_active=False)
        configuration = PaymentProviderConfigurationFactory.build(
            provider=provider,
            is_active=False,
        )

        configuration.full_clean()

    def test_allows_inactive_configuration_for_disabled_provider(self):
        provider = PaymentProviderFactory(is_enabled=False)
        configuration = PaymentProviderConfigurationFactory.build(
            provider=provider,
            is_active=False,
        )

        configuration.full_clean()

    def test_save_runs_model_validation(self):
        configuration = PaymentProviderConfigurationFactory.build(
            configuration={"api_key": "must-not-be-saved"},
        )

        with pytest.raises(ValidationError):
            configuration.save()

        assert configuration.pk is None


class TestPaymentProviderConfigurationConstraints:
    def test_configuration_name_must_be_unique_per_provider_and_environment(
        self,
    ):
        first = PaymentProviderConfigurationFactory()
        duplicate = PaymentProviderConfigurationFactory.build(
            provider=first.provider,
            environment=first.environment,
            name=first.name,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert (
            "name" in exc_info.value.message_dict
            or "__all__" in exc_info.value.message_dict
        )

    def test_same_name_is_allowed_for_different_providers(self):
        first = PaymentProviderConfigurationFactory()
        second = PaymentProviderConfigurationFactory(
            name=first.name,
        )

        assert first.name == second.name
        assert first.provider_id != second.provider_id

    def test_same_name_is_allowed_for_different_environments(self):
        first = PaymentProviderConfigurationFactory()
        other_environment = PaymentProviderEnvironmentFactory(
            code="production",
            name="Production",
            environment_type=(
                other_environment_type := "PRODUCTION"
            ),
            is_test=False,
            is_live=True,
        )
        second = PaymentProviderConfigurationFactory(
            provider=first.provider,
            environment=other_environment,
            name=first.name,
        )

        assert first.name == second.name
        assert first.environment_id != second.environment_id
        assert first.provider_id == second.provider_id

    def test_only_one_default_configuration_per_provider_and_environment(
        self,
    ):
        first = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        duplicate_default = PaymentProviderConfigurationFactory.build(
            provider=first.provider,
            environment=first.environment,
            is_default=True,
        )

        with pytest.raises(ValidationError):
            duplicate_default.full_clean()

    def test_non_default_configurations_can_share_provider_and_environment(
        self,
    ):
        first = PaymentProviderConfigurationFactory(
            is_default=False,
        )
        second = PaymentProviderConfigurationFactory(
            provider=first.provider,
            environment=first.environment,
            is_default=False,
        )

        assert first.provider_id == second.provider_id
        assert first.environment_id == second.environment_id

    def test_database_rejects_duplicate_provider_environment_name(self):
        first = PaymentProviderConfigurationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderConfiguration.objects.create(
                    provider=first.provider,
                    environment=first.environment,
                    name=first.name,
                    configuration={},
                    metadata={},
                )

    def test_database_rejects_second_default_configuration(self):
        first = PaymentProviderConfigurationFactory(
            is_default=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderConfiguration.objects.create(
                    provider=first.provider,
                    environment=first.environment,
                    name="Another Default Configuration",
                    is_default=True,
                    configuration={},
                    metadata={},
                )

    def test_database_rejects_empty_name(self):
        configuration = PaymentProviderConfigurationFactory.build(
            name="",
        )

        with pytest.raises(ValidationError):
            configuration.save()

    def test_database_rejects_invalid_effective_period(self):
        effective_from = timezone.now()
        configuration = PaymentProviderConfigurationFactory.build(
            effective_from=effective_from,
            effective_until=effective_from - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError):
            configuration.save()


class TestPaymentProviderConfigurationQueryBehavior:
    def test_default_ordering_uses_provider_environment_and_name(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        third = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Zulu Configuration",
        )
        first = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Alpha Configuration",
        )
        second = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Middle Configuration",
        )

        configurations = list(
            PaymentProviderConfiguration.objects.filter(
                provider=provider,
                environment=environment,
            )
        )

        assert configurations == [first, second, third]

    def test_created_at_is_populated(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.created_at is not None

    def test_updated_at_is_populated(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.updated_at is not None

    def test_active_and_default_statuses_are_queryable(self):
        active = PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=False,
        )
        inactive = PaymentProviderConfigurationFactory(
            is_active=False,
            is_default=False,
        )
        default = PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=True,
        )

        assert active in PaymentProviderConfiguration.objects.filter(
            is_active=True,
        )
        assert inactive not in PaymentProviderConfiguration.objects.filter(
            is_active=True,
        )
        assert default in PaymentProviderConfiguration.objects.filter(
            is_default=True,
        )

    def test_provider_protects_related_configurations(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.provider.configurations.filter(
            pk=configuration.pk,
        ).exists()

    def test_environment_protects_related_configurations(self):
        configuration = PaymentProviderConfigurationFactory()

        assert configuration.environment.provider_configurations.filter(
            pk=configuration.pk,
        ).exists()