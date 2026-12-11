from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.provider_configuration.payment_provider_routing_configuration import (
    PaymentProviderRoutingConfiguration,
)
from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.services.provider_routing.payment_provider_routing_rule_service import (
    bulk_enable_payment_provider_routing_rules,
    bulk_update_payment_provider_routing_rule_required_state,
    change_payment_provider_routing_rule_priority,
    create_payment_provider_routing_rule,
    delete_payment_provider_routing_rule,
    delete_payment_provider_routing_rules,
    disable_payment_provider_routing_rule,
    duplicate_payment_provider_routing_rule,
    enable_payment_provider_routing_rule,
    evaluate_payment_provider_routing_rule,
    evaluate_payment_provider_routing_rules,
    evaluate_provider_routing_rules,
    get_payment_provider_routing_rule_for_service,
    list_configuration_routing_rules,
    list_payment_provider_routing_rules_for_service,
    reorder_payment_provider_routing_rules,
    set_payment_provider_routing_rule_enabled,
    set_payment_provider_routing_rule_required,
    update_payment_provider_routing_rule,
)


Rule = PaymentProviderRoutingRule
RuleType = Rule.RuleType
Operator = Rule.Operator


@pytest.fixture
def provider(db):
    identifier = uuid4().hex
    return PaymentProvider.objects.create(
        name=f"Test Provider {identifier}",
        code=f"test-provider-{identifier}",
    )


@pytest.fixture
def routing_configuration(provider):
    return PaymentProviderRoutingConfiguration.objects.create(
        provider=provider,
        environment="LIVE",
    )


@pytest.fixture
def second_routing_configuration(provider):
    return PaymentProviderRoutingConfiguration.objects.create(
        provider=provider,
        environment="TEST",
    )


def create_rule(
    routing_configuration,
    *,
    name=None,
    rule_type=RuleType.COUNTRY,
    operator=Operator.EQUALS,
    value="NG",
    field_name="",
    is_enabled=True,
    is_required=True,
    priority=100,
    description="",
):
    return Rule.objects.create(
        routing_configuration=routing_configuration,
        name=name or f"Rule {uuid4().hex}",
        rule_type=rule_type,
        operator=operator,
        value=value,
        field_name=field_name,
        is_enabled=is_enabled,
        is_required=is_required,
        priority=priority,
        description=description,
    )


