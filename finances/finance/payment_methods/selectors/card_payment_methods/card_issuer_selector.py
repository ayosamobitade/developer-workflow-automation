from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)


CARD_ISSUER_ORDERING_FIELDS = {
    "id",
    "name",
    "display_name",
    "slug",
    "code",
    "issuer_type",
    "country_code",
    "country_name",
    "display_order",
    "created_at",
    "updated_at",
    "is_active",
    "is_verified",
}


def _get_ordering(order_by):
    """Validate requested ordering fields against the supported field list."""
    if not order_by:
        return None

    if isinstance(order_by, str):
        order_by = (order_by,)

    ordering = []

    for field in order_by:
        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in CARD_ISSUER_ORDERING_FIELDS:
            raise ValueError(
                f"Unsupported CardIssuer ordering field: {field_name}"
            )

        ordering.append(field)

    return tuple(ordering)


def get_card_issuer_queryset(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    is_active: bool | None = None,
    is_verified: bool | None = None,
    supports_credit: bool | None = None,
    supports_debit: bool | None = None,
    supports_prepaid: bool | None = None,
    supports_virtual_cards: bool | None = None,
    supports_contactless: bool | None = None,
    supports_international_cards: bool | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """
    Return a filtered CardIssuer queryset.

    The associated card network is selected in the same query because issuer
    availability and presentation commonly require network information.
    """
    queryset = CardIssuer.objects.select_related("card_network")

    if card_network_id is not None:
        queryset = queryset.filter(card_network_id=card_network_id)

    if country_code:
        queryset = queryset.filter(
            country_code__iexact=country_code.strip()
        )

    if issuer_type:
        queryset = queryset.filter(issuer_type=issuer_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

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

    if supports_international_cards is not None:
        queryset = queryset.filter(
            supports_international_cards=supports_international_cards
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
                | Q(card_network__name__icontains=search_term)
                | Q(card_network__display_name__icontains=search_term)
                | Q(card_network__code__icontains=search_term)
            )

    ordering = _get_ordering(order_by)
    if ordering:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    is_active: bool | None = None,
    is_verified: bool | None = None,
    supports_credit: bool | None = None,
    supports_debit: bool | None = None,
    supports_prepaid: bool | None = None,
    supports_virtual_cards: bool | None = None,
    supports_contactless: bool | None = None,
    supports_international_cards: bool | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return card issuers matching the supplied filters."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=is_active,
        is_verified=is_verified,
        supports_credit=supports_credit,
        supports_debit=supports_debit,
        supports_prepaid=supports_prepaid,
        supports_virtual_cards=supports_virtual_cards,
        supports_contactless=supports_contactless,
        supports_international_cards=supports_international_cards,
        search=search,
        order_by=order_by,
    )


def get_card_issuer_by_id(issuer_id) -> CardIssuer | None:
    """Retrieve a card issuer by its primary key."""
    if not issuer_id:
        return None

    return get_card_issuer_queryset().filter(pk=issuer_id).first()


def get_card_issuer_by_id_or_raise(issuer_id) -> CardIssuer:
    """Retrieve a card issuer by its primary key or raise DoesNotExist."""
    return get_card_issuer_queryset().get(pk=issuer_id)


def get_card_issuer_by_slug(slug: str) -> CardIssuer | None:
    """Retrieve a card issuer by its unique slug."""
    if not slug:
        return None

    return get_card_issuer_queryset().filter(slug=slug.strip()).first()


def get_card_issuer_by_slug_or_raise(slug: str) -> CardIssuer:
    """Retrieve a card issuer by slug or raise DoesNotExist."""
    return get_card_issuer_queryset().get(slug=slug.strip())


def get_card_issuer_by_network_country_code(
    *,
    card_network_id,
    country_code: str,
    code: str,
) -> CardIssuer | None:
    """
    Retrieve an issuer by its unique network, country and institution code.
    """
    if not card_network_id or not country_code or not code:
        return None

    return get_card_issuer_queryset().filter(
        card_network_id=card_network_id,
        country_code__iexact=country_code.strip(),
        code__iexact=code.strip(),
    ).first()


def get_card_issuer_by_code(
    code: str,
    *,
    country_code: str,
    card_network_id=None,
) -> CardIssuer | None:
    """
    Retrieve an issuer by institution code and country.

    Supplying the network ID narrows the lookup to the model's unique
    network-country-code combination.
    """
    if not code or not country_code:
        return None

    queryset = get_card_issuer_queryset().filter(
        code__iexact=code.strip(),
        country_code__iexact=country_code.strip(),
    )

    if card_network_id is not None:
        queryset = queryset.filter(card_network_id=card_network_id)

    return queryset.first()


def get_active_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return active card issuers."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=True,
        search=search,
        order_by=order_by,
    )


def get_verified_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return verified card issuers."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_verified=True,
        search=search,
        order_by=order_by,
    )


def get_available_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """
    Return issuers that are active and verified and whose card network
    is also active and verified.
    """
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=True,
        is_verified=True,
        search=search,
        order_by=order_by,
    ).filter(
        card_network__is_active=True,
        card_network__is_verified=True,
    )


def get_card_issuers_for_network(
    card_network_id,
    *,
    country_code: str | None = None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers belonging to a specific card network."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        is_active=True if active_only else None,
        is_verified=True if verified_only else None,
        order_by=order_by,
    )


def get_card_issuers_for_country(
    country_code: str,
    *,
    card_network_id=None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers operating in the specified country."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        is_active=True if active_only else None,
        is_verified=True if verified_only else None,
        order_by=order_by,
    )


def get_card_issuers_by_type(
    issuer_type: str,
    *,
    card_network_id=None,
    country_code: str | None = None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers belonging to a specific issuer category."""
    return get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=True if active_only else None,
        is_verified=True if verified_only else None,
        order_by=order_by,
    )


def get_card_issuers_supporting_product(
    product_type: str,
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers supporting credit, debit or prepaid cards."""
    product_fields = {
        "credit": "supports_credit",
        "debit": "supports_debit",
        "prepaid": "supports_prepaid",
    }

    if not isinstance(product_type, str):
        raise ValueError(
            "product_type must be one of: credit, debit, prepaid."
        )

    field_name = product_fields.get(product_type.strip().lower())

    if field_name is None:
        raise ValueError(
            "product_type must be one of: credit, debit, prepaid."
        )

    filters = {field_name: True}

    queryset = get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        **filters,
        order_by=order_by,
    )

    if available_only:
        queryset = queryset.filter(
            is_active=True,
            is_verified=True,
            card_network__is_active=True,
            card_network__is_verified=True,
        )

    return queryset


def get_card_issuers_supporting_virtual_cards(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers that support virtual cards."""
    queryset = get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        supports_virtual_cards=True,
        order_by=order_by,
    )

    if available_only:
        queryset = queryset.filter(
            is_active=True,
            is_verified=True,
            card_network__is_active=True,
            card_network__is_verified=True,
        )

    return queryset


def get_card_issuers_supporting_contactless(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers that support contactless cards."""
    queryset = get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        supports_contactless=True,
        order_by=order_by,
    )

    if available_only:
        queryset = queryset.filter(
            is_active=True,
            is_verified=True,
            card_network__is_active=True,
            card_network__is_verified=True,
        )

    return queryset


def get_card_issuers_supporting_international_cards(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers that support internationally usable cards."""
    queryset = get_card_issuer_queryset(
        card_network_id=card_network_id,
        country_code=country_code,
        supports_international_cards=True,
        order_by=order_by,
    )

    if available_only:
        queryset = queryset.filter(
            is_active=True,
            is_verified=True,
            card_network__is_active=True,
            card_network__is_verified=True,
        )

    return queryset


def get_card_issuer_count(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    is_active: bool | None = None,
    is_verified: bool | None = None,
) -> int:
    """Return the number of card issuers matching the supplied filters."""
    queryset = CardIssuer.objects.all()

    if card_network_id is not None:
        queryset = queryset.filter(card_network_id=card_network_id)

    if country_code:
        queryset = queryset.filter(
            country_code__iexact=country_code.strip()
        )

    if issuer_type:
        queryset = queryset.filter(issuer_type=issuer_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    return queryset.count()


def card_issuer_exists(
    *,
    code: str,
    country_code: str,
    card_network_id,
    exclude_id=None,
) -> bool:
    """
    Check whether an issuer already exists for the network-country-code
    combination.
    """
    if not code or not country_code or not card_network_id:
        return False

    queryset = CardIssuer.objects.filter(
        card_network_id=card_network_id,
        country_code__iexact=country_code.strip(),
        code__iexact=code.strip(),
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def get_card_issuer_types():
    """Return the supported issuer type choices."""
    return CardIssuer.IssuerType.choices