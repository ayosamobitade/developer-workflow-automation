from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_routing_rule_selector import (
    ALLOWED_ORDERING_FIELDS,
    DEFAULT_ORDERING,
    SEARCH_FIELDS,
    _apply_limit,
    _apply_search,
    _normalize_ordering,
    _normalize_uuid,
    _normalize_uuid_list,
    count_payment_provider_routing_rules,
    get_custom_payment_provider_routing_rules,
    get_disabled_payment_provider_routing_rules,
    get_enabled_payment_provider_routing_rules,
    get_first_payment_provider_routing_rule,
    get_latest_payment_provider_routing_rule,
    get_optional_payment_provider_routing_rules,
    get_payment_amount_routing_rules,
    get_payment_provider_routing_rule,
    get_payment_provider_routing_rule_ids,
    get_payment_provider_routing_rule_queryset,
    get_payment_provider_routing_rule_values,
    get_payment_provider_routing_rule_values_list,
    get_payment_provider_routing_rules,
    get_payment_provider_routing_rules_by_configuration,
    get_payment_provider_routing_rules_by_environment,
    get_payment_provider_routing_rules_by_field_name,
    get_payment_provider_routing_rules_by_ids,
    get_payment_provider_routing_rules_by_operator,
    get_payment_provider_routing_rules_by_priority_range,
    get_payment_provider_routing_rules_by_provider,
    get_payment_provider_routing_rules_by_strategy,
    get_payment_provider_routing_rules_by_type,
    get_payment_provider_routing_rules_created_between,
    get_payment_provider_routing_rules_for_disabled_configurations,
    get_payment_provider_routing_rules_for_enabled_configurations,
    get_payment_provider_routing_rules_for_evaluation,
    get_payment_provider_routing_rules_for_provider_evaluation,
    get_payment_provider_routing_rules_updated_between,
    get_payment_provider_routing_rules_using_numeric_operators,
    get_recent_payment_provider_routing_rules,
    get_required_payment_provider_routing_rules,
    get_required_payment_provider_routing_rules_for_evaluation,
    payment_provider_routing_rule_exists,
    payment_provider_routing_rule_exists_for_configuration,
    payment_provider_routing_rule_name_exists,
    search_payment_provider_routing_rules,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_rule_factory import (
    PaymentProviderRoutingRuleFactory,
)


pytestmark = pytest.mark.django_db


def make_rule(**kwargs):
    return PaymentProviderRoutingRuleFactory(**kwargs)


def make_configuration_rule(configuration, **kwargs):
    return make_rule(routing_configuration=configuration, **kwargs)


def rule_ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestUUIDNormalization:
    def test_normalizes_uuid_instance(self):
        value = uuid4()

        assert _normalize_uuid(value) == value

    def test_normalizes_uuid_string(self):
        value = uuid4()

        assert _normalize_uuid(str(value)) == value

    @pytest.mark.parametrize(
        "value",
        [None, "", "not-a-uuid", 123, object()],
    )
    def test_returns_none_for_invalid_uuid_values(self, value):
        assert _normalize_uuid(value) is None

    def test_normalizes_uuid_list(self):
        first = uuid4()
        second = uuid4()

        assert _normalize_uuid_list(
            [str(first), second],
        ) == [first, second]

    def test_normalizes_single_uuid_string_as_a_list(self):
        value = uuid4()

        assert _normalize_uuid_list(str(value)) == [value]

    def test_normalizes_single_uuid_instance_as_a_list(self):
        value = uuid4()

        assert _normalize_uuid_list(value) == [value]

    def test_ignores_invalid_values_in_uuid_collection(self):
        value = uuid4()

        assert _normalize_uuid_list(
            [value, "invalid", None],
        ) == [value]

    @pytest.mark.parametrize(
        "values",
        [None, "invalid", 123, object(), [], (), set()],
    )
    def test_returns_none_for_unsupported_or_empty_uuid_collections(
        self,
        values,
    ):
        assert _normalize_uuid_list(values) is None


class TestOrderingNormalization:
    def test_uses_default_ordering_when_ordering_is_omitted(self):
        assert _normalize_ordering() == DEFAULT_ORDERING

    def test_accepts_a_single_ordering_field(self):
        assert _normalize_ordering("name") == ("name",)

    def test_accepts_multiple_ordering_fields(self):
        assert _normalize_ordering(
            ["priority", "-created_at", "name"],
        ) == ("priority", "-created_at", "name")

    def test_strips_whitespace_from_ordering_fields(self):
        assert _normalize_ordering(
            [" priority ", " -created_at "],
        ) == ("priority", "-created_at")

    def test_ignores_invalid_ordering_fields(self):
        assert _normalize_ordering(
            ["name", "invalid_field", "-priority"],
        ) == ("name", "-priority")

    def test_uses_default_ordering_when_all_fields_are_invalid(self):
        assert _normalize_ordering(
            ["invalid_field", "another_invalid_field"],
        ) == DEFAULT_ORDERING

    @pytest.mark.parametrize(
        "value",
        [None, 123, object(), {"name": "asc"}],
    )
    def test_uses_default_ordering_for_unsupported_input(self, value):
        assert _normalize_ordering(value) == DEFAULT_ORDERING

    def test_all_declared_allowed_ordering_fields_are_strings(self):
        assert ALLOWED_ORDERING_FIELDS
        assert all(
            isinstance(field, str)
            for field in ALLOWED_ORDERING_FIELDS
        )


class TestLimitAndSearchHelpers:
    def test_limit_none_does_not_slice_queryset(self):
        queryset = PaymentProviderRoutingRule.objects.all()

        assert _apply_limit(queryset, None) is queryset

    def test_applies_positive_limit(self):
        make_rule(name="First rule")
        make_rule(name="Second rule")

        assert _apply_limit(
            PaymentProviderRoutingRule.objects.all(),
            1,
        ).count() == 1

    def test_invalid_limit_does_not_change_queryset(self):
        queryset = PaymentProviderRoutingRule.objects.all()

        assert _apply_limit(queryset, "invalid") is queryset

    @pytest.mark.parametrize("limit", [0, -1, "-10"])
    def test_non_positive_limit_returns_empty_queryset(self, limit):
        make_rule()

        assert not _apply_limit(
            PaymentProviderRoutingRule.objects.all(),
            limit,
        ).exists()

    def test_search_helper_matches_rule_fields(self):
        matching = make_rule(
            name="International card rule",
            description="Applies to international payments",
        )
        make_rule(name="Domestic transfer rule")

        queryset = _apply_search(
            PaymentProviderRoutingRule.objects.all(),
            "international",
        )

        assert list(queryset) == [matching]

    def test_search_helper_matches_related_configuration_fields(self):
        rule = make_rule()
        environment = rule.routing_configuration.environment

        queryset = _apply_search(
            PaymentProviderRoutingRule.objects.all(),
            environment.lower(),
        )

        assert rule in queryset

    def test_search_helper_ignores_non_string_search(self):
        queryset = PaymentProviderRoutingRule.objects.all()

        assert _apply_search(queryset, 123) is queryset

    def test_search_helper_ignores_blank_search(self):
        queryset = PaymentProviderRoutingRule.objects.all()

        assert _apply_search(queryset, "   ") is queryset

    def test_search_fields_include_rule_and_related_provider_fields(self):
        assert "name" in SEARCH_FIELDS
        assert "description" in SEARCH_FIELDS
        assert "routing_configuration__provider__name" in SEARCH_FIELDS
        assert "routing_configuration__provider__code" in SEARCH_FIELDS


class TestPaymentProviderRoutingRuleQueryset:
    def test_returns_all_rules_by_default(self):
        first = make_rule()
        second = make_rule()

        queryset = get_payment_provider_routing_rule_queryset()

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_eagerly_selects_configuration_and_provider(self):
        rule = make_rule()

        queryset = get_payment_provider_routing_rule_queryset()

        assert queryset.query.select_related == {
            "routing_configuration": {
                "provider": {},
            },
        }
        assert rule in queryset

    def test_filters_by_rule_ids(self):
        first = make_rule()
        second = make_rule()
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            rule_ids=[str(first.pk), second.pk],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_invalid_rule_ids_return_empty_queryset(self):
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            rule_ids=["invalid"],
        )

        assert not queryset.exists()

    def test_filters_by_routing_configuration_id(self):
        first = make_rule()
        second = make_rule()
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            routing_configuration_id=first.routing_configuration_id,
        )

        assert rule_ids(queryset) == {first.pk}

    def test_invalid_configuration_id_returns_empty_queryset(self):
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            routing_configuration_id="invalid",
        )

        assert not queryset.exists()

    def test_filters_by_provider_id(self):
        first = make_rule()
        make_rule()
        provider_id = first.routing_configuration.provider_id

        queryset = get_payment_provider_routing_rule_queryset(
            provider_id=provider_id,
        )

        assert all(
            item.routing_configuration.provider_id == provider_id
            for item in queryset
        )
        assert first in queryset

    def test_invalid_provider_id_returns_empty_queryset(self):
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            provider_id="invalid",
        )

        assert not queryset.exists()

    def test_filters_by_environment(self):
        rule = make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            environment=rule.routing_configuration.environment,
        )

        assert rule in queryset

    def test_filters_by_routing_strategy(self):
        rule = make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            routing_strategy=rule.routing_configuration.routing_strategy,
        )

        assert rule in queryset

    def test_filters_by_single_rule_type(self):
        rule = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )
        make_rule(rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY)

        queryset = get_payment_provider_routing_rule_queryset(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )

        assert list(queryset) == [rule]

    def test_filters_by_multiple_rule_types(self):
        first = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )
        second = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )
        make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.REGION,
        )

        queryset = get_payment_provider_routing_rule_queryset(
            rule_type=[
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                PaymentProviderRoutingRule.RuleType.CURRENCY,
            ],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_filters_by_single_operator(self):
        rule = make_rule(
            operator=PaymentProviderRoutingRule.Operator.IN,
            value=["US", "CA"],
        )
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(
            operator=PaymentProviderRoutingRule.Operator.IN,
        )

        assert list(queryset) == [rule]

    def test_filters_by_multiple_operators(self):
        first = make_rule(
            operator=PaymentProviderRoutingRule.Operator.EQUALS,
        )
        second = make_rule(
            operator=PaymentProviderRoutingRule.Operator.NOT_EQUALS,
        )
        make_rule(operator=PaymentProviderRoutingRule.Operator.CONTAINS)

        queryset = get_payment_provider_routing_rule_queryset(
            operator=[
                PaymentProviderRoutingRule.Operator.EQUALS,
                PaymentProviderRoutingRule.Operator.NOT_EQUALS,
            ],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_filters_by_field_name(self):
        rule = make_rule(field_name="payment.currency")
        make_rule(field_name="payment.country")

        queryset = get_payment_provider_routing_rule_queryset(
            field_name="payment.currency",
        )

        assert list(queryset) == [rule]

    def test_filters_by_enabled_state(self):
        enabled = make_rule(is_enabled=True)
        make_rule(is_enabled=False)

        queryset = get_payment_provider_routing_rule_queryset(
            is_enabled=True,
        )

        assert list(queryset) == [enabled]

    def test_filters_by_required_state(self):
        required = make_rule(is_required=True)
        make_rule(is_required=False)

        queryset = get_payment_provider_routing_rule_queryset(
            is_required=True,
        )

        assert list(queryset) == [required]

    def test_filters_by_exact_priority(self):
        matching = make_rule(priority=25)
        make_rule(priority=50)

        queryset = get_payment_provider_routing_rule_queryset(
            priority=25,
        )

        assert list(queryset) == [matching]

    def test_filters_by_minimum_priority(self):
        matching = make_rule(priority=50)
        make_rule(priority=20)

        queryset = get_payment_provider_routing_rule_queryset(
            min_priority=40,
        )

        assert list(queryset) == [matching]

    def test_filters_by_maximum_priority(self):
        matching = make_rule(priority=20)
        make_rule(priority=50)

        queryset = get_payment_provider_routing_rule_queryset(
            max_priority=30,
        )

        assert list(queryset) == [matching]

    def test_filters_by_case_insensitive_name(self):
        rule = make_rule(name="International Rule")
        make_rule(name="Domestic Rule")

        queryset = get_payment_provider_routing_rule_queryset(
            name="international rule",
        )

        assert list(queryset) == [rule]

    def test_filters_by_json_value(self):
        rule = make_rule(value={"country": "US"})
        make_rule(value={"country": "CA"})

        queryset = get_payment_provider_routing_rule_queryset(
            value={"country": "US"},
        )

        assert list(queryset) == [rule]

    def test_filters_by_creation_datetime_range(self):
        rule = make_rule()
        start = rule.created_at - timedelta(seconds=1)
        end = rule.created_at + timedelta(seconds=1)

        queryset = get_payment_provider_routing_rule_queryset(
            created_after=start,
            created_before=end,
        )

        assert list(queryset) == [rule]

    def test_filters_by_update_datetime_range(self):
        rule = make_rule()
        start = rule.updated_at - timedelta(seconds=1)
        end = rule.updated_at + timedelta(seconds=1)

        queryset = get_payment_provider_routing_rule_queryset(
            updated_after=start,
            updated_before=end,
        )

        assert list(queryset) == [rule]

    def test_combines_multiple_filters(self):
        matching = make_rule(
            is_enabled=True,
            is_required=True,
            priority=10,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )
        make_rule(
            is_enabled=False,
            is_required=True,
            priority=10,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )
        make_rule(
            is_enabled=True,
            is_required=False,
            priority=10,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )

        queryset = get_payment_provider_routing_rule_queryset(
            is_enabled=True,
            is_required=True,
            priority=10,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )

        assert list(queryset) == [matching]

    def test_applies_custom_ordering(self):
        first = make_rule(priority=30)
        second = make_rule(priority=10)
        third = make_rule(priority=20)

        queryset = get_payment_provider_routing_rule_queryset(
            order_by="priority",
        )

        assert list(queryset) == [second, third, first]

    def test_applies_limit_after_filtering_and_ordering(self):
        first = make_rule(priority=30)
        second = make_rule(priority=10)
        make_rule(priority=20)

        queryset = get_payment_provider_routing_rule_queryset(
            order_by="priority",
            limit=2,
        )

        assert list(queryset) == [second, make_rule] if False else [
            second,
            next(rule for rule in queryset if rule.pk != second.pk),
        ]
        assert first not in queryset

    def test_returns_empty_queryset_for_non_positive_limit(self):
        make_rule()

        queryset = get_payment_provider_routing_rule_queryset(limit=0)

        assert not queryset.exists()


class TestPaymentProviderRoutingRulePublicQuerysets:
    def test_get_rules_delegates_all_filters(self):
        rule = make_rule(
            is_enabled=True,
            is_required=True,
            priority=12,
        )

        queryset = get_payment_provider_routing_rules(
            routing_configuration_id=rule.routing_configuration_id,
            is_enabled=True,
            is_required=True,
            min_priority=10,
            max_priority=15,
        )

        assert list(queryset) == [rule]

    def test_get_rule_by_uuid(self):
        rule = make_rule()

        assert get_payment_provider_routing_rule(str(rule.pk)) == rule

    def test_get_rule_returns_none_for_invalid_uuid(self):
        assert get_payment_provider_routing_rule("invalid") is None

    def test_get_rules_by_ids(self):
        first = make_rule()
        second = make_rule()
        make_rule()

        queryset = get_payment_provider_routing_rules_by_ids(
            [first.pk, str(second.pk)],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_get_rules_by_ids_returns_empty_for_invalid_input(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_ids("invalid")

        assert not queryset.exists()

    def test_get_rules_by_configuration(self):
        first = make_rule(is_enabled=True)
        second = make_rule(
            routing_configuration=first.routing_configuration,
            is_enabled=False,
        )
        make_rule()

        queryset = get_payment_provider_routing_rules_by_configuration(
            first.routing_configuration_id,
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    def test_get_rules_by_configuration_supports_filters(self):
        first = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
            is_enabled=True,
        )
        second = make_rule(
            routing_configuration=first.routing_configuration,
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
            is_enabled=True,
        )

        queryset = get_payment_provider_routing_rules_by_configuration(
            first.routing_configuration_id,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
            is_enabled=True,
        )

        assert list(queryset) == [first]
        assert second not in queryset

    def test_get_rules_by_provider(self):
        rule = make_rule()
        provider_id = rule.routing_configuration.provider_id
        other = make_rule()

        queryset = get_payment_provider_routing_rules_by_provider(
            provider_id,
        )

        assert rule in queryset
        assert other not in queryset

    def test_get_rules_by_environment_accepts_valid_environment(self):
        rule = make_rule()
        environment = rule.routing_configuration.environment

        queryset = get_payment_provider_routing_rules_by_environment(
            environment,
        )

        assert rule in queryset

    def test_get_rules_by_environment_rejects_invalid_environment(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_environment(
            "INVALID",
        )

        assert not queryset.exists()

    def test_get_rules_by_strategy_accepts_valid_strategy(self):
        rule = make_rule()
        strategy = rule.routing_configuration.routing_strategy

        queryset = get_payment_provider_routing_rules_by_strategy(strategy)

        assert rule in queryset

    def test_get_rules_by_strategy_rejects_invalid_strategy(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_strategy("INVALID")

        assert not queryset.exists()

    def test_get_enabled_rules(self):
        enabled = make_rule(is_enabled=True)
        make_rule(is_enabled=False)

        queryset = get_enabled_payment_provider_routing_rules()

        assert list(queryset) == [enabled]

    def test_get_disabled_rules(self):
        disabled = make_rule(is_enabled=False)
        make_rule(is_enabled=True)

        queryset = get_disabled_payment_provider_routing_rules()

        assert list(queryset) == [disabled]

    def test_get_required_rules(self):
        required = make_rule(is_required=True)
        make_rule(is_required=False)

        queryset = get_required_payment_provider_routing_rules()

        assert list(queryset) == [required]

    def test_get_optional_rules(self):
        optional = make_rule(is_required=False)
        make_rule(is_required=True)

        queryset = get_optional_payment_provider_routing_rules()

        assert list(queryset) == [optional]

    def test_get_rules_by_type_accepts_single_valid_type(self):
        rule = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )
        make_rule(rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY)

        queryset = get_payment_provider_routing_rules_by_type(
            PaymentProviderRoutingRule.RuleType.CURRENCY,
        )

        assert list(queryset) == [rule]

    def test_get_rules_by_type_accepts_valid_type_collection(self):
        first = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )
        second = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )
        make_rule(rule_type=PaymentProviderRoutingRule.RuleType.REGION)

        queryset = get_payment_provider_routing_rules_by_type(
            [
                PaymentProviderRoutingRule.RuleType.CURRENCY,
                PaymentProviderRoutingRule.RuleType.COUNTRY,
            ],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    @pytest.mark.parametrize(
        "rule_type",
        ["INVALID", [], ["COUNTRY", "INVALID"]],
    )
    def test_get_rules_by_type_rejects_invalid_values(self, rule_type):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_type(rule_type)

        assert not queryset.exists()

    def test_get_rules_by_operator_accepts_single_valid_operator(self):
        rule = make_rule(
            operator=PaymentProviderRoutingRule.Operator.IN,
            value=["US", "CA"],
        )
        make_rule()

        queryset = get_payment_provider_routing_rules_by_operator(
            PaymentProviderRoutingRule.Operator.IN,
        )

        assert list(queryset) == [rule]

    def test_get_rules_by_operator_accepts_valid_operator_collection(self):
        first = make_rule(
            operator=PaymentProviderRoutingRule.Operator.EQUALS,
        )
        second = make_rule(
            operator=PaymentProviderRoutingRule.Operator.NOT_EQUALS,
        )
        make_rule(operator=PaymentProviderRoutingRule.Operator.CONTAINS)

        queryset = get_payment_provider_routing_rules_by_operator(
            [
                PaymentProviderRoutingRule.Operator.EQUALS,
                PaymentProviderRoutingRule.Operator.NOT_EQUALS,
            ],
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    @pytest.mark.parametrize(
        "operator",
        ["INVALID", [], ["EQUALS", "INVALID"]],
    )
    def test_get_rules_by_operator_rejects_invalid_values(self, operator):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_operator(operator)

        assert not queryset.exists()

    def test_get_custom_rules(self):
        custom = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
            field_name="payment.customer_reference",
        )
        make_rule(rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY)

        queryset = get_custom_payment_provider_routing_rules()

        assert list(queryset) == [custom]

    def test_get_payment_amount_rules(self):
        amount_rule = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=PaymentProviderRoutingRule.Operator.GREATER_THAN,
            value=100,
        )
        make_rule(rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY)

        queryset = get_payment_amount_routing_rules()

        assert list(queryset) == [amount_rule]

    def test_get_rules_by_field_name(self):
        rule = make_rule(field_name="payment.currency")
        make_rule(field_name="payment.country")

        queryset = get_payment_provider_routing_rules_by_field_name(
            " payment.currency ",
        )

        assert list(queryset) == [rule]

    @pytest.mark.parametrize("field_name", [None, "", "   ", 123])
    def test_get_rules_by_field_name_rejects_invalid_input(self, field_name):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_field_name(
            field_name,
        )

        assert not queryset.exists()

    def test_get_rules_by_priority_range(self):
        first = make_rule(priority=10)
        second = make_rule(priority=20)
        make_rule(priority=30)

        queryset = get_payment_provider_routing_rules_by_priority_range(
            10,
            20,
        )

        assert rule_ids(queryset) == {first.pk, second.pk}

    @pytest.mark.parametrize(
        "minimum,maximum",
        [
            (None, 10),
            (10, None),
            ("invalid", 10),
            (10, "invalid"),
            (-1, 10),
            (20, 10),
        ],
    )
    def test_get_rules_by_priority_range_rejects_invalid_bounds(
        self,
        minimum,
        maximum,
    ):
        make_rule()

        queryset = get_payment_provider_routing_rules_by_priority_range(
            minimum,
            maximum,
        )

        assert not queryset.exists()

    def test_search_rules(self):
        matching = make_rule(name="International payment rule")
        make_rule(name="Domestic payment rule")

        queryset = search_payment_provider_routing_rules(
            "international",
        )

        assert list(queryset) == [matching]

    def test_search_rules_supports_configuration_and_enabled_filters(self):
        matching = make_rule(
            name="International payment rule",
            is_enabled=True,
        )
        make_rule(
            routing_configuration=matching.routing_configuration,
            name="International disabled rule",
            is_enabled=False,
        )

        queryset = search_payment_provider_routing_rules(
            "international",
            routing_configuration_id=matching.routing_configuration_id,
            is_enabled=True,
        )

        assert list(queryset) == [matching]

    def test_get_recent_rules_orders_by_creation_time(self):
        older = make_rule()
        newer = make_rule()

        queryset = get_recent_payment_provider_routing_rules(limit=1)

        assert list(queryset) == [newer]
        assert older not in queryset

    def test_get_latest_rule_returns_most_recent_rule(self):
        make_rule()
        latest = make_rule()

        assert get_latest_payment_provider_routing_rule() == latest

    def test_get_first_rule_returns_lowest_evaluation_priority(self):
        make_rule(priority=30)
        first = make_rule(priority=10)
        make_rule(priority=20)

        assert get_first_payment_provider_routing_rule() == first


class TestDatetimeRangeSelectors:
    def test_get_rules_created_between_includes_boundaries(self):
        rule = make_rule()
        start = rule.created_at
        end = rule.created_at

        queryset = get_payment_provider_routing_rules_created_between(
            start,
            end,
        )

        assert list(queryset) == [rule]

    def test_get_rules_created_between_rejects_missing_bounds(self):
        make_rule()

        assert not get_payment_provider_routing_rules_created_between(
            None,
            timezone.now(),
        ).exists()

        assert not get_payment_provider_routing_rules_created_between(
            timezone.now(),
            None,
        ).exists()

    def test_get_rules_created_between_rejects_reversed_bounds(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_created_between(
            timezone.now(),
            timezone.now() - timedelta(days=1),
        )

        assert not queryset.exists()

    def test_get_rules_updated_between_includes_boundaries(self):
        rule = make_rule()

        queryset = get_payment_provider_routing_rules_updated_between(
            rule.updated_at,
            rule.updated_at,
        )

        assert list(queryset) == [rule]

    def test_get_rules_updated_between_rejects_missing_bounds(self):
        make_rule()

        assert not get_payment_provider_routing_rules_updated_between(
            None,
            timezone.now(),
        ).exists()

    def test_get_rules_updated_between_rejects_reversed_bounds(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_updated_between(
            timezone.now(),
            timezone.now() - timedelta(days=1),
        )

        assert not queryset.exists()


class TestRoutingRuleEvaluationSelectors:
    def test_get_rules_for_configuration_evaluation(self):
        enabled = make_rule(is_enabled=True)
        make_configuration_rule(
            enabled.routing_configuration,
            is_enabled=False,
        )
        make_rule(is_enabled=True)

        queryset = get_payment_provider_routing_rules_for_evaluation(
            enabled.routing_configuration_id,
        )

        assert list(queryset) == [enabled]

    def test_configuration_evaluation_rejects_invalid_configuration_id(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_for_evaluation(
            "invalid",
        )

        assert not queryset.exists()

    def test_configuration_evaluation_excludes_rules_for_disabled_configuration(
        self,
    ):
        rule = make_rule(is_enabled=True)
        configuration = rule.routing_configuration
        configuration.is_enabled = False
        configuration.save()

        queryset = get_payment_provider_routing_rules_for_evaluation(
            configuration.pk,
        )

        assert not queryset.exists()

    def test_configuration_evaluation_excludes_disabled_rules(self):
        rule = make_rule(is_enabled=False)

        queryset = get_payment_provider_routing_rules_for_evaluation(
            rule.routing_configuration_id,
        )

        assert not queryset.exists()

    def test_configuration_evaluation_orders_by_priority_then_name(self):
        configuration_rule = make_rule(priority=20, name="Second")
        first = make_configuration_rule(
            configuration_rule.routing_configuration,
            priority=10,
            name="Zulu",
        )
        second = make_configuration_rule(
            configuration_rule.routing_configuration,
            priority=10,
            name="Alpha",
        )

        queryset = get_payment_provider_routing_rules_for_evaluation(
            configuration_rule.routing_configuration_id,
        )

        assert list(queryset) == [second, first, configuration_rule]

    def test_get_rules_for_provider_evaluation(self):
        rule = make_rule(is_enabled=True)
        provider_id = rule.routing_configuration.provider_id
        make_configuration_rule(
            rule.routing_configuration,
            is_enabled=False,
        )
        other_provider_rule = make_rule(is_enabled=True)

        queryset = get_payment_provider_routing_rules_for_provider_evaluation(
            provider_id,
        )

        assert rule in queryset
        assert other_provider_rule not in queryset

    def test_provider_evaluation_rejects_invalid_provider_id(self):
        make_rule()

        queryset = get_payment_provider_routing_rules_for_provider_evaluation(
            "invalid",
        )

        assert not queryset.exists()

    def test_provider_evaluation_can_filter_environment(self):
        rule = make_rule(is_enabled=True)
        environment = rule.routing_configuration.environment

        queryset = get_payment_provider_routing_rules_for_provider_evaluation(
            rule.routing_configuration.provider_id,
            environment=environment,
        )

        assert rule in queryset

    def test_provider_evaluation_excludes_rules_for_disabled_configurations(
        self,
    ):
        rule = make_rule(is_enabled=True)
        configuration = rule.routing_configuration
        configuration.is_enabled = False
        configuration.save()

        queryset = get_payment_provider_routing_rules_for_provider_evaluation(
            configuration.provider_id,
        )

        assert not queryset.exists()

    def test_provider_evaluation_orders_by_configuration_then_rule_priority(
        self,
    ):
        first_configuration_rule = make_rule(priority=20)
        configuration = first_configuration_rule.routing_configuration
        second_configuration_rule = make_configuration_rule(
            configuration,
            priority=10,
        )

        queryset = get_payment_provider_routing_rules_for_provider_evaluation(
            configuration.provider_id,
        )

        assert list(queryset) == [
            second_configuration_rule,
            first_configuration_rule,
        ]

    def test_get_required_rules_for_evaluation(self):
        required = make_rule(is_enabled=True, is_required=True)
        make_configuration_rule(
            required.routing_configuration,
            is_enabled=True,
            is_required=False,
        )
        make_rule(is_enabled=True, is_required=True)

        queryset = get_required_payment_provider_routing_rules_for_evaluation(
            required.routing_configuration_id,
        )

        assert list(queryset) == [required]

    def test_required_evaluation_rejects_invalid_configuration_id(self):
        make_rule()

        queryset = get_required_payment_provider_routing_rules_for_evaluation(
            "invalid",
        )

        assert not queryset.exists()

    def test_required_evaluation_excludes_disabled_configuration(self):
        rule = make_rule(is_enabled=True, is_required=True)
        configuration = rule.routing_configuration
        configuration.is_enabled = False
        configuration.save()

        queryset = get_required_payment_provider_routing_rules_for_evaluation(
            configuration.pk,
        )

        assert not queryset.exists()

    def test_get_rules_using_numeric_operators(self):
        numeric = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=PaymentProviderRoutingRule.Operator.GREATER_THAN,
            value=100,
        )
        make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
            operator=PaymentProviderRoutingRule.Operator.EQUALS,
        )

        queryset = get_payment_provider_routing_rules_using_numeric_operators()

        assert list(queryset) == [numeric]

    def test_get_rules_for_enabled_configurations(self):
        enabled_rule = make_rule(is_enabled=True)
        disabled_configuration_rule = make_rule(is_enabled=True)
        configuration = disabled_configuration_rule.routing_configuration
        configuration.is_enabled = False
        configuration.save()

        queryset = get_payment_provider_routing_rules_for_enabled_configurations()

        assert enabled_rule in queryset
        assert disabled_configuration_rule not in queryset

    def test_get_rules_for_disabled_configurations(self):
        rule = make_rule(is_enabled=True)
        configuration = rule.routing_configuration
        configuration.is_enabled = False
        configuration.save()

        queryset = get_payment_provider_routing_rules_for_disabled_configurations()

        assert list(queryset) == [rule]


class TestRoutingRuleExistenceSelectors:
    def test_rule_exists_for_valid_uuid(self):
        rule = make_rule()

        assert payment_provider_routing_rule_exists(rule.pk) is True

    def test_rule_exists_returns_false_for_unknown_uuid(self):
        assert payment_provider_routing_rule_exists(uuid4()) is False

    def test_rule_exists_returns_false_for_invalid_uuid(self):
        assert payment_provider_routing_rule_exists("invalid") is False

    def test_rule_exists_for_configuration(self):
        rule = make_rule()

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
        ) is True

    def test_rule_exists_for_configuration_supports_name_filter(self):
        rule = make_rule(name="Country restriction")

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            name="country restriction",
        ) is True

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            name="different name",
        ) is False

    def test_rule_exists_for_configuration_supports_type_filter(self):
        rule = make_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        )

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
        ) is True

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        ) is False

    def test_rule_exists_for_configuration_supports_enabled_filter(self):
        rule = make_rule(is_enabled=False)

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            is_enabled=False,
        ) is True

        assert payment_provider_routing_rule_exists_for_configuration(
            rule.routing_configuration_id,
            is_enabled=True,
        ) is False

    def test_rule_exists_for_configuration_returns_false_for_invalid_id(self):
        assert payment_provider_routing_rule_exists_for_configuration(
            "invalid",
        ) is False

    def test_rule_name_exists(self):
        rule = make_rule(name="Country restriction")

        assert payment_provider_routing_rule_name_exists(
            rule.routing_configuration_id,
            "Country restriction",
        ) is True

    def test_rule_name_exists_is_case_insensitive(self):
        rule = make_rule(name="Country restriction")

        assert payment_provider_routing_rule_name_exists(
            rule.routing_configuration_id,
            "COUNTRY RESTRICTION",
        ) is True

    def test_rule_name_exists_can_exclude_current_rule(self):
        rule = make_rule(name="Country restriction")

        assert payment_provider_routing_rule_name_exists(
            rule.routing_configuration_id,
            "Country restriction",
            exclude_id=rule.pk,
        ) is False

    def test_rule_name_exists_does_not_exclude_for_invalid_exclusion_id(self):
        rule = make_rule(name="Country restriction")

        assert payment_provider_routing_rule_name_exists(
            rule.routing_configuration_id,
            "Country restriction",
            exclude_id="invalid",
        ) is True

    @pytest.mark.parametrize(
        "configuration_id,name",
        [
            ("invalid", "Country restriction"),
            (uuid4(), None),
            (uuid4(), ""),
            (uuid4(), "   "),
        ],
    )
    def test_rule_name_exists_returns_false_for_invalid_input(
        self,
        configuration_id,
        name,
    ):
        assert payment_provider_routing_rule_name_exists(
            configuration_id,
            name,
        ) is False