@pytest.mark.django_db
class TestCreatePaymentProviderRoutingRule:
    def test_creates_rule_with_supplied_values(self, routing_configuration):
        rule = create_payment_provider_routing_rule(
            routing_configuration_id=routing_configuration.pk,
            name="  Nigeria only  ",
            rule_type=RuleType.COUNTRY,
            operator=Operator.EQUALS,
            value="NG",
            description="Restrict this route to Nigeria.",
            priority="250",
            is_required=False,
        )

        assert rule.pk is not None
        assert rule.routing_configuration_id == routing_configuration.pk
        assert rule.name == "Nigeria only"
        assert rule.rule_type == RuleType.COUNTRY
        assert rule.operator == Operator.EQUALS
        assert rule.value == "NG"
        assert rule.description == "Restrict this route to Nigeria."
        assert rule.priority == 250
        assert rule.is_required is False
        assert rule.is_enabled is True

    def test_accepts_uuid_object_as_configuration_id(self, routing_configuration):
        rule = create_payment_provider_routing_rule(
            routing_configuration_id=routing_configuration.pk,
            name="UUID configuration",
            rule_type=RuleType.COUNTRY,
            value="NG",
        )

        assert rule.routing_configuration_id == routing_configuration.pk

    @pytest.mark.parametrize("name", ["", "   ", None, 123])
    def test_rejects_invalid_name(self, routing_configuration, name):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name=name,
                rule_type=RuleType.COUNTRY,
            )

    def test_rejects_name_longer_than_model_limit(self, routing_configuration):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="x" * 151,
                rule_type=RuleType.COUNTRY,
            )

    def test_rejects_invalid_configuration_uuid(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id="not-a-uuid",
                name="Invalid configuration",
                rule_type=RuleType.COUNTRY,
            )

        assert "routing_configuration" in exc_info.value.message_dict

    def test_rejects_missing_configuration(self):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=uuid4(),
                name="Missing configuration",
                rule_type=RuleType.COUNTRY,
            )

    def test_rejects_duplicate_name_in_same_configuration(
        self,
        routing_configuration,
    ):
        create_rule(routing_configuration, name="Nigeria")

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Nigeria",
                rule_type=RuleType.COUNTRY,
            )

        assert "name" in exc_info.value.message_dict

    def test_allows_same_name_in_different_configurations(
        self,
        routing_configuration,
        second_routing_configuration,
    ):
        first = create_rule(routing_configuration, name="Shared name")
        second = create_payment_provider_routing_rule(
            routing_configuration_id=second_routing_configuration.pk,
            name="Shared name",
            rule_type=RuleType.COUNTRY,
        )

        assert first.name == second.name
        assert first.routing_configuration_id != second.routing_configuration_id

    def test_rejects_invalid_rule_type(self, routing_configuration):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid type",
                rule_type="UNKNOWN",
            )

    def test_rejects_invalid_operator(self, routing_configuration):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid operator",
                rule_type=RuleType.COUNTRY,
                operator="UNKNOWN",
            )

    def test_rejects_unknown_fields(self, routing_configuration):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Unknown field",
                rule_type=RuleType.COUNTRY,
                routing_configuration=routing_configuration,
            )

        assert "routing_configuration" in exc_info.value.message_dict

    def test_rejects_invalid_boolean_fields(self, routing_configuration):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid boolean",
                rule_type=RuleType.COUNTRY,
                is_enabled=1,
            )

        assert "is_enabled" in exc_info.value.message_dict

    @pytest.mark.parametrize("priority", [-1, True, "invalid"])
    def test_rejects_invalid_priority(self, routing_configuration, priority):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid priority",
                rule_type=RuleType.COUNTRY,
                priority=priority,
            )

    def test_rejects_non_string_description(self, routing_configuration):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid description",
                rule_type=RuleType.COUNTRY,
                description=123,
            )

    def test_rejects_non_string_custom_field_name(self, routing_configuration):
        with pytest.raises(ValidationError):
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid custom field",
                rule_type=RuleType.CUSTOM,
                field_name=123,
            )

    def test_model_validation_rejects_custom_rule_without_field_name(
        self,
        routing_configuration,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Missing custom field",
                rule_type=RuleType.CUSTOM,
            )

        assert "field_name" in exc_info.value.message_dict

    def test_model_validation_rejects_numeric_operator_for_country(
        self,
        routing_configuration,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_routing_rule(
                routing_configuration_id=routing_configuration.pk,
                name="Invalid numeric country rule",
                rule_type=RuleType.COUNTRY,
                operator=Operator.GREATER_THAN,
                value=10,
            )

        assert "operator" in exc_info.value.message_dict


@pytest.mark.django_db
class TestUpdatePaymentProviderRoutingRule:
    def test_updates_multiple_fields(self, routing_configuration):
        rule = create_rule(routing_configuration)

        updated = update_payment_provider_routing_rule(
            rule.pk,
            name="Updated rule",
            description="Updated description",
            value="GH",
            priority="350",
            is_required=False,
        )

        rule.refresh_from_db()

        assert updated.pk == rule.pk
        assert rule.name == "Updated rule"
        assert rule.description == "Updated description"
        assert rule.value == "GH"
        assert rule.priority == 350
        assert rule.is_required is False

    def test_accepts_string_uuid(self, routing_configuration):
        rule = create_rule(routing_configuration)

        updated = update_payment_provider_routing_rule(
            str(rule.pk),
            description="Changed using string UUID",
        )

        assert updated.pk == rule.pk
        assert updated.description == "Changed using string UUID"

    def test_empty_update_returns_existing_rule(self, routing_configuration):
        rule = create_rule(routing_configuration)

        updated = update_payment_provider_routing_rule(rule.pk)

        assert updated.pk == rule.pk
        assert updated.name == rule.name

    def test_update_does_not_change_configuration(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            update_payment_provider_routing_rule(
                rule.pk,
                routing_configuration_id=uuid4(),
            )

        rule.refresh_from_db()
        assert rule.routing_configuration_id == routing_configuration.pk

    def test_rejects_nonexistent_rule(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_rule(uuid4(), name="Missing")

        assert "rule_id" in exc_info.value.message_dict

    def test_rejects_invalid_rule_uuid(self):
        with pytest.raises(ValidationError):
            update_payment_provider_routing_rule("invalid", name="Updated")

    def test_rejects_duplicate_name(self, routing_configuration):
        first = create_rule(routing_configuration, name="First")
        second = create_rule(routing_configuration, name="Second")

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_routing_rule(second.pk, name=first.name)

        assert "name" in exc_info.value.message_dict

        second.refresh_from_db()
        assert second.name == "Second"

    def test_allows_updating_rule_without_changing_its_name(
        self,
        routing_configuration,
    ):
        rule = create_rule(routing_configuration, name="Existing name")

        updated = update_payment_provider_routing_rule(
            rule.pk,
            description="Description changed",
        )

        assert updated.name == "Existing name"
        assert updated.description == "Description changed"

    def test_rejects_unknown_update_fields(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            update_payment_provider_routing_rule(
                rule.pk,
                unsupported_field="value",
            )

        rule.refresh_from_db()
        assert not hasattr(rule, "unsupported_field")

    def test_rejects_invalid_update_data(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            update_payment_provider_routing_rule(
                rule.pk,
                is_required="yes",
            )

        rule.refresh_from_db()
        assert rule.is_required is True

    def test_rejects_invalid_custom_rule_update(self, routing_configuration):
        rule = create_rule(
            routing_configuration,
            rule_type=RuleType.CUSTOM,
            field_name="customer_segment",
        )

        with pytest.raises(ValidationError):
            update_payment_provider_routing_rule(
                rule.pk,
                field_name="",
            )

        rule.refresh_from_db()
        assert rule.field_name == "customer_segment"


@pytest.mark.django_db
class TestDeletePaymentProviderRoutingRule:
    def test_deletes_existing_rule(self, routing_configuration):
        rule = create_rule(routing_configuration)

        result = delete_payment_provider_routing_rule(rule.pk)

        assert result is True
        assert not Rule.objects.filter(pk=rule.pk).exists()

    def test_returns_false_for_missing_rule(self):
        assert delete_payment_provider_routing_rule(uuid4()) is False

    def test_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            delete_payment_provider_routing_rule("invalid")


@pytest.mark.django_db
class TestPaymentProviderRoutingRuleState:
    def test_set_enabled_state(self, routing_configuration):
        rule = create_rule(routing_configuration)

        updated = set_payment_provider_routing_rule_enabled(
            rule.pk,
            is_enabled=False,
        )

        rule.refresh_from_db()
        assert updated.is_enabled is False
        assert rule.is_enabled is False

    def test_enable_rule(self, routing_configuration):
        rule = create_rule(routing_configuration, is_enabled=False)

        updated = enable_payment_provider_routing_rule(rule.pk)

        assert updated.is_enabled is True

    def test_disable_rule(self, routing_configuration):
        rule = create_rule(routing_configuration, is_enabled=True)

        updated = disable_payment_provider_routing_rule(rule.pk)

        assert updated.is_enabled is False

    @pytest.mark.parametrize("value", [1, 0, "true", None])
    def test_enabled_state_requires_boolean(self, routing_configuration, value):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            set_payment_provider_routing_rule_enabled(
                rule.pk,
                is_enabled=value,
            )

    def test_set_required_state(self, routing_configuration):
        rule = create_rule(routing_configuration, is_required=True)

        updated = set_payment_provider_routing_rule_required(
            rule.pk,
            is_required=False,
        )

        rule.refresh_from_db()
        assert updated.is_required is False
        assert rule.is_required is False

    @pytest.mark.parametrize("value", [1, 0, "false", None])
    def test_required_state_requires_boolean(self, routing_configuration, value):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            set_payment_provider_routing_rule_required(
                rule.pk,
                is_required=value,
            )

    def test_change_priority(self, routing_configuration):
        rule = create_rule(routing_configuration, priority=100)

        updated = change_payment_provider_routing_rule_priority(
            rule.pk,
            450,
        )

        rule.refresh_from_db()
        assert updated.priority == 450
        assert rule.priority == 450

    def test_change_priority_rejects_negative_value(self, routing_configuration):
        rule = create_rule(routing_configuration, priority=100)

        with pytest.raises(ValidationError):
            change_payment_provider_routing_rule_priority(rule.pk, -1)

        rule.refresh_from_db()
        assert rule.priority == 100


@pytest.mark.django_db
class TestReorderPaymentProviderRoutingRules:
    def test_reorders_rules_using_supplied_order(self, routing_configuration):
        first = create_rule(routing_configuration, name="First", priority=300)
        second = create_rule(routing_configuration, name="Second", priority=200)
        third = create_rule(routing_configuration, name="Third", priority=100)

        reordered = reorder_payment_provider_routing_rules(
            routing_configuration.pk,
            [first.pk, second.pk, third.pk],
            starting_priority=10,
            priority_step=25,
        )

        priorities = {
            rule.pk: rule.priority
            for rule in reordered
        }

        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()

        assert priorities == {
            first.pk: 10,
            second.pk: 35,
            third.pk: 60,
        }
        assert first.priority == 10
        assert second.priority == 35
        assert third.priority == 60

    def test_accepts_string_uuids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        reordered = reorder_payment_provider_routing_rules(
            str(routing_configuration.pk),
            [str(rule.pk)],
        )

        assert len(reordered) == 1
        assert reordered[0].pk == rule.pk

    def test_empty_list_returns_empty_list(self, routing_configuration):
        assert reorder_payment_provider_routing_rules(
            routing_configuration.pk,
            [],
        ) == []

    def test_rejects_non_list_input(self, routing_configuration):
        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                routing_configuration.pk,
                {str(uuid4())},
            )

    def test_rejects_duplicate_rule_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                routing_configuration.pk,
                [rule.pk, rule.pk],
            )

    def test_rejects_rule_from_another_configuration(
        self,
        routing_configuration,
        second_routing_configuration,
    ):
        first = create_rule(routing_configuration, priority=100)
        foreign = create_rule(second_routing_configuration, priority=200)

        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                routing_configuration.pk,
                [first.pk, foreign.pk],
            )

        first.refresh_from_db()
        assert first.priority == 100

    def test_rejects_invalid_rule_uuid(self, routing_configuration):
        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                routing_configuration.pk,
                ["invalid"],
            )

    @pytest.mark.parametrize(
        ("starting_priority", "priority_step"),
        [
            (-1, 10),
            (10, 0),
            (True, 10),
            (10, False),
            ("invalid", 10),
            (10, "invalid"),
        ],
    )
    def test_rejects_invalid_priority_parameters(
        self,
        routing_configuration,
        starting_priority,
        priority_step,
    ):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                routing_configuration.pk,
                [rule.pk],
                starting_priority=starting_priority,
                priority_step=priority_step,
            )

    def test_rejects_invalid_configuration_uuid(self):
        with pytest.raises(ValidationError):
            reorder_payment_provider_routing_rules(
                "invalid",
                [],
            )


