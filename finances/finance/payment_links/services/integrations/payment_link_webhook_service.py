from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)
from core.finance.payment_links.selectors.integrations.payment_link_webhook_selector import (
    get_active_payment_link_webhooks,
    get_enabled_payment_link_webhooks,
    get_expired_payment_link_webhooks,
    get_expiring_payment_link_webhooks,
    get_failed_payment_link_webhooks,
    get_inactive_payment_link_webhooks,
    get_payment_link_webhook_by_id,
    get_payment_link_webhook_by_id_or_raise,
    get_payment_link_webhook_count,
    get_payment_link_webhook_event_types,
    get_payment_link_webhook_providers,
    get_payment_link_webhooks,
    get_payment_link_webhooks_by_creator,
    get_payment_link_webhooks_for_integration,
    get_payment_link_webhooks_for_payment_link,
    get_payment_link_webhooks_needing_attention,
    get_payment_link_webhooks_triggered_between,
    get_payment_link_webhooks_with_event,
    get_payment_link_webhooks_with_recent_failure,
    get_payment_link_webhooks_with_recent_success,
    get_payment_link_webhooks_with_signing_secret,
    get_payment_link_webhooks_with_subscriptions,
    get_payment_link_webhooks_without_signing_secret,
    get_payment_link_webhooks_without_subscriptions,
    get_pending_payment_link_webhooks,
    get_revoked_payment_link_webhooks,
    integration_has_active_webhook,
    payment_link_has_active_webhook,
)


class PaymentLinkWebhookServiceError(Exception):
    """Base exception for payment link webhook service operations."""


class PaymentLinkWebhookConfigurationError(PaymentLinkWebhookServiceError):
    """Raised when webhook configuration is invalid."""


class PaymentLinkWebhookStateError(PaymentLinkWebhookServiceError):
    """Raised when an operation is incompatible with the webhook state."""


def _validate_webhook(webhook: PaymentLinkWebhook) -> PaymentLinkWebhook:
    """Validate a webhook instance before persisting configuration changes."""
    try:
        webhook.full_clean()
    except ValidationError as exc:
        raise PaymentLinkWebhookConfigurationError(
            "The payment link webhook configuration is invalid."
        ) from exc

    return webhook


def _get_locked_webhook(webhook_id: UUID | str) -> PaymentLinkWebhook:
    """Retrieve and lock a webhook for a state-changing operation."""
    try:
        return (
            PaymentLinkWebhook.objects.select_for_update()
            .select_related("integration", "integration__payment_link")
            .get(pk=webhook_id)
        )
    except PaymentLinkWebhook.DoesNotExist:
        raise


@transaction.atomic
def create_payment_link_webhook(
    *,
    integration,
    name: str,
    endpoint_url: str,
    event_types: list[str] | None = None,
    is_enabled: bool = True,
    signing_secret_reference: str = "",
    headers: dict[str, Any] | None = None,
    timeout_seconds: int = 10,
    max_retries: int = 5,
    retry_interval_seconds: int = 60,
    expires_at: datetime | None = None,
    created_by_id: UUID | str | None = None,
    metadata: dict[str, Any] | None = None,
    activate: bool = False,
) -> PaymentLinkWebhook:
    """
    Create a webhook endpoint for a payment link integration.

    The signing secret itself must never be supplied or persisted here.
    Only a reference to a secret held by secure external storage is accepted.
    """
    webhook = PaymentLinkWebhook(
        integration=integration,
        name=name,
        endpoint_url=endpoint_url,
        event_types=list(event_types or []),
        is_enabled=is_enabled,
        signing_secret_reference=signing_secret_reference,
        headers=dict(headers or {}),
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        retry_interval_seconds=retry_interval_seconds,
        expires_at=expires_at,
        created_by_id=created_by_id,
        metadata=dict(metadata or {}),
    )

    if activate:
        webhook.activate(save=False)

    _validate_webhook(webhook)
    webhook.save()

    return webhook


