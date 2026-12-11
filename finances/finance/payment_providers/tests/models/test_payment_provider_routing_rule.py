import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_rule_factory import (
    PaymentProviderRoutingRuleFactory,
)


pytestmark = pytest.mark.django_db


def make_saved_configuration():
    return PaymentProviderRoutingRuleFactory().routing_configuration


def build_rule(**kwargs):
    configuration = kwargs.pop(
        "routing_configuration",
        make_saved_configuration(),
    )
    return PaymentProviderRoutingRuleFactory.build(
        routing_configuration=configuration,
        **kwargs,
    )


class TestPaymentProviderRoutingRuleFactory:
    def test_factory_creates_valid_rule(self):
        rule = PaymentProviderRoutingRuleFactory()

        assert isinstance(rule, PaymentProviderRoutingRule)
        assert isinstance(rule.pk, uuid.UUID)
        assert rule.routing_configuration_id is not None
        assert rule.name
        assert rule.rule_type == PaymentProviderRoutingRule.RuleType.COUNTRY
        assert rule.operator == PaymentProviderRoutingRule.Operator.EQUALS
        assert rule.value == "US"
        assert rule.is_enabled is True
        assert rule.is_required is True

    def test_factory_supports_field_overrides(self):
        rule = PaymentProviderRoutingRuleFactory(
            name="Supported Currency",
            rule_type=PaymentProviderRoutingRule.RuleType.CURRENCY,
            value="NGN",
            is_enabled=False,
            is_required=False,
            priority=25,
        )

        assert rule.name == "Supported Currency"
        assert rule.rule_type == PaymentProviderRoutingRule.RuleType.CURRENCY
        assert rule.value == "NGN"
        assert rule.is_enabled is False
        assert rule.is_required is False
        assert rule.priority == 25

    def test_factory_generates_unique_names(self):
        first = PaymentProviderRoutingRuleFactory()
        second = PaymentProviderRoutingRuleFactory(
            routing_configuration=first.routing_configuration,
        )

        assert first.name != second.name


