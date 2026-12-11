from django.db.models import Count, Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)


SubAccount = PaymentProviderSubAccount


def get_payment_provider_sub_account_queryset(
    *,
    with_relations=True,
    ordering=None,
):
    """
    Return the base queryset for payment provider sub-accounts.

    Related provider-account and audit-user records are loaded eagerly by
    default to avoid unnecessary database queries during serialization.
    """
    queryset = SubAccount.objects.all()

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


def get_payment_provider_sub_account_by_id(
    sub_account_id,
    *,
    with_relations=True,
):
    """Retrieve a sub-account by primary key or raise DoesNotExist."""
    return get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).get(pk=sub_account_id)


def get_payment_provider_sub_account_by_id_or_none(
    sub_account_id,
    *,
    with_relations=True,
):
    """Retrieve a sub-account by primary key or return None."""
    return get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(pk=sub_account_id).first()


def get_payment_provider_sub_account_by_reference(
    *,
    payment_provider_account,
    reference,
    with_relations=True,
):
    """Retrieve a sub-account by its parent-scoped reference."""
    return get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).get(
        payment_provider_account=payment_provider_account,
        reference=reference,
    )


def get_payment_provider_sub_account_by_external_id(
    *,
    payment_provider_account=None,
    external_sub_account_id,
    with_relations=True,
):
    """Retrieve a sub-account by its provider-assigned external identifier."""
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        external_sub_account_id=external_sub_account_id,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    return queryset.get()


def get_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider_account_id=None,
    payment_provider=None,
    payment_provider_id=None,
    status=None,
    is_active=None,
    with_relations=True,
):
    """Return sub-accounts matching the supplied relationship and state filters."""
    queryset = get_payment_provider_sub_account_queryset(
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

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_provider_sub_accounts_for_provider_account(
    payment_provider_account,
    *,
    status=None,
    is_active=None,
    with_relations=True,
):
    """Return sub-accounts belonging to a specific provider account."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        status=status,
        is_active=is_active,
        with_relations=with_relations,
    )


def get_payment_provider_sub_accounts_for_provider(
    payment_provider,
    *,
    status=None,
    is_active=None,
    with_relations=True,
):
    """Return sub-accounts managed by a specific payment provider."""
    return get_payment_provider_sub_accounts(
        payment_provider=payment_provider,
        status=status,
        is_active=is_active,
        with_relations=with_relations,
    )


def get_active_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """
    Return operationally active sub-accounts.

    A sub-account is included only when its own active flag and status are
    active and its parent provider account is also operationally active.
    """
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        status=SubAccount.Status.ACTIVE,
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

    return queryset


def get_inactive_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    with_relations=True,
):
    """Return sub-accounts whose operational active flag is false."""
    queryset = get_payment_provider_sub_account_queryset(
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


def get_pending_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return sub-accounts awaiting initial processing."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=SubAccount.Status.PENDING,
        with_relations=with_relations,
    )


def get_suspended_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return suspended sub-accounts."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=SubAccount.Status.SUSPENDED,
        with_relations=with_relations,
    )


def get_rejected_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return rejected sub-accounts."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=SubAccount.Status.REJECTED,
        with_relations=with_relations,
    )


def get_disconnected_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return sub-accounts disconnected from provider operations."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=SubAccount.Status.DISCONNECTED,
        with_relations=with_relations,
    )


def get_payment_provider_sub_accounts_with_connection_errors(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return sub-accounts with a recorded connection error."""
    queryset = get_payment_provider_sub_account_queryset(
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


def search_payment_provider_sub_accounts(
    search_term,
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    is_active=None,
    with_relations=True,
):
    """
    Search sub-account names, references, external identifiers, and errors.

    Search is case-insensitive and returns distinct records.
    """
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    )

    if search_term:
        search_term = str(search_term).strip()

        if search_term:
            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(reference__icontains=search_term)
                | Q(external_sub_account_id__icontains=search_term)
                | Q(connection_error__icontains=search_term)
                | Q(payment_provider_account__account_name__icontains=search_term)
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

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.distinct()


def filter_payment_provider_sub_accounts(
    queryset=None,
    *,
    payment_provider_account=None,
    payment_provider_account_id=None,
    payment_provider=None,
    payment_provider_id=None,
    statuses=None,
    is_active=None,
    search_term=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    status_changed_after=None,
    status_changed_before=None,
    with_connection_errors=None,
):
    """
    Apply composable filters to a sub-account queryset.

    The supplied queryset is preserved as the starting point, allowing
    callers to compose these filters with additional query conditions.
    """
    if queryset is None:
        queryset = get_payment_provider_sub_account_queryset()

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
        if isinstance(statuses, str):
            statuses = [statuses]

        queryset = queryset.filter(status__in=statuses)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if search_term:
        search_term = str(search_term).strip()

        if search_term:
            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(reference__icontains=search_term)
                | Q(external_sub_account_id__icontains=search_term)
                | Q(connection_error__icontains=search_term)
                | Q(payment_provider_account__account_name__icontains=search_term)
            )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if status_changed_after is not None:
        queryset = queryset.filter(
            last_status_changed_at__gte=status_changed_after,
        )

    if status_changed_before is not None:
        queryset = queryset.filter(
            last_status_changed_at__lte=status_changed_before,
        )

    if with_connection_errors is True:
        queryset = queryset.exclude(connection_error="")
    elif with_connection_errors is False:
        queryset = queryset.filter(connection_error="")

    return queryset.distinct()


