from uuid import UUID

from django.db.models import Count, Q, QuerySet

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)


def get_payment_provider_audit_log_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider audit logs.

    Related provider and actor records are loaded with select_related to
    prevent additional database queries when audit records are serialized
    or inspected.
    """
    return (
        PaymentProviderAuditLog.objects.select_related(
            "payment_provider",
            "actor",
        )
        .all()
        .order_by("-occurred_at", "-created_at")
    )


def filter_payment_provider_audit_logs(
    queryset: QuerySet | None = None,
    *,
    payment_provider=None,
    payment_provider_id=None,
    actor=None,
    actor_id=None,
    actor_identifier: str | None = None,
    action: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    outcome: str | None = None,
    source: str | None = None,
    event_type: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    occurred_after=None,
    occurred_before=None,
    created_after=None,
    created_before=None,
    has_actor: bool | None = None,
    has_target: bool | None = None,
    search: str | None = None,
) -> QuerySet:
    """
    Apply reusable filters to a payment provider audit log queryset.

    All filters are optional. The supplied queryset is preserved so callers
    can compose this selector with additional queryset restrictions.
    """
    queryset = (
        queryset
        if queryset is not None
        else get_payment_provider_audit_log_queryset()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if actor is not None:
        queryset = queryset.filter(actor=actor)

    if actor_id is not None:
        queryset = queryset.filter(actor_id=actor_id)

    if actor_identifier:
        queryset = queryset.filter(
            actor_identifier__iexact=actor_identifier.strip()
        )

    if action:
        queryset = queryset.filter(action=action.strip().upper())

    if category:
        queryset = queryset.filter(category=category.strip().upper())

    if severity:
        queryset = queryset.filter(severity=severity.strip().upper())

    if outcome:
        queryset = queryset.filter(outcome=outcome.strip().upper())

    if source:
        queryset = queryset.filter(source=source.strip().upper())

    if event_type:
        queryset = queryset.filter(
            event_type__iexact=event_type.strip()
        )

    if target_type:
        queryset = queryset.filter(
            target_type__iexact=target_type.strip()
        )

    if target_id:
        queryset = queryset.filter(target_id=target_id.strip())

    if correlation_id:
        queryset = queryset.filter(
            correlation_id=correlation_id.strip()
        )

    if request_id:
        queryset = queryset.filter(request_id=request_id.strip())

    if ip_address:
        queryset = queryset.filter(ip_address=ip_address.strip())

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if has_actor is True:
        queryset = queryset.filter(actor__isnull=False)
    elif has_actor is False:
        queryset = queryset.filter(actor__isnull=True)

    if has_target is True:
        queryset = queryset.exclude(
            target_type="",
            target_id="",
        )
    elif has_target is False:
        queryset = queryset.filter(
            target_type="",
            target_id="",
        )

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(event_type__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(actor_identifier__icontains=search_term)
                | Q(target_type__icontains=search_term)
                | Q(target_id__icontains=search_term)
                | Q(target_label__icontains=search_term)
                | Q(correlation_id__icontains=search_term)
                | Q(request_id__icontains=search_term)
                | Q(payment_provider__name__icontains=search_term)
                | Q(payment_provider__code__icontains=search_term)
            )

    return queryset.distinct()


def get_payment_provider_audit_logs(
    *,
    payment_provider=None,
    payment_provider_id=None,
    actor=None,
    actor_id=None,
    actor_identifier: str | None = None,
    action: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    outcome: str | None = None,
    source: str | None = None,
    event_type: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    correlation_id: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    occurred_after=None,
    occurred_before=None,
    created_after=None,
    created_before=None,
    has_actor: bool | None = None,
    has_target: bool | None = None,
    search: str | None = None,
    ordering: str | None = None,
) -> QuerySet:
    """
    Retrieve payment provider audit logs using optional filters.

    Ordering is restricted to supported model fields to prevent arbitrary
    ordering expressions from being applied by callers.
    """
    queryset = filter_payment_provider_audit_logs(
        payment_provider=payment_provider,
        payment_provider_id=payment_provider_id,
        actor=actor,
        actor_id=actor_id,
        actor_identifier=actor_identifier,
        action=action,
        category=category,
        severity=severity,
        outcome=outcome,
        source=source,
        event_type=event_type,
        target_type=target_type,
        target_id=target_id,
        correlation_id=correlation_id,
        request_id=request_id,
        ip_address=ip_address,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        created_after=created_after,
        created_before=created_before,
        has_actor=has_actor,
        has_target=has_target,
        search=search,
    )

    allowed_ordering = {
        "occurred_at",
        "-occurred_at",
        "created_at",
        "-created_at",
        "action",
        "-action",
        "category",
        "-category",
        "severity",
        "-severity",
        "outcome",
        "-outcome",
        "source",
        "-source",
        "event_type",
        "-event_type",
    }

    if ordering in allowed_ordering:
        return queryset.order_by(ordering, "-created_at")

    return queryset.order_by("-occurred_at", "-created_at")


def get_payment_provider_audit_log_by_id(
    audit_log_id: UUID | str,
) -> PaymentProviderAuditLog | None:
    """Retrieve a single audit log by its primary key."""
    return get_payment_provider_audit_log_queryset().filter(
        pk=audit_log_id
    ).first()


def get_payment_provider_audit_logs_by_provider(
    payment_provider,
) -> QuerySet:
    """Retrieve audit logs belonging to a specific payment provider."""
    return get_payment_provider_audit_log_queryset().filter(
        payment_provider=payment_provider
    )


def get_payment_provider_audit_logs_by_provider_id(
    payment_provider_id,
) -> QuerySet:
    """Retrieve audit logs belonging to a provider using its primary key."""
    return get_payment_provider_audit_log_queryset().filter(
        payment_provider_id=payment_provider_id
    )


def get_payment_provider_audit_logs_by_actor(actor) -> QuerySet:
    """Retrieve audit logs attributed to a specific user."""
    return get_payment_provider_audit_log_queryset().filter(
        actor=actor
    )


def get_payment_provider_audit_logs_by_actor_id(actor_id) -> QuerySet:
    """Retrieve audit logs attributed to a user using its primary key."""
    return get_payment_provider_audit_log_queryset().filter(
        actor_id=actor_id
    )


def get_payment_provider_audit_logs_by_action(
    action: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching an action."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        action=action.strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_category(
    category: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching a functional category."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        category=category.strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_severity(
    severity: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching a severity level."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        severity=severity.strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_outcome(
    outcome: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching an outcome."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        outcome=outcome.strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_source(
    source: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching an event source."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        source=source.strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_event_type(
    event_type: str,
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit logs matching an exact event type."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        event_type__iexact=event_type.strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_audit_logs_by_target(
    target_type: str,
    target_id: str,
) -> QuerySet:
    """Retrieve audit logs associated with an application-level target."""
    return get_payment_provider_audit_log_queryset().filter(
        target_type__iexact=target_type.strip(),
        target_id=target_id.strip(),
    )


def get_payment_provider_audit_logs_by_correlation_id(
    correlation_id: str,
) -> QuerySet:
    """Retrieve audit logs associated with an operation correlation ID."""
    return get_payment_provider_audit_log_queryset().filter(
        correlation_id=correlation_id.strip()
    )


def get_payment_provider_audit_logs_by_request_id(
    request_id: str,
) -> QuerySet:
    """Retrieve audit logs associated with an application request ID."""
    return get_payment_provider_audit_log_queryset().filter(
        request_id=request_id.strip()
    )


def get_payment_provider_security_audit_logs(
    *,
    payment_provider=None,
) -> QuerySet:
    """
    Retrieve security-focused audit events.

    Includes credential, compliance, verification, and security categories,
    as well as high-severity and critical events.
    """
    queryset = get_payment_provider_audit_log_queryset().filter(
        Q(
            category__in=[
                PaymentProviderAuditLog.Category.CREDENTIAL,
                PaymentProviderAuditLog.Category.COMPLIANCE,
                PaymentProviderAuditLog.Category.VERIFICATION,
                PaymentProviderAuditLog.Category.SECURITY,
            ]
        )
        | Q(
            severity__in=[
                PaymentProviderAuditLog.Severity.HIGH,
                PaymentProviderAuditLog.Severity.CRITICAL,
            ]
        )
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset.distinct()


def get_payment_provider_failed_audit_logs(
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve audit events that did not complete successfully."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        outcome__in=[
            PaymentProviderAuditLog.Outcome.FAILURE,
            PaymentProviderAuditLog.Outcome.PARTIAL,
            PaymentProviderAuditLog.Outcome.DENIED,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_critical_audit_logs(
    *,
    payment_provider=None,
) -> QuerySet:
    """Retrieve critical-severity audit events."""
    queryset = get_payment_provider_audit_log_queryset().filter(
        severity=PaymentProviderAuditLog.Severity.CRITICAL
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_recent_audit_logs(
    *,
    payment_provider=None,
    limit: int = 100,
) -> QuerySet:
    """
    Retrieve the most recent audit events.

    The limit is clamped to a positive value. A value of zero or less returns
    an empty queryset.
    """
    queryset = get_payment_provider_audit_log_queryset()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def get_payment_provider_audit_log_counts(
    *,
    payment_provider=None,
) -> dict:
    """
    Return aggregate audit log counts grouped by action, category, severity,
    outcome, and source.
    """
    queryset = PaymentProviderAuditLog.objects.all()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return {
        "total": queryset.count(),
        "by_action": list(
            queryset.values("action").annotate(
                count=Count("id")
            ).order_by("action")
        ),
        "by_category": list(
            queryset.values("category").annotate(
                count=Count("id")
            ).order_by("category")
        ),
        "by_severity": list(
            queryset.values("severity").annotate(
                count=Count("id")
            ).order_by("severity")
        ),
        "by_outcome": list(
            queryset.values("outcome").annotate(
                count=Count("id")
            ).order_by("outcome")
        ),
        "by_source": list(
            queryset.values("source").annotate(
                count=Count("id")
            ).order_by("source")
        ),
    }


def get_payment_provider_audit_log_count(
    *,
    payment_provider=None,
    **filters,
) -> int:
    """Return the number of audit logs matching the supplied filters."""
    queryset = filter_payment_provider_audit_logs(
        payment_provider=payment_provider,
        **filters,
    )
    return queryset.count()


def get_payment_provider_audit_logs_for_export(
    *,
    payment_provider=None,
    occurred_after=None,
    occurred_before=None,
    category: str | None = None,
    severity: str | None = None,
    outcome: str | None = None,
) -> QuerySet:
    """
    Return an optimized, deterministically ordered queryset for audit exports.

    The queryset remains lazy so callers can stream or paginate large exports.
    """
    queryset = get_payment_provider_audit_log_queryset()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    if occurred_after is not None:
        queryset = queryset.filter(occurred_at__gte=occurred_after)

    if occurred_before is not None:
        queryset = queryset.filter(occurred_at__lte=occurred_before)

    if category:
        queryset = queryset.filter(category=category.strip().upper())

    if severity:
        queryset = queryset.filter(severity=severity.strip().upper())

    if outcome:
        queryset = queryset.filter(outcome=outcome.strip().upper())

    return queryset.order_by("-occurred_at", "-created_at")