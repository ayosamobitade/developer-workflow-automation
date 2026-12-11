from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)


def payment_provider_currency_queryset():
    """
    Return the optimized base queryset for provider currency configurations.

    The provider and provider type relationships are loaded eagerly to avoid
    additional queries when selectors consume provider information.
    """
    return PaymentProviderCurrency.objects.select_related(
        "provider",
        "provider__provider_type",
    )


def get_payment_provider_currency_by_id(currency_id):
    """
    Retrieve a provider currency configuration by its primary key.

    Returns None when no matching record exists.
    """
    if currency_id is None:
        return None

    return payment_provider_currency_queryset().filter(
        pk=currency_id,
    ).first()


def get_payment_provider_currency_by_provider_and_code(
    provider_id,
    currency_code,
):
    """
    Retrieve a provider's currency configuration by its currency code.

    Currency codes are normalized before filtering.
    """
    if not currency_code or not currency_code.strip():
        return None

    return payment_provider_currency_queryset().filter(
        provider_id=provider_id,
        currency_code=currency_code.strip().upper(),
    ).first()


def get_payment_provider_currency_by_code(currency_code):
    """
    Retrieve the first provider currency configuration matching a code.

    Multiple providers may support the same currency code, so callers
    requiring a particular provider should use the provider-and-code selector.
    """
    if not currency_code or not currency_code.strip():
        return None

    return payment_provider_currency_queryset().filter(
        currency_code=currency_code.strip().upper(),
    ).order_by(
        "provider__name",
        "display_order",
        "currency_name",
    ).first()


def get_payment_provider_currencies():
    """Return all provider currency configurations."""
    return payment_provider_currency_queryset()


def get_payment_provider_currencies_by_provider(provider_id):
    """Return all currency configurations belonging to a provider."""
    return payment_provider_currency_queryset().filter(
        provider_id=provider_id,
    )


def get_active_payment_provider_currencies():
    """Return currency configurations marked active with ACTIVE status."""
    return payment_provider_currency_queryset().filter(
        is_active=True,
        status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
    )


def get_available_payment_provider_currencies(
    provider_id=None,
    currency_code=None,
    operation=None,
    is_default=None,
):
    """
    Return provider currency configurations currently available for use.

    Availability requires an active record, ACTIVE status, an effective
    period containing the current time, and an active, enabled provider.

    Supported operation filters are collections, payouts, refunds, and
    cross_border.
    """
    now = timezone.now()

    queryset = get_active_payment_provider_currencies().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
        provider__is_active=True,
        provider__is_enabled=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if currency_code:
        queryset = queryset.filter(
            currency_code=currency_code.strip().upper(),
        )

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
    }

    if operation is not None:
        operation_field = operation_fields.get(operation)

        if operation_field is None:
            return queryset.none()

        queryset = queryset.filter(**{operation_field: True})

    return queryset


def get_payment_provider_currencies_by_status(status):
    """Return provider currency configurations matching a status."""
    return payment_provider_currency_queryset().filter(
        status=status,
    )


def get_payment_provider_currencies_by_code(currency_code):
    """Return provider currency configurations matching a normalized code."""
    if not currency_code or not currency_code.strip():
        return payment_provider_currency_queryset().none()

    return payment_provider_currency_queryset().filter(
        currency_code=currency_code.strip().upper(),
    )


def get_payment_provider_currencies_by_name(currency_name):
    """Return provider currency configurations matching a currency name."""
    if not currency_name or not currency_name.strip():
        return payment_provider_currency_queryset().none()

    return payment_provider_currency_queryset().filter(
        currency_name__icontains=currency_name.strip(),
    )


def get_default_payment_provider_currencies(provider_id=None):
    """Return currency configurations designated as provider defaults."""
    queryset = payment_provider_currency_queryset().filter(
        is_default=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_effective_payment_provider_currencies(provider_id=None):
    """
    Return currency configurations whose effective period includes now.

    This selector does not require records to be active; it evaluates only
    their configured effective period.
    """
    now = timezone.now()

    queryset = payment_provider_currency_queryset().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_currencies(provider_id=None):
    """Return currency configurations whose effective expiration has passed."""
    queryset = payment_provider_currency_queryset().filter(
        effective_until__lte=timezone.now(),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_future_payment_provider_currencies(provider_id=None):
    """Return currency configurations whose effective start is in the future."""
    queryset = payment_provider_currency_queryset().filter(
        effective_from__gt=timezone.now(),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_supporting_collections(provider_id=None):
    """Return currency configurations supporting payment collections."""
    queryset = payment_provider_currency_queryset().filter(
        supports_collections=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_supporting_payouts(provider_id=None):
    """Return currency configurations supporting payouts."""
    queryset = payment_provider_currency_queryset().filter(
        supports_payouts=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_supporting_refunds(provider_id=None):
    """Return currency configurations supporting refunds."""
    queryset = payment_provider_currency_queryset().filter(
        supports_refunds=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_supporting_cross_border(
    provider_id=None,
):
    """Return currency configurations supporting cross-border payments."""
    queryset = payment_provider_currency_queryset().filter(
        supports_cross_border=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_for_operation(
    operation,
    *,
    provider_id=None,
    available_only=False,
):
    """
    Return currency configurations supporting a specified payment operation.

    Supported operations are collections, payouts, refunds, and cross_border.
    Unsupported operations return an empty queryset.
    """
    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
    }

    operation_field = operation_fields.get(operation)

    if operation_field is None:
        return payment_provider_currency_queryset().none()

    if available_only:
        return get_available_payment_provider_currencies(
            provider_id=provider_id,
            operation=operation,
        )

    queryset = payment_provider_currency_queryset().filter(
        **{operation_field: True},
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def search_payment_provider_currencies(search_term):
    """
    Search currency configurations by code, name, symbol, status,
    or provider name and code.
    """
    queryset = payment_provider_currency_queryset()

    if not search_term or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    return queryset.filter(
        Q(currency_code__icontains=search_term)
        | Q(currency_name__icontains=search_term)
        | Q(currency_symbol__icontains=search_term)
        | Q(status__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(provider__code__icontains=search_term)
    )


def filter_payment_provider_currencies(
    queryset=None,
    *,
    provider_id=None,
    currency_code=None,
    currency_name=None,
    currency_symbol=None,
    status=None,
    is_active=None,
    is_default=None,
    decimal_places=None,
    supports_collections=None,
    supports_payouts=None,
    supports_refunds=None,
    supports_cross_border=None,
    effective_only=False,
    available_only=False,
    operation=None,
):
    """
    Apply optional filters to a provider currency queryset.

    When no queryset is supplied, the optimized base queryset is used.
    """
    if queryset is None:
        queryset = payment_provider_currency_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if currency_code:
        queryset = queryset.filter(
            currency_code=currency_code.strip().upper(),
        )

    if currency_name:
        queryset = queryset.filter(
            currency_name__icontains=currency_name.strip(),
        )

    if currency_symbol:
        queryset = queryset.filter(
            currency_symbol__icontains=currency_symbol.strip(),
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if decimal_places is not None:
        queryset = queryset.filter(decimal_places=decimal_places)

    if supports_collections is not None:
        queryset = queryset.filter(
            supports_collections=supports_collections,
        )

    if supports_payouts is not None:
        queryset = queryset.filter(
            supports_payouts=supports_payouts,
        )

    if supports_refunds is not None:
        queryset = queryset.filter(
            supports_refunds=supports_refunds,
        )

    if supports_cross_border is not None:
        queryset = queryset.filter(
            supports_cross_border=supports_cross_border,
        )

    if effective_only:
        now = timezone.now()
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=now),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=now),
        )

    if available_only:
        now = timezone.now()
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            provider__is_active=True,
            provider__is_enabled=True,
        ).filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=now),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=now),
        )

    if operation is not None:
        operation_fields = {
            "collections": "supports_collections",
            "payouts": "supports_payouts",
            "refunds": "supports_refunds",
            "cross_border": "supports_cross_border",
        }
        operation_field = operation_fields.get(operation)

        if operation_field is None:
            return queryset.none()

        queryset = queryset.filter(**{operation_field: True})

    return queryset


def get_payment_provider_currency_count(provider_id=None):
    """Return the total number of provider currency configurations."""
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_currency_count_by_status(provider_id=None):
    """
    Return provider currency counts grouped by status.

    The result maps status values to their respective record counts.
    """
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("id"),
        )
    }


def get_payment_provider_currency_count_by_code(provider_id=None):
    """Return provider currency counts grouped by currency code."""
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["currency_code"]: item["count"]
        for item in queryset.values("currency_code").annotate(
            count=Count("id"),
        ).order_by(
            "currency_code",
        )
    }


def get_payment_provider_currency_count_by_provider():
    """Return provider currency counts grouped by provider."""
    return PaymentProviderCurrency.objects.values(
        "provider_id",
        "provider__name",
    ).annotate(
        count=Count("id"),
    ).order_by(
        "provider__name",
    )


def get_payment_provider_currency_status_counts(provider_id=None):
    """
    Return counts for every supported status, including statuses with
    no matching records.
    """
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    grouped_counts = {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("id"),
        )
    }

    return {
        status: grouped_counts.get(status, 0)
        for status, _ in PaymentProviderCurrency.CurrencyStatus.choices
    }


def get_payment_provider_currency_operation_counts(provider_id=None):
    """Return counts of currency configurations supporting each operation."""
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.aggregate(
        collections=Count(
            "id",
            filter=Q(supports_collections=True),
        ),
        payouts=Count(
            "id",
            filter=Q(supports_payouts=True),
        ),
        refunds=Count(
            "id",
            filter=Q(supports_refunds=True),
        ),
        cross_border=Count(
            "id",
            filter=Q(supports_cross_border=True),
        ),
    )


def get_payment_provider_currency_default_count(provider_id=None):
    """Return the number of currency configurations marked as default."""
    queryset = PaymentProviderCurrency.objects.filter(
        is_default=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_currency_decimal_place_counts(provider_id=None):
    """Return currency configuration counts grouped by decimal places."""
    queryset = PaymentProviderCurrency.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["decimal_places"]: item["count"]
        for item in queryset.values("decimal_places").annotate(
            count=Count("id"),
        ).order_by(
            "decimal_places",
        )
    }


def payment_provider_currency_exists(provider_id, currency_code):
    """Check whether a provider already has a currency code configured."""
    if not currency_code or not currency_code.strip():
        return False

    return PaymentProviderCurrency.objects.filter(
        provider_id=provider_id,
        currency_code=currency_code.strip().upper(),
    ).exists()


def payment_provider_currency_is_available(
    provider_id,
    currency_code,
    operation=None,
):
    """
    Check whether a provider's currency configuration is currently available.

    When operation is omitted, general currency availability is checked.
    """
    if not currency_code or not currency_code.strip():
        return False

    queryset = get_available_payment_provider_currencies(
        provider_id=provider_id,
    ).filter(
        currency_code=currency_code.strip().upper(),
    )

    if operation is not None:
        operation_fields = {
            "collections": "supports_collections",
            "payouts": "supports_payouts",
            "refunds": "supports_refunds",
            "cross_border": "supports_cross_border",
        }
        operation_field = operation_fields.get(operation)

        if operation_field is None:
            return False

        queryset = queryset.filter(**{operation_field: True})

    return queryset.exists()


def get_payment_provider_currency_display_list(
    provider_id=None,
    *,
    active_only=False,
    available_only=False,
):
    """
    Return currency configurations ordered for display.

    The provider relation is selected to avoid per-record provider queries.
    """
    queryset = payment_provider_currency_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if active_only:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

    if available_only:
        now = timezone.now()
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            provider__is_active=True,
            provider__is_enabled=True,
        ).filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=now),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=now),
        )

    return queryset.order_by(
        "provider__name",
        "display_order",
        "currency_name",
    )


def get_payment_provider_currencies_with_transaction_limits(provider_id=None):
    """
    Return currency configurations with at least one configured transaction
    limit.
    """
    queryset = payment_provider_currency_queryset().filter(
        Q(minimum_transaction_amount__isnull=False)
        | Q(maximum_transaction_amount__isnull=False),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_with_complete_transaction_limits(
    provider_id=None,
):
    """Return currency configurations with both transaction limits set."""
    queryset = payment_provider_currency_queryset().filter(
        minimum_transaction_amount__isnull=False,
        maximum_transaction_amount__isnull=False,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_by_transaction_amount(
    amount,
    provider_id=None,
):
    """
    Return currency configurations whose configured limits include an amount.

    A missing minimum or maximum limit is treated as unbounded on that side.
    """
    if amount is None:
        return payment_provider_currency_queryset().none()

    queryset = payment_provider_currency_queryset().filter(
        Q(minimum_transaction_amount__isnull=True)
        | Q(minimum_transaction_amount__lte=amount),
        Q(maximum_transaction_amount__isnull=True)
        | Q(maximum_transaction_amount__gte=amount),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currencies_by_decimal_places(
    decimal_places,
    provider_id=None,
):
    """Return currency configurations matching a decimal-place count."""
    queryset = payment_provider_currency_queryset().filter(
        decimal_places=decimal_places,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_currency_display_order(provider_id):
    """
    Return a provider's currency configurations in configured display order.
    """
    return payment_provider_currency_queryset().filter(
        provider_id=provider_id,
    ).order_by(
        "display_order",
        "currency_name",
    )