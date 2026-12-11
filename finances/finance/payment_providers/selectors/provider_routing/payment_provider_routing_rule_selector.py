from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_rule import (
    PaymentProviderRoutingRule,
)


DEFAULT_ORDERING = (
    "routing_configuration",
    "priority",
    "name",
)

ALLOWED_ORDERING_FIELDS = {
    "id",
    "name",
    "rule_type",
    "field_name",
    "operator",
    "is_enabled",
    "is_required",
    "priority",
    "created_at",
    "updated_at",
    "routing_configuration",
    "routing_configuration__environment",
    "routing_configuration__routing_strategy",
    "routing_configuration__is_enabled",
    "routing_configuration__priority",
    "routing_configuration__provider__name",
    "routing_configuration__provider__code",
}

SEARCH_FIELDS = (
    "name",
    "description",
    "rule_type",
    "field_name",
    "operator",
    "routing_configuration__environment",
    "routing_configuration__routing_strategy",
    "routing_configuration__provider__name",
    "routing_configuration__provider__code",
)


def _normalize_uuid(value):
    """
    Normalize a UUID value.

    Return None when the supplied value cannot be interpreted as a UUID.
    """
    if value is None:
        return None

    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_uuid_list(values):
    """
    Normalize an iterable of UUID values.

    Return None when the input is not a supported collection or contains
    no valid UUID values.
    """
    if values is None:
        return None

    if isinstance(values, (str, UUID)):
        values = [values]

    if not isinstance(values, (list, tuple, set)):
        return None

    normalized = []

    for value in values:
        normalized_value = _normalize_uuid(value)
        if normalized_value is not None:
            normalized.append(normalized_value)

    return normalized or None


def _normalize_ordering(order_by=None):
    """
    Validate and normalize ordering fields.

    Invalid ordering fields are ignored. If no valid fields remain, use
    the selector's default ordering.
    """
    if order_by is None:
        return DEFAULT_ORDERING

    if isinstance(order_by, str):
        ordering_fields = [order_by]
    elif isinstance(order_by, (list, tuple)):
        ordering_fields = list(order_by)
    else:
        return DEFAULT_ORDERING

    normalized = []

    for field in ordering_fields:
        if not isinstance(field, str):
            continue

        field = field.strip()
        if not field:
            continue

        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in ALLOWED_ORDERING_FIELDS:
            continue

        normalized.append(f"-{field_name}" if descending else field_name)

    return tuple(normalized) if normalized else DEFAULT_ORDERING


def _apply_limit(queryset, limit=None):
    """Apply a positive result limit when one is supplied."""
    if limit is None:
        return queryset

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        return queryset

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def _apply_search(queryset, search):
    """Filter routing rules using rule, configuration, and provider fields."""
    if not isinstance(search, str):
        return queryset

    search = search.strip()
    if not search:
        return queryset

    search_query = Q()

    for field in SEARCH_FIELDS:
        search_query |= Q(**{f"{field}__icontains": search})

    return queryset.filter(search_query)


