from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_routing_rule_selector import (
    get_payment_provider_routing_rule,
    get_payment_provider_routing_rule_queryset,
    get_payment_provider_routing_rules_by_configuration,
    get_payment_provider_routing_rules_for_evaluation,
    get_required_payment_provider_routing_rules_for_evaluation,
    payment_provider_routing_rule_name_exists,
)


RULE_CONTEXT_FIELDS = {
    PaymentProviderRoutingRule.RuleType.COUNTRY: "country",
    PaymentProviderRoutingRule.RuleType.REGION: "region",
    PaymentProviderRoutingRule.RuleType.CURRENCY: "currency",
    PaymentProviderRoutingRule.RuleType.PAYMENT_METHOD: "payment_method",
    PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT: "amount",
    PaymentProviderRoutingRule.RuleType.CUSTOMER_TYPE: "customer_type",
    PaymentProviderRoutingRule.RuleType.TRANSACTION_TYPE: "transaction_type",
    PaymentProviderRoutingRule.RuleType.PROVIDER_CAPABILITY: "provider_capabilities",
    PaymentProviderRoutingRule.RuleType.RISK_LEVEL: "risk_level",
}

NUMERIC_OPERATORS = {
    PaymentProviderRoutingRule.Operator.GREATER_THAN,
    PaymentProviderRoutingRule.Operator.GREATER_THAN_OR_EQUAL,
    PaymentProviderRoutingRule.Operator.LESS_THAN,
    PaymentProviderRoutingRule.Operator.LESS_THAN_OR_EQUAL,
    PaymentProviderRoutingRule.Operator.BETWEEN,
}


def _normalize_uuid(value, *, field_name="id"):
    """Normalize a UUID and raise a field-specific validation error if invalid."""
    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            {field_name: _("A valid UUID is required.")}
        )


def _normalize_name(name):
    """Validate and normalize a routing rule name."""
    if not isinstance(name, str):
        raise ValidationError({"name": _("A rule name is required.")})

    name = name.strip()
    if not name:
        raise ValidationError({"name": _("A rule name cannot be empty.")})

    if len(name) > 150:
        raise ValidationError(
            {"name": _("A rule name cannot exceed 150 characters.")}
        )

    return name


def _validate_configuration(configuration_id):
    """Ensure that the supplied routing configuration identifier is valid."""
    return _normalize_uuid(
        configuration_id,
        field_name="routing_configuration",
    )


def _validate_unique_name(
    routing_configuration_id,
    name,
    *,
    exclude_id=None,
):
    """Prevent duplicate rule names within one routing configuration."""
    if payment_provider_routing_rule_name_exists(
        routing_configuration_id,
        name,
        exclude_id=exclude_id,
    ):
        raise ValidationError(
            {
                "name": _(
                    "A routing rule with this name already exists "
                    "for the selected configuration."
                )
            }
        )


def _validate_rule_data(data, *, partial=False):
    """Validate fields accepted by create and update operations."""
    if not isinstance(data, dict):
        raise ValidationError(
            _("Routing rule data must be provided as a dictionary.")
        )

    allowed_fields = {
        "name",
        "description",
        "rule_type",
        "field_name",
        "operator",
        "value",
        "is_enabled",
        "is_required",
        "priority",
    }

    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        raise ValidationError(
            {
                field: _("This field cannot be changed through this service.")
                for field in unknown_fields
            }
        )

    if not partial and "name" not in data:
        raise ValidationError({"name": _("A rule name is required.")})

    if "name" in data:
        data["name"] = _normalize_name(data["name"])

    if "field_name" in data:
        if not isinstance(data["field_name"], str):
            raise ValidationError(
                {"field_name": _("Field name must be a string.")}
            )
        data["field_name"] = data["field_name"].strip()

    if "description" in data and not isinstance(data["description"], str):
        raise ValidationError(
            {"description": _("Description must be a string.")}
        )

    if "priority" in data:
        try:
            priority = int(data["priority"])
        except (TypeError, ValueError):
            raise ValidationError(
                {"priority": _("Priority must be a non-negative integer.")}
            )

        if isinstance(data["priority"], bool) or priority < 0:
            raise ValidationError(
                {"priority": _("Priority must be a non-negative integer.")}
            )

        data["priority"] = priority

    for boolean_field in ("is_enabled", "is_required"):
        if boolean_field in data and not isinstance(
            data[boolean_field],
            bool,
        ):
            raise ValidationError(
                {boolean_field: _("This field must be a boolean value.")}
            )

    if "rule_type" in data:
        if data["rule_type"] not in PaymentProviderRoutingRule.RuleType.values:
            raise ValidationError(
                {"rule_type": _("Invalid payment provider routing rule type.")}
            )

    if "operator" in data:
        if data["operator"] not in PaymentProviderRoutingRule.Operator.values:
            raise ValidationError(
                {"operator": _("Invalid payment provider routing rule operator.")}
            )

    return data


