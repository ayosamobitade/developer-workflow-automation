from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)


def get_payment_provider_accounts(
    *,
    organization=None,
    organization_id=None,
    payment_provider=None,
    payment_provider_id=None,
    status=None,
    environment=None,
    is_active=None,
    is_default=None,
    created_by=None,
    created_by_id=None,
    updated_by=None,
    updated_by_id=None,
    account_reference=None,
    external_account_id=None,
    account_name=None,
    verified_from=None,
    verified_to=None,
    last_connected_from=None,
    last_connected_to=None,
    created_from=None,
    created_to=None,
    updated_from=None,
    updated_to=None,
    search=None,
    queryset=None,
):
    """
    Return payment provider accounts matching the supplied filters.

    Related organization, provider, and audit-user records are selected
    eagerly to avoid additional queries when account details are accessed.
    """
    accounts = queryset if queryset is not None else PaymentProviderAccount.objects.all()

    accounts = accounts.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    )

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if organization_id is not None:
        accounts = accounts.filter(organization_id=organization_id)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    if payment_provider_id is not None:
        accounts = accounts.filter(payment_provider_id=payment_provider_id)

    if status is not None:
        if isinstance(status, (list, tuple, set)):
            accounts = accounts.filter(status__in=status)
        else:
            accounts = accounts.filter(status=status)

    if environment is not None:
        if isinstance(environment, (list, tuple, set)):
            accounts = accounts.filter(environment__in=environment)
        else:
            accounts = accounts.filter(environment=environment)

    if is_active is not None:
        accounts = accounts.filter(is_active=is_active)

    if is_default is not None:
        accounts = accounts.filter(is_default=is_default)

    if created_by is not None:
        accounts = accounts.filter(created_by=created_by)

    if created_by_id is not None:
        accounts = accounts.filter(created_by_id=created_by_id)

    if updated_by is not None:
        accounts = accounts.filter(updated_by=updated_by)

    if updated_by_id is not None:
        accounts = accounts.filter(updated_by_id=updated_by_id)

    if account_reference is not None:
        accounts = accounts.filter(
            account_reference__iexact=account_reference.strip()
        )

    if external_account_id is not None:
        accounts = accounts.filter(
            external_account_id__iexact=external_account_id.strip()
        )

    if account_name is not None:
        accounts = accounts.filter(account_name__icontains=account_name.strip())

    if verified_from is not None:
        accounts = accounts.filter(verified_at__gte=verified_from)

    if verified_to is not None:
        accounts = accounts.filter(verified_at__lte=verified_to)

    if last_connected_from is not None:
        accounts = accounts.filter(last_connected_at__gte=last_connected_from)

    if last_connected_to is not None:
        accounts = accounts.filter(last_connected_at__lte=last_connected_to)

    if created_from is not None:
        accounts = accounts.filter(created_at__gte=created_from)

    if created_to is not None:
        accounts = accounts.filter(created_at__lte=created_to)

    if updated_from is not None:
        accounts = accounts.filter(updated_at__gte=updated_from)

    if updated_to is not None:
        accounts = accounts.filter(updated_at__lte=updated_to)

    if search:
        search_term = search.strip()

        if search_term:
            accounts = accounts.filter(
                Q(account_name__icontains=search_term)
                | Q(account_reference__icontains=search_term)
                | Q(external_account_id__icontains=search_term)
                | Q(connection_error__icontains=search_term)
                | Q(organization__name__icontains=search_term)
                | Q(payment_provider__name__icontains=search_term)
            )

    return accounts.distinct()


def get_payment_provider_account_by_id_or_raise(account_id):
    """
    Retrieve a payment provider account by its primary key.

    Raises PaymentProviderAccount.DoesNotExist when no matching account exists.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .get(pk=account_id)
    )


def get_payment_provider_account_for_organization(
    organization,
    account_id,
):
    """
    Retrieve an account belonging to the specified organization.

    Returns None when the account does not belong to the organization
    or does not exist.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            organization=organization,
            pk=account_id,
        )
        .first()
    )


def get_payment_provider_account_for_provider(
    payment_provider,
    account_id,
):
    """
    Retrieve an account associated with the specified payment provider.

    Returns None when the account is not associated with the provider
    or does not exist.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            payment_provider=payment_provider,
            pk=account_id,
        )
        .first()
    )


def get_payment_provider_accounts_for_organization(
    organization,
    *,
    status=None,
    environment=None,
    is_active=None,
    is_default=None,
):
    """Return accounts owned by an organization."""
    return get_payment_provider_accounts(
        organization=organization,
        status=status,
        environment=environment,
        is_active=is_active,
        is_default=is_default,
    )


def get_payment_provider_accounts_for_provider(
    payment_provider,
    *,
    organization=None,
    status=None,
    environment=None,
    is_active=None,
    is_default=None,
):
    """Return accounts associated with a payment provider."""
    return get_payment_provider_accounts(
        payment_provider=payment_provider,
        organization=organization,
        status=status,
        environment=environment,
        is_active=is_active,
        is_default=is_default,
    )


def get_active_payment_provider_accounts(
    *,
    organization=None,
    organization_id=None,
    payment_provider=None,
    payment_provider_id=None,
    environment=None,
):
    """Return operationally active payment provider accounts."""
    return get_payment_provider_accounts(
        organization=organization,
        organization_id=organization_id,
        payment_provider=payment_provider,
        payment_provider_id=payment_provider_id,
        environment=environment,
        status=PaymentProviderAccount.Status.ACTIVE,
        is_active=True,
    )


def get_default_payment_provider_account(
    organization,
    payment_provider,
    *,
    environment=PaymentProviderAccount.Environment.TEST,
):
    """
    Return the default account for an organization, provider, and environment.

    Returns None if no default account is configured.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            organization=organization,
            payment_provider=payment_provider,
            environment=environment,
            is_default=True,
            is_active=True,
            status=PaymentProviderAccount.Status.ACTIVE,
        )
        .first()
    )