@pytest.mark.django_db
class TestPaymentProviderRoutingRuleQueries:
    def test_get_rule_returns_existing_rule(self, routing_configuration):
        rule = create_rule(routing_configuration)

        result = get_payment_provider_routing_rule_for_service(rule.pk)

        assert result.pk == rule.pk

    def test_get_rule_returns_none_for_missing_uuid(self):
        assert get_payment_provider_routing_rule_for_service(uuid4()) is None

    def test_get_rule_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            get_payment_provider_routing_rule_for_service("invalid")

    def test_list_rules_applies_selector_filters(self, routing_configuration):
        matching = create_rule(
            routing_configuration,
            name="Matching",
            rule_type=RuleType.COUNTRY,
        )
        create_rule(
            routing_configuration,
            name="Different type",
            rule_type=RuleType.CURRENCY,
        )

        results = list(
            list_payment_provider_routing_rules_for_service(
                routing_configuration_id=routing_configuration.pk,
                rule_type=RuleType.COUNTRY,
            )
        )

        assert [rule.pk for rule in results] == [matching.pk]

    def test_list_configuration_rules_excludes_disabled_by_default(
        self,
        routing_configuration,
    ):
        enabled = create_rule(
            routing_configuration,
            name="Enabled",
            priority=200,
        )
        create_rule(
            routing_configuration,
            name="Disabled",
            priority=100,
            is_enabled=False,
        )

        results = list_configuration_routing_rules(routing_configuration.pk)

        assert [rule.pk for rule in results] == [enabled.pk]

    def test_list_configuration_rules_can_include_disabled(
        self,
        routing_configuration,
    ):
        first = create_rule(
            routing_configuration,
            name="First",
            priority=100,
        )
        second = create_rule(
            routing_configuration,
            name="Second",
            priority=200,
            is_enabled=False,
        )

        results = list(
            list_configuration_routing_rules(
                routing_configuration.pk,
                include_disabled=True,
            )
        )

        assert [rule.pk for rule in results] == [first.pk, second.pk]

    def test_list_configuration_rules_filters_required_state(
        self,
        routing_configuration,
    ):
        required = create_rule(
            routing_configuration,
            name="Required",
            is_required=True,
        )
        create_rule(
            routing_configuration,
            name="Optional",
            is_required=False,
        )

        results = list(
            list_configuration_routing_rules(
                routing_configuration.pk,
                is_required=True,
            )
        )

        assert [rule.pk for rule in results] == [required.pk]

    def test_list_configuration_rules_rejects_invalid_configuration(self):
        with pytest.raises(ValidationError):
            list_configuration_routing_rules("invalid")