def _save_rule(rule):
    """Validate and persist a routing rule, translating uniqueness conflicts."""
    try:
        rule.full_clean()
        rule.save()
    except IntegrityError as exc:
        raise ValidationError(
            {
                "name": _(
                    "A routing rule with this name already exists "
                    "for the selected configuration."
                )
            }
        ) from exc

    return rule


@transaction.atomic
def create_payment_provider_routing_rule(
    *,
    routing_configuration_id,
    name,
    rule_type,
    **kwargs,
):
    """
    Create a routing rule for a payment provider routing configuration.

    The model's validation rules are applied before persistence. Rule names
    must be unique within their routing configuration.
    """
    configuration_id = _validate_configuration(routing_configuration_id)

    data = {
        "name": name,
        "rule_type": rule_type,
        **kwargs,
    }
    data = _validate_rule_data(data)

    _validate_unique_name(
        configuration_id,
        data["name"],
    )

    rule = PaymentProviderRoutingRule(
        routing_configuration_id=configuration_id,
        **data,
    )

    return _save_rule(rule)


@transaction.atomic
def update_payment_provider_routing_rule(rule_id, **kwargs):
    """
    Update an existing routing rule.

    The routing configuration relationship cannot be changed through this
    operation. Use a dedicated migration or reassignment workflow if a rule
    must be moved between configurations.
    """
    normalized_id = _normalize_uuid(rule_id)
    rule = get_payment_provider_routing_rule(normalized_id)

    if rule is None:
        raise ValidationError(
            {"rule_id": _("The requested routing rule does not exist.")}
        )

    data = _validate_rule_data(kwargs, partial=True)

    if not data:
        return rule

    if "name" in data:
        _validate_unique_name(
            rule.routing_configuration_id,
            data["name"],
            exclude_id=rule.pk,
        )

    for field, value in data.items():
        setattr(rule, field, value)

    return _save_rule(rule)


@transaction.atomic
def delete_payment_provider_routing_rule(rule_id):
    """Delete a routing rule and return whether a record was deleted."""
    normalized_id = _normalize_uuid(rule_id)
    rule = get_payment_provider_routing_rule(normalized_id)

    if rule is None:
        return False

    rule.delete()
    return True


@transaction.atomic
def set_payment_provider_routing_rule_enabled(rule_id, *, is_enabled):
    """Enable or disable a routing rule."""
    if not isinstance(is_enabled, bool):
        raise ValidationError(
            {"is_enabled": _("Enabled state must be a boolean value.")}
        )

    return update_payment_provider_routing_rule(
        rule_id,
        is_enabled=is_enabled,
    )


@transaction.atomic
def enable_payment_provider_routing_rule(rule_id):
    """Enable a routing rule."""
    return set_payment_provider_routing_rule_enabled(
        rule_id,
        is_enabled=True,
    )


@transaction.atomic
def disable_payment_provider_routing_rule(rule_id):
    """Disable a routing rule."""
    return set_payment_provider_routing_rule_enabled(
        rule_id,
        is_enabled=False,
    )


@transaction.atomic
def set_payment_provider_routing_rule_required(rule_id, *, is_required):
    """Set whether a rule is mandatory for provider eligibility."""
    if not isinstance(is_required, bool):
        raise ValidationError(
            {"is_required": _("Required state must be a boolean value.")}
        )

    return update_payment_provider_routing_rule(
        rule_id,
        is_required=is_required,
    )


@transaction.atomic
def change_payment_provider_routing_rule_priority(rule_id, priority):
    """Change the evaluation priority of a routing rule."""
    return update_payment_provider_routing_rule(
        rule_id,
        priority=priority,
    )