def get_default_payment_provider_account_for_organization(
    organization,
    *,
    environment=PaymentProviderAccount.Environment.TEST,
):
    """
    Return the default account for an organization and environment.

    Returns None if no default account is configured.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            organization=organization,
            environment=environment,
            is_default=True,
            is_active=True,
            status=PaymentProviderAccount.Status.ACTIVE,
        )
        .first()
    )


def get_latest_payment_provider_account(
    *,
    organization=None,
    payment_provider=None,
    environment=None,
    status=None,
):
    """Return the most recently created matching provider account."""
    accounts = PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    )

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    if environment is not None:
        accounts = accounts.filter(environment=environment)

    if status is not None:
        accounts = accounts.filter(status=status)

    return accounts.order_by("-created_at", "-pk").first()


def get_payment_provider_account_by_reference(
    *,
    organization,
    payment_provider,
    account_reference,
):
    """
    Retrieve an account using its organization-scoped provider reference.

    Returns None if no matching account exists.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            organization=organization,
            payment_provider=payment_provider,
            account_reference__iexact=account_reference.strip(),
        )
        .first()
    )


def get_payment_provider_account_by_external_id(
    *,
    payment_provider,
    external_account_id,
):
    """
    Retrieve an account using its external provider-assigned identifier.

    Returns None if no matching account exists.
    """
    return (
        PaymentProviderAccount.objects.select_related(
            "organization",
            "payment_provider",
            "created_by",
            "updated_by",
        )
        .filter(
            payment_provider=payment_provider,
            external_account_id__iexact=external_account_id.strip(),
        )
        .exclude(external_account_id="")
        .first()
    )


def get_payment_provider_accounts_requiring_attention(
    *,
    organization=None,
    payment_provider=None,
):
    """
    Return accounts that are pending review or have a non-operational status.
    """
    accounts = PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    ).filter(
        Q(
            status__in=[
                PaymentProviderAccount.Status.PENDING,
                PaymentProviderAccount.Status.UNDER_REVIEW,
                PaymentProviderAccount.Status.SUSPENDED,
                PaymentProviderAccount.Status.REJECTED,
                PaymentProviderAccount.Status.DISCONNECTED,
            ]
        )
        | Q(is_active=False)
    )

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    return accounts.distinct()


def get_payment_provider_accounts_with_connection_errors(
    *,
    organization=None,
    payment_provider=None,
):
    """Return accounts with a recorded connection error."""
    accounts = PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    ).exclude(connection_error="")

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    return accounts


def get_payment_provider_accounts_connected_since(
    timestamp,
    *,
    organization=None,
    payment_provider=None,
):
    """Return accounts connected on or after the supplied timestamp."""
    accounts = PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    ).filter(last_connected_at__gte=timestamp)

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    return accounts


def get_payment_provider_accounts_with_recent_transactions(
    timestamp=None,
    *,
    organization=None,
    payment_provider=None,
):
    """
    Return accounts with successful transactions on or after a timestamp.

    If no timestamp is supplied, the current time is used, resulting in
    accounts with a successful transaction timestamp at or after now.
    """
    timestamp = timestamp or timezone.now()

    accounts = PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    ).filter(last_successful_transaction_at__gte=timestamp)

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    return accounts


def get_payment_provider_account_queryset():
    """
    Return the base optimized queryset for payment provider accounts.

    This can be used by callers that need to compose additional filters.
    """
    return PaymentProviderAccount.objects.select_related(
        "organization",
        "payment_provider",
        "created_by",
        "updated_by",
    )


def get_payment_provider_account_count(
    *,
    organization=None,
    payment_provider=None,
    status=None,
    environment=None,
    is_active=None,
):
    """Return the count of accounts matching the supplied filters."""
    accounts = PaymentProviderAccount.objects.all()

    if organization is not None:
        accounts = accounts.filter(organization=organization)

    if payment_provider is not None:
        accounts = accounts.filter(payment_provider=payment_provider)

    if status is not None:
        accounts = accounts.filter(status=status)

    if environment is not None:
        accounts = accounts.filter(environment=environment)

    if is_active is not None:
        accounts = accounts.filter(is_active=is_active)

    return accounts.count()