from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)
from core.finance.payment_providers.services.provider_routing.payment_provider_failover_service import (
    count_payment_provider_failovers,
    create_payment_provider_failover,
    delete_payment_provider_failover,
    disable_payment_provider_failover,
    enable_payment_provider_failover,
    get_all_payment_provider_failover_routes,
    get_disabled_payment_provider_failover_routes,
    get_enabled_payment_provider_failover_routes,
    get_filtered_payment_provider_failovers,
    get_next_payment_provider_failover,
    get_ordered_payment_provider_failover_routes,
    get_payment_provider_failover,
    get_payment_provider_failover_aggregate_statistics,
    get_payment_provider_failover_at_precedence,
    get_payment_provider_failover_configuration_counts,
    get_payment_provider_failover_failure_type_counts,
    get_payment_provider_failover_field_values,
    get_payment_provider_failover_priority_bounds,
    get_payment_provider_failover_primary_keys,
    get_payment_provider_failovers_by_retry_attempts,
    get_payment_provider_failovers_created_in_range,
    get_payment_provider_failovers_for_fallback_destination,
    get_payment_provider_failovers_for_primary_configuration,
    get_payment_provider_failovers_for_processing_environment,
    get_payment_provider_failovers_for_review,
    get_payment_provider_failovers_involving_provider,
    get_payment_provider_failovers_requiring_operational_attention,
    get_payment_provider_failovers_updated_after,
    get_payment_provider_failovers_with_disabled_routing_configurations,
    get_payment_provider_failovers_with_enabled_routing_configurations,
    get_payment_provider_failover_routes_for_failure,
    get_recent_payment_provider_failover_routes,
    get_payment_provider_failover_route_exists,
    get_payment_provider_failover_failure_type_counts,
    get_payment_provider_failover_priority_bounds,
    get_or_create_payment_provider_failover,
    list_payment_provider_failovers,
    payment_provider_failover_route_exists,
    set_payment_provider_failover_failure_type,
    set_payment_provider_failover_priority,
    set_payment_provider_failover_retry_attempts,
    update_payment_provider_failover,
    update_payment_provider_failover_conditions,
    update_payment_provider_failover_metadata,
    update_payment_provider_failover_reason,
)
from core.finance.payment_providers.tests.factories.payment_provider_failover_factory import (
    PaymentProviderFailoverFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def failover():
    return PaymentProviderFailoverFactory()


@pytest.fixture
def routing_configuration():
    return PaymentProviderRoutingConfigurationFactory()


@pytest.fixture
def second_routing_configuration():
    return PaymentProviderRoutingConfigurationFactory()


class TestCreatePaymentProviderFailover:
    def test_creates_failover_with_valid_data(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()

        failover = create_payment_provider_failover(
            routing_configuration=primary,
            fallback_configuration=fallback,
            priority=20,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            max_retry_attempts=3,
            reason="  Primary provider timeout  ",
            conditions={"amount_max": 50000},
            metadata={"source": "test"},
        )

        assert failover.pk is not None
        assert failover.routing_configuration == primary
        assert failover.fallback_configuration == fallback
        assert failover.priority == 20
        assert failover.failure_type == PaymentProviderFailover.FailureType.TIMEOUT
        assert failover.max_retry_attempts == 3
        assert failover.reason == "Primary provider timeout"
        assert failover.conditions == {"amount_max": 50000}
        assert failover.metadata == {"source": "test"}

    def test_applies_model_defaults(self):
        failover = PaymentProviderFailoverFactory()

        created = create_payment_provider_failover(
            routing_configuration=PaymentProviderRoutingConfigurationFactory(),
            fallback_configuration=PaymentProviderRoutingConfigurationFactory(),
        )

        assert created.priority == 100
        assert created.failure_type == PaymentProviderFailover.FailureType.ANY
        assert created.is_enabled is True
        assert created.max_retry_attempts == 1
        assert created.conditions == {}
        assert created.metadata == {}
        assert failover.pk is not None

    def test_rejects_invalid_failure_type(self):
        with pytest.raises(ValidationError):
            create_payment_provider_failover(
                routing_configuration=PaymentProviderRoutingConfigurationFactory(),
                fallback_configuration=PaymentProviderRoutingConfigurationFactory(),
                failure_type="INVALID",
            )

    def test_rejects_non_positive_retry_attempts(self):
        with pytest.raises(ValidationError):
            create_payment_provider_failover(
                routing_configuration=PaymentProviderRoutingConfigurationFactory(),
                fallback_configuration=PaymentProviderRoutingConfigurationFactory(),
                max_retry_attempts=0,
            )

    def test_rejects_non_object_conditions(self):
        with pytest.raises(ValidationError):
            create_payment_provider_failover(
                routing_configuration=PaymentProviderRoutingConfigurationFactory(),
                fallback_configuration=PaymentProviderRoutingConfigurationFactory(),
                conditions=["invalid"],
            )

    def test_rejects_non_object_metadata(self):
        with pytest.raises(ValidationError):
            create_payment_provider_failover(
                routing_configuration=PaymentProviderRoutingConfigurationFactory(),
                fallback_configuration=PaymentProviderRoutingConfigurationFactory(),
                metadata=["invalid"],
            )


class TestGetOrCreatePaymentProviderFailover:
    def test_creates_route_when_pair_does_not_exist(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()

        failover, created = get_or_create_payment_provider_failover(
            routing_configuration_id=primary.pk,
            fallback_configuration_id=fallback.pk,
            defaults={"priority": 15},
        )

        assert created is True
        assert failover.routing_configuration_id == primary.pk
        assert failover.fallback_configuration_id == fallback.pk
        assert failover.priority == 15

    def test_returns_existing_route_without_creating_duplicate(self):
        existing = PaymentProviderFailoverFactory(priority=30)

        failover, created = get_or_create_payment_provider_failover(
            routing_configuration_id=existing.routing_configuration_id,
            fallback_configuration_id=existing.fallback_configuration_id,
            defaults={"priority": 5},
        )

        assert created is False
        assert failover.pk == existing.pk
        assert failover.priority == 30

    def test_accepts_missing_defaults(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()

        failover, created = get_or_create_payment_provider_failover(
            routing_configuration_id=primary.pk,
            fallback_configuration_id=fallback.pk,
        )

        assert created is True
        assert failover.priority == 100


class TestUpdatePaymentProviderFailover:
    def test_updates_multiple_editable_fields(self, failover):
        updated = update_payment_provider_failover(
            failover.pk,
            priority=12,
            failure_type=PaymentProviderFailover.FailureType.CONNECTION_ERROR,
            is_enabled=False,
            max_retry_attempts=4,
            reason="Updated reason",
            conditions={"region": "NG"},
            metadata={"updated": True},
        )

        failover.refresh_from_db()

        assert updated.pk == failover.pk
        assert failover.priority == 12
        assert failover.failure_type == PaymentProviderFailover.FailureType.CONNECTION_ERROR
        assert failover.is_enabled is False
        assert failover.max_retry_attempts == 4
        assert failover.reason == "Updated reason"
        assert failover.conditions == {"region": "NG"}
        assert failover.metadata == {"updated": True}

    def test_updates_foreign_key_using_id_field(self, failover):
        new_primary = PaymentProviderRoutingConfigurationFactory()

        updated = update_payment_provider_failover(
            failover.pk,
            routing_configuration_id=new_primary.pk,
        )

        assert updated.routing_configuration_id == new_primary.pk

    def test_rejects_unknown_or_protected_fields(self, failover):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_failover(
                failover.pk,
                id="cannot-change",
            )

        assert "id" in exc_info.value.message_dict

    def test_rejects_automatically_managed_timestamps(self, failover):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_failover(
                failover.pk,
                created_at=timezone.now(),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_rejects_invalid_model_state(self, failover):
        with pytest.raises(ValidationError):
            update_payment_provider_failover(
                failover.pk,
                max_retry_attempts=0,
            )

        failover.refresh_from_db()
        assert failover.max_retry_attempts == 1

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentProviderFailover.DoesNotExist):
            update_payment_provider_failover(
                "00000000-0000-0000-0000-000000000001",
                priority=10,
            )


class TestDeletePaymentProviderFailover:
    def test_deletes_existing_route(self, failover):
        failover_id = failover.pk

        assert delete_payment_provider_failover(failover_id) is True
        assert not PaymentProviderFailover.objects.filter(pk=failover_id).exists()

    def test_returns_false_for_missing_route(self):
        assert delete_payment_provider_failover(
            "00000000-0000-0000-0000-000000000001"
        ) is False


class TestEnableAndDisablePaymentProviderFailover:
    def test_disables_enabled_route(self, failover):
        assert failover.is_enabled is True

        result = disable_payment_provider_failover(failover.pk)

        failover.refresh_from_db()
        assert result.is_enabled is False
        assert failover.is_enabled is False

    def test_enable_is_idempotent(self, failover):
        disable_payment_provider_failover(failover.pk)

        result = enable_payment_provider_failover(failover.pk)

        failover.refresh_from_db()
        assert result.is_enabled is True
        assert failover.is_enabled is True

    def test_disable_is_idempotent(self):
        failover = PaymentProviderFailoverFactory(is_enabled=False)

        result = disable_payment_provider_failover(failover.pk)

        assert result.is_enabled is False

    def test_enable_raises_for_missing_route(self):
        with pytest.raises(PaymentProviderFailover.DoesNotExist):
            enable_payment_provider_failover(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_disable_raises_for_missing_route(self):
        with pytest.raises(PaymentProviderFailover.DoesNotExist):
            disable_payment_provider_failover(
                "00000000-0000-0000-0000-000000000001"
            )


class TestPaymentProviderFailoverSetters:
    def test_sets_priority(self, failover):
        result = set_payment_provider_failover_priority(failover.pk, 7)

        assert result.priority == 7

    @pytest.mark.parametrize("priority", [-1, 1.5, "5", True, None])
    def test_rejects_invalid_priority(self, failover, priority):
        with pytest.raises(ValidationError):
            set_payment_provider_failover_priority(failover.pk, priority)

    def test_sets_retry_attempts(self, failover):
        result = set_payment_provider_failover_retry_attempts(failover.pk, 5)

        assert result.max_retry_attempts == 5

    @pytest.mark.parametrize("attempts", [0, -1, 1.5, "3", True, None])
    def test_rejects_invalid_retry_attempts(self, failover, attempts):
        with pytest.raises(ValidationError):
            set_payment_provider_failover_retry_attempts(
                failover.pk,
                attempts,
            )

    def test_sets_failure_type(self, failover):
        result = set_payment_provider_failover_failure_type(
            failover.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result.failure_type == PaymentProviderFailover.FailureType.TIMEOUT

    def test_rejects_invalid_failure_type(self, failover):
        with pytest.raises(ValidationError):
            set_payment_provider_failover_failure_type(
                failover.pk,
                "NOT_A_FAILURE",
            )

    def test_replaces_conditions(self, failover):
        result = update_payment_provider_failover_conditions(
            failover.pk,
            {"currency": "NGN"},
        )

        assert result.conditions == {"currency": "NGN"}

    def test_rejects_non_dictionary_conditions(self, failover):
        with pytest.raises(ValidationError):
            update_payment_provider_failover_conditions(
                failover.pk,
                ["invalid"],
            )

    def test_replaces_metadata(self, failover):
        result = update_payment_provider_failover_metadata(
            failover.pk,
            {"managed_by": "operations"},
        )

        assert result.metadata == {"managed_by": "operations"}

    def test_rejects_non_dictionary_metadata(self, failover):
        with pytest.raises(ValidationError):
            update_payment_provider_failover_metadata(
                failover.pk,
                "invalid",
            )

    def test_updates_reason(self, failover):
        result = update_payment_provider_failover_reason(
            failover.pk,
            "  Provider maintenance  ",
        )

        assert result.reason == "Provider maintenance"

    def test_rejects_non_string_reason(self, failover):
        with pytest.raises(ValidationError):
            update_payment_provider_failover_reason(
                failover.pk,
                123,
            )


class TestPaymentProviderFailoverRetrieval:
    def test_gets_route_by_id(self, failover):
        result = get_payment_provider_failover(failover.pk)

        assert result.pk == failover.pk

    def test_raises_for_unknown_route(self):
        with pytest.raises(PaymentProviderFailover.DoesNotExist):
            get_payment_provider_failover(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_lists_routes_with_filters(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()
        matching = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=True,
            priority=10,
        )
        PaymentProviderFailoverFactory(
            is_enabled=False,
            priority=20,
        )

        results = list_payment_provider_failovers(
            routing_configuration_id=primary.pk,
            is_enabled=True,
        )

        assert list(results) == [matching]

    def test_lists_routes_with_custom_ordering(self):
        first = PaymentProviderFailoverFactory(priority=30)
        second = PaymentProviderFailoverFactory(priority=5)

        results = list_payment_provider_failovers(
            routing_configuration_id=first.routing_configuration_id,
            ordering=("priority",),
        )

        assert results.first().priority == 5
        assert second in results

    def test_filters_an_existing_queryset(self, failover):
        queryset = PaymentProviderFailover.objects.filter(
            routing_configuration_id=failover.routing_configuration_id
        )

        results = get_filtered_payment_provider_failovers(
            queryset,
            is_enabled=True,
        )

        assert failover in results

    def test_returns_all_routes_with_optimized_queryset(self, failover):
        result = get_all_payment_provider_failover_routes()

        assert failover in result
        assert result.query.select_related is not False


class TestPaymentProviderFailoverRoleQueries:
    def test_gets_routes_for_primary_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()
        matching = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )
        PaymentProviderFailoverFactory()

        results = get_payment_provider_failovers_for_primary_configuration(
            primary.pk
        )

        assert list(results) == [matching]

    def test_gets_routes_for_fallback_destination(self):
        fallback = PaymentProviderRoutingConfigurationFactory()
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )
        PaymentProviderFailoverFactory()

        results = get_payment_provider_failovers_for_fallback_destination(
            fallback.pk
        )

        assert list(results) == [matching]

    def test_gets_routes_for_provider_as_primary(self):
        route = PaymentProviderFailoverFactory()
        provider_id = route.routing_configuration.provider_id
        unrelated = PaymentProviderFailoverFactory()

        results = get_payment_provider_failovers_involving_provider(
            provider_id,
            as_primary=True,
            as_fallback=False,
        )

        assert route in results
        assert unrelated not in results

    def test_gets_routes_for_provider_as_fallback(self):
        route = PaymentProviderFailoverFactory()
        provider_id = route.fallback_configuration.provider_id
        unrelated = PaymentProviderFailoverFactory()

        results = get_payment_provider_failovers_involving_provider(
            provider_id,
            as_primary=False,
            as_fallback=True,
        )

        assert route in results
        assert unrelated not in results

    def test_gets_routes_for_provider_in_either_role(self):
        route = PaymentProviderFailoverFactory()
        provider_id = route.routing_configuration.provider_id

        results = get_payment_provider_failovers_involving_provider(
            provider_id,
            as_primary=True,
            as_fallback=True,
        )

        assert route in results

    def test_returns_no_routes_when_provider_roles_are_disabled(self, failover):
        results = get_payment_provider_failovers_involving_provider(
            failover.routing_configuration.provider_id,
            as_primary=False,
            as_fallback=False,
        )

        assert results.count() == 0


class TestPaymentProviderFailoverStatusQueries:
    def test_gets_enabled_routes(self):
        enabled = PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=False)

        results = get_enabled_payment_provider_failover_routes()

        assert enabled in results
        assert all(route.is_enabled for route in results)

    def test_gets_disabled_routes(self):
        disabled = PaymentProviderFailoverFactory(is_enabled=False)
        PaymentProviderFailoverFactory(is_enabled=True)

        results = get_disabled_payment_provider_failover_routes()

        assert disabled in results
        assert all(not route.is_enabled for route in results)

    def test_gets_routes_with_disabled_routing_configurations(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )

        results = get_payment_provider_failovers_with_disabled_routing_configurations()

        assert route in results

    def test_gets_routes_with_both_configurations_enabled(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=True
        )
        fallback = PaymentProviderRoutingConfigurationFactory(
            is_enabled=True
        )
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )

        results = get_payment_provider_failovers_with_enabled_routing_configurations()

        assert route in results

    def test_gets_routes_requiring_operational_attention(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=True,
        )

        results = get_payment_provider_failovers_requiring_operational_attention()

        assert route in results

    def test_disabled_routes_are_not_requiring_operational_attention(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=False,
        )

        results = get_payment_provider_failovers_requiring_operational_attention()

        assert route not in results


class TestPaymentProviderFailoverFailureQueries:
    def test_gets_routes_for_failure_and_includes_any(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        exact = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_failure = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        results = get_payment_provider_failover_routes_for_failure(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
        )

        assert exact in results
        assert any_failure in results

    def test_can_exclude_any_failure_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        exact = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_failure = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        results = get_payment_provider_failover_routes_for_failure(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
            include_any=False,
        )

        assert exact in results
        assert any_failure not in results

    def test_rejects_invalid_failure_type(self):
        with pytest.raises(ValidationError):
            get_payment_provider_failover_routes_for_failure("INVALID")

    def test_gets_ordered_routes_for_failure(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact_fallback = PaymentProviderRoutingConfigurationFactory()
        any_fallback = PaymentProviderRoutingConfigurationFactory()
        exact = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=exact_fallback,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            priority=50,
        )
        any_failure = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=any_fallback,
            failure_type=PaymentProviderFailover.FailureType.ANY,
            priority=1,
        )

        results = get_ordered_payment_provider_failover_routes(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert exact in results
        assert any_failure in results

    def test_gets_next_route_preferring_exact_failure_type(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        any_fallback = PaymentProviderRoutingConfigurationFactory()
        exact_fallback = PaymentProviderRoutingConfigurationFactory()
        any_route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=any_fallback,
            failure_type=PaymentProviderFailover.FailureType.ANY,
            priority=1,
        )
        exact_route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=exact_fallback,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            priority=50,
        )

        result = get_next_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result.pk == exact_route.pk
        assert result.pk != any_route.pk

    def test_gets_any_route_when_no_exact_match_exists(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        result = get_next_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result.pk == route.pk

    def test_returns_none_when_no_applicable_route_exists(self):
        primary = PaymentProviderRoutingConfigurationFactory()

        result = get_next_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result is None

    def test_rejects_invalid_failure_type_for_next_route(self):
        with pytest.raises(ValidationError):
            get_next_payment_provider_failover("configuration-id", "INVALID")

    def test_gets_route_at_exact_match_precedence(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        first_fallback = PaymentProviderRoutingConfigurationFactory()
        second_fallback = PaymentProviderRoutingConfigurationFactory()
        first = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=first_fallback,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            priority=10,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=second_fallback,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            priority=20,
        )

        result = get_payment_provider_failover_at_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            0,
        )

        assert result.pk == first.pk

    def test_returns_none_for_negative_precedence(self):
        primary = PaymentProviderRoutingConfigurationFactory()

        result = get_payment_provider_failover_at_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            -1,
        )

        assert result is None

    def test_rejects_non_integer_precedence(self):
        with pytest.raises(ValidationError):
            get_payment_provider_failover_at_precedence(
                "configuration-id",
                PaymentProviderFailover.FailureType.TIMEOUT,
                True,
            )

    def test_rejects_invalid_failure_type_for_ordered_routes(self):
        with pytest.raises(ValidationError):
            get_ordered_payment_provider_failover_routes(
                "configuration-id",
                "INVALID",
            )


class TestPaymentProviderFailoverFiltering:
    def test_filters_by_environment(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        fallback = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )

        results = list_payment_provider_failovers(environment="LIVE")

        assert route in results
        assert all(
            item.routing_configuration.environment == "LIVE"
            and item.fallback_configuration.environment == "LIVE"
            for item in results
        )

    def test_filters_by_priority_range(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        inside = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            priority=20,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            priority=50,
        )

        results = get_filtered_payment_provider_failovers(
            routing_configuration_id=primary.pk,
            min_priority=10,
            max_priority=30,
        )

        assert list(results) == [inside]

    def test_filters_by_search_term(self):
        route = PaymentProviderFailoverFactory(
            reason="temporary gateway outage"
        )

        results = list_payment_provider_failovers(
            search="gateway outage"
        )

        assert route in results

    def test_filters_by_fallback_provider(self):
        route = PaymentProviderFailoverFactory()
        results = list_payment_provider_failovers(
            fallback_provider_id=route.fallback_configuration.provider_id
        )

        assert route in results

    def test_filters_by_failure_type_and_enabled_status(self):
        route = PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
            is_enabled=True,
        )

        results = list_payment_provider_failovers(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
            is_enabled=True,
        )

        assert route in results


class TestPaymentProviderFailoverEnvironmentAndRetryQueries:
    def test_gets_routes_for_processing_environment(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        fallback = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
        )

        results = get_payment_provider_failovers_for_processing_environment(
            "LIVE"
        )

        assert route in results

    def test_filters_environment_query_by_enabled_status(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        fallback = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=False,
        )

        results = get_payment_provider_failovers_for_processing_environment(
            "LIVE",
            is_enabled=False,
        )

        assert route in results
        assert all(not item.is_enabled for item in results)

    def test_gets_routes_by_retry_attempt_range(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        matching = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            max_retry_attempts=3,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            max_retry_attempts=5,
        )

        results = get_payment_provider_failovers_by_retry_attempts(
            min_attempts=2,
            max_attempts=4,
        )

        assert matching in results

    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [(0, None), (None, 0), (5, 2)],
    )
    def test_rejects_invalid_retry_attempt_ranges(self, minimum, maximum):
        with pytest.raises(ValidationError):
            get_payment_provider_failovers_by_retry_attempts(
                min_attempts=minimum,
                max_attempts=maximum,
            )


