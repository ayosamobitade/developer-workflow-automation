from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_endpoint_selector import (
    get_webhook_endpoint_by_id,
    get_webhook_endpoint_by_name,
    get_webhook_endpoint_queryset,
)


UPDATABLE_WEBHOOK_ENDPOINT_FIELDS = frozenset(
    {
        "provider",
        "provider_account",
        "name",
        "description",
        "url",
        "environment",
        "authentication_type",
        "authentication_config",
        "signing_secret",
        "subscribed_events",
        "custom_headers",
        "http_method",
        "timeout_seconds",
        "maximum_attempts",
        "retry_interval_seconds",
        "retry_backoff_multiplier",
        "maximum_retry_interval_seconds",
        "verify_ssl",
        "allow_redirects",
        "is_primary",
        "metadata",
    }
)


class WebhookEndpointNotFoundError(
    PaymentProviderWebhookEndpoint.DoesNotExist
):
    """Raised when a requested webhook endpoint does not exist."""


def _get_webhook_endpoint_for_update(endpoint_id):
    """Retrieve and lock a webhook endpoint for a mutation."""
    if endpoint_id is None:
        raise WebhookEndpointNotFoundError(
            "A webhook endpoint ID is required."
        )

    endpoint = (
        get_webhook_endpoint_queryset()
        .select_for_update()
        .filter(pk=endpoint_id)
        .first()
    )

    if endpoint is None:
        raise WebhookEndpointNotFoundError(
            f"Webhook endpoint '{endpoint_id}' does not exist."
        )

    return endpoint


def _validate_webhook_endpoint_data(endpoint):
    """Run model validation before persisting an endpoint."""
    endpoint.full_clean()


@transaction.atomic
def create_webhook_endpoint(
    *,
    provider,
    name,
    url,
    provider_account=None,
    description="",
    environment=PaymentProviderWebhookEndpoint.Environment.LIVE,
    authentication_type=(
        PaymentProviderWebhookEndpoint.AuthenticationType.NONE
    ),
    authentication_config=None,
    signing_secret="",
    subscribed_events=None,
    custom_headers=None,
    http_method="POST",
    timeout_seconds=30,
    maximum_attempts=5,
    retry_interval_seconds=60,
    retry_backoff_multiplier=Decimal("2.00"),
    maximum_retry_interval_seconds=3600,
    verify_ssl=True,
    allow_redirects=False,
    is_primary=False,
    metadata=None,
):
    """
    Create and validate a webhook endpoint for a payment provider.

    New endpoints begin in PENDING status. Activation is handled explicitly
    through activate_webhook_endpoint().
    """
    if provider is None:
        raise ValidationError(
            {"provider": "A payment provider is required."}
        )

    endpoint = PaymentProviderWebhookEndpoint(
        provider=provider,
        provider_account=provider_account,
        name=name,
        description=description,
        url=url,
        environment=environment,
        status=PaymentProviderWebhookEndpoint.Status.PENDING,
        authentication_type=authentication_type,
        authentication_config=(
            {} if authentication_config is None else authentication_config
        ),
        signing_secret=signing_secret,
        subscribed_events=(
            [] if subscribed_events is None else subscribed_events
        ),
        custom_headers=(
            {} if custom_headers is None else custom_headers
        ),
        http_method=http_method,
        timeout_seconds=timeout_seconds,
        maximum_attempts=maximum_attempts,
        retry_interval_seconds=retry_interval_seconds,
        retry_backoff_multiplier=retry_backoff_multiplier,
        maximum_retry_interval_seconds=maximum_retry_interval_seconds,
        verify_ssl=verify_ssl,
        allow_redirects=allow_redirects,
        is_primary=is_primary,
        is_active=True,
        metadata={} if metadata is None else metadata,
    )

    _validate_webhook_endpoint_data(endpoint)
    endpoint.save()

    return endpoint


@transaction.atomic
def update_webhook_endpoint(
    *,
    endpoint_id,
    data,
):
    """
    Update permitted webhook endpoint configuration fields.

    Lifecycle state, delivery counters, timestamps, and verification state
    are managed by their dedicated service operations.
    """
    if not isinstance(data, dict):
        raise ValidationError(
            {"data": "Endpoint update data must be a dictionary."}
        )

    if not data:
        raise ValidationError(
            {"data": "At least one endpoint field must be supplied."}
        )

    unsupported_fields = set(data) - UPDATABLE_WEBHOOK_ENDPOINT_FIELDS

    if unsupported_fields:
        raise ValidationError(
            {
                "data": (
                    "The following fields cannot be updated through this "
                    f"operation: {', '.join(sorted(unsupported_fields))}."
                )
            }
        )

    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    for field, value in data.items():
        setattr(endpoint, field, value)

    endpoint.http_method = (
        endpoint.http_method.upper() if endpoint.http_method else ""
    )

    _validate_webhook_endpoint_data(endpoint)

    update_fields = set(data)
    update_fields.add("updated_at")

    if "http_method" in data:
        update_fields.add("http_method")

    endpoint.save(update_fields=update_fields)

    return endpoint


