from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_configuration import (
    PaymentLinkNotificationConfiguration,
)
from core.finance.payment_links.selectors.notifications import (
    payment_link_notification_configuration_selector as configuration_selector,
)


Configuration = PaymentLinkNotificationConfiguration


def _validate_channel(channel: str) -> None:
    """Validate that a notification channel is supported."""
    valid_channels = Configuration.NotificationChannel.values

    if channel not in valid_channels:
        raise ValidationError(
            {"channel": f"Unsupported notification channel: {channel}."}
        )


def _validate_status(status: str) -> None:
    """Validate that a configuration status is supported."""
    valid_statuses = Configuration.Status.values

    if status not in valid_statuses:
        raise ValidationError(
            {"status": f"Unsupported notification configuration status: {status}."}
        )


def _validate_event_types(event_types: list[str]) -> None:
    """Validate the structure and uniqueness of event subscriptions."""
    if not isinstance(event_types, list):
        raise ValidationError(
            {"event_types": "Notification event subscriptions must be a list."}
        )

    if any(
        not isinstance(event_type, str) or not event_type.strip()
        for event_type in event_types
    ):
        raise ValidationError(
            {
                "event_types": (
                    "Each subscribed notification event must be a non-empty string."
                )
            }
        )

    if len(event_types) != len(set(event_types)):
        raise ValidationError(
            {"event_types": "Notification event subscriptions must not contain duplicates."}
        )


def get_configuration(
    configuration_id: UUID | str,
) -> Configuration | None:
    """Retrieve a notification configuration by its primary key."""
    return configuration_selector.get_by_id(configuration_id)


def get_configuration_or_raise(
    configuration_id: UUID | str,
) -> Configuration:
    """Retrieve a configuration or raise ValidationError when it does not exist."""
    configuration = get_configuration(configuration_id)

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    return configuration


