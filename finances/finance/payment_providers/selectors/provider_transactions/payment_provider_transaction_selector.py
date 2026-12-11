from datetime import datetime

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)


def get_payment_provider_transaction_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider transactions.

    Related provider, provider account, and status records are selected
    together to avoid additional queries when accessing transaction
    relationships and lifecycle properties.
    """
    return (
        PaymentProviderTransaction.objects.select_related(
            "provider",
            "provider__provider_type",
            "provider_account",
            "status",
        )
        .order_by("-created_at")
    )


def get_payment_provider_transaction_by_id(
    *,
    transaction_id,
) -> PaymentProviderTransaction | None:
    """Retrieve a transaction by its primary key."""
    if transaction_id is None:
        return None

    return get_payment_provider_transaction_queryset().filter(
        pk=transaction_id
    ).first()


def get_payment_provider_transaction_by_reference(
    *,
    reference: str,
) -> PaymentProviderTransaction | None:
    """Retrieve a transaction by its unique platform reference."""
    if not reference:
        return None

    return get_payment_provider_transaction_queryset().filter(
        reference=reference.strip()
    ).first()


def get_payment_provider_transaction_by_external_id(
    *,
    provider_id,
    external_transaction_id: str,
) -> PaymentProviderTransaction | None:
    """Retrieve a provider transaction by its external transaction ID."""
    if provider_id is None or not external_transaction_id:
        return None

    return get_payment_provider_transaction_queryset().filter(
        provider_id=provider_id,
        external_transaction_id=external_transaction_id.strip(),
    ).first()


def get_payment_provider_transaction_by_idempotency_key(
    *,
    provider_account_id,
    idempotency_key: str,
) -> PaymentProviderTransaction | None:
    """Retrieve a transaction using its provider-account idempotency key."""
    if provider_account_id is None or not idempotency_key:
        return None

    return get_payment_provider_transaction_queryset().filter(
        provider_account_id=provider_account_id,
        idempotency_key=idempotency_key.strip(),
    ).first()


def get_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    status_id=None,
    transaction_type: str | None = None,
    environment: str | None = None,
    currency: str | None = None,
    customer_reference: str | None = None,
    external_transaction_id: str | None = None,
    reference: str | None = None,
    is_terminal: bool | None = None,
    is_successful: bool | None = None,
    is_failed: bool | None = None,
    initiated_after: datetime | None = None,
    initiated_before: datetime | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    completed_after: datetime | None = None,
    completed_before: datetime | None = None,
    amount_min=None,
    amount_max=None,
    search: str | None = None,
) -> QuerySet:
    """
    Retrieve transactions using optional filters.

    Filters are combined with AND semantics. Search terms are matched
    against transaction identity, customer reference, descriptions, and
    provider response information.
    """
    queryset = get_payment_provider_transaction_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if status_id is not None:
        queryset = queryset.filter(status_id=status_id)

    if transaction_type:
        queryset = queryset.filter(transaction_type=transaction_type)

    if environment:
        queryset = queryset.filter(environment=environment)

    if currency:
        queryset = queryset.filter(currency=currency.strip().upper())

    if customer_reference:
        queryset = queryset.filter(
            customer_reference=customer_reference.strip()
        )

    if external_transaction_id:
        queryset = queryset.filter(
            external_transaction_id=external_transaction_id.strip()
        )

    if reference:
        queryset = queryset.filter(reference=reference.strip())

    if is_terminal is True:
        queryset = queryset.filter(status__is_terminal=True)
    elif is_terminal is False:
        queryset = queryset.filter(status__is_terminal=False)

    if is_successful is True:
        queryset = queryset.filter(status__is_success=True)
    elif is_successful is False:
        queryset = queryset.filter(status__is_success=False)

    if is_failed is True:
        queryset = queryset.filter(status__is_failure=True)
    elif is_failed is False:
        queryset = queryset.filter(status__is_failure=False)

    if initiated_after is not None:
        queryset = queryset.filter(initiated_at__gte=initiated_after)

    if initiated_before is not None:
        queryset = queryset.filter(initiated_at__lte=initiated_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    if amount_min is not None:
        queryset = queryset.filter(amount__gte=amount_min)

    if amount_max is not None:
        queryset = queryset.filter(amount__lte=amount_max)

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(reference__icontains=search_term)
                | Q(external_transaction_id__icontains=search_term)
                | Q(idempotency_key__icontains=search_term)
                | Q(customer_reference__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(payment_method__icontains=search_term)
                | Q(failure_code__icontains=search_term)
                | Q(failure_message__icontains=search_term)
                | Q(provider_response_code__icontains=search_term)
                | Q(provider_response_message__icontains=search_term)
            )

    return queryset.distinct()


def get_provider_transactions(
    *,
    provider_id,
    **filters,
) -> QuerySet:
    """Retrieve transactions belonging to a specific payment provider."""
    if provider_id is None:
        return get_payment_provider_transaction_queryset().none()

    return get_payment_provider_transactions(
        provider_id=provider_id,
        **filters,
    )


def get_provider_account_transactions(
    *,
    provider_account_id,
    **filters,
) -> QuerySet:
    """Retrieve transactions belonging to a specific provider account."""
    if provider_account_id is None:
        return get_payment_provider_transaction_queryset().none()

    return get_payment_provider_transactions(
        provider_account_id=provider_account_id,
        **filters,
    )


def get_payment_provider_transactions_by_status(
    *,
    status_id,
    provider_id=None,
) -> QuerySet:
    """Retrieve transactions assigned to a specific lifecycle status."""
    if status_id is None:
        return get_payment_provider_transaction_queryset().none()

    filters = {"status_id": status_id}

    if provider_id is not None:
        filters["provider_id"] = provider_id

    return get_payment_provider_transactions(**filters)


def get_pending_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    environment: str | None = None,
) -> QuerySet:
    """Retrieve transactions whose status represents pending processing."""
    filters = {
        "status__is_pending": True,
    }

    queryset = get_payment_provider_transaction_queryset().filter(
        status__category=PaymentProviderTransactionStatusCategory.PENDING
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset


def get_processing_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    environment: str | None = None,
) -> QuerySet:
    """Retrieve transactions currently being processed."""
    queryset = get_payment_provider_transaction_queryset().filter(
        status__category=PaymentProviderTransactionStatusCategory.PROCESSING
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset


def get_successful_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    completed_after: datetime | None = None,
    completed_before: datetime | None = None,
) -> QuerySet:
    """Retrieve successfully completed transactions."""
    queryset = get_payment_provider_transaction_queryset().filter(
        status__is_success=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if completed_after is not None:
        queryset = queryset.filter(completed_at__gte=completed_after)

    if completed_before is not None:
        queryset = queryset.filter(completed_at__lte=completed_before)

    return queryset


def get_failed_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    failed_after: datetime | None = None,
    failed_before: datetime | None = None,
) -> QuerySet:
    """Retrieve failed transactions."""
    queryset = get_payment_provider_transaction_queryset().filter(
        status__is_failure=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if failed_after is not None:
        queryset = queryset.filter(failed_at__gte=failed_after)

    if failed_before is not None:
        queryset = queryset.filter(failed_at__lte=failed_before)

    return queryset


def get_terminal_payment_provider_transactions(
    *,
    provider_id=None,
    provider_account_id=None,
    environment: str | None = None,
) -> QuerySet:
    """Retrieve transactions in any terminal lifecycle status."""
    queryset = get_payment_provider_transaction_queryset().filter(
        status__is_terminal=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset


def get_live_payment_provider_transactions(
    *,
    provider_id=None,
    status_id=None,
) -> QuerySet:
    """Retrieve transactions processed in a provider's live environment."""
    queryset = get_payment_provider_transaction_queryset().filter(
        environment=PaymentProviderTransaction.Environment.LIVE
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status_id is not None:
        queryset = queryset.filter(status_id=status_id)

    return queryset


def get_test_payment_provider_transactions(
    *,
    provider_id=None,
    status_id=None,
) -> QuerySet:
    """Retrieve transactions processed in a provider's test environment."""
    queryset = get_payment_provider_transaction_queryset().filter(
        environment=PaymentProviderTransaction.Environment.TEST
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if status_id is not None:
        queryset = queryset.filter(status_id=status_id)

    return queryset


def get_payment_provider_transactions_for_customer(
    *,
    customer_reference: str,
    provider_id=None,
) -> QuerySet:
    """Retrieve transactions associated with a customer reference."""
    if not customer_reference:
        return get_payment_provider_transaction_queryset().none()

    queryset = get_payment_provider_transaction_queryset().filter(
        customer_reference=customer_reference.strip()
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_recent_payment_provider_transactions(
    *,
    limit: int = 20,
    provider_id=None,
    provider_account_id=None,
) -> QuerySet:
    """Retrieve the most recently created transactions."""
    queryset = get_payment_provider_transaction_queryset()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if limit <= 0:
        return queryset.none()

    return queryset[:limit]


def get_payment_provider_transactions_in_date_range(
    *,
    start_date: datetime,
    end_date: datetime,
    provider_id=None,
    provider_account_id=None,
) -> QuerySet:
    """Retrieve transactions initiated within an inclusive date range."""
    if start_date is None or end_date is None or start_date > end_date:
        return get_payment_provider_transaction_queryset().none()

    queryset = get_payment_provider_transaction_queryset().filter(
        initiated_at__gte=start_date,
        initiated_at__lte=end_date,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    return queryset


def get_payment_provider_transaction_count(
    *,
    provider_id=None,
    provider_account_id=None,
    status_id=None,
    transaction_type: str | None = None,
    environment: str | None = None,
) -> int:
    """Count transactions matching the supplied filters."""
    queryset = PaymentProviderTransaction.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(provider_account_id=provider_account_id)

    if status_id is not None:
        queryset = queryset.filter(status_id=status_id)

    if transaction_type:
        queryset = queryset.filter(transaction_type=transaction_type)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.count()


def payment_provider_transaction_exists(
    *,
    reference: str | None = None,
    provider_id=None,
    external_transaction_id: str | None = None,
    provider_account_id=None,
    idempotency_key: str | None = None,
) -> bool:
    """Check whether a transaction matching the supplied identity exists."""
    queryset = PaymentProviderTransaction.objects.all()

    if reference:
        return queryset.filter(reference=reference.strip()).exists()

    if provider_id is not None and external_transaction_id:
        return queryset.filter(
            provider_id=provider_id,
            external_transaction_id=external_transaction_id.strip(),
        ).exists()

    if provider_account_id is not None and idempotency_key:
        return queryset.filter(
            provider_account_id=provider_account_id,
            idempotency_key=idempotency_key.strip(),
        ).exists()

    return False


def get_transactions_requiring_reconciliation(
    *,
    older_than: datetime | None = None,
    provider_id=None,
    environment: str | None = None,
) -> QuerySet:
    """
    Retrieve non-terminal transactions that may require reconciliation.

    By default, the cutoff is fifteen minutes before the current time.
    Transactions without a terminal status and initiated before the cutoff
    are returned.
    """
    cutoff = older_than or timezone.now() - timezone.timedelta(minutes=15)

    queryset = get_payment_provider_transaction_queryset().filter(
        status__is_terminal=False,
        initiated_at__lte=cutoff,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset


def get_payment_provider_transaction_queryset_for_update(
    *,
    transaction_id=None,
    reference: str | None = None,
) -> QuerySet:
    """
    Return a transaction queryset with row-level locking enabled.

    Intended for use inside an atomic transaction when a transaction must
    be read before a state-changing operation.
    """
    queryset = PaymentProviderTransaction.objects.select_for_update().select_related(
        "provider",
        "provider_account",
        "status",
    )

    if transaction_id is not None:
        queryset = queryset.filter(pk=transaction_id)

    if reference:
        queryset = queryset.filter(reference=reference.strip())

    return queryset


def get_payment_provider_transaction_for_update(
    *,
    transaction_id=None,
    reference: str | None = None,
) -> PaymentProviderTransaction | None:
    """Retrieve a transaction with row-level locking enabled."""
    if transaction_id is None and not reference:
        return None

    return get_payment_provider_transaction_queryset_for_update(
        transaction_id=transaction_id,
        reference=reference,
    ).first()