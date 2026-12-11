import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def routing_configuration(provider):
    return PaymentProviderRoutingConfigurationFactory(provider=provider)


class TestPaymentProviderRoutingConfigurationFactory:
    def test_factory_creates_valid_instance(self):
        configuration = PaymentProviderRoutingConfigurationFactory()

        assert isinstance(
            configuration,
            PaymentProviderRoutingConfiguration,
        )
        assert configuration.pk is not None
        assert configuration.provider_id is not None

    def test_factory_uses_expected_defaults(self):
        configuration = PaymentProviderRoutingConfigurationFactory()

        assert configuration.environment == (
            PaymentProviderRoutingConfiguration.Environment.LIVE
        )
        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.PRIORITY
        )
        assert configuration.is_enabled is True
        assert configuration.priority == 100
        assert configuration.weight == 1
        assert configuration.request_timeout_seconds == 30
        assert configuration.max_retry_attempts == 2
        assert configuration.retry_delay_seconds == 1
        assert configuration.is_failover_enabled is True
        assert configuration.min_health_score == 0
        assert configuration.metadata == {}

    def test_factory_test_environment_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            test_environment=True,
        )

        assert configuration.environment == (
            PaymentProviderRoutingConfiguration.Environment.TEST
        )

    def test_factory_live_environment_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            test_environment=True,
        )
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=configuration.provider,
            live_environment=True,
        )

        assert configuration.environment == (
            PaymentProviderRoutingConfiguration.Environment.LIVE
        )

    def test_factory_weighted_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            weighted=True,
        )

        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED
        )
        assert configuration.weight == 10

    def test_factory_round_robin_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            round_robin=True,
        )

        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.ROUND_ROBIN
        )

    def test_factory_least_cost_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            least_cost=True,
        )

        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.LEAST_COST
        )

    def test_factory_health_based_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            health_based=True,
        )

        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.HEALTH_BASED
        )
        assert configuration.min_health_score == 80

    def test_factory_disabled_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            disabled=True,
        )

        assert configuration.is_enabled is False

    def test_factory_failover_disabled_trait(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            failover_disabled=True,
        )

        assert configuration.is_failover_enabled is False


class TestPaymentProviderRoutingConfigurationFields:
    def test_primary_key_is_uuid(self, routing_configuration):
        assert isinstance(routing_configuration.pk, uuid.UUID)

    def test_provider_relationship(self, routing_configuration, provider):
        assert routing_configuration.provider == provider
        assert routing_configuration in provider.routing_configurations.all()

    def test_environment_choices(self):
        assert PaymentProviderRoutingConfiguration.Environment.values == [
            "TEST",
            "LIVE",
        ]

    def test_routing_strategy_choices(self):
        assert PaymentProviderRoutingConfiguration.RoutingStrategy.values == [
            "PRIORITY",
            "WEIGHTED",
            "ROUND_ROBIN",
            "LEAST_COST",
            "HEALTH_BASED",
        ]

    @pytest.mark.parametrize(
        "environment",
        [
            PaymentProviderRoutingConfiguration.Environment.TEST,
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        ],
    )
    def test_accepts_each_environment(self, provider, environment):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment=environment,
        )

        configuration.full_clean()
        configuration.save()

        assert configuration.environment == environment

    @pytest.mark.parametrize(
        "strategy",
        [
            PaymentProviderRoutingConfiguration.RoutingStrategy.PRIORITY,
            PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            PaymentProviderRoutingConfiguration.RoutingStrategy.ROUND_ROBIN,
            PaymentProviderRoutingConfiguration.RoutingStrategy.LEAST_COST,
            PaymentProviderRoutingConfiguration.RoutingStrategy.HEALTH_BASED,
        ],
    )
    def test_accepts_each_routing_strategy(self, provider, strategy):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            routing_strategy=strategy,
        )

        configuration.full_clean()
        configuration.save()

        assert configuration.routing_strategy == strategy

    def test_boolean_fields_accept_false_values(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            is_enabled=False,
            is_failover_enabled=False,
        )

        configuration.save()

        assert configuration.is_enabled is False
        assert configuration.is_failover_enabled is False

    def test_numeric_configuration_fields_are_persisted(self, provider):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            priority=5,
            weight=25,
            request_timeout_seconds=60,
            max_retry_attempts=4,
            retry_delay_seconds=3,
            min_health_score=95,
        )

        configuration.refresh_from_db()

        assert configuration.priority == 5
        assert configuration.weight == 25
        assert configuration.request_timeout_seconds == 60
        assert configuration.max_retry_attempts == 4
        assert configuration.retry_delay_seconds == 3
        assert configuration.min_health_score == 95

    def test_metadata_accepts_nested_json_values(self, provider):
        metadata = {
            "currency": "NGN",
            "payment_methods": ["card", "bank_transfer"],
            "options": {
                "capture": True,
                "timeout": 45,
            },
        }

        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            metadata=metadata,
        )

        configuration.refresh_from_db()

        assert configuration.metadata == metadata

    def test_metadata_defaults_to_independent_dictionary(self):
        first = PaymentProviderRoutingConfigurationFactory()
        second = PaymentProviderRoutingConfigurationFactory()

        first.metadata["custom"] = True
        first.save()

        assert second.metadata == {}