@transaction.atomic
def update_payment_link_webhook(
    webhook_id: UUID | str,
    *,
    name: str | None = None,
    endpoint_url: str | None = None,
    event_types: list[str] | None = None,
    signing_secret_reference: str | None = None,
    headers: dict[str, Any] | None = None,
    timeout_seconds: int | None = None,
    max_retries: int | None = None,
    retry_interval_seconds: int | None = None,
    expires_at: datetime | None = None,
    update_expires_at: bool = False,
    metadata: dict[str, Any] | None = None,
) -> PaymentLinkWebhook:
    """
    Update a webhook's configurable properties.

    Lifecycle state, delivery statistics, and integration ownership are
    intentionally managed through dedicated operations.
    """
    webhook = _get_locked_webhook(webhook_id)

    if webhook.is_revoked:
        raise PaymentLinkWebhookStateError(
            "A revoked webhook cannot be reconfigured."
        )

    updates = {
        "name": name,
        "endpoint_url": endpoint_url,
        "event_types": event_types,
        "signing_secret_reference": signing_secret_reference,
        "headers": headers,
        "timeout_seconds": timeout_seconds,
        "max_retries": max_retries,
        "retry_interval_seconds": retry_interval_seconds,
        "metadata": metadata,
    }

    for field, value in updates.items():
        if value is not None:
            if field in {"event_types"}:
                value = list(value)
            elif field in {"headers", "metadata"}:
                value = dict(value)

            setattr(webhook, field, value)

    if update_expires_at:
        webhook.expires_at = expires_at

    _validate_webhook(webhook)
    webhook.save()

    return webhook


@transaction.atomic
def activate_payment_link_webhook(
    webhook_id: UUID | str,
    *,
    activated_at: datetime | None = None,
) -> PaymentLinkWebhook:
    """Activate a webhook and clear any previous revocation timestamp."""
    webhook = _get_locked_webhook(webhook_id)

    if webhook.expires_at is not None and webhook.expires_at <= timezone.now():
        raise PaymentLinkWebhookStateError(
            "An expired webhook cannot be activated."
        )

    if webhook.status == PaymentLinkWebhook.Status.REVOKED:
        raise PaymentLinkWebhookStateError(
            "A revoked webhook cannot be reactivated."
        )

    webhook.activate(activated_at=activated_at, save=False)
    _validate_webhook(webhook)
    webhook.save(
        update_fields=[
            "status",
            "activated_at",
            "revoked_at",
            "is_enabled",
            "updated_at",
        ]
    )

    return webhook


