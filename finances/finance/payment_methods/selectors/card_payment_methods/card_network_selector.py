from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)


CARD_NETWORK_ORDERING_FIELDS = {
    "name",
    "-name",
    "display_name",
    "-display_name",
    "code",
    "-code",
    "network_type",
    "-network_type",
    "country_code",
    "-country_code",
    "display_order",
    "-display_order",
    "created_at",
    "-created_at",
    "updated_at",
    "-updated_at",
}


def _get_ordering(ordering=None):
    """Return validated ordering fields for card network queries."""
    if not ordering:
        return ("display_order", "name", "id")

    if isinstance(ordering, str):
        ordering = (ordering,)

    validated_ordering = []
    for field in ordering:
        if field not in CARD_NETWORK_ORDERING_FIELDS:
            continue
        validated_ordering.append(field)

    return tuple(validated_ordering) or (
        "display_order",
        "name",
        "id",
    )


def get_card_network_queryset(
    *,
    filters=None,
    search=None,
    ordering=None,
    network_type=None,
    country_code=None,
    is_active=None,
    is_verified=None,
    is_available=None,
    supports_credit=None,
    supports_debit=None,
    supports_prepaid=None,
    supports_virtual_cards=None,
    supports_contactless=None,
    supports_international_transactions=None,
):
    """
    Return an optimized, filterable CardNetwork queryset.

    Optional filters are applied only when their values are not None.
    Search covers the network's identifying, descriptive, and geographic
    fields.
    """
    queryset = CardNetwork.objects.all()

    if filters:
        queryset = queryset.filter(**filters)

    if network_type is not None:
        queryset = queryset.filter(network_type=network_type)

    if country_code is not None:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    if is_available is True:
        queryset = queryset.filter(is_active=True, is_verified=True)
    elif is_available is False:
        queryset = queryset.filter(
            Q(is_active=False) | Q(is_verified=False)
        )

    if supports_credit is not None:
        queryset = queryset.filter(supports_credit=supports_credit)

    if supports_debit is not None:
        queryset = queryset.filter(supports_debit=supports_debit)

    if supports_prepaid is not None:
        queryset = queryset.filter(supports_prepaid=supports_prepaid)

    if supports_virtual_cards is not None:
        queryset = queryset.filter(
            supports_virtual_cards=supports_virtual_cards
        )

    if supports_contactless is not None:
        queryset = queryset.filter(
            supports_contactless=supports_contactless
        )

    if supports_international_transactions is not None:
        queryset = queryset.filter(
            supports_international_transactions=(
                supports_international_transactions
            )
        )

    if search:
        search_term = search.strip()
        if search_term:
            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(display_name__icontains=search_term)
                | Q(code__icontains=search_term)
                | Q(slug__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(country_code__icontains=search_term)
                | Q(country_name__icontains=search_term)
            )

    return queryset.order_by(*_get_ordering(ordering))


def get_card_networks(**kwargs):
    """Return card networks matching the supplied filters."""
    return get_card_network_queryset(**kwargs)


def get_card_network_by_id(network_id):
    """Return a card network by its primary key, or None if not found."""
    if not network_id:
        return None

    return get_card_network_queryset().filter(pk=network_id).first()


def get_card_network_by_id_or_raise(network_id):
    """Return a card network by primary key or raise DoesNotExist."""
    return CardNetwork.objects.get(pk=network_id)


def get_card_network_by_slug(slug):
    """Return a card network by slug, or None if not found."""
    if not slug:
        return None

    return get_card_network_queryset().filter(slug=slug).first()


def get_card_network_by_slug_or_raise(slug):
    """Return a card network by slug or raise DoesNotExist."""
    return CardNetwork.objects.get(slug=slug)


def get_card_network_by_code(code):
    """Return a card network by canonical code, or None if not found."""
    if not code:
        return None

    return get_card_network_queryset().filter(
        code__iexact=code.strip()
    ).first()


def get_card_network_by_code_or_raise(code):
    """Return a card network by canonical code or raise DoesNotExist."""
    return CardNetwork.objects.get(code__iexact=code.strip())


def get_active_card_networks(*, ordering=None):
    """Return active card networks."""
    return get_card_network_queryset(
        is_active=True,
        ordering=ordering,
    )


def get_inactive_card_networks(*, ordering=None):
    """Return inactive card networks."""
    return get_card_network_queryset(
        is_active=False,
        ordering=ordering,
    )


def get_verified_card_networks(*, ordering=None):
    """Return verified card networks."""
    return get_card_network_queryset(
        is_verified=True,
        ordering=ordering,
    )


def get_unverified_card_networks(*, ordering=None):
    """Return unverified card networks."""
    return get_card_network_queryset(
        is_verified=False,
        ordering=ordering,
    )


def get_available_card_networks(*, ordering=None):
    """Return networks that are active and verified."""
    return get_card_network_queryset(
        is_available=True,
        ordering=ordering,
    )


