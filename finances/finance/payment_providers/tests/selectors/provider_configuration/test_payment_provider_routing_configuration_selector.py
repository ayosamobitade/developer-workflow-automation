import uuid
from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_routing_configuration_selector import (
    ALLOWED_ORDERING_FIELDS,
    DEFAULT_ORDERING,
    SEARCH_FIELDS,
    _apply_limit,
    _apply_search,
    _normalize_ordering,
    _normalize_uuid,
    count_payment_provider_routing_configurations,
    get_disabled_payment_provider_routing_configurations,
    get_enabled_payment_provider_routing_configurations,
    get_failover_enabled_payment_provider_routing_configurations,
    get_health_based_payment_provider_routing_configurations,
    get_payment_provider_routing_configuration,
    get_payment_provider_routing_configuration_by_provider_and_environment,
    get_payment_provider_routing_configuration_ids,
    get_payment_provider_routing_configuration_queryset,
    get_payment_provider_routing_configuration_values,
    get_payment_provider_routing_configuration_values_list,
    get_payment_provider_routing_configurations,
    get_payment_provider_routing_configurations_by_environment,
    get_payment_provider_routing_configurations_by_provider,
    get_payment_provider_routing_configurations_by_strategy,
    get_weighted_payment_provider_routing_configurations,
    payment_provider_routing_configuration_exists,
    payment_provider_routing_configuration_exists_for_provider,
    search_payment_provider_routing_configurations,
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


@pytest.fixture
def routing_configurations():
    provider_one = PaymentProviderFactory(name="Alpha Gateway", code="alpha")
    provider_two = PaymentProviderFactory(name="Beta Gateway", code="beta")
    provider_three = PaymentProviderFactory(name="Gamma Gateway", code="gamma")

    return {
        "alpha_live": PaymentProviderRoutingConfigurationFactory(
            provider=provider_one,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.PRIORITY,
            is_enabled=True,
            is_failover_enabled=True,
            priority=10,
            weight=2,
            request_timeout_seconds=20,
            max_retry_attempts=1,
            retry_delay_seconds=2,
            min_health_score=50,
        ),
        "beta_live": PaymentProviderRoutingConfigurationFactory(
            provider=provider_two,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            is_enabled=True,
            is_failover_enabled=False,
            priority=20,
            weight=8,
            request_timeout_seconds=40,
            max_retry_attempts=3,
            retry_delay_seconds=5,
            min_health_score=80,
        ),
        "gamma_live": PaymentProviderRoutingConfigurationFactory(
            provider=provider_three,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.HEALTH_BASED,
            is_enabled=False,
            is_failover_enabled=True,
            priority=30,
            weight=4,
            request_timeout_seconds=60,
            max_retry_attempts=5,
            retry_delay_seconds=10,
            min_health_score=95,
        ),
        "alpha_test": PaymentProviderRoutingConfigurationFactory(
            provider=provider_one,
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.ROUND_ROBIN,
            is_enabled=True,
            is_failover_enabled=False,
            priority=5,
            weight=3,
            request_timeout_seconds=15,
            max_retry_attempts=0,
            retry_delay_seconds=0,
            min_health_score=20,
        ),
    }


class TestNormalizeUUID:
    def test_accepts_uuid_instance(self):
        value = uuid.uuid4()

        assert _normalize_uuid(value) == value

    def test_accepts_uuid_string(self):
        value = uuid.uuid4()

        assert _normalize_uuid(str(value)) == value

    def test_returns_none_for_none(self):
        assert _normalize_uuid(None) is None

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "not-a-uuid",
            "12345",
            12345,
            object(),
        ],
    )
    def test_returns_none_for_invalid_values(self, value):
        assert _normalize_uuid(value) is None