@transaction.atomic
def deactivate_payment_link_webhook(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook:
    """Disable delivery while retaining the webhook configuration."""
    webhook = _get_locked_webhook(webhook_id)

    if webhook.status == PaymentLinkWebhook.Status.REVOKED:
        raise PaymentLinkWebhookStateError(
            "A revoked webhook is already permanently disabled."
        )

    webhook.deactivate()
    return webhook


@transaction.atomic
def revoke_payment_link_webhook(
    webhook_id: UUID | str,
    *,
    revoked_at: datetime | None = None,
) -> PaymentLinkWebhook:
    """Revoke a webhook and permanently disable its delivery configuration."""
    webhook = _get_locked_webhook(webhook_id)

    if webhook.status == PaymentLinkWebhook.Status.REVOKED:
        return webhook

    webhook.revoke(revoked_at=revoked_at)
    return webhook


@transaction.atomic
def record_payment_link_webhook_success(
    webhook_id: UUID | str,
    *,
    occurred_at: datetime | None = None,
    http_status_code: int | None = None,
) -> PaymentLinkWebhook:
    """Record a successful webhook delivery."""
    webhook = _get_locked_webhook(webhook_id)

    if webhook.is_revoked:
        raise PaymentLinkWebhookStateError(
            "Delivery results cannot be recorded for a revoked webhook."
        )

    webhook.record_success(
        occurred_at=occurred_at,
        http_status_code=http_status_code,
    )
    return webhook


@transaction.atomic
def record_payment_link_webhook_failure(
    webhook_id: UUID | str,
    error: str,
    *,
    occurred_at: datetime | None = None,
    http_status_code: int | None = None,
) -> PaymentLinkWebhook:
    """Record a failed webhook delivery attempt."""
    webhook = _get_locked_webhook(webhook_id)

    if webhook.is_revoked:
        raise PaymentLinkWebhookStateError(
            "Delivery results cannot be recorded for a revoked webhook."
        )

    webhook.record_failure(
        error,
        occurred_at=occurred_at,
        http_status_code=http_status_code,
    )
    return webhook


@transaction.atomic
def reset_payment_link_webhook_failure_count(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook:
    """Reset the accumulated delivery failure count."""
    webhook = _get_locked_webhook(webhook_id)
    webhook.reset_failure_count()
    return webhook


@transaction.atomic
def delete_payment_link_webhook(
    webhook_id: UUID | str,
) -> None:
    """Delete a webhook configuration."""
    webhook = _get_locked_webhook(webhook_id)
    webhook.delete()


def get_payment_link_webhook(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook | None:
    """Retrieve a webhook by ID, returning None when it does not exist."""
    return get_payment_link_webhook_by_id(webhook_id)


def get_payment_link_webhook_or_raise(
    webhook_id: UUID | str,
) -> PaymentLinkWebhook:
    """Retrieve a webhook by ID or raise its model DoesNotExist exception."""
    return get_payment_link_webhook_by_id_or_raise(webhook_id)


def list_payment_link_webhooks(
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
):
    """List webhook configurations using the supported selector filters."""
    return get_payment_link_webhooks(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        provider=provider,
        status=status,
        is_enabled=is_enabled,
        created_by_id=created_by_id,
        event_type=event_type,
        has_signing_secret_reference=has_signing_secret_reference,
        has_subscriptions=has_subscriptions,
        endpoint_url=endpoint_url,
        search=search,
        created_after=created_after,
        created_before=created_before,
        triggered_after=triggered_after,
        triggered_before=triggered_before,
        expires_after=expires_after,
        expires_before=expires_before,
        ordering=ordering,
    )


def list_payment_link_webhooks_for_integration(
    integration_id: UUID | str,
    *,
    status: str | None = None,
    is_enabled: bool | None = None,
):
    """List webhooks belonging to an integration."""
    return get_payment_link_webhooks_for_integration(
        integration_id,
        status=status,
        is_enabled=is_enabled,
    )


def list_payment_link_webhooks_for_payment_link(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
):
    """List webhooks belonging to integrations for a payment link."""
    return get_payment_link_webhooks_for_payment_link(
        payment_link_id,
        provider=provider,
        status=status,
        is_enabled=is_enabled,
    )


def list_enabled_payment_link_webhooks(
    integration_id: UUID | str | None = None,
):
    """List enabled webhooks, optionally scoped to an integration."""
    return get_enabled_payment_link_webhooks(integration_id)


def list_active_payment_link_webhooks(
    integration_id: UUID | str | None = None,
    *,
    payment_link_id: UUID | str | None = None,
    provider: str | None = None,
):
    """List operational webhooks."""
    return get_active_payment_link_webhooks(
        integration_id,
        payment_link_id=payment_link_id,
        provider=provider,
    )


def list_pending_payment_link_webhooks(
    integration_id: UUID | str | None = None,
):
    """List webhooks awaiting activation."""
    return get_pending_payment_link_webhooks(integration_id)


def list_failed_payment_link_webhooks(
    integration_id: UUID | str | None = None,
):
    """List webhooks marked as failed."""
    return get_failed_payment_link_webhooks(integration_id)


def list_revoked_payment_link_webhooks(
    integration_id: UUID | str | None = None,
):
    """List revoked webhooks."""
    return get_revoked_payment_link_webhooks(integration_id)


def list_inactive_payment_link_webhooks(
    integration_id: UUID | str | None = None,
):
    """List inactive webhooks."""
    return get_inactive_payment_link_webhooks(integration_id)


def list_expired_payment_link_webhooks(
    integration_id: UUID | str | None = None,
    *,
    payment_link_id: UUID | str | None = None,
):
    """List webhooks whose expiration timestamp has passed."""
    return get_expired_payment_link_webhooks(
        integration_id,
        payment_link_id=payment_link_id,
    )


def list_expiring_payment_link_webhooks(
    *,
    within: datetime,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
):
    """List webhooks scheduled to expire by the supplied datetime."""
    return get_expiring_payment_link_webhooks(
        within=within,
        integration_id=integration_id,
        payment_link_id=payment_link_id,
    )


def list_payment_link_webhooks_with_event(
    event_type: str,
    *,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    active_only: bool = False,
):
    """List webhooks subscribed to an event, including custom subscriptions."""
    return get_payment_link_webhooks_with_event(
        event_type,
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        active_only=active_only,
    )


def list_payment_link_webhooks_with_subscriptions(
    integration_id: UUID | str | None = None,
):
    """List webhooks with at least one configured event subscription."""
    return get_payment_link_webhooks_with_subscriptions(integration_id)


def list_payment_link_webhooks_without_subscriptions(
    integration_id: UUID | str | None = None,
):
    """List webhooks without configured event subscriptions."""
    return get_payment_link_webhooks_without_subscriptions(integration_id)


def list_payment_link_webhooks_with_signing_secret(
    integration_id: UUID | str | None = None,
):
    """List webhooks with a signing-secret reference."""
    return get_payment_link_webhooks_with_signing_secret(integration_id)


def list_payment_link_webhooks_without_signing_secret(
    integration_id: UUID | str | None = None,
):
    """List webhooks without a signing-secret reference."""
    return get_payment_link_webhooks_without_signing_secret(integration_id)


def list_payment_link_webhooks_with_recent_success(
    integration_id: UUID | str | None = None,
):
    """List webhooks whose latest delivery result is successful."""
    return get_payment_link_webhooks_with_recent_success(integration_id)


def list_payment_link_webhooks_with_recent_failure(
    integration_id: UUID | str | None = None,
):
    """List webhooks whose latest delivery result is a failure."""
    return get_payment_link_webhooks_with_recent_failure(integration_id)


def list_payment_link_webhooks_needing_attention(
    *,
    integration_id: UUID | str | None = None,
    failure_threshold: int = 1,
):
    """List enabled webhooks with at least the specified failure count."""
    if failure_threshold < 0:
        raise ValueError("failure_threshold cannot be negative.")

    return get_payment_link_webhooks_needing_attention(
        integration_id=integration_id,
        failure_threshold=failure_threshold,
    )


def list_payment_link_webhooks_by_creator(
    created_by_id: UUID | str,
):
    """List webhooks configured by a specific user."""
    return get_payment_link_webhooks_by_creator(created_by_id)


def list_payment_link_webhooks_triggered_between(
    *,
    start: datetime,
    end: datetime,
    integration_id: UUID | str | None = None,
):
    """List webhooks whose most recent trigger falls within a time range."""
    if start > end:
        raise ValueError("The start datetime must not be later than the end.")

    return get_payment_link_webhooks_triggered_between(
        start=start,
        end=end,
        integration_id=integration_id,
    )


def count_payment_link_webhooks(
    *,
    integration_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    provider: str | None = None,
) -> int:
    """Count webhooks matching the supplied filters."""
    return get_payment_link_webhook_count(
        integration_id=integration_id,
        payment_link_id=payment_link_id,
        status=status,
        is_enabled=is_enabled,
        provider=provider,
    )


def payment_link_has_operational_webhook(
    payment_link_id: UUID | str,
    *,
    provider: str | None = None,
    event_type: str | None = None,
) -> bool:
    """Check whether a payment link has an operational webhook."""
    return payment_link_has_active_webhook(
        payment_link_id,
        provider=provider,
        event_type=event_type,
    )


def integration_has_operational_webhook(
    integration_id: UUID | str,
    *,
    event_type: str | None = None,
) -> bool:
    """Check whether an integration has an operational webhook."""
    return integration_has_active_webhook(
        integration_id,
        event_type=event_type,
    )


def list_payment_link_webhook_event_types(
    integration_id: UUID | str,
    *,
    active_only: bool = False,
):
    """List distinct configured event-subscription arrays for an integration."""
    return get_payment_link_webhook_event_types(
        integration_id,
        active_only=active_only,
    )


def list_payment_link_webhook_providers(
    payment_link_id: UUID | str,
):
    """List distinct providers with configured webhooks for a payment link."""
    return get_payment_link_webhook_providers(payment_link_id)