from datetime import timedelta
from unittest.mock import patch

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_priority import (
    PaymentProviderPriority,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_priority_selector import (
    filter_payment_provider_priorities,
    get_disabled_payment_provider_priorities,
    get_effective_payment_provider_priorities,
    get_enabled_payment_provider_priorities,
    get_expired_payment_provider_priorities,
    get_highest_priority_payment_provider_override,
    get_lowest_priority_payment_provider_override,
    get_payment_provider_priorities,
    get_payment_provider_priorities_by_priority_range,
    get_payment_provider_priorities_for_configuration,
    get_payment_provider_priorities_for_provider,
    get_payment_provider_priorities_for_rule,
    get_payment_provider_priorities_requiring_attention,
    get_payment_provider_priority_by_configuration_and_rule,
    get_payment_provider_priority_by_id,
    get_payment_provider_priority_count,
    get_payment_provider_priority_ids,
    get_payment_provider_priority_metadata_value,
    get_payment_provider_priority_queryset,
    get_payment_provider_priority_statistics,
    get_payment_provider_priority_values,
    get_upcoming_payment_provider_priorities,
    payment_provider_priority_exists,
)
from core.finance.payment_providers.tests.factories.provider_configuration.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)
from core.finance.payment_providers.tests.factories.provider_routing.payment_provider_priority_factory import (
    PaymentProviderPriorityFactory,
    PaymentProviderRoutingRuleFactory,
)


pytestmark = pytest.mark.django_db


def create_priority(
    *,
    routing_configuration=None,
    routing_rule=None,
    priority=100,
    is_enabled=True,
    effective_from=None,
    effective_until=None,
    reason="",
    metadata=None,
):
    routing_configuration = (
        routing_configuration
        or PaymentProviderRoutingConfigurationFactory()
    )

    routing_rule = routing_rule or PaymentProviderRoutingRuleFactory(
        routing_configuration=routing_configuration
    )

    return PaymentProviderPriorityFactory(
        routing_configuration=routing_configuration,
        routing_rule=routing_rule,
        priority=priority,
        is_enabled=is_enabled,
        effective_from=effective_from,
        effective_until=effective_until,
        reason=reason,
        metadata=metadata if metadata is not None else {},
    )


class TestGetPaymentProviderPriorityQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_priority_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderPriority

    def test_selects_related_objects(self):
        priority = create_priority()

        queryset = get_payment_provider_priority_queryset().filter(
            pk=priority.pk
        )

        with pytest.raises(AssertionError):
            with self.assert_num_queries(0):
                list(queryset)

    def test_related_objects_are_available(self):
        priority = create_priority()

        result = get_payment_provider_priority_queryset().get(pk=priority.pk)

        assert result.routing_configuration.pk == priority.routing_configuration_id
        assert result.routing_configuration.provider.pk == (
            priority.routing_configuration.provider_id
        )
        assert result.routing_rule.pk == priority.routing_rule_id