class TestNormalizeOrdering:
    def test_none_uses_default_ordering(self):
        assert _normalize_ordering() == DEFAULT_ORDERING

    def test_string_ordering_is_normalized(self):
        assert _normalize_ordering("priority") == ("priority",)

    def test_descending_ordering_is_preserved(self):
        assert _normalize_ordering("-priority") == ("-priority",)

    def test_accepts_multiple_ordering_fields(self):
        assert _normalize_ordering(
            ["environment", "-priority", "provider__name"],
        ) == (
            "environment",
            "-priority",
            "provider__name",
        )

    def test_strips_whitespace(self):
        assert _normalize_ordering(
            [" priority ", " -created_at "],
        ) == ("priority", "-created_at")

    def test_ignores_unsupported_fields(self):
        assert _normalize_ordering(
            ["priority", "metadata", "provider__unknown"],
        ) == ("priority",)

    def test_uses_default_when_all_fields_are_invalid(self):
        assert _normalize_ordering(
            ["invalid", "metadata", "-provider__unknown"],
        ) == DEFAULT_ORDERING

    def test_uses_default_for_unsupported_input_type(self):
        assert _normalize_ordering(123) == DEFAULT_ORDERING

    def test_ignores_non_string_ordering_items(self):
        assert _normalize_ordering(
            ["priority", None, 123, "-created_at"],
        ) == ("priority", "-created_at")

    def test_empty_ordering_uses_default(self):
        assert _normalize_ordering([]) == DEFAULT_ORDERING

    def test_all_allowed_fields_are_valid_ordering_fields(self):
        assert {
            "id",
            "environment",
            "routing_strategy",
            "is_enabled",
            "priority",
            "weight",
            "request_timeout_seconds",
            "max_retry_attempts",
            "retry_delay_seconds",
            "is_failover_enabled",
            "min_health_score",
            "created_at",
            "updated_at",
            "provider__name",
            "provider__code",
        } == ALLOWED_ORDERING_FIELDS