def get_payment_provider_routing_rule_queryset(
    *,
    rule_ids=None,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    rule_type=None,
    operator=None,
    field_name=None,
    is_enabled=None,
    is_required=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    name=None,
    search=None,
    value=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
):
    """
    Return an optimized queryset of payment provider routing rules.

    Supports filtering by rule identity, routing configuration, provider,
    environment, strategy, rule type, operator, field name, enabled and
    required state, priority, value, search term, and timestamps.

    The related routing configuration and provider are selected eagerly
    to avoid additional queries when accessing related objects.
    """
    queryset = PaymentProviderRoutingRule.objects.select_related(
        "routing_configuration",
        "routing_configuration__provider",
    )

    if rule_ids is not None:
        normalized_rule_ids = _normalize_uuid_list(rule_ids)
        if normalized_rule_ids is None:
            return queryset.none()

        queryset = queryset.filter(pk__in=normalized_rule_ids)

    if routing_configuration_id is not None:
        normalized_configuration_id = _normalize_uuid(
            routing_configuration_id,
        )
        if normalized_configuration_id is None:
            return queryset.none()

        queryset = queryset.filter(
            routing_configuration_id=normalized_configuration_id,
        )

    if provider_id is not None:
        normalized_provider_id = _normalize_uuid(provider_id)
        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(
            routing_configuration__provider_id=normalized_provider_id,
        )

    if environment is not None:
        queryset = queryset.filter(
            routing_configuration__environment=environment,
        )

    if routing_strategy is not None:
        queryset = queryset.filter(
            routing_configuration__routing_strategy=routing_strategy,
        )

    if rule_type is not None:
        if isinstance(rule_type, (list, tuple, set)):
            queryset = queryset.filter(rule_type__in=rule_type)
        else:
            queryset = queryset.filter(rule_type=rule_type)

    if operator is not None:
        if isinstance(operator, (list, tuple, set)):
            queryset = queryset.filter(operator__in=operator)
        else:
            queryset = queryset.filter(operator=operator)

    if field_name is not None:
        queryset = queryset.filter(field_name=field_name)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_required is not None:
        queryset = queryset.filter(is_required=is_required)

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if name is not None:
        queryset = queryset.filter(name__iexact=name)

    if value is not None:
        queryset = queryset.filter(value=value)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    queryset = _apply_search(queryset, search)
    queryset = queryset.order_by(*_normalize_ordering(order_by))

    return _apply_limit(queryset, limit)


def get_payment_provider_routing_rules(
    *,
    rule_ids=None,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    routing_strategy=None,
    rule_type=None,
    operator=None,
    field_name=None,
    is_enabled=None,
    is_required=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    name=None,
    search=None,
    value=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
):
    """Return payment provider routing rules matching the supplied filters."""
    return get_payment_provider_routing_rule_queryset(
        rule_ids=rule_ids,
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        rule_type=rule_type,
        operator=operator,
        field_name=field_name,
        is_enabled=is_enabled,
        is_required=is_required,
        priority=priority,
        min_priority=min_priority,
        max_priority=max_priority,
        name=name,
        search=search,
        value=value,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        order_by=order_by,
        limit=limit,
    )


def get_payment_provider_routing_rule(rule_id):
    """Retrieve a routing rule by its UUID."""
    normalized_id = _normalize_uuid(rule_id)
    if normalized_id is None:
        return None

    return (
        get_payment_provider_routing_rule_queryset()
        .filter(pk=normalized_id)
        .first()
    )


def get_payment_provider_routing_rule_by_name(
    routing_configuration_id,
    name,
):
    """Retrieve a routing rule by name within a configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )

    if normalized_configuration_id is None or not isinstance(name, str):
        return None

    name = name.strip()
    if not name:
        return None

    return (
        get_payment_provider_routing_rule_queryset()
        .filter(
            routing_configuration_id=normalized_configuration_id,
            name__iexact=name,
        )
        .first()
    )


def get_payment_provider_routing_rules_by_ids(rule_ids):
    """Return routing rules matching a collection of UUIDs."""
    normalized_ids = _normalize_uuid_list(rule_ids)
    if normalized_ids is None:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset().filter(
        pk__in=normalized_ids,
    )


def get_payment_provider_routing_rules_by_configuration(
    routing_configuration_id,
    *,
    is_enabled=None,
    is_required=None,
    rule_type=None,
    order_by=None,
):
    """Return all rules belonging to a routing configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )
    if normalized_configuration_id is None:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=normalized_configuration_id,
        is_enabled=is_enabled,
        is_required=is_required,
        rule_type=rule_type,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_provider(
    provider_id,
    *,
    environment=None,
    is_enabled=None,
    is_required=None,
    rule_type=None,
    order_by=None,
):
    """Return routing rules belonging to a provider's configurations."""
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        provider_id=normalized_provider_id,
        environment=environment,
        is_enabled=is_enabled,
        is_required=is_required,
        rule_type=rule_type,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_environment(
    environment,
    *,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return routing rules for a processing environment."""
    if environment not in {"TEST", "LIVE"}:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        provider_id=provider_id,
        environment=environment,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_strategy(
    routing_strategy,
    *,
    provider_id=None,
    environment=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules belonging to configurations using a routing strategy."""
    if routing_strategy not in {
        "PRIORITY",
        "WEIGHTED",
        "ROUND_ROBIN",
        "LEAST_COST",
        "HEALTH_BASED",
    }:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        provider_id=provider_id,
        environment=environment,
        routing_strategy=routing_strategy,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_enabled_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    rule_type=None,
    order_by=None,
):
    """Return enabled routing rules, optionally scoped to a configuration."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        rule_type=rule_type,
        is_enabled=True,
        order_by=order_by,
    )


def get_disabled_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    order_by=None,
):
    """Return disabled routing rules."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        is_enabled=False,
        order_by=order_by,
    )


