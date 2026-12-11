from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_reference import (
    PaymentProviderTransactionReference,
)


def get_payment_provider_transaction_references() -> QuerySet:
    """
    Return all transaction references with their commonly accessed relations
    loaded efficiently.
    """
    return PaymentProviderTransactionReference.objects.select_related(
        "transaction",
        "transaction__provider",
        "transaction__provider_account",
        "transaction__status",
    )


def get_payment_provider_transaction_reference_by_id(
    reference_id: UUID | str,
) -> PaymentProviderTransactionReference | None:
    """Retrieve a transaction reference by its primary key."""
    return get_payment_provider_transaction_references().filter(
        id=reference_id
    ).first()


def get_payment_provider_transaction_references_by_transaction(
    transaction_id: UUID | str,
) -> QuerySet:
    """Return all references associated with a transaction."""
    return get_payment_provider_transaction_references().filter(
        transaction_id=transaction_id
    )


def get_payment_provider_transaction_reference_by_transaction_and_value(
    transaction_id: UUID | str,
    value: str,
    reference_type: str | None = None,
) -> PaymentProviderTransactionReference | None:
    """
    Retrieve a reference by transaction and value, optionally restricting
    the lookup to a particular reference type.
    """
    queryset = get_payment_provider_transaction_references().filter(
        transaction_id=transaction_id,
        value=value,
    )

    if reference_type:
        queryset = queryset.filter(reference_type=reference_type)

    return queryset.first()


def get_payment_provider_transaction_references_by_value(
    value: str,
    reference_type: str | None = None,
) -> QuerySet:
    """Return references matching an exact reference value."""
    queryset = get_payment_provider_transaction_references().filter(
        value=value
    )

    if reference_type:
        queryset = queryset.filter(reference_type=reference_type)

    return queryset


def get_payment_provider_transaction_references_by_type(
    reference_type: str,
) -> QuerySet:
    """Return references belonging to a specific reference type."""
    return get_payment_provider_transaction_references().filter(
        reference_type=reference_type
    )


def get_primary_payment_provider_transaction_reference(
    transaction_id: UUID | str,
    reference_type: str,
) -> PaymentProviderTransactionReference | None:
    """Retrieve the primary reference for a transaction and reference type."""
    return get_payment_provider_transaction_references().filter(
        transaction_id=transaction_id,
        reference_type=reference_type,
        is_primary=True,
    ).first()


def get_primary_payment_provider_transaction_references(
    transaction_id: UUID | str | None = None,
) -> QuerySet:
    """Return primary references, optionally restricted to one transaction."""
    queryset = get_payment_provider_transaction_references().filter(
        is_primary=True
    )

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    return queryset


def get_non_primary_payment_provider_transaction_references(
    transaction_id: UUID | str | None = None,
) -> QuerySet:
    """Return non-primary references, optionally restricted to one transaction."""
    queryset = get_payment_provider_transaction_references().filter(
        is_primary=False
    )

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    return queryset


def get_payment_provider_transaction_references_by_source(
    source: str,
    case_insensitive: bool = False,
) -> QuerySet:
    """Return references supplied by a particular source."""
    lookup = "source__iexact" if case_insensitive else "source__exact"

    return get_payment_provider_transaction_references().filter(
        **{lookup: source}
    )


def get_payment_provider_transaction_references_by_provider(
    provider_id: UUID | str,
) -> QuerySet:
    """Return references belonging to transactions handled by a provider."""
    return get_payment_provider_transaction_references().filter(
        transaction__provider_id=provider_id
    )


def get_payment_provider_transaction_references_by_provider_account(
    provider_account_id: UUID | str,
) -> QuerySet:
    """Return references belonging to transactions using a provider account."""
    return get_payment_provider_transaction_references().filter(
        transaction__provider_account_id=provider_account_id
    )


def get_payment_provider_transaction_references_by_environment(
    environment: str,
) -> QuerySet:
    """Return references belonging to transactions in an environment."""
    return get_payment_provider_transaction_references().filter(
        transaction__environment=environment
    )