@pytest.mark.django_db
class TestEvaluatePaymentProviderRoutingRule:
    def make_rule(self, **kwargs):
        defaults = {
            "rule_type": RuleType.COUNTRY,
            "field_name": "",
            "operator": Operator.EQUALS,
            "value": "NG",
        }
        defaults.update(kwargs)
        return Rule(**defaults)

    def test_rejects_non_rule_instance(self):
        with pytest.raises(ValidationError):
            evaluate_payment_provider_routing_rule(
                object(),
                {"country": "NG"},
            )

    def test_rejects_none_context(self):
        rule = self.make_rule()

        with pytest.raises(ValidationError):
            evaluate_payment_provider_routing_rule(rule, None)

    def test_evaluates_standard_context_field(self):
        rule = self.make_rule()

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": "NG"},
        ) is True

    def test_evaluates_object_context(self):
        rule = self.make_rule()

        assert evaluate_payment_provider_routing_rule(
            rule,
            SimpleNamespace(country="NG"),
        ) is True

    def test_missing_context_field_fails_ordinary_comparison(self):
        rule = self.make_rule()

        assert evaluate_payment_provider_routing_rule(rule, {}) is False

    def test_unknown_rule_type_returns_false(self):
        rule = self.make_rule(rule_type="UNKNOWN")

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": "NG"},
        ) is False

    def test_custom_rule_uses_field_name(self):
        rule = self.make_rule(
            rule_type=RuleType.CUSTOM,
            field_name="customer_segment",
            value="premium",
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"customer_segment": "premium"},
        ) is True

    @pytest.mark.parametrize(
        ("operator", "actual", "expected", "result"),
        [
            (Operator.EQUALS, "NG", "NG", True),
            (Operator.EQUALS, "GH", "NG", False),
            (Operator.NOT_EQUALS, "GH", "NG", True),
            (Operator.NOT_EQUALS, "NG", "NG", False),
            (Operator.IN, "NG", ["NG", "GH"], True),
            (Operator.IN, "US", ["NG", "GH"], False),
            (Operator.NOT_IN, "US", ["NG", "GH"], True),
            (Operator.NOT_IN, "NG", ["NG", "GH"], False),
            (Operator.CONTAINS, ["card", "bank"], "card", True),
            (Operator.CONTAINS, ["card"], "bank", False),
            (Operator.NOT_CONTAINS, ["card"], "bank", True),
            (Operator.NOT_CONTAINS, ["card"], "card", False),
        ],
    )
    def test_evaluates_collection_and_equality_operators(
        self,
        operator,
        actual,
        expected,
        result,
    ):
        rule = self.make_rule(operator=operator, value=expected)

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": actual},
        ) is result

    @pytest.mark.parametrize(
        ("operator", "actual", "expected", "result"),
        [
            (Operator.GREATER_THAN, 101, 100, True),
            (Operator.GREATER_THAN, 100, 100, False),
            (Operator.GREATER_THAN_OR_EQUAL, 100, 100, True),
            (Operator.GREATER_THAN_OR_EQUAL, 99, 100, False),
            (Operator.LESS_THAN, 99, 100, True),
            (Operator.LESS_THAN, 100, 100, False),
            (Operator.LESS_THAN_OR_EQUAL, 100, 100, True),
            (Operator.LESS_THAN_OR_EQUAL, 101, 100, False),
            (Operator.BETWEEN, 100, [50, 100], True),
            (Operator.BETWEEN, 50, [50, 100], True),
            (Operator.BETWEEN, 101, [50, 100], False),
        ],
    )
    def test_evaluates_numeric_operators(
        self,
        operator,
        actual,
        expected,
        result,
    ):
        rule = self.make_rule(
            rule_type=RuleType.PAYMENT_AMOUNT,
            operator=operator,
            value=expected,
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"amount": actual},
        ) is result

    def test_numeric_comparison_supports_decimal_values(self):
        rule = self.make_rule(
            rule_type=RuleType.PAYMENT_AMOUNT,
            operator=Operator.GREATER_THAN,
            value=Decimal("10.50"),
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"amount": "10.75"},
        ) is True

    @pytest.mark.parametrize("actual", [True, None, "not-a-number", ""])
    def test_invalid_numeric_context_values_fail(self, actual):
        rule = self.make_rule(
            rule_type=RuleType.PAYMENT_AMOUNT,
            operator=Operator.GREATER_THAN,
            value=10,
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"amount": actual},
        ) is False

    def test_exists_matches_present_non_null_value(self):
        rule = self.make_rule(
            operator=Operator.EXISTS,
            value={},
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": "NG"},
        ) is True

    def test_exists_does_not_match_null_value(self):
        rule = self.make_rule(
            operator=Operator.EXISTS,
            value={},
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": None},
        ) is False

    def test_not_exists_matches_missing_field(self):
        rule = self.make_rule(
            operator=Operator.NOT_EXISTS,
            value={},
        )

        assert evaluate_payment_provider_routing_rule(rule, {}) is True

    def test_not_exists_matches_null_field(self):
        rule = self.make_rule(
            operator=Operator.NOT_EXISTS,
            value={},
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": None},
        ) is True

    def test_not_exists_does_not_match_present_value(self):
        rule = self.make_rule(
            operator=Operator.NOT_EXISTS,
            value={},
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": "NG"},
        ) is False

    def test_contains_handles_non_iterable_actual_value(self):
        rule = self.make_rule(
            operator=Operator.CONTAINS,
            value="NG",
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": 123},
        ) is False

    def test_not_contains_handles_non_iterable_actual_value(self):
        rule = self.make_rule(
            operator=Operator.NOT_CONTAINS,
            value="NG",
        )

        assert evaluate_payment_provider_routing_rule(
            rule,
            {"country": 123},
        ) is False


