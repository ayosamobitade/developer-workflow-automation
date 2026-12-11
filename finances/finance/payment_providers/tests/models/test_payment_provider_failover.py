import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)
from core.finance.payment_providers.tests.factories.payment_provider_failover_factory import (
    PaymentProviderFailoverFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderFailoverFactory:
    def test_factory_creates_valid_failover(self):
        failover = PaymentProviderFailoverFactory()

        assert isinstance(failover, PaymentProviderFailover)
        assert failover.pk is not None
        assert failover.routing_configuration_id is not None
        assert failover.fallback_configuration_id is not None
        assert (
            failover.routing_configuration_id
            != failover.fallback_configuration_id
        )
        assert (
            failover.routing_configuration.provider_id
            != failover.fallback_configuration.provider_id
        )
        assert (
            failover.routing_configuration.environment
            == failover.fallback_configuration.environment
        )

    def test_factory_uses_expected_defaults(self):
        failover = PaymentProviderFailoverFactory()

        assert failover.priority == 100
        assert failover.failure_type == PaymentProviderFailover.FailureType.ANY
        assert failover.is_enabled is True
        assert failover.max_retry_attempts == 1
        assert failover.reason == ""
        assert failover.conditions == {}
        assert failover.metadata == {}

    def test_factory_supports_failure_type_traits(self):
        traits = {
            "timeout": PaymentProviderFailover.FailureType.TIMEOUT,
            "connection_error": (
                PaymentProviderFailover.FailureType.CONNECTION_ERROR
            ),
            "provider_error": (
                PaymentProviderFailover.FailureType.PROVIDER_ERROR
            ),
            "server_error": PaymentProviderFailover.FailureType.SERVER_ERROR,
            "rate_limit": PaymentProviderFailover.FailureType.RATE_LIMIT,
            "unavailable": PaymentProviderFailover.FailureType.UNAVAILABLE,
        }

        for trait, failure_type in traits.items():
            failover = PaymentProviderFailoverFactory(**{trait: True})
            assert failover.failure_type == failure_type

    def test_factory_supports_disabled_trait(self):
        failover = PaymentProviderFailoverFactory(disabled=True)

        assert failover.is_enabled is False

    def test_factory_supports_conditions_and_metadata_traits(self):
        failover = PaymentProviderFailoverFactory(
            with_conditions=True,
            with_metadata=True,
        )

        assert failover.conditions["transaction_amount"]["operator"] == "lte"
        assert failover.conditions["currency"] == ["NGN", "USD"]
        assert failover.metadata["source"] == "automated_routing"
        assert failover.metadata["managed"] is True


class TestPaymentProviderFailoverModel:
    def test_creates_failover_with_all_supported_fields(self):
        failover = PaymentProviderFailoverFactory(
            priority=20,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=True,
            max_retry_attempts=3,
            reason="Primary provider request timed out.",
            conditions={"currency": "NGN"},
            metadata={"source": "operations"},
        )

        failover.refresh_from_db()

        assert failover.priority == 20
        assert failover.failure_type == PaymentProviderFailover.FailureType.TIMEOUT
        assert failover.is_enabled is True
        assert failover.max_retry_attempts == 3
        assert failover.reason == "Primary provider request timed out."
        assert failover.conditions == {"currency": "NGN"}
        assert failover.metadata == {"source": "operations"}

    def test_generates_uuid_primary_key(self):
        failover = PaymentProviderFailoverFactory()

        assert failover.pk is not None
        assert len(str(failover.pk)) == 36

    def test_sets_timestamp_fields(self):
        failover = PaymentProviderFailoverFactory()

        assert failover.created_at is not None
        assert failover.updated_at is not None
        assert failover.created_at <= timezone.now()
        assert failover.updated_at <= timezone.now()

    def test_string_representation_includes_provider_names_and_priority(self):
        failover = PaymentProviderFailoverFactory(priority=15)

        expected = (
            f"{failover.routing_configuration.provider.name} -> "
            f"{failover.fallback_configuration.provider.name} "
            "(Priority: 15)"
        )

        assert str(failover) == expected

    def test_uses_expected_model_ordering(self):
        first = PaymentProviderFailoverFactory(priority=10)
        second = PaymentProviderFailoverFactory(
            routing_configuration=first.routing_configuration,
            priority=20,
        )

        records = list(
            PaymentProviderFailover.objects.filter(
                routing_configuration=first.routing_configuration,
            )
        )

        assert records == [first, second]

    def test_accepts_every_supported_failure_type(self):
        for failure_type in PaymentProviderFailover.FailureType.values:
            failover = PaymentProviderFailoverFactory(
                failure_type=failure_type,
            )

            assert failover.failure_type == failure_type

    def test_rejects_invalid_failure_type(self):
        failover = PaymentProviderFailoverFactory.build(
            failure_type="INVALID_FAILURE",
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "failure_type" in exc_info.value.message_dict

    def test_rejects_same_routing_configuration_as_fallback(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        failover = PaymentProviderFailover(
            routing_configuration=configuration,
            fallback_configuration=configuration,
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "fallback_configuration" in exc_info.value.message_dict

    def test_rejects_fallback_configuration_for_same_provider(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        failover = PaymentProviderFailover(
            routing_configuration=configuration,
            fallback_configuration=configuration,
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.clean()

        assert "fallback_configuration" in exc_info.value.message_dict

    def test_rejects_fallback_configuration_with_different_environment(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment=(
                PaymentProviderRoutingConfigurationFactory
                ._meta.model.Environment.LIVE
            ),
        )
        fallback = PaymentProviderRoutingConfigurationFactory(
            provider=primary.provider,
            environment=(
                PaymentProviderRoutingConfigurationFactory
                ._meta.model.Environment.TEST
            ),
        )
        failover = PaymentProviderFailover(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "fallback_configuration" in exc_info.value.message_dict

    def test_rejects_zero_retry_attempts(self):
        failover = PaymentProviderFailoverFactory.build(
            max_retry_attempts=0,
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "max_retry_attempts" in exc_info.value.message_dict

    def test_rejects_negative_retry_attempts(self):
        failover = PaymentProviderFailoverFactory.build(
            max_retry_attempts=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "max_retry_attempts" in exc_info.value.message_dict

    def test_strips_reason_whitespace_during_validation(self):
        failover = PaymentProviderFailoverFactory.build(
            reason="  Provider timeout fallback  ",
        )

        failover.full_clean()

        assert failover.reason == "Provider timeout fallback"

    def test_accepts_empty_reason(self):
        failover = PaymentProviderFailoverFactory(reason="")

        assert failover.reason == ""

    def test_normalizes_none_conditions_to_empty_dictionary(self):
        failover = PaymentProviderFailoverFactory.build(
            conditions=None,
        )

        failover.full_clean()

        assert failover.conditions == {}

    def test_rejects_non_dictionary_conditions(self):
        failover = PaymentProviderFailoverFactory.build(
            conditions=["NGN", "USD"],
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "conditions" in exc_info.value.message_dict

    def test_normalizes_none_metadata_to_empty_dictionary(self):
        failover = PaymentProviderFailoverFactory.build(
            metadata=None,
        )

        failover.full_clean()

        assert failover.metadata == {}

    def test_rejects_non_dictionary_metadata(self):
        failover = PaymentProviderFailoverFactory.build(
            metadata=["source", "operations"],
        )

        with pytest.raises(ValidationError) as exc_info:
            failover.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_save_runs_full_clean_and_persists_normalized_values(self):
        failover = PaymentProviderFailoverFactory.build(
            reason="  Failover reason  ",
            conditions=None,
            metadata=None,
        )

        failover.save()
        failover.refresh_from_db()

        assert failover.reason == "Failover reason"
        assert failover.conditions == {}
        assert failover.metadata == {}

    def test_save_rejects_invalid_failure_type(self):
        failover = PaymentProviderFailoverFactory.build(
            failure_type="UNKNOWN",
        )

        with pytest.raises(ValidationError):
            failover.save()

        assert not PaymentProviderFailover.objects.filter(
            pk=failover.pk,
        ).exists()

    def test_save_rejects_invalid_retry_attempts(self):
        failover = PaymentProviderFailoverFactory.build(
            max_retry_attempts=0,
        )

        with pytest.raises(ValidationError):
            failover.save()

    def test_can_update_failover_fields(self):
        failover = PaymentProviderFailoverFactory()

        failover.priority = 5
        failover.failure_type = PaymentProviderFailover.FailureType.RATE_LIMIT
        failover.max_retry_attempts = 4
        failover.is_enabled = False
        failover.reason = "Updated operational policy."
        failover.conditions = {"currency": "USD"}
        failover.metadata = {"updated_by": "test"}

        failover.save()
        failover.refresh_from_db()

        assert failover.priority == 5
        assert failover.failure_type == PaymentProviderFailover.FailureType.RATE_LIMIT
        assert failover.max_retry_attempts == 4
        assert failover.is_enabled is False
        assert failover.reason == "Updated operational policy."
        assert failover.conditions == {"currency": "USD"}
        assert failover.metadata == {"updated_by": "test"}

    def test_related_name_exposes_primary_failover_routes(self):
        failover = PaymentProviderFailoverFactory()

        assert failover in list(
            failover.routing_configuration.failover_routes.all()
        )

    def test_related_name_exposes_fallback_routes(self):
        failover = PaymentProviderFailoverFactory()

        assert failover in list(
            failover.fallback_configuration.fallback_routes.all()
        )

    def test_cascades_when_primary_configuration_is_deleted(self):
        failover = PaymentProviderFailoverFactory()
        failover_id = failover.pk
        primary = failover.routing_configuration

        primary.delete()

        assert not PaymentProviderFailover.objects.filter(
            pk=failover_id,
        ).exists()

    def test_cascades_when_fallback_configuration_is_deleted(self):
        failover = PaymentProviderFailoverFactory()
        failover_id = failover.pk
        fallback = failover.fallback_configuration

        fallback.delete()

        assert not PaymentProviderFailover.objects.filter(
            pk=failover_id,
        ).exists()

    def test_enforces_unique_primary_and_fallback_pair(self):
        failover = PaymentProviderFailoverFactory()

        duplicate = PaymentProviderFailover(
            routing_configuration=failover.routing_configuration,
            fallback_configuration=failover.fallback_configuration,
            priority=failover.priority + 1,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_database_rejects_duplicate_primary_and_fallback_pair(self):
        failover = PaymentProviderFailoverFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFailover.objects.bulk_create(
                    [
                        PaymentProviderFailover(
                            routing_configuration=failover.routing_configuration,
                            fallback_configuration=failover.fallback_configuration,
                            priority=failover.priority + 1,
                        )
                    ]
                )

    def test_database_rejects_self_referencing_configuration(self):
        failover = PaymentProviderFailoverFactory.build()
        failover.fallback_configuration = failover.routing_configuration

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFailover.objects.bulk_create([failover])

    def test_database_rejects_zero_retry_attempts(self):
        failover = PaymentProviderFailoverFactory.build(
            max_retry_attempts=0,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFailover.objects.bulk_create([failover])

    def test_can_create_multiple_fallback_routes_for_one_primary(self):
        primary = PaymentProviderRoutingConfigurationFactory()

        first = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            priority=10,
        )
        second = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            priority=20,
        )

        routes = list(
            PaymentProviderFailover.objects.filter(
                routing_configuration=primary,
            )
        )

        assert routes == [first, second]

    def test_can_disable_a_failover_without_deleting_it(self):
        failover = PaymentProviderFailoverFactory()

        failover.is_enabled = False
        failover.save()

        failover.refresh_from_db()

        assert failover.is_enabled is False
        assert PaymentProviderFailover.objects.filter(
            pk=failover.pk,
        ).exists()

    def test_priority_accepts_zero(self):
        failover = PaymentProviderFailoverFactory(priority=0)

        assert failover.priority == 0

    def test_default_conditions_and_metadata_are_independent(self):
        first = PaymentProviderFailoverFactory()
        second = PaymentProviderFailoverFactory()

        first.conditions["currency"] = "NGN"
        first.metadata["source"] = "manual"
        first.save()

        second.refresh_from_db()

        assert second.conditions == {}
        assert second.metadata == {}