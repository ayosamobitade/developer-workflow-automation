from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_payment_method import (
    PaymentProviderPaymentMethod,
)


def get_payment_provider_payment_method_queryset(
    *,
    include_inactive: bool = False,
) -> QuerySet:
    """
    Return the optimized base queryset for provider payment methods.

    Related provider data is loaded with select_related to avoid additional
    queries when accessing provider attributes.
    """
    queryset = PaymentProviderPaymentMethod.objects.select_related("provider")

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset


def get_payment_provider_payment_method_by_id(
    payment_method_id,
    *,
    include_inactive: bool = True,
):
    """Retrieve a provider payment method by its primary key."""
    if not payment_method_id:
        return None

    return get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(pk=payment_method_id).first()


def get_payment_provider_payment_method_by_provider_and_code(
    provider_id,
    method_code: str,
    *,
    include_inactive: bool = True,
):
    """Retrieve a provider payment method using its provider and method code."""
    if not provider_id or not method_code:
        return None

    return get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        provider_id=provider_id,
        method_code=method_code.strip().upper(),
    ).first()


def get_payment_provider_payment_methods(
    *,
    provider_id=None,
    include_inactive: bool = False,
    status=None,
    method_type=None,
    supports_collections=None,
    supports_payouts=None,
    supports_refunds=None,
    supports_cross_border=None,
    supports_recurring=None,
    requires_customer_action=None,
    requires_redirect=None,
    requires_authorization=None,
    search=None,
):
    """Return provider payment methods matching the supplied filters."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    if method_type is not None:
        queryset = queryset.filter(method_type=method_type)

    boolean_filters = {
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
        "supports_recurring": supports_recurring,
        "requires_customer_action": requires_customer_action,
        "requires_redirect": requires_redirect,
        "requires_authorization": requires_authorization,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    if search is not None:
        search = search.strip()
        if not search:
            return queryset.none()

        queryset = queryset.filter(
            Q(method_code__icontains=search)
            | Q(method_name__icontains=search)
            | Q(description__icontains=search)
            | Q(provider__name__icontains=search)
        ).distinct()

    return queryset


def get_payment_provider_payment_methods_by_provider(
    provider_id,
    *,
    include_inactive: bool = False,
):
    """Return payment methods configured for a specific provider."""
    if not provider_id:
        return get_payment_provider_payment_method_queryset(
            include_inactive=include_inactive,
        ).none()

    return get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(provider_id=provider_id)


def get_active_payment_provider_payment_methods(
    *,
    provider_id=None,
    method_type=None,
):
    """Return active payment methods, optionally scoped to a provider or type."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=False,
    ).filter(
        status=PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if method_type is not None:
        queryset = queryset.filter(method_type=method_type)

    return queryset


def get_payment_provider_payment_methods_by_status(
    status,
    *,
    provider_id=None,
):
    """Return payment methods having the specified status."""
    if status is None:
        return get_payment_provider_payment_method_queryset(
            include_inactive=True,
        ).none()

    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    ).filter(status=status)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_payment_methods_by_type(
    method_type,
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return payment methods belonging to a payment method type."""
    if not method_type:
        return get_payment_provider_payment_method_queryset(
            include_inactive=include_inactive,
        ).none()

    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(method_type=method_type)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_available_payment_provider_payment_methods(
    *,
    provider_id=None,
    method_type=None,
    operation=None,
):
    """
    Return payment methods currently available for processing.

    Availability requires an active method, ACTIVE status, an effective
    configuration period, and an active, enabled provider.
    """
    now = timezone.now()

    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=False,
    ).filter(
        status=PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE,
        provider__is_active=True,
        provider__is_enabled=True,
    ).filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if method_type is not None:
        queryset = queryset.filter(method_type=method_type)

    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
        "recurring": "supports_recurring",
    }

    if operation is not None:
        operation_field = operation_fields.get(operation)
        if operation_field is None:
            return queryset.none()

        queryset = queryset.filter(**{operation_field: True})

    return queryset


def get_payment_provider_payment_methods_supporting_operation(
    operation: str,
    *,
    provider_id=None,
    available_only: bool = False,
):
    """Return payment methods supporting a particular transaction operation."""
    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
        "recurring": "supports_recurring",
    }

    operation_field = operation_fields.get(operation)
    if operation_field is None:
        return get_payment_provider_payment_method_queryset(
            include_inactive=True,
        ).none()

    if available_only:
        queryset = get_available_payment_provider_payment_methods(
            provider_id=provider_id,
        )
    else:
        queryset = get_payment_provider_payment_method_queryset(
            include_inactive=True,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

    return queryset.filter(**{operation_field: True})


def get_payment_provider_payment_methods_requiring_customer_action(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return methods requiring an additional customer action."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(requires_customer_action=True)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_payment_methods_requiring_redirect(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return methods requiring a customer redirect."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(requires_redirect=True)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_payment_methods_requiring_authorization(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return methods requiring a separate authorization step."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(requires_authorization=True)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_effective_payment_provider_payment_methods(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return payment methods whose configured effective period includes now."""
    now = timezone.now()

    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_payment_methods(
    *,
    provider_id=None,
):
    """Return payment methods whose effective period has expired."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    ).filter(effective_until__lte=timezone.now())

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_future_payment_provider_payment_methods(
    *,
    provider_id=None,
):
    """Return payment methods whose effective period has not started."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    ).filter(effective_from__gt=timezone.now())

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def search_payment_provider_payment_methods(
    search_term: str,
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Search payment method codes, names, descriptions, and provider names."""
    if not search_term or not search_term.strip():
        return get_payment_provider_payment_method_queryset(
            include_inactive=include_inactive,
        ).none()

    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        Q(method_code__icontains=search_term.strip())
        | Q(method_name__icontains=search_term.strip())
        | Q(description__icontains=search_term.strip())
        | Q(provider__name__icontains=search_term.strip())
    ).distinct()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def filter_payment_provider_payment_methods(
    queryset=None,
    *,
    provider_id=None,
    method_code=None,
    method_name=None,
    method_type=None,
    status=None,
    is_active=None,
    supports_collections=None,
    supports_payouts=None,
    supports_refunds=None,
    supports_cross_border=None,
    supports_recurring=None,
    requires_customer_action=None,
    requires_redirect=None,
    requires_authorization=None,
    effective_at=None,
    minimum_settlement_delay=None,
    maximum_settlement_delay=None,
):
    """Apply composable filters to a provider payment method queryset."""
    if queryset is None:
        queryset = get_payment_provider_payment_method_queryset(
            include_inactive=True,
        )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if method_code is not None:
        queryset = queryset.filter(method_code=method_code.strip().upper())

    if method_name is not None:
        queryset = queryset.filter(method_name__icontains=method_name.strip())

    if method_type is not None:
        queryset = queryset.filter(method_type=method_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    boolean_filters = {
        "is_active": is_active,
        "supports_collections": supports_collections,
        "supports_payouts": supports_payouts,
        "supports_refunds": supports_refunds,
        "supports_cross_border": supports_cross_border,
        "supports_recurring": supports_recurring,
        "requires_customer_action": requires_customer_action,
        "requires_redirect": requires_redirect,
        "requires_authorization": requires_authorization,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True) | Q(effective_from__lte=effective_at),
            Q(effective_until__isnull=True) | Q(effective_until__gt=effective_at),
        )

    if minimum_settlement_delay is not None:
        queryset = queryset.filter(
            settlement_delay_days__gte=minimum_settlement_delay,
        )

    if maximum_settlement_delay is not None:
        queryset = queryset.filter(
            settlement_delay_days__lte=maximum_settlement_delay,
        )

    return queryset


def get_payment_provider_payment_method_codes(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return distinct payment method codes."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("method_code").values_list(
        "method_code",
        flat=True,
    ).distinct()


def get_payment_provider_payment_method_types(
    *,
    provider_id=None,
    include_inactive: bool = False,
):
    """Return distinct configured payment method types."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by("method_type").values_list(
        "method_type",
        flat=True,
    ).distinct()


def get_payment_provider_payment_method_count(
    *,
    provider_id=None,
    include_inactive: bool = True,
):
    """Return the number of matching provider payment methods."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_payment_method_count_by_status(
    *,
    provider_id=None,
):
    """Return payment method counts grouped by status."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.values("status").annotate(
        count=Count("id"),
    ).order_by("status")


