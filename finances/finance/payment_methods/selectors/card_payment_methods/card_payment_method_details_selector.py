Pythonfrom django.db.models import Q, QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)


def get_card_payment_method_details_queryset() -> QuerySet:
    """
    Return the optimized base queryset for card payment method details.

    The related card payment method, network, issuer, and payment method are
    loaded in the same query to reduce database round trips when these
    relationships are accessed.
    """
    return (
        CardPaymentMethodDetails.objects.select_related(
            "card_payment_method",
            "card_payment_method__card_network",
            "card_payment_method__card_issuer",
            "card_payment_method__payment_method",
        )
        .all()
        .order_by("-created_at", "id")
    )


def get_card_payment_method_details(
    details_id,
) -> CardPaymentMethodDetails | None:
    """Retrieve a card payment method details record by its primary key."""
    return get_card_payment_method_details_queryset().filter(
        pk=details_id
    ).first()


def get_card_payment_method_details_by_card_payment_method(
    card_payment_method_id,
) -> CardPaymentMethodDetails | None:
    """Retrieve supplementary details for a specific card payment method."""
    return get_card_payment_method_details_queryset().filter(
        card_payment_method_id=card_payment_method_id
    ).first()


def get_card_payment_method_details_by_product_code(
    product_code: str,
) -> QuerySet:
    """Return details matching a card product code."""
    return get_card_payment_method_details_queryset().filter(
        card_product_code__iexact=product_code.strip()
    )


def get_card_payment_method_details_by_product_name(
    product_name: str,
) -> QuerySet:
    """Return details matching a card product name."""
    return get_card_payment_method_details_queryset().filter(
        card_product_name__icontains=product_name.strip()
    )


def get_card_payment_method_details_by_card_level(
    card_level: str,
) -> QuerySet:
    """Return details matching a card level."""
    return get_card_payment_method_details_queryset().filter(
        card_level=card_level
    )


def get_card_payment_method_details_by_issuer_segment(
    issuer_segment: str,
) -> QuerySet:
    """Return details matching an issuer-defined segment."""
    return get_card_payment_method_details_queryset().filter(
        issuer_segment__iexact=issuer_segment.strip()
    )


def get_card_payment_method_details_by_currency(
    currency_code: str,
) -> QuerySet:
    """Return details associated with a card product currency."""
    return get_card_payment_method_details_queryset().filter(
        card_currency_code=currency_code.strip().upper()
    )


def get_card_payment_method_details_by_region(
    region: str,
) -> QuerySet:
    """Return details associated with a geographical card region."""
    return get_card_payment_method_details_queryset().filter(
        card_region__icontains=region.strip()
    )


def get_card_payment_method_details_by_card_network(
    card_network_id,
) -> QuerySet:
    """Return details for card payment methods belonging to a network."""
    return get_card_payment_method_details_queryset().filter(
        card_payment_method__card_network_id=card_network_id
    )


def get_card_payment_method_details_by_card_issuer(
    card_issuer_id,
) -> QuerySet:
    """Return details for card payment methods belonging to an issuer."""
    return get_card_payment_method_details_queryset().filter(
        card_payment_method__card_issuer_id=card_issuer_id
    )


def get_card_payment_method_details_by_issuing_country(
    country_code: str,
) -> QuerySet:
    """Return details for cards issued in a specified country."""
    return get_card_payment_method_details_queryset().filter(
        card_payment_method__issuing_country_code=country_code.strip().upper()
    )


def get_card_payment_method_details_with_3ds_support() -> QuerySet:
    """Return details for card products supporting 3-D Secure."""
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=True
    )


def get_card_payment_method_details_without_3ds_support() -> QuerySet:
    """Return details for card products without 3-D Secure support."""
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=False
    )


def get_card_payment_method_details_by_3ds_version(
    version: str,
) -> QuerySet:
    """Return details supporting a specific 3-D Secure version."""
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=True,
        three_ds_version=version,
    )


def get_card_payment_method_details_with_frictionless_authentication() -> QuerySet:
    """Return details supporting frictionless 3-D Secure authentication."""
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=True,
        supports_frictionless_authentication=True,
    )


def get_card_payment_method_details_with_challenge_authentication() -> QuerySet:
    """Return details supporting challenge-based 3-D Secure authentication."""
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=True,
        supports_challenge_authentication=True,
    )


def get_card_payment_method_details_with_3ds_authentication() -> QuerySet:
    """
    Return details supporting at least one 3-D Secure authentication feature.

    A record qualifies when it has a protocol version, frictionless
    authentication, or challenge authentication enabled.
    """
    return get_card_payment_method_details_queryset().filter(
        is_3ds_supported=True
    ).filter(
        Q(three_ds_version__gt="")
        | Q(supports_frictionless_authentication=True)
        | Q(supports_challenge_authentication=True)
    )


def get_card_payment_method_details_with_network_tokenization() -> QuerySet:
    """Return details for card products supporting network tokenization."""
    return get_card_payment_method_details_queryset().filter(
        supports_network_tokenization=True
    )


def get_card_payment_method_details_without_network_tokenization() -> QuerySet:
    """Return details for card products without network tokenization."""
    return get_card_payment_method_details_queryset().filter(
        supports_network_tokenization=False
    )


def get_card_payment_method_details_by_token_assurance_level(
    assurance_level: str,
) -> QuerySet:
    """Return tokenized card details matching an assurance level."""
    return get_card_payment_method_details_queryset().filter(
        supports_network_tokenization=True,
        token_assurance_level=assurance_level,
    )


def get_card_payment_method_details_with_network_token_assurance() -> QuerySet:
    """Return tokenized card details with a known assurance level."""
    return get_card_payment_method_details_queryset().filter(
        supports_network_tokenization=True
    ).exclude(
        token_assurance_level=CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
    )


def get_card_payment_method_details_with_recurring_transactions() -> QuerySet:
    """Return card details supporting recurring transactions."""
    return get_card_payment_method_details_queryset().filter(
        supports_recurring_transactions=True
    )


def get_card_payment_method_details_with_installment_transactions() -> QuerySet:
    """Return card details supporting installment transactions."""
    return get_card_payment_method_details_queryset().filter(
        supports_installment_transactions=True
    )


def get_card_payment_method_details_with_stored_credentials() -> QuerySet:
    """Return card details supporting stored-credential transactions."""
    return get_card_payment_method_details_queryset().filter(
        supports_stored_credentials=True
    )


def get_card_payment_method_details_with_account_updater() -> QuerySet:
    """Return card details supporting account-updater services."""
    return get_card_payment_method_details_queryset().filter(
        supports_account_updater=True
    )


def get_card_payment_method_details_by_digital_wallet(
    provider: str,
) -> QuerySet:
    """Return card details associated with a digital wallet provider."""
    return get_card_payment_method_details_queryset().filter(
        digital_wallet_provider__iexact=provider.strip()
    )


def get_card_payment_method_details_with_digital_wallet() -> QuerySet:
    """Return card details associated with any digital wallet provider."""
    return get_card_payment_method_details_queryset().exclude(
        digital_wallet_provider=""
    )


def get_card_payment_method_details_with_enrichment_data() -> QuerySet:
    """Return details containing provider-enrichment information."""
    return get_card_payment_method_details_queryset().filter(
        Q(enrichment_source__gt="")
        | Q(provider_enrichment_reference__gt="")
        | Q(enrichment_timestamp__isnull=False)
    )


def get_card_payment_method_details_by_enrichment_source(
    source: str,
) -> QuerySet:
    """Return details enriched by a specified provider or service."""
    return get_card_payment_method_details_queryset().filter(
        enrichment_source__iexact=source.strip()
    )


def get_card_payment_method_details_enriched_since(
    timestamp,
) -> QuerySet:
    """Return details enriched at or after the supplied timestamp."""
    return get_card_payment_method_details_queryset().filter(
        enrichment_timestamp__gte=timestamp
    )


def get_card_payment_method_details_created_between(
    start_datetime,
    end_datetime,
) -> QuerySet:
    """Return details created within an inclusive datetime range."""
    return get_card_payment_method_details_queryset().filter(
        created_at__gte=start_datetime,
        created_at__lte=end_datetime,
    )


def get_card_payment_method_details_updated_since(
    timestamp,
) -> QuerySet:
    """Return details updated at or after the supplied timestamp."""
    return get_card_payment_method_details_queryset().filter(
        updated_at__gte=timestamp
    )


def search_card_payment_method_details(
    search_term: str,
) -> QuerySet:
    """
    Search supplementary card details and their related card identifiers.

    The search covers product information, issuer segment, currency, region,
    wallet provider, enrichment source, and non-sensitive card references.
    """
    term = search_term.strip()

    if not term:
        return get_card_payment_method_details_queryset().none()

    return get_card_payment_method_details_queryset().filter(
        Q(card_product_name__icontains=term)
        | Q(card_product_code__icontains=term)
        | Q(card_level__icontains=term)
        | Q(issuer_segment__icontains=term)
        | Q(issuer_contact_phone__icontains=term)
        | Q(card_currency_code__icontains=term)
        | Q(card_region__icontains=term)
        | Q(three_ds_version__icontains=term)
        | Q(token_assurance_level__icontains=term)
        | Q(token_requestor_reference__icontains=term)
        | Q(digital_wallet_provider__icontains=term)
        | Q(provider_enrichment_reference__icontains=term)
        | Q(enrichment_source__icontains=term)
        | Q(card_payment_method__last_four__icontains=term)
        | Q(card_payment_method__first_six__icontains=term)
        | Q(card_payment_method__card_network__name__icontains=term)
        | Q(card_payment_method__card_network__display_name__icontains=term)
        | Q(card_payment_method__card_issuer__name__icontains=term)
    ).distinct()


def filter_card_payment_method_details(
    queryset: QuerySet | None = None,
    *,
    card_payment_method_id=None,
    card_network_id=None,
    card_issuer_id=None,
    card_level: str | None = None,
    card_product_code: str | None = None,
    currency_code: str | None = None,
    region: str | None = None,
    issuing_country_code: str | None = None,
    is_3ds_supported: bool | None = None,
    three_ds_version: str | None = None,
    supports_frictionless_authentication: bool | None = None,
    supports_challenge_authentication: bool | None = None,
    supports_recurring_transactions: bool | None = None,
    supports_installment_transactions: bool | None = None,
    supports_stored_credentials: bool | None = None,
    supports_account_updater: bool | None = None,
    supports_network_tokenization: bool | None = None,
    token_assurance_level: str | None = None,
    digital_wallet_provider: str | None = None,
    enrichment_source: str | None = None,
    has_enrichment_data: bool | None = None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
) -> QuerySet:
    """
    Apply optional filters to a card payment method details queryset.

    Only explicitly supplied filter values are applied. Boolean arguments
    distinguish between False and an omitted filter.
    """
    queryset = queryset if queryset is not None else (
        get_card_payment_method_details_queryset()
    )

    if card_payment_method_id is not None:
        queryset = queryset.filter(
            card_payment_method_id=card_payment_method_id
        )

    if card_network_id is not None:
        queryset = queryset.filter(
            card_payment_method__card_network_id=card_network_id
        )

    if card_issuer_id is not None:
        queryset = queryset.filter(
            card_payment_method__card_issuer_id=card_issuer_id
        )

    if card_level is not None:
        queryset = queryset.filter(card_level=card_level)

    if card_product_code is not None:
        queryset = queryset.filter(
            card_product_code__iexact=card_product_code.strip()
        )

    if currency_code is not None:
        queryset = queryset.filter(
            card_currency_code=currency_code.strip().upper()
        )

    if region is not None:
        queryset = queryset.filter(card_region__icontains=region.strip())

    if issuing_country_code is not None:
        queryset = queryset.filter(
            card_payment_method__issuing_country_code=(
                issuing_country_code.strip().upper()
            )
        )

    if is_3ds_supported is not None:
        queryset = queryset.filter(is_3ds_supported=is_3ds_supported)

    if three_ds_version is not None:
        queryset = queryset.filter(three_ds_version=three_ds_version)

    if supports_frictionless_authentication is not None:
        queryset = queryset.filter(
            supports_frictionless_authentication=(
                supports_frictionless_authentication
            )
        )

    if supports_challenge_authentication is not None:
        queryset = queryset.filter(
            supports_challenge_authentication=(
                supports_challenge_authentication
            )
        )

    if supports_recurring_transactions is not None:
        queryset = queryset.filter(
            supports_recurring_transactions=supports_recurring_transactions
        )

    if supports_installment_transactions is not None:
        queryset = queryset.filter(
            supports_installment_transactions=(
                supports_installment_transactions
            )
        )

    if supports_stored_credentials is not None:
        queryset = queryset.filter(
            supports_stored_credentials=supports_stored_credentials
        )

    if supports_account_updater is not None:
        queryset = queryset.filter(
            supports_account_updater=supports_account_updater
        )

    if supports_network_tokenization is not None:
        queryset = queryset.filter(
            supports_network_tokenization=supports_network_tokenization
        )

    if token_assurance_level is not None:
        queryset = queryset.filter(
            token_assurance_level=token_assurance_level
        )

    if digital_wallet_provider is not None:
        queryset = queryset.filter(
            digital_wallet_provider__iexact=digital_wallet_provider.strip()
        )

    if enrichment_source is not None:
        queryset = queryset.filter(
            enrichment_source__iexact=enrichment_source.strip()
        )

    if has_enrichment_data is True:
        queryset = queryset.filter(
            Q(enrichment_source__gt="")
            | Q(provider_enrichment_reference__gt="")
            | Q(enrichment_timestamp__isnull=False)
        )
    elif has_enrichment_data is False:
        queryset = queryset.filter(
            enrichment_source="",
            provider_enrichment_reference="",
            enrichment_timestamp__isnull=True,
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    return queryset.distinct()


def get_card_payment_method_details_count(
    queryset: QuerySet | None = None,
) -> int:
    """Return the number of matching card details records."""
    queryset = queryset if queryset is not None else (
        CardPaymentMethodDetails.objects.all()
    )
    return queryset.count()


def get_card_payment_method_details_by_card_levels() -> list[str]:
    """Return the supported card-level values."""
    return [
        value
        for value, _label in CardPaymentMethodDetails.CardLevel.choices
    ]


def get_card_payment_method_details_by_3ds_versions() -> list[str]:
    """Return the supported 3-D Secure protocol version values."""
    return [
        value
        for value, _label in CardPaymentMethodDetails.ThreeDSVersion.choices
    ]


def get_card_payment_method_details_by_token_assurance_levels() -> list[str]:
    """Return the supported token assurance level values."""
    return [
        value
        for value, _label in CardPaymentMethodDetails.TokenAssuranceLevel.choices
    ]


def get_card_payment_method_details_ordered_by_product_name() -> QuerySet:
    """Return card details ordered alphabetically by product name."""
    return get_card_payment_method_details_queryset().order_by(
        "card_product_name",
        "id",
    )


def get_card_payment_method_details_ordered_by_card_level() -> QuerySet:
    """Return card details ordered by card level and product name."""
    return get_card_payment_method_details_queryset().order_by(
        "card_level",
        "card_product_name",
        "id",
    )


def get_card_payment_method_details_ordered_by_enrichment_timestamp() -> QuerySet:
    """Return card details ordered by most recent enrichment timestamp."""
    return get_card_payment_method_details_queryset().order_by(
        "-enrichment_timestamp",
        "-created_at",
        "id",
    )