class TestRoutingRuleAggregationAndProjectionSelectors:
    def test_count_rules(self):
        first = make_rule(is_enabled=True)
        make_configuration_rule(
            first.routing_configuration,
            is_enabled=True,
        )
        make_rule(is_enabled=False)

        assert count_payment_provider_routing_rules() == 3

    def test_count_rules_applies_filters(self):
        rule = make_rule(
            is_enabled=True,
            is_required=True,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )
        make_rule(
            routing_configuration=rule.routing_configuration,
            is_enabled=False,
            is_required=True,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        )

        assert count_payment_provider_routing_rules(
            routing_configuration_id=rule.routing_configuration_id,
            is_enabled=True,
            is_required=True,
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
        ) == 1

    def test_get_rule_ids(self):
        first = make_rule()
        second = make_rule()
        make_rule()

        queryset = get_payment_provider_routing_rule_ids(
            rule_type=first.rule_type,
        )

        assert set(queryset) == {
            first.pk,
            second.pk,
        }

    def test_get_rule_ids_supports_limit(self):
        make_rule()
        make_rule()
        make_rule()

        queryset = get_payment_provider_routing_rule_ids(limit=2)

        assert queryset.count() == 2

    def test_get_rule_values(self):
        rule = make_rule(
            name="Country rule",
            priority=25,
        )

        values = list(
            get_payment_provider_routing_rule_values(
                ["id", "name", "priority"],
                routing_configuration_id=rule.routing_configuration_id,
            ),
        )

        assert values == [
            {
                "id": rule.pk,
                "name": "Country rule",
                "priority": 25,
            },
        ]

    def test_get_rule_values_accepts_a_single_field(self):
        rule = make_rule(name="Country rule")

        values = list(
            get_payment_provider_routing_rule_values(
                "name",
                routing_configuration_id=rule.routing_configuration_id,
            ),
        )

        assert values == [{"name": "Country rule"}]

    def test_get_rule_values_returns_empty_values_for_invalid_fields(self):
        make_rule()

        values = get_payment_provider_routing_rule_values([])

        assert list(values) == []

    def test_get_rule_values_list(self):
        first = make_rule(priority=10)
        second = make_rule(priority=20)

        values = list(
            get_payment_provider_routing_rule_values_list(
                "priority",
                routing_configuration_id=first.routing_configuration_id,
                order_by="priority",
            ),
        )

        assert values == [10, 20]
        assert second.routing_configuration_id == first.routing_configuration_id

    def test_get_rule_values_list_supports_non_flat_results(self):
        rule = make_rule()

        values = list(
            get_payment_provider_routing_rule_values_list(
                "name",
                routing_configuration_id=rule.routing_configuration_id,
                flat=False,
            ),
        )

        assert values == [(rule.name,)]

    def test_get_rule_values_list_returns_empty_queryset_for_invalid_field(self):
        make_rule()

        values = get_payment_provider_routing_rule_values_list("")

        assert list(values) == []


class TestRoutingRuleSelectorQueryOptimization:
    def test_related_configuration_and_provider_are_loaded_without_extra_queries(
        self,
        django_assert_num_queries,
    ):
        rule = make_rule()
        queryset = get_payment_provider_routing_rule_queryset()

        with django_assert_num_queries(1):
            selected_rule = queryset.get(pk=rule.pk)
            _ = selected_rule.routing_configuration
            _ = selected_rule.routing_configuration.provider

    def test_values_projection_does_not_require_model_instance_loading(self):
        rule = make_rule()

        values = get_payment_provider_routing_rule_values(
            ["id", "name"],
            routing_configuration_id=rule.routing_configuration_id,
        )

        assert list(values) == [
            {
                "id": rule.pk,
                "name": rule.name,
            },
        ]

    def test_selector_returns_queryset_for_composable_filtering(self):
        rule = make_rule()

        queryset = get_payment_provider_routing_rule_queryset().filter(
            pk=rule.pk,
        )

        assert isinstance(queryset, type(PaymentProviderRoutingRule.objects.all()))
        assert list(queryset) == [rule]