class TestPaymentProviderRoutingRuleModel:
    def test_creates_rule_with_expected_field_values(self):
        rule = PaymentProviderRoutingRuleFactory()

        assert isinstance(rule.id, uuid.UUID)
        assert rule.description
        assert rule.field_name == ""
        assert rule.operator == PaymentProviderRoutingRule.Operator.EQUALS
        assert rule.value == "US"
        assert rule.is_enabled is True
        assert rule.is_required is True
        assert rule.priority > 0
        assert rule.created_at is not None
        assert rule.updated_at is not None

    def test_string_representation(self):
        rule = PaymentProviderRoutingRuleFactory(name="Nigeria Country Rule")

        assert str(rule) == (
            f"Nigeria Country Rule - {rule.routing_configuration}"
        )

    def test_routing_configuration_reverse_relationship(self):
        rule = PaymentProviderRoutingRuleFactory()

        assert (
            rule.routing_configuration.routing_rules.get(pk=rule.pk)
            == rule
        )

    def test_all_rule_types_are_supported(self):
        for rule_type in PaymentProviderRoutingRule.RuleType.values:
            rule = PaymentProviderRoutingRuleFactory(
                rule_type=rule_type,
                field_name="customer_attribute" if rule_type == "CUSTOM" else "",
            )

            assert rule.rule_type == rule_type

    def test_all_operators_are_supported_with_valid_values(self):
        operator_values = {
            PaymentProviderRoutingRule.Operator.EQUALS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                "US",
            ),
            PaymentProviderRoutingRule.Operator.NOT_EQUALS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                "US",
            ),
            PaymentProviderRoutingRule.Operator.IN: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                ["US", "GB"],
            ),
            PaymentProviderRoutingRule.Operator.NOT_IN: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                ["US", "GB"],
            ),
            PaymentProviderRoutingRule.Operator.GREATER_THAN: (
                PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
                100,
            ),
            PaymentProviderRoutingRule.Operator.GREATER_THAN_OR_EQUAL: (
                PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
                100,
            ),
            PaymentProviderRoutingRule.Operator.LESS_THAN: (
                PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
                500,
            ),
            PaymentProviderRoutingRule.Operator.LESS_THAN_OR_EQUAL: (
                PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
                500,
            ),
            PaymentProviderRoutingRule.Operator.BETWEEN: (
                PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
                [100, 500],
            ),
            PaymentProviderRoutingRule.Operator.CONTAINS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                "US",
            ),
            PaymentProviderRoutingRule.Operator.NOT_CONTAINS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                "US",
            ),
            PaymentProviderRoutingRule.Operator.EXISTS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                {},
            ),
            PaymentProviderRoutingRule.Operator.NOT_EXISTS: (
                PaymentProviderRoutingRule.RuleType.COUNTRY,
                {},
            ),
        }

        for operator, (rule_type, value) in operator_values.items():
            rule = PaymentProviderRoutingRuleFactory(
                operator=operator,
                rule_type=rule_type,
                value=value,
            )

            assert rule.operator == operator

    def test_custom_rule_requires_field_name(self):
        rule = build_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
            field_name="",
        )

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "field_name" in exc_info.value.message_dict

    def test_custom_rule_accepts_field_name(self):
        rule = PaymentProviderRoutingRuleFactory(
            rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
            field_name="customer_segment",
            value="premium",
        )

        assert rule.field_name == "customer_segment"

    @pytest.mark.parametrize(
        "rule_type",
        [
            PaymentProviderRoutingRule.RuleType.COUNTRY,
            PaymentProviderRoutingRule.RuleType.REGION,
            PaymentProviderRoutingRule.RuleType.CURRENCY,
            PaymentProviderRoutingRule.RuleType.PAYMENT_METHOD,
            PaymentProviderRoutingRule.RuleType.CUSTOMER_TYPE,
            PaymentProviderRoutingRule.RuleType.TRANSACTION_TYPE,
            PaymentProviderRoutingRule.RuleType.PROVIDER_CAPABILITY,
            PaymentProviderRoutingRule.RuleType.RISK_LEVEL,
        ],
    )
    def test_numeric_operators_are_rejected_for_non_numeric_rule_types(
        self,
        rule_type,
    ):
        rule = build_rule(
            rule_type=rule_type,
            operator=PaymentProviderRoutingRule.Operator.GREATER_THAN,
            value=10,
        )

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "operator" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "operator",
        [
            PaymentProviderRoutingRule.Operator.GREATER_THAN,
            PaymentProviderRoutingRule.Operator.GREATER_THAN_OR_EQUAL,
            PaymentProviderRoutingRule.Operator.LESS_THAN,
            PaymentProviderRoutingRule.Operator.LESS_THAN_OR_EQUAL,
            PaymentProviderRoutingRule.Operator.BETWEEN,
        ],
    )
    def test_numeric_operators_accept_payment_amount_rules(self, operator):
        value = [100, 500] if operator == PaymentProviderRoutingRule.Operator.BETWEEN else 100

        rule = PaymentProviderRoutingRuleFactory(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=operator,
            value=value,
        )

        assert rule.operator == operator

    @pytest.mark.parametrize(
        "value",
        [
            {},
            [],
            "invalid",
            [100],
            [100, 200, 300],
            [True, 200],
            [200, 100],
        ],
    )
    def test_between_operator_rejects_invalid_values(self, value):
        rule = build_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=PaymentProviderRoutingRule.Operator.BETWEEN,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        [
            [100, 200],
            [0, 0],
            [-100, 200],
            [100.5, 200.75],
        ],
    )
    def test_between_operator_accepts_valid_numeric_boundaries(self, value):
        rule = PaymentProviderRoutingRuleFactory(
            rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
            operator=PaymentProviderRoutingRule.Operator.BETWEEN,
            value=value,
        )

        assert rule.value == value

    @pytest.mark.parametrize(
        "operator",
        [
            PaymentProviderRoutingRule.Operator.IN,
            PaymentProviderRoutingRule.Operator.NOT_IN,
        ],
    )
    def test_membership_operators_require_list_values(self, operator):
        rule = build_rule(
            operator=operator,
            value="US",
        )

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "operator",
        [
            PaymentProviderRoutingRule.Operator.IN,
            PaymentProviderRoutingRule.Operator.NOT_IN,
        ],
    )
    def test_membership_operators_accept_list_values(self, operator):
        rule = PaymentProviderRoutingRuleFactory(
            operator=operator,
            value=["US", "GB", "NG"],
        )

        assert rule.value == ["US", "GB", "NG"]

    @pytest.mark.parametrize(
        "operator",
        [
            PaymentProviderRoutingRule.Operator.EXISTS,
            PaymentProviderRoutingRule.Operator.NOT_EXISTS,
        ],
    )
    def test_existence_operators_accept_empty_values(self, operator):
        rule = PaymentProviderRoutingRuleFactory(
            operator=operator,
            value={},
        )

        assert rule.value == {}

    @pytest.mark.parametrize(
        "value",
        [
            "US",
            ["US"],
            {"country": "US"},
            1,
            True,
        ],
    )
    def test_existence_operators_reject_comparison_values(self, value):
        rule = build_rule(
            operator=PaymentProviderRoutingRule.Operator.EXISTS,
            value=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "value" in exc_info.value.message_dict

    def test_none_value_is_normalized_to_empty_dictionary(self):
        rule = build_rule(value=None)

        rule.full_clean()

        assert rule.value == {}

    @pytest.mark.parametrize(
        "invalid_rule_type",
        [
            "INVALID",
            "UNKNOWN",
            "country",
        ],
    )
    def test_invalid_rule_type_is_rejected(self, invalid_rule_type):
        rule = build_rule(rule_type=invalid_rule_type)

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "rule_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_operator",
        [
            "INVALID",
            "UNKNOWN",
            "equals",
        ],
    )
    def test_invalid_operator_is_rejected(self, invalid_operator):
        rule = build_rule(operator=invalid_operator)

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "operator" in exc_info.value.message_dict

    def test_rule_name_must_be_unique_within_configuration(self):
        existing = PaymentProviderRoutingRuleFactory(name="Country Check")
        duplicate = build_rule(
            routing_configuration=existing.routing_configuration,
            name=existing.name,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_rule_name_is_allowed_in_different_configurations(self):
        first = PaymentProviderRoutingRuleFactory(name="Country Check")
        second = PaymentProviderRoutingRuleFactory(name="Country Check")

        assert first.routing_configuration_id != second.routing_configuration_id
        assert first.name == second.name

    def test_database_enforces_unique_rule_name_per_configuration(self):
        existing = PaymentProviderRoutingRuleFactory(name="Currency Check")
        duplicate = PaymentProviderRoutingRuleFactory.build(
            routing_configuration=existing.routing_configuration,
            name=existing.name,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_rules_are_ordered_by_configuration_priority_and_name(self):
        configuration = make_saved_configuration()

        later = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration,
            name="Zebra Rule",
            priority=20,
        )
        earlier_name = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration,
            name="Alpha Rule",
            priority=10,
        )
        same_priority_first = PaymentProviderRoutingRuleFactory(
            routing_configuration=configuration,
            name="Aardvark Rule",
            priority=10,
        )

        rules = list(
            PaymentProviderRoutingRule.objects.filter(
                routing_configuration=configuration,
            )
        )

        assert rules.index(same_priority_first) < rules.index(earlier_name)
        assert rules.index(earlier_name) < rules.index(later)

    def test_disabled_rule_can_be_saved(self):
        rule = PaymentProviderRoutingRuleFactory(is_enabled=False)

        assert rule.is_enabled is False

    def test_optional_rule_can_be_saved(self):
        rule = PaymentProviderRoutingRuleFactory(is_required=False)

        assert rule.is_required is False

    def test_blank_description_is_allowed(self):
        rule = PaymentProviderRoutingRuleFactory(description="")

        assert rule.description == ""

    def test_blank_field_name_is_allowed_for_non_custom_rule(self):
        rule = PaymentProviderRoutingRuleFactory(
            rule_type=PaymentProviderRoutingRule.RuleType.COUNTRY,
            field_name="",
        )

        assert rule.field_name == ""

    def test_save_runs_model_validation(self):
        rule = build_rule(
            rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
            field_name="",
        )

        with pytest.raises(ValidationError):
            rule.save()

    def test_update_runs_model_validation(self):
        rule = PaymentProviderRoutingRuleFactory()
        rule.rule_type = PaymentProviderRoutingRule.RuleType.CUSTOM
        rule.field_name = ""

        with pytest.raises(ValidationError):
            rule.save()

    def test_created_and_updated_timestamps_are_populated(self):
        rule = PaymentProviderRoutingRuleFactory()

        assert rule.created_at is not None
        assert rule.updated_at is not None

    def test_updated_at_is_refreshed_after_save(self):
        rule = PaymentProviderRoutingRuleFactory()
        original_updated_at = rule.updated_at

        rule.name = "Updated Routing Rule"
        rule.save()
        rule.refresh_from_db()

        assert rule.updated_at >= original_updated_at
        assert rule.name == "Updated Routing Rule"

    def test_rule_can_be_deleted(self):
        rule = PaymentProviderRoutingRuleFactory()
        rule_id = rule.pk

        rule.delete()

        assert not PaymentProviderRoutingRule.objects.filter(
            pk=rule_id
        ).exists()

    def test_deleting_configuration_cascades_to_its_rules(self):
        rule = PaymentProviderRoutingRuleFactory()
        rule_id = rule.pk

        rule.routing_configuration.delete()

        assert not PaymentProviderRoutingRule.objects.filter(
            pk=rule_id
        ).exists()

    def test_model_meta_configuration(self):
        model = PaymentProviderRoutingRule

        assert model._meta.ordering == (
            "routing_configuration",
            "priority",
            "name",
        )
        assert str(model._meta.verbose_name) == (
            "Payment Provider Routing Rule"
        )
        assert str(model._meta.verbose_name_plural) == (
            "Payment Provider Routing Rules"
        )

    def test_expected_database_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentProviderRoutingRule._meta.indexes
        }

        assert "pprr_config_enabled_idx" in index_names
        assert "pprr_config_priority_idx" in index_names
        assert "pprr_type_enabled_idx" in index_names

    def test_unique_constraint_is_defined(self):
        constraints = {
            constraint.name: constraint
            for constraint in PaymentProviderRoutingRule._meta.constraints
        }

        assert "pprr_config_name_unique" in constraints
        assert constraints["pprr_config_name_unique"].fields == (
            "routing_configuration",
            "name",
        )