class TestPaymentProviderRoutingConfigurationDefaults:
    def test_model_defaults_are_applied(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
        )

        assert configuration.environment == (
            PaymentProviderRoutingConfiguration.Environment.LIVE
        )
        assert configuration.routing_strategy == (
            PaymentProviderRoutingConfiguration.RoutingStrategy.PRIORITY
        )
        assert configuration.is_enabled is True
        assert configuration.priority == 100
        assert configuration.weight == 1
        assert configuration.request_timeout_seconds == 30
        assert configuration.max_retry_attempts == 2
        assert configuration.retry_delay_seconds == 1
        assert configuration.is_failover_enabled is True
        assert configuration.min_health_score == 0
        assert configuration.metadata == {}

    def test_defaults_are_persisted(self, provider):
        configuration = PaymentProviderRoutingConfiguration.objects.create(
            provider=provider,
        )
        configuration.refresh_from_db()

        assert configuration.environment == "LIVE"
        assert configuration.routing_strategy == "PRIORITY"
        assert configuration.is_enabled is True
        assert configuration.priority == 100
        assert configuration.weight == 1
        assert configuration.request_timeout_seconds == 30
        assert configuration.max_retry_attempts == 2
        assert configuration.retry_delay_seconds == 1
        assert configuration.is_failover_enabled is True
        assert configuration.min_health_score == 0
        assert configuration.metadata == {}


