from __future__ import annotations

from datetime import datetime
from typing import Iterable
from uuid import UUID

from django.db.models import F, Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)


def get_payment_link_webhook_queryset() -> QuerySet[PaymentLinkWebhook]:
    """
    Return the base queryset for payment link webhooks.

    The related integration and payment link are selected to avoid additional
    database queries when accessing related objects.
    """
    return PaymentLinkWebhook.objects.select_related(
        "integration",
        "integration__payment_link",
    )


def get_payment_link_webhooks(
    *,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    provider: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    created_by_id: UUID | str | None = None,
    event_type: str | None = None,
    has_signing_secret_reference: bool | None = None,
    has_subscriptions: bool | None = None,
    endpoint_url: str | None = None,
    search: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    triggered_after: datetime | None = None,
    triggered_before: datetime | None = None,
    expires_after: datetime | None = None,
    expires_before: datetime | None = None,
    ordering: Iterable[str] | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve payment link webhooks using optional filters.

    Results use the model's default newest-first ordering unless an explicit
    ordering is supplied. Related integration and payment-link records are
    loaded with each result.
    """
    queryset = get_payment_link_webhook_queryset()

    if integration_id is not None:
        queryset = queryset.filter(integration_id=integration_id)

    if payment_link_id is not None:
        queryset = queryset.filter(
            integration__payment_link_id=payment_link_id
        )

    if provider is not None:
        queryset = queryset.filter(integration__provider=provider)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if created_by_id is not None:
        queryset = queryset.filter(created_by_id=created_by_id)

    if event_type is not None:
        queryset = queryset.filter(event_types__contains=[event_type])

    if has_signing_secret_reference is True:
        queryset = queryset.exclude(signing_secret_reference="")
    elif has_signing_secret_reference is False:
        queryset = queryset.filter(signing_secret_reference="")

    if has_subscriptions is True:
        queryset = queryset.exclude(event_types=[])
    elif has_subscriptions is False:
        queryset = queryset.filter(event_types=[])

    if endpoint_url is not None:
        queryset = queryset.filter(endpoint_url=endpoint_url)

    if search:
        queryset = queryset.filter(models_q_search(search))

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if triggered_after is not None:
        queryset = queryset.filter(last_triggered_at__gte=triggered_after)

    if triggered_before is not None:
        queryset = queryset.filter(last_triggered_at__lte=triggered_before)

    if expires_after is not None:
        queryset = queryset.filter(expires_at__gte=expires_after)

    if expires_before is not None:
        queryset = queryset.filter(expires_at__lte=expires_before)

    if ordering is not None:
        queryset = queryset.order_by(*ordering)

    return queryset


def get_payment_link_webhook_by_id(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook | None:
    """
    Retrieve a payment link webhook by its primary key.

    Returns None when no matching record exists.
    """
    return get_payment_link_webhook_queryset().filter(
        pk=webhook_id
    ).first()


def get_payment_link_webhook_by_id_or_raise(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook:
    """
    Retrieve a payment link webhook by its primary key.

    Raises PaymentLinkWebhook.DoesNotExist when no matching record exists.
    """
    return get_payment_link_webhook_queryset().get(pk=webhook_id)


def get_payment_link_webhooks_for_integration(
    integration_id: UUID | str,
    *,
    status: str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks belonging to a specific integration."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        status=status,
        is_enabled=is_enabled,
    )


def get_payment_link_webhooks_for_payment_link(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks belonging to integrations for a payment link."""
    return get_payment_link_webhooks(
        payment_link_id=payment_link_id,
        provider=provider,
        status=status,
        is_enabled=is_enabled,
    )


def get_enabled_payment_link_webhooks(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve enabled webhooks, optionally scoped to an integration."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        is_enabled=True,
    )


def get_active_payment_link_webhooks(
    integration_id: UUID | str | None = None,
    *,
    payment_link_id: UUID | str | None = None,
    provider: str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve operational webhooks.

    A webhook is operational when it is active, enabled, unexpired, and not
    revoked, and its associated integration is also active, enabled,
    unexpired, and not revoked.
    """
    now = timezone.now()

    return get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        provider=provider,
        status=PaymentLinkWebhook.Status.ACTIVE,
        is_enabled=True,
    ).filter(
        revoked_at__isnull=True,
        integration__status="active",
        integration__is_enabled=True,
        integration__revoked_at__isnull=True,
    ).filter(
        models_q_unexpired(now),
        models_q_integration_unexpired(now),
    )


def get_pending_payment_link_webhooks(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks awaiting activation."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        status=PaymentLinkWebhook.Status.PENDING,
    )


def get_failed_payment_link_webhooks(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks currently marked as failed."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        status=PaymentLinkWebhook.Status.FAILED,
    )


def get_revoked_payment_link_webhooks(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks marked as revoked."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        status=PaymentLinkWebhook.Status.REVOKED,
    )


def get_inactive_payment_link_webhooks(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks marked as inactive."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        status=PaymentLinkWebhook.Status.INACTIVE,
    )


def get_expired_payment_link_webhooks(
    integration_id: UUID | str | None = None,
    *,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks whose expiration timestamp has passed."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        expires_before=timezone.now(),
    ).exclude(expires_at__isnull=True)


def get_expiring_payment_link_webhooks(
    *,
    within: datetime,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks scheduled to expire by the supplied datetime."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        expires_after=timezone.now(),
        expires_before=within,
    ).exclude(expires_at__isnull=True)


def get_payment_link_webhooks_with_event(
    event_type: str,
    *,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve webhooks subscribed to an event.

    A webhook subscribed to the custom event type receives all event types,
    matching the model's subscribes_to() behavior.
    """
    queryset = get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
    ).filter(
        Q(event_types__contains=[event_type])
        | Q(event_types__contains=[PaymentLinkWebhook.EventType.CUSTOM])
    )

    if active_only:
        now = timezone.now()
        queryset = queryset.filter(
            status=PaymentLinkWebhook.Status.ACTIVE,
            is_enabled=True,
            revoked_at__isnull=True,
            integration__status="active",
            integration__is_enabled=True,
            integration__revoked_at__isnull=True,
        ).filter(
            models_q_unexpired(now),
            models_q_integration_unexpired(now),
        )

    return queryset


def get_payment_link_webhooks_with_subscriptions(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks configured with at least one event subscription."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        has_subscriptions=True,
    )


def get_payment_link_webhooks_without_subscriptions(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks that do not subscribe to any events."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        has_subscriptions=False,
    )


def get_payment_link_webhooks_with_signing_secret(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks with a configured signing-secret reference."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        has_signing_secret_reference=True,
    )


def get_payment_link_webhooks_without_signing_secret(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks without a signing-secret reference."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        has_signing_secret_reference=False,
    )


def get_payment_link_webhooks_with_recent_success(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve webhooks whose latest success is at least as recent as
    their latest recorded failure.
    """
    return get_payment_link_webhooks(
        integration_id=integration_id,
    ).filter(
        last_success_at__isnull=False,
    ).filter(
        Q(last_failure_at__isnull=True)
        | Q(last_success_at__gte=F("last_failure_at"))
    )


def get_payment_link_webhooks_with_recent_failure(
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve webhooks whose latest failure is more recent than their latest
    successful delivery, or which have never succeeded.
    """
    return get_payment_link_webhooks(
        integration_id=integration_id,
    ).filter(
        last_failure_at__isnull=False,
    ).filter(
        Q(last_success_at__isnull=True)
        | Q(last_failure_at__gt=F("last_success_at"))
    )


def get_payment_link_webhooks_needing_attention(
    *,
    integration_id: UUID | str | None = None,
    failure_threshold: int = 1,
) -> QuerySet[PaymentLinkWebhook]:
    """
    Retrieve enabled webhooks with at least the specified number of failures.

    Results are ordered by descending failure count, then most recently
    triggered.
    """
    return get_payment_link_webhooks(
        integration_id=integration_id,
        is_enabled=True,
    ).filter(
        failure_count__gte=failure_threshold,
    ).order_by(
        "-failure_count",
        "-last_triggered_at",
    )


def get_payment_link_webhooks_by_creator(
    created_by_id: UUID | str,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks configured by a specific user."""
    return get_payment_link_webhooks(
        created_by_id=created_by_id,
    )


def get_payment_link_webhooks_triggered_between(
    *,
    start: datetime,
    end: datetime,
    integration_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkWebhook]:
    """Retrieve webhooks whose last trigger occurred within a time range."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        triggered_after=start,
        triggered_before=end,
    )


def get_payment_link_webhook_count(
    *,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    provider: str | None = None,
) -> int:
    """Return the number of webhooks matching the supplied filters."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        status=status,
        is_enabled=is_enabled,
        provider=provider,
    ).count()


def payment_link_has_active_webhook(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    event_type: str | None = None,
) -> bool:
    """Check whether a payment link has at least one operational webhook."""
    queryset = get_active_payment_link_webhooks(
        payment_link_id=payment_link_id,
        provider=provider,
    )

    if event_type is not None:
        queryset = queryset.filter(
            Q(event_types__contains=[event_type])
            | Q(event_types__contains=[PaymentLinkWebhook.EventType.CUSTOM])
        )

    return queryset.exists()


def integration_has_active_webhook(
    integration_id: UUID | str,
    *,
    event_type: str | None = None,
) -> bool:
    """Check whether an integration has at least one operational webhook."""
    queryset = get_active_payment_link_webhooks(
        integration_id=integration_id,
    )

    if event_type is not None:
        queryset = queryset.filter(
            Q(event_types__contains=[event_type])
            | Q(event_types__contains=[PaymentLinkWebhook.EventType.CUSTOM])
        )

    return queryset.exists()


def get_payment_link_webhook_event_types(
    integration_id: UUID | str,
    *,
    active_only: bool = False,
) -> QuerySet:
    """
    Return distinct configured event subscription lists for an integration.

    JSON array values are not expanded here; this selector returns each
    distinct configured JSON subscription list.
    """
    queryset = get_payment_link_webhooks(
        integration_id=integration_id,
    )

    if active_only:
        queryset = get_active_payment_link_webhooks(
            integration_id=integration_id,
        )

    return queryset.order_by().values_list(
        "event_types",
        flat=True,
    ).distinct()


def get_payment_link_webhook_providers(
    payment_link_id: UUID | str,
) -> QuerySet:
    """Return distinct provider values with configured webhooks."""
    return (
        PaymentLinkWebhook.objects.filter(
            integration__payment_link_id=payment_link_id
        )
        .order_by()
        .values_list("integration__provider", flat=True)
        .distinct()
    )


def models_q_search(search: str) -> Q:
    """Build a case-insensitive search condition for webhook records."""
    return (
        Q(name__icontains=search)
        | Q(endpoint_url__icontains=search)
        | Q(last_error__icontains=search)
        | Q(signing_secret_reference__icontains=search)
    )


def models_q_unexpired(now: datetime) -> Q:
    """Build a condition matching webhooks without an expired timestamp."""
    return Q(expires_at__isnull=True) | Q(expires_at__gt=now)


def models_q_integration_unexpired(now: datetime) -> Q:
    """Build a condition matching integrations without an expired timestamp."""
    return (
        Q(integration__expires_at__isnull=True)
        | Q(integration__expires_at__gt=now)
    )