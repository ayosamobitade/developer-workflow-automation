from uuid import UUID

from django.db.models import Q

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_log import (
    PaymentProviderRoutingLog,
)


DEFAULT_ORDERING = (
    "-evaluated_at",
    "-created_at",
)

ALLOWED_ORDERING_FIELDS = {
    "id",
    "transaction",
    "transaction__reference",
    "transaction__provider__name",
    "transaction__provider__code",
    "transaction__environment",
    "routing_configuration",
    "routing_configuration__environment",
    "routing_configuration__routing_strategy",
    "routing_configuration__is_enabled",
    "routing_configuration__priority",
    "routing_configuration__provider__name",
    "routing_configuration__provider__code",
    "routing_rule",
    "decision",
    "selection_status",
    "priority",
    "error_code",
    "evaluation_duration_ms",
    "evaluated_at",
    "created_at",
}

SEARCH_FIELDS = (
    "transaction__reference",
    "transaction__provider__name",
    "transaction__provider__code",
    "transaction__environment",
    "routing_configuration__environment",
    "routing_configuration__routing_strategy",
    "routing_configuration__provider__name",
    "routing_configuration__provider__code",
    "routing_rule__name",
    "routing_rule__description",
    "decision",
    "selection_status",
    "reason",
    "error_code",
    "error_message",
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
    """Filter routing logs using transaction, rule, configuration, and diagnostic fields."""
    if not isinstance(search, str):
        return queryset

    search = search.strip()
    if not search:
        return queryset

    search_query = Q()

    for field in SEARCH_FIELDS:
        search_query |= Q(**{f"{field}__icontains": search})

    return queryset.filter(search_query)


def get_payment_provider_routing_log_queryset(
    *,
    log_ids=None,
    transaction_id=None,
    transaction_reference=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    routing_strategy=None,
    decision=None,
    selection_status=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    error_code=None,
    has_error=None,
    min_evaluation_duration_ms=None,
    max_evaluation_duration_ms=None,
    evaluated_after=None,
    evaluated_before=None,
    created_after=None,
    created_before=None,
    reason=None,
    search=None,
    metadata=None,
    order_by=None,
    limit=None,
):
    """
    Return an optimized queryset of payment provider routing logs.

    Supports filtering by log identity, transaction, provider, routing
    configuration, routing rule, environment, routing strategy, decision,
    selection status, priority, diagnostics, evaluation duration, metadata,
    search term, and timestamps.

    Related transaction, provider, routing configuration, and routing rule
    objects are selected eagerly to avoid additional queries when accessing
    related objects.
    """
    queryset = PaymentProviderRoutingLog.objects.select_related(
        "transaction",
        "transaction__provider",
        "routing_configuration",
        "routing_configuration__provider",
        "routing_rule",
    )

    if log_ids is not None:
        normalized_log_ids = _normalize_uuid_list(log_ids)
        if normalized_log_ids is None:
            return queryset.none()

        queryset = queryset.filter(pk__in=normalized_log_ids)

    if transaction_id is not None:
        normalized_transaction_id = _normalize_uuid(transaction_id)
        if normalized_transaction_id is None:
            return queryset.none()

        queryset = queryset.filter(
            transaction_id=normalized_transaction_id,
        )

    if transaction_reference is not None:
        if not isinstance(transaction_reference, str):
            return queryset.none()

        transaction_reference = transaction_reference.strip()
        if not transaction_reference:
            return queryset.none()

        queryset = queryset.filter(
            transaction__reference__iexact=transaction_reference,
        )

    if provider_id is not None:
        normalized_provider_id = _normalize_uuid(provider_id)
        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(
            transaction__provider_id=normalized_provider_id,
            routing_configuration__provider_id=normalized_provider_id,
        )

    if routing_configuration_id is not None:
        normalized_configuration_id = _normalize_uuid(
            routing_configuration_id,
        )
        if normalized_configuration_id is None:
            return queryset.none()

        queryset = queryset.filter(
            routing_configuration_id=normalized_configuration_id,
        )

    if routing_rule_id is not None:
        normalized_rule_id = _normalize_uuid(routing_rule_id)
        if normalized_rule_id is None:
            return queryset.none()

        queryset = queryset.filter(
            routing_rule_id=normalized_rule_id,
        )

    if environment is not None:
        queryset = queryset.filter(
            transaction__environment=environment,
            routing_configuration__environment=environment,
        )

    if routing_strategy is not None:
        queryset = queryset.filter(
            routing_configuration__routing_strategy=routing_strategy,
        )

    if decision is not None:
        if isinstance(decision, (list, tuple, set)):
            queryset = queryset.filter(decision__in=decision)
        else:
            queryset = queryset.filter(decision=decision)

    if selection_status is not None:
        if isinstance(selection_status, (list, tuple, set)):
            queryset = queryset.filter(selection_status__in=selection_status)
        else:
            queryset = queryset.filter(selection_status=selection_status)

    if priority is not None:
        queryset = queryset.filter(priority=priority)

    if min_priority is not None:
        queryset = queryset.filter(priority__gte=min_priority)

    if max_priority is not None:
        queryset = queryset.filter(priority__lte=max_priority)

    if error_code is not None:
        queryset = queryset.filter(error_code__iexact=error_code)

    if has_error is True:
        queryset = queryset.filter(
            Q(error_code__gt="")
            | Q(error_message__gt="")
            | Q(decision=PaymentProviderRoutingLog.Decision.FAILED)
        )
    elif has_error is False:
        queryset = queryset.filter(
            error_code="",
            error_message="",
        ).exclude(
            decision=PaymentProviderRoutingLog.Decision.FAILED,
        )

    if min_evaluation_duration_ms is not None:
        queryset = queryset.filter(
            evaluation_duration_ms__gte=min_evaluation_duration_ms,
        )

    if max_evaluation_duration_ms is not None:
        queryset = queryset.filter(
            evaluation_duration_ms__lte=max_evaluation_duration_ms,
        )

    if evaluated_after is not None:
        queryset = queryset.filter(evaluated_at__gte=evaluated_after)

    if evaluated_before is not None:
        queryset = queryset.filter(evaluated_at__lte=evaluated_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if reason is not None:
        queryset = queryset.filter(reason__icontains=reason)

    if metadata is not None:
        queryset = queryset.filter(metadata=metadata)

    queryset = _apply_search(queryset, search)
    queryset = queryset.order_by(*_normalize_ordering(order_by))

    return _apply_limit(queryset, limit)


def get_payment_provider_routing_logs(
    *,
    log_ids=None,
    transaction_id=None,
    transaction_reference=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    routing_strategy=None,
    decision=None,
    selection_status=None,
    priority=None,
    min_priority=None,
    max_priority=None,
    error_code=None,
    has_error=None,
    min_evaluation_duration_ms=None,
    max_evaluation_duration_ms=None,
    evaluated_after=None,
    evaluated_before=None,
    created_after=None,
    created_before=None,
    reason=None,
    search=None,
    metadata=None,
    order_by=None,
    limit=None,
):
    """Return payment provider routing logs matching the supplied filters."""
    return get_payment_provider_routing_log_queryset(
        log_ids=log_ids,
        transaction_id=transaction_id,
        transaction_reference=transaction_reference,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        environment=environment,
        routing_strategy=routing_strategy,
        decision=decision,
        selection_status=selection_status,
        priority=priority,
        min_priority=min_priority,
        max_priority=max_priority,
        error_code=error_code,
        has_error=has_error,
        min_evaluation_duration_ms=min_evaluation_duration_ms,
        max_evaluation_duration_ms=max_evaluation_duration_ms,
        evaluated_after=evaluated_after,
        evaluated_before=evaluated_before,
        created_after=created_after,
        created_before=created_before,
        reason=reason,
        search=search,
        metadata=metadata,
        order_by=order_by,
        limit=limit,
    )


def get_payment_provider_routing_log(log_id):
    """Retrieve a routing log by its UUID."""
    normalized_id = _normalize_uuid(log_id)
    if normalized_id is None:
        return None

    return (
        get_payment_provider_routing_log_queryset()
        .filter(pk=normalized_id)
        .first()
    )


def get_payment_provider_routing_logs_by_ids(log_ids):
    """Return routing logs matching a collection of UUIDs."""
    normalized_ids = _normalize_uuid_list(log_ids)
    if normalized_ids is None:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset().filter(
        pk__in=normalized_ids,
    )


def get_payment_provider_routing_logs_by_transaction(
    transaction_id,
    *,
    decision=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs belonging to one transaction."""
    normalized_transaction_id = _normalize_uuid(transaction_id)
    if normalized_transaction_id is None:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        transaction_id=normalized_transaction_id,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_configuration(
    routing_configuration_id,
    *,
    decision=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs belonging to one routing configuration."""
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
    )
    if normalized_configuration_id is None:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        routing_configuration_id=normalized_configuration_id,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_rule(
    routing_rule_id,
    *,
    decision=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs associated with one routing rule."""
    normalized_rule_id = _normalize_uuid(routing_rule_id)
    if normalized_rule_id is None:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        routing_rule_id=normalized_rule_id,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_provider(
    provider_id,
    *,
    environment=None,
    decision=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs belonging to a provider."""
    normalized_provider_id = _normalize_uuid(provider_id)
    if normalized_provider_id is None:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=normalized_provider_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_environment(
    environment,
    *,
    provider_id=None,
    decision=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs for a processing environment."""
    if environment not in {"TEST", "LIVE"}:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_decision(
    decision,
    *,
    provider_id=None,
    environment=None,
    selection_status=None,
    order_by=None,
):
    """Return routing logs matching one or more valid decisions."""
    valid_decisions = set(PaymentProviderRoutingLog.Decision.values)

    if isinstance(decision, (list, tuple, set)):
        decisions = set(decision)
        if not decisions or not decisions.issubset(valid_decisions):
            return PaymentProviderRoutingLog.objects.none()
    elif decision not in valid_decisions:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_selection_status(
    selection_status,
    *,
    provider_id=None,
    environment=None,
    decision=None,
    order_by=None,
):
    """Return routing logs matching one or more valid selection statuses."""
    valid_statuses = set(PaymentProviderRoutingLog.SelectionStatus.values)

    if isinstance(selection_status, (list, tuple, set)):
        statuses = set(selection_status)
        if not statuses or not statuses.issubset(valid_statuses):
            return PaymentProviderRoutingLog.objects.none()
    elif selection_status not in valid_statuses:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def get_failed_payment_provider_routing_logs(
    *,
    provider_id=None,
    environment=None,
    evaluated_after=None,
    evaluated_before=None,
    order_by=None,
):
    """Return failed routing decisions."""
    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=PaymentProviderRoutingLog.Decision.FAILED,
        evaluated_after=evaluated_after,
        evaluated_before=evaluated_before,
        order_by=order_by,
    )


def get_successful_payment_provider_routing_logs(
    *,
    provider_id=None,
    environment=None,
    evaluated_after=None,
    evaluated_before=None,
    order_by=None,
):
    """Return successfully routed or fallback routing decisions."""
    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=[
            PaymentProviderRoutingLog.Decision.ROUTED,
            PaymentProviderRoutingLog.Decision.FALLBACK,
        ],
        selection_status=PaymentProviderRoutingLog.SelectionStatus.SELECTED,
        evaluated_after=evaluated_after,
        evaluated_before=evaluated_before,
        order_by=order_by,
    )


def get_pending_payment_provider_routing_logs(
    *,
    provider_id=None,
    environment=None,
    order_by=None,
):
    """Return routing logs awaiting a final selection outcome."""
    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_with_errors(
    *,
    provider_id=None,
    environment=None,
    error_code=None,
    order_by=None,
):
    """Return routing logs containing error diagnostics."""
    queryset = get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        error_code=error_code,
        order_by=order_by,
    )

    if error_code is None:
        queryset = queryset.filter(
            Q(error_code__gt="")
            | Q(error_message__gt="")
            | Q(decision=PaymentProviderRoutingLog.Decision.FAILED)
        )

    return queryset


def get_payment_provider_routing_logs_by_priority_range(
    minimum,
    maximum,
    *,
    provider_id=None,
    routing_configuration_id=None,
    order_by=None,
):
    """Return routing logs whose priorities fall within an inclusive range."""
    if minimum is None or maximum is None:
        return PaymentProviderRoutingLog.objects.none()

    try:
        minimum = int(minimum)
        maximum = int(maximum)
    except (TypeError, ValueError):
        return PaymentProviderRoutingLog.objects.none()

    if minimum < 0 or maximum < minimum:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        min_priority=minimum,
        max_priority=maximum,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_by_duration_range(
    minimum,
    maximum,
    *,
    provider_id=None,
    environment=None,
    order_by=None,
):
    """Return routing logs whose evaluation durations fall within a range."""
    if minimum is None or maximum is None:
        return PaymentProviderRoutingLog.objects.none()

    try:
        minimum = int(minimum)
        maximum = int(maximum)
    except (TypeError, ValueError):
        return PaymentProviderRoutingLog.objects.none()

    if minimum < 0 or maximum < minimum:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        min_evaluation_duration_ms=minimum,
        max_evaluation_duration_ms=maximum,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_evaluated_between(
    start,
    end,
    *,
    provider_id=None,
    environment=None,
    decision=None,
    order_by=None,
):
    """Return routing logs evaluated within an inclusive datetime range."""
    if start is None or end is None or start > end:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        decision=decision,
        evaluated_after=start,
        evaluated_before=end,
        order_by=order_by,
    )


def get_payment_provider_routing_logs_created_between(
    start,
    end,
    *,
    provider_id=None,
    environment=None,
    order_by=None,
):
    """Return routing logs created within an inclusive datetime range."""
    if start is None or end is None or start > end:
        return PaymentProviderRoutingLog.objects.none()

    return get_payment_provider_routing_log_queryset(
        provider_id=provider_id,
        environment=environment,
        created_after=start,
        created_before=end,
        order_by=order_by,
    )


def search_payment_provider_routing_logs(
    search_term,
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    environment=None,
    decision=None,
    selection_status=None,
    order_by=None,
    limit=None,
):
    """Search routing logs by transaction, routing, provider, and diagnostic details."""
    return get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        search=search_term,
        order_by=order_by,
        limit=limit,
    )


def get_recent_payment_provider_routing_logs(
    *,
    limit=20,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    decision=None,
):
    """Return the most recently evaluated routing logs."""
    return get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        decision=decision,
        order_by="-evaluated_at",
        limit=limit,
    )


def get_latest_payment_provider_routing_log(
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
):
    """Return the latest evaluated matching routing log."""
    return get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        order_by="-evaluated_at",
    ).first()


def get_first_payment_provider_routing_log(
    *,
    transaction_id=None,
    routing_configuration_id=None,
):
    """Return the first routing log according to model ordering."""
    return get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        routing_configuration_id=routing_configuration_id,
    ).first()


def get_payment_provider_routing_logs_for_transaction_audit(
    transaction_id,
):
    """
    Return the complete routing decision history for one transaction.

    Logs are ordered chronologically so the sequence of routing decisions
    can be reconstructed.
    """
    normalized_transaction_id = _normalize_uuid(transaction_id)
    if normalized_transaction_id is None:
        return PaymentProviderRoutingLog.objects.none()

    return (
        get_payment_provider_routing_log_queryset()
        .filter(transaction_id=normalized_transaction_id)
        .order_by("evaluated_at", "created_at")
    )


def payment_provider_routing_log_exists(log_id):
    """Check whether a routing log with the supplied UUID exists."""
    normalized_id = _normalize_uuid(log_id)
    if normalized_id is None:
        return False

    return PaymentProviderRoutingLog.objects.filter(
        pk=normalized_id,
    ).exists()


def payment_provider_routing_logs_exist_for_transaction(
    transaction_id,
    *,
    decision=None,
    selection_status=None,
):
    """Check whether a transaction has matching routing log records."""
    normalized_transaction_id = _normalize_uuid(transaction_id)
    if normalized_transaction_id is None:
        return False

    queryset = PaymentProviderRoutingLog.objects.filter(
        transaction_id=normalized_transaction_id,
    )

    if decision is not None:
        queryset = queryset.filter(decision=decision)

    if selection_status is not None:
        queryset = queryset.filter(selection_status=selection_status)

    return queryset.exists()


def count_payment_provider_routing_logs(
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    decision=None,
    selection_status=None,
    has_error=None,
    evaluated_after=None,
    evaluated_before=None,
    created_after=None,
    created_before=None,
    search=None,
):
    """Count routing logs matching the supplied filters."""
    return get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        has_error=has_error,
        evaluated_after=evaluated_after,
        evaluated_before=evaluated_before,
        created_after=created_after,
        created_before=created_before,
        search=search,
    ).count()


def get_payment_provider_routing_log_ids(
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    decision=None,
    selection_status=None,
    order_by=None,
    limit=None,
):
    """Return UUIDs for routing logs matching the supplied filters."""
    queryset = get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list("id", flat=True)


def get_payment_provider_routing_log_values(
    fields,
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    decision=None,
    selection_status=None,
    order_by=None,
    limit=None,
):
    """Return dictionary values for selected routing-log fields."""
    if isinstance(fields, str):
        fields = [fields]

    if not isinstance(fields, (list, tuple)) or not fields:
        return PaymentProviderRoutingLog.objects.none().values()

    queryset = get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values(*fields)


def get_payment_provider_routing_log_values_list(
    field,
    *,
    transaction_id=None,
    provider_id=None,
    routing_configuration_id=None,
    routing_rule_id=None,
    environment=None,
    decision=None,
    selection_status=None,
    flat=True,
    order_by=None,
    limit=None,
):
    """Return a values list for one routing-log field."""
    if not isinstance(field, str) or not field.strip():
        return PaymentProviderRoutingLog.objects.none().values_list(
            "id",
            flat=True,
        )

    queryset = get_payment_provider_routing_log_queryset(
        transaction_id=transaction_id,
        provider_id=provider_id,
        routing_configuration_id=routing_configuration_id,
        routing_rule_id=routing_rule_id,
        environment=environment,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
        limit=limit,
    )

    return queryset.values_list(field, flat=flat)