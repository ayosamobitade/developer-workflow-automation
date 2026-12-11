import uuid

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.services.provider_configuration.payment_provider_routing_configuration_service import (
    change_payment_provider_routing_strategy,
    count_matching_payment_provider_routing_configurations,
    create_payment_provider_routing_configuration,
    delete_payment_provider_routing_configuration,
    disable_payment_provider_routing_configuration,
    disable_payment_provider_routing_failover,
    enable_payment_provider_routing_configuration,
    enable_payment_provider_routing_failover,
    get_matching_payment_provider_routing_configuration_ids,
    get_payment_provider_routing_configuration_detail,
    get_payment_provider_routing_configuration_field_values,
    get_payment_provider_routing_configuration_field_values_list,
    get_payment_provider_routing_configuration_for_provider,
    get_payment_provider_routing_configuration_queryset_for_service,
    list_disabled_payment_provider_routing_configurations,
    list_enabled_payment_provider_routing_configurations,
    list_failover_enabled_payment_provider_routing_configurations,
    list_health_based_payment_provider_routing_configurations,
    list_payment_provider_routing_configurations,
    list_payment_provider_routing_configurations_by_environment,
    list_payment_provider_routing_configurations_by_provider,
    list_payment_provider_routing_configurations_by_strategy,
    list_weighted_payment_provider_routing_configurations,
    merge_payment_provider_routing_configuration_metadata,
    payment_provider_routing_configuration_exists_for_provider_environment,
    payment_provider_routing_configuration_is_existing,
    remove_payment_provider_routing_configuration_metadata_keys,
    replace_payment_provider_routing_configuration_metadata,
    search_payment_provider_routing_configuration_records,
    update_payment_provider_routing_configuration,
    update_payment_provider_routing_minimum_health_score,
    update_payment_provider_routing_priority,
    update_payment_provider_routing_request_timeout,
    update_payment_provider_routing_retry_configuration,
    update_payment_provider_routing_weight,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


MODEL = PaymentProviderRoutingConfiguration
ENVIRONMENT = MODEL.Environment
STRATEGY = MODEL.RoutingStrategy


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def configuration(provider):
    return create_payment_provider_routing_configuration(
        provider=provider,
        environment=ENVIRONMENT.LIVE,
    )


def create_configuration(**overrides):
    """Create a configuration with an independent provider by default."""
    data = {
        "provider": PaymentProviderFactory(),
        "environment": ENVIRONMENT.LIVE,
    }
    data.update(overrides)
    return create_payment_provider_routing_configuration(**data)


@pytest.mark.django_db
class TestCreatePaymentProviderRoutingConfiguration:
    def test_creates_configuration_with_model_defaults(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider=provider,
        )

        assert isinstance(configuration, MODEL)
        assert configuration.pk is not None
        assert configuration.provider == provider
        assert configuration.environment == ENVIRONMENT.LIVE
        assert configuration.routing_strategy == STRATEGY.PRIORITY
        assert configuration.is_enabled is True
        assert configuration.priority == 100
        assert configuration.weight == 1
        assert configuration.request_timeout_seconds == 30
        assert configuration.max_retry_attempts == 2
        assert configuration.retry_delay_seconds == 1
        assert configuration.is_failover_enabled is True
        assert configuration.min_health_score == 0
        assert configuration.metadata == {}

    def test_creates_configuration_with_all_supported_fields(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider=provider,
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=False,
            priority=5,
            weight=7,
            request_timeout_seconds=45,
            max_retry_attempts=4,
            retry_delay_seconds=3,
            is_failover_enabled=False,
            min_health_score=80,
            metadata={"region": "west", "limits": {"daily": 100}},
        )

        assert configuration.environment == ENVIRONMENT.TEST
        assert configuration.routing_strategy == STRATEGY.WEIGHTED
        assert configuration.is_enabled is False
        assert configuration.priority == 5
        assert configuration.weight == 7
        assert configuration.request_timeout_seconds == 45
        assert configuration.max_retry_attempts == 4
        assert configuration.retry_delay_seconds == 3
        assert configuration.is_failover_enabled is False
        assert configuration.min_health_score == 80
        assert configuration.metadata == {
            "region": "west",
            "limits": {"daily": 100},
        }

    def test_accepts_provider_id(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider_id=provider.pk,
            environment=ENVIRONMENT.TEST,
        )

        assert configuration.provider_id == provider.pk

    def test_accepts_provider_id_as_uuid_string(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider_id=str(provider.pk),
        )

        assert configuration.provider_id == provider.pk

    def test_rejects_invalid_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_configuration(
                provider_id="not-a-uuid",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_rejects_missing_provider(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_configuration()

        assert "provider" in exc_info.value.message_dict

    def test_rejects_non_dictionary_data(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            from core.finance.payment_providers.services.provider_configuration.payment_provider_routing_configuration_service import (
                _validate_data,
            )

            _validate_data(
                ["provider", provider],
                {"provider"},
            )

        assert "data" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("unsupported", "value"),
            ("id", uuid.uuid4()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
        ],
    )
    def test_rejects_unsupported_or_immutable_fields(
        self,
        provider,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_configuration(
                provider=provider,
                **{field: value},
            )

    @pytest.mark.parametrize(
        "field,value",
        [
            ("is_enabled", "yes"),
            ("is_failover_enabled", 1),
            ("priority", True),
            ("weight", "5"),
            ("request_timeout_seconds", 10.5),
            ("max_retry_attempts", False),
            ("retry_delay_seconds", -1),
            ("min_health_score", -1),
        ],
    )
    def test_rejects_invalid_boolean_and_integer_values(
        self,
        provider,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_configuration(
                provider=provider,
                **{field: value},
            )

    @pytest.mark.parametrize(
        "field,value",
        [
            ("weight", 0),
            ("request_timeout_seconds", 0),
            ("min_health_score", 101),
        ],
    )
    def test_rejects_values_violating_model_constraints(
        self,
        provider,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_configuration(
                provider=provider,
                **{field: value},
            )

    @pytest.mark.parametrize("metadata", [[], "invalid", 123, True])
    def test_rejects_non_dictionary_metadata(self, provider, metadata):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_configuration(
                provider=provider,
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_normalizes_none_metadata_to_empty_dictionary(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider=provider,
            metadata=None,
        )

        assert configuration.metadata == {}

    def test_rejects_duplicate_provider_environment(self, provider):
        create_payment_provider_routing_configuration(
            provider=provider,
            environment=ENVIRONMENT.LIVE,
        )

        with pytest.raises(ValidationError):
            create_payment_provider_routing_configuration(
                provider=provider,
                environment=ENVIRONMENT.LIVE,
            )

    def test_allows_same_provider_in_different_environments(self, provider):
        live_configuration = create_payment_provider_routing_configuration(
            provider=provider,
            environment=ENVIRONMENT.LIVE,
        )
        test_configuration = create_payment_provider_routing_configuration(
            provider=provider,
            environment=ENVIRONMENT.TEST,
        )

        assert live_configuration.pk != test_configuration.pk
        assert MODEL.objects.filter(provider=provider).count() == 2


@pytest.mark.django_db
class TestUpdatePaymentProviderRoutingConfiguration:
    def test_updates_multiple_fields(self, configuration):
        updated = update_payment_provider_routing_configuration(
            configuration.pk,
            priority=10,
            weight=8,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=False,
            metadata={"updated": True},
        )

        configuration.refresh_from_db()

        assert updated.pk == configuration.pk
        assert configuration.priority == 10
        assert configuration.weight == 8
        assert configuration.routing_strategy == STRATEGY.WEIGHTED
        assert configuration.is_enabled is False
        assert configuration.metadata == {"updated": True}

    def test_updates_using_uuid_string(self, configuration):
        updated = update_payment_provider_routing_configuration(
            str(configuration.pk),
            priority=15,
        )

        assert updated.priority == 15

    def test_preserves_unspecified_fields(self, configuration):
        original_weight = configuration.weight
        original_strategy = configuration.routing_strategy
        original_metadata = configuration.metadata.copy()

        update_payment_provider_routing_configuration(
            configuration.pk,
            priority=20,
        )

        configuration.refresh_from_db()

        assert configuration.priority == 20
        assert configuration.weight == original_weight
        assert configuration.routing_strategy == original_strategy
        assert configuration.metadata == original_metadata

    def test_returns_configuration_when_no_fields_are_supplied(
        self,
        configuration,
    ):
        updated = update_payment_provider_routing_configuration(
            configuration.pk,
        )

        assert updated.pk == configuration.pk

    def test_rejects_invalid_configuration_uuid(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_configuration(
                "invalid",
                priority=10,
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_rejects_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_configuration(
                uuid.uuid4(),
                priority=10,
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_rejects_immutable_fields(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_configuration(
                configuration.pk,
                id=uuid.uuid4(),
            )

        assert "immutable_fields" in exc_info.value.message_dict

    def test_rejects_provider_id_reassignment(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_configuration(
                configuration.pk,
                provider_id=uuid.uuid4(),
            )

        assert "unknown_fields" in exc_info.value.message_dict

    def test_rejects_unknown_fields(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_configuration(
                configuration.pk,
                unknown_option=True,
            )

        assert "unknown_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("is_enabled", "true"),
            ("is_failover_enabled", 0),
            ("priority", True),
            ("weight", "4"),
            ("request_timeout_seconds", 20.5),
            ("max_retry_attempts", -1),
            ("retry_delay_seconds", False),
            ("min_health_score", -5),
        ],
    )
    def test_rejects_invalid_field_types_and_negative_values(
        self,
        configuration,
        field,
        value,
    ):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                configuration.pk,
                **{field: value},
            )

    def test_rejects_invalid_model_field_values(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                configuration.pk,
                weight=0,
            )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                configuration.pk,
                request_timeout_seconds=0,
            )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                configuration.pk,
                min_health_score=101,
            )

    def test_rejects_non_dictionary_metadata(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                configuration.pk,
                metadata=["invalid"],
            )

    def test_normalizes_none_metadata(self, configuration):
        updated = update_payment_provider_routing_configuration(
            configuration.pk,
            metadata=None,
        )

        assert updated.metadata == {}

    def test_rejects_duplicate_provider_environment(self, configuration):
        another_configuration = create_configuration(
            environment=ENVIRONMENT.TEST,
        )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_configuration(
                another_configuration.pk,
                provider=configuration.provider,
                environment=configuration.environment,
            )


@pytest.mark.django_db
class TestDeletePaymentProviderRoutingConfiguration:
    def test_deletes_configuration(self, configuration):
        configuration_id = configuration.pk

        result = delete_payment_provider_routing_configuration(
            configuration_id
        )

        assert result is True
        assert not MODEL.objects.filter(pk=configuration_id).exists()

    def test_accepts_uuid_string(self, configuration):
        result = delete_payment_provider_routing_configuration(
            str(configuration.pk)
        )

        assert result is True
        assert not MODEL.objects.filter(pk=configuration.pk).exists()

    def test_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_routing_configuration("invalid")

        assert "configuration_id" in exc_info.value.message_dict

    def test_rejects_nonexistent_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_routing_configuration(uuid.uuid4())

        assert "configuration_id" in exc_info.value.message_dict


@pytest.mark.django_db
class TestConfigurationRetrievalAndListing:
    def test_gets_configuration_detail(self, configuration):
        result = get_payment_provider_routing_configuration_detail(
            configuration.pk
        )

        assert result.pk == configuration.pk

    def test_detail_returns_none_for_invalid_uuid(self):
        assert get_payment_provider_routing_configuration_detail(
            "invalid"
        ) is None

    def test_gets_configuration_for_provider_and_environment(
        self,
        configuration,
    ):
        result = get_payment_provider_routing_configuration_for_provider(
            configuration.provider_id,
            configuration.environment,
        )

        assert result.pk == configuration.pk

    def test_provider_environment_lookup_returns_none_when_missing(
        self,
        provider,
    ):
        result = get_payment_provider_routing_configuration_for_provider(
            provider.pk,
            ENVIRONMENT.TEST,
        )

        assert result is None

    def test_lists_configurations_with_filters(self):
        first = create_configuration(
            environment=ENVIRONMENT.LIVE,
            priority=10,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            priority=20,
        )

        results = list_payment_provider_routing_configurations(
            environment=ENVIRONMENT.LIVE,
        )

        assert list(results) == [first]

    def test_lists_configurations_by_provider(self, configuration):
        other_configuration = create_configuration()

        results = list_payment_provider_routing_configurations_by_provider(
            configuration.provider_id
        )

        assert configuration in results
        assert other_configuration not in results

    def test_provider_listing_returns_empty_for_invalid_uuid(self):
        results = list_payment_provider_routing_configurations_by_provider(
            "invalid"
        )

        assert list(results) == []

    def test_lists_configurations_by_environment(self):
        live = create_configuration(environment=ENVIRONMENT.LIVE)
        create_configuration(environment=ENVIRONMENT.TEST)

        results = list_payment_provider_routing_configurations_by_environment(
            ENVIRONMENT.LIVE
        )

        assert list(results) == [live]

    def test_environment_listing_can_filter_enabled_state(self):
        enabled = create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=False,
        )

        results = list_payment_provider_routing_configurations_by_environment(
            ENVIRONMENT.TEST,
            is_enabled=True,
        )

        assert list(results) == [enabled]

    def test_environment_listing_returns_empty_for_invalid_environment(self):
        results = list_payment_provider_routing_configurations_by_environment(
            "INVALID"
        )

        assert list(results) == []

    def test_lists_configurations_by_strategy(self):
        weighted = create_configuration(
            routing_strategy=STRATEGY.WEIGHTED,
        )
        create_configuration(
            routing_strategy=STRATEGY.PRIORITY,
        )

        results = list_payment_provider_routing_configurations_by_strategy(
            STRATEGY.WEIGHTED
        )

        assert list(results) == [weighted]

    def test_strategy_listing_supports_environment_and_enabled_filters(self):
        matching = create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.HEALTH_BASED,
            is_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            routing_strategy=STRATEGY.HEALTH_BASED,
            is_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.HEALTH_BASED,
            is_enabled=False,
        )

        results = list_payment_provider_routing_configurations_by_strategy(
            STRATEGY.HEALTH_BASED,
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
        )

        assert list(results) == [matching]

    def test_strategy_listing_returns_empty_for_invalid_strategy(self):
        results = list_payment_provider_routing_configurations_by_strategy(
            "INVALID"
        )

        assert list(results) == []

    def test_lists_enabled_configurations(self):
        enabled = create_configuration(is_enabled=True)
        create_configuration(is_enabled=False)

        results = list_enabled_payment_provider_routing_configurations()

        assert list(results) == [enabled]

    def test_enabled_listing_supports_environment_and_strategy(self):
        matching = create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.PRIORITY,
            is_enabled=True,
        )

        results = list_enabled_payment_provider_routing_configurations(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.WEIGHTED,
        )

        assert list(results) == [matching]

    def test_lists_disabled_configurations(self):
        disabled = create_configuration(is_enabled=False)
        create_configuration(is_enabled=True)

        results = list_disabled_payment_provider_routing_configurations()

        assert list(results) == [disabled]

    def test_disabled_listing_supports_environment(self):
        matching = create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=False,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            is_enabled=False,
        )

        results = list_disabled_payment_provider_routing_configurations(
            environment=ENVIRONMENT.TEST,
        )

        assert list(results) == [matching]

    def test_lists_failover_enabled_configurations(self):
        enabled = create_configuration(
            is_enabled=True,
            is_failover_enabled=True,
        )
        create_configuration(
            is_enabled=True,
            is_failover_enabled=False,
        )
        create_configuration(
            is_enabled=False,
            is_failover_enabled=True,
        )

        results = list_failover_enabled_payment_provider_routing_configurations()

        assert list(results) == [enabled]

    def test_failover_listing_can_include_disabled_configurations(self):
        disabled = create_configuration(
            is_enabled=False,
            is_failover_enabled=True,
        )

        results = list_failover_enabled_payment_provider_routing_configurations(
            is_enabled=False,
        )

        assert list(results) == [disabled]

    def test_lists_weighted_configurations(self):
        weighted = create_configuration(
            routing_strategy=STRATEGY.WEIGHTED,
        )
        create_configuration(routing_strategy=STRATEGY.PRIORITY)

        results = list_weighted_payment_provider_routing_configurations()

        assert list(results) == [weighted]

    def test_lists_health_based_configurations(self):
        health_based = create_configuration(
            routing_strategy=STRATEGY.HEALTH_BASED,
        )
        create_configuration(routing_strategy=STRATEGY.PRIORITY)

        results = list_health_based_payment_provider_routing_configurations()

        assert list(results) == [health_based]

    def test_strategy_shortcuts_support_environment_and_enabled_filters(self):
        matching = create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=False,
        )

        results = list_weighted_payment_provider_routing_configurations(
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
        )

        assert list(results) == [matching]

    def test_searches_configurations(self):
        matching = create_configuration(
            routing_strategy=STRATEGY.WEIGHTED,
        )
        create_configuration(
            routing_strategy=STRATEGY.PRIORITY,
        )

        results = search_payment_provider_routing_configuration_records(
            "WEIGHTED"
        )

        assert list(results) == [matching]

    def test_search_supports_environment_enabled_and_limit(self):
        first = create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
            routing_strategy=STRATEGY.WEIGHTED,
            priority=1,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
            routing_strategy=STRATEGY.WEIGHTED,
            priority=2,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            is_enabled=False,
            routing_strategy=STRATEGY.WEIGHTED,
            priority=3,
        )

        results = search_payment_provider_routing_configuration_records(
            "WEIGHTED",
            environment=ENVIRONMENT.TEST,
            is_enabled=True,
            order_by="priority",
            limit=1,
        )

        assert list(results) == [first]

    def test_returns_optimized_queryset(self, configuration):
        queryset = get_payment_provider_routing_configuration_queryset_for_service(
            provider_id=configuration.provider_id,
        )

        assert queryset.count() == 1
        assert queryset.select_related("provider").query.select_related

    def test_listing_supports_selector_filters_and_limit(self):
        first = create_configuration(priority=1)
        create_configuration(priority=2)

        results = list_payment_provider_routing_configurations(
            min_priority=1,
            max_priority=2,
            order_by="priority",
            limit=1,
        )

        assert list(results) == [first]


@pytest.mark.django_db
class TestConfigurationExistenceAndAggregates:
    def test_checks_configuration_existence(self, configuration):
        assert payment_provider_routing_configuration_is_existing(
            configuration.pk
        ) is True

    def test_existence_accepts_uuid_string(self, configuration):
        assert payment_provider_routing_configuration_is_existing(
            str(configuration.pk)
        ) is True

    def test_existence_returns_false_for_unknown_uuid(self):
        assert payment_provider_routing_configuration_is_existing(
            uuid.uuid4()
        ) is False

    def test_existence_returns_false_for_invalid_uuid(self):
        assert payment_provider_routing_configuration_is_existing(
            "invalid"
        ) is False

    def test_checks_provider_environment_existence(self, configuration):
        assert payment_provider_routing_configuration_exists_for_provider_environment(
            configuration.provider_id,
            configuration.environment,
        ) is True

    def test_provider_environment_existence_returns_false_when_missing(
        self,
        provider,
    ):
        assert payment_provider_routing_configuration_exists_for_provider_environment(
            provider.pk,
            ENVIRONMENT.TEST,
        ) is False

    def test_provider_environment_existence_returns_false_for_invalid_input(
        self,
        provider,
    ):
        assert payment_provider_routing_configuration_exists_for_provider_environment(
            "invalid",
            ENVIRONMENT.LIVE,
        ) is False
        assert payment_provider_routing_configuration_exists_for_provider_environment(
            provider.pk,
            None,
        ) is False

    def test_counts_all_configurations(self):
        create_configuration()
        create_configuration()
        create_configuration()

        assert count_matching_payment_provider_routing_configurations() == 3

    def test_counts_using_filters(self):
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=True,
            is_failover_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=False,
            is_failover_enabled=True,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            routing_strategy=STRATEGY.PRIORITY,
            is_enabled=True,
            is_failover_enabled=False,
        )

        assert count_matching_payment_provider_routing_configurations(
            environment=ENVIRONMENT.LIVE,
            routing_strategy=STRATEGY.WEIGHTED,
            is_enabled=True,
            is_failover_enabled=True,
        ) == 1

    def test_count_supports_search(self):
        create_configuration(
            routing_strategy=STRATEGY.WEIGHTED,
        )
        create_configuration(
            routing_strategy=STRATEGY.PRIORITY,
        )

        assert count_matching_payment_provider_routing_configurations(
            search="WEIGHTED",
        ) == 1

    def test_gets_matching_configuration_ids(self):
        first = create_configuration(priority=1)
        second = create_configuration(priority=2)

        ids = get_matching_payment_provider_routing_configuration_ids(
            order_by="priority",
        )

        assert list(ids) == [first.pk, second.pk]

    def test_configuration_ids_support_filters_and_limit(self):
        first = create_configuration(
            environment=ENVIRONMENT.TEST,
            priority=1,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            priority=2,
        )

        ids = get_matching_payment_provider_routing_configuration_ids(
            environment=ENVIRONMENT.TEST,
            limit=1,
        )

        assert list(ids) == [first.pk]


@pytest.mark.django_db
class TestConfigurationFieldValues:
    def test_gets_multiple_field_values(self):
        configuration = create_configuration(
            priority=12,
            weight=4,
            routing_strategy=STRATEGY.WEIGHTED,
        )

        values = get_payment_provider_routing_configuration_field_values(
            ["id", "priority", "weight", "routing_strategy"],
        )

        assert list(values) == [
            {
                "id": configuration.pk,
                "priority": 12,
                "weight": 4,
                "routing_strategy": STRATEGY.WEIGHTED,
            }
        ]

    def test_accepts_single_field_name(self, configuration):
        values = get_payment_provider_routing_configuration_field_values(
            "priority",
        )

        assert list(values) == [{"priority": configuration.priority}]

    def test_field_values_support_filters(self):
        matching = create_configuration(
            environment=ENVIRONMENT.TEST,
            priority=7,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            priority=8,
        )

        values = get_payment_provider_routing_configuration_field_values(
            ["id", "priority"],
            environment=ENVIRONMENT.TEST,
        )

        assert list(values) == [
            {"id": matching.pk, "priority": 7}
        ]

    @pytest.mark.parametrize("fields", [None, [], (), {}])
    def test_invalid_or_empty_fields_return_empty_values_queryset(self, fields):
        values = get_payment_provider_routing_configuration_field_values(
            fields,
        )

        assert list(values) == []

    def test_gets_flat_field_values_list(self):
        first = create_configuration(priority=1)
        second = create_configuration(priority=2)

        values = get_payment_provider_routing_configuration_field_values_list(
            "priority",
            order_by="priority",
        )

        assert list(values) == [1, 2]
        assert first.priority == 1
        assert second.priority == 2

    def test_values_list_supports_non_flat_mode(self, configuration):
        values = get_payment_provider_routing_configuration_field_values_list(
            "priority",
            flat=False,
        )

        assert list(values) == [(configuration.priority,)]

    def test_values_list_supports_filters_and_limit(self):
        first = create_configuration(
            environment=ENVIRONMENT.TEST,
            priority=1,
        )
        create_configuration(
            environment=ENVIRONMENT.TEST,
            priority=2,
        )
        create_configuration(
            environment=ENVIRONMENT.LIVE,
            priority=3,
        )

        values = get_payment_provider_routing_configuration_field_values_list(
            "id",
            environment=ENVIRONMENT.TEST,
            order_by="priority",
            limit=1,
        )

        assert list(values) == [first.pk]

    def test_invalid_values_list_field_falls_back_to_ids(self, configuration):
        values = get_payment_provider_routing_configuration_field_values_list(
            None,
        )

        assert list(values) == [configuration.pk]

    def test_blank_values_list_field_returns_empty_queryset(self, configuration):
        values = get_payment_provider_routing_configuration_field_values_list(
            "   ",
        )

        assert list(values) == []


@pytest.mark.django_db
class TestConfigurationStateOperations:
    def test_enables_disabled_configuration(self, configuration):
        configuration.is_enabled = False
        configuration.save()

        updated = enable_payment_provider_routing_configuration(
            configuration.pk
        )

        configuration.refresh_from_db()

        assert updated.is_enabled is True
        assert configuration.is_enabled is True

    def test_enable_is_idempotent(self, configuration):
        updated = enable_payment_provider_routing_configuration(
            configuration.pk
        )

        assert updated.is_enabled is True

    def test_disables_enabled_configuration(self, configuration):
        updated = disable_payment_provider_routing_configuration(
            configuration.pk
        )

        configuration.refresh_from_db()

        assert updated.is_enabled is False
        assert configuration.is_enabled is False

    def test_disable_is_idempotent(self, configuration):
        configuration.is_enabled = False
        configuration.save()

        updated = disable_payment_provider_routing_configuration(
            configuration.pk
        )

        assert updated.is_enabled is False

    def test_enables_failover(self, configuration):
        configuration.is_failover_enabled = False
        configuration.save()

        updated = enable_payment_provider_routing_failover(
            configuration.pk
        )

        configuration.refresh_from_db()

        assert updated.is_failover_enabled is True
        assert configuration.is_failover_enabled is True

    def test_enable_failover_is_idempotent(self, configuration):
        updated = enable_payment_provider_routing_failover(
            configuration.pk
        )

        assert updated.is_failover_enabled is True

    def test_disables_failover(self, configuration):
        updated = disable_payment_provider_routing_failover(
            configuration.pk
        )

        configuration.refresh_from_db()

        assert updated.is_failover_enabled is False
        assert configuration.is_failover_enabled is False

    def test_disable_failover_is_idempotent(self, configuration):
        configuration.is_failover_enabled = False
        configuration.save()

        updated = disable_payment_provider_routing_failover(
            configuration.pk
        )

        assert updated.is_failover_enabled is False

    def test_state_operations_reject_missing_configuration(self):
        with pytest.raises(ValidationError):
            enable_payment_provider_routing_configuration(uuid.uuid4())

        with pytest.raises(ValidationError):
            disable_payment_provider_routing_configuration(uuid.uuid4())

        with pytest.raises(ValidationError):
            enable_payment_provider_routing_failover(uuid.uuid4())

        with pytest.raises(ValidationError):
            disable_payment_provider_routing_failover(uuid.uuid4())

    def test_state_operations_reject_invalid_uuid(self):
        with pytest.raises(ValidationError):
            enable_payment_provider_routing_configuration("invalid")

        with pytest.raises(ValidationError):
            disable_payment_provider_routing_failover("invalid")


@pytest.mark.django_db
class TestConfigurationFieldUpdateOperations:
    def test_changes_routing_strategy(self, configuration):
        updated = change_payment_provider_routing_strategy(
            configuration.pk,
            STRATEGY.WEIGHTED,
        )

        configuration.refresh_from_db()

        assert updated.routing_strategy == STRATEGY.WEIGHTED
        assert configuration.routing_strategy == STRATEGY.WEIGHTED

    def test_rejects_invalid_routing_strategy(self, configuration):
        with pytest.raises(ValidationError):
            change_payment_provider_routing_strategy(
                configuration.pk,
                "INVALID",
            )

    def test_updates_priority(self, configuration):
        updated = update_payment_provider_routing_priority(
            configuration.pk,
            15,
        )

        configuration.refresh_from_db()

        assert updated.priority == 15
        assert configuration.priority == 15

    def test_rejects_invalid_priority(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_priority(
                configuration.pk,
                -1,
            )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_priority(
                configuration.pk,
                "high",
            )

    def test_updates_weight(self, configuration):
        updated = update_payment_provider_routing_weight(
            configuration.pk,
            9,
        )

        configuration.refresh_from_db()

        assert updated.weight == 9
        assert configuration.weight == 9

    def test_rejects_zero_weight(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_weight(
                configuration.pk,
                0,
            )

    def test_updates_request_timeout(self, configuration):
        updated = update_payment_provider_routing_request_timeout(
            configuration.pk,
            60,
        )

        configuration.refresh_from_db()

        assert updated.request_timeout_seconds == 60
        assert configuration.request_timeout_seconds == 60

    def test_rejects_zero_request_timeout(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_request_timeout(
                configuration.pk,
                0,
            )

    def test_updates_both_retry_settings(self, configuration):
        updated = update_payment_provider_routing_retry_configuration(
            configuration.pk,
            max_retry_attempts=5,
            retry_delay_seconds=4,
        )

        configuration.refresh_from_db()

        assert updated.max_retry_attempts == 5
        assert updated.retry_delay_seconds == 4
        assert configuration.max_retry_attempts == 5
        assert configuration.retry_delay_seconds == 4

    def test_updates_only_supplied_retry_setting(self, configuration):
        original_delay = configuration.retry_delay_seconds

        updated = update_payment_provider_routing_retry_configuration(
            configuration.pk,
            max_retry_attempts=6,
        )

        configuration.refresh_from_db()

        assert updated.max_retry_attempts == 6
        assert configuration.retry_delay_seconds == original_delay

    def test_retry_update_with_no_values_is_no_op(self, configuration):
        updated = update_payment_provider_routing_retry_configuration(
            configuration.pk,
        )

        assert updated.max_retry_attempts == configuration.max_retry_attempts
        assert updated.retry_delay_seconds == configuration.retry_delay_seconds

    def test_rejects_invalid_retry_values(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_retry_configuration(
                configuration.pk,
                max_retry_attempts=-1,
            )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_retry_configuration(
                configuration.pk,
                retry_delay_seconds="later",
            )

    def test_updates_minimum_health_score(self, configuration):
        updated = update_payment_provider_routing_minimum_health_score(
            configuration.pk,
            85,
        )

        configuration.refresh_from_db()

        assert updated.min_health_score == 85
        assert configuration.min_health_score == 85

    def test_accepts_health_score_boundaries(self, configuration):
        update_payment_provider_routing_minimum_health_score(
            configuration.pk,
            100,
        )
        configuration.refresh_from_db()
        assert configuration.min_health_score == 100

        update_payment_provider_routing_minimum_health_score(
            configuration.pk,
            0,
        )
        configuration.refresh_from_db()
        assert configuration.min_health_score == 0

    def test_rejects_health_score_above_maximum(self, configuration):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_minimum_health_score(
                configuration.pk,
                101,
            )

    def test_field_update_operations_reject_missing_configuration(self):
        operations = [
            lambda: change_payment_provider_routing_strategy(
                uuid.uuid4(),
                STRATEGY.WEIGHTED,
            ),
            lambda: update_payment_provider_routing_priority(
                uuid.uuid4(),
                10,
            ),
            lambda: update_payment_provider_routing_weight(
                uuid.uuid4(),
                2,
            ),
            lambda: update_payment_provider_routing_request_timeout(
                uuid.uuid4(),
                20,
            ),
            lambda: update_payment_provider_routing_retry_configuration(
                uuid.uuid4(),
                max_retry_attempts=3,
            ),
            lambda: update_payment_provider_routing_minimum_health_score(
                uuid.uuid4(),
                50,
            ),
        ]

        for operation in operations:
            with pytest.raises(ValidationError):
                operation()


@pytest.mark.django_db
class TestConfigurationMetadataOperations:
    def test_replaces_metadata(self, configuration):
        updated = replace_payment_provider_routing_configuration_metadata(
            configuration.pk,
            {"environment": "production", "region": "west"},
        )

        configuration.refresh_from_db()

        assert updated.metadata == {
            "environment": "production",
            "region": "west",
        }
        assert configuration.metadata == updated.metadata

    def test_replacing_metadata_with_none_clears_it(self, configuration):
        replace_payment_provider_routing_configuration_metadata(
            configuration.pk,
            None,
        )

        configuration.refresh_from_db()

        assert configuration.metadata == {}

    def test_rejects_non_dictionary_replacement(self, configuration):
        with pytest.raises(ValidationError):
            replace_payment_provider_routing_configuration_metadata(
                configuration.pk,
                ["invalid"],
            )

    def test_merges_metadata_without_removing_existing_keys(self, configuration):
        configuration.metadata = {
            "region": "north",
            "currency": "NGN",
        }
        configuration.save()

        updated = merge_payment_provider_routing_configuration_metadata(
            configuration.pk,
            {"currency": "USD", "priority_group": "primary"},
        )

        configuration.refresh_from_db()

        assert updated.metadata == {
            "region": "north",
            "currency": "USD",
            "priority_group": "primary",
        }
        assert configuration.metadata == updated.metadata

    def test_merge_adds_metadata_to_empty_dictionary(self, configuration):
        updated = merge_payment_provider_routing_configuration_metadata(
            configuration.pk,
            {"source": "admin"},
        )

        assert updated.metadata == {"source": "admin"}

    def test_rejects_non_dictionary_merge(self, configuration):
        with pytest.raises(ValidationError):
            merge_payment_provider_routing_configuration_metadata(
                configuration.pk,
                "invalid",
            )

    def test_removes_one_metadata_key_using_string(self, configuration):
        configuration.metadata = {
            "region": "west",
            "currency": "NGN",
        }
        configuration.save()

        updated = remove_payment_provider_routing_configuration_metadata_keys(
            configuration.pk,
            "region",
        )

        configuration.refresh_from_db()

        assert updated.metadata == {"currency": "NGN"}
        assert configuration.metadata == {"currency": "NGN"}

    def test_removes_multiple_metadata_keys(self, configuration):
        configuration.metadata = {
            "region": "west",
            "currency": "NGN",
            "provider_group": "primary",
        }
        configuration.save()

        updated = remove_payment_provider_routing_configuration_metadata_keys(
            configuration.pk,
            ["region", "currency"],
        )

        assert updated.metadata == {"provider_group": "primary"}

    @pytest.mark.parametrize(
        "keys",
        [
            123,
            None,
            {},
            ["valid", ""],
            ["valid", None],
        ],
    )
    def test_rejects_invalid_metadata_key_inputs(self, configuration, keys):
        with pytest.raises(ValidationError):
            remove_payment_provider_routing_configuration_metadata_keys(
                configuration.pk,
                keys,
            )

    def test_removing_nonexistent_key_is_no_op(self, configuration):
        configuration.metadata = {"region": "west"}
        configuration.save()

        updated = remove_payment_provider_routing_configuration_metadata_keys(
            configuration.pk,
            "missing",
        )

        assert updated.metadata == {"region": "west"}

    def test_metadata_operations_reject_missing_configuration(self):
        operations = [
            lambda: replace_payment_provider_routing_configuration_metadata(
                uuid.uuid4(),
                {},
            ),
            lambda: merge_payment_provider_routing_configuration_metadata(
                uuid.uuid4(),
                {},
            ),
            lambda: remove_payment_provider_routing_configuration_metadata_keys(
                uuid.uuid4(),
                "region",
            ),
        ]

        for operation in operations:
            with pytest.raises(ValidationError):
                operation()

    def test_metadata_operations_reject_invalid_uuid(self):
        with pytest.raises(ValidationError):
            replace_payment_provider_routing_configuration_metadata(
                "invalid",
                {},
            )


@pytest.mark.django_db
class TestConfigurationServicePersistence:
    def test_create_persists_configuration(self, provider):
        configuration = create_payment_provider_routing_configuration(
            provider=provider,
            environment=ENVIRONMENT.TEST,
            metadata={"created_by": "test"},
        )

        stored = MODEL.objects.get(pk=configuration.pk)

        assert stored.provider_id == provider.pk
        assert stored.environment == ENVIRONMENT.TEST
        assert stored.metadata == {"created_by": "test"}

    def test_update_persists_changes(self, configuration):
        update_payment_provider_routing_configuration(
            configuration.pk,
            priority=25,
            metadata={"updated": True},
        )

        stored = MODEL.objects.get(pk=configuration.pk)

        assert stored.priority == 25
        assert stored.metadata == {"updated": True}

    def test_partial_update_does_not_change_unrelated_fields(
        self,
        configuration,
    ):
        original_values = {
            "weight": configuration.weight,
            "routing_strategy": configuration.routing_strategy,
            "is_enabled": configuration.is_enabled,
            "request_timeout_seconds": configuration.request_timeout_seconds,
        }

        update_payment_provider_routing_configuration(
            configuration.pk,
            priority=33,
        )

        stored = MODEL.objects.get(pk=configuration.pk)

        assert stored.priority == 33
        assert stored.weight == original_values["weight"]
        assert stored.routing_strategy == original_values["routing_strategy"]
        assert stored.is_enabled == original_values["is_enabled"]
        assert (
            stored.request_timeout_seconds
            == original_values["request_timeout_seconds"]
        )

    def test_updated_at_is_persisted_on_update(self, configuration):
        previous_updated_at = configuration.updated_at

        updated = update_payment_provider_routing_configuration(
            configuration.pk,
            priority=50,
        )

        assert updated.updated_at >= previous_updated_at

    def test_string_representation_contains_provider_and_environment(
        self,
        configuration,
    ):
        expected = (
            f"{configuration.provider.name} - "
            f"{configuration.environment} Routing Configuration"
        )

        assert str(configuration) == expected

    def test_configuration_can_be_deleted_without_deleting_provider(
        self,
        configuration,
    ):
        provider = configuration.provider

        delete_payment_provider_routing_configuration(configuration.pk)

        assert not MODEL.objects.filter(pk=configuration.pk).exists()
        assert provider.__class__.objects.filter(pk=provider.pk).exists()