def get_required_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules that must be satisfied for provider eligibility."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        is_required=True,
        order_by=order_by,
    )


def get_optional_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules that do not independently determine provider eligibility."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        is_required=False,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_type(
    rule_type,
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    is_required=None,
    order_by=None,
):
    """Return routing rules matching a rule type."""
    valid_rule_types = set(PaymentProviderRoutingRule.RuleType.values)

    if isinstance(rule_type, (list, tuple, set)):
        rule_types = set(rule_type)
        if not rule_types or not rule_types.issubset(valid_rule_types):
            return PaymentProviderRoutingRule.objects.none()
    elif rule_type not in valid_rule_types:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        rule_type=rule_type,
        is_enabled=is_enabled,
        is_required=is_required,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_operator(
    operator,
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    is_required=None,
    order_by=None,
):
    """Return routing rules matching a comparison operator."""
    valid_operators = set(PaymentProviderRoutingRule.Operator.values)

    if isinstance(operator, (list, tuple, set)):
        operators = set(operator)
        if not operators or not operators.issubset(valid_operators):
            return PaymentProviderRoutingRule.objects.none()
    elif operator not in valid_operators:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        operator=operator,
        is_enabled=is_enabled,
        is_required=is_required,
        order_by=order_by,
    )


def get_custom_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return custom rules that evaluate named payment-context fields."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        rule_type=PaymentProviderRoutingRule.RuleType.CUSTOM,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_amount_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules that evaluate payment amounts."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        rule_type=PaymentProviderRoutingRule.RuleType.PAYMENT_AMOUNT,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_field_name(
    field_name,
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules evaluating a particular payment-context field."""
    if not isinstance(field_name, str):
        return PaymentProviderRoutingRule.objects.none()

    field_name = field_name.strip()
    if not field_name:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        field_name=field_name,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_by_priority_range(
    minimum,
    maximum,
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules whose priorities fall within an inclusive range."""
    if minimum is None or maximum is None:
        return PaymentProviderRoutingRule.objects.none()

    try:
        minimum = int(minimum)
        maximum = int(maximum)
    except (TypeError, ValueError):
        return PaymentProviderRoutingRule.objects.none()

    if minimum < 0 or maximum < minimum:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        min_priority=minimum,
        max_priority=maximum,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_created_between(
    start,
    end,
    *,
    routing_configuration_id=None,
    provider_id=None,
    order_by=None,
):
    """Return rules created within an inclusive datetime range."""
    if start is None or end is None or start > end:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        created_after=start,
        created_before=end,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_updated_between(
    start,
    end,
    *,
    routing_configuration_id=None,
    provider_id=None,
    order_by=None,
):
    """Return rules updated within an inclusive datetime range."""
    if start is None or end is None or start > end:
        return PaymentProviderRoutingRule.objects.none()

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        updated_after=start,
        updated_before=end,
        order_by=order_by,
    )


def search_payment_provider_routing_rules(
    search_term,
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    is_enabled=None,
    order_by=None,
    limit=None,
):
    """Search routing rules by rule details, configuration, and provider."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        is_enabled=is_enabled,
        search=search_term,
        order_by=order_by,
        limit=limit,
    )


def get_recent_payment_provider_routing_rules(
    *,
    limit=20,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
):
    """Return the most recently created routing rules."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        is_enabled=is_enabled,
        order_by="-created_at",
        limit=limit,
    )


def get_latest_payment_provider_routing_rule(
    *,
    routing_configuration_id=None,
    provider_id=None,
):
    """Return the most recently created matching routing rule."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        order_by="-created_at",
    ).first()


def get_first_payment_provider_routing_rule(
    *,
    routing_configuration_id=None,
    provider_id=None,
):
    """Return the first rule according to evaluation priority."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
    ).first()


def get_payment_provider_routing_rules_for_evaluation(
    routing_configuration_id,
):
    """
    Return enabled rules in evaluation order for one routing configuration.

    Only rules belonging to an enabled configuration are returned.
    """
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )
    if normalized_configuration_id is None:
        return PaymentProviderRoutingRule.objects.none()

    return (
        get_payment_provider_routing_rule_queryset()
        .filter(
            routing_configuration_id=normalized_configuration_id,
            routing_configuration__is_enabled=True,
            is_enabled=True,
        )
        .order_by("priority", "name")
    )


def get_payment_provider_routing_rules_for_provider_evaluation(
    provider_id,
    *,
    environment=None,
):
    """
    Return enabled rules for a provider's enabled routing configurations.

    Rules are ordered by configuration priority followed by rule priority.
    """
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None:
        return PaymentProviderRoutingRule.objects.none()

    queryset = (
        get_payment_provider_routing_rule_queryset()
        .filter(
            routing_configuration__provider_id=normalized_provider_id,
            routing_configuration__is_enabled=True,
            is_enabled=True,
        )
    )

    if environment is not None:
        queryset = queryset.filter(
            routing_configuration__environment=environment,
        )

    return queryset.order_by(
        "routing_configuration__priority",
        "routing_configuration__environment",
        "priority",
        "name",
    )


def get_required_payment_provider_routing_rules_for_evaluation(
    routing_configuration_id,
):
    """Return enabled, required rules for a routing configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )
    if normalized_configuration_id is None:
        return PaymentProviderRoutingRule.objects.none()

    return (
        get_payment_provider_routing_rule_queryset()
        .filter(
            routing_configuration_id=normalized_configuration_id,
            routing_configuration__is_enabled=True,
            is_enabled=True,
            is_required=True,
        )
        .order_by("priority", "name")
    )


def get_payment_provider_routing_rules_using_numeric_operators(
    *,
    routing_configuration_id=None,
    provider_id=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules using numeric comparison operators."""
    numeric_operators = [
        PaymentProviderRoutingRule.Operator.GREATER_THAN,
        PaymentProviderRoutingRule.Operator.GREATER_THAN_OR_EQUAL,
        PaymentProviderRoutingRule.Operator.LESS_THAN,
        PaymentProviderRoutingRule.Operator.LESS_THAN_OR_EQUAL,
        PaymentProviderRoutingRule.Operator.BETWEEN,
    ]

    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        operator=numeric_operators,
        is_enabled=is_enabled,
        order_by=order_by,
    )