@pytest.mark.django_db
class TestEvaluatePaymentProviderRoutingRules:
    def test_returns_rule_results_and_eligibility(self, routing_configuration):
        required = create_rule(
            routing_configuration,
            name="Required country",
            value="NG",
            is_required=True,
        )
        optional = create_rule(
            routing_configuration,
            name="Optional currency",
            rule_type=RuleType.CURRENCY,
            value="USD",
            is_required=False,
        )

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {
                "country": "NG",
                "currency": "NGN",
            },
        )

        assert result["routing_configuration_id"] == routing_configuration.pk
        assert result["is_eligible"] is True
        assert result["required_failures"] == []
        assert len(result["results"]) == 2

        outcomes = {
            item["rule_id"]: item["matched"]
            for item in result["results"]
        }
        assert outcomes[required.pk] is True
        assert outcomes[optional.pk] is False

    def test_required_rule_failure_makes_configuration_ineligible(
        self,
        routing_configuration,
    ):
        required = create_rule(
            routing_configuration,
            name="Required country",
            value="NG",
            is_required=True,
        )

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {"country": "GH"},
        )

        assert result["is_eligible"] is False
        assert result["required_failures"] == [required.pk]

    def test_optional_rule_failure_does_not_make_configuration_ineligible(
        self,
        routing_configuration,
    ):
        optional = create_rule(
            routing_configuration,
            is_required=False,
            value="NG",
        )

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {"country": "GH"},
        )

        assert result["is_eligible"] is True
        assert result["required_failures"] == []
        assert result["results"][0]["rule_id"] == optional.pk
        assert result["results"][0]["matched"] is False

    def test_required_only_excludes_optional_rules(self, routing_configuration):
        required = create_rule(
            routing_configuration,
            name="Required",
            is_required=True,
        )
        create_rule(
            routing_configuration,
            name="Optional",
            is_required=False,
        )

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {"country": "NG"},
            required_only=True,
        )

        assert len(result["results"]) == 1
        assert result["results"][0]["rule_id"] == required.pk

    def test_disabled_rules_are_not_evaluated(self, routing_configuration):
        create_rule(
            routing_configuration,
            is_enabled=False,
            value="US",
        )

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {"country": "NG"},
        )

        assert result["is_eligible"] is True
        assert result["results"] == []

    def test_rules_in_disabled_configuration_are_not_evaluated(
        self,
        routing_configuration,
    ):
        routing_configuration.is_enabled = False
        routing_configuration.save()

        create_rule(routing_configuration, value="US")

        result = evaluate_payment_provider_routing_rules(
            routing_configuration.pk,
            {"country": "NG"},
        )

        assert result["is_eligible"] is True
        assert result["results"] == []

    def test_rejects_invalid_configuration_uuid(self):
        with pytest.raises(ValidationError):
            evaluate_payment_provider_routing_rules(
                "invalid",
                {"country": "NG"},
            )


