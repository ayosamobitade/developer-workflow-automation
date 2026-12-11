from django.db.models import F, Q

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)


def get_payment_method_queryset():
    """
    Return the base payment method queryset with commonly accessed
    relationships selected to avoid unnecessary database queries.
    """
    return PaymentMethod.objects.select_related(
        "payment_method_type",
        "payment_method_type__category",
        "provider",
    )


def get_payment_method_by_id(payment_method_id):
    """
    Retrieve a payment method by its primary key.

    Returns None when no matching payment method exists.
    """
    return get_payment_method_queryset().filter(
        pk=payment_method_id
    ).first()


def get_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
    status=None,
    verification_status=None,
    is_active=None,
    is_verified=None,
    is_reusable=None,
):
    """
    Retrieve payment methods using optional classification, provider,
    status, verification, and availability filters.

    Unspecified filters are not applied.
    """
    queryset = get_payment_method_queryset()

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id
        )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if category_id is not None:
        queryset = queryset.filter(
            payment_method_type__category_id=category_id
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if verification_status is not None:
        queryset = queryset.filter(
            verification_status=verification_status
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    if is_reusable is not None:
        queryset = queryset.filter(is_reusable=is_reusable)

    return queryset


def get_payment_method_by_masked_identifier(masked_identifier):
    """
    Retrieve the first payment method matching an exact masked identifier.

    Returns None when no matching payment method exists.
    """
    return get_payment_method_queryset().filter(
        masked_identifier=masked_identifier
    ).first()


def get_payment_methods_by_status(status):
    """
    Retrieve payment methods having the supplied status.
    """
    return get_payment_methods(status=status)


def get_pending_payment_methods():
    """
    Retrieve payment methods awaiting activation or further processing.
    """
    return get_payment_methods(status=PaymentMethod.Status.PENDING)


def get_active_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods with ACTIVE status and is_active=True.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        status=PaymentMethod.Status.ACTIVE,
        is_active=True,
    )


def get_inactive_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods whose active flag is False.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        is_active=False,
    )


def get_available_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods eligible for payment operations.

    Availability requires an active status, an active flag, and a
    verification status of NOT_REQUIRED or VERIFIED.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        status=PaymentMethod.Status.ACTIVE,
        is_active=True,
    ).filter(
        verification_status__in=[
            PaymentMethod.VerificationStatus.NOT_REQUIRED,
            PaymentMethod.VerificationStatus.VERIFIED,
        ]
    )


def get_verified_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods whose verification flag is True.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        is_verified=True,
        verification_status=PaymentMethod.VerificationStatus.VERIFIED,
    )


def get_unverified_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods whose verification flag is False.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        is_verified=False,
    )


def get_reusable_payment_methods(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
):
    """
    Retrieve payment methods that support reuse and are currently
    available for eligible payment operations.
    """
    return get_available_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
    ).filter(is_reusable=True)


def get_payment_methods_by_type(payment_method_type_id):
    """
    Retrieve all payment methods associated with a payment method type.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id
    )


def get_payment_methods_by_provider(provider_id):
    """
    Retrieve all payment methods associated with a provider.
    """
    return get_payment_methods(provider_id=provider_id)


def get_payment_methods_by_category(category_id):
    """
    Retrieve all payment methods whose payment method type belongs
    to the supplied category.
    """
    return get_payment_methods(category_id=category_id)


def get_payment_methods_by_verification_status(verification_status):
    """
    Retrieve payment methods with the supplied verification status.
    """
    return get_payment_methods(
        verification_status=verification_status
    )


def get_payment_methods_last_used():
    """
    Retrieve payment methods ordered by most recent use.

    Records that have never been used are placed after records with
    a last-used timestamp.
    """
    return get_payment_method_queryset().order_by(
        F("last_used_at").desc(nulls_last=True),
        "-created_at",
    )


def get_recently_used_payment_methods(*, limit=10):
    """
    Retrieve the most recently used payment methods.

    A non-positive limit returns an empty queryset.
    """
    queryset = get_payment_methods_last_used().filter(
        last_used_at__isnull=False
    )

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def search_payment_methods(
    search_term,
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
    status=None,
    verification_status=None,
    is_active=None,
    is_verified=None,
    is_reusable=None,
):
    """
    Search payment methods by display name, nickname, description,
    masked identifier, payment method type, and provider details.

    Optional filters can be combined with the search term.
    """
    queryset = get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        status=status,
        verification_status=verification_status,
        is_active=is_active,
        is_verified=is_verified,
        is_reusable=is_reusable,
    )

    if not search_term:
        return queryset

    search_query = (
        Q(display_name__icontains=search_term)
        | Q(nickname__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(masked_identifier__icontains=search_term)
        | Q(payment_method_type__name__icontains=search_term)
        | Q(payment_method_type__display_name__icontains=search_term)
        | Q(payment_method_type__code__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(provider__display_name__icontains=search_term)
        | Q(provider__code__icontains=search_term)
    )

    return queryset.filter(search_query)


def get_payment_method_count(
    *,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
    status=None,
    verification_status=None,
    is_active=None,
    is_verified=None,
    is_reusable=None,
):
    """
    Count payment methods matching the supplied optional filters.
    """
    return get_payment_methods(
        payment_method_type_id=payment_method_type_id,
        provider_id=provider_id,
        category_id=category_id,
        status=status,
        verification_status=verification_status,
        is_active=is_active,
        is_verified=is_verified,
        is_reusable=is_reusable,
    ).count()


def payment_method_exists(
    *,
    payment_method_id=None,
    payment_method_type_id=None,
    provider_id=None,
    category_id=None,
    status=None,
    verification_status=None,
    is_active=None,
    is_verified=None,
    is_reusable=None,
    masked_identifier=None,
):
    """
    Check whether a payment method exists matching the supplied criteria.

    All provided criteria are combined with AND semantics. At least one
    criterion must be supplied.
    """
    filters = {}

    if payment_method_id is not None:
        filters["pk"] = payment_method_id

    if payment_method_type_id is not None:
        filters["payment_method_type_id"] = payment_method_type_id

    if provider_id is not None:
        filters["provider_id"] = provider_id

    if category_id is not None:
        filters["payment_method_type__category_id"] = category_id

    if status is not None:
        filters["status"] = status

    if verification_status is not None:
        filters["verification_status"] = verification_status

    if is_active is not None:
        filters["is_active"] = is_active

    if is_verified is not None:
        filters["is_verified"] = is_verified

    if is_reusable is not None:
        filters["is_reusable"] = is_reusable

    if masked_identifier is not None:
        filters["masked_identifier"] = masked_identifier

    if not filters:
        raise ValueError(
            "At least one filter criterion must be supplied."
        )

    return PaymentMethod.objects.filter(**filters).exists()