@transaction.atomic
def create_configuration(
    *,
    payment_link_id: UUID | str,
    name: str,
    channel: str,
    event_types: list[str],
    recipient: str = "",
    recipient_reference: str = "",
    template_reference: str = "",
    provider: str = "",
    provider_configuration_reference: str = "",
    locale: str = "",
    timezone_name: str = "",
    settings: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    max_retries: int = 3,
    retry_interval_seconds: int = 60,
    starts_at: datetime | None = None,
    expires_at: datetime | None = None,
    is_enabled: bool = True,
    status: str = Configuration.Status.ACTIVE,
    created_by_id: UUID | str | None = None,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """
    Create a notification configuration for a payment link.

    New active configurations receive an activation timestamp so that the
    model's active-state requirements and database constraints are satisfied.
    """
    _validate_channel(channel)
    _validate_status(status)
    _validate_event_types(event_types)

    now = timezone.now()

    if status == Configuration.Status.REVOKED:
        raise ValidationError(
            {
                "status": (
                    "A notification configuration cannot be created directly "
                    "in the revoked state."
                )
            }
        )

    if status == Configuration.Status.ACTIVE:
        activated_at = now
    else:
        activated_at = None

    configuration = Configuration(
        payment_link_id=payment_link_id,
        name=name,
        channel=channel,
        event_types=event_types,
        recipient=recipient,
        recipient_reference=recipient_reference,
        template_reference=template_reference,
        provider=provider,
        provider_configuration_reference=provider_configuration_reference,
        locale=locale,
        timezone_name=timezone_name,
        settings=settings if settings is not None else {},
        metadata=metadata if metadata is not None else {},
        max_retries=max_retries,
        retry_interval_seconds=retry_interval_seconds,
        starts_at=starts_at,
        expires_at=expires_at,
        is_enabled=is_enabled and status == Configuration.Status.ACTIVE,
        status=status,
        activated_at=activated_at,
        created_by_id=created_by_id,
        updated_by_id=updated_by_id,
    )

    configuration.full_clean()
    configuration.save()

    return configuration


@transaction.atomic
def update_configuration(
    configuration_id: UUID | str,
    *,
    updated_by_id: UUID | str | None = None,
    **updates: Any,
) -> Configuration:
    """
    Update editable notification configuration fields.

    Identity, ownership, delivery-history counters, and lifecycle timestamps
    are managed by dedicated service operations rather than generic updates.
    """
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    protected_fields = {
        "id",
        "payment_link",
        "payment_link_id",
        "created_by_id",
        "created_at",
        "updated_at",
        "activated_at",
        "revoked_at",
        "last_triggered_at",
        "last_success_at",
        "last_failure_at",
        "last_error",
        "success_count",
        "failure_count",
    }

    invalid_fields = protected_fields.intersection(updates)

    if invalid_fields:
        raise ValidationError(
            {
                field: "This field must be changed through its dedicated service operation."
                for field in sorted(invalid_fields)
            }
        )

    valid_fields = {
        "name",
        "channel",
        "status",
        "event_types",
        "is_enabled",
        "recipient",
        "recipient_reference",
        "template_reference",
        "provider",
        "provider_configuration_reference",
        "locale",
        "timezone_name",
        "settings",
        "metadata",
        "max_retries",
        "retry_interval_seconds",
        "starts_at",
        "expires_at",
    }

    unknown_fields = set(updates) - valid_fields

    if unknown_fields:
        raise ValidationError(
            {
                field: "This field is not supported for notification configuration updates."
                for field in sorted(unknown_fields)
            }
        )

    if "channel" in updates:
        _validate_channel(updates["channel"])

    if "status" in updates:
        _validate_status(updates["status"])

    if "event_types" in updates:
        _validate_event_types(updates["event_types"])

    for field, value in updates.items():
        setattr(configuration, field, value)

    if configuration.status == Configuration.Status.ACTIVE:
        if configuration.activated_at is None:
            configuration.activated_at = timezone.now()

        configuration.revoked_at = None

    elif configuration.status == Configuration.Status.REVOKED:
        configuration.revoked_at = configuration.revoked_at or timezone.now()
        configuration.is_enabled = False

    elif configuration.status in (
        Configuration.Status.INACTIVE,
        Configuration.Status.PAUSED,
    ):
        configuration.is_enabled = False

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id

    configuration.full_clean()
    configuration.save()

    return configuration


@transaction.atomic
def delete_configuration(
    configuration_id: UUID | str,
) -> bool:
    """Delete a notification configuration permanently."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        return False

    configuration.delete()
    return True


def list_configurations(
    *,
    payment_link_id: UUID | str | None = None,
    channel: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    provider: str | None = None,
    created_by_id: UUID | str | None = None,
    updated_by_id: UUID | str | None = None,
):
    """List configurations using the supported selector filters."""
    if channel is not None:
        _validate_channel(channel)

    if status is not None:
        _validate_status(status)

    return configuration_selector.list_configurations(
        payment_link_id=payment_link_id,
        channel=channel,
        status=status,
        is_enabled=is_enabled,
        provider=provider,
        created_by_id=created_by_id,
        updated_by_id=updated_by_id,
    )


def list_for_payment_link(
    payment_link_id: UUID | str,
):
    """List every notification configuration belonging to a payment link."""
    return configuration_selector.list_for_payment_link(payment_link_id)


def list_for_payment_links(
    payment_link_ids: list[UUID | str] | tuple[UUID | str, ...],
):
    """List notification configurations belonging to multiple payment links."""
    return configuration_selector.list_for_payment_links(payment_link_ids)


def list_active_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
):
    """List currently active configurations belonging to a payment link."""
    return configuration_selector.list_active_for_payment_link(
        payment_link_id,
        at=at,
    )


def list_by_channel(channel: str):
    """List configurations using a specific notification channel."""
    _validate_channel(channel)
    return configuration_selector.list_by_channel(channel)


def list_by_status(status: str):
    """List configurations having a specific lifecycle status."""
    _validate_status(status)
    return configuration_selector.list_by_status(status)


def list_delivery_ready(
    *,
    event_type: str | None = None,
    payment_link_id: UUID | str | None = None,
    channel: str | None = None,
    at: datetime | None = None,
):
    """
    List configurations eligible to deliver notifications.

    Delivery eligibility includes active status, enabled state, a recipient,
    at least one event subscription, and matching event subscriptions when
    an event type is supplied.
    """
    if channel is not None:
        _validate_channel(channel)

    if event_type is not None and (
        not isinstance(event_type, str) or not event_type.strip()
    ):
        raise ValidationError(
            {"event_type": "The notification event type must be a non-empty string."}
        )

    return configuration_selector.list_delivery_ready(
        event_type=event_type,
        payment_link_id=payment_link_id,
        channel=channel,
        at=at,
    )


@transaction.atomic
def activate_configuration(
    configuration_id: UUID | str,
    *,
    activated_at: datetime | None = None,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Activate a configuration and clear any previous revocation."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    timestamp = activated_at or timezone.now()

    configuration.activate(activated_at=timestamp)

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


@transaction.atomic
def deactivate_configuration(
    configuration_id: UUID | str,
    *,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Disable notification delivery without revoking the configuration."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    configuration.deactivate()

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


@transaction.atomic
def pause_configuration(
    configuration_id: UUID | str,
    *,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Pause a configuration while preserving its activation history."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    if configuration.is_revoked:
        raise ValidationError(
            {"status": "A revoked notification configuration cannot be paused."}
        )

    configuration.status = Configuration.Status.PAUSED
    configuration.is_enabled = False

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id

    configuration.save(
        update_fields=[
            "status",
            "is_enabled",
            "updated_by_id",
            "updated_at",
        ]
    )

    return configuration


@transaction.atomic
def revoke_configuration(
    configuration_id: UUID | str,
    *,
    revoked_at: datetime | None = None,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Permanently revoke a notification configuration."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    configuration.revoke(revoked_at=revoked_at)

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


@transaction.atomic
def record_delivery_success(
    configuration_id: UUID | str,
    *,
    occurred_at: datetime | None = None,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Record a successful notification delivery attempt."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    configuration.record_success(occurred_at=occurred_at)

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


@transaction.atomic
def record_delivery_failure(
    configuration_id: UUID | str,
    error: str,
    *,
    occurred_at: datetime | None = None,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Record a failed notification delivery attempt."""
    if not isinstance(error, str) or not error.strip():
        raise ValidationError(
            {"error": "A non-empty delivery failure description is required."}
        )

    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    configuration.record_failure(
        error,
        occurred_at=occurred_at,
    )

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


@transaction.atomic
def reset_delivery_failure_count(
    configuration_id: UUID | str,
    *,
    updated_by_id: UUID | str | None = None,
) -> Configuration:
    """Reset the accumulated delivery failure count for a configuration."""
    configuration = configuration_selector.get_by_id_for_update(
        configuration_id
    )

    if configuration is None:
        raise ValidationError(
            {
                "configuration_id": (
                    f"Notification configuration '{configuration_id}' does not exist."
                )
            }
        )

    configuration.reset_failure_count()

    if updated_by_id is not None:
        configuration.updated_by_id = updated_by_id
        configuration.save(update_fields=["updated_by_id", "updated_at"])

    return configuration


def configuration_subscribes_to_event(
    configuration_id: UUID | str,
    event_type: str,
) -> bool:
    """Check whether a configuration subscribes to a particular event."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {"event_type": "The notification event type must be a non-empty string."}
        )

    configuration = get_configuration(configuration_id)

    if configuration is None:
        return False

    return configuration.subscribes_to(event_type)


def list_subscribing_to_event(
    event_type: str,
):
    """List configurations subscribed to an event, including CUSTOM subscribers."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {"event_type": "The notification event type must be a non-empty string."}
        )

    return configuration_selector.list_subscribing_to_event(event_type)


