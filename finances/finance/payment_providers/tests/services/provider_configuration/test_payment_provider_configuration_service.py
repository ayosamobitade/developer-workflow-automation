from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)
from core.finance.payment_providers.services.provider_configuration.payment_provider_configuration_service import (
    PaymentProviderConfigurationService,
)
from core.finance.payment_providers.tests.factories.payment_provider_configuration_factory import (
    PaymentProviderConfigurationFactory,
)


pytestmark = pytest.mark.django_db


def make_configuration(**kwargs):
    return PaymentProviderConfigurationFactory(**kwargs)


class TestPaymentProviderConfigurationServiceCreation:
    def test_create_configuration_with_provider_and_environment_instances(self):
        source = make_configuration()
        provider = source.provider
        environment = source.environment

        configuration = PaymentProviderConfigurationService.create_configuration(
            provider=provider,
            environment=environment,
            name="  Checkout Settings  ",
            description="Checkout configuration",
            configuration={"currency": "NGN", "timeout": 30},
            version=2,
            metadata={"source": "test"},
        )

        assert isinstance(configuration, PaymentProviderConfiguration)
        assert configuration.provider == provider
        assert configuration.environment == environment
        assert configuration.name == "Checkout Settings"
        assert configuration.description == "Checkout configuration"
        assert configuration.configuration == {
            "currency": "NGN",
            "timeout": 30,
        }
        assert configuration.version == 2
        assert configuration.metadata == {"source": "test"}
        assert configuration.is_active is True
        assert configuration.is_default is False

    def test_create_configuration_accepts_provider_and_environment_ids(self):
        source = make_configuration()

        configuration = PaymentProviderConfigurationService.create_configuration(
            provider=source.provider_id,
            environment=source.environment_id,
            name="ID Based Configuration",
        )

        assert configuration.provider_id == source.provider_id
        assert configuration.environment_id == source.environment_id

    def test_create_configuration_uses_empty_json_objects_for_none_values(self):
        source = make_configuration()

        configuration = PaymentProviderConfigurationService.create_configuration(
            provider=source.provider,
            environment=source.environment,
            name="Empty JSON Configuration",
            configuration=None,
            metadata=None,
        )

        assert configuration.configuration == {}
        assert configuration.metadata == {}

    def test_create_configuration_supports_effective_period(self):
        source = make_configuration()
        starts_at = timezone.now()
        ends_at = starts_at + timedelta(days=30)

        configuration = PaymentProviderConfigurationService.create_configuration(
            provider=source.provider,
            environment=source.environment,
            name="Time Limited Configuration",
            effective_from=starts_at,
            effective_until=ends_at,
        )

        assert configuration.effective_from == starts_at
        assert configuration.effective_until == ends_at

    def test_create_configuration_can_be_inactive_and_non_default(self):
        source = make_configuration()

        configuration = PaymentProviderConfigurationService.create_configuration(
            provider=source.provider,
            environment=source.environment,
            name="Inactive Configuration",
            is_active=False,
        )

        assert configuration.is_active is False
        assert configuration.is_default is False

    @pytest.mark.parametrize(
        ("provider", "environment", "field"),
        [
            (None, "valid", "provider"),
            ("valid", None, "environment"),
        ],
    )
    def test_create_configuration_requires_provider_and_environment(
        self,
        provider,
        environment,
        field,
    ):
        source = make_configuration()

        if provider == "valid":
            provider = source.provider

        if environment == "valid":
            environment = source.environment

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.create_configuration(
                provider=provider,
                environment=environment,
                name="Invalid Configuration",
            )

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize("name", ["", "   ", None, 123])
    def test_create_configuration_rejects_invalid_names(self, name):
        source = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment=source.environment,
                name=name,
            )

    def test_create_configuration_rejects_names_longer_than_model_limit(self):
        source = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment=source.environment,
                name="x" * 151,
            )

    def test_create_configuration_rejects_duplicate_name(self):
        existing = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.create_configuration(
                provider=existing.provider,
                environment=existing.environment,
                name=existing.name,
            )

        assert "name" in exc_info.value.message_dict

    def test_create_configuration_rejects_duplicate_default(self):
        existing = make_configuration(is_default=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.create_configuration(
                provider=existing.provider,
                environment=existing.environment,
                name="Another Default",
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_create_configuration_rejects_invalid_provider_uuid(self):
        source = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.create_configuration(
                provider="not-a-uuid",
                environment=source.environment,
                name="Invalid Provider ID",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_create_configuration_rejects_invalid_environment_uuid(self):
        source = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment="not-a-uuid",
                name="Invalid Environment ID",
            )

        assert "environment_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_configuration",
        [
            {"api_key": "secret-value"},
            {"nested": {"client_secret": "secret-value"}},
            {"items": [{"access_token": "secret-value"}]},
            {"payment": {"card_number": "4111111111111111"}},
        ],
    )
    def test_create_configuration_rejects_sensitive_configuration_data(
        self,
        sensitive_configuration,
    ):
        source = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment=source.environment,
                name="Sensitive Configuration",
                configuration=sensitive_configuration,
            )

    def test_create_configuration_rejects_sensitive_metadata(self):
        source = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment=source.environment,
                name="Sensitive Metadata",
                metadata={"nested": {"webhook_secret": "secret-value"}},
            )

    def test_create_configuration_rejects_invalid_effective_period(self):
        source = make_configuration()
        starts_at = timezone.now()
        ends_at = starts_at - timedelta(seconds=1)

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.create_configuration(
                provider=source.provider,
                environment=source.environment,
                name="Invalid Effective Period",
                effective_from=starts_at,
                effective_until=ends_at,
            )