def get_payment_provider_routing_rules_for_enabled_configurations(
    *,
    provider_id=None,
    environment=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules belonging to enabled routing configurations."""
    return (
        get_payment_provider_routing_rule_queryset(
            provider_id=provider_id,
            environment=environment,
            is_enabled=is_enabled,
            order_by=order_by,
        )
        .filter(routing_configuration__is_enabled=True)
    )


def get_payment_provider_routing_rules_for_disabled_configurations(
    *,
    provider_id=None,
    environment=None,
    is_enabled=None,
    order_by=None,
):
    """Return rules belonging to disabled routing configurations."""
    return (
        get_payment_provider_routing_rule_queryset(
            provider_id=provider_id,
            environment=environment,
            is_enabled=is_enabled,
            order_by=order_by,
        )
        .filter(routing_configuration__is_enabled=False)
    )


def payment_provider_routing_rule_exists(rule_id):
    """Check whether a routing rule with the supplied UUID exists."""
    normalized_id = _normalize_uuid(rule_id)
    if normalized_id is None:
        return False

    return PaymentProviderRoutingRule.objects.filter(
        pk=normalized_id,
    ).exists()


def payment_provider_routing_rule_exists_for_configuration(
    routing_configuration_id,
    *,
    name=None,
    rule_type=None,
    is_enabled=None,
):
    """Check whether a matching rule exists within a configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )
    if normalized_configuration_id is None:
        return False

    queryset = PaymentProviderRoutingRule.objects.filter(
        routing_configuration_id=normalized_configuration_id,
    )

    if name is not None:
        queryset = queryset.filter(name__iexact=name)

    if rule_type is not None:
        queryset = queryset.filter(rule_type=rule_type)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    return queryset.exists()


def payment_provider_routing_rule_name_exists(
    routing_configuration_id,
    name,
    *,
    exclude_id=None,
):
    """Check whether a rule name is already used in a configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )

    if normalized_configuration_id is None or not isinstance(name, str):
        return False

    name = name.strip()
    if not name:
        return False

    queryset = PaymentProviderRoutingRule.objects.filter(
        routing_configuration_id=normalized_configuration_id,
        name__iexact=name,
    )

    if exclude_id is not None:
        normalized_exclude_id = _normalize_uuid(exclude_id)
        if normalized_exclude_id is not None:
            queryset = queryset.exclude(pk=normalized_exclude_id)

    return queryset.exists()


def count_payment_provider_routing_rules(
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    rule_type=None,
    operator=None,
    is_enabled=None,
    is_required=None,
    search=None,
):
    """Count routing rules matching the supplied filters."""
    return get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        rule_type=rule_type,
        operator=operator,
        is_enabled=is_enabled,
        is_required=is_required,
        search=search,
    ).count()


def get_payment_provider_routing_rule_ids(
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    rule_type=None,
    is_enabled=None,
    is_required=None,
    order_by=None,
    limit=None,
):
    """Return UUIDs for routing rules matching the supplied filters."""
    queryset = get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        rule_type=rule_type,
        is_enabled=is_enabled,
        is_required=is_required,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list("id", flat=True)


def get_payment_provider_routing_rule_values(
    fields,
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    rule_type=None,
    is_enabled=None,
    is_required=None,
    order_by=None,
    limit=None,
):
    """Return dictionary values for selected routing-rule fields."""
    if isinstance(fields, str):
        fields = [fields]

    if not isinstance(fields, (list, tuple)) or not fields:
        return PaymentProviderRoutingRule.objects.none().values()

    queryset = get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        rule_type=rule_type,
        is_enabled=is_enabled,
        is_required=is_required,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values(*fields)


def get_payment_provider_routing_rule_values_list(
    field,
    *,
    routing_configuration_id=None,
    provider_id=None,
    environment=None,
    rule_type=None,
    is_enabled=None,
    is_required=None,
    flat=True,
    order_by=None,
    limit=None,
):
    """Return a values list for one routing-rule field."""
    if not isinstance(field, str) or not field.strip():
        return PaymentProviderRoutingRule.objects.none().values_list(
            "id",
            flat=True,
        )

    queryset = get_payment_provider_routing_rule_queryset(
        routing_configuration_id=routing_configuration_id,
        provider_id=provider_id,
        environment=environment,
        rule_type=rule_type,
        is_enabled=is_enabled,
        is_required=is_required,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list(field, flat=flat)