@transaction.atomic
def reorder_payment_provider_routing_rules(
    routing_configuration_id,
    ordered_rule_ids,
    *,
    starting_priority=100,
    priority_step=100,
):
    """
    Assign priorities to rules in the supplied order.

    Every supplied rule must belong to the selected routing configuration.
    The operation is atomic, so partial reordering is not persisted.
    """
    configuration_id = _validate_configuration(routing_configuration_id)

    if not isinstance(ordered_rule_ids, (list, tuple)):
        raise ValidationError(
            {"ordered_rule_ids": _("Rule IDs must be provided as a list.")}
        )

    if not ordered_rule_ids:
        return []

    if isinstance(starting_priority, bool) or isinstance(priority_step, bool):
        raise ValidationError(
            {"priority": _("Priority values must be non-negative integers.")}
        )

    try:
        starting_priority = int(starting_priority)
        priority_step = int(priority_step)
    except (TypeError, ValueError):
        raise ValidationError(
            {"priority": _("Priority values must be non-negative integers.")}
        )

    if starting_priority < 0 or priority_step <= 0:
        raise ValidationError(
            {"priority": _("Starting priority must be non-negative and step positive.")}
        )

    normalized_ids = [
        _normalize_uuid(rule_id, field_name="ordered_rule_ids")
        for rule_id in ordered_rule_ids
    ]

    if len(normalized_ids) != len(set(normalized_ids)):
        raise ValidationError(
            {"ordered_rule_ids": _("A routing rule cannot appear more than once.")}
        )

    rules = list(
        get_payment_provider_routing_rules_by_configuration(
            configuration_id,
        ).filter(pk__in=normalized_ids)
    )
    rules_by_id = {rule.pk: rule for rule in rules}

    if len(rules_by_id) != len(normalized_ids):
        raise ValidationError(
            {
                "ordered_rule_ids": _(
                    "Every supplied rule must belong to the selected "
                    "routing configuration."
                )
            }
        )

    reordered_rules = []

    for index, rule_id in enumerate(normalized_ids):
        rule = rules_by_id[rule_id]
        rule.priority = starting_priority + (index * priority_step)
        reordered_rules.append(rule)

    for rule in reordered_rules:
        rule.full_clean()

    PaymentProviderRoutingRule.objects.bulk_update(
        reordered_rules,
        ["priority", "updated_at"],
    )

    return reordered_rules


def get_payment_provider_routing_rule_for_service(rule_id):
    """Retrieve one routing rule using the shared selector."""
    normalized_id = _normalize_uuid(rule_id)
    return get_payment_provider_routing_rule(normalized_id)


def list_payment_provider_routing_rules_for_service(**filters):
    """Return routing rules matching the supplied selector filters."""
    return get_payment_provider_routing_rule_queryset(**filters)


def list_configuration_routing_rules(
    routing_configuration_id,
    *,
    include_disabled=False,
    is_required=None,
):
    """List rules for one configuration in evaluation order."""
    configuration_id = _validate_configuration(routing_configuration_id)

    filters = {"is_required": is_required}
    if not include_disabled:
        filters["is_enabled"] = True

    return get_payment_provider_routing_rules_by_configuration(
        configuration_id,
        **filters,
        order_by=("priority", "name"),
    )


def _get_context_value(context, field_name):
    """Retrieve a context value from a dictionary or object."""
    if isinstance(context, dict):
        return field_name in context, context.get(field_name)

    if context is None:
        return False, None

    try:
        return hasattr(context, field_name), getattr(context, field_name, None)
    except (AttributeError, TypeError):
        return False, None


def _to_decimal(value):
    """Convert a numeric value to Decimal without accepting booleans."""
    if isinstance(value, bool) or value is None:
        raise InvalidOperation

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidOperation


def _evaluate_numeric_operator(actual, expected, operator):
    """Evaluate numeric routing-rule comparisons."""
    actual_number = _to_decimal(actual)

    if operator == PaymentProviderRoutingRule.Operator.BETWEEN:
        lower, upper = expected
        return _to_decimal(lower) <= actual_number <= _to_decimal(upper)

    expected_number = _to_decimal(expected)

    comparisons = {
        PaymentProviderRoutingRule.Operator.GREATER_THAN: (
            actual_number > expected_number
        ),
        PaymentProviderRoutingRule.Operator.GREATER_THAN_OR_EQUAL: (
            actual_number >= expected_number
        ),
        PaymentProviderRoutingRule.Operator.LESS_THAN: (
            actual_number < expected_number
        ),
        PaymentProviderRoutingRule.Operator.LESS_THAN_OR_EQUAL: (
            actual_number <= expected_number
        ),
    }

    return comparisons[operator]