def get_unavailable_card_networks(*, ordering=None):
    """Return networks that are inactive or unverified."""
    return get_card_network_queryset(
        is_available=False,
        ordering=ordering,
    )


def get_card_networks_by_type(network_type, *, ordering=None):
    """Return card networks belonging to a network type."""
    if not network_type:
        return CardNetwork.objects.none()

    return get_card_network_queryset(
        network_type=network_type,
        ordering=ordering,
    )


def get_card_networks_by_country(country_code, *, ordering=None):
    """Return card networks associated with a country code."""
    if not country_code:
        return CardNetwork.objects.none()

    return get_card_network_queryset(
        country_code=country_code,
        ordering=ordering,
    )


def get_domestic_card_networks(*, ordering=None):
    """Return domestic card networks."""
    return get_card_networks_by_type(
        CardNetwork.NetworkType.DOMESTIC,
        ordering=ordering,
    )


def get_international_card_networks(*, ordering=None):
    """Return international card networks."""
    return get_card_networks_by_type(
        CardNetwork.NetworkType.INTERNATIONAL,
        ordering=ordering,
    )


def get_regional_card_networks(*, ordering=None):
    """Return regional card networks."""
    return get_card_networks_by_type(
        CardNetwork.NetworkType.REGIONAL,
        ordering=ordering,
    )


def get_card_networks_supporting_product(
    product_type,
    *,
    ordering=None,
):
    """
    Return networks supporting a specific card product.

    Supported product_type values are "credit", "debit", and "prepaid".
    An unsupported value returns an empty queryset.
    """
    product_fields = {
        "credit": "supports_credit",
        "debit": "supports_debit",
        "prepaid": "supports_prepaid",
    }

    field_name = product_fields.get(
        product_type.lower() if isinstance(product_type, str) else ""
    )
    if not field_name:
        return CardNetwork.objects.none()

    return get_card_network_queryset(
        filters={field_name: True},
        ordering=ordering,
    )


def get_card_networks_supporting_credit_cards(*, ordering=None):
    """Return networks supporting credit cards."""
    return get_card_network_queryset(
        supports_credit=True,
        ordering=ordering,
    )


def get_card_networks_supporting_debit_cards(*, ordering=None):
    """Return networks supporting debit cards."""
    return get_card_network_queryset(
        supports_debit=True,
        ordering=ordering,
    )


def get_card_networks_supporting_prepaid_cards(*, ordering=None):
    """Return networks supporting prepaid cards."""
    return get_card_network_queryset(
        supports_prepaid=True,
        ordering=ordering,
    )


def get_card_networks_supporting_virtual_cards(*, ordering=None):
    """Return networks supporting virtual cards."""
    return get_card_network_queryset(
        supports_virtual_cards=True,
        ordering=ordering,
    )


def get_card_networks_supporting_contactless(*, ordering=None):
    """Return networks supporting contactless payments."""
    return get_card_network_queryset(
        supports_contactless=True,
        ordering=ordering,
    )


def get_card_networks_supporting_international_transactions(
    *,
    ordering=None,
):
    """Return networks supporting cross-border transactions."""
    return get_card_network_queryset(
        supports_international_transactions=True,
        ordering=ordering,
    )


def get_card_networks_supporting_card_products(*, ordering=None):
    """Return networks supporting at least one card product type."""
    return get_card_network_queryset(
        ordering=ordering,
    ).filter(
        Q(supports_credit=True)
        | Q(supports_debit=True)
        | Q(supports_prepaid=True)
    )


def count_card_networks(**kwargs):
    """Return the number of card networks matching the supplied filters."""
    return get_card_network_queryset(**kwargs).count()


def card_network_exists(**kwargs):
    """Return whether a card network matching the supplied filters exists."""
    return get_card_network_queryset(**kwargs).exists()


def get_card_network_count_by_type(network_type):
    """Return the number of networks belonging to a network type."""
    if not network_type:
        return 0

    return CardNetwork.objects.filter(network_type=network_type).count()


def get_card_network_count_by_country(country_code):
    """Return the number of networks associated with a country code."""
    if not country_code:
        return 0

    return CardNetwork.objects.filter(
        country_code__iexact=country_code.strip()
    ).count()


def get_supported_card_network_types():
    """Return the available network type choices."""
    return CardNetwork.NetworkType.choices


def get_supported_card_network_codes():
    """Return the available canonical network code choices."""
    return CardNetwork.NetworkCode.choices


def get_card_network_queryset_for_selection(*, country_code=None):
    """
    Return active, verified networks suitable for card-method selection.

    When a country code is provided, domestic networks for that country and
    international or regional networks are included.
    """
    queryset = get_available_card_networks()

    if country_code:
        country_code = country_code.strip()
        queryset = queryset.filter(
            Q(country_code__iexact=country_code)
            | Q(country_code="")
            | Q(network_type__in=[
                CardNetwork.NetworkType.INTERNATIONAL,
                CardNetwork.NetworkType.REGIONAL,
            ])
        )

    return queryset