@transaction.atomic
def update_webhook_endpoint_field(
    *,
    endpoint_id,
    field,
    value,
):
    """Update one permitted webhook endpoint configuration field."""
    return update_webhook_endpoint(
        endpoint_id=endpoint_id,
        data={field: value},
    )


@transaction.atomic
def activate_webhook_endpoint(*, endpoint_id):
    """Activate a webhook endpoint and clear previous suspension state."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    endpoint.activate()

    return endpoint


@transaction.atomic
def disable_webhook_endpoint(*, endpoint_id):
    """Disable a webhook endpoint and prevent further deliveries."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    endpoint.disable()

    return endpoint


@transaction.atomic
def suspend_webhook_endpoint(
    *,
    endpoint_id,
    reason="",
):
    """Suspend a webhook endpoint with an optional administrative reason."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    endpoint.suspend(reason=reason)

    return endpoint


@transaction.atomic
def mark_webhook_endpoint_verified(
    *,
    endpoint_id,
    verified_at=None,
):
    """Record a successful endpoint verification."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    endpoint.last_verified_at = verified_at or timezone.now()
    endpoint.save(update_fields=["last_verified_at", "updated_at"])

    return endpoint


@transaction.atomic
def record_webhook_endpoint_delivery(
    *,
    endpoint_id,
    successful,
    delivered_at=None,
):
    """
    Record the result of one delivery attempt.

    Successful deliveries reset consecutive failures. Failed deliveries
    increment the consecutive failure count. The endpoint's delivery totals
    and corresponding timestamps are updated atomically.
    """
    if not isinstance(successful, bool):
        raise ValidationError(
            {"successful": "Delivery outcome must be a boolean."}
        )

    endpoint = _get_webhook_endpoint_for_update(endpoint_id)
    delivery_time = delivered_at or timezone.now()

    endpoint.total_delivery_count += 1
    endpoint.last_delivery_at = delivery_time

    if successful:
        endpoint.successful_delivery_count += 1
        endpoint.last_successful_delivery_at = delivery_time
        endpoint.consecutive_failure_count = 0
    else:
        endpoint.failed_delivery_count += 1
        endpoint.last_failed_delivery_at = delivery_time
        endpoint.consecutive_failure_count += 1

    endpoint.save(
        update_fields=[
            "total_delivery_count",
            "successful_delivery_count",
            "failed_delivery_count",
            "last_delivery_at",
            "last_successful_delivery_at",
            "last_failed_delivery_at",
            "consecutive_failure_count",
            "updated_at",
        ]
    )

    return endpoint


@transaction.atomic
def reset_webhook_endpoint_delivery_failures(*, endpoint_id):
    """Reset the consecutive delivery failure counter."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    endpoint.consecutive_failure_count = 0
    endpoint.save(
        update_fields=[
            "consecutive_failure_count",
            "updated_at",
        ]
    )

    return endpoint


@transaction.atomic
def replace_webhook_endpoint_subscriptions(
    *,
    endpoint_id,
    event_types,
):
    """Replace the complete list of event types subscribed to by an endpoint."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    if not isinstance(event_types, list):
        raise ValidationError(
            {"subscribed_events": "Subscribed events must be a list."}
        )

    endpoint.subscribed_events = event_types
    _validate_webhook_endpoint_data(endpoint)

    endpoint.save(
        update_fields=[
            "subscribed_events",
            "updated_at",
        ]
    )

    return endpoint