@pytest.mark.django_db
class TestEvaluateProviderRoutingRules:
    def test_evaluates_rules_across_provider_configurations(
        self,
        provider,
        routing_configuration,
        second_routing_configuration,
    ):
        live_rule = create_rule(
            routing_configuration,
            name="Live country",
            value="NG",
        )
        test_rule = create_rule(
            second_routing_configuration,
            name="Test country",
            value="GH",
        )

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert result["provider_id"] == provider.pk
        assert result["is_eligible"] is True
        assert len(result["configurations"]) == 2

        configurations = {
            item["routing_configuration_id"]: item
            for item in result["configurations"]
        }

        assert configurations[routing_configuration.pk]["is_eligible"] is True
        assert configurations[second_routing_configuration.pk]["is_eligible"] is False
        assert configurations[routing_configuration.pk]["results"][0]["rule_id"] == live_rule.pk
        assert configurations[second_routing_configuration.pk]["results"][0]["rule_id"] == test_rule.pk

    def test_environment_filter_limits_evaluation(
        self,
        provider,
        routing_configuration,
        second_routing_configuration,
    ):
        create_rule(routing_configuration, name="Live")
        test_rule = create_rule(second_routing_configuration, name="Test")

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
            environment="TEST",
        )

        assert len(result["configurations"]) == 1
        assert (
            result["configurations"][0]["routing_configuration_id"]
            == second_routing_configuration.pk
        )
        assert result["configurations"][0]["results"][0]["rule_id"] == test_rule.pk

    def test_provider_is_ineligible_when_every_configuration_fails(
        self,
        provider,
        routing_configuration,
        second_routing_configuration,
    ):
        create_rule(routing_configuration, name="Live", value="US")
        create_rule(second_routing_configuration, name="Test", value="GH")

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert result["is_eligible"] is False

    def test_provider_is_eligible_when_any_configuration_passes(
        self,
        provider,
        routing_configuration,
        second_routing_configuration,
    ):
        create_rule(routing_configuration, name="Live", value="NG")
        create_rule(second_routing_configuration, name="Test", value="GH")

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert result["is_eligible"] is True

    def test_disabled_configuration_is_excluded(
        self,
        provider,
        routing_configuration,
        second_routing_configuration,
    ):
        second_routing_configuration.is_enabled = False
        second_routing_configuration.save()

        create_rule(routing_configuration, name="Enabled configuration")
        create_rule(second_routing_configuration, name="Disabled configuration")

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert len(result["configurations"]) == 1
        assert (
            result["configurations"][0]["routing_configuration_id"]
            == routing_configuration.pk
        )

    def test_disabled_rules_are_excluded(
        self,
        provider,
        routing_configuration,
    ):
        create_rule(
            routing_configuration,
            is_enabled=False,
            value="US",
        )

        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert result["is_eligible"] is True
        assert result["configurations"] == []

    def test_no_configurations_returns_ineligible(self, provider):
        result = evaluate_provider_routing_rules(
            provider.pk,
            {"country": "NG"},
        )

        assert result["provider_id"] == provider.pk
        assert result["is_eligible"] is False
        assert result["configurations"] == []

    def test_rejects_invalid_provider_uuid(self):
        with pytest.raises(ValidationError):
            evaluate_provider_routing_rules(
                "invalid",
                {"country": "NG"},
            )