class TestPaymentProviderRoutingConfigurationValidation:
    def test_clean_accepts_valid_configuration(self, routing_configuration):
        assert routing_configuration.clean() is None

    def test_rejects_invalid_environment(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment="SANDBOX",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_invalid_routing_strategy(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            routing_strategy="RANDOM",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "routing_strategy" in exc_info.value.message_dict

    @pytest.mark.parametrize("weight", [0, -1])
    def test_rejects_non_positive_weight(self, provider, weight):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            weight=weight,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "weight" in exc_info.value.message_dict

    @pytest.mark.parametrize("timeout", [0, -1])
    def test_rejects_non_positive_request_timeout(self, provider, timeout):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            request_timeout_seconds=timeout,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "request_timeout_seconds" in exc_info.value.message_dict

    @pytest.mark.parametrize("score", [101, 150, 255])
    def test_rejects_health_score_above_100(self, provider, score):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            min_health_score=score,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "min_health_score" in exc_info.value.message_dict

    @pytest.mark.parametrize("score", [0, 1, 50, 99, 100])
    def test_accepts_health_score_within_range(self, provider, score):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            min_health_score=score,
        )

        configuration.full_clean()
        configuration.save()

        assert configuration.min_health_score == score

    def test_normalizes_none_metadata_to_empty_dictionary(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            metadata=None,
        )

        configuration.clean()

        assert configuration.metadata == {}

    @pytest.mark.parametrize(
        "metadata",
        [
            [],
            (),
            "invalid",
            1,
            True,
        ],
    )
    def test_rejects_non_dictionary_metadata(self, provider, metadata):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_reports_multiple_invalid_configuration_values(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment="INVALID",
            routing_strategy="INVALID",
            weight=0,
            request_timeout_seconds=0,
            min_health_score=101,
            metadata=[],
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.clean()

        assert set(exc_info.value.message_dict) == {
            "environment",
            "routing_strategy",
            "weight",
            "request_timeout_seconds",
            "min_health_score",
            "metadata",
        }


class TestPaymentProviderRoutingConfigurationSave:
    def test_save_persists_configuration(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            weight=5,
            metadata={"source": "test"},
        )

        configuration.save()

        stored = PaymentProviderRoutingConfiguration.objects.get(
            pk=configuration.pk,
        )

        assert stored.provider_id == provider.pk
        assert stored.environment == "TEST"
        assert stored.routing_strategy == "WEIGHTED"
        assert stored.weight == 5
        assert stored.metadata == {"source": "test"}

    def test_save_runs_full_clean(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            weight=0,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.save()

        assert "weight" in exc_info.value.message_dict
        assert not PaymentProviderRoutingConfiguration.objects.filter(
            provider=provider,
        ).exists()

    def test_save_rejects_invalid_choice(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment="INVALID",
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.save()

        assert "environment" in exc_info.value.message_dict

    def test_save_updates_existing_record(self, routing_configuration):
        routing_configuration.priority = 20
        routing_configuration.metadata = {"updated": True}
        routing_configuration.save()

        routing_configuration.refresh_from_db()

        assert routing_configuration.priority == 20
        assert routing_configuration.metadata == {"updated": True}

    def test_save_updates_updated_at(self, routing_configuration):
        original_updated_at = routing_configuration.updated_at
        routing_configuration.priority += 1
        routing_configuration.save()

        routing_configuration.refresh_from_db()

        assert routing_configuration.updated_at >= original_updated_at

    def test_save_preserves_created_at(self, routing_configuration):
        original_created_at = routing_configuration.created_at
        routing_configuration.priority += 1
        routing_configuration.save()

        routing_configuration.refresh_from_db()

        assert routing_configuration.created_at == original_created_at

    def test_save_accepts_update_fields(self, routing_configuration):
        routing_configuration.priority = 25
        routing_configuration.save(update_fields=["priority"])

        routing_configuration.refresh_from_db()

        assert routing_configuration.priority == 25

    def test_save_with_empty_metadata(self, provider):
        configuration = PaymentProviderRoutingConfiguration(
            provider=provider,
            metadata={},
        )

        configuration.save()

        assert configuration.metadata == {}


class TestPaymentProviderRoutingConfigurationConstraints:
    @pytest.mark.parametrize(
        "environment",
        [
            PaymentProviderRoutingConfiguration.Environment.TEST,
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        ],
    )
    def test_provider_can_have_one_configuration_per_environment(
        self,
        provider,
        environment,
    ):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=environment,
        )

        assert configuration.provider_id == provider.pk
        assert configuration.environment == environment

    def test_provider_cannot_have_duplicate_environment_configuration(
        self,
        provider,
    ):
        PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        duplicate = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert (
            "pprc_provider_environment_unique"
            in exc_info.value.message_dict.get("__all__", [])
            or "__all__" in exc_info.value.message_dict
        )

    def test_provider_can_have_test_and_live_configurations(self, provider):
        test_configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )
        live_configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert test_configuration.pk != live_configuration.pk
        assert test_configuration.provider_id == live_configuration.provider_id

    def test_different_providers_can_use_same_environment(self):
        first = PaymentProviderRoutingConfigurationFactory(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )
        second = PaymentProviderRoutingConfigurationFactory(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert first.provider_id != second.provider_id
        assert first.environment == second.environment

    def test_database_enforces_unique_provider_environment(
        self,
        provider,
    ):
        PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )

        duplicate = PaymentProviderRoutingConfiguration(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save_base(raw=True, force_insert=True)

    def test_database_enforces_positive_weight(self, provider):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRoutingConfiguration.objects.filter(
                    pk=configuration.pk,
                ).update(weight=0)

    def test_database_enforces_positive_timeout(self, provider):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRoutingConfiguration.objects.filter(
                    pk=configuration.pk,
                ).update(request_timeout_seconds=0)

    def test_database_enforces_health_score_limit(self, provider):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderRoutingConfiguration.objects.filter(
                    pk=configuration.pk,
                ).update(min_health_score=101)


class TestPaymentProviderRoutingConfigurationRelationships:
    def test_provider_reverse_relationship(self, routing_configuration, provider):
        assert provider.routing_configurations.get(
            pk=routing_configuration.pk,
        ) == routing_configuration

    def test_deleting_provider_cascades_to_configurations(self, provider):
        configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
        )
        configuration_id = configuration.pk

        provider.delete()

        assert not PaymentProviderRoutingConfiguration.objects.filter(
            pk=configuration_id,
        ).exists()

    def test_provider_can_have_multiple_environment_configurations(self, provider):
        test_configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )
        live_configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert provider.routing_configurations.count() == 2
        assert test_configuration in provider.routing_configurations.all()
        assert live_configuration in provider.routing_configurations.all()


class TestPaymentProviderRoutingConfigurationStringRepresentation:
    def test_string_representation_contains_provider_and_environment(
        self,
        routing_configuration,
    ):
        expected = (
            f"{routing_configuration.provider.name} - "
            f"{routing_configuration.environment} Routing Configuration"
        )

        assert str(routing_configuration) == expected


class TestPaymentProviderRoutingConfigurationMetadata:
    def test_metadata_is_independent_between_records(self):
        first = PaymentProviderRoutingConfigurationFactory()
        second = PaymentProviderRoutingConfigurationFactory()

        first.metadata["first"] = True
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}

    def test_metadata_changes_are_persisted(self, routing_configuration):
        routing_configuration.metadata = {
            "routing": {
                "region": "west-africa",
                "methods": ["card", "bank"],
            }
        }
        routing_configuration.save()

        routing_configuration.refresh_from_db()

        assert routing_configuration.metadata == {
            "routing": {
                "region": "west-africa",
                "methods": ["card", "bank"],
            }
        }

    def test_metadata_can_be_cleared(self, routing_configuration):
        routing_configuration.metadata = {"key": "value"}
        routing_configuration.save()

        routing_configuration.metadata = {}
        routing_configuration.save()
        routing_configuration.refresh_from_db()

        assert routing_configuration.metadata == {}


