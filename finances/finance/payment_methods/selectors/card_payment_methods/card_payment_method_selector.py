from datetime import date

from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_payment_method import (
    CardPaymentMethod,
)


def get_card_payment_method_queryset(*, optimize=True):
    """
    Return the base CardPaymentMethod queryset.

    Related payment method, card network, and issuer records are selected
    eagerly to avoid additional queries when accessing their attributes.
    """
    queryset = CardPaymentMethod.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__payment_method_type__category",
            "payment_method__provider",
            "card_network",
            "card_issuer",
        )

    return queryset.order_by("-created_at", "id")


def get_card_payment_method_by_id(card_payment_method_id, *, optimize=True):
    """Return a card payment method by its primary key, or None."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        pk=card_payment_method_id,
    ).first()


def get_card_payment_method_by_payment_method_id(
    payment_method_id,
    *,
    optimize=True,
):
    """Return the card details associated with a payment method, or None."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method_id=payment_method_id,
    ).first()


def get_card_payment_method_by_card_token(card_token, *, optimize=True):
    """Return a card payment method by its exact provider token, or None."""
    if not card_token or not card_token.strip():
        return None

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        card_token=card_token.strip(),
    ).first()


def get_card_payment_method_by_provider_reference(
    provider_payment_method_reference,
    *,
    optimize=True,
):
    """Return a card payment method by its provider-side method reference."""
    if (
        not provider_payment_method_reference
        or not provider_payment_method_reference.strip()
    ):
        return None

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        provider_payment_method_reference=(
            provider_payment_method_reference.strip()
        ),
    ).first()


def get_card_payment_methods_by_payment_method_ids(
    payment_method_ids,
    *,
    optimize=True,
):
    """Return card payment methods belonging to the supplied payment methods."""
    if not payment_method_ids:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method_id__in=payment_method_ids,
    )


def filter_card_payment_methods(
    queryset=None,
    *,
    payment_method_id=None,
    card_network_id=None,
    card_issuer_id=None,
    card_type=None,
    funding_type=None,
    entry_mode=None,
    issuing_country_code=None,
    last_four=None,
    first_six=None,
    card_token=None,
    is_tokenized=None,
    is_virtual=None,
    is_commercial=None,
    is_contactless=None,
    is_network_tokenized=None,
    payment_method_is_active=None,
    payment_method_status=None,
    payment_method_verification_status=None,
    optimize=True,
):
    """
    Apply optional exact-match filters to card payment methods.

    Unspecified filters are ignored. The supplied queryset can be used to
    compose these filters with other selector operations.
    """
    if queryset is None:
        queryset = get_card_payment_method_queryset(
            optimize=optimize,
        )

    if payment_method_id is not None:
        queryset = queryset.filter(
            payment_method_id=payment_method_id,
        )

    if card_network_id is not None:
        queryset = queryset.filter(
            card_network_id=card_network_id,
        )

    if card_issuer_id is not None:
        queryset = queryset.filter(
            card_issuer_id=card_issuer_id,
        )

    if card_type is not None:
        queryset = queryset.filter(
            card_type=card_type,
        )

    if funding_type is not None:
        queryset = queryset.filter(
            funding_type=funding_type,
        )

    if entry_mode is not None:
        queryset = queryset.filter(
            entry_mode=entry_mode,
        )

    if issuing_country_code is not None:
        queryset = queryset.filter(
            issuing_country_code=issuing_country_code.strip().upper(),
        )

    if last_four is not None:
        queryset = queryset.filter(
            last_four=last_four.strip(),
        )

    if first_six is not None:
        queryset = queryset.filter(
            first_six=first_six.strip(),
        )

    if card_token is not None:
        queryset = queryset.filter(
            card_token=card_token.strip(),
        )

    boolean_filters = {
        "is_tokenized": is_tokenized,
        "is_virtual": is_virtual,
        "is_commercial": is_commercial,
        "is_contactless": is_contactless,
        "is_network_tokenized": is_network_tokenized,
        "payment_method__is_active": payment_method_is_active,
        "payment_method__status": payment_method_status,
        "payment_method__verification_status": (
            payment_method_verification_status
        ),
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    return queryset


def get_card_payment_methods_by_network(
    card_network_id,
    *,
    optimize=True,
):
    """Return all card payment methods associated with a card network."""
    if card_network_id is None:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        card_network_id=card_network_id,
    )