class TestFilterPaymentProviderPriorities:
    def test_returns_all_records_without_filters(self):
        first = create_priority()
        second = create_priority()

        results = filter_payment_provider_priorities()

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_accepts_an_existing_queryset(self):
        first = create_priority()
        second = create_priority()

        queryset = PaymentProviderPriority.objects.filter(pk=first.pk)

        results = filter_payment_provider_priorities(queryset)

        assert list(results) == [first]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filters_by_routing_configuration(self):
        first = create_priority()
        second = create_priority()

        results = filter_payment_provider_priorities(
            routing_configuration_id=first.routing_configuration_id
        )

        assert list(results) == [first]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filters_by_routing_rule(self):
        first = create_priority()
        second = create_priority()

        results = filter_payment_provider_priorities(
            routing_rule_id=first.routing_rule_id
        )

        assert list(results) == [first]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filters_by_provider(self):
        first = create_priority()
        second = create_priority()

        results = filter_payment_provider_priorities(
            provider_id=first.routing_configuration.provider_id
        )

        assert list(results) == [first]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filters_by_environment(self):
        test_configuration = PaymentProviderRoutingConfigurationFactory(
            test_environment=True
        )
        live_configuration = PaymentProviderRoutingConfigurationFactory(
            live_environment=True
        )
        test_priority = create_priority(
            routing_configuration=test_configuration
        )
        create_priority(routing_configuration=live_configuration)

        results = filter_payment_provider_priorities(
            environment=test_configuration.environment
        )

        assert list(results) == [test_priority]

    def test_filters_by_routing_strategy(self):
        weighted_configuration = PaymentProviderRoutingConfigurationFactory(
            weighted=True
        )
        priority_configuration = PaymentProviderRoutingConfigurationFactory()

        weighted_priority = create_priority(
            routing_configuration=weighted_configuration
        )
        create_priority(routing_configuration=priority_configuration)

        results = filter_payment_provider_priorities(
            routing_strategy=weighted_configuration.routing_strategy
        )

        assert list(results) == [weighted_priority]

    @pytest.mark.parametrize("enabled", [True, False])
    def test_filters_by_enabled_state(self, enabled):
        matching = create_priority(is_enabled=enabled)
        create_priority(is_enabled=not enabled)

        results = filter_payment_provider_priorities(is_enabled=enabled)

        assert list(results) == [matching]

    def test_filters_by_exact_priority(self):
        matching = create_priority(priority=25)
        create_priority(priority=100)

        results = filter_payment_provider_priorities(priority=25)

        assert list(results) == [matching]

    def test_filters_by_minimum_priority(self):
        matching = create_priority(priority=100)
        create_priority(priority=50)

        results = filter_payment_provider_priorities(min_priority=75)

        assert list(results) == [matching]

    def test_filters_by_maximum_priority(self):
        matching = create_priority(priority=50)
        create_priority(priority=100)

        results = filter_payment_provider_priorities(max_priority=75)

        assert list(results) == [matching]

    def test_filters_by_priority_range(self):
        first = create_priority(priority=20)
        second = create_priority(priority=50)
        create_priority(priority=80)

        results = filter_payment_provider_priorities(
            min_priority=20,
            max_priority=50,
        )

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_filters_by_effective_time(self):
        now = timezone.now()
        effective = create_priority(
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))
        create_priority(effective_until=now - timedelta(hours=1))

        results = filter_payment_provider_priorities(effective_at=now)

        assert list(results) == [effective]

    def test_effective_time_includes_unbounded_periods(self):
        unbounded = create_priority()
        start_only = create_priority(
            effective_from=timezone.now() - timedelta(hours=1)
        )
        end_only = create_priority(
            effective_until=timezone.now() + timedelta(hours=1)
        )

        results = filter_payment_provider_priorities(
            effective_at=timezone.now()
        )

        assert set(results.values_list("pk", flat=True)) == {
            unbounded.pk,
            start_only.pk,
            end_only.pk,
        }

    def test_search_matches_reason(self):
        matching = create_priority(reason="Preferred provider for premium users")
        create_priority(reason="General routing preference")

        results = filter_payment_provider_priorities(search="premium")

        assert list(results) == [matching]

    def test_search_matches_routing_rule_name(self):
        matching = create_priority()
        matching.routing_rule.name = "Premium customer routing"
        matching.routing_rule.save()

        create_priority()

        results = filter_payment_provider_priorities(search="Premium customer")

        assert list(results) == [matching]

    def test_search_matches_provider_name(self):
        matching = create_priority()
        provider = matching.routing_configuration.provider
        provider.name = "Priority Search Provider"
        provider.save()

        create_priority()

        results = filter_payment_provider_priorities(
            search="Priority Search Provider"
        )

        assert list(results) == [matching]

    def test_search_is_case_insensitive(self):
        matching = create_priority(reason="Preferred Premium Provider")
        create_priority(reason="Standard provider")

        results = filter_payment_provider_priorities(search="premium")

        assert list(results) == [matching]

    def test_blank_search_does_not_filter_results(self):
        first = create_priority()
        second = create_priority()

        results = filter_payment_provider_priorities(search="   ")

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_filters_by_metadata_values(self):
        matching = create_priority(
            metadata={"channel": "mobile", "region": "west"}
        )
        create_priority(metadata={"channel": "web", "region": "west"})

        results = filter_payment_provider_priorities(
            metadata_filters={"channel": "mobile"}
        )

        assert list(results) == [matching]

    def test_applies_multiple_metadata_filters(self):
        matching = create_priority(
            metadata={"channel": "mobile", "region": "west"}
        )
        create_priority(
            metadata={"channel": "mobile", "region": "east"}
        )

        results = filter_payment_provider_priorities(
            metadata_filters={
                "channel": "mobile",
                "region": "west",
            }
        )

        assert list(results) == [matching]

    def test_empty_metadata_filters_do_not_filter_results(self):
        first = create_priority(metadata={"channel": "mobile"})
        second = create_priority(metadata={"channel": "web"})

        results = filter_payment_provider_priorities(metadata_filters={})

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_combines_multiple_filter_arguments(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            priority=20,
            is_enabled=True,
            reason="Preferred mobile route",
            metadata={"channel": "mobile"},
        )
        create_priority(
            routing_configuration=configuration,
            priority=20,
            is_enabled=False,
            reason="Preferred mobile route",
            metadata={"channel": "mobile"},
        )
        create_priority(
            priority=20,
            is_enabled=True,
            reason="Preferred mobile route",
            metadata={"channel": "mobile"},
        )

        results = filter_payment_provider_priorities(
            routing_configuration_id=configuration.pk,
            is_enabled=True,
            priority=20,
            search="mobile",
            metadata_filters={"channel": "mobile"},
        )

        assert list(results) == [matching]


class TestGetPaymentProviderPriorities:
    def test_returns_filtered_priorities(self):
        matching = create_priority(priority=20)
        create_priority(priority=100)

        results = get_payment_provider_priorities(priority=20)

        assert list(results) == [matching]

    def test_applies_custom_ordering(self):
        high_precedence = create_priority(priority=10)
        low_precedence = create_priority(priority=100)

        results = get_payment_provider_priorities(ordering=("-priority",))

        assert list(results) == [low_precedence, high_precedence]

    def test_preserves_default_model_ordering_without_custom_ordering(self):
        later_priority = create_priority(priority=100)
        earlier_priority = create_priority(priority=10)

        results = get_payment_provider_priorities()

        assert list(results) == [earlier_priority, later_priority]

    def test_accepts_multiple_ordering_fields(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        first = create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        second = create_priority(
            routing_configuration=configuration,
            priority=20,
        )

        results = get_payment_provider_priorities(
            routing_configuration_id=configuration.pk,
            ordering=("-priority", "created_at"),
        )

        assert list(results) == [second, first]


class TestPaymentProviderPriorityLookups:
    def test_get_by_id_returns_matching_instance(self):
        priority = create_priority()

        result = get_payment_provider_priority_by_id(priority.pk)

        assert result == priority

    def test_get_by_id_returns_none_when_missing(self):
        result = get_payment_provider_priority_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_configuration_and_rule_returns_matching_instance(self):
        priority = create_priority()

        result = get_payment_provider_priority_by_configuration_and_rule(
            priority.routing_configuration_id,
            priority.routing_rule_id,
        )

        assert result == priority

    def test_get_by_configuration_and_rule_returns_none_when_missing(self):
        priority = create_priority()

        result = get_payment_provider_priority_by_configuration_and_rule(
            priority.routing_configuration_id,
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_get_for_configuration_returns_all_matching_priorities(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        first = create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        second = create_priority(
            routing_configuration=configuration,
            priority=20,
        )
        create_priority()

        results = get_payment_provider_priorities_for_configuration(
            configuration.pk
        )

        assert list(results) == [first, second]

    @pytest.mark.parametrize("enabled", [True, False])
    def test_get_for_configuration_can_filter_enabled_state(self, enabled):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            is_enabled=enabled,
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=not enabled,
        )

        results = get_payment_provider_priorities_for_configuration(
            configuration.pk,
            is_enabled=enabled,
        )

        assert list(results) == [matching]

    def test_get_for_rule_returns_all_matching_priorities(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        first_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        second_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        first = create_priority(
            routing_configuration=configuration,
            routing_rule=first_rule,
            priority=10,
        )
        second = create_priority(
            routing_configuration=configuration,
            routing_rule=second_rule,
            priority=20,
        )
        create_priority()

        results = get_payment_provider_priorities_for_rule(first_rule.pk)

        assert list(results) == [first]

    @pytest.mark.parametrize("enabled", [True, False])
    def test_get_for_rule_can_filter_enabled_state(self, enabled):
        configuration = PaymentProviderRoutingConfigurationFactory()
        rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        matching = create_priority(
            routing_configuration=configuration,
            routing_rule=rule,
            is_enabled=enabled,
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=not enabled,
        )

        results = get_payment_provider_priorities_for_rule(
            rule.pk,
            is_enabled=enabled,
        )

        assert list(results) == [matching]

    def test_get_for_provider_returns_priorities_across_configurations(self):
        provider_configuration = PaymentProviderRoutingConfigurationFactory()
        provider = provider_configuration.provider

        first = create_priority(
            routing_configuration=provider_configuration,
            priority=20,
        )
        second_configuration = PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            test_environment=True,
        )
        second = create_priority(
            routing_configuration=second_configuration,
            priority=10,
        )
        create_priority()

        results = get_payment_provider_priorities_for_provider(provider.pk)

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_get_for_provider_filters_by_environment(self):
        configuration = PaymentProviderRoutingConfigurationFactory(
            test_environment=True
        )
        provider = configuration.provider
        matching = create_priority(routing_configuration=configuration)

        PaymentProviderRoutingConfigurationFactory(
            provider=provider,
            live_environment=True,
        )
        create_priority()

        results = get_payment_provider_priorities_for_provider(
            provider.pk,
            environment=configuration.environment,
        )

        assert list(results) == [matching]

    def test_get_for_provider_filters_by_enabled_state(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        provider = configuration.provider
        matching = create_priority(
            routing_configuration=configuration,
            is_enabled=False,
        )
        create_priority(
            routing_configuration=configuration,
            is_enabled=True,
        )

        results = get_payment_provider_priorities_for_provider(
            provider.pk,
            is_enabled=False,
        )

        assert list(results) == [matching]


class TestEnabledAndDisabledPaymentProviderPriorities:
    def test_get_enabled_priorities(self):
        enabled = create_priority(is_enabled=True)
        create_priority(is_enabled=False)

        results = get_enabled_payment_provider_priorities()

        assert list(results) == [enabled]

    def test_get_enabled_priorities_supports_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            is_enabled=True,
        )
        create_priority(is_enabled=True)

        results = get_enabled_payment_provider_priorities(
            routing_configuration_id=configuration.pk
        )

        assert list(results) == [matching]

    def test_get_enabled_priorities_supports_rule_filter(self):
        priority = create_priority()

        results = get_enabled_payment_provider_priorities(
            routing_rule_id=priority.routing_rule_id
        )

        assert list(results) == [priority]

    def test_get_enabled_priorities_supports_provider_filter(self):
        priority = create_priority()

        results = get_enabled_payment_provider_priorities(
            provider_id=priority.routing_configuration.provider_id
        )

        assert list(results) == [priority]

    def test_get_disabled_priorities(self):
        disabled = create_priority(is_enabled=False)
        create_priority(is_enabled=True)

        results = get_disabled_payment_provider_priorities()

        assert list(results) == [disabled]

    def test_get_disabled_priorities_supports_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            is_enabled=False,
        )
        create_priority(is_enabled=False)

        results = get_disabled_payment_provider_priorities(
            routing_configuration_id=configuration.pk
        )

        assert list(results) == [matching]

    def test_get_disabled_priorities_supports_rule_filter(self):
        priority = create_priority(is_enabled=False)

        results = get_disabled_payment_provider_priorities(
            routing_rule_id=priority.routing_rule_id
        )

        assert list(results) == [priority]

    def test_get_disabled_priorities_supports_provider_filter(self):
        priority = create_priority(is_enabled=False)

        results = get_disabled_payment_provider_priorities(
            provider_id=priority.routing_configuration.provider_id
        )

        assert list(results) == [priority]


class TestEffectiveUpcomingAndExpiredPaymentProviderPriorities:
    def test_get_effective_priorities_uses_current_time_by_default(self):
        now = timezone.now()
        effective = create_priority(
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))
        create_priority(effective_until=now - timedelta(hours=1))

        with patch(
            "core.finance.payment_providers.selectors.provider_routing."
            "payment_provider_priority_selector.timezone.now",
            return_value=now,
        ):
            results = get_effective_payment_provider_priorities()

        assert list(results) == [effective]

    def test_get_effective_priorities_accepts_explicit_time(self):
        now = timezone.now()
        effective = create_priority(
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))

        results = get_effective_payment_provider_priorities(at=now)

        assert list(results) == [effective]

    def test_get_effective_priorities_excludes_disabled_records(self):
        now = timezone.now()
        create_priority(
            is_enabled=False,
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )

        results = get_effective_payment_provider_priorities(at=now)

        assert results.count() == 0

    def test_get_effective_priorities_supports_configuration_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_from=now - timedelta(hours=1),
        )
        create_priority(effective_from=now - timedelta(hours=1))

        results = get_effective_payment_provider_priorities(
            at=now,
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]

    def test_get_effective_priorities_supports_rule_filter(self):
        now = timezone.now()
        priority = create_priority(
            effective_from=now - timedelta(hours=1)
        )

        results = get_effective_payment_provider_priorities(
            at=now,
            routing_rule_id=priority.routing_rule_id,
        )

        assert list(results) == [priority]

    def test_get_effective_priorities_supports_provider_filter(self):
        now = timezone.now()
        priority = create_priority(
            effective_from=now - timedelta(hours=1)
        )

        results = get_effective_payment_provider_priorities(
            at=now,
            provider_id=priority.routing_configuration.provider_id,
        )

        assert list(results) == [priority]

    def test_get_effective_priorities_supports_environment_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory(
            test_environment=True
        )
        matching = create_priority(
            routing_configuration=configuration,
            effective_from=now - timedelta(hours=1),
        )
        create_priority(effective_from=now - timedelta(hours=1))

        results = get_effective_payment_provider_priorities(
            at=now,
            environment=configuration.environment,
        )

        assert list(results) == [matching]

    def test_effective_period_includes_start_boundary(self):
        now = timezone.now()
        priority = create_priority(effective_from=now)

        results = get_effective_payment_provider_priorities(at=now)

        assert list(results) == [priority]

    def test_effective_period_excludes_end_boundary(self):
        now = timezone.now()
        create_priority(effective_until=now)

        results = get_effective_payment_provider_priorities(at=now)

        assert results.count() == 0

    def test_get_upcoming_priorities(self):
        now = timezone.now()
        upcoming = create_priority(
            effective_from=now + timedelta(hours=1)
        )
        create_priority(effective_from=now - timedelta(hours=1))
        create_priority(is_enabled=False, effective_from=now + timedelta(hours=1))

        results = get_upcoming_payment_provider_priorities(at=now)

        assert list(results) == [upcoming]

    def test_get_upcoming_priorities_supports_configuration_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_from=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))

        results = get_upcoming_payment_provider_priorities(
            at=now,
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]

    def test_get_upcoming_priorities_supports_provider_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_from=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))

        results = get_upcoming_payment_provider_priorities(
            at=now,
            provider_id=configuration.provider_id,
        )

        assert list(results) == [matching]

    def test_get_expired_priorities(self):
        now = timezone.now()
        expired = create_priority(
            effective_until=now - timedelta(hours=1)
        )
        create_priority(effective_until=now + timedelta(hours=1))
        create_priority(
            is_enabled=False,
            effective_until=now - timedelta(hours=1),
        )

        results = get_expired_payment_provider_priorities(at=now)

        assert list(results) == [expired]

    def test_get_expired_priorities_supports_configuration_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_until=now - timedelta(hours=1),
        )
        create_priority(effective_until=now - timedelta(hours=1))

        results = get_expired_payment_provider_priorities(
            at=now,
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]

    def test_get_expired_priorities_supports_provider_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_until=now - timedelta(hours=1),
        )
        create_priority(effective_until=now - timedelta(hours=1))

        results = get_expired_payment_provider_priorities(
            at=now,
            provider_id=configuration.provider_id,
        )

        assert list(results) == [matching]

    def test_get_priorities_requiring_attention_returns_upcoming_and_expired(self):
        now = timezone.now()
        upcoming = create_priority(
            effective_from=now + timedelta(hours=1)
        )
        expired = create_priority(
            effective_until=now - timedelta(hours=1)
        )
        create_priority()
        create_priority(is_enabled=False, effective_from=now + timedelta(hours=1))

        results = get_payment_provider_priorities_requiring_attention(at=now)

        assert set(results.values_list("pk", flat=True)) == {
            upcoming.pk,
            expired.pk,
        }

    def test_requiring_attention_supports_configuration_filter(self):
        now = timezone.now()
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            effective_from=now + timedelta(hours=1),
        )
        create_priority(effective_from=now + timedelta(hours=1))

        results = get_payment_provider_priorities_requiring_attention(
            at=now,
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]