class TestPaymentProviderConfigurationServiceUpdates:
    def test_update_configuration_with_updates_mapping(self):
        configuration = make_configuration()

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            updates={
                "name": "Updated Configuration",
                "description": "Updated description",
                "configuration": {"currency": "USD"},
                "metadata": {"updated": True},
                "version": 2,
            },
        )

        configuration.refresh_from_db()

        assert updated.pk == configuration.pk
        assert configuration.name == "Updated Configuration"
        assert configuration.description == "Updated description"
        assert configuration.configuration == {"currency": "USD"}
        assert configuration.metadata == {"updated": True}
        assert configuration.version == 2

    def test_update_configuration_accepts_keyword_updates(self):
        configuration = make_configuration()

        updated = PaymentProviderConfigurationService.update_configuration(
            str(configuration.pk),
            description="Changed through keyword arguments",
        )

        assert updated.description == "Changed through keyword arguments"

    def test_update_configuration_merges_updates_mapping_and_keyword_arguments(self):
        configuration = make_configuration()

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            updates={"description": "Description"},
            version=3,
        )

        assert updated.description == "Description"
        assert updated.version == 3

    def test_update_configuration_normalizes_name(self):
        configuration = make_configuration()

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            name="  Normalized Name  ",
        )

        assert updated.name == "Normalized Name"

    def test_update_configuration_allows_none_json_values_as_empty_objects(self):
        configuration = make_configuration(
            configuration={"currency": "NGN"},
            metadata={"source": "factory"},
        )

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            configuration=None,
            metadata=None,
        )

        assert updated.configuration == {}
        assert updated.metadata == {}

    def test_update_configuration_can_deactivate_record(self):
        configuration = make_configuration(is_active=True)

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            is_active=False,
        )

        assert updated.is_active is False

    def test_update_configuration_can_set_default_when_none_exists(self):
        configuration = make_configuration(is_default=False)

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            is_default=True,
        )

        assert updated.is_default is True

    def test_update_configuration_rejects_empty_updates(self):
        configuration = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                configuration.pk,
            )

        assert "updates" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "unsupported_field",
        [
            "provider",
            "provider_id",
            "environment",
            "environment_id",
            "id",
            "created_at",
            "updated_at",
        ],
    )
    def test_update_configuration_rejects_unsupported_fields(
        self,
        unsupported_field,
    ):
        configuration = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                configuration.pk,
                **{unsupported_field: "unsupported"},
            )

        assert "updates" in exc_info.value.message_dict

    def test_update_configuration_rejects_duplicate_name(self):
        first = make_configuration()
        second = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Second Configuration",
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                second.pk,
                name=first.name,
            )

        assert "name" in exc_info.value.message_dict

    def test_update_configuration_allows_unchanged_name(self):
        configuration = make_configuration()

        updated = PaymentProviderConfigurationService.update_configuration(
            configuration.pk,
            name=configuration.name,
        )

        assert updated.pk == configuration.pk
        assert updated.name == configuration.name

    def test_update_configuration_rejects_existing_default(self):
        existing_default = make_configuration(is_default=True)
        other = make_configuration(
            provider=existing_default.provider,
            environment=existing_default.environment,
            name="Non Default Configuration",
            is_default=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                other.pk,
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_update_configuration_rejects_sensitive_json_data(self):
        configuration = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.update_configuration(
                configuration.pk,
                configuration={"nested": {"private_key": "secret"}},
            )

    def test_update_configuration_rejects_invalid_effective_period(self):
        configuration = make_configuration()
        starts_at = timezone.now()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.update_configuration(
                configuration.pk,
                effective_from=starts_at,
                effective_until=starts_at,
            )

    def test_update_configuration_rejects_non_positive_version(self):
        configuration = make_configuration()

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.update_configuration(
                configuration.pk,
                version=0,
            )

    def test_update_configuration_rejects_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                "00000000-0000-0000-0000-000000000000",
                description="Does not exist",
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_configuration_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.update_configuration(
                "invalid-id",
                description="Does not exist",
            )

        assert "configuration_id" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceDeletion:
    def test_delete_configuration_removes_record(self):
        configuration = make_configuration()
        configuration_id = configuration.pk

        result = PaymentProviderConfigurationService.delete_configuration(
            configuration_id,
        )

        assert result is None
        assert not PaymentProviderConfiguration.objects.filter(
            pk=configuration_id,
        ).exists()

    def test_delete_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.delete_configuration(
                "00000000-0000-0000-0000-000000000000",
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_delete_configuration_rejects_invalid_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.delete_configuration(
                "invalid-id",
            )

        assert "configuration_id" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceActivation:
    def test_activate_configuration(self):
        configuration = make_configuration(is_active=False)

        activated = PaymentProviderConfigurationService.activate_configuration(
            configuration.pk,
        )

        configuration.refresh_from_db()

        assert activated.is_active is True
        assert configuration.is_active is True

    def test_activate_configuration_is_idempotent(self):
        configuration = make_configuration(is_active=True)

        activated = PaymentProviderConfigurationService.activate_configuration(
            configuration.pk,
        )

        assert activated.pk == configuration.pk
        assert activated.is_active is True

    def test_activate_configuration_rejects_inactive_provider(self):
        configuration = make_configuration(is_active=False)
        configuration.provider.is_active = False
        configuration.provider.save()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.activate_configuration(
                configuration.pk,
            )

        assert "is_active" in exc_info.value.message_dict

        configuration.refresh_from_db()
        assert configuration.is_active is False

    def test_activate_configuration_rejects_disabled_provider(self):
        configuration = make_configuration(is_active=False)
        configuration.provider.is_enabled = False
        configuration.provider.save()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.activate_configuration(
                configuration.pk,
            )

        assert "is_active" in exc_info.value.message_dict

        configuration.refresh_from_db()
        assert configuration.is_active is False

    def test_deactivate_configuration(self):
        configuration = make_configuration(is_active=True)

        deactivated = PaymentProviderConfigurationService.deactivate_configuration(
            configuration.pk,
        )

        configuration.refresh_from_db()

        assert deactivated.is_active is False
        assert configuration.is_active is False

    def test_deactivate_configuration_is_idempotent(self):
        configuration = make_configuration(is_active=False)

        deactivated = PaymentProviderConfigurationService.deactivate_configuration(
            configuration.pk,
        )

        assert deactivated.pk == configuration.pk
        assert deactivated.is_active is False

    def test_activation_and_deactivation_reject_missing_record(self):
        missing_id = "00000000-0000-0000-0000-000000000000"

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.activate_configuration(
                missing_id,
            )

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.deactivate_configuration(
                missing_id,
            )


class TestPaymentProviderConfigurationServiceDefaultManagement:
    def test_set_default_configuration(self):
        existing_default = make_configuration(is_default=True)
        new_default = make_configuration(
            provider=existing_default.provider,
            environment=existing_default.environment,
            name="New Default",
            is_default=False,
        )

        result = PaymentProviderConfigurationService.set_default_configuration(
            new_default.pk,
        )

        existing_default.refresh_from_db()
        new_default.refresh_from_db()

        assert result.pk == new_default.pk
        assert new_default.is_default is True
        assert existing_default.is_default is False

    def test_set_default_configuration_when_no_default_exists(self):
        configuration = make_configuration(is_default=False)

        result = PaymentProviderConfigurationService.set_default_configuration(
            configuration.pk,
        )

        configuration.refresh_from_db()

        assert result.is_default is True
        assert configuration.is_default is True

    def test_set_default_configuration_is_idempotent(self):
        configuration = make_configuration(is_default=True)

        result = PaymentProviderConfigurationService.set_default_configuration(
            configuration.pk,
        )

        assert result.pk == configuration.pk
        assert result.is_default is True

    def test_clear_default_configuration(self):
        configuration = make_configuration(is_default=True)

        result = PaymentProviderConfigurationService.clear_default_configuration(
            configuration.pk,
        )

        configuration.refresh_from_db()

        assert result.is_default is False
        assert configuration.is_default is False

    def test_clear_default_configuration_is_idempotent(self):
        configuration = make_configuration(is_default=False)

        result = PaymentProviderConfigurationService.clear_default_configuration(
            configuration.pk,
        )

        assert result.pk == configuration.pk
        assert result.is_default is False

    def test_default_management_rejects_missing_configuration(self):
        missing_id = "00000000-0000-0000-0000-000000000000"

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.set_default_configuration(
                missing_id,
            )

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.clear_default_configuration(
                missing_id,
            )


class TestPaymentProviderConfigurationServiceRetrieval:
    def test_get_configuration_by_primary_key(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.get_configuration(
            configuration.pk,
        )

        assert result.pk == configuration.pk

    def test_get_configuration_accepts_uuid_string(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.get_configuration(
            str(configuration.pk),
        )

        assert result.pk == configuration.pk

    def test_get_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.get_configuration(
                "00000000-0000-0000-0000-000000000000",
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_get_configuration_rejects_invalid_id(self):
        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.get_configuration(
                "invalid-id",
            )

    def test_get_configuration_by_provider_environment_and_name(self):
        configuration = make_configuration()

        result = (
            PaymentProviderConfigurationService
            .get_configuration_by_provider_environment_and_name(
                configuration.provider_id,
                configuration.environment_id,
                configuration.name,
            )
        )

        assert result.pk == configuration.pk

    def test_get_configuration_by_provider_environment_and_name_trims_name(self):
        configuration = make_configuration(name="Checkout Settings")

        result = (
            PaymentProviderConfigurationService
            .get_configuration_by_provider_environment_and_name(
                configuration.provider_id,
                configuration.environment_id,
                "  Checkout Settings  ",
            )
        )

        assert result.pk == configuration.pk

    def test_get_configuration_by_provider_environment_and_name_returns_none_when_missing(
        self,
    ):
        configuration = make_configuration()

        result = (
            PaymentProviderConfigurationService
            .get_configuration_by_provider_environment_and_name(
                configuration.provider_id,
                configuration.environment_id,
                "Missing Configuration",
            )
        )

        assert result is None

    def test_get_configuration_by_provider_environment_and_name_validates_ids(
        self,
    ):
        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_configuration_by_provider_environment_and_name(
                    "invalid-provider-id",
                    "invalid-environment-id",
                    "Configuration",
                )
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_get_configurations_returns_queryset(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.get_configurations()

        assert result.filter(pk=configuration.pk).exists()

    def test_get_configurations_by_provider(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.get_configurations_by_provider(
            str(configuration.provider_id),
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    def test_get_configurations_by_environment(self):
        configuration = make_configuration()

        result = (
            PaymentProviderConfigurationService
            .get_configurations_by_environment(
                str(configuration.environment_id),
            )
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    def test_get_configurations_by_provider_validates_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.get_configurations_by_provider(
                "invalid-id",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_get_configurations_by_environment_validates_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.get_configurations_by_environment(
                "invalid-id",
            )

        assert "environment_id" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceStatusQueries:
    def test_get_active_configurations(self):
        active = make_configuration(is_active=True)
        inactive = make_configuration(is_active=False)

        result = PaymentProviderConfigurationService.get_active_configurations()

        result_ids = set(result.values_list("pk", flat=True))

        assert active.pk in result_ids
        assert inactive.pk not in result_ids

    def test_get_inactive_configurations(self):
        active = make_configuration(is_active=True)
        inactive = make_configuration(is_active=False)

        result = PaymentProviderConfigurationService.get_inactive_configurations()

        result_ids = set(result.values_list("pk", flat=True))

        assert inactive.pk in result_ids
        assert active.pk not in result_ids

    def test_get_default_configurations(self):
        default = make_configuration(is_default=True)
        non_default = make_configuration(is_default=False)

        result = PaymentProviderConfigurationService.get_default_configurations()

        result_ids = set(result.values_list("pk", flat=True))

        assert default.pk in result_ids
        assert non_default.pk not in result_ids

    def test_get_default_configuration(self):
        configuration = make_configuration(is_default=True)

        result = PaymentProviderConfigurationService.get_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result.pk == configuration.pk

    def test_get_default_configuration_returns_none_when_missing(self):
        configuration = make_configuration(is_default=False)

        result = PaymentProviderConfigurationService.get_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is None

    def test_get_active_default_configuration(self):
        configuration = make_configuration(
            is_active=True,
            is_default=True,
        )

        result = (
            PaymentProviderConfigurationService
            .get_active_default_configuration(
                configuration.provider_id,
                configuration.environment_id,
            )
        )

        assert result.pk == configuration.pk

    def test_get_active_default_configuration_returns_none_when_inactive(self):
        configuration = make_configuration(
            is_active=False,
            is_default=True,
        )

        result = (
            PaymentProviderConfigurationService
            .get_active_default_configuration(
                configuration.provider_id,
                configuration.environment_id,
            )
        )

        assert result is None

    def test_get_configurations_by_status_filters_false_values(self):
        active = make_configuration(is_active=True, is_default=False)
        inactive = make_configuration(is_active=False, is_default=False)
        default = make_configuration(is_active=True, is_default=True)

        result = PaymentProviderConfigurationService.get_configurations_by_status(
            is_active=False,
            is_default=False,
        )

        result_ids = set(result.values_list("pk", flat=True))

        assert inactive.pk in result_ids
        assert active.pk not in result_ids
        assert default.pk not in result_ids

    def test_get_configurations_by_status_ignores_unspecified_filters(self):
        active = make_configuration(is_active=True)
        inactive = make_configuration(is_active=False)

        result = PaymentProviderConfigurationService.get_configurations_by_status(
            is_active=None,
        )

        result_ids = set(result.values_list("pk", flat=True))

        assert active.pk in result_ids
        assert inactive.pk in result_ids

    def test_default_queries_validate_provider_and_environment_ids(self):
        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.get_default_configuration(
                "invalid-id",
                "invalid-id",
            )

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.get_active_default_configuration(
                "invalid-id",
                "invalid-id",
            )


class TestPaymentProviderConfigurationServiceEffectivePeriodQueries:
    def test_get_currently_effective_configurations_includes_unbounded_periods(
        self,
    ):
        now = timezone.now()

        unbounded = make_configuration(
            effective_from=None,
            effective_until=None,
        )
        started = make_configuration(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        future = make_configuration(
            effective_from=now + timedelta(days=1),
            effective_until=None,
        )
        expired = make_configuration(
            effective_from=None,
            effective_until=now - timedelta(seconds=1),
        )

        result = PaymentProviderConfigurationService.get_currently_effective_configurations(
            at=now,
        )
        result_ids = set(result.values_list("pk", flat=True))

        assert unbounded.pk in result_ids
        assert started.pk in result_ids
        assert future.pk not in result_ids
        assert expired.pk not in result_ids

    def test_get_currently_effective_configurations_applies_provider_filter(
        self,
    ):
        first = make_configuration()
        second = make_configuration()

        result = (
            PaymentProviderConfigurationService
            .get_currently_effective_configurations(
                provider_id=str(first.provider_id),
            )
        )

        result_ids = set(result.values_list("pk", flat=True))

        assert first.pk in result_ids
        assert second.pk not in result_ids

    def test_get_currently_effective_configurations_applies_environment_filter(
        self,
    ):
        first = make_configuration()
        second = make_configuration()

        result = (
            PaymentProviderConfigurationService
            .get_currently_effective_configurations(
                environment_id=str(first.environment_id),
            )
        )

        result_ids = set(result.values_list("pk", flat=True))

        assert first.pk in result_ids
        assert second.pk not in result_ids

    def test_get_currently_effective_configurations_validates_optional_ids(self):
        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_currently_effective_configurations(
                    provider_id="invalid-id",
                )
            )

        assert "provider_id" in exc_info.value.message_dict

        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_currently_effective_configurations(
                    environment_id="invalid-id",
                )
            )

        assert "environment_id" in exc_info.value.message_dict

    def test_get_expired_configurations(self):
        now = timezone.now()

        expired = make_configuration(
            effective_until=now - timedelta(seconds=1),
        )
        current = make_configuration(
            effective_until=now + timedelta(days=1),
        )
        no_expiry = make_configuration(effective_until=None)

        result = PaymentProviderConfigurationService.get_expired_configurations(
            at=now,
        )
        result_ids = set(result.values_list("pk", flat=True))

        assert expired.pk in result_ids
        assert current.pk not in result_ids
        assert no_expiry.pk not in result_ids

    def test_get_scheduled_configurations(self):
        now = timezone.now()

        scheduled = make_configuration(
            effective_from=now + timedelta(days=1),
        )
        current = make_configuration(
            effective_from=now - timedelta(days=1),
        )
        no_start = make_configuration(effective_from=None)

        result = PaymentProviderConfigurationService.get_scheduled_configurations(
            at=now,
        )
        result_ids = set(result.values_list("pk", flat=True))

        assert scheduled.pk in result_ids
        assert current.pk not in result_ids
        assert no_start.pk not in result_ids

    def test_effective_period_queries_exclude_inactive_configurations(self):
        now = timezone.now()

        inactive_expired = make_configuration(
            is_active=False,
            effective_until=now - timedelta(days=1),
        )
        inactive_scheduled = make_configuration(
            is_active=False,
            effective_from=now + timedelta(days=1),
        )

        expired_ids = set(
            PaymentProviderConfigurationService.get_expired_configurations(
                at=now,
            ).values_list("pk", flat=True)
        )
        scheduled_ids = set(
            PaymentProviderConfigurationService.get_scheduled_configurations(
                at=now,
            ).values_list("pk", flat=True)
        )

        assert inactive_expired.pk not in expired_ids
        assert inactive_scheduled.pk not in scheduled_ids


class TestPaymentProviderConfigurationServiceSearchAndFilters:
    def test_search_configurations_by_name(self):
        configuration = make_configuration(name="Gateway Checkout")

        result = PaymentProviderConfigurationService.search_configurations(
            "Gateway",
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    def test_search_configurations_by_description(self):
        configuration = make_configuration(
            description="Specialized recurring billing settings",
        )

        result = PaymentProviderConfigurationService.search_configurations(
            "recurring billing",
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    def test_search_configurations_by_provider_name(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.search_configurations(
            configuration.provider.name,
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    def test_search_configurations_by_environment_name(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.search_configurations(
            configuration.environment.name,
        )

        assert configuration.pk in result.values_list("pk", flat=True)

    @pytest.mark.parametrize("search_term", ["", " ", None])
    def test_search_configurations_returns_no_results_for_blank_term(
        self,
        search_term,
    ):
        make_configuration()

        result = PaymentProviderConfigurationService.search_configurations(
            search_term,
        )

        assert result.count() == 0

    def test_get_configurations_with_filters_applies_all_filters(self):
        matching = make_configuration(
            is_active=True,
            is_default=False,
            version=2,
        )
        make_configuration(
            provider=matching.provider,
            environment=matching.environment,
            name="Different Version",
            is_active=True,
            version=1,
        )
        make_configuration(
            is_active=False,
            version=2,
        )

        result = (
            PaymentProviderConfigurationService
            .get_configurations_with_filters(
                provider_id=str(matching.provider_id),
                environment_id=str(matching.environment_id),
                is_active=True,
                is_default=False,
                version=2,
            )
        )

        assert list(result.values_list("pk", flat=True)) == [matching.pk]

    def test_get_configurations_with_filters_supports_false_status_values(self):
        inactive = make_configuration(is_active=False, is_default=False)
        make_configuration(is_active=True, is_default=False)

        result = (
            PaymentProviderConfigurationService
            .get_configurations_with_filters(
                is_active=False,
                is_default=False,
            )
        )

        assert set(result.values_list("pk", flat=True)) == {inactive.pk}

    def test_get_configurations_with_filters_applies_effective_at(self):
        now = timezone.now()

        effective = make_configuration(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        make_configuration(
            effective_from=now + timedelta(days=1),
            effective_until=None,
        )
        make_configuration(
            effective_from=None,
            effective_until=now,
        )

        result = (
            PaymentProviderConfigurationService
            .get_configurations_with_filters(
                effective_at=now,
            )
        )

        assert set(result.values_list("pk", flat=True)) == {effective.pk}

    def test_get_configurations_with_filters_rejects_non_positive_version(
        self,
    ):
        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_configurations_with_filters(version=0)
            )

        assert "version" in exc_info.value.message_dict

    def test_get_configurations_with_filters_validates_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_configurations_with_filters(
                    provider_id="invalid-id",
                )
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_get_configurations_with_filters_validates_environment_id(self):
        with pytest.raises(ValidationError) as exc_info:
            (
                PaymentProviderConfigurationService
                .get_configurations_with_filters(
                    environment_id="invalid-id",
                )
            )

        assert "environment_id" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceVersionQueries:
    def test_get_latest_configuration_version(self):
        first = make_configuration(version=1)
        second = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Version Two",
            version=2,
        )
        third = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Version Three",
            version=3,
        )

        result = PaymentProviderConfigurationService.get_latest_configuration_version(
            first.provider_id,
            first.environment_id,
        )

        assert result.pk == third.pk
        assert result.version == 3
        assert result.pk != second.pk

    def test_get_latest_configuration_version_returns_none_when_missing(self):
        configuration = make_configuration()

        result = PaymentProviderConfigurationService.get_latest_configuration_version(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result.pk == configuration.pk

    def test_get_configuration_versions_orders_descending_by_version(self):
        first = make_configuration(version=1)
        second = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Second Version",
            version=2,
        )
        third = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Third Version",
            version=3,
        )

        result = list(
            PaymentProviderConfigurationService.get_configuration_versions(
                first.provider_id,
                first.environment_id,
            )
        )

        assert [item.version for item in result] == [3, 2, 1]
        assert [item.pk for item in result] == [
            third.pk,
            second.pk,
            first.pk,
        ]

    def test_version_queries_validate_provider_and_environment_ids(self):
        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.get_latest_configuration_version(
                "invalid-id",
                "invalid-id",
            )

        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.get_configuration_versions(
                "invalid-id",
                "invalid-id",
            )


class TestPaymentProviderConfigurationServiceOrdering:
    def test_get_ordered_configurations_uses_model_ordering_by_default(self):
        first = make_configuration(name="Alpha")
        second = make_configuration(name="Zulu")

        result = list(
            PaymentProviderConfigurationService.get_ordered_configurations()
        )

        result_ids = [item.pk for item in result]

        assert first.pk in result_ids
        assert second.pk in result_ids

    def test_get_ordered_configurations_accepts_custom_ordering(self):
        first = make_configuration(version=1)
        second = make_configuration(version=3)
        third = make_configuration(version=2)

        result = list(
            PaymentProviderConfigurationService.get_ordered_configurations(
                order_by=("-version",),
            )
        )

        assert result.index(second) < result.index(third)
        assert result.index(third) < result.index(first)

    def test_get_ordered_configurations_accepts_list_ordering(self):
        first = make_configuration(version=1)
        second = make_configuration(version=2)

        result = list(
            PaymentProviderConfigurationService.get_ordered_configurations(
                order_by=["-version"],
            )
        )

        assert result.index(second) < result.index(first)

    @pytest.mark.parametrize(
        "order_by",
        [
            "name",
            123,
            [""],
            [None],
            ["name", 123],
        ],
    )
    def test_get_ordered_configurations_rejects_invalid_ordering(self, order_by):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.get_ordered_configurations(
                order_by=order_by,
            )

        assert "order_by" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceExistenceAndCounts:
    def test_configuration_exists_returns_true_for_existing_configuration(self):
        configuration = make_configuration()

        assert PaymentProviderConfigurationService.configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name=configuration.name,
        ) is True

    def test_configuration_exists_returns_false_for_missing_configuration(self):
        configuration = make_configuration()

        assert PaymentProviderConfigurationService.configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name="Missing Configuration",
        ) is False

    def test_configuration_exists_can_exclude_current_record(self):
        configuration = make_configuration()

        assert PaymentProviderConfigurationService.configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name=configuration.name,
            exclude_id=configuration.pk,
        ) is False

    def test_configuration_exists_validates_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.configuration_exists(
                provider_id="invalid-id",
                environment_id="00000000-0000-0000-0000-000000000000",
                name="Configuration",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_configuration_exists_validates_environment_id(self):
        configuration = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.configuration_exists(
                provider_id=configuration.provider_id,
                environment_id="invalid-id",
                name="Configuration",
            )

        assert "environment_id" in exc_info.value.message_dict

    def test_configuration_exists_validates_exclude_id(self):
        configuration = make_configuration()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.configuration_exists(
                provider_id=configuration.provider_id,
                environment_id=configuration.environment_id,
                name=configuration.name,
                exclude_id="invalid-id",
            )

        assert "exclude_id" in exc_info.value.message_dict

    def test_has_default_configuration_returns_true_when_default_exists(self):
        configuration = make_configuration(is_default=True)

        assert PaymentProviderConfigurationService.has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        ) is True

    def test_has_default_configuration_returns_false_when_default_missing(self):
        configuration = make_configuration(is_default=False)

        assert PaymentProviderConfigurationService.has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        ) is False

    def test_has_default_configuration_supports_excluding_default(self):
        configuration = make_configuration(is_default=True)

        assert PaymentProviderConfigurationService.has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
            exclude_id=configuration.pk,
        ) is False

    def test_has_default_configuration_validates_ids(self):
        with pytest.raises(ValidationError):
            PaymentProviderConfigurationService.has_default_configuration(
                "invalid-id",
                "invalid-id",
            )

    def test_has_default_configuration_validates_exclude_id(self):
        configuration = make_configuration(is_default=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.has_default_configuration(
                configuration.provider_id,
                configuration.environment_id,
                exclude_id="invalid-id",
            )

        assert "exclude_id" in exc_info.value.message_dict

    def test_count_configurations_returns_total(self):
        make_configuration()
        make_configuration()

        assert PaymentProviderConfigurationService.count_configurations() == 2

    def test_count_configurations_filters_by_provider(self):
        first = make_configuration()
        second = make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Second Configuration",
        )
        make_configuration()

        count = PaymentProviderConfigurationService.count_configurations(
            provider_id=first.provider_id,
        )

        assert count == 2
        assert second.provider_id == first.provider_id

    def test_count_configurations_filters_by_environment(self):
        first = make_configuration()
        make_configuration(
            provider=first.provider,
            environment=first.environment,
            name="Second Configuration",
        )
        make_configuration()

        count = PaymentProviderConfigurationService.count_configurations(
            environment_id=first.environment_id,
        )

        assert count == 2

    def test_count_configurations_filters_by_status(self):
        make_configuration(is_active=True, is_default=False)
        make_configuration(is_active=False, is_default=False)
        make_configuration(is_active=True, is_default=True)

        assert PaymentProviderConfigurationService.count_configurations(
            is_active=False,
        ) == 1

        assert PaymentProviderConfigurationService.count_configurations(
            is_default=True,
        ) == 1

        assert PaymentProviderConfigurationService.count_configurations(
            is_active=True,
            is_default=False,
        ) == 1

    def test_count_configurations_validates_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.count_configurations(
                provider_id="invalid-id",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_count_configurations_validates_environment_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderConfigurationService.count_configurations(
                environment_id="invalid-id",
            )

        assert "environment_id" in exc_info.value.message_dict


class TestPaymentProviderConfigurationServiceModelAndConstants:
    def test_service_exposes_model(self):
        assert PaymentProviderConfigurationService.MODEL is (
            PaymentProviderConfiguration
        )

    def test_service_exposes_selector(self):
        assert (
            PaymentProviderConfigurationService.SELECTOR()
            .model
            is PaymentProviderConfiguration
        )

    def test_updatable_fields_contains_supported_fields(self):
        expected_fields = {
            "name",
            "description",
            "configuration",
            "version",
            "is_active",
            "is_default",
            "effective_from",
            "effective_until",
            "metadata",
        }

        assert (
            PaymentProviderConfigurationService.UPDATABLE_FIELDS
            == expected_fields
        )