class TestPaymentProviderFailoverDateQueries:
    def test_gets_routes_created_within_inclusive_range(self):
        route = PaymentProviderFailoverFactory()
        start = route.created_at - timedelta(seconds=1)
        end = route.created_at + timedelta(seconds=1)

        results = get_payment_provider_failovers_created_in_range(
            start,
            end,
        )

        assert route in results

    def test_rejects_reversed_creation_range(self):
        with pytest.raises(ValidationError):
            get_payment_provider_failovers_created_in_range(
                timezone.now(),
                timezone.now() - timedelta(days=1),
            )

    def test_gets_routes_updated_after_datetime(self):
        route = PaymentProviderFailoverFactory()
        since = route.updated_at - timedelta(seconds=1)

        results = get_payment_provider_failovers_updated_after(since)

        assert route in results

    def test_gets_recent_routes_with_limit(self):
        routes = [
            PaymentProviderFailoverFactory(),
            PaymentProviderFailoverFactory(),
            PaymentProviderFailoverFactory(),
        ]

        results = get_recent_payment_provider_failover_routes(limit=2)

        assert results.count() == 2
        assert routes[0] not in results or routes[0].created_at >= routes[1].created_at

    def test_non_positive_recent_limit_returns_empty_queryset(self):
        PaymentProviderFailoverFactory()

        assert get_recent_payment_provider_failover_routes(limit=0).count() == 0
        assert get_recent_payment_provider_failover_routes(limit=-1).count() == 0

    @pytest.mark.parametrize("limit", [True, 1.5, "5", None])
    def test_rejects_non_integer_recent_limit(self, limit):
        with pytest.raises(ValidationError):
            get_recent_payment_provider_failover_routes(limit=limit)


class TestPaymentProviderFailoverAggregates:
    def test_counts_routes_with_optional_filters(self):
        route = PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=False)

        assert count_payment_provider_failovers() == 2
        assert count_payment_provider_failovers(is_enabled=True) == 1
        assert count_payment_provider_failovers(
            routing_configuration_id=route.routing_configuration_id
        ) == 1

    def test_groups_routes_by_failure_type(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )

        results = get_payment_provider_failover_failure_type_counts(
            routing_configuration_id=primary.pk
        )

        counts = {
            item["failure_type"]: item["total"]
            for item in results
        }
        assert counts[PaymentProviderFailover.FailureType.TIMEOUT] == 2

    def test_groups_routes_by_primary_configuration(self):
        route = PaymentProviderFailoverFactory()

        results = get_payment_provider_failover_configuration_counts()

        assert any(
            item["routing_configuration_id"] == route.routing_configuration_id
            and item["total"] >= 1
            for item in results
        )

    def test_returns_priority_bounds(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            priority=10,
            is_enabled=True,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            priority=40,
            is_enabled=False,
        )

        bounds = get_payment_provider_failover_priority_bounds(
            routing_configuration_id=primary.pk
        )

        assert bounds == {
            "minimum_priority": 10,
            "maximum_priority": 40,
        }

    def test_priority_bounds_can_exclude_disabled_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        fallback_one = PaymentProviderRoutingConfigurationFactory()
        fallback_two = PaymentProviderRoutingConfigurationFactory()
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_one,
            priority=10,
            is_enabled=True,
        )
        PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback_two,
            priority=40,
            is_enabled=False,
        )

        bounds = get_payment_provider_failover_priority_bounds(
            routing_configuration_id=primary.pk,
            enabled_only=True,
        )

        assert bounds == {
            "minimum_priority": 10,
            "maximum_priority": 10,
        }

    def test_returns_aggregate_statistics(self):
        route = PaymentProviderFailoverFactory(is_enabled=True)

        statistics = get_payment_provider_failover_aggregate_statistics(
            routing_configuration_id=route.routing_configuration_id
        )

        assert statistics["total"] == 1
        assert statistics["enabled"] == 1
        assert statistics["disabled"] == 0
        assert statistics["minimum_priority"] == route.priority
        assert statistics["maximum_priority"] == route.priority

    def test_returns_empty_priority_bounds_when_no_routes_exist(self):
        bounds = get_payment_provider_failover_priority_bounds()

        assert bounds == {
            "minimum_priority": None,
            "maximum_priority": None,
        }