class TestPriorityRangeAndPrecedence:
    def test_get_priorities_by_priority_range(self):
        first = create_priority(priority=10)
        second = create_priority(priority=20)
        create_priority(priority=30)

        results = get_payment_provider_priorities_by_priority_range(10, 20)

        assert list(results) == [first, second]

    def test_priority_range_is_inclusive(self):
        first = create_priority(priority=10)
        second = create_priority(priority=20)

        results = get_payment_provider_priorities_by_priority_range(10, 20)

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_priority_range_supports_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            priority=20,
        )
        create_priority(priority=20)

        results = get_payment_provider_priorities_by_priority_range(
            10,
            30,
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]

    def test_priority_range_supports_enabled_filter(self):
        matching = create_priority(priority=20, is_enabled=False)
        create_priority(priority=20, is_enabled=True)

        results = get_payment_provider_priorities_by_priority_range(
            10,
            30,
            is_enabled=False,
        )

        assert list(results) == [matching]

    def test_get_highest_precedence_override(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        highest = create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        create_priority(
            routing_configuration=configuration,
            priority=100,
        )

        result = get_highest_priority_payment_provider_override(
            configuration.pk
        )

        assert result == highest

    def test_highest_precedence_override_can_filter_by_rule(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        other_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        matching = create_priority(
            routing_configuration=configuration,
            routing_rule=matching_rule,
            priority=50,
        )
        create_priority(
            routing_configuration=configuration,
            routing_rule=other_rule,
            priority=10,
        )

        result = get_highest_priority_payment_provider_override(
            configuration.pk,
            routing_rule_id=matching_rule.pk,
        )

        assert result == matching

    def test_highest_precedence_override_excludes_disabled_records(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(
            routing_configuration=configuration,
            priority=1,
            is_enabled=False,
        )

        result = get_highest_priority_payment_provider_override(
            configuration.pk
        )

        assert result is None

    def test_highest_precedence_override_returns_none_when_missing(self):
        configuration = PaymentProviderRoutingConfigurationFactory()

        result = get_highest_priority_payment_provider_override(
            configuration.pk
        )

        assert result is None

    def test_get_lowest_precedence_override(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(
            routing_configuration=configuration,
            priority=10,
        )
        lowest = create_priority(
            routing_configuration=configuration,
            priority=100,
        )

        result = get_lowest_priority_payment_provider_override(
            configuration.pk
        )

        assert result == lowest

    def test_lowest_precedence_override_can_filter_by_rule(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        other_rule = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration
        )
        matching = create_priority(
            routing_configuration=configuration,
            routing_rule=matching_rule,
            priority=100,
        )
        create_priority(
            routing_configuration=configuration,
            routing_rule=other_rule,
            priority=200,
        )

        result = get_lowest_priority_payment_provider_override(
            configuration.pk,
            routing_rule_id=matching_rule.pk,
        )

        assert result == matching

    def test_lowest_precedence_override_excludes_disabled_records(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(
            routing_configuration=configuration,
            priority=100,
            is_enabled=False,
        )

        result = get_lowest_priority_payment_provider_override(
            configuration.pk
        )

        assert result is None

    def test_lowest_precedence_override_returns_none_when_missing(self):
        configuration = PaymentProviderRoutingConfigurationFactory()

        result = get_lowest_priority_payment_provider_override(
            configuration.pk
        )

        assert result is None


class TestPaymentProviderPriorityCountsAndExistence:
    def test_get_count_returns_total_matching_records(self):
        create_priority()
        create_priority()
        create_priority(is_enabled=False)

        assert get_payment_provider_priority_count() == 3

    def test_get_count_supports_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(routing_configuration=configuration)
        create_priority(routing_configuration=configuration)
        create_priority()

        assert (
            get_payment_provider_priority_count(
                routing_configuration_id=configuration.pk
            )
            == 2
        )

    def test_get_count_supports_rule_filter(self):
        priority = create_priority()
        create_priority()

        assert (
            get_payment_provider_priority_count(
                routing_rule_id=priority.routing_rule_id
            )
            == 1
        )

    def test_get_count_supports_provider_filter(self):
        priority = create_priority()
        create_priority()

        assert (
            get_payment_provider_priority_count(
                provider_id=priority.routing_configuration.provider_id
            )
            == 1
        )

    def test_get_count_supports_enabled_filter(self):
        create_priority(is_enabled=True)
        create_priority(is_enabled=False)

        assert get_payment_provider_priority_count(is_enabled=True) == 1
        assert get_payment_provider_priority_count(is_enabled=False) == 1

    def test_get_count_supports_effective_time_filter(self):
        now = timezone.now()
        create_priority(effective_from=now - timedelta(hours=1))
        create_priority(effective_from=now + timedelta(hours=1))

        assert (
            get_payment_provider_priority_count(effective_at=now)
            == 1
        )

    def test_exists_returns_true_when_matching_record_exists(self):
        priority = create_priority()

        assert payment_provider_priority_exists(
            routing_configuration_id=priority.routing_configuration_id
        )

    def test_exists_returns_false_when_no_matching_record_exists(self):
        assert not payment_provider_priority_exists(
            routing_configuration_id="00000000-0000-0000-0000-000000000000"
        )

    def test_exists_supports_rule_filter(self):
        priority = create_priority()

        assert payment_provider_priority_exists(
            routing_rule_id=priority.routing_rule_id
        )

    def test_exists_supports_provider_filter(self):
        priority = create_priority()

        assert payment_provider_priority_exists(
            provider_id=priority.routing_configuration.provider_id
        )

    def test_exists_supports_enabled_filter(self):
        create_priority(is_enabled=False)

        assert payment_provider_priority_exists(is_enabled=False)
        assert not payment_provider_priority_exists(is_enabled=True)


class TestPaymentProviderPriorityMetadata:
    def test_get_by_metadata_key_and_value(self):
        matching = create_priority(
            metadata={"channel": "mobile"}
        )
        create_priority(metadata={"channel": "web"})

        results = get_payment_provider_priority_metadata_value(
            "channel",
            "mobile",
        )

        assert list(results) == [matching]

    def test_metadata_lookup_supports_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(
            routing_configuration=configuration,
            metadata={"channel": "mobile"},
        )
        create_priority(metadata={"channel": "mobile"})

        results = get_payment_provider_priority_metadata_value(
            "channel",
            "mobile",
            routing_configuration_id=configuration.pk,
        )

        assert list(results) == [matching]

    def test_metadata_lookup_supports_enabled_filter(self):
        matching = create_priority(
            is_enabled=False,
            metadata={"channel": "mobile"},
        )
        create_priority(
            is_enabled=True,
            metadata={"channel": "mobile"},
        )

        results = get_payment_provider_priority_metadata_value(
            "channel",
            "mobile",
            is_enabled=False,
        )

        assert list(results) == [matching]

    def test_metadata_lookup_returns_empty_queryset_when_no_match(self):
        create_priority(metadata={"channel": "web"})

        results = get_payment_provider_priority_metadata_value(
            "channel",
            "mobile",
        )

        assert results.count() == 0


class TestPaymentProviderPriorityProjectionSelectors:
    def test_get_priority_ids_returns_matching_ids(self):
        first = create_priority()
        second = create_priority(is_enabled=False)
        create_priority()

        results = get_payment_provider_priority_ids()

        assert set(results) == {
            first.pk,
            second.pk,
            *PaymentProviderPriority.objects.exclude(
                pk__in=[first.pk, second.pk]
            ).values_list("pk", flat=True),
        }

    def test_get_priority_ids_filters_by_configuration(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(routing_configuration=configuration)
        create_priority()

        results = get_payment_provider_priority_ids(
            routing_configuration_id=configuration.pk
        )

        assert list(results) == [matching.pk]

    def test_get_priority_ids_filters_by_rule(self):
        priority = create_priority()
        create_priority()

        results = get_payment_provider_priority_ids(
            routing_rule_id=priority.routing_rule_id
        )

        assert list(results) == [priority.pk]

    def test_get_priority_ids_filters_by_enabled_state(self):
        enabled = create_priority(is_enabled=True)
        create_priority(is_enabled=False)

        results = get_payment_provider_priority_ids(is_enabled=True)

        assert list(results) == [enabled.pk]

    def test_get_priority_values_returns_expected_fields(self):
        priority = create_priority(
            priority=25,
            metadata={"channel": "mobile"},
        )

        result = get_payment_provider_priority_values().get(
            id=priority.pk
        )

        assert result == {
            "id": priority.pk,
            "routing_configuration_id": priority.routing_configuration_id,
            "routing_rule_id": priority.routing_rule_id,
            "priority": 25,
            "is_enabled": True,
            "effective_from": None,
            "effective_until": None,
            "created_at": priority.created_at,
        }

    def test_get_priority_values_filters_by_configuration(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        matching = create_priority(routing_configuration=configuration)
        create_priority()

        results = get_payment_provider_priority_values(
            routing_configuration_id=configuration.pk
        )

        assert list(results.values_list("id", flat=True)) == [matching.pk]

    def test_get_priority_values_filters_by_enabled_state(self):
        enabled = create_priority(is_enabled=True)
        create_priority(is_enabled=False)

        results = get_payment_provider_priority_values(is_enabled=True)

        assert list(results.values_list("id", flat=True)) == [enabled.pk]

    def test_projection_queries_do_not_return_model_instances(self):
        priority = create_priority()

        ids = get_payment_provider_priority_ids()
        values = get_payment_provider_priority_values()

        assert priority.pk in list(ids)
        assert isinstance(values.first(), dict)


class TestPaymentProviderPriorityStatistics:
    def test_returns_expected_statistics(self):
        now = timezone.now()

        create_priority(is_enabled=True)
        create_priority(is_enabled=False)
        create_priority(
            is_enabled=True,
            effective_from=now + timedelta(hours=1),
        )
        create_priority(
            is_enabled=True,
            effective_until=now - timedelta(hours=1),
        )

        with patch(
            "core.finance.payment_providers.selectors.provider_routing."
            "payment_provider_priority_selector.timezone.now",
            return_value=now,
        ):
            statistics = get_payment_provider_priority_statistics()

        assert statistics == {
            "total": 4,
            "enabled": 3,
            "disabled": 1,
            "effective": 1,
            "upcoming": 1,
            "expired": 1,
        }

    def test_statistics_support_configuration_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(routing_configuration=configuration)
        create_priority(routing_configuration=configuration)
        create_priority()

        statistics = get_payment_provider_priority_statistics(
            routing_configuration_id=configuration.pk
        )

        assert statistics["total"] == 2
        assert statistics["enabled"] == 2

    def test_statistics_support_provider_filter(self):
        configuration = PaymentProviderRoutingConfigurationFactory()
        create_priority(routing_configuration=configuration)
        create_priority()

        statistics = get_payment_provider_priority_statistics(
            provider_id=configuration.provider_id
        )

        assert statistics["total"] == 1

    def test_statistics_include_unbounded_effective_periods(self):
        create_priority()
        create_priority(
            effective_from=timezone.now() - timedelta(hours=1)
        )
        create_priority(
            effective_until=timezone.now() + timedelta(hours=1)
        )

        statistics = get_payment_provider_priority_statistics()

        assert statistics["effective"] == 3

    def test_statistics_exclude_disabled_records_from_effective_count(self):
        create_priority(is_enabled=False)

        statistics = get_payment_provider_priority_statistics()

        assert statistics["total"] == 1
        assert statistics["disabled"] == 1
        assert statistics["effective"] == 0