def get_payment_provider_payment_method_count_by_type(
    *,
    provider_id=None,
):
    """Return payment method counts grouped by method type."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.values("method_type").annotate(
        count=Count("id"),
    ).order_by("method_type")


def get_payment_provider_payment_method_count_by_provider():
    """Return payment method counts grouped by provider."""
    return (
        get_payment_provider_payment_method_queryset(
            include_inactive=True,
        )
        .values("provider_id", "provider__name")
        .annotate(count=Count("id"))
        .order_by("provider__name")
    )


def get_payment_provider_payment_method_operation_counts(
    *,
    provider_id=None,
):
    """Return aggregate counts for each supported transaction operation."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        "collections": queryset.filter(supports_collections=True).count(),
        "payouts": queryset.filter(supports_payouts=True).count(),
        "refunds": queryset.filter(supports_refunds=True).count(),
        "cross_border": queryset.filter(supports_cross_border=True).count(),
        "recurring": queryset.filter(supports_recurring=True).count(),
    }


def get_payment_provider_payment_method_requirement_counts(
    *,
    provider_id=None,
):
    """Return aggregate counts for payment processing requirements."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        "customer_action": queryset.filter(
            requires_customer_action=True,
        ).count(),
        "redirect": queryset.filter(requires_redirect=True).count(),
        "authorization": queryset.filter(
            requires_authorization=True,
        ).count(),
    }


def payment_provider_payment_method_exists(
    *,
    provider_id,
    method_code: str,
    include_inactive: bool = True,
) -> bool:
    """Check whether a provider has a payment method with the given code."""
    if not provider_id or not method_code:
        return False

    return get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        provider_id=provider_id,
        method_code=method_code.strip().upper(),
    ).exists()


def is_payment_provider_payment_method_available(
    *,
    provider_id,
    method_code: str,
    operation=None,
) -> bool:
    """Check whether a provider payment method is currently available."""
    if not provider_id or not method_code:
        return False

    queryset = get_available_payment_provider_payment_methods(
        provider_id=provider_id,
        operation=operation,
    )

    return queryset.filter(
        method_code=method_code.strip().upper(),
    ).exists()


def get_payment_provider_payment_methods_with_transaction_limits(
    *,
    provider_id=None,
    include_inactive: bool = True,
):
    """Return payment methods having at least one configured transaction limit."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        Q(minimum_transaction_amount__isnull=False)
        | Q(maximum_transaction_amount__isnull=False)
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_payment_methods_with_complete_transaction_limits(
    *,
    provider_id=None,
    include_inactive: bool = True,
):
    """Return payment methods having both minimum and maximum limits configured."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    ).filter(
        minimum_transaction_amount__isnull=False,
        maximum_transaction_amount__isnull=False,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_payment_methods_by_settlement_delay(
    *,
    minimum_days=None,
    maximum_days=None,
    provider_id=None,
    include_inactive: bool = True,
):
    """Return payment methods filtered by their expected settlement delay."""
    queryset = get_payment_provider_payment_method_queryset(
        include_inactive=include_inactive,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if minimum_days is not None:
        queryset = queryset.filter(settlement_delay_days__gte=minimum_days)

    if maximum_days is not None:
        queryset = queryset.filter(settlement_delay_days__lte=maximum_days)

    return queryset


def get_payment_provider_payment_method_display_list(
    *,
    provider_id=None,
    active_only: bool = True,
    available_only: bool = False,
):
    """Return payment methods ordered for presentation."""
    if available_only:
        queryset = get_available_payment_provider_payment_methods(
            provider_id=provider_id,
        )
    else:
        queryset = get_payment_provider_payment_method_queryset(
            include_inactive=not active_only,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by(
        "display_order",
        "method_name",
    )


def get_payment_provider_payment_method_display_order(provider_id):
    """Return payment methods for a provider in configured display order."""
    if not provider_id:
        return get_payment_provider_payment_method_queryset(
            include_inactive=True,
        ).none()

    return get_payment_provider_payment_method_queryset(
        include_inactive=True,
    ).filter(
        provider_id=provider_id,
    ).order_by(
        "display_order",
        "method_name",
    )


def get_payment_provider_payment_method_metadata(
    payment_method_id,
):
    """Return metadata for a payment method without loading the full model."""
    if not payment_method_id:
        return None

    return (
        PaymentProviderPaymentMethod.objects.filter(pk=payment_method_id)
        .values("id", "provider_id", "method_code", "metadata")
        .first()
    )