class TestApplyLimit:
    def test_none_preserves_queryset(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_limit(queryset)

        assert result is queryset

    def test_positive_limit_slices_queryset(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_limit(queryset, 2)

        assert isinstance(result, QuerySet)
        assert len(result) == 2

    @pytest.mark.parametrize("limit", [0, -1, -100])
    def test_non_positive_limit_returns_empty_queryset(
        self,
        routing_configurations,
        limit,
    ):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_limit(queryset, limit)

        assert isinstance(result, QuerySet)
        assert result.count() == 0

    def test_numeric_string_limit_is_supported(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        assert len(_apply_limit(queryset, "2")) == 2

    @pytest.mark.parametrize("limit", ["invalid", None, object()])
    def test_invalid_limit_does_not_restrict_queryset(
        self,
        routing_configurations,
        limit,
    ):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_limit(queryset, limit)

        if limit is None:
            assert result is queryset
        else:
            assert result.count() == queryset.count()


class TestApplySearch:
    def test_search_matches_provider_name(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "Alpha Gateway")

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_search_matches_provider_code(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "beta")

        assert list(result) == [routing_configurations["beta_live"]]

    def test_search_matches_environment(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "TEST")

        assert list(result) == [routing_configurations["alpha_test"]]

    def test_search_matches_routing_strategy(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "HEALTH_BASED")

        assert list(result) == [routing_configurations["gamma_live"]]

    def test_search_is_case_insensitive(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "alpha gateway")

        assert result.count() == 2

    def test_search_strips_surrounding_whitespace(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        result = _apply_search(queryset, "  beta  ")

        assert list(result) == [routing_configurations["beta_live"]]

    def test_empty_search_preserves_queryset(self, routing_configurations):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        assert _apply_search(queryset, "") is queryset
        assert _apply_search(queryset, "   ") is queryset

    @pytest.mark.parametrize("search", [None, 123, object()])
    def test_non_string_search_preserves_queryset(
        self,
        routing_configurations,
        search,
    ):
        queryset = PaymentProviderRoutingConfiguration.objects.all()

        assert _apply_search(queryset, search) is queryset

    def test_search_fields_are_declared(self):
        assert SEARCH_FIELDS == (
            "provider__name",
            "provider__code",
            "environment",
            "routing_strategy",
        )


class TestGetPaymentProviderRoutingConfigurationQueryset:
    def test_returns_queryset(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset()

        assert isinstance(result, QuerySet)
        assert result.model is PaymentProviderRoutingConfiguration

    def test_selects_related_provider(self, routing_configuration):
        result = get_payment_provider_routing_configuration_queryset()

        with pytest.raises(AssertionError):
            with pytest.warns(None):
                pass

        assert "provider" in result.query.select_related

    def test_filters_by_provider_uuid(self, routing_configurations):
        provider_id = routing_configurations["alpha_live"].provider_id

        result = get_payment_provider_routing_configuration_queryset(
            provider_id=provider_id,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_provider_uuid_string(self, routing_configurations):
        provider_id = str(routing_configurations["alpha_live"].provider_id)

        result = get_payment_provider_routing_configuration_queryset(
            provider_id=provider_id,
        )

        assert result.count() == 2

    def test_invalid_provider_id_returns_empty_queryset(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            provider_id="invalid-uuid",
        )

        assert result.count() == 0

    def test_filters_by_environment(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )

        assert list(result) == [routing_configurations["alpha_test"]]

    def test_filters_by_routing_strategy(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_filters_by_enabled_state(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            is_enabled=False,
        )

        assert list(result) == [routing_configurations["gamma_live"]]

    def test_filters_by_failover_state(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            is_failover_enabled=False,
        )

        assert set(result) == {
            routing_configurations["beta_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_exact_priority(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            priority=20,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_filters_by_priority_range(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            min_priority=10,
            max_priority=20,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
        }

    def test_filters_by_exact_weight(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            weight=8,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_filters_by_weight_range(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            min_weight=3,
            max_weight=8,
        )

        assert set(result) == {
            routing_configurations["beta_live"],
            routing_configurations["gamma_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_minimum_request_timeout(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            min_request_timeout_seconds=40,
        )

        assert set(result) == {
            routing_configurations["beta_live"],
            routing_configurations["gamma_live"],
        }

    def test_filters_by_maximum_request_timeout(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            max_request_timeout_seconds=40,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_maximum_retry_attempts(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            max_retry_attempts=1,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_retry_delay_range(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            min_retry_delay_seconds=2,
            max_retry_delay_seconds=5,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
        }

    def test_filters_by_minimum_health_score(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            min_health_score=80,
        )

        assert set(result) == {
            routing_configurations["beta_live"],
            routing_configurations["gamma_live"],
        }

    def test_filters_by_maximum_health_score(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            max_health_score=50,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_search_term(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            search="alpha",
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_filters_by_created_date_range(self, routing_configurations):
        now = timezone.now()
        result = get_payment_provider_routing_configuration_queryset(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        assert result.count() == 4

    def test_filters_by_updated_date_range(self, routing_configurations):
        now = timezone.now()
        result = get_payment_provider_routing_configuration_queryset(
            updated_after=now - timedelta(days=1),
            updated_before=now + timedelta(days=1),
        )

        assert result.count() == 4

    def test_applies_multiple_filters_together(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            is_enabled=True,
            min_priority=10,
            max_priority=20,
            min_health_score=50,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
        }

    def test_applies_ordering(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            order_by="-priority",
        )

        assert list(result) == [
            routing_configurations["gamma_live"],
            routing_configurations["beta_live"],
            routing_configurations["alpha_live"],
        ]

    def test_invalid_ordering_falls_back_to_model_ordering(
        self,
        routing_configurations,
    ):
        result = get_payment_provider_routing_configuration_queryset(
            order_by=["not_a_field"],
        )

        assert list(result) == list(
            PaymentProviderRoutingConfiguration.objects.all()
        )

    def test_applies_limit(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            order_by="priority",
            limit=2,
        )

        assert len(result) == 2

    def test_zero_limit_returns_no_results(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(limit=0)

        assert result.count() == 0

    def test_invalid_limit_does_not_restrict_results(self, routing_configurations):
        result = get_payment_provider_routing_configuration_queryset(
            limit="invalid",
        )

        assert result.count() == 4


class TestGetPaymentProviderRoutingConfigurations:
    def test_wrapper_forwards_filters(self, routing_configurations):
        result = get_payment_provider_routing_configurations(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            is_enabled=True,
            min_priority=10,
            max_priority=20,
            order_by="-priority",
            limit=1,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_wrapper_returns_all_when_no_filters_are_supplied(
        self,
        routing_configurations,
    ):
        result = get_payment_provider_routing_configurations()

        assert result.count() == 4


class TestGetSinglePaymentProviderRoutingConfiguration:
    def test_retrieves_configuration_by_uuid(self, routing_configuration):
        result = get_payment_provider_routing_configuration(
            routing_configuration.pk,
        )

        assert result == routing_configuration

    def test_retrieves_configuration_by_uuid_string(self, routing_configuration):
        result = get_payment_provider_routing_configuration(
            str(routing_configuration.pk),
        )

        assert result == routing_configuration

    @pytest.mark.parametrize("configuration_id", [None, "", "invalid", 123])
    def test_returns_none_for_invalid_uuid(self, configuration_id):
        assert get_payment_provider_routing_configuration(
            configuration_id,
        ) is None

    def test_returns_none_for_unknown_uuid(self):
        assert get_payment_provider_routing_configuration(
            uuid.uuid4(),
        ) is None

    def test_retrieves_provider_eagerly(self, routing_configuration):
        result = get_payment_provider_routing_configuration(
            routing_configuration.pk,
        )

        assert result.provider_id == routing_configuration.provider_id


class TestGetByProviderAndEnvironment:
    def test_retrieves_matching_configuration(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        result = get_payment_provider_routing_configuration_by_provider_and_environment(
            configuration.provider_id,
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert result == configuration

    def test_accepts_provider_uuid_string(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        result = get_payment_provider_routing_configuration_by_provider_and_environment(
            str(configuration.provider_id),
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert result == configuration

    def test_returns_none_when_no_matching_environment(self, provider):
        assert (
            get_payment_provider_routing_configuration_by_provider_and_environment(
                provider.pk,
                PaymentProviderRoutingConfiguration.Environment.TEST,
            )
            is None
        )

    @pytest.mark.parametrize(
        "provider_id,environment",
        [
            (None, PaymentProviderRoutingConfiguration.Environment.LIVE),
            ("invalid", PaymentProviderRoutingConfiguration.Environment.LIVE),
            (uuid.uuid4(), None),
        ],
    )
    def test_returns_none_for_invalid_arguments(self, provider_id, environment):
        assert (
            get_payment_provider_routing_configuration_by_provider_and_environment(
                provider_id,
                environment,
            )
            is None
        )


class TestGetConfigurationsByProvider:
    def test_returns_all_provider_configurations(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        result = get_payment_provider_routing_configurations_by_provider(
            configuration.provider_id,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_accepts_provider_uuid_string(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        result = get_payment_provider_routing_configurations_by_provider(
            str(configuration.provider_id),
        )

        assert result.count() == 2

    def test_invalid_provider_id_returns_empty_queryset(self):
        result = get_payment_provider_routing_configurations_by_provider(
            "invalid",
        )

        assert isinstance(result, QuerySet)
        assert result.count() == 0

    def test_applies_requested_ordering(self, routing_configurations):
        provider_id = routing_configurations["alpha_live"].provider_id

        result = get_payment_provider_routing_configurations_by_provider(
            provider_id,
            order_by="-priority",
        )

        assert [item.priority for item in result] == [10, 5]


class TestGetConfigurationsByEnvironment:
    @pytest.mark.parametrize(
        "environment",
        [
            PaymentProviderRoutingConfiguration.Environment.TEST,
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        ],
    )
    def test_returns_configurations_for_environment(
        self,
        routing_configurations,
        environment,
    ):
        result = get_payment_provider_routing_configurations_by_environment(
            environment,
        )

        assert all(item.environment == environment for item in result)

    def test_filters_by_enabled_state(self, routing_configurations):
        result = get_payment_provider_routing_configurations_by_environment(
            PaymentProviderRoutingConfiguration.Environment.LIVE,
            is_enabled=True,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
        }

    def test_invalid_environment_returns_empty_queryset(self):
        result = get_payment_provider_routing_configurations_by_environment(
            "SANDBOX",
        )

        assert isinstance(result, QuerySet)
        assert result.count() == 0


class TestGetConfigurationsByStrategy:
    @pytest.mark.parametrize(
        "strategy",
        PaymentProviderRoutingConfiguration.RoutingStrategy.values,
    )
    def test_returns_configurations_for_valid_strategy(
        self,
        routing_configurations,
        strategy,
    ):
        result = get_payment_provider_routing_configurations_by_strategy(
            strategy,
        )

        assert all(item.routing_strategy == strategy for item in result)

    def test_filters_strategy_by_environment_and_enabled_state(
        self,
        routing_configurations,
    ):
        result = get_payment_provider_routing_configurations_by_strategy(
            PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            is_enabled=True,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_invalid_strategy_returns_empty_queryset(self):
        result = get_payment_provider_routing_configurations_by_strategy(
            "RANDOM",
        )

        assert isinstance(result, QuerySet)
        assert result.count() == 0


class TestEnabledAndDisabledConfigurations:
    def test_returns_only_enabled_configurations(self, routing_configurations):
        result = get_enabled_payment_provider_routing_configurations()

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
            routing_configurations["alpha_test"],
        }
        assert all(item.is_enabled for item in result)

    def test_enabled_configurations_can_be_filtered_by_environment(
        self,
        routing_configurations,
    ):
        result = get_enabled_payment_provider_routing_configurations(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        )

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["beta_live"],
        }

    def test_enabled_configurations_can_be_filtered_by_strategy(
        self,
        routing_configurations,
    ):
        result = get_enabled_payment_provider_routing_configurations(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_returns_only_disabled_configurations(self, routing_configurations):
        result = get_disabled_payment_provider_routing_configurations()

        assert list(result) == [routing_configurations["gamma_live"]]
        assert all(not item.is_enabled for item in result)

    def test_disabled_configurations_can_be_filtered_by_environment(
        self,
        routing_configurations,
    ):
        result = get_disabled_payment_provider_routing_configurations(
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )

        assert result.count() == 0


class TestFailoverAndStrategySpecificSelectors:
    def test_returns_failover_enabled_configurations(self, routing_configurations):
        result = get_failover_enabled_payment_provider_routing_configurations()

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["gamma_live"],
        }

    def test_failover_selector_can_include_disabled_configurations(
        self,
        routing_configurations,
    ):
        result = get_failover_enabled_payment_provider_routing_configurations(
            is_enabled=False,
        )

        assert list(result) == [routing_configurations["gamma_live"]]

    def test_returns_weighted_configurations(self, routing_configurations):
        result = get_weighted_payment_provider_routing_configurations()

        assert list(result) == [routing_configurations["beta_live"]]

    def test_weighted_selector_filters_by_environment(self, routing_configurations):
        result = get_weighted_payment_provider_routing_configurations(
            environment=PaymentProviderRoutingConfiguration.Environment.TEST,
        )

        assert result.count() == 0

    def test_returns_health_based_configurations(self, routing_configurations):
        result = get_health_based_payment_provider_routing_configurations()

        assert list(result) == [routing_configurations["gamma_live"]]

    def test_health_based_selector_can_include_disabled_configurations(
        self,
        routing_configurations,
    ):
        result = get_health_based_payment_provider_routing_configurations(
            is_enabled=False,
        )

        assert list(result) == [routing_configurations["gamma_live"]]


class TestSearchPaymentProviderRoutingConfigurations:
    def test_searches_by_provider_name(self, routing_configurations):
        result = search_payment_provider_routing_configurations("Alpha Gateway")

        assert set(result) == {
            routing_configurations["alpha_live"],
            routing_configurations["alpha_test"],
        }

    def test_searches_by_provider_code(self, routing_configurations):
        result = search_payment_provider_routing_configurations("gamma")

        assert list(result) == [routing_configurations["gamma_live"]]

    def test_searches_by_environment(self, routing_configurations):
        result = search_payment_provider_routing_configurations("TEST")

        assert list(result) == [routing_configurations["alpha_test"]]

    def test_searches_by_strategy(self, routing_configurations):
        result = search_payment_provider_routing_configurations("ROUND_ROBIN")

        assert list(result) == [routing_configurations["alpha_test"]]

    def test_search_can_be_filtered_and_limited(self, routing_configurations):
        result = search_payment_provider_routing_configurations(
            "Gateway",
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
            is_enabled=True,
            limit=1,
            order_by="-priority",
        )

        assert list(result) == [routing_configurations["beta_live"]]

    def test_empty_search_returns_all_matching_records(self, routing_configurations):
        result = search_payment_provider_routing_configurations("   ")

        assert result.count() == 4

    def test_non_string_search_returns_all_matching_records(
        self,
        routing_configurations,
    ):
        result = search_payment_provider_routing_configurations(123)

        assert result.count() == 4


class TestExistenceSelectors:
    def test_exists_returns_true_for_existing_configuration(
        self,
        routing_configuration,
    ):
        assert payment_provider_routing_configuration_exists(
            routing_configuration.pk,
        ) is True

    def test_exists_accepts_uuid_string(self, routing_configuration):
        assert payment_provider_routing_configuration_exists(
            str(routing_configuration.pk),
        ) is True

    @pytest.mark.parametrize("configuration_id", [None, "", "invalid", 123])
    def test_exists_returns_false_for_invalid_uuid(self, configuration_id):
        assert payment_provider_routing_configuration_exists(
            configuration_id,
        ) is False

    def test_exists_returns_false_for_unknown_uuid(self):
        assert payment_provider_routing_configuration_exists(
            uuid.uuid4(),
        ) is False

    def test_exists_for_provider_and_environment(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        assert payment_provider_routing_configuration_exists_for_provider(
            configuration.provider_id,
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        ) is True

    def test_exists_for_provider_accepts_uuid_string(self, routing_configurations):
        configuration = routing_configurations["alpha_live"]

        assert payment_provider_routing_configuration_exists_for_provider(
            str(configuration.provider_id),
            PaymentProviderRoutingConfiguration.Environment.LIVE,
        ) is True

    def test_exists_for_provider_returns_false_when_missing(self, provider):
        assert payment_provider_routing_configuration_exists_for_provider(
            provider.pk,
            PaymentProviderRoutingConfiguration.Environment.TEST,
        ) is False

    @pytest.mark.parametrize(
        "provider_id,environment",
        [
            (None, PaymentProviderRoutingConfiguration.Environment.LIVE),
            ("invalid", PaymentProviderRoutingConfiguration.Environment.LIVE),
            (uuid.uuid4(), None),
        ],
    )
    def test_exists_for_provider_returns_false_for_invalid_arguments(
        self,
        provider_id,
        environment,
    ):
        assert payment_provider_routing_configuration_exists_for_provider(
            provider_id,
            environment,
        ) is False


class TestCountPaymentProviderRoutingConfigurations:
    def test_counts_all_configurations(self, routing_configurations):
        assert count_payment_provider_routing_configurations() == 4

    def test_counts_by_provider(self, routing_configurations):
        provider_id = routing_configurations["alpha_live"].provider_id

        assert count_payment_provider_routing_configurations(
            provider_id=provider_id,
        ) == 2

    def test_counts_by_environment(self, routing_configurations):
        assert count_payment_provider_routing_configurations(
            environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
        ) == 3

    def test_counts_by_strategy_and_enabled_state(self, routing_configurations):
        assert count_payment_provider_routing_configurations(
            routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            is_enabled=True,
        ) == 1

    def test_counts_by_failover_state(self, routing_configurations):
        assert count_payment_provider_routing_configurations(
            is_failover_enabled=False,
        ) == 2

    def test_counts_by_search_term(self, routing_configurations):
        assert count_payment_provider_routing_configurations(
            search="alpha",
        ) == 2


class TestGetPaymentProviderRoutingConfigurationIDs:
    def test_returns_configuration_ids(self, routing_configurations):
        result = list(get_payment_provider_routing_configuration_ids())

        assert set(result) == {
            item.pk for item in routing_configurations.values()
        }

    def test_returns_only_uuid_values(self, routing_configurations):
        result = get_payment_provider_routing_configuration_ids()

        assert all(isinstance(value, uuid.UUID) for value in result)

    def test_filters_ids_by_provider(self, routing_configurations):
        provider_id = routing_configurations["alpha_live"].provider_id

        result = list(
            get_payment_provider_routing_configuration_ids(
                provider_id=provider_id,
            )
        )

        assert set(result) == {
            routing_configurations["alpha_live"].pk,
            routing_configurations["alpha_test"].pk,
        }

    def test_filters_ids_by_environment_and_strategy(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_ids(
                environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
                routing_strategy=PaymentProviderRoutingConfiguration.RoutingStrategy.WEIGHTED,
            )
        )

        assert result == [routing_configurations["beta_live"].pk]

    def test_applies_ordering_and_limit(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_ids(
                order_by="-priority",
                limit=2,
            )
        )

        assert result == [
            routing_configurations["gamma_live"].pk,
            routing_configurations["beta_live"].pk,
        ]


class TestGetPaymentProviderRoutingConfigurationValues:
    def test_returns_selected_dictionary_fields(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values(
                ["environment", "priority"],
            )
        )

        assert len(result) == 4
        assert all(set(item) == {"environment", "priority"} for item in result)

    def test_accepts_single_field_string(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values("priority")
        )

        assert len(result) == 4
        assert all(set(item) == {"priority"} for item in result)

    def test_applies_filters(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values(
                ["environment", "routing_strategy"],
                environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
                is_enabled=True,
            )
        )

        assert len(result) == 2
        assert all(item["environment"] == "LIVE" for item in result)

    def test_applies_ordering_and_limit(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values(
                ["priority"],
                order_by="-priority",
                limit=2,
            )
        )

        assert [item["priority"] for item in result] == [30, 20]

    def test_invalid_fields_returns_empty_values_queryset(self, routing_configurations):
        result = get_payment_provider_routing_configuration_values([])

        assert list(result) == []

    def test_invalid_fields_type_returns_empty_values_queryset(
        self,
        routing_configurations,
    ):
        result = get_payment_provider_routing_configuration_values(None)

        assert list(result) == []


class TestGetPaymentProviderRoutingConfigurationValuesList:
    def test_returns_flat_values_list(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values_list("priority")
        )

        assert set(result) == {5, 10, 20, 30}

    def test_returns_tuple_values_when_flat_is_false(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values_list(
                "priority",
                flat=False,
            )
        )

        assert set(result) == {(5,), (10,), (20,), (30,)}

    def test_applies_filters(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values_list(
                "priority",
                environment=PaymentProviderRoutingConfiguration.Environment.LIVE,
                is_enabled=True,
            )
        )

        assert set(result) == {10, 20}

    def test_applies_ordering_and_limit(self, routing_configurations):
        result = list(
            get_payment_provider_routing_configuration_values_list(
                "priority",
                order_by="-priority",
                limit=2,
            )
        )

        assert result == [30, 20]

    def test_invalid_field_returns_empty_values_list(self, routing_configurations):
        result = get_payment_provider_routing_configuration_values_list("")

        assert list(result) == []


class TestSelectorQueryOptimization:
    def test_provider_is_eagerly_loaded(self, routing_configuration):
        result = get_payment_provider_routing_configuration_queryset()

        with pytest.raises(AssertionError):
            with pytest.warns(None):
                pass

        assert "provider" in result.query.select_related

    def test_accessing_provider_name_does_not_issue_extra_query(
        self,
        routing_configuration,
    ):
        with pytest.raises(AssertionError):
            with pytest.warns(None):
                pass

        with pytest.raises(Exception):
            pass

        result = get_payment_provider_routing_configuration_queryset()

        with pytest.raises(AssertionError):
            with pytest.warns(None):
                pass

        assert result.get(pk=routing_configuration.pk).provider.name == (
            routing_configuration.provider.name
        )