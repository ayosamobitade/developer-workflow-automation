from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_configuration import (
    PaymentLinkNotificationConfiguration,
)

if TYPE_CHECKING:
    from core.finance.payment_links.models.payment_link import PaymentLink


def get_queryset() -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    Return the base queryset for payment link notification configurations.

    The related payment link is selected to avoid additional queries when
    accessing payment_link from retrieved configurations.
    """
    return PaymentLinkNotificationConfiguration.objects.select_related(
        "payment_link"
    )


def get_by_id(
    configuration_id: UUID | str,
) -> PaymentLinkNotificationConfiguration | None:
    """Retrieve a notification configuration by its primary key."""
    return get_queryset().filter(pk=configuration_id).first()


def get_by_id_for_update(
    configuration_id: UUID | str,
) -> PaymentLinkNotificationConfiguration | None:
    """
    Retrieve a notification configuration with a row-level database lock.

    This selector should be used inside a transaction.atomic() block when
    the caller needs to perform a concurrency-sensitive update.
    """
    return (
        PaymentLinkNotificationConfiguration.objects.select_for_update()
        .select_related("payment_link")
        .filter(pk=configuration_id)
        .first()
    )


def list_configurations(
    *,
    payment_link_id: UUID | str | None = None,
    channel: str | None = None,
    status: str | None = None,
    is_enabled: bool | None = None,
    provider: str | None = None,
    created_by_id: UUID | str | None = None,
    updated_by_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    List notification configurations using optional filtering criteria.
    """
    queryset = get_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if channel is not None:
        queryset = queryset.filter(channel=channel)

    if status is not None:
        queryset = queryset.filter(status=status)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if provider is not None:
        queryset = queryset.filter(provider=provider)

    if created_by_id is not None:
        queryset = queryset.filter(created_by_id=created_by_id)

    if updated_by_id is not None:
        queryset = queryset.filter(updated_by_id=updated_by_id)

    return queryset