class TestPaymentProviderFailoverExistenceAndProjection:
    def test_checks_route_existence(self, failover):
        assert payment_provider_failover_route_exists() is True
        assert payment_provider_failover_route_exists(
            routing_configuration_id=failover.routing_configuration_id,
            fallback_configuration_id=failover.fallback_configuration_id,
        ) is True

    def test_returns_false_when_route_does_not_match(self):
        assert payment_provider_failover_route_exists(
            failure_type=PaymentProviderFailover.FailureType.UNAVAILABLE,
        ) is False

    def test_returns_route_primary_keys(self, failover):
        ids = get_payment_provider_failover_primary_keys(
            routing_configuration_id=failover.routing_configuration_id
        )

        assert failover.pk in list(ids)

    def test_returns_selected_field_values(self, failover):
        values = get_payment_provider_failover_field_values(
            ["id", "priority", "failure_type"],
            routing_configuration_id=failover.routing_configuration_id,
        )

        result = values.get(id=failover.pk)
        assert result["priority"] == failover.priority
        assert result["failure_type"] == failover.failure_type


class TestPaymentProviderFailoverReviewQueries:
    def test_gets_routes_requiring_review(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=True,
        )

        results = get_payment_provider_failovers_for_review()

        assert route in results

    def test_review_query_can_filter_by_age(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=True,
        )
        older_than = route.created_at + timedelta(seconds=1)

        results = get_payment_provider_failovers_for_review(
            older_than=older_than
        )

        assert route in results

    def test_review_query_excludes_routes_newer_than_cutoff(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        fallback = PaymentProviderRoutingConfigurationFactory()
        route = PaymentProviderFailoverFactory(
            routing_configuration=primary,
            fallback_configuration=fallback,
            is_enabled=True,
        )
        older_than = route.created_at - timedelta(seconds=1)

        results = get_payment_provider_failovers_for_review(
            older_than=older_than
        )

        assert route not in results