def get_card_payment_methods_by_issuer(
    card_issuer_id,
    *,
    optimize=True,
):
    """Return all card payment methods associated with a card issuer."""
    if card_issuer_id is None:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        card_issuer_id=card_issuer_id,
    )


def get_card_payment_methods_by_card_type(
    card_type,
    *,
    optimize=True,
):
    """Return card payment methods matching a card classification."""
    if not card_type:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        card_type=card_type,
    )


def get_card_payment_methods_by_funding_type(
    funding_type,
    *,
    optimize=True,
):
    """Return card payment methods matching a funding classification."""
    if not funding_type:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        funding_type=funding_type,
    )


def get_card_payment_methods_by_country(
    country_code,
    *,
    optimize=True,
):
    """Return card payment methods issued in the specified country."""
    if not country_code or not country_code.strip():
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        issuing_country_code=country_code.strip().upper(),
    )


def get_tokenized_card_payment_methods(*, optimize=True):
    """Return card payment methods represented by provider-issued tokens."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_tokenized=True,
    )


def get_non_tokenized_card_payment_methods(*, optimize=True):
    """Return card payment methods not marked as provider-tokenized."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_tokenized=False,
    )


def get_virtual_card_payment_methods(*, optimize=True):
    """Return virtual card payment methods."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_virtual=True,
    )


def get_physical_card_payment_methods(*, optimize=True):
    """Return card payment methods not marked as virtual."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_virtual=False,
    )


def get_commercial_card_payment_methods(*, optimize=True):
    """Return commercial or business card payment methods."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_commercial=True,
    )


def get_contactless_card_payment_methods(*, optimize=True):
    """Return card payment methods supporting contactless transactions."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_contactless=True,
    )


def get_network_tokenized_card_payment_methods(*, optimize=True):
    """Return card payment methods using network tokens."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        is_network_tokenized=True,
    )


def get_card_payment_methods_with_known_expiry(*, optimize=True):
    """Return card payment methods with both expiry components recorded."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        expiry_month__isnull=False,
        expiry_year__isnull=False,
    )


def get_card_payment_methods_with_unknown_expiry(*, optimize=True):
    """Return card payment methods without either expiry component."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        expiry_month__isnull=True,
        expiry_year__isnull=True,
    )


def get_expired_card_payment_methods(*, as_of=None, optimize=True):
    """
    Return cards whose expiry month precedes the supplied date's month.

    Cards remain valid through the final day of their expiration month.
    """
    as_of = as_of or date.today()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        Q(expiry_year__lt=as_of.year)
        | Q(
            expiry_year=as_of.year,
            expiry_month__lt=as_of.month,
        ),
        expiry_month__isnull=False,
        expiry_year__isnull=False,
    )


def get_unexpired_card_payment_methods(*, as_of=None, optimize=True):
    """
    Return cards that have no known expiry or have not yet expired.

    The current expiration month is included because cards remain valid
    through its final day.
    """
    as_of = as_of or date.today()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        Q(expiry_month__isnull=True, expiry_year__isnull=True)
        | Q(expiry_year__gt=as_of.year)
        | Q(
            expiry_year=as_of.year,
            expiry_month__gte=as_of.month,
        )
    )


def get_card_payment_methods_expiring_in_month(
    month,
    year,
    *,
    optimize=True,
):
    """Return cards expiring in the specified month and year."""
    if not 1 <= month <= 12 or year < 2000:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        expiry_month=month,
        expiry_year=year,
    )


def search_card_payment_methods(
    search_term,
    *,
    optimize=True,
):
    """
    Search card payment methods by safe card metadata and related names.

    Searches do not inspect or expose full card credentials.
    """
    if not search_term or not search_term.strip():
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    term = search_term.strip()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        Q(cardholder_name__icontains=term)
        | Q(last_four__icontains=term)
        | Q(first_six__icontains=term)
        | Q(issuing_country_code__icontains=term)
        | Q(issuing_country_name__icontains=term)
        | Q(card_network__name__icontains=term)
        | Q(card_network__display_name__icontains=term)
        | Q(card_issuer__name__icontains=term)
        | Q(card_issuer__display_name__icontains=term)
        | Q(payment_method__display_name__icontains=term)
        | Q(payment_method__nickname__icontains=term)
        | Q(provider_payment_method_reference__icontains=term)
        | Q(provider_customer_reference__icontains=term)
    ).distinct()


def get_available_card_payment_methods(*, optimize=True):
    """
    Return card payment methods whose reusable payment methods are active.

    Availability is based on the related PaymentMethod active flag and
    ACTIVE status.
    """
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method__is_active=True,
        payment_method__status="ACTIVE",
    )


def get_unavailable_card_payment_methods(*, optimize=True):
    """Return card payment methods whose reusable payment methods are inactive."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        Q(payment_method__is_active=False)
        | ~Q(payment_method__status="ACTIVE")
    )


