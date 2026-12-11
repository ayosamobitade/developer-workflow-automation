from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)


def get_payment_provider_merchant_account_queryset(
    *,
    with_relations=True,
    ordering=None,
):
    """
    Return the base merchant-account queryset.

    Related provider-account, provider, and audit-user records are loaded
    eagerly by default to avoid unnecessary database queries.
    """
    queryset = PaymentProviderMerchantAccount.objects.all()

    if with_relations:
        queryset = queryset.select_related(
            "payment_provider_account",
            "payment_provider_account__payment_provider",
            "created_by",
            "updated_by",
        )

    if ordering is not None:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_provider_merchant_account_by_id(
    merchant_account_id,
    *,
    with_relations=True,
):
    """Retrieve a merchant account by its primary key."""
    return get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).get(pk=merchant_account_id)


def get_payment_provider_merchant_account_by_id_or_none(
    merchant_account_id,
    *,
    with_relations=True,
):
    """Retrieve a merchant account by primary key or return None."""
    return get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(pk=merchant_account_id).first()


def get_payment_provider_merchant_account_by_reference(
    *,
    payment_provider_account,
    reference,
    with_relations=True,
):
    """Retrieve a merchant account by its reference within a parent account."""
    return get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).get(
        payment_provider_account=payment_provider_account,
        reference=reference,
    )


def get_payment_provider_merchant_account_by_external_id(
    *,
    payment_provider_account=None,
    external_merchant_id,
    with_relations=True,
):
    """
    Retrieve a merchant account by its provider-assigned merchant ID.

    When a parent account is supplied, the lookup is scoped to that account.
    """
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        external_merchant_id=external_merchant_id,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    return queryset.get()


def get_payment_provider_merchant_account_by_registration_number(
    *,
    registration_number,
    payment_provider_account=None,
    registered_country=None,
    with_relations=True,
):
    """Retrieve a merchant account by its business registration number."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        registration_number=registration_number,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset.first()


def get_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider_account_id=None,
    payment_provider=None,
    payment_provider_id=None,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
    with_relations=True,
):
    """
    Return merchant accounts matching the supplied filters.

    The result is a lazy QuerySet and can be further filtered or ordered.
    """
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider_account_id is not None:
        queryset = queryset.filter(
            payment_provider_account_id=payment_provider_account_id,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider_id=payment_provider_id,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if merchant_type is not None:
        queryset = queryset.filter(merchant_type=merchant_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset


def get_payment_provider_merchant_accounts_for_provider_account(
    payment_provider_account,
    *,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
    with_relations=True,
):
    """Return merchant accounts belonging to a specific provider account."""
    return get_payment_provider_merchant_accounts(
        payment_provider_account=payment_provider_account,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
        with_relations=with_relations,
    )


def get_payment_provider_merchant_accounts_for_provider(
    payment_provider,
    *,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
    with_relations=True,
):
    """Return merchant accounts managed by a specific payment provider."""
    return get_payment_provider_merchant_accounts(
        payment_provider=payment_provider,
        status=status,
        merchant_type=merchant_type,
        is_active=is_active,
        registered_country=registered_country,
        with_relations=with_relations,
    )


def get_active_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    registered_country=None,
    with_relations=True,
):
    """Return merchant accounts currently enabled for provider operations."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        status=PaymentProviderMerchantAccount.Status.ACTIVE,
        is_active=True,
        payment_provider_account__status="active",
        payment_provider_account__is_active=True,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset


def get_inactive_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    with_relations=True,
):
    """Return merchant accounts that are not operationally active."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(is_active=False)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset


def get_pending_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts awaiting initial processing."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=PaymentProviderMerchantAccount.Status.PENDING)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_merchant_accounts_under_review(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts currently under provider review."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=PaymentProviderMerchantAccount.Status.UNDER_REVIEW)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_verified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    registered_country=None,
    with_relations=True,
):
    """Return merchant accounts that have completed provider verification."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        status=PaymentProviderMerchantAccount.Status.VERIFIED,
        verified_at__isnull=False,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset


def get_unverified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts without a verification timestamp."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(verified_at__isnull=True)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_suspended_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return suspended merchant accounts."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=PaymentProviderMerchantAccount.Status.SUSPENDED)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_rejected_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return rejected merchant accounts."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=PaymentProviderMerchantAccount.Status.REJECTED)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_disconnected_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts disconnected from provider operations."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=PaymentProviderMerchantAccount.Status.DISCONNECTED)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_payment_provider_merchant_accounts_with_connection_errors(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts with a recorded connection error."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).exclude(connection_error="")

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def search_payment_provider_merchant_accounts(
    search_term,
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
    with_relations=True,
):
    """
    Search merchant accounts across identity, registration, and contact
    fields.

    The search is case-insensitive and returns a lazy QuerySet.
    """
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    )

    if not search_term or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    queryset = queryset.filter(
        Q(name__icontains=search_term)
        | Q(display_name__icontains=search_term)
        | Q(reference__icontains=search_term)
        | Q(external_merchant_id__icontains=search_term)
        | Q(registration_number__icontains=search_term)
        | Q(tax_identification_number__icontains=search_term)
        | Q(contact_name__icontains=search_term)
        | Q(contact_email__icontains=search_term)
        | Q(contact_phone__icontains=search_term)
        | Q(website_url__icontains=search_term)
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if merchant_type is not None:
        queryset = queryset.filter(merchant_type=merchant_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset.distinct()


def filter_payment_provider_merchant_accounts(
    queryset=None,
    *,
    payment_provider_account=None,
    payment_provider_account_id=None,
    payment_provider=None,
    payment_provider_id=None,
    statuses=None,
    merchant_types=None,
    is_active=None,
    registered_country=None,
    search_term=None,
    created_after=None,
    created_before=None,
    verified_after=None,
    verified_before=None,
    with_connection_errors=None,
):
    """
    Apply composable filters to a merchant-account queryset.

    This function performs retrieval filtering only. It does not implement
    lifecycle transitions or business-rule enforcement.
    """
    if queryset is None:
        queryset = get_payment_provider_merchant_account_queryset()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider_account_id is not None:
        queryset = queryset.filter(
            payment_provider_account_id=payment_provider_account_id,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider_id=payment_provider_id,
        )

    if statuses is not None:
        statuses = list(statuses)

        if statuses:
            queryset = queryset.filter(status__in=statuses)
        else:
            return queryset.none()

    if merchant_types is not None:
        merchant_types = list(merchant_types)

        if merchant_types:
            queryset = queryset.filter(merchant_type__in=merchant_types)
        else:
            return queryset.none()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    if search_term is not None:
        if not search_term.strip():
            return queryset.none()

        search_term = search_term.strip()

        queryset = queryset.filter(
            Q(name__icontains=search_term)
            | Q(display_name__icontains=search_term)
            | Q(reference__icontains=search_term)
            | Q(external_merchant_id__icontains=search_term)
            | Q(registration_number__icontains=search_term)
            | Q(contact_name__icontains=search_term)
            | Q(contact_email__icontains=search_term)
            | Q(contact_phone__icontains=search_term)
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if verified_after is not None:
        queryset = queryset.filter(verified_at__gte=verified_after)

    if verified_before is not None:
        queryset = queryset.filter(verified_at__lte=verified_before)

    if with_connection_errors is True:
        queryset = queryset.exclude(connection_error="")

    elif with_connection_errors is False:
        queryset = queryset.filter(connection_error="")

    return queryset.distinct()


def get_payment_provider_merchant_accounts_by_status(
    status,
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts matching a specific lifecycle status."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(status=status)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_payment_provider_merchant_accounts_by_type(
    merchant_type,
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts matching a specific merchant type."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(merchant_type=merchant_type)

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_payment_provider_merchant_accounts_by_country(
    registered_country,
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return merchant accounts registered in a specific country."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        registered_country=registered_country.strip().upper(),
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_recently_created_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
    with_relations=True,
):
    """Return the most recently created merchant accounts."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).order_by("-created_at", "-pk")

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset


def get_recently_verified_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
    with_relations=True,
):
    """Return verified merchant accounts ordered by verification time."""
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=with_relations,
    ).filter(
        verified_at__isnull=False,
    ).order_by("-verified_at", "-pk")

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset


def payment_provider_merchant_account_exists(
    *,
    payment_provider_account=None,
    reference=None,
    external_merchant_id=None,
    exclude_id=None,
):
    """
    Check whether a merchant account exists for the supplied identity.

    Identity checks are scoped to the parent provider account.
    """
    queryset = PaymentProviderMerchantAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if reference is not None:
        queryset = queryset.filter(reference=reference)

    if external_merchant_id is not None:
        queryset = queryset.filter(
            external_merchant_id=external_merchant_id,
        )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def payment_provider_merchant_account_reference_exists(
    *,
    payment_provider_account,
    reference,
    exclude_id=None,
):
    """Check reference uniqueness within a parent provider account."""
    queryset = PaymentProviderMerchantAccount.objects.filter(
        payment_provider_account=payment_provider_account,
        reference=reference,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def payment_provider_merchant_account_external_id_exists(
    *,
    payment_provider_account,
    external_merchant_id,
    exclude_id=None,
):
    """Check provider-assigned merchant ID uniqueness within a parent account."""
    if not external_merchant_id:
        return False

    queryset = PaymentProviderMerchantAccount.objects.filter(
        payment_provider_account=payment_provider_account,
        external_merchant_id=external_merchant_id,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def count_payment_provider_merchant_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    merchant_type=None,
    is_active=None,
    registered_country=None,
):
    """Count merchant accounts matching the supplied filters."""
    queryset = PaymentProviderMerchantAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if merchant_type is not None:
        queryset = queryset.filter(merchant_type=merchant_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset.count()


def count_payment_provider_merchant_accounts_by_status(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """Return merchant-account counts grouped by lifecycle status."""
    from django.db.models import Count

    queryset = PaymentProviderMerchantAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset.values("status").annotate(
        total=Count("pk"),
    ).order_by("status")


def count_payment_provider_merchant_accounts_by_type(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """Return merchant-account counts grouped by merchant type."""
    from django.db.models import Count

    queryset = PaymentProviderMerchantAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset.values("merchant_type").annotate(
        total=Count("pk"),
    ).order_by("merchant_type")


def get_payment_provider_merchant_account_count_by_parent(
    payment_provider_account,
):
    """Return the number of merchant accounts belonging to a parent account."""
    return PaymentProviderMerchantAccount.objects.filter(
        payment_provider_account=payment_provider_account,
    ).count()


def get_payment_provider_merchant_account_queryset_for_export(
    *,
    payment_provider_account=None,
    payment_provider=None,
    statuses=None,
    registered_country=None,
):
    """
    Return merchant accounts with the relations needed for export workflows.

    The queryset remains lazy so callers can stream or paginate results.
    """
    queryset = get_payment_provider_merchant_account_queryset(
        with_relations=True,
    ).order_by("name", "created_at", "pk")

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if statuses is not None:
        statuses = list(statuses)

        if statuses:
            queryset = queryset.filter(status__in=statuses)
        else:
            return queryset.none()

    if registered_country is not None:
        queryset = queryset.filter(
            registered_country=registered_country.strip().upper(),
        )

    return queryset


def get_payment_provider_merchant_account_queryset_for_update():
    """
    Return a queryset suitable for locking merchant-account rows.

    Callers must evaluate this queryset inside a transaction.atomic() block.
    """
    return (
        PaymentProviderMerchantAccount.objects
        .select_related(
            "payment_provider_account",
            "payment_provider_account__payment_provider",
        )
        .select_for_update()
    )