@pytest.mark.django_db
class TestDuplicatePaymentProviderRoutingRule:
    def test_duplicates_rule_and_preserves_condition(self, routing_configuration):
        original = create_rule(
            routing_configuration,
            name="Original",
            rule_type=RuleType.CUSTOM,
            field_name="customer_segment",
            operator=Operator.IN,
            value=["premium", "business"],
            description="Original description",
            is_required=False,
            is_enabled=True,
            priority=350,
        )

        duplicate = duplicate_payment_provider_routing_rule(
            original.pk,
            name="Duplicate",
        )

        assert duplicate.pk != original.pk
        assert duplicate.routing_configuration_id == original.routing_configuration_id
        assert duplicate.name == "Duplicate"
        assert duplicate.description == original.description
        assert duplicate.rule_type == original.rule_type
        assert duplicate.field_name == original.field_name
        assert duplicate.operator == original.operator
        assert duplicate.value == original.value
        assert duplicate.is_required is original.is_required
        assert duplicate.is_enabled is False
        assert duplicate.priority == original.priority

    def test_duplicate_accepts_custom_priority(self, routing_configuration):
        original = create_rule(routing_configuration, priority=100)

        duplicate = duplicate_payment_provider_routing_rule(
            original.pk,
            name="Duplicate priority",
            priority=500,
        )

        assert duplicate.priority == 500

    def test_duplicate_rejects_missing_original(self):
        with pytest.raises(ValidationError) as exc_info:
            duplicate_payment_provider_routing_rule(
                uuid4(),
                name="Duplicate",
            )

        assert "rule_id" in exc_info.value.message_dict

    def test_duplicate_rejects_duplicate_name(self, routing_configuration):
        original = create_rule(routing_configuration, name="Original")
        create_rule(routing_configuration, name="Already used")

        with pytest.raises(ValidationError):
            duplicate_payment_provider_routing_rule(
                original.pk,
                name="Already used",
            )

    def test_duplicate_rejects_invalid_name(self, routing_configuration):
        original = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            duplicate_payment_provider_routing_rule(
                original.pk,
                name="   ",
            )

    def test_duplicate_rejects_invalid_rule_data(self, routing_configuration):
        original = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            duplicate_payment_provider_routing_rule(
                original.pk,
                name="Invalid duplicate priority",
                priority=-1,
            )