def get_verified_card_payment_methods(*, optimize=True):
    """Return card payment methods with a verified reusable payment method."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method__is_verified=True,
    )


def get_unverified_card_payment_methods(*, optimize=True):
    """Return card payment methods whose reusable payment method is unverified."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method__is_verified=False,
    )


def get_card_payment_methods_by_payment_method_status(
    status,
    *,
    optimize=True,
):
    """Return card payment methods matching the related payment method status."""
    if not status:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method__status=status,
    )


def get_card_payment_methods_by_verification_status(
    verification_status,
    *,
    optimize=True,
):
    """Return cards matching the related payment method verification status."""
    if not verification_status:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).filter(
        payment_method__verification_status=verification_status,
    )


def get_latest_card_payment_methods(limit=10, *, optimize=True):
    """Return the most recently created card payment methods."""
    limit = max(0, limit)

    if limit == 0:
        return get_card_payment_method_queryset(
            optimize=optimize,
        ).none()

    return get_card_payment_method_queryset(
        optimize=optimize,
    ).order_by(
        "-created_at",
        "-pk",
    )[:limit]


def get_ordered_card_payment_methods(
    *,
    ordering=("-created_at", "id"),
    optimize=True,
):
    """Return card payment methods using the requested ordering."""
    return get_card_payment_method_queryset(
        optimize=optimize,
    ).order_by(*ordering)


def card_payment_method_exists(
    *,
    card_payment_method_id=None,
    payment_method_id=None,
    card_token=None,
    provider_payment_method_reference=None,
):
    """Check whether a card payment method matches any supplied identifier."""
    filters = Q()

    has_filter = False

    if card_payment_method_id is not None:
        filters |= Q(pk=card_payment_method_id)
        has_filter = True

    if payment_method_id is not None:
        filters |= Q(payment_method_id=payment_method_id)
        has_filter = True

    if card_token and card_token.strip():
        filters |= Q(card_token=card_token.strip())
        has_filter = True

    if (
        provider_payment_method_reference
        and provider_payment_method_reference.strip()
    ):
        filters |= Q(
            provider_payment_method_reference=(
                provider_payment_method_reference.strip()
            )
        )
        has_filter = True

    if not has_filter:
        return False

    return CardPaymentMethod.objects.filter(filters).exists()


def get_card_payment_methods_queryset_for_payment_method(
    payment_method_queryset,
    *,
    optimize=True,
):
    """
    Restrict card payment methods to payment methods in a supplied queryset.

    This supports composing card selectors with higher-level payment-method
    selectors without materializing related IDs in application memory.
    """
    queryset = get_card_payment_method_queryset(
        optimize=optimize,
    )

    return queryset.filter(
        payment_method__in=payment_method_queryset,
    )