def get_payment_provider_transaction_references_by_status(
    status_id: UUID | str,
) -> QuerySet:
    """Return references belonging to transactions with a given status."""
    return get_payment_provider_transaction_references().filter(
        transaction__status_id=status_id
    )


def search_payment_provider_transaction_references(
    search_term: str,
) -> QuerySet:
    """
    Search transaction references by reference value, type, source,
    description, or related transaction identifiers.
    """
    search_term = (search_term or "").strip()

    queryset = get_payment_provider_transaction_references()

    if not search_term:
        return queryset.none()

    return queryset.filter(
        Q(value__icontains=search_term)
        | Q(reference_type__icontains=search_term)
        | Q(source__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(transaction__reference__icontains=search_term)
        | Q(transaction__external_transaction_id__icontains=search_term)
        | Q(transaction__idempotency_key__icontains=search_term)
        | Q(transaction__customer_reference__icontains=search_term)
    ).distinct()


def filter_payment_provider_transaction_references(
    *,
    transaction_id: UUID | str | None = None,
    reference_type: str | None = None,
    value: str | None = None,
    source: str | None = None,
    is_primary: bool | None = None,
    provider_id: UUID | str | None = None,
    provider_account_id: UUID | str | None = None,
    environment: str | None = None,
    status_id: UUID | str | None = None,
    created_after=None,
    created_before=None,
    search_term: str | None = None,
) -> QuerySet:
    """
    Apply supported filters to transaction references.

    Filters are combined, allowing callers to narrow results using multiple
    reference and related transaction attributes.
    """
    queryset = get_payment_provider_transaction_references()

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    if reference_type:
        queryset = queryset.filter(reference_type=reference_type)

    if value:
        queryset = queryset.filter(value__icontains=value.strip())

    if source:
        queryset = queryset.filter(source__icontains=source.strip())

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    if provider_id is not None:
        queryset = queryset.filter(transaction__provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(
            transaction__provider_account_id=provider_account_id
        )

    if environment:
        queryset = queryset.filter(transaction__environment=environment)

    if status_id is not None:
        queryset = queryset.filter(transaction__status_id=status_id)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if search_term:
        search_term = search_term.strip()

        if search_term:
            queryset = queryset.filter(
                Q(value__icontains=search_term)
                | Q(reference_type__icontains=search_term)
                | Q(source__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(transaction__reference__icontains=search_term)
                | Q(
                    transaction__external_transaction_id__icontains=search_term
                )
                | Q(transaction__idempotency_key__icontains=search_term)
                | Q(transaction__customer_reference__icontains=search_term)
            ).distinct()

    return queryset


def get_payment_provider_transaction_references_for_update(
    transaction_id: UUID | str | None = None,
) -> QuerySet:
    """
    Return transaction references with row-level locking enabled.

    When a transaction ID is supplied, only references belonging to that
    transaction are included.
    """
    queryset = get_payment_provider_transaction_references().select_for_update()

    if transaction_id is not None:
        queryset = queryset.filter(transaction_id=transaction_id)

    return queryset


def get_payment_provider_transaction_reference_by_id_for_update(
    reference_id: UUID | str,
) -> PaymentProviderTransactionReference | None:
    """Retrieve and lock a transaction reference by its primary key."""
    return get_payment_provider_transaction_references_for_update().filter(
        id=reference_id
    ).first()


def get_payment_provider_transaction_reference_by_transaction_and_value_for_update(
    transaction_id: UUID | str,
    value: str,
    reference_type: str | None = None,
) -> PaymentProviderTransactionReference | None:
    """Retrieve and lock a reference using its transaction and value."""
    queryset = get_payment_provider_transaction_references_for_update().filter(
        transaction_id=transaction_id,
        value=value,
    )

    if reference_type:
        queryset = queryset.filter(reference_type=reference_type)

    return queryset.first()