@pytest.mark.django_db
class TestBulkEnablePaymentProviderRoutingRules:
    def test_bulk_disables_rules(self, routing_configuration):
        first = create_rule(routing_configuration, name="First")
        second = create_rule(routing_configuration, name="Second")

        results = bulk_enable_payment_provider_routing_rules(
            [first.pk, second.pk],
            is_enabled=False,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert {rule.pk for rule in results} == {first.pk, second.pk}
        assert first.is_enabled is False
        assert second.is_enabled is False

    def test_bulk_enables_rules(self, routing_configuration):
        first = create_rule(
            routing_configuration,
            name="First",
            is_enabled=False,
        )
        second = create_rule(
            routing_configuration,
            name="Second",
            is_enabled=False,
        )

        bulk_enable_payment_provider_routing_rules(
            [str(first.pk), str(second.pk)],
            is_enabled=True,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.is_enabled is True
        assert second.is_enabled is True

    def test_accepts_set_of_rule_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        results = bulk_enable_payment_provider_routing_rules(
            {rule.pk},
            is_enabled=False,
        )

        assert len(results) == 1

    def test_empty_collection_returns_empty_list(self):
        assert bulk_enable_payment_provider_routing_rules([]) == []

    def test_rejects_non_collection(self):
        with pytest.raises(ValidationError):
            bulk_enable_payment_provider_routing_rules("not-a-collection")

    def test_rejects_invalid_boolean(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_enable_payment_provider_routing_rules(
                [rule.pk],
                is_enabled=1,
            )

    def test_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            bulk_enable_payment_provider_routing_rules(["invalid"])

    def test_rejects_duplicate_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_enable_payment_provider_routing_rules(
                [rule.pk, rule.pk],
            )

    def test_rejects_missing_rule_without_partial_updates(
        self,
        routing_configuration,
    ):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_enable_payment_provider_routing_rules(
                [rule.pk, uuid4()],
                is_enabled=False,
            )

        rule.refresh_from_db()
        assert rule.is_enabled is True


@pytest.mark.django_db
class TestBulkUpdatePaymentProviderRoutingRuleRequiredState:
    def test_bulk_marks_rules_optional(self, routing_configuration):
        first = create_rule(routing_configuration, name="First")
        second = create_rule(routing_configuration, name="Second")

        results = bulk_update_payment_provider_routing_rule_required_state(
            [first.pk, second.pk],
            is_required=False,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert {rule.pk for rule in results} == {first.pk, second.pk}
        assert first.is_required is False
        assert second.is_required is False

    def test_bulk_marks_rules_required(self, routing_configuration):
        first = create_rule(
            routing_configuration,
            name="First",
            is_required=False,
        )
        second = create_rule(
            routing_configuration,
            name="Second",
            is_required=False,
        )

        bulk_update_payment_provider_routing_rule_required_state(
            [str(first.pk), str(second.pk)],
            is_required=True,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.is_required is True
        assert second.is_required is True

    def test_accepts_set_of_rule_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        results = bulk_update_payment_provider_routing_rule_required_state(
            {rule.pk},
            is_required=False,
        )

        assert len(results) == 1

    def test_empty_collection_returns_empty_list(self):
        assert bulk_update_payment_provider_routing_rule_required_state(
            [],
            is_required=False,
        ) == []

    def test_rejects_non_collection(self):
        with pytest.raises(ValidationError):
            bulk_update_payment_provider_routing_rule_required_state(
                "not-a-collection",
                is_required=False,
            )

    def test_rejects_invalid_boolean(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_update_payment_provider_routing_rule_required_state(
                [rule.pk],
                is_required=1,
            )

    def test_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            bulk_update_payment_provider_routing_rule_required_state(
                ["invalid"],
                is_required=False,
            )

    def test_rejects_duplicate_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_update_payment_provider_routing_rule_required_state(
                [rule.pk, rule.pk],
                is_required=False,
            )

    def test_rejects_missing_rule_without_partial_updates(
        self,
        routing_configuration,
    ):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            bulk_update_payment_provider_routing_rule_required_state(
                [rule.pk, uuid4()],
                is_required=False,
            )

        rule.refresh_from_db()
        assert rule.is_required is True


@pytest.mark.django_db
class TestDeletePaymentProviderRoutingRules:
    def test_deletes_multiple_rules(self, routing_configuration):
        first = create_rule(routing_configuration, name="First")
        second = create_rule(routing_configuration, name="Second")

        deleted_count = delete_payment_provider_routing_rules(
            [first.pk, second.pk],
        )

        assert deleted_count == 2
        assert not Rule.objects.filter(pk__in=[first.pk, second.pk]).exists()

    def test_accepts_set_of_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        deleted_count = delete_payment_provider_routing_rules({rule.pk})

        assert deleted_count == 1

    def test_empty_collection_returns_zero(self):
        assert delete_payment_provider_routing_rules([]) == 0

    def test_rejects_non_collection(self):
        with pytest.raises(ValidationError):
            delete_payment_provider_routing_rules("invalid")

    def test_rejects_invalid_uuid(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            delete_payment_provider_routing_rules([rule.pk, "invalid"])

        assert Rule.objects.filter(pk=rule.pk).exists()

    def test_rejects_duplicate_ids(self, routing_configuration):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            delete_payment_provider_routing_rules([rule.pk, rule.pk])

        assert Rule.objects.filter(pk=rule.pk).exists()

    def test_rejects_missing_id_without_deleting_existing_rules(
        self,
        routing_configuration,
    ):
        rule = create_rule(routing_configuration)

        with pytest.raises(ValidationError):
            delete_payment_provider_routing_rules([rule.pk, uuid4()])

        assert Rule.objects.filter(pk=rule.pk).exists()