def evaluate_payment_provider_routing_rule(rule, payment_context):
    """
    Evaluate one routing rule against a payment context.

    Returns a boolean indicating whether the rule condition matches. A
    missing context field fails ordinary comparisons and satisfies NOT_EXISTS.
    """
    if not isinstance(rule, PaymentProviderRoutingRule):
        raise ValidationError(
            _("A valid payment provider routing rule instance is required.")
        )

    if not isinstance(payment_context, dict) and payment_context is None:
        raise ValidationError(
            _("A payment context dictionary or object is required.")
        )

    field_name = (
        rule.field_name
        if rule.rule_type == PaymentProviderRoutingRule.RuleType.CUSTOM
        else RULE_CONTEXT_FIELDS.get(rule.rule_type)
    )

    if not field_name:
        return False

    exists, actual = _get_context_value(payment_context, field_name)
    operator = rule.operator
    expected = rule.value

    if operator == PaymentProviderRoutingRule.Operator.EXISTS:
        return exists and actual is not None

    if operator == PaymentProviderRoutingRule.Operator.NOT_EXISTS:
        return not exists or actual is None

    if not exists:
        return False

    if operator == PaymentProviderRoutingRule.Operator.EQUALS:
        return actual == expected

    if operator == PaymentProviderRoutingRule.Operator.NOT_EQUALS:
        return actual != expected

    if operator == PaymentProviderRoutingRule.Operator.IN:
        return actual in expected

    if operator == PaymentProviderRoutingRule.Operator.NOT_IN:
        return actual not in expected

    if operator in NUMERIC_OPERATORS:
        try:
            return _evaluate_numeric_operator(
                actual,
                expected,
                operator,
            )
        except (InvalidOperation, TypeError, ValueError):
            return False

    if operator == PaymentProviderRoutingRule.Operator.CONTAINS:
        try:
            return expected in actual
        except TypeError:
            return False

    if operator == PaymentProviderRoutingRule.Operator.NOT_CONTAINS:
        try:
            return expected not in actual
        except TypeError:
            return False

    return False


def evaluate_payment_provider_routing_rules(
    routing_configuration_id,
    payment_context,
    *,
    required_only=False,
):
    """
    Evaluate enabled rules for one routing configuration.

    Returns a result dictionary containing the overall match state and
    individual rule outcomes. Required-rule failures make the configuration
    ineligible; optional-rule failures are reported but do not make it
    ineligible.
    """
    configuration_id = _validate_configuration(routing_configuration_id)

    rules = (
        get_required_payment_provider_routing_rules_for_evaluation(
            configuration_id,
        )
        if required_only
        else get_payment_provider_routing_rules_for_evaluation(
            configuration_id,
        )
    )

    results = []
    required_failures = []

    for rule in rules:
        matched = evaluate_payment_provider_routing_rule(
            rule,
            payment_context,
        )

        results.append(
            {
                "rule_id": rule.pk,
                "rule_name": rule.name,
                "rule_type": rule.rule_type,
                "is_required": rule.is_required,
                "matched": matched,
            }
        )

        if rule.is_required and not matched:
            required_failures.append(rule.pk)

    return {
        "routing_configuration_id": configuration_id,
        "is_eligible": not required_failures,
        "required_failures": required_failures,
        "results": results,
    }


def evaluate_provider_routing_rules(
    provider_id,
    payment_context,
    *,
    environment=None,
):
    """
    Evaluate all enabled rules across a provider's enabled configurations.

    Each configuration is evaluated independently. A configuration is
    eligible when all of its enabled required rules match.
    """
    from core.finance.payment_providers.selectors.provider_routing.payment_provider_routing_rule_selector import (
        get_payment_provider_routing_rules_for_provider_evaluation,
    )

    normalized_provider_id = _normalize_uuid(
        provider_id,
        field_name="provider_id",
    )

    rules = get_payment_provider_routing_rules_for_provider_evaluation(
        normalized_provider_id,
        environment=environment,
    )

    grouped_rules = {}

    for rule in rules:
        grouped_rules.setdefault(
            rule.routing_configuration_id,
            [],
        ).append(rule)

    configuration_results = []

    for configuration_id, configuration_rules in grouped_rules.items():
        rule_results = []
        required_failures = []

        for rule in configuration_rules:
            matched = evaluate_payment_provider_routing_rule(
                rule,
                payment_context,
            )

            rule_results.append(
                {
                    "rule_id": rule.pk,
                    "rule_name": rule.name,
                    "rule_type": rule.rule_type,
                    "is_required": rule.is_required,
                    "matched": matched,
                }
            )

            if rule.is_required and not matched:
                required_failures.append(rule.pk)

        configuration_results.append(
            {
                "routing_configuration_id": configuration_id,
                "is_eligible": not required_failures,
                "required_failures": required_failures,
                "results": rule_results,
            }
        )

    return {
        "provider_id": normalized_provider_id,
        "is_eligible": any(
            result["is_eligible"]
            for result in configuration_results
        ),
        "configurations": configuration_results,
    }


