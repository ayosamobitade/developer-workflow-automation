from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)


def payment_provider_country_queryset():
    """
    Return the base queryset for payment provider country coverage records.

    Related provider and provider type objects are loaded eagerly to avoid
    additional queries when selectors consume provider information.
    """
    return PaymentProviderCountry.objects.select_related(
        "provider",
        "provider__provider_type",
    )


def get_payment_provider_country_by_id(country_id):
    """
    Retrieve a payment provider country by its primary key.

    Returns None when no matching record exists.
    """
    return payment_provider_country_queryset().filter(
        pk=country_id
    ).first()


def get_payment_provider_country_by_provider_and_code(
    provider_id,
    country_code,
):
    """
    Retrieve a provider's coverage record for a country code.

    Country codes are normalized before filtering.
    """
    if not country_code:
        return None

    return payment_provider_country_queryset().filter(
        provider_id=provider_id,
        country_code=country_code.strip().upper(),
    ).first()


def get_payment_provider_country_by_code(country_code):
    """
    Retrieve the first coverage record matching a country code.

    Multiple providers may support the same country, so callers requiring
    a particular provider should use the provider-and-code selector.
    """
    if not country_code:
        return None

    return payment_provider_country_queryset().filter(
        country_code=country_code.strip().upper()
    ).order_by(
        "provider__name",
        "display_order",
        "country_name",
    ).first()


def get_payment_provider_countries():
    """
    Return all payment provider country coverage records.
    """
    return payment_provider_country_queryset()


def get_payment_provider_countries_by_provider(provider_id):
    """
    Return all country coverage records belonging to a provider.
    """
    return payment_provider_country_queryset().filter(
        provider_id=provider_id
    )


def get_active_payment_provider_countries():
    """
    Return records marked active with an ACTIVE coverage status.
    """
    return payment_provider_country_queryset().filter(
        is_active=True,
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )


def get_available_payment_provider_countries(
    provider_id=None,
    country_code=None,
    operation=None,
):
    """
    Return country coverage records currently available for payment use.

    Availability requires an active record, ACTIVE status, and an effective
    period containing the current time.

    Supported operation filters are:
    - collections
    - payouts
    - refunds
    - cross_border
    """
    now = timezone.now()

    queryset = get_active_payment_provider_countries().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if country_code:
        queryset = queryset.filter(
            country_code=country_code.strip().upper()
        )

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


def get_payment_provider_countries_by_status(status):
    """
    Return country coverage records matching a coverage status.
    """
    return payment_provider_country_queryset().filter(
        status=status
    )


def get_payment_provider_countries_by_country_code(country_code):
    """
    Return coverage records matching an ISO-style alpha-2 country code.
    """
    if not country_code:
        return payment_provider_country_queryset().none()

    return payment_provider_country_queryset().filter(
        country_code=country_code.strip().upper()
    )