def get_payment_provider_sub_accounts_by_status(
    status,
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """Return sub-accounts matching a lifecycle status."""
    return get_payment_provider_sub_accounts(
        payment_provider_account=payment_provider_account,
        payment_provider=payment_provider,
        status=status,
        with_relations=with_relations,
    )


def get_payment_provider_sub_accounts_by_external_id(
    external_sub_account_id,
    *,
    payment_provider_account=None,
    with_relations=True,
):
    """Return sub-accounts matching an external identifier."""
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        external_sub_account_id=external_sub_account_id,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    return queryset


def get_recently_created_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
    with_relations=True,
):
    """Return recently created sub-accounts, newest first."""
    queryset = get_payment_provider_sub_account_queryset(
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


def get_recently_status_changed_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    limit=None,
    with_relations=True,
):
    """Return sub-accounts with the most recent lifecycle changes first."""
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        last_status_changed_at__isnull=False,
    ).order_by(
        "-last_status_changed_at",
        "-pk",
    )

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


def payment_provider_sub_account_exists(
    *,
    payment_provider_account=None,
    reference=None,
    external_sub_account_id=None,
    exclude_id=None,
):
    """Check whether a sub-account exists for the supplied identity."""
    queryset = SubAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    identity_filter = Q()

    if reference:
        identity_filter |= Q(reference=reference)

    if external_sub_account_id:
        identity_filter |= Q(
            external_sub_account_id=external_sub_account_id,
        )

    if not identity_filter:
        return False

    return queryset.filter(identity_filter).exists()


def payment_provider_sub_account_reference_exists(
    *,
    payment_provider_account,
    reference,
    exclude_id=None,
):
    """Check reference uniqueness within a parent provider account."""
    queryset = SubAccount.objects.filter(
        payment_provider_account=payment_provider_account,
        reference=reference,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def payment_provider_sub_account_external_id_exists(
    *,
    payment_provider_account,
    external_sub_account_id,
    exclude_id=None,
):
    """Check external identifier uniqueness within a parent provider account."""
    if not external_sub_account_id:
        return False

    queryset = SubAccount.objects.filter(
        payment_provider_account=payment_provider_account,
        external_sub_account_id=external_sub_account_id,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def count_payment_provider_sub_accounts(
    *,
    payment_provider_account=None,
    payment_provider=None,
    status=None,
    is_active=None,
):
    """Count sub-accounts matching the supplied filters."""
    queryset = SubAccount.objects.all()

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

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.count()


def count_payment_provider_sub_accounts_by_status(
    *,
    payment_provider_account=None,
    payment_provider=None,
):
    """Return sub-account counts grouped by lifecycle status."""
    queryset = SubAccount.objects.all()

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return {
        item["status"]: item["count"]
        for item in queryset.values("status").annotate(
            count=Count("pk"),
        )
    }


def get_payment_provider_sub_account_count_by_parent(
    payment_provider_account,
):
    """Return the number of sub-accounts belonging to a provider account."""
    return SubAccount.objects.filter(
        payment_provider_account=payment_provider_account,
    ).count()


def get_payment_provider_sub_account_counts_by_parent(
    *,
    payment_provider=None,
):
    """Return sub-account counts grouped by parent provider account ID."""
    queryset = SubAccount.objects.all()

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return {
        item["payment_provider_account_id"]: item["count"]
        for item in queryset.values(
            "payment_provider_account_id",
        ).annotate(
            count=Count("pk"),
        )
    }


def get_payment_provider_sub_account_queryset_for_export(
    *,
    payment_provider_account=None,
    payment_provider=None,
    statuses=None,
    with_connection_errors=None,
):
    """
    Return an optimized lazy queryset suitable for sub-account exports.

    The export queryset includes parent provider-account and provider
    information, along with creator and updater references.
    """
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=True,
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    if statuses is not None:
        if isinstance(statuses, str):
            statuses = [statuses]

        queryset = queryset.filter(status__in=statuses)

    if with_connection_errors is True:
        queryset = queryset.exclude(connection_error="")
    elif with_connection_errors is False:
        queryset = queryset.filter(connection_error="")

    return queryset.order_by(
        "payment_provider_account__account_name",
        "name",
    )


def get_payment_provider_sub_account_queryset_for_update():
    """Return a queryset configured to lock sub-account rows for updates."""
    return SubAccount.objects.select_for_update().select_related(
        "payment_provider_account",
        "payment_provider_account__payment_provider",
    )


def get_payment_provider_sub_accounts_with_inactive_parent(
    *,
    payment_provider=None,
    with_relations=True,
):
    """
    Return sub-accounts whose parent provider account is not operational.

    This includes sub-accounts with an active local flag whose parent
    provider account is suspended, inactive, or otherwise unavailable.
    """
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        Q(payment_provider_account__status__ne="active")
        | Q(payment_provider_account__is_active=False)
    )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset


def get_payment_provider_sub_accounts_for_reconciliation(
    *,
    payment_provider_account=None,
    payment_provider=None,
    with_relations=True,
):
    """
    Return sub-accounts with lifecycle or connection states requiring review.

    Includes suspended, rejected, disconnected, and error-bearing records.
    """
    queryset = get_payment_provider_sub_account_queryset(
        with_relations=with_relations,
    ).filter(
        Q(
            status__in=[
                SubAccount.Status.SUSPENDED,
                SubAccount.Status.REJECTED,
                SubAccount.Status.DISCONNECTED,
            ],
        )
        | ~Q(connection_error="")
    )

    if payment_provider_account is not None:
        queryset = queryset.filter(
            payment_provider_account=payment_provider_account,
        )

    if payment_provider is not None:
        queryset = queryset.filter(
            payment_provider_account__payment_provider=payment_provider,
        )

    return queryset.distinct()