@transaction.atomic
def duplicate_payment_provider_routing_rule(
    rule_id,
    *,
    name,
    priority=None,
):
    """
    Duplicate a routing rule within its existing routing configuration.

    The duplicate retains the original condition and required state but is
    created disabled to avoid changing routing behavior unexpectedly.
    """
    normalized_id = _normalize_uuid(rule_id)
    original = get_payment_provider_routing_rule(normalized_id)

    if original is None:
        raise ValidationError(
            {"rule_id": _("The requested routing rule does not exist.")}
        )

    name = _normalize_name(name)

    _validate_unique_name(
        original.routing_configuration_id,
        name,
    )

    if priority is None:
        priority = original.priority

    data = {
        "name": name,
        "description": original.description,
        "rule_type": original.rule_type,
        "field_name": original.field_name,
        "operator": original.operator,
        "value": original.value,
        "is_enabled": False,
        "is_required": original.is_required,
        "priority": priority,
    }

    return create_payment_provider_routing_rule(
        routing_configuration_id=original.routing_configuration_id,
        **data,
    )


@transaction.atomic
def bulk_enable_payment_provider_routing_rules(
    rule_ids,
    *,
    is_enabled=True,
):
    """Enable or disable a collection of routing rules atomically."""
    if not isinstance(is_enabled, bool):
        raise ValidationError(
            {"is_enabled": _("Enabled state must be a boolean value.")}
        )

    if not isinstance(rule_ids, (list, tuple, set)):
        raise ValidationError(
            {"rule_ids": _("Rule IDs must be provided as a collection.")}
        )

    normalized_ids = [
        _normalize_uuid(rule_id, field_name="rule_ids")
        for rule_id in rule_ids
    ]

    if len(normalized_ids) != len(set(normalized_ids)):
        raise ValidationError(
            {"rule_ids": _("Duplicate rule IDs are not allowed.")}
        )

    rules = list(
        get_payment_provider_routing_rule_queryset().filter(
            pk__in=normalized_ids,
        )
    )

    if len(rules) != len(normalized_ids):
        raise ValidationError(
            {"rule_ids": _("One or more routing rules do not exist.")}
        )

    for rule in rules:
        rule.is_enabled = is_enabled
        rule.full_clean()

    if rules:
        PaymentProviderRoutingRule.objects.bulk_update(
            rules,
            ["is_enabled", "updated_at"],
        )

    return rules


@transaction.atomic
def bulk_update_payment_provider_routing_rule_required_state(
    rule_ids,
    *,
    is_required,
):
    """Set the required state for multiple routing rules atomically."""
    if not isinstance(is_required, bool):
        raise ValidationError(
            {"is_required": _("Required state must be a boolean value.")}
        )

    if not isinstance(rule_ids, (list, tuple, set)):
        raise ValidationError(
            {"rule_ids": _("Rule IDs must be provided as a collection.")}
        )

    normalized_ids = [
        _normalize_uuid(rule_id, field_name="rule_ids")
        for rule_id in rule_ids
    ]

    if len(normalized_ids) != len(set(normalized_ids)):
        raise ValidationError(
            {"rule_ids": _("Duplicate rule IDs are not allowed.")}
        )

    rules = list(
        get_payment_provider_routing_rule_queryset().filter(
            pk__in=normalized_ids,
        )
    )

    if len(rules) != len(normalized_ids):
        raise ValidationError(
            {"rule_ids": _("One or more routing rules do not exist.")}
        )

    for rule in rules:
        rule.is_required = is_required
        rule.full_clean()

    if rules:
        PaymentProviderRoutingRule.objects.bulk_update(
            rules,
            ["is_required", "updated_at"],
        )

    return rules


@transaction.atomic
def delete_payment_provider_routing_rules(rule_ids):
    """Delete multiple routing rules atomically."""
    if not isinstance(rule_ids, (list, tuple, set)):
        raise ValidationError(
            {"rule_ids": _("Rule IDs must be provided as a collection.")}
        )

    normalized_ids = [
        _normalize_uuid(rule_id, field_name="rule_ids")
        for rule_id in rule_ids
    ]

    if len(normalized_ids) != len(set(normalized_ids)):
        raise ValidationError(
            {"rule_ids": _("Duplicate rule IDs are not allowed.")}
        )

    queryset = PaymentProviderRoutingRule.objects.filter(
        pk__in=normalized_ids,
    )

    existing_count = queryset.count()
    if existing_count != len(normalized_ids):
        raise ValidationError(
            {"rule_ids": _("One or more routing rules do not exist.")}
        )

    deleted_count, _ = queryset.delete()
    return deleted_count