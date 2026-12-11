from __future__ import annotations

from datetime import datetime
from typing import Iterable
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)


def get_payment_link_integration_queryset() -> QuerySet[PaymentLinkIntegration]:
    """
    Return the base queryset for payment link integrations.

    The related payment link is selected to avoid additional database queries
    when accessing the integration's payment_link relationship.
    """
    return PaymentLinkIntegration.objects.select_related("payment_link")


def get_payment_link_integrations(
    *,
    payment_link_id: UUID | str | None = None,
    provider: str | None = None,
    integration_type: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    is_primary: bool | None = None,
    created_by_id: UUID | str | None = None,
    external_account_id: str | None = None,
    external_reference: str | None = None,
    has_external_account: bool | None = None,
    has_credentials_reference: bool | None = None,
    search: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    expires_before: datetime | None = None,
    expires_after: datetime | None = None,
    ordering: Iterable[str] | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """
    Retrieve payment link integrations using optional filters.

    Results are ordered by newest first unless an explicit ordering is
    supplied. The related payment link is loaded with each result.
    """
    queryset = get_payment_link_integration_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if provider is not None:
        queryset = queryset.filter(provider=provider)

    if integration_type is not None:
        queryset = queryset.filter(integration_type=integration_type)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    if created_by_id is not None:
        queryset = queryset.filter(created_by_id=created_by_id)

    if external_account_id is not None:
        queryset = queryset.filter(external_account_id=external_account_id)

    if external_reference is not None:
        queryset = queryset.filter(external_reference=external_reference)

    if has_external_account is True:
        queryset = queryset.exclude(external_account_id="")
    elif has_external_account is False:
        queryset = queryset.filter(external_account_id="")

    if has_credentials_reference is True:
        queryset = queryset.exclude(credentials_reference="")
    elif has_credentials_reference is False:
        queryset = queryset.filter(credentials_reference="")

    if search:
        queryset = queryset.filter(
            models_q_search(search)
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if expires_before is not None:
        queryset = queryset.filter(expires_at__lte=expires_before)

    if expires_after is not None:
        queryset = queryset.filter(expires_at__gte=expires_after)

    if ordering is not None:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_link_integration_by_id(
    integration_id: UUID | str,
) -> PaymentLinkIntegration | None:
    """
    Retrieve a payment link integration by its primary key.

    Returns None when no matching integration exists.
    """
    return get_payment_link_integration_queryset().filter(
        pk=integration_id
    ).first()


def get_payment_link_integration_by_id_or_raise(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """
    Retrieve a payment link integration by its primary key.

    Raises PaymentLinkIntegration.DoesNotExist when no matching record exists.
    """
    return get_payment_link_integration_queryset().get(pk=integration_id)


def get_payment_link_integrations_for_payment_link(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    integration_type: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    is_primary: bool | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations belonging to a specific payment link."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        integration_type=integration_type,
        status=status,
        is_enabled=is_enabled,
        is_primary=is_primary,
    )


def get_enabled_payment_link_integrations(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve enabled integrations belonging to a payment link."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        is_enabled=True,
    )


def get_active_payment_link_integrations(
    payment_link_id: UUID | str | None = None,
    *,
    provider: str | None = None,
    integration_type: str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """
    Retrieve integrations with active status that are enabled, unexpired,
    and not revoked.

    The expiration condition is evaluated against the current time in the
    database query rather than by evaluating each model instance.
    """
    now = timezone.now()

    queryset = get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        integration_type=integration_type,
        status=PaymentLinkIntegration.Status.ACTIVE,
        is_enabled=True,
    )

    return queryset.filter(
        revoked_at__isnull=True,
    ).filter(
        models_q_unexpired(now)
    )


def get_primary_payment_link_integration(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    active_only: bool = False,
) -> PaymentLinkIntegration | None:
    """Retrieve the primary integration for a payment link."""
    queryset = get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        is_primary=True,
    )

    if active_only:
        now = timezone.now()
        queryset = queryset.filter(
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            revoked_at__isnull=True,
        ).filter(
            models_q_unexpired(now)
        )

    return queryset.first()


def get_payment_link_integration_by_provider(
    payment_link_id: UUID | str,
    provider: str,
    *,
    external_account_id: str | None = None,
) -> PaymentLinkIntegration | None:
    """Retrieve an integration for a payment link and provider."""
    queryset = get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
    )

    if external_account_id is not None:
        queryset = queryset.filter(
            external_account_id=external_account_id
        )

    return queryset.first()


def get_payment_link_integration_by_external_reference(
    external_reference: str,
    *,
    provider: str | None = None,
) -> PaymentLinkIntegration | None:
    """Retrieve an integration using its provider-specific reference."""
    queryset = get_payment_link_integrations(
        external_reference=external_reference,
        provider=provider,
    )

    return queryset.first()


def get_payment_link_integration_by_external_account(
    payment_link_id: UUID | str,
    provider: str,
    external_account_id: str,
) -> PaymentLinkIntegration | None:
    """Retrieve an integration using its provider account identifier."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        external_account_id=external_account_id,
    ).first()


def get_pending_payment_link_integrations(
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations awaiting activation or verification."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        status=PaymentLinkIntegration.Status.PENDING,
    )


def get_failed_payment_link_integrations(
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations currently marked as failed."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        status=PaymentLinkIntegration.Status.FAILED,
    )


def get_revoked_payment_link_integrations(
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations marked as revoked."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        status=PaymentLinkIntegration.Status.REVOKED,
    )


def get_expired_payment_link_integrations(
    payment_link_id: UUID | str | None = None,
    *,
    provider: str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations whose expiration timestamp has passed."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        expires_before=timezone.now(),
    ).exclude(expires_at__isnull=True)


def get_expiring_payment_link_integrations(
    *,
    within: datetime,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations scheduled to expire by the supplied datetime."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        expires_after=timezone.now(),
        expires_before=within,
    ).exclude(expires_at__isnull=True)


def get_payment_link_integrations_with_recent_success(
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """
    Retrieve integrations whose latest success is at least as recent as
    their latest recorded failure.
    """
    from django.db.models import F, Q

    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
    ).filter(
        last_success_at__isnull=False,
    ).filter(
        Q(last_failure_at__isnull=True)
        | Q(last_success_at__gte=F("last_failure_at"))
    )


def get_payment_link_integrations_needing_verification(
    *,
    verified_before: datetime,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve enabled integrations that have not been verified recently."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        is_enabled=True,
    ).filter(
        Q(last_verified_at__isnull=True)
        | Q(last_verified_at__lt=verified_before)
    )


def get_payment_link_integrations_by_creator(
    created_by_id: UUID | str,
) -> QuerySet[PaymentLinkIntegration]:
    """Retrieve integrations configured by a specific user."""
    return get_payment_link_integrations(
        created_by_id=created_by_id,
    )


def get_payment_link_integration_count(
    *,
    payment_link_id: UUID | str | None = None,
    provider: str | None = None,
    integration_type: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
) -> int:
    """Return the number of integrations matching the supplied filters."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        integration_type=integration_type,
        status=status,
        is_enabled=is_enabled,
    ).count()


def payment_link_has_active_integration(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
) -> bool:
    """Check whether a payment link has at least one operational integration."""
    return get_active_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
    ).exists()


def payment_link_has_provider_integration(
    payment_link_id: UUID | str,
    provider: str,
) -> bool:
    """Check whether a payment link has an integration for a provider."""
    return get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
    ).exists()


def get_payment_link_integration_providers(
    payment_link_id: UUID | str,
) -> QuerySet:
    """Return distinct provider values configured for a payment link."""
    return (
        PaymentLinkIntegration.objects.filter(
            payment_link_id=payment_link_id
        )
        .order_by()
        .values_list("provider", flat=True)
        .distinct()
    )


def models_q_search(search: str):
    """Build a case-insensitive search condition for integration records."""
    from django.db.models import Q

    return (
        Q(name__icontains=search)
        | Q(external_account_id__icontains=search)
        | Q(external_reference__icontains=search)
        | Q(last_error__icontains=search)
    )


def models_q_unexpired(now: datetime):
    """Build a condition matching integrations without an expired timestamp."""
    from django.db.models import Q

    return Q(expires_at__isnull=True) | Q(expires_at__gt=now)