def list_subscribing_to_event_for_payment_link(
    payment_link_id: UUID | str,
    event_type: str,
):
    """List configurations for a payment link subscribed to an event."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {"event_type": "The notification event type must be a non-empty string."}
        )

    return configuration_selector.list_subscribing_to_event_for_payment_link(
        payment_link_id,
        event_type,
    )


def count_for_payment_link(
    payment_link_id: UUID | str,
) -> int:
    """Return the total number of configurations belonging to a payment link."""
    return configuration_selector.count_for_payment_link(payment_link_id)


def count_active_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
) -> int:
    """Return the number of currently active configurations for a payment link."""
    return configuration_selector.count_active_for_payment_link(
        payment_link_id,
        at=at,
    )


def has_configurations_for_payment_link(
    payment_link_id: UUID | str,
) -> bool:
    """Check whether a payment link has any notification configurations."""
    return configuration_selector.exists_for_payment_link(payment_link_id)


def has_active_configurations_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
) -> bool:
    """Check whether a payment link has any currently active configurations."""
    return configuration_selector.exists_active_for_payment_link(
        payment_link_id,
        at=at,
    )


def payment_link_has_subscription(
    payment_link_id: UUID | str,
    event_type: str,
) -> bool:
    """Check whether a payment link has a configuration subscribed to an event."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {"event_type": "The notification event type must be a non-empty string."}
        )

    return configuration_selector.exists_subscribing_to_event(
        payment_link_id,
        event_type,
    )