@transaction.atomic
def subscribe_webhook_endpoint_to_event(
    *,
    endpoint_id,
    event_type,
):
    """Add an event subscription without creating duplicate entries."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {
                "event_type": (
                    "Event type must be a non-empty string."
                )
            }
        )

    normalized_event_type = event_type.strip()
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)
    subscriptions = list(endpoint.subscribed_events or [])

    if normalized_event_type not in subscriptions:
        subscriptions.append(normalized_event_type)
        endpoint.subscribed_events = subscriptions
        _validate_webhook_endpoint_data(endpoint)
        endpoint.save(
            update_fields=[
                "subscribed_events",
                "updated_at",
            ]
        )

    return endpoint


@transaction.atomic
def unsubscribe_webhook_endpoint_from_event(
    *,
    endpoint_id,
    event_type,
):
    """Remove an event subscription if it exists."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValidationError(
            {
                "event_type": (
                    "Event type must be a non-empty string."
                )
            }
        )

    normalized_event_type = event_type.strip()
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)
    subscriptions = list(endpoint.subscribed_events or [])

    if normalized_event_type in subscriptions:
        endpoint.subscribed_events = [
            subscribed_event
            for subscribed_event in subscriptions
            if subscribed_event != normalized_event_type
        ]
        _validate_webhook_endpoint_data(endpoint)
        endpoint.save(
            update_fields=[
                "subscribed_events",
                "updated_at",
            ]
        )

    return endpoint


@transaction.atomic
def set_primary_webhook_endpoint(
    *,
    endpoint_id,
):
    """
    Set an endpoint as the primary endpoint for its provider.

    Other primary endpoints belonging to the same provider are cleared
    within the same transaction.
    """
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    (
        PaymentProviderWebhookEndpoint.objects.select_for_update()
        .filter(
            provider_id=endpoint.provider_id,
            is_primary=True,
        )
        .exclude(pk=endpoint.pk)
        .update(
            is_primary=False,
            updated_at=timezone.now(),
        )
    )

    if not endpoint.is_primary:
        endpoint.is_primary = True
        endpoint.save(
            update_fields=[
                "is_primary",
                "updated_at",
            ]
        )

    return endpoint


@transaction.atomic
def clear_primary_webhook_endpoint(
    *,
    endpoint_id,
):
    """Remove the primary designation from an endpoint."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)

    if endpoint.is_primary:
        endpoint.is_primary = False
        endpoint.save(
            update_fields=[
                "is_primary",
                "updated_at",
            ]
        )

    return endpoint


@transaction.atomic
def delete_webhook_endpoint(*, endpoint_id):
    """Delete a webhook endpoint."""
    endpoint = _get_webhook_endpoint_for_update(endpoint_id)
    endpoint.delete()

    return True


def get_webhook_endpoint_or_raise(*, endpoint_id):
    """Retrieve an endpoint or raise its model-specific not-found exception."""
    endpoint = get_webhook_endpoint_by_id(endpoint_id)

    if endpoint is None:
        raise WebhookEndpointNotFoundError(
            f"Webhook endpoint '{endpoint_id}' does not exist."
        )

    return endpoint


def get_webhook_endpoint_by_name_or_raise(
    *,
    name,
    provider_id=None,
):
    """Retrieve an endpoint by exact name or raise a not-found exception."""
    endpoint = get_webhook_endpoint_by_name(
        name,
        provider_id=provider_id,
    )

    if endpoint is None:
        raise WebhookEndpointNotFoundError(
            f"Webhook endpoint '{name}' does not exist."
        )

    return endpoint


def get_webhook_endpoint_delivery_statistics(*, endpoint_id):
    """Return delivery statistics for an endpoint."""
    endpoint = get_webhook_endpoint_or_raise(
        endpoint_id=endpoint_id
    )

    return {
        "total_delivery_count": endpoint.total_delivery_count,
        "successful_delivery_count": endpoint.successful_delivery_count,
        "failed_delivery_count": endpoint.failed_delivery_count,
        "consecutive_failure_count": endpoint.consecutive_failure_count,
        "delivery_success_rate": endpoint.delivery_success_rate,
        "last_delivery_at": endpoint.last_delivery_at,
        "last_successful_delivery_at": (
            endpoint.last_successful_delivery_at
        ),
        "last_failed_delivery_at": endpoint.last_failed_delivery_at,
    }


def is_webhook_endpoint_ready_for_delivery(*, endpoint_id):
    """Determine whether an endpoint currently accepts webhook deliveries."""
    endpoint = get_webhook_endpoint_or_raise(
        endpoint_id=endpoint_id
    )

    return endpoint.accepts_deliveries


def is_webhook_endpoint_subscribed_to_event(
    *,
    endpoint_id,
    event_type,
):
    """Check whether an endpoint subscribes to a particular event type."""
    endpoint = get_webhook_endpoint_or_raise(
        endpoint_id=endpoint_id
    )

    return endpoint.is_subscribed_to(event_type)