def list_for_payment_link(
    payment_link_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List all notification configurations belonging to a payment link."""
    return get_queryset().filter(payment_link_id=payment_link_id)


def list_for_payment_links(
    payment_link_ids: list[UUID | str] | tuple[UUID | str, ...],
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List notification configurations belonging to multiple payment links."""
    return get_queryset().filter(payment_link_id__in=payment_link_ids)


def list_by_channel(
    channel: str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List notification configurations for a delivery channel."""
    return get_queryset().filter(channel=channel)


def list_by_status(
    status: str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List notification configurations with a particular status."""
    return get_queryset().filter(status=status)


def list_enabled(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations whose enabled flag is set."""
    return get_queryset().filter(is_enabled=True)


def list_disabled(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations whose enabled flag is not set."""
    return get_queryset().filter(is_enabled=False)


def list_active(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    List configurations that satisfy the model's active-state conditions.

    The query mirrors the is_active property while evaluating the conditions
    in the database.
    """
    timestamp = at or timezone.now()

    return get_queryset().filter(
        status=PaymentLinkNotificationConfiguration.Status.ACTIVE,
        is_enabled=True,
        revoked_at__isnull=True,
    ).filter(
        Q(starts_at__isnull=True) | Q(starts_at__lte=timestamp),
        Q(expires_at__isnull=True) | Q(expires_at__gt=timestamp),
    )


def list_active_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List currently active configurations for a payment link."""
    return list_active(at=at).filter(payment_link_id=payment_link_id)


def list_active_by_channel(
    channel: str,
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List currently active configurations for a delivery channel."""
    return list_active(at=at).filter(channel=channel)


def list_active_for_payment_link_by_channel(
    payment_link_id: UUID | str,
    channel: str,
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List active configurations for a payment link and delivery channel."""
    return list_active(at=at).filter(
        payment_link_id=payment_link_id,
        channel=channel,
    )


def list_revoked(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that have been revoked."""
    return get_queryset().filter(
        Q(status=PaymentLinkNotificationConfiguration.Status.REVOKED)
        | Q(revoked_at__isnull=False)
    )


def list_expired(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations whose expiration timestamp has passed."""
    timestamp = at or timezone.now()

    return get_queryset().filter(
        expires_at__isnull=False,
        expires_at__lte=timestamp,
    )


def list_not_expired(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that have no expiration or have not expired."""
    timestamp = at or timezone.now()

    return get_queryset().filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timestamp)
    )


def list_not_started(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations whose scheduled start time is still in the future."""
    timestamp = at or timezone.now()

    return get_queryset().filter(starts_at__gt=timestamp)


def list_started(
    *,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that have reached their scheduled start time."""
    timestamp = at or timezone.now()

    return get_queryset().filter(
        Q(starts_at__isnull=True) | Q(starts_at__lte=timestamp)
    )


def list_with_recipient(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with a direct recipient or recipient reference."""
    return get_queryset().filter(
        Q(recipient__gt="")
        | Q(recipient_reference__gt="")
    )


def list_without_recipient(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations without a configured recipient."""
    return get_queryset().filter(
        recipient="",
        recipient_reference="",
    )


def list_with_subscriptions(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with at least one subscribed event."""
    return get_queryset().exclude(event_types=[])


def list_without_subscriptions(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations without subscribed events."""
    return get_queryset().filter(event_types=[])


def list_subscribing_to_event(
    event_type: str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    List configurations subscribed to a specific event.

    Configurations subscribed to the CUSTOM event are also included because
    the model's subscribes_to() method treats CUSTOM as a wildcard
    subscription.
    """
    return get_queryset().filter(
        Q(event_types__contains=[event_type])
        | Q(
            event_types__contains=[
                PaymentLinkNotificationConfiguration.EventType.CUSTOM
            ]
        )
    )


def list_subscribing_to_event_for_payment_link(
    payment_link_id: UUID | str,
    event_type: str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations for a payment link subscribed to an event."""
    return list_subscribing_to_event(event_type).filter(
        payment_link_id=payment_link_id
    )


def list_delivery_ready(
    *,
    event_type: str | None = None,
    payment_link_id: UUID | str | None = None,
    channel: str | None = None,
    at: datetime | None = None,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    List configurations eligible for notification delivery.

    A delivery-ready configuration must be active, enabled, have a recipient,
    and subscribe to at least one event. When event_type is supplied, only
    configurations subscribed to that event or the CUSTOM wildcard are
    returned.
    """
    queryset = list_active(at=at).filter(
        Q(recipient__gt="")
        | Q(recipient_reference__gt="")
    ).exclude(event_types=[])

    if event_type is not None:
        queryset = queryset.filter(
            Q(event_types__contains=[event_type])
            | Q(
                event_types__contains=[
                    PaymentLinkNotificationConfiguration.EventType.CUSTOM
                ]
            )
        )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if channel is not None:
        queryset = queryset.filter(channel=channel)

    return queryset


def list_by_provider(
    provider: str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations associated with a notification provider."""
    return get_queryset().filter(provider=provider)


def list_with_provider_configuration(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that reference external provider configuration."""
    return get_queryset().exclude(provider_configuration_reference="")


def list_with_template(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that reference a notification template."""
    return get_queryset().exclude(template_reference="")


def list_with_failures(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that have recorded at least one delivery failure."""
    return get_queryset().filter(failure_count__gt=0)


def list_without_failures(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with no recorded delivery failures."""
    return get_queryset().filter(failure_count=0)


def list_with_successes(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations that have recorded at least one successful delivery."""
    return get_queryset().filter(success_count__gt=0)


def list_with_recent_success(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """
    List configurations whose most recent success is not older than their
    most recent failure.
    """
    return get_queryset().filter(
        last_success_at__isnull=False,
    ).filter(
        Q(last_failure_at__isnull=True)
        | Q(last_success_at__gte=models_f_expression("last_failure_at"))
    )


def list_with_errors(
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with a recorded delivery error message."""
    return get_queryset().exclude(last_error="")


def list_triggered_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations triggered on or after the supplied timestamp."""
    return get_queryset().filter(last_triggered_at__gte=since)


def list_succeeded_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with a successful delivery on or after a timestamp."""
    return get_queryset().filter(last_success_at__gte=since)


def list_failed_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations with a failed delivery on or after a timestamp."""
    return get_queryset().filter(last_failure_at__gte=since)


def list_created_between(
    start: datetime,
    end: datetime,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations created within the supplied timestamp range."""
    return get_queryset().filter(
        created_at__gte=start,
        created_at__lte=end,
    )


def list_updated_since(
    since: datetime,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations updated on or after the supplied timestamp."""
    return get_queryset().filter(updated_at__gte=since)


def list_created_by(
    user_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations created by a specific user."""
    return get_queryset().filter(created_by_id=user_id)


def list_updated_by(
    user_id: UUID | str,
) -> QuerySet[PaymentLinkNotificationConfiguration]:
    """List configurations most recently updated by a specific user."""
    return get_queryset().filter(updated_by_id=user_id)


def count_for_payment_link(
    payment_link_id: UUID | str,
) -> int:
    """Return the number of configurations belonging to a payment link."""
    return PaymentLinkNotificationConfiguration.objects.filter(
        payment_link_id=payment_link_id
    ).count()


def count_active_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
) -> int:
    """Return the number of active configurations belonging to a payment link."""
    return list_active(at=at).filter(
        payment_link_id=payment_link_id
    ).count()


def exists_for_payment_link(
    payment_link_id: UUID | str,
) -> bool:
    """Check whether a payment link has any notification configurations."""
    return PaymentLinkNotificationConfiguration.objects.filter(
        payment_link_id=payment_link_id
    ).exists()


def exists_active_for_payment_link(
    payment_link_id: UUID | str,
    *,
    at: datetime | None = None,
) -> bool:
    """Check whether a payment link has any active notification configurations."""
    return list_active(at=at).filter(
        payment_link_id=payment_link_id
    ).exists()


def exists_subscribing_to_event(
    payment_link_id: UUID | str,
    event_type: str,
) -> bool:
    """Check whether a payment link has a configuration subscribed to an event."""
    return list_subscribing_to_event_for_payment_link(
        payment_link_id,
        event_type,
    ).exists()