def get_payment_provider_countries_supporting_collections(
    provider_id=None,
):
    """
    Return country coverage records configured to support collections.
    """
    queryset = payment_provider_country_queryset().filter(
        supports_collections=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_countries_supporting_payouts(
    provider_id=None,
):
    """
    Return country coverage records configured to support payouts.
    """
    queryset = payment_provider_country_queryset().filter(
        supports_payouts=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_countries_supporting_refunds(
    provider_id=None,
):
    """
    Return country coverage records configured to support refunds.
    """
    queryset = payment_provider_country_queryset().filter(
        supports_refunds=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_payment_provider_countries_supporting_cross_border(
    provider_id=None,
):
    """
    Return country coverage records configured for cross-border payments.
    """
    queryset = payment_provider_country_queryset().filter(
        supports_cross_border=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_effective_payment_provider_countries(
    provider_id=None,
):
    """
    Return records whose effective period includes the current time.

    This selector does not require the record to be active; it only evaluates
    its configured effective period.
    """
    now = timezone.now()

    queryset = payment_provider_country_queryset().filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=now),
        Q(effective_until__isnull=True) | Q(effective_until__gt=now),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_countries(
    provider_id=None,
):
    """
    Return records whose effective expiration has passed.
    """
    queryset = payment_provider_country_queryset().filter(
        effective_until__lte=timezone.now()
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_future_payment_provider_countries(
    provider_id=None,
):
    """
    Return records whose effective start time is in the future.
    """
    queryset = payment_provider_country_queryset().filter(
        effective_from__gt=timezone.now()
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def search_payment_provider_countries(search_term):
    """
    Search country coverage records by country identifiers, country name,
    provider name, or provider code.
    """
    queryset = payment_provider_country_queryset()

    if not search_term or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    return queryset.filter(
        Q(country_code__icontains=search_term)
        | Q(country_name__icontains=search_term)
        | Q(alpha3_code__icontains=search_term)
        | Q(numeric_code__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(provider__code__icontains=search_term)
    )


def filter_payment_provider_countries(
    queryset=None,
    *,
    provider_id=None,
    country_code=None,
    country_name=None,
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
    Apply optional filters to a payment provider country queryset.

    When no queryset is supplied, the optimized base queryset is used.
    """
    if queryset is None:
        queryset = payment_provider_country_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if country_code:
        queryset = queryset.filter(
            country_code=country_code.strip().upper()
        )

    if country_name:
        queryset = queryset.filter(
            country_name__icontains=country_name.strip()
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if supports_collections is not None:
        queryset = queryset.filter(
            supports_collections=supports_collections
        )

    if supports_payouts is not None:
        queryset = queryset.filter(
            supports_payouts=supports_payouts
        )

    if supports_refunds is not None:
        queryset = queryset.filter(
            supports_refunds=supports_refunds
        )

    if supports_cross_border is not None:
        queryset = queryset.filter(
            supports_cross_border=supports_cross_border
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
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        ).filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=now),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=now),
        )

    return queryset


def get_payment_provider_country_count(
    provider_id=None,
):
    """
    Return the total number of country coverage records.
    """
    queryset = PaymentProviderCountry.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.count()


def get_payment_provider_country_count_by_status(
    provider_id=None,
):
    """
    Return country coverage counts grouped by status.

    The result is a dictionary mapping status values to record counts.
    """
    queryset = PaymentProviderCountry.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("id")
        )
    }


def get_payment_provider_country_count_by_country():
    """
    Return coverage record counts grouped by country code and name.

    Multiple providers may have coverage records for the same country.
    """
    return PaymentProviderCountry.objects.values(
        "country_code",
        "country_name",
    ).annotate(
        count=Count("id")
    ).order_by(
        "country_name",
        "country_code",
    )


def get_payment_provider_country_count_by_provider():
    """
    Return coverage record counts grouped by provider.
    """
    return PaymentProviderCountry.objects.values(
        "provider_id",
        "provider__name",
    ).annotate(
        count=Count("id")
    ).order_by(
        "provider__name"
    )


def get_payment_provider_country_status_counts(
    provider_id=None,
):
    """
    Return counts for every supported coverage status, including statuses
    that currently have no records.
    """
    queryset = PaymentProviderCountry.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    grouped_counts = {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("id")
        )
    }

    return {
        status: grouped_counts.get(status, 0)
        for status, _ in PaymentProviderCountry.CoverageStatus.choices
    }


def get_payment_provider_country_operation_counts(
    provider_id=None,
):
    """
    Return counts of country records supporting each payment operation.
    """
    queryset = PaymentProviderCountry.objects.all()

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


def payment_provider_country_exists(
    provider_id,
    country_code,
):
    """
    Check whether a provider already has a coverage record for a country.
    """
    if not country_code:
        return False

    return PaymentProviderCountry.objects.filter(
        provider_id=provider_id,
        country_code=country_code.strip().upper(),
    ).exists()


def payment_provider_country_is_available(
    provider_id,
    country_code,
    operation=None,
):
    """
    Check whether a provider can currently perform an operation in a country.

    When operation is omitted, general country availability is checked.
    """
    queryset = get_available_payment_provider_countries(
        provider_id=provider_id,
        country_code=country_code,
        operation=operation,
    )

    return queryset.exists()


def get_payment_provider_country_display_list(
    provider_id=None,
    *,
    active_only=False,
):
    """
    Return country coverage records ordered for display.

    The provider relation is selected to avoid per-record provider queries.
    """
    queryset = payment_provider_country_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if active_only:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

    return queryset.order_by(
        "provider__name",
        "display_order",
        "country_name",
    )


def get_payment_provider_countries_for_operation(
    operation,
    *,
    provider_id=None,
    available_only=False,
):
    """
    Return country records configured for a specified payment operation.

    Supported operation names are collections, payouts, refunds, and
    cross_border. An unsupported operation returns an empty queryset.
    """
    operation_fields = {
        "collections": "supports_collections",
        "payouts": "supports_payouts",
        "refunds": "supports_refunds",
        "cross_border": "supports_cross_border",
    }

    operation_field = operation_fields.get(operation)

    if operation_field is None:
        return payment_provider_country_queryset().none()

    if available_only:
        queryset = get_available_payment_provider_countries(
            provider_id=provider_id,
            operation=operation,
        )
    else:
        queryset = payment_provider_country_queryset().filter(
            **{operation_field: True}
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

    return queryset