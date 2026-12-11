from django.db.models import Q

from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)


def get_card_verification_queryset(*, optimize=True):
    """
    Return the base CardVerification queryset.

    Related card payment method, canonical payment method, shared verification,
    and verified card network records are selected eagerly to reduce queries
    when accessing related attributes.
    """
    queryset = CardVerification.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "card_payment_method",
            "card_payment_method__payment_method",
            "card_payment_method__payment_method__payment_method_type",
            "card_payment_method__payment_method__payment_method_type__category",
            "card_payment_method__payment_method__provider",
            "card_payment_method__card_network",
            "card_payment_method__card_issuer",
            "payment_method_verification",
            "payment_method_verification__payment_method",
            "verified_card_network",
        )

    return queryset.order_by("-created_at", "id")


def get_card_verification_by_id(card_verification_id, *, optimize=True):
    """Return a card verification by its primary key, or None."""
    if card_verification_id is None:
        return None

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        pk=card_verification_id,
    ).first()


def get_card_verification_by_payment_method_verification_id(
    payment_method_verification_id,
    *,
    optimize=True,
):
    """Return the card verification associated with a shared verification."""
    if payment_method_verification_id is None:
        return None

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        payment_method_verification_id=payment_method_verification_id,
    ).first()


def get_card_verification_by_card_payment_method_id(
    card_payment_method_id,
    *,
    optimize=True,
):
    """Return the latest card verification for a card payment method."""
    if card_payment_method_id is None:
        return None

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        card_payment_method_id=card_payment_method_id,
    ).first()


def get_card_verifications_by_card_payment_method_id(
    card_payment_method_id,
    *,
    optimize=True,
):
    """Return all verifications belonging to a card payment method."""
    if card_payment_method_id is None:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        card_payment_method_id=card_payment_method_id,
    )


def get_card_verifications_by_payment_method_id(
    payment_method_id,
    *,
    optimize=True,
):
    """Return card verifications belonging to a canonical payment method."""
    if payment_method_id is None:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        card_payment_method__payment_method_id=payment_method_id,
    )


def get_card_verifications_by_payment_method_ids(
    payment_method_ids,
    *,
    optimize=True,
):
    """Return card verifications for the supplied canonical payment methods."""
    if not payment_method_ids:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        card_payment_method__payment_method_id__in=payment_method_ids,
    )


def get_card_verifications_by_network_id(
    card_network_id,
    *,
    optimize=True,
):
    """Return verifications for cards belonging to a specified network."""
    if card_network_id is None:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        card_payment_method__card_network_id=card_network_id,
    )


def get_card_verifications_by_verified_network_id(
    verified_card_network_id,
    *,
    optimize=True,
):
    """Return verifications reporting a specified verified card network."""
    if verified_card_network_id is None:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_card_network_id=verified_card_network_id,
    )


def filter_card_verifications(
    queryset=None,
    *,
    card_payment_method_id=None,
    payment_method_id=None,
    payment_method_verification_id=None,
    card_network_id=None,
    verified_card_network_id=None,
    verification_method=None,
    cardholder_name_match=None,
    card_number_match=None,
    expiry_match=None,
    billing_address_match=None,
    cvv_check_result=None,
    authentication_result=None,
    cardholder_match_score_min=None,
    cardholder_match_score_max=None,
    verified_last_four=None,
    verified_at_isnull=None,
    is_verified=None,
    is_authenticated=None,
    has_complete_match=None,
    optimize=True,
):
    """
    Apply optional exact-match and range filters to card verifications.

    Unspecified filters are ignored. A supplied queryset can be used to
    compose these filters with other selector operations.
    """
    if queryset is None:
        queryset = get_card_verification_queryset(
            optimize=optimize,
        )

    exact_filters = {
        "card_payment_method_id": card_payment_method_id,
        "card_payment_method__payment_method_id": payment_method_id,
        "payment_method_verification_id": payment_method_verification_id,
        "card_payment_method__card_network_id": card_network_id,
        "verified_card_network_id": verified_card_network_id,
        "verification_method": verification_method,
        "cardholder_name_match": cardholder_name_match,
        "card_number_match": card_number_match,
        "expiry_match": expiry_match,
        "billing_address_match": billing_address_match,
        "cvv_check_result": cvv_check_result,
        "authentication_result": authentication_result,
    }

    for field, value in exact_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    if cardholder_match_score_min is not None:
        queryset = queryset.filter(
            cardholder_match_score__gte=cardholder_match_score_min,
        )

    if cardholder_match_score_max is not None:
        queryset = queryset.filter(
            cardholder_match_score__lte=cardholder_match_score_max,
        )

    if verified_last_four is not None:
        queryset = queryset.filter(
            verified_last_four=verified_last_four.strip(),
        )

    if verified_at_isnull is not None:
        queryset = queryset.filter(
            verified_at__isnull=verified_at_isnull,
        )

    if is_verified is True:
        queryset = get_verified_card_verifications(
            queryset=queryset,
        )
    elif is_verified is False:
        queryset = get_unverified_card_verifications(
            queryset=queryset,
        )

    if is_authenticated is True:
        queryset = queryset.filter(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )
    elif is_authenticated is False:
        queryset = queryset.exclude(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )

    if has_complete_match is True:
        queryset = queryset.filter(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )
    elif has_complete_match is False:
        queryset = queryset.exclude(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )

    return queryset


def get_card_verifications_by_verification_method(
    verification_method,
    *,
    optimize=True,
):
    """Return verifications performed using the specified method."""
    if not verification_method:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verification_method=verification_method,
    )


def get_card_verifications_by_authentication_result(
    authentication_result,
    *,
    optimize=True,
):
    """Return verifications with the specified authentication outcome."""
    if not authentication_result:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        authentication_result=authentication_result,
    )


def get_authenticated_card_verifications(*, optimize=True):
    """Return verifications with successful cardholder authentication."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        authentication_result=CardVerification.AuthenticationResult.AUTHENTICATED,
    )


def get_unauthenticated_card_verifications(*, optimize=True):
    """Return verifications without successful cardholder authentication."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).exclude(
        authentication_result=CardVerification.AuthenticationResult.AUTHENTICATED,
    )


def get_card_verifications_by_match_result(
    match_result,
    *,
    field="cardholder_name_match",
    optimize=True,
):
    """
    Return verifications matching a result for a supported comparison field.

    Supported fields are cardholder_name_match, card_number_match,
    expiry_match, billing_address_match, and cvv_check_result.
    """
    supported_fields = {
        "cardholder_name_match",
        "card_number_match",
        "expiry_match",
        "billing_address_match",
        "cvv_check_result",
    }

    if field not in supported_fields or not match_result:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        **{field: match_result},
    )


def get_card_verifications_with_complete_match(*, optimize=True):
    """Return verifications where both cardholder and card number match."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        cardholder_name_match=CardVerification.MatchResult.MATCH,
        card_number_match=CardVerification.MatchResult.MATCH,
    )


def get_card_verifications_without_complete_match(*, optimize=True):
    """Return verifications where either required comparison does not match."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).exclude(
        cardholder_name_match=CardVerification.MatchResult.MATCH,
        card_number_match=CardVerification.MatchResult.MATCH,
    )


def get_card_verifications_by_cardholder_match_score(
    *,
    minimum=None,
    maximum=None,
    optimize=True,
):
    """Return verifications whose optional match score is within a range."""
    queryset = get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        cardholder_match_score__isnull=False,
    )

    if minimum is not None:
        queryset = queryset.filter(
            cardholder_match_score__gte=minimum,
        )

    if maximum is not None:
        queryset = queryset.filter(
            cardholder_match_score__lte=maximum,
        )

    return queryset


def get_card_verifications_with_match_score(*, optimize=True):
    """Return verifications with a recorded cardholder comparison score."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        cardholder_match_score__isnull=False,
    )


def get_card_verifications_without_match_score(*, optimize=True):
    """Return verifications without a cardholder comparison score."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        cardholder_match_score__isnull=True,
    )


def get_verified_card_verifications(queryset=None, *, optimize=True):
    """
    Return card verifications whose shared lifecycle and card checks succeeded.

    This mirrors the CardVerification.is_verified property.
    """
    if queryset is None:
        queryset = get_card_verification_queryset(
            optimize=optimize,
        )

    return queryset.filter(
        payment_method_verification__status="VERIFIED",
        verified_at__isnull=False,
        cardholder_name_match=CardVerification.MatchResult.MATCH,
        card_number_match=CardVerification.MatchResult.MATCH,
    )


def get_unverified_card_verifications(queryset=None, *, optimize=True):
    """Return card verifications that do not satisfy all success conditions."""
    if queryset is None:
        queryset = get_card_verification_queryset(
            optimize=optimize,
        )

    return queryset.exclude(
        payment_method_verification__status="VERIFIED",
        verified_at__isnull=False,
        cardholder_name_match=CardVerification.MatchResult.MATCH,
        card_number_match=CardVerification.MatchResult.MATCH,
    )


def get_card_verifications_with_verified_at(*, optimize=True):
    """Return records with a card-specific verification timestamp."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_at__isnull=False,
    )


def get_card_verifications_without_verified_at(*, optimize=True):
    """Return records without a card-specific verification timestamp."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_at__isnull=True,
    )


def get_card_verifications_by_shared_verification_status(
    status,
    *,
    optimize=True,
):
    """Return card verifications matching their shared lifecycle status."""
    if not status:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        payment_method_verification__status=status,
    )


def get_card_verifications_by_shared_verification_type(
    verification_type,
    *,
    optimize=True,
):
    """Return card verifications matching their shared verification type."""
    if not verification_type:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        payment_method_verification__verification_type=verification_type,
    )


def get_card_verifications_by_provider_reference(
    provider_reference,
    *,
    optimize=True,
):
    """Return verifications by an exact shared or card-specific reference."""
    if not provider_reference or not provider_reference.strip():
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    term = provider_reference.strip()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        Q(payment_method_verification__provider_reference=term)
        | Q(payment_method_verification__verification_reference=term)
        | Q(authentication_reference=term)
        | Q(evidence_reference=term)
    ).distinct()


def get_card_verifications_by_verified_last_four(
    last_four,
    *,
    optimize=True,
):
    """Return verifications matching the exact verified last four digits."""
    if not last_four or not last_four.strip():
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_last_four=last_four.strip(),
    )


def search_card_verifications(search_term, *, optimize=True):
    """
    Search safe card verification metadata and related display fields.

    Search excludes full card numbers, CVV/CVC values, PINs, authentication
    secrets, and provider credentials.
    """
    if not search_term or not search_term.strip():
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    term = search_term.strip()

    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        Q(provider_response_code__icontains=term)
        | Q(provider_response_message__icontains=term)
        | Q(authentication_reference__icontains=term)
        | Q(evidence_reference__icontains=term)
        | Q(verified_cardholder_name__icontains=term)
        | Q(verified_last_four__icontains=term)
        | Q(card_payment_method__cardholder_name__icontains=term)
        | Q(card_payment_method__last_four__icontains=term)
        | Q(card_payment_method__card_network__name__icontains=term)
        | Q(card_payment_method__card_network__display_name__icontains=term)
        | Q(verified_card_network__name__icontains=term)
        | Q(verified_card_network__display_name__icontains=term)
        | Q(card_payment_method__payment_method__display_name__icontains=term)
        | Q(card_payment_method__payment_method__nickname__icontains=term)
        | Q(
            payment_method_verification__provider_reference__icontains=term
        )
        | Q(
            payment_method_verification__verification_reference__icontains=term
        )
    ).distinct()


def get_card_verifications_with_verified_network(*, optimize=True):
    """Return verifications where a verified card network was identified."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_card_network__isnull=False,
    )


def get_card_verifications_without_verified_network(*, optimize=True):
    """Return verifications without a separately confirmed card network."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).filter(
        verified_card_network__isnull=True,
    )


def get_latest_card_verifications(limit=10, *, optimize=True):
    """Return the most recently created card verification records."""
    limit = max(0, limit)

    if limit == 0:
        return get_card_verification_queryset(
            optimize=optimize,
        ).none()

    return get_card_verification_queryset(
        optimize=optimize,
    ).order_by(
        "-created_at",
        "-pk",
    )[:limit]


def get_ordered_card_verifications(
    *,
    ordering=("-created_at", "id"),
    optimize=True,
):
    """Return card verifications using the requested ordering."""
    return get_card_verification_queryset(
        optimize=optimize,
    ).order_by(*ordering)


def card_verification_exists(
    *,
    card_verification_id=None,
    card_payment_method_id=None,
    payment_method_verification_id=None,
    authentication_reference=None,
    evidence_reference=None,
):
    """Check whether a card verification matches any supplied identifier."""
    filters = Q()
    has_filter = False

    if card_verification_id is not None:
        filters |= Q(pk=card_verification_id)
        has_filter = True

    if card_payment_method_id is not None:
        filters |= Q(card_payment_method_id=card_payment_method_id)
        has_filter = True

    if payment_method_verification_id is not None:
        filters |= Q(
            payment_method_verification_id=payment_method_verification_id
        )
        has_filter = True

    if authentication_reference and authentication_reference.strip():
        filters |= Q(
            authentication_reference=authentication_reference.strip()
        )
        has_filter = True

    if evidence_reference and evidence_reference.strip():
        filters |= Q(
            evidence_reference=evidence_reference.strip()
        )
        has_filter = True

    if not has_filter:
        return False

    return CardVerification.objects.filter(filters).exists()


def get_card_verifications_queryset_for_card_payment_methods(
    card_payment_method_queryset,
    *,
    optimize=True,
):
    """
    Restrict verifications to a supplied card payment method queryset.

    This supports composing card verification selectors with higher-level
    card payment method selectors without materializing IDs in application
    memory.
    """
    queryset = get_card_verification_queryset(
        optimize=optimize,
    )

    return queryset.filter(
        card_payment_method__in=card_payment_method_queryset,
    )


def get_card_verifications_queryset_for_payment_methods(
    payment_method_queryset,
    *,
    optimize=True,
):
    """
    Restrict verifications to a supplied canonical payment method queryset.
    """
    queryset = get_card_verification_queryset(
        optimize=optimize,
    )

    return queryset.filter(
        card_payment_method__payment_method__in=payment_method_queryset,
    )