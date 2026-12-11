import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_environment_selector import (
    ALLOWED_ENVIRONMENT_ORDERING_FIELDS,
    DEFAULT_ENVIRONMENT_ORDERING,
    _normalize_environment_id,
    _normalize_ordering,
    count_payment_provider_environments,
    get_active_payment_provider_environments,
    get_custom_payment_provider_environments,
    get_inactive_payment_provider_environments,
    get_live_payment_provider_environments,
    get_payment_provider_environment,
    get_payment_provider_environment_by_code,
    get_payment_provider_environment_by_id,
    get_payment_provider_environment_by_name,
    get_payment_provider_environment_ids,
    get_payment_provider_environment_queryset,
    get_payment_provider_environment_types,
    get_payment_provider_environment_values,
    get_payment_provider_environments,
    get_payment_provider_environments_by_type,
    get_system_payment_provider_environments,
    get_test_payment_provider_environments,
    payment_provider_environment_exists,
    search_payment_provider_environments,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderEnvironmentSelectorNormalization:
    def test_normalizes_uuid_instance(self):
        environment = PaymentProviderEnvironmentFactory()

        assert _normalize_environment_id(environment.pk) == environment.pk

    def test_normalizes_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        assert _normalize_environment_id(str(environment.pk)) == environment.pk

    @pytest.mark.parametrize("value", [None, "", "invalid", 123, object()])
    def test_invalid_environment_id_returns_none(self, value):
        assert _normalize_environment_id(value) is None

    def test_default_ordering_is_defined(self):
        assert DEFAULT_ENVIRONMENT_ORDERING == ("display_order", "name", "id")

    def test_allowed_ordering_fields_include_model_fields(self):
        expected = {
            "id",
            "code",
            "name",
            "environment_type",
            "is_test",
            "is_live",
            "is_active",
            "is_system",
            "display_order",
            "created_at",
            "updated_at",
        }

        assert ALLOWED_ENVIRONMENT_ORDERING_FIELDS == expected

    def test_normalize_ordering_defaults_when_none(self):
        assert _normalize_ordering(None) == DEFAULT_ENVIRONMENT_ORDERING

    def test_normalize_ordering_accepts_string(self):
        assert _normalize_ordering("name") == ("name",)

    def test_normalize_ordering_accepts_tuple(self):
        assert _normalize_ordering(("display_order", "-name")) == (
            "display_order",
            "-name",
        )

    def test_normalize_ordering_accepts_list(self):
        assert _normalize_ordering(["name", "-created_at"]) == (
            "name",
            "-created_at",
        )

    def test_normalize_ordering_strips_whitespace(self):
        assert _normalize_ordering([" name ", " -created_at "]) == (
            "name",
            "-created_at",
        )

    @pytest.mark.parametrize("value", [1, object(), True])
    def test_normalize_ordering_rejects_unsupported_input_type(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering(value)

    @pytest.mark.parametrize("value", [[], (), ["name", ""], ["   "]])
    def test_normalize_ordering_rejects_empty_fields(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering(value)

    @pytest.mark.parametrize(
        "value",
        [
            "unsupported",
            "-unsupported",
            "metadata",
            "description",
            "name__icontains",
        ],
    )
    def test_normalize_ordering_rejects_unsupported_fields(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering(value)


class TestPaymentProviderEnvironmentBaseQueryset:
    def test_returns_queryset(self):
        PaymentProviderEnvironmentFactory()

        queryset = get_payment_provider_environment_queryset()

        assert queryset.model is PaymentProviderEnvironment
        assert queryset.count() == 1

    def test_optimize_argument_is_supported(self):
        PaymentProviderEnvironmentFactory()

        queryset = get_payment_provider_environment_queryset(optimize=True)

        assert queryset.model is PaymentProviderEnvironment

    def test_returns_all_environments(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        queryset = get_payment_provider_environment_queryset()

        assert set(queryset) == {first, second}


class TestGetPaymentProviderEnvironments:
    def test_returns_all_environments(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments()

        assert set(results) == {first, second}

    def test_filters_by_code_case_insensitively(self):
        environment = PaymentProviderEnvironmentFactory(code="sandbox-east")

        results = get_payment_provider_environments(code="SANDBOX-EAST")

        assert list(results) == [environment]

    def test_filters_by_name_case_insensitively(self):
        environment = PaymentProviderEnvironmentFactory(name="Sandbox East")

        results = get_payment_provider_environments(name="sandbox east")

        assert list(results) == [environment]

    def test_filters_by_environment_type(self):
        environment = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )
        PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        assert list(results) == [environment]

    @pytest.mark.parametrize(
        ("field", "value", "factory_values"),
        [
            ("is_test", False, {"is_test": False, "is_live": True,
                                "environment_type": PaymentProviderEnvironment.EnvironmentType.PRODUCTION}),
            ("is_live", True, {"is_test": False, "is_live": True,
                               "environment_type": PaymentProviderEnvironment.EnvironmentType.PRODUCTION}),
            ("is_active", False, {"is_active": False}),
            ("is_system", True, {"is_system": True}),
            ("display_order", 20, {"display_order": 20}),
        ],
    )
    def test_filters_by_boolean_and_display_fields(
        self,
        field,
        value,
        factory_values,
    ):
        environment = PaymentProviderEnvironmentFactory(**factory_values)
        PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments(**{field: value})

        assert list(results) == [environment]

    def test_filters_by_display_order_range(self):
        low = PaymentProviderEnvironmentFactory(display_order=2)
        middle = PaymentProviderEnvironmentFactory(display_order=5)
        PaymentProviderEnvironmentFactory(display_order=10)

        results = get_payment_provider_environments(
            min_display_order=3,
            max_display_order=7,
        )

        assert list(results) == [middle]
        assert low not in results

    def test_filters_by_search_across_code_name_and_description(self):
        by_code = PaymentProviderEnvironmentFactory(
            code="special-code",
            name="First Environment",
        )
        by_name = PaymentProviderEnvironmentFactory(
            code="second-code",
            name="Special Environment",
        )
        by_description = PaymentProviderEnvironmentFactory(
            code="third-code",
            name="Third Environment",
            description="Contains special description text",
        )
        PaymentProviderEnvironmentFactory(
            code="unrelated",
            name="Unrelated Environment",
            description="No match",
        )

        results = get_payment_provider_environments(search="special")

        assert set(results) == {by_code, by_name, by_description}

    def test_blank_search_is_ignored(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments(search="   ")

        assert set(results) == {first, second}

    def test_filters_by_created_timestamp_boundaries(self):
        environment = PaymentProviderEnvironmentFactory()
        later = timezone.now()

        results = get_payment_provider_environments(
            created_after=environment.created_at,
            created_before=later,
        )

        assert list(results) == [environment]

    def test_filters_by_updated_timestamp_boundaries(self):
        environment = PaymentProviderEnvironmentFactory()
        later = timezone.now()

        results = get_payment_provider_environments(
            updated_after=environment.updated_at,
            updated_before=later,
        )

        assert list(results) == [environment]

    def test_supports_explicit_ordering(self):
        zulu = PaymentProviderEnvironmentFactory(
            code="zulu-code",
            name="Zulu",
            display_order=1,
        )
        alpha = PaymentProviderEnvironmentFactory(
            code="alpha-code",
            name="Alpha",
            display_order=2,
        )

        results = list(get_payment_provider_environments(order_by="name"))

        assert results == [alpha, zulu]

    def test_default_ordering_is_preserved_when_ordering_is_omitted(self):
        later = PaymentProviderEnvironmentFactory(
            code="later",
            name="Later",
            display_order=10,
        )
        first = PaymentProviderEnvironmentFactory(
            code="first",
            name="First",
            display_order=1,
        )

        results = list(get_payment_provider_environments())

        assert results.index(first) < results.index(later)

    def test_limit_restricts_results(self):
        first = PaymentProviderEnvironmentFactory(display_order=1)
        PaymentProviderEnvironmentFactory(display_order=2)
        PaymentProviderEnvironmentFactory(display_order=3)

        results = get_payment_provider_environments(limit=1)

        assert list(results) == [first]

    def test_zero_limit_returns_no_results(self):
        PaymentProviderEnvironmentFactory()

        assert list(get_payment_provider_environments(limit=0)) == []

    @pytest.mark.parametrize("limit", [-1, 1.5, True, "2"])
    def test_invalid_limit_raises_value_error(self, limit):
        with pytest.raises(ValueError):
            get_payment_provider_environments(limit=limit)

    def test_optimize_argument_is_supported(self):
        environment = PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments(optimize=True)

        assert list(results) == [environment]


class TestPaymentProviderEnvironmentLookup:
    def test_get_by_uuid_instance(self):
        environment = PaymentProviderEnvironmentFactory()

        result = get_payment_provider_environment(environment.pk)

        assert result == environment

    def test_get_by_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        result = get_payment_provider_environment(str(environment.pk))

        assert result == environment

    def test_get_by_id_alias(self):
        environment = PaymentProviderEnvironmentFactory()

        assert get_payment_provider_environment_by_id(environment.pk) == environment

    def test_invalid_uuid_returns_none(self):
        assert get_payment_provider_environment("invalid-id") is None

    def test_missing_uuid_returns_none(self):
        environment = PaymentProviderEnvironmentFactory()

        assert get_payment_provider_environment(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_get_by_code_case_insensitively(self):
        environment = PaymentProviderEnvironmentFactory(code="production-east")

        assert get_payment_provider_environment_by_code(
            "PRODUCTION-EAST"
        ) == environment

    @pytest.mark.parametrize("code", [None, "", "   ", 123])
    def test_invalid_code_returns_none(self, code):
        assert get_payment_provider_environment_by_code(code) is None

    def test_get_by_name_case_insensitively(self):
        environment = PaymentProviderEnvironmentFactory(name="Production East")

        assert get_payment_provider_environment_by_name(
            "production east"
        ) == environment

    @pytest.mark.parametrize("name", [None, "", "   ", 123])
    def test_invalid_name_returns_none(self, name):
        assert get_payment_provider_environment_by_name(name) is None

    def test_lookup_returns_none_when_record_does_not_exist(self):
        assert get_payment_provider_environment_by_code("missing-code") is None
        assert get_payment_provider_environment_by_name("Missing Name") is None


class TestPaymentProviderEnvironmentTypeSelectors:
    def test_get_by_type(self):
        staging = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )
        PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments_by_type(
            PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        assert list(results) == [staging]

    def test_get_by_type_can_filter_active_status(self):
        active = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
        )

        results = get_payment_provider_environments_by_type(
            PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
        )

        assert list(results) == [active]

    def test_missing_type_returns_empty_queryset(self):
        PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environments_by_type(None)

        assert list(results) == []

    def test_type_selector_supports_custom_ordering(self):
        zulu = PaymentProviderEnvironmentFactory(
            code="zulu-type",
            name="Zulu Type",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        alpha = PaymentProviderEnvironmentFactory(
            code="alpha-type",
            name="Alpha Type",
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )

        results = list(
            get_payment_provider_environments_by_type(
                PaymentProviderEnvironment.EnvironmentType.TEST,
                order_by="name",
            )
        )

        assert results == [alpha, zulu]


class TestPaymentProviderEnvironmentStatusSelectors:
    def test_active_selector_returns_only_active_environments(self):
        active = PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        assert list(get_active_payment_provider_environments()) == [active]

    def test_active_selector_filters_by_type(self):
        active_test = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        results = get_active_payment_provider_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )

        assert list(results) == [active_test]

    def test_active_selector_filters_by_processing_mode(self):
        production = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )
        PaymentProviderEnvironmentFactory()

        results = get_active_payment_provider_environments(
            is_test=False,
            is_live=True,
        )

        assert list(results) == [production]

    def test_inactive_selector_returns_only_inactive_environments(self):
        inactive = PaymentProviderEnvironmentFactory(is_active=False)
        PaymentProviderEnvironmentFactory(is_active=True)

        assert list(get_inactive_payment_provider_environments()) == [inactive]

    def test_inactive_selector_filters_by_type(self):
        inactive_staging = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
        )

        results = get_inactive_payment_provider_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        assert list(results) == [inactive_staging]

    def test_test_selector_returns_only_non_live_environments(self):
        test_environment = PaymentProviderEnvironmentFactory()
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        assert list(get_test_payment_provider_environments()) == [test_environment]

    def test_test_selector_can_filter_active_status_and_type(self):
        inactive = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.SANDBOX,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.SANDBOX,
            is_active=True,
        )

        results = get_test_payment_provider_environments(
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.SANDBOX,
        )

        assert list(results) == [inactive]

    def test_live_selector_returns_only_live_environments(self):
        live = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )
        PaymentProviderEnvironmentFactory()

        assert list(get_live_payment_provider_environments()) == [live]

    def test_live_selector_can_filter_active_status(self):
        inactive = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
            is_active=True,
        )

        results = get_live_payment_provider_environments(is_active=False)

        assert list(results) == [inactive]

    def test_system_selector_returns_only_system_environments(self):
        system = PaymentProviderEnvironmentFactory(is_system=True)
        PaymentProviderEnvironmentFactory(is_system=False)

        assert list(get_system_payment_provider_environments()) == [system]

    def test_system_selector_can_filter_active_status(self):
        inactive_system = PaymentProviderEnvironmentFactory(
            is_system=True,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(is_system=True, is_active=True)

        results = get_system_payment_provider_environments(is_active=False)

        assert list(results) == [inactive_system]

    def test_custom_selector_returns_only_non_system_environments(self):
        custom = PaymentProviderEnvironmentFactory(is_system=False)
        PaymentProviderEnvironmentFactory(is_system=True)

        assert list(get_custom_payment_provider_environments()) == [custom]

    def test_custom_selector_can_filter_active_status(self):
        inactive_custom = PaymentProviderEnvironmentFactory(
            is_system=False,
            is_active=False,
        )
        PaymentProviderEnvironmentFactory(is_system=False, is_active=True)

        results = get_custom_payment_provider_environments(is_active=False)

        assert list(results) == [inactive_custom]


class TestSearchPaymentProviderEnvironments:
    def test_search_matches_code(self):
        environment = PaymentProviderEnvironmentFactory(
            code="special-code",
            name="Unrelated Name",
        )

        results = search_payment_provider_environments("special-code")

        assert list(results) == [environment]

    def test_search_matches_name(self):
        environment = PaymentProviderEnvironmentFactory(
            code="unrelated-code",
            name="Special Environment",
        )

        results = search_payment_provider_environments("special")

        assert list(results) == [environment]

    def test_search_matches_description(self):
        environment = PaymentProviderEnvironmentFactory(
            code="unrelated-code",
            name="Unrelated Name",
            description="Supports special payment processing",
        )

        results = search_payment_provider_environments("special payment")

        assert list(results) == [environment]

    def test_search_is_case_insensitive(self):
        environment = PaymentProviderEnvironmentFactory(
            code="case-sensitive-code",
            name="Case Sensitive Name",
        )

        results = search_payment_provider_environments("CASE SENSITIVE")

        assert list(results) == [environment]

    def test_search_can_filter_by_status_and_type(self):
        match = PaymentProviderEnvironmentFactory(
            code="target-code",
            name="Target Environment",
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            code="target-inactive",
            name="Target Inactive",
            is_active=False,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            code="target-staging",
            name="Target Staging",
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        results = search_payment_provider_environments(
            "target",
            is_active=True,
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )

        assert list(results) == [match]

    def test_search_can_filter_processing_modes_and_system_status(self):
        match = PaymentProviderEnvironmentFactory(
            code="live-system",
            name="Live System",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
            is_system=True,
        )
        PaymentProviderEnvironmentFactory(
            code="live-custom",
            name="Live Custom",
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
            is_system=False,
        )

        results = search_payment_provider_environments(
            "live",
            is_test=False,
            is_live=True,
            is_system=True,
        )

        assert list(results) == [match]

    @pytest.mark.parametrize("search_term", [None, "", "   ", 123])
    def test_invalid_or_blank_search_returns_empty_queryset(self, search_term):
        PaymentProviderEnvironmentFactory()

        results = search_payment_provider_environments(search_term)

        assert list(results) == []

    def test_search_supports_custom_ordering(self):
        zulu = PaymentProviderEnvironmentFactory(
            code="search-zulu",
            name="Search Zulu",
        )
        alpha = PaymentProviderEnvironmentFactory(
            code="search-alpha",
            name="Search Alpha",
        )

        results = list(
            search_payment_provider_environments(
                "search",
                order_by="name",
            )
        )

        assert results == [alpha, zulu]

    def test_search_supports_limit(self):
        first = PaymentProviderEnvironmentFactory(
            code="limited-first",
            name="Limited First",
            display_order=1,
        )
        PaymentProviderEnvironmentFactory(
            code="limited-second",
            name="Limited Second",
            display_order=2,
        )

        results = search_payment_provider_environments(
            "limited",
            limit=1,
        )

        assert list(results) == [first]

    def test_search_zero_limit_returns_empty_queryset(self):
        PaymentProviderEnvironmentFactory(
            code="zero-limit",
            name="Zero Limit",
        )

        assert list(
            search_payment_provider_environments("zero", limit=0)
        ) == []

    @pytest.mark.parametrize("limit", [-1, 1.5, True, "2"])
    def test_search_invalid_limit_raises_value_error(self, limit):
        with pytest.raises(ValueError):
            search_payment_provider_environments("environment", limit=limit)


class TestPaymentProviderEnvironmentExistence:
    def test_exists_by_uuid(self):
        environment = PaymentProviderEnvironmentFactory()

        assert payment_provider_environment_exists(
            environment_id=environment.pk
        )

    def test_exists_by_uuid_string(self):
        environment = PaymentProviderEnvironmentFactory()

        assert payment_provider_environment_exists(
            environment_id=str(environment.pk)
        )

    def test_exists_by_code_case_insensitively(self):
        PaymentProviderEnvironmentFactory(code="exists-code")

        assert payment_provider_environment_exists(code="EXISTS-CODE")

    def test_exists_by_name_case_insensitively(self):
        PaymentProviderEnvironmentFactory(name="Exists Name")

        assert payment_provider_environment_exists(name="exists name")

    def test_exists_with_multiple_identifiers(self):
        environment = PaymentProviderEnvironmentFactory()

        assert payment_provider_environment_exists(
            environment_id=environment.pk,
            code=environment.code,
            name=environment.name,
        )

    def test_multiple_identifiers_must_match_same_record(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        assert not payment_provider_environment_exists(
            code=first.code,
            name=second.name,
        )

    def test_exclude_id_excludes_matching_environment(self):
        environment = PaymentProviderEnvironmentFactory()

        assert not payment_provider_environment_exists(
            code=environment.code,
            exclude_id=environment.pk,
        )

    def test_exclude_id_does_not_exclude_other_environment(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        assert payment_provider_environment_exists(
            code=first.code,
            exclude_id=second.pk,
        )

    def test_invalid_environment_id_returns_false(self):
        assert not payment_provider_environment_exists(
            environment_id="invalid-id"
        )

    def test_invalid_exclude_id_returns_false(self):
        environment = PaymentProviderEnvironmentFactory()

        assert not payment_provider_environment_exists(
            code=environment.code,
            exclude_id="invalid-id",
        )

    def test_blank_code_returns_false(self):
        assert not payment_provider_environment_exists(code="   ")

    def test_blank_name_returns_false(self):
        assert not payment_provider_environment_exists(name="   ")

    def test_no_identifiers_returns_false(self):
        assert not payment_provider_environment_exists()


class TestCountPaymentProviderEnvironments:
    def test_counts_all_environments(self):
        PaymentProviderEnvironmentFactory()
        PaymentProviderEnvironmentFactory()
        PaymentProviderEnvironmentFactory()

        assert count_payment_provider_environments() == 3

    def test_counts_by_environment_type(self):
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )

        assert count_payment_provider_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
        ) == 2

    def test_counts_by_processing_mode(self):
        PaymentProviderEnvironmentFactory()
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        assert count_payment_provider_environments(
            is_test=False,
            is_live=True,
        ) == 1

    def test_counts_by_active_status(self):
        PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        assert count_payment_provider_environments(is_active=True) == 2

    def test_counts_by_system_status(self):
        PaymentProviderEnvironmentFactory(is_system=True)
        PaymentProviderEnvironmentFactory(is_system=False)
        PaymentProviderEnvironmentFactory(is_system=True)

        assert count_payment_provider_environments(is_system=True) == 2

    def test_combines_multiple_filters(self):
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=True,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=False,
            is_system=True,
        )
        PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            is_active=True,
            is_system=True,
        )

        assert count_payment_provider_environments(
            environment_type=PaymentProviderEnvironment.EnvironmentType.TEST,
            is_active=True,
            is_system=True,
        ) == 1


class TestPaymentProviderEnvironmentTypesAndValues:
    def test_returns_all_environment_type_choices(self):
        choices = get_payment_provider_environment_types()

        assert choices == PaymentProviderEnvironment.EnvironmentType.choices
        assert {value for value, _label in choices} == {
            "DEVELOPMENT",
            "TEST",
            "SANDBOX",
            "STAGING",
            "PRODUCTION",
        }

    def test_get_environment_ids_returns_all_ids(self):
        first = PaymentProviderEnvironmentFactory()
        second = PaymentProviderEnvironmentFactory()

        assert set(get_payment_provider_environment_ids()) == {
            first.pk,
            second.pk,
        }

    def test_get_environment_ids_filters_by_active_status(self):
        active = PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        assert list(
            get_payment_provider_environment_ids(is_active=True)
        ) == [active.pk]

    def test_get_environment_ids_filters_by_type_and_processing_mode(self):
        production = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )
        PaymentProviderEnvironmentFactory()

        results = get_payment_provider_environment_ids(
            environment_type=PaymentProviderEnvironment.EnvironmentType.PRODUCTION,
            is_test=False,
            is_live=True,
        )

        assert list(results) == [production.pk]

    def test_default_values_projection_contains_expected_fields(self):
        environment = PaymentProviderEnvironmentFactory()

        results = list(get_payment_provider_environment_values())

        assert results == [
            {
                "id": environment.pk,
                "code": environment.code,
                "name": environment.name,
                "environment_type": environment.environment_type,
                "is_test": environment.is_test,
                "is_live": environment.is_live,
                "is_active": environment.is_active,
                "is_system": environment.is_system,
                "display_order": environment.display_order,
            }
        ]

    def test_values_accepts_single_field_string(self):
        environment = PaymentProviderEnvironmentFactory()

        results = list(
            get_payment_provider_environment_values(fields="name")
        )

        assert results == [{"name": environment.name}]

    def test_values_accepts_multiple_fields(self):
        environment = PaymentProviderEnvironmentFactory()

        results = list(
            get_payment_provider_environment_values(
                fields=("code", "name", "is_active")
            )
        )

        assert results == [
            {
                "code": environment.code,
                "name": environment.name,
                "is_active": environment.is_active,
            }
        ]

    def test_values_can_filter_by_active_status(self):
        active = PaymentProviderEnvironmentFactory(is_active=True)
        PaymentProviderEnvironmentFactory(is_active=False)

        results = list(
            get_payment_provider_environment_values(
                fields=("id", "name"),
                is_active=True,
            )
        )

        assert results == [{"id": active.pk, "name": active.name}]

    def test_values_can_filter_by_environment_type(self):
        staging = PaymentProviderEnvironmentFactory(
            environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
        )
        PaymentProviderEnvironmentFactory()

        results = list(
            get_payment_provider_environment_values(
                fields="name",
                environment_type=PaymentProviderEnvironment.EnvironmentType.STAGING,
            )
        )

        assert results == [{"name": staging.name}]

    def test_values_rejects_invalid_fields_type(self):
        with pytest.raises(ValueError):
            get_payment_provider_environment_values(fields=123)

    def test_values_rejects_empty_fields(self):
        with pytest.raises(ValueError):
            get_payment_provider_environment_values(fields=[])

    def test_values_rejects_unknown_fields(self):
        with pytest.raises(ValueError):
            get_payment_provider_environment_values(
                fields=("name", "unknown_field")
            )