class TestPaymentProviderRoutingConfigurationOrdering:
    def test_default_ordering_uses_environment_priority_and_provider_name(self):
        first_provider = PaymentProviderFactory(name="Alpha Provider")
        second_provider = PaymentProviderFactory(name="Beta Provider")

        low_priority = PaymentProviderRoutingConfigurationFactory(
            provider=second_provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            priority=50,
        )
        high_priority = PaymentProviderRoutingConfigurationFactory(
            provider=first_provider,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            priority=10,
        )
        test_environment = PaymentProviderRoutingConfigurationFactory(
            provider=first_provider,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
            priority=1,
        )

        results = list(PaymentProviderRoutingConfiguration.objects.all())

        assert results.index(test_environment) < results.index(high_priority)
        assert results.index(high_priority) < results.index(low_priority)

    def test_meta_ordering_is_configured(self):
        assert PaymentProviderRoutingConfiguration._meta.ordering == (
            "environment",
            "priority",
            "provider__name",
        )


class TestPaymentProviderRoutingConfigurationMetadataAndTimestamps:
    def test_created_at_is_populated(self, routing_configuration):
        assert routing_configuration.created_at is not None
        assert routing_configuration.created_at <= timezone.now()

    def test_updated_at_is_populated(self, routing_configuration):
        assert routing_configuration.updated_at is not None
        assert routing_configuration.updated_at <= timezone.now()

    def test_timestamps_are_available_after_reload(self, routing_configuration):
        stored = PaymentProviderRoutingConfiguration.objects.get(
            pk=routing_configuration.pk,
        )

        assert stored.created_at is not None
        assert stored.updated_at is not None


class TestPaymentProviderRoutingConfigurationModelMetadata:
    def test_verbose_name(self):
        assert (
            PaymentProviderRoutingConfiguration._meta.verbose_name
            == "Payment Provider Routing Configuration"
        )

    def test_verbose_name_plural(self):
        assert (
            PaymentProviderRoutingConfiguration._meta.verbose_name_plural
            == "Payment Provider Routing Configurations"
        )

    def test_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentProviderRoutingConfiguration._meta.indexes
        }

        assert index_names == {
            "pprc_env_enabled_idx",
            "pprc_env_strategy_idx",
            "pprc_provider_env_enabled_idx",
            "pprc_env_priority_idx",
        }

    def test_constraint_names_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderRoutingConfiguration._meta.constraints
        }

        assert constraint_names == {
            "pprc_provider_environment_unique",
            "pprc_weight_positive",
            "pprc_timeout_positive",
            "pprc_health_score_valid",
        }

    def test_provider_field_related_name(self):
        field = PaymentProviderRoutingConfiguration._meta.get_field("provider")

        assert field.remote_field.related_name == "routing_configurations"
        assert field.remote_field.on_delete.__name__ == "CASCADE"

    def test_uuid_primary_key_is_not_editable(self):
        field = PaymentProviderRoutingConfiguration._meta.pk

        assert field.get_internal_type() == "UUIDField"
        assert field.editable is False