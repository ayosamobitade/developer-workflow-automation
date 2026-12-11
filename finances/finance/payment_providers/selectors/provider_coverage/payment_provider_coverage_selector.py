from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_coverage import (
    PaymentProviderCoverage,
)


def payment_provider_coverage_queryset():
    """
    Return the optimized base queryset for provider coverage configurations.

    Provider and provider type relationships are loaded eagerly to avoid
    additional queries when selectors consume provider information.
    """
    return PaymentProviderCoverage.objects.select_related(
        "provider",
        "provider__provider_type",
    )


def get_payment_provider_coverage_by_id(coverage_id):
    """
    Retrieve a provider coverage configuration by its primary key.

    Returns None when no matching record exists.
    """
    if coverage_id is None:
        return None

    return payment_provider_coverage_queryset().filter(
        pk=coverage_id,
    ).first()


def get_payment_provider_coverage_by_provider_and_code(
    provider_id,
    coverage_code,
):
    """
    Retrieve a provider's coverage configuration by its code.

    Coverage codes are normalized before filtering.
    """
    if not coverage_code or not coverage_code.strip():
        return None

    return payment_provider_coverage_queryset().filter(
        provider_id=provider_id,
        code=coverage_code.strip().upper(),
    ).first()


def get_payment_provider_coverage_by_code(coverage_code):
    """
    Retrieve the first coverage configuration matching a code.

    Multiple providers may use the same coverage code, so callers requiring
    a particular provider should use the provider-and-code selector.
    """
    if not coverage_code or not coverage_code.strip():
        return None

    return payment_provider_coverage_queryset().filter(
        code=coverage_code.strip().upper(),
    ).order_by(
        "provider__name",
        "display_order",
        "name",
    ).first()


def get_payment_provider_coverages():
    """Return all provider coverage configurations."""
    return payment_provider_coverage_queryset()


def get_payment_provider_coverages_by_provider(provider_id):
    """Return all coverage configurations belonging to a provider."""
    return payment_provider_coverage_queryset().filter(
        provider_id=provider_id,
    )


def get_active_payment_provider_coverages():
    """Return coverage configurations marked active with ACTIVE status."""
    return payment_provider_coverage_queryset().filter(
        is_active=True,
        status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
    )


def get_available_payment_provider_coverages(
    provider_id=None,
    coverage_type=None,
    operation=None,
):
    """
    Return provider coverage configurations currently available for use.

    Availability requires an active record, ACTIVE status, an effective
    period containing the current time, and an active, enabled provider.

    Supported operation filters are collections, payouts, refunds, and
    cross_border.
    """
    now = timezone.now()

    queryset = get_active_payment_provider_coverages().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
        provider__is_active=True,
        provider__is_enabled=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if coverage_type is not None:
        queryset = queryset.filter(coverage_type=coverage_type)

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


def get_payment_provider_coverages_by_status(status):
    """Return provider coverage configurations matching a status."""
    return payment_provider_coverage_queryset().filter(
        status=status,
    )


def get_payment_provider_coverages_by_type(coverage_type):
    """Return provider coverage configurations matching a coverage type."""
    return payment_provider_coverage_queryset().filter(
        coverage_type=coverage_type,
    )


def get_effective_payment_provider_coverages(provider_id=None):
    """
    Return coverage configurations whose effective period includes now.

    This selector does not require records to be active; it evaluates only
    their configured effective period.
    """
    now = timezone.now()

    queryset = payment_provider_coverage_queryset().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_coverages(provider_id=None):
    """Return coverage configurations whose effective expiration has passed."""
    queryset = payment_provider_coverage_queryset().filter(
        effective_until__lte=timezone.now(),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_future_payment_provider_coverages(provider_id=None):
    """Return coverage configurations whose effective start is in the future."""
    queryset = payment_provider_coverage_queryset().filter(
        effective_from__gt=timezone.now(),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_coverages_supporting_collections(provider_id=None):
    """Return coverage configurations supporting payment collections."""
    queryset = payment_provider_coverage_queryset().filter(
        supports_collections=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_coverages_supporting_payouts(provider_id=None):
    """Return coverage configurations supporting payouts."""
    queryset = payment_provider_coverage_queryset().filter(
        supports_payouts=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_coverages_supporting_refunds(provider_id=None):
    """Return coverage configurations supporting refunds."""
    queryset = payment_provider_coverage_queryset().filter(
        supports_refunds=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_coverages_supporting_cross_border(
    provider_id=None,
):
    """Return coverage configurations supporting cross-border payments."""
    queryset = payment_provider_coverage_queryset().filter(
        supports_cross_border=True,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def search_payment_provider_coverages(search_term):
    """
    Search coverage configurations by name, code, description, type,
    or provider name and code.
    """
    queryset = payment_provider_coverage_queryset()

    if not search_term or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    return queryset.filter(
        Q(name__icontains=search_term)
        | Q(code__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(coverage_type__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(provider__code__icontains=search_term)
    )


def filter_payment_provider_coverages(
    queryset=None,
    *,
    provider_id=None,
    code=None,
    name=None,
    coverage_type=None,
    status=None,
    is_active=None,
    supports_collections=None,
    supports_payouts=None,
    supports_refunds=None,
    supports_cross_border=None,
    effective_only=False,
    available_only=False,
):
    """
    Apply optional filters to a provider coverage queryset.

    When no queryset is supplied, the optimized base queryset is used.
    """
    if queryset is None:
        queryset = payment_provider_coverage_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if code:
        queryset = queryset.filter(code=code.strip().upper())

    if name:
        queryset = queryset.filter(name__icontains=name.strip())

    if coverage_type is not None:
        queryset = queryset.filter(coverage_type=coverage_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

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
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            provider__is_active=True,
            provider__is_enabled=True,
        ).filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=now),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=now),
        )

    return queryset


def get_payment_provider_coverage_count(provider_id=None):
    """Return the total number of provider coverage configurations."""
    queryset = PaymentProviderCoverage.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_coverage_count_by_status(provider_id=None):
    """
    Return provider coverage counts grouped by status.

    The result maps status values to their respective record counts.
    """
    queryset = PaymentProviderCoverage.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("id"),
        )
    }


def get_payment_provider_coverage_count_by_type(provider_id=None):
    """Return provider coverage counts grouped by coverage type."""
    queryset = PaymentProviderCoverage.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["coverage_type"]: item["count"]
        for item in queryset.values("coverage_type").annotate(
            count=Count("id"),
        )
    }


def get_payment_provider_coverage_count_by_provider():
    """Return provider coverage counts grouped by provider."""
    return PaymentProviderCoverage.objects.values(
        "provider_id",
        "provider__name",
    ).annotate(
        count=Count("id"),
    ).order_by(
        "provider__name",
    )


def get_payment_provider_coverage_status_counts(provider_id=None):
    """
    Return counts for every supported status, including statuses with
    no matching records.
    """
    queryset = PaymentProviderCoverage.objects.all()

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
        for status, _ in PaymentProviderCoverage.CoverageStatus.choices
    }


def get_payment_provider_coverage_type_counts(provider_id=None):
    """
    Return counts for every supported coverage type, including types
    with no matching records.
    """
    queryset = PaymentProviderCoverage.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    grouped_counts = {
        item["coverage_type"]: item["count"]
        for item in queryset.values("coverage_type").annotate(
            count=Count("id"),
        )
    }

    return {
        coverage_type: grouped_counts.get(coverage_type, 0)
        for coverage_type, _ in PaymentProviderCoverage.CoverageType.choices
    }


def get_payment_provider_coverage_operation_counts(provider_id=None):
    """Return counts of coverage configurations supporting each operation."""
    queryset = PaymentProviderCoverage.objects.all()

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


def payment_provider_coverage_exists(provider_id, coverage_code):
    """Check whether a provider already has a coverage code configured."""
    if not coverage_code or not coverage_code.strip():
        return False

    return PaymentProviderCoverage.objects.filter(
        provider_id=provider_id,
        code=coverage_code.strip().upper(),
    ).exists()


def payment_provider_coverage_is_available(
    provider_id,
    coverage_code,
    operation=None,
):
    """
    Check whether a provider's coverage configuration is currently available.

    When operation is omitted, general coverage availability is checked.
    """
    queryset = get_available_payment_provider_coverages(
        provider_id=provider_id,
    ).filter(
        code=coverage_code.strip().upper(),
    ) if coverage_code and coverage_code.strip() else (
        payment_provider_coverage_queryset().none()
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


def get_payment_provider_coverage_display_list(
    provider_id=None,
    *,
    active_only=False,
):
    """
    Return coverage configurations ordered for display.

    The provider relation is selected to avoid per-record provider queries.
    """
    queryset = payment_provider_coverage_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if active_only:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
        )

    return queryset.order_by(
        "provider__name",
        "display_order",
        "name",
    )


def get_payment_provider_coverages_for_operation(
    operation,
    *,
    provider_id=None,
    available_only=False,
):
    """
    Return coverage configurations supporting a specified payment operation.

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
        return payment_provider_coverage_queryset().none()

    if available_only:
        return get_available_payment_provider_coverages(
            provider_id=provider_id,
            operation=operation,
        )

    queryset = payment_provider_coverage_queryset().filter(
        **{operation_field: True},
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset