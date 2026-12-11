from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_failover import (
    PaymentProviderFailover,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_failover_selector import (
    filter_payment_provider_failovers,
    get_disabled_payment_provider_failovers,
    get_enabled_payment_provider_failovers,
    get_highest_precedence_payment_provider_failover,
    get_ordered_payment_provider_failovers_for_failure,
    get_payment_provider_failover_by_id,
    get_payment_provider_failover_by_precedence,
    get_payment_provider_failover_count,
    get_payment_provider_failover_counts_by_configuration,
    get_payment_provider_failover_counts_by_failure_type,
    get_payment_provider_failover_ids,
    get_payment_provider_failover_priority_range,
    get_payment_provider_failover_queryset,
    get_payment_provider_failover_statistics,
    get_payment_provider_failover_values,
    get_payment_provider_failovers,
    get_payment_provider_failovers_by_environment,
    get_payment_provider_failovers_created_between,
    get_payment_provider_failovers_for_configuration,
    get_payment_provider_failovers_for_fallback_configuration,
    get_payment_provider_failovers_for_failure_type,
    get_payment_provider_failovers_for_provider,
    get_payment_provider_failovers_needing_review,
    get_payment_provider_failovers_requiring_attention,
    get_payment_provider_failovers_updated_since,
    get_payment_provider_failovers_with_active_configurations,
    get_payment_provider_failovers_with_disabled_configurations,
    get_payment_provider_failovers_with_retry_attempts,
    get_recent_payment_provider_failovers,
    payment_provider_failover_exists,
)
from core.finance.payment_providers.tests.factories.payment_provider_failover_factory import (
    PaymentProviderFailoverFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def primary_configuration():
    return PaymentProviderRoutingConfigurationFactory()


@pytest.fixture
def fallback_configuration():
    return PaymentProviderRoutingConfigurationFactory()


def create_failover(
    *,
    routing_configuration=None,
    fallback_configuration=None,
    priority=100,
    failure_type=PaymentProviderFailover.FailureType.ANY,
    is_enabled=True,
    max_retry_attempts=1,
    reason="",
    conditions=None,
    metadata=None,
):
    kwargs = {
        "priority": priority,
        "failure_type": failure_type,
        "is_enabled": is_enabled,
        "max_retry_attempts": max_retry_attempts,
        "reason": reason,
    }

    if routing_configuration is not None:
        kwargs["routing_configuration"] = routing_configuration

    if fallback_configuration is not None:
        kwargs["fallback_configuration"] = fallback_configuration

    if conditions is not None:
        kwargs["conditions"] = conditions

    if metadata is not None:
        kwargs["metadata"] = metadata

    return PaymentProviderFailoverFactory(**kwargs)


class TestGetPaymentProviderFailoverQueryset:
    def test_returns_all_failovers(self):
        first = PaymentProviderFailoverFactory()
        second = PaymentProviderFailoverFactory()

        queryset = get_payment_provider_failover_queryset()

        assert queryset.count() == 2
        assert set(queryset.values_list("id", flat=True)) == {
            first.id,
            second.id,
        }

    def test_selects_related_configurations_and_providers(self):
        failover = PaymentProviderFailoverFactory()

        queryset = get_payment_provider_failover_queryset().filter(
            pk=failover.pk
        )

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(2):
                result = queryset.get()
                result.routing_configuration.provider.name
                result.fallback_configuration.provider.name

    def test_related_objects_are_available_without_additional_queries(self):
        failover = PaymentProviderFailoverFactory()

        queryset = get_payment_provider_failover_queryset().filter(
            pk=failover.pk
        )

        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        with CaptureQueriesContext(connection) as captured:
            result = queryset.get()
            primary_name = result.routing_configuration.provider.name
            fallback_name = result.fallback_configuration.provider.name

        assert primary_name
        assert fallback_name
        assert len(captured) == 1


class TestFilterPaymentProviderFailovers:
    def test_returns_all_records_without_filters(self):
        first = PaymentProviderFailoverFactory()
        second = PaymentProviderFailoverFactory()

        queryset = filter_payment_provider_failovers()

        assert set(queryset.values_list("id", flat=True)) == {
            first.id,
            second.id,
        }

    def test_filters_by_primary_routing_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        other_primary = PaymentProviderRoutingConfigurationFactory()

        matching = create_failover(routing_configuration=primary)
        create_failover(routing_configuration=other_primary)

        queryset = filter_payment_provider_failovers(
            routing_configuration_id=primary.pk
        )

        assert list(queryset) == [matching]

    def test_filters_by_fallback_configuration(self):
        fallback = PaymentProviderRoutingConfigurationFactory()
        other_fallback = PaymentProviderRoutingConfigurationFactory()

        matching = create_failover(fallback_configuration=fallback)
        create_failover(fallback_configuration=other_fallback)

        queryset = filter_payment_provider_failovers(
            fallback_configuration_id=fallback.pk
        )

        assert list(queryset) == [matching]

    def test_filters_by_primary_provider(self):
        failover = PaymentProviderFailoverFactory()
        provider_id = failover.routing_configuration.provider_id

        create_failover()

        queryset = filter_payment_provider_failovers(
            provider_id=provider_id
        )

        assert list(queryset) == [failover]

    def test_filters_by_fallback_provider(self):
        failover = PaymentProviderFailoverFactory()
        provider_id = failover.fallback_configuration.provider_id

        create_failover()

        queryset = filter_payment_provider_failovers(
            fallback_provider_id=provider_id
        )

        assert list(queryset) == [failover]

    def test_filters_by_environment(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        test_primary = PaymentProviderRoutingConfigurationFactory(
            environment="TEST"
        )

        live_failover = create_failover(
            routing_configuration=primary
        )
        create_failover(routing_configuration=test_primary)

        queryset = filter_payment_provider_failovers(
            environment="LIVE"
        )

        assert list(queryset) == [live_failover]

    def test_filters_by_failure_type(self):
        timeout = PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )
        PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT
        )

        queryset = filter_payment_provider_failovers(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )

        assert list(queryset) == [timeout]

    @pytest.mark.parametrize("enabled", [True, False])
    def test_filters_by_enabled_state(self, enabled):
        matching = PaymentProviderFailoverFactory(is_enabled=enabled)
        PaymentProviderFailoverFactory(is_enabled=not enabled)

        queryset = filter_payment_provider_failovers(
            is_enabled=enabled
        )

        assert list(queryset) == [matching]

    def test_filters_by_priority_range(self):
        low = PaymentProviderFailoverFactory(priority=10)
        PaymentProviderFailoverFactory(priority=50)
        high = PaymentProviderFailoverFactory(priority=100)

        queryset = filter_payment_provider_failovers(
            min_priority=10,
            max_priority=50,
        )

        assert set(queryset) == {low, queryset.get(pk=low.pk), queryset.get(pk=low.pk)} or (
            set(queryset) == {low, *PaymentProviderFailover.objects.filter(
                priority=50
            )}
        )
        assert high not in queryset

    def test_filters_by_created_after(self):
        old = PaymentProviderFailoverFactory()
        boundary = timezone.now()
        new = PaymentProviderFailoverFactory()

        PaymentProviderFailover.objects.filter(pk=old.pk).update(
            created_at=boundary - timedelta(days=2)
        )
        PaymentProviderFailover.objects.filter(pk=new.pk).update(
            created_at=boundary + timedelta(seconds=1)
        )

        queryset = filter_payment_provider_failovers(
            created_after=boundary
        )

        assert list(queryset) == [new]

    def test_filters_by_created_before(self):
        old = PaymentProviderFailoverFactory()
        boundary = timezone.now()
        new = PaymentProviderFailoverFactory()

        PaymentProviderFailover.objects.filter(pk=old.pk).update(
            created_at=boundary - timedelta(seconds=1)
        )
        PaymentProviderFailover.objects.filter(pk=new.pk).update(
            created_at=boundary + timedelta(days=2)
        )

        queryset = filter_payment_provider_failovers(
            created_before=boundary
        )

        assert list(queryset) == [old]

    def test_search_matches_reason(self):
        matching = PaymentProviderFailoverFactory(
            reason="Temporary network interruption"
        )
        PaymentProviderFailoverFactory(reason="Other issue")

        queryset = filter_payment_provider_failovers(
            search="network"
        )

        assert list(queryset) == [matching]

    def test_search_matches_primary_provider_name(self):
        failover = PaymentProviderFailoverFactory()
        provider_name = failover.routing_configuration.provider.name

        queryset = filter_payment_provider_failovers(
            search=provider_name
        )

        assert failover in queryset

    def test_search_matches_fallback_provider_name(self):
        failover = PaymentProviderFailoverFactory()
        provider_name = failover.fallback_configuration.provider.name

        queryset = filter_payment_provider_failovers(
            search=provider_name
        )

        assert failover in queryset

    def test_accepts_an_existing_queryset(self):
        matching = PaymentProviderFailoverFactory(priority=10)
        PaymentProviderFailoverFactory(priority=100)

        base_queryset = PaymentProviderFailover.objects.filter(
            priority__lte=10
        )
        queryset = filter_payment_provider_failovers(
            queryset=base_queryset,
            is_enabled=True,
        )

        assert list(queryset) == [matching]

    def test_combines_multiple_filters(self):
        primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        matching = create_failover(
            routing_configuration=primary,
            priority=20,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=True,
            reason="Gateway timeout",
        )
        create_failover(
            routing_configuration=primary,
            priority=20,
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
            is_enabled=True,
            reason="Rate limit",
        )

        queryset = filter_payment_provider_failovers(
            routing_configuration_id=primary.pk,
            environment="LIVE",
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=True,
            min_priority=10,
            max_priority=30,
            search="gateway",
        )

        assert list(queryset) == [matching]


class TestGetPaymentProviderFailovers:
    def test_returns_filtered_failovers(self):
        matching = PaymentProviderFailoverFactory(priority=10)
        PaymentProviderFailoverFactory(priority=100)

        queryset = get_payment_provider_failovers(
            min_priority=10,
            max_priority=10,
        )

        assert list(queryset) == [matching]

    def test_applies_custom_ordering(self):
        high_precedence = PaymentProviderFailoverFactory(priority=10)
        low_precedence = PaymentProviderFailoverFactory(priority=100)

        queryset = get_payment_provider_failovers(
            ordering=("priority",)
        )

        assert list(queryset) == [high_precedence, low_precedence]

    def test_preserves_model_default_ordering_when_ordering_is_none(self):
        first = PaymentProviderFailoverFactory(priority=10)
        second = PaymentProviderFailoverFactory(priority=100)

        queryset = get_payment_provider_failovers(ordering=None)

        assert list(queryset) == [first, second]


class TestGetPaymentProviderFailoverById:
    def test_returns_existing_failover(self):
        failover = PaymentProviderFailoverFactory()

        result = get_payment_provider_failover_by_id(failover.pk)

        assert result == failover

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_failover_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None


class TestConfigurationSelectors:
    def test_gets_routes_for_primary_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(routing_configuration=primary)
        create_failover()

        queryset = get_payment_provider_failovers_for_configuration(
            primary.pk
        )

        assert list(queryset) == [matching]

    def test_filters_primary_configuration_routes_by_enabled_state(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        enabled = create_failover(
            routing_configuration=primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_for_configuration(
            primary.pk,
            is_enabled=True,
        )

        assert list(queryset) == [enabled]

    def test_primary_configuration_includes_any_failure_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_failure = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
        )

        queryset = get_payment_provider_failovers_for_configuration(
            primary.pk,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert set(queryset) == {exact, any_failure}

    def test_gets_routes_for_fallback_configuration(self):
        fallback = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(fallback_configuration=fallback)
        create_failover()

        queryset = get_payment_provider_failovers_for_fallback_configuration(
            fallback.pk
        )

        assert list(queryset) == [matching]

    def test_filters_fallback_routes_by_enabled_state(self):
        fallback = PaymentProviderRoutingConfigurationFactory()
        enabled = create_failover(
            fallback_configuration=fallback,
            is_enabled=True,
        )
        create_failover(
            fallback_configuration=fallback,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_for_fallback_configuration(
            fallback.pk,
            is_enabled=True,
        )

        assert list(queryset) == [enabled]

    def test_gets_routes_for_provider_as_primary(self):
        failover = PaymentProviderFailoverFactory()
        provider_id = failover.routing_configuration.provider_id
        create_failover()

        queryset = get_payment_provider_failovers_for_provider(
            provider_id,
            as_primary=True,
            as_fallback=False,
        )

        assert list(queryset) == [failover]

    def test_gets_routes_for_provider_as_fallback(self):
        failover = PaymentProviderFailoverFactory()
        provider_id = failover.fallback_configuration.provider_id
        create_failover()

        queryset = get_payment_provider_failovers_for_provider(
            provider_id,
            as_primary=False,
            as_fallback=True,
        )

        assert list(queryset) == [failover]

    def test_gets_routes_for_provider_in_either_role(self):
        primary_role = PaymentProviderFailoverFactory()
        fallback_role = PaymentProviderFailoverFactory()
        provider_id = primary_role.routing_configuration.provider_id

        fallback_role.fallback_configuration.provider_id = provider_id
        fallback_role.fallback_configuration.save(update_fields=["provider"])

        queryset = get_payment_provider_failovers_for_provider(
            provider_id,
            as_primary=True,
            as_fallback=True,
        )

        assert primary_role in queryset
        assert fallback_role in queryset

    def test_returns_empty_queryset_when_provider_roles_are_disabled(self):
        failover = PaymentProviderFailoverFactory()

        queryset = get_payment_provider_failovers_for_provider(
            failover.routing_configuration.provider_id,
            as_primary=False,
            as_fallback=False,
        )

        assert not queryset.exists()

    def test_filters_provider_routes_by_enabled_state(self):
        failover = PaymentProviderFailoverFactory(is_enabled=True)
        provider_id = failover.routing_configuration.provider_id
        PaymentProviderFailoverFactory(
            routing_configuration=failover.routing_configuration,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_for_provider(
            provider_id,
            is_enabled=True,
        )

        assert list(queryset) == [failover]


class TestEnabledAndDisabledSelectors:
    def test_gets_enabled_failovers(self):
        enabled = PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=False)

        assert list(get_enabled_payment_provider_failovers()) == [enabled]

    def test_gets_enabled_failovers_for_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(
            routing_configuration=primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )

        queryset = get_enabled_payment_provider_failovers(
            routing_configuration_id=primary.pk
        )

        assert list(queryset) == [matching]

    def test_enabled_failovers_include_any_failure_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_failure = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
        )

        queryset = get_enabled_payment_provider_failovers(
            routing_configuration_id=primary.pk,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert set(queryset) == {exact, any_failure}

    def test_gets_disabled_failovers(self):
        disabled = PaymentProviderFailoverFactory(is_enabled=False)
        PaymentProviderFailoverFactory(is_enabled=True)

        assert list(get_disabled_payment_provider_failovers()) == [disabled]

    def test_filters_disabled_failovers_by_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )
        create_failover(is_enabled=False)

        queryset = get_disabled_payment_provider_failovers(
            routing_configuration_id=primary.pk
        )

        assert list(queryset) == [matching]


class TestFailureTypeSelectors:
    def test_gets_exact_failure_type_and_any_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_failure = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
        )

        queryset = get_payment_provider_failovers_for_failure_type(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
        )

        assert set(queryset) == {exact, any_failure}

    def test_can_exclude_any_failure_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        queryset = get_payment_provider_failovers_for_failure_type(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
            include_any=False,
        )

        assert list(queryset) == [exact]

    def test_can_include_disabled_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        disabled = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_for_failure_type(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
            enabled_only=False,
        )

        assert list(queryset) == [disabled]

    def test_enabled_only_excludes_disabled_routes(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_for_failure_type(
            PaymentProviderFailover.FailureType.TIMEOUT,
            routing_configuration_id=primary.pk,
            enabled_only=True,
        )

        assert not queryset.exists()

    def test_gets_ordered_routes_for_failure(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact_high = create_failover(
            routing_configuration=primary,
            priority=10,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        exact_low = create_failover(
            routing_configuration=primary,
            priority=50,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_route = create_failover(
            routing_configuration=primary,
            priority=1,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        queryset = get_ordered_payment_provider_failovers_for_failure(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert list(queryset) == [any_route, exact_high, exact_low]

    def test_highest_precedence_prefers_exact_failure_match(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        any_route = create_failover(
            routing_configuration=primary,
            priority=1,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )
        exact_route = create_failover(
            routing_configuration=primary,
            priority=100,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )

        result = get_highest_precedence_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result == exact_route
        assert result != any_route

    def test_highest_precedence_falls_back_to_any_route(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        any_route = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        result = get_highest_precedence_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result == any_route

    def test_highest_precedence_ignores_disabled_exact_route(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=False,
        )
        any_route = create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.ANY,
            is_enabled=True,
        )

        result = get_highest_precedence_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result == any_route

    def test_returns_none_when_no_matching_route_exists(self):
        primary = PaymentProviderRoutingConfigurationFactory()

        result = get_highest_precedence_payment_provider_failover(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
        )

        assert result is None

    def test_gets_failover_by_zero_based_precedence(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        exact_first = create_failover(
            routing_configuration=primary,
            priority=10,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        exact_second = create_failover(
            routing_configuration=primary,
            priority=20,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        any_route = create_failover(
            routing_configuration=primary,
            priority=1,
            failure_type=PaymentProviderFailover.FailureType.ANY,
        )

        assert get_payment_provider_failover_by_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            0,
        ) == exact_first

        assert get_payment_provider_failover_by_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            1,
        ) == exact_second

        assert get_payment_provider_failover_by_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            2,
        ) == any_route

    def test_negative_precedence_returns_none(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(routing_configuration=primary)

        result = get_payment_provider_failover_by_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            -1,
        )

        assert result is None

    def test_out_of_range_precedence_returns_none(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(routing_configuration=primary)

        result = get_payment_provider_failover_by_precedence(
            primary.pk,
            PaymentProviderFailover.FailureType.TIMEOUT,
            10,
        )

        assert result is None


class TestConfigurationHealthSelectors:
    def test_gets_enabled_routes_requiring_attention(self):
        disabled_primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        matching = create_failover(
            routing_configuration=disabled_primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=disabled_primary,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_requiring_attention()

        assert list(queryset) == [matching]

    def test_attention_includes_disabled_fallback_configuration(self):
        disabled_fallback = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        matching = create_failover(
            fallback_configuration=disabled_fallback,
            is_enabled=True,
        )

        queryset = get_payment_provider_failovers_requiring_attention()

        assert list(queryset) == [matching]

    def test_gets_routes_with_disabled_configurations(self):
        disabled_primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        disabled_fallback = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )

        primary_route = create_failover(
            routing_configuration=disabled_primary
        )
        fallback_route = create_failover(
            fallback_configuration=disabled_fallback
        )
        active_route = PaymentProviderFailoverFactory()

        queryset = get_payment_provider_failovers_with_disabled_configurations()

        assert set(queryset) == {primary_route, fallback_route}
        assert active_route not in queryset

    def test_gets_routes_with_both_configurations_enabled(self):
        active_route = PaymentProviderFailoverFactory()
        disabled_primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        disabled_route = create_failover(
            routing_configuration=disabled_primary
        )

        queryset = get_payment_provider_failovers_with_active_configurations()

        assert list(queryset) == [active_route]
        assert disabled_route not in queryset

    def test_gets_routes_needing_review(self):
        disabled_primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        old_route = create_failover(
            routing_configuration=disabled_primary,
            is_enabled=True,
        )
        recent_route = create_failover(
            routing_configuration=disabled_primary,
            is_enabled=True,
        )

        cutoff = timezone.now()
        PaymentProviderFailover.objects.filter(pk=old_route.pk).update(
            created_at=cutoff - timedelta(days=5)
        )
        PaymentProviderFailover.objects.filter(pk=recent_route.pk).update(
            created_at=cutoff - timedelta(days=1)
        )

        queryset = get_payment_provider_failovers_needing_review(
            older_than=cutoff - timedelta(days=3)
        )

        assert list(queryset) == [old_route]

    def test_review_selector_without_cutoff_returns_all_attention_routes(self):
        disabled_primary = PaymentProviderRoutingConfigurationFactory(
            is_enabled=False
        )
        matching = create_failover(
            routing_configuration=disabled_primary,
            is_enabled=True,
        )

        queryset = get_payment_provider_failovers_needing_review()

        assert list(queryset) == [matching]


class TestEnvironmentAndRetrySelectors:
    def test_filters_by_environment(self):
        live_primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        test_primary = PaymentProviderRoutingConfigurationFactory(
            environment="TEST"
        )
        live_route = create_failover(
            routing_configuration=live_primary
        )
        create_failover(routing_configuration=test_primary)

        queryset = get_payment_provider_failovers_by_environment("LIVE")

        assert list(queryset) == [live_route]

    def test_filters_environment_by_enabled_state(self):
        live_primary = PaymentProviderRoutingConfigurationFactory(
            environment="LIVE"
        )
        enabled = create_failover(
            routing_configuration=live_primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=live_primary,
            is_enabled=False,
        )

        queryset = get_payment_provider_failovers_by_environment(
            "LIVE",
            is_enabled=True,
        )

        assert list(queryset) == [enabled]

    def test_filters_by_minimum_retry_attempts(self):
        matching = PaymentProviderFailoverFactory(
            max_retry_attempts=3
        )
        PaymentProviderFailoverFactory(max_retry_attempts=1)

        queryset = get_payment_provider_failovers_with_retry_attempts(
            min_attempts=2
        )

        assert list(queryset) == [matching]

    def test_filters_by_maximum_retry_attempts(self):
        matching = PaymentProviderFailoverFactory(
            max_retry_attempts=2
        )
        PaymentProviderFailoverFactory(max_retry_attempts=4)

        queryset = get_payment_provider_failovers_with_retry_attempts(
            max_attempts=2
        )

        assert list(queryset) == [matching]

    def test_filters_by_retry_attempt_range(self):
        matching = PaymentProviderFailoverFactory(
            max_retry_attempts=3
        )
        PaymentProviderFailoverFactory(max_retry_attempts=1)
        PaymentProviderFailoverFactory(max_retry_attempts=5)

        queryset = get_payment_provider_failovers_with_retry_attempts(
            min_attempts=2,
            max_attempts=4,
        )

        assert list(queryset) == [matching]


class TestDateAndRecentSelectors:
    def test_gets_failovers_created_between_inclusive_boundaries(self):
        start = timezone.now()
        end = start + timedelta(days=2)

        before = PaymentProviderFailoverFactory()
        inside_start = PaymentProviderFailoverFactory()
        inside_end = PaymentProviderFailoverFactory()
        after = PaymentProviderFailoverFactory()

        PaymentProviderFailover.objects.filter(pk=before.pk).update(
            created_at=start - timedelta(seconds=1)
        )
        PaymentProviderFailover.objects.filter(pk=inside_start.pk).update(
            created_at=start
        )
        PaymentProviderFailover.objects.filter(pk=inside_end.pk).update(
            created_at=end
        )
        PaymentProviderFailover.objects.filter(pk=after.pk).update(
            created_at=end + timedelta(seconds=1)
        )

        queryset = get_payment_provider_failovers_created_between(
            start,
            end,
        )

        assert set(queryset) == {inside_start, inside_end}

    def test_gets_failovers_updated_since(self):
        boundary = timezone.now()
        old = PaymentProviderFailoverFactory()
        recent = PaymentProviderFailoverFactory()

        PaymentProviderFailover.objects.filter(pk=old.pk).update(
            updated_at=boundary - timedelta(days=1)
        )
        PaymentProviderFailover.objects.filter(pk=recent.pk).update(
            updated_at=boundary + timedelta(seconds=1)
        )

        queryset = get_payment_provider_failovers_updated_since(boundary)

        assert list(queryset) == [recent]

    def test_gets_recent_failovers_with_default_limit(self):
        failovers = [
            PaymentProviderFailoverFactory()
            for _ in range(12)
        ]

        queryset = get_recent_payment_provider_failovers()

        assert queryset.count() == 10
        assert set(queryset).issubset(set(failovers))

    def test_recent_failovers_respects_limit(self):
        failovers = [
            PaymentProviderFailoverFactory()
            for _ in range(5)
        ]

        queryset = get_recent_payment_provider_failovers(limit=3)

        assert queryset.count() == 3
        assert set(queryset).issubset(set(failovers))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_non_positive_recent_limit_returns_empty_queryset(self, limit):
        PaymentProviderFailoverFactory()

        queryset = get_recent_payment_provider_failovers(limit=limit)

        assert not queryset.exists()


class TestCountAndAggregationSelectors:
    def test_counts_all_failovers(self):
        PaymentProviderFailoverFactory()
        PaymentProviderFailoverFactory()

        assert get_payment_provider_failover_count() == 2

    def test_counts_by_primary_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(routing_configuration=primary)
        create_failover(routing_configuration=primary)
        create_failover()

        assert get_payment_provider_failover_count(
            routing_configuration_id=primary.pk
        ) == 2

    def test_counts_by_fallback_configuration(self):
        fallback = PaymentProviderRoutingConfigurationFactory()
        create_failover(fallback_configuration=fallback)
        create_failover(fallback_configuration=fallback)
        create_failover()

        assert get_payment_provider_failover_count(
            fallback_configuration_id=fallback.pk
        ) == 2

    def test_counts_by_enabled_state(self):
        PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=False)

        assert get_payment_provider_failover_count(
            is_enabled=True
        ) == 2

    def test_counts_by_failure_type(self):
        PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )
        PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )
        PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT
        )

        assert get_payment_provider_failover_count(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        ) == 2

    def test_groups_counts_by_failure_type(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT,
        )

        results = {
            row["failure_type"]: row["total"]
            for row in get_payment_provider_failover_counts_by_failure_type(
                routing_configuration_id=primary.pk
            )
        }

        assert results == {
            PaymentProviderFailover.FailureType.RATE_LIMIT: 1,
            PaymentProviderFailover.FailureType.TIMEOUT: 2,
        }

    def test_failure_type_counts_can_include_enabled_routes_only(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT,
            is_enabled=False,
        )

        results = list(
            get_payment_provider_failover_counts_by_failure_type(
                routing_configuration_id=primary.pk,
                enabled_only=True,
            )
        )

        assert results == [
            {
                "failure_type": PaymentProviderFailover.FailureType.TIMEOUT,
                "total": 1,
            }
        ]

    def test_groups_counts_by_primary_configuration(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(routing_configuration=primary)
        create_failover(routing_configuration=primary)

        results = list(
            get_payment_provider_failover_counts_by_configuration()
        )

        assert len(results) == 1
        assert results[0]["routing_configuration_id"] == primary.pk
        assert results[0]["routing_configuration__provider_id"] == (
            primary.provider_id
        )
        assert results[0]["total"] == 2

    def test_configuration_counts_can_include_enabled_routes_only(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )

        results = list(
            get_payment_provider_failover_counts_by_configuration(
                enabled_only=True
            )
        )

        assert len(results) == 1
        assert results[0]["total"] == 1

    def test_gets_priority_range(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(routing_configuration=primary, priority=10)
        create_failover(routing_configuration=primary, priority=50)
        create_failover(routing_configuration=primary, priority=100)

        result = get_payment_provider_failover_priority_range(
            routing_configuration_id=primary.pk
        )

        assert result == {
            "minimum_priority": 10,
            "maximum_priority": 100,
        }

    def test_priority_range_can_include_enabled_routes_only(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            priority=10,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            priority=100,
            is_enabled=False,
        )

        result = get_payment_provider_failover_priority_range(
            routing_configuration_id=primary.pk,
            enabled_only=True,
        )

        assert result == {
            "minimum_priority": 10,
            "maximum_priority": 10,
        }

    def test_empty_priority_range_returns_none_values(self):
        result = get_payment_provider_failover_priority_range()

        assert result == {
            "minimum_priority": None,
            "maximum_priority": None,
        }

    def test_statistics_returns_expected_aggregates(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        create_failover(
            routing_configuration=primary,
            priority=10,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            priority=20,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            priority=30,
            is_enabled=False,
        )

        result = get_payment_provider_failover_statistics(
            routing_configuration_id=primary.pk
        )

        assert result["total"] == 3
        assert result["enabled"] == 2
        assert result["disabled"] == 1
        assert result["minimum_priority"] == 10
        assert result["maximum_priority"] == 30
        assert result["average_priority"] == 20


class TestExistenceAndProjectionSelectors:
    def test_exists_returns_true_for_matching_route(self):
        failover = PaymentProviderFailoverFactory()

        assert payment_provider_failover_exists(
            routing_configuration_id=failover.routing_configuration_id,
            fallback_configuration_id=failover.fallback_configuration_id,
        )

    def test_exists_returns_false_for_non_matching_route(self):
        assert not payment_provider_failover_exists(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )

    def test_exists_filters_by_failure_type(self):
        failover = PaymentProviderFailoverFactory(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )

        assert payment_provider_failover_exists(
            failure_type=PaymentProviderFailover.FailureType.TIMEOUT
        )
        assert not payment_provider_failover_exists(
            failure_type=PaymentProviderFailover.FailureType.RATE_LIMIT
        )

    def test_exists_filters_by_enabled_state(self):
        PaymentProviderFailoverFactory(is_enabled=True)
        PaymentProviderFailoverFactory(is_enabled=False)

        assert payment_provider_failover_exists(is_enabled=True)
        assert payment_provider_failover_exists(is_enabled=False)

    def test_gets_failover_ids(self):
        first = PaymentProviderFailoverFactory()
        second = PaymentProviderFailoverFactory()

        result = get_payment_provider_failover_ids()

        assert set(result) == {first.pk, second.pk}

    def test_failover_ids_can_be_filtered(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(
            routing_configuration=primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )

        result = get_payment_provider_failover_ids(
            routing_configuration_id=primary.pk,
            is_enabled=True,
        )

        assert list(result) == [matching.pk]

    def test_gets_selected_field_values(self):
        failover = PaymentProviderFailoverFactory(
            priority=25,
            reason="Fallback route",
        )

        result = get_payment_provider_failover_values(
            fields=("id", "priority", "reason")
        )

        assert list(result) == [
            {
                "id": failover.pk,
                "priority": 25,
                "reason": "Fallback route",
            }
        ]

    def test_selected_values_can_be_filtered(self):
        primary = PaymentProviderRoutingConfigurationFactory()
        matching = create_failover(
            routing_configuration=primary,
            is_enabled=True,
        )
        create_failover(
            routing_configuration=primary,
            is_enabled=False,
        )

        result = get_payment_provider_failover_values(
            fields=("id", "is_enabled"),
            routing_configuration_id=primary.pk,
            is_enabled=True,
        )

        assert list(result) == [
            {
                "id": matching.pk,
                "is_enabled": True,
            }
        ]


class TestSelectorQueryBehavior:
    def test_filtering_does_not_modify_the_original_queryset(self):
        first = PaymentProviderFailoverFactory(is_enabled=True)
        second = PaymentProviderFailoverFactory(is_enabled=False)

        original = get_payment_provider_failover_queryset()
        filtered = filter_payment_provider_failovers(
            queryset=original,
            is_enabled=True,
        )

        assert set(original) == {first, second}
        assert list(filtered) == [first]

    def test_related_provider_access_uses_eager_loading(self):
        failover = PaymentProviderFailoverFactory()

        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as captured:
            result = get_payment_provider_failover_queryset().get(
                pk=failover.pk
            )
            result.routing_configuration.provider.name
            result.fallback_configuration.provider.name

        assert len(captured) == 1

    def test_empty_database_returns_empty_querysets_and_zero_counts(self):
        assert not get_payment_provider_failover_queryset().exists()
        assert not get_enabled_payment_provider_failovers().exists()
        assert not get_disabled_payment_provider_failovers().exists()
        assert get_payment_provider_failover_count() == 0
        assert not payment_provider_failover_exists()