from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)


def get_webhook_endpoint_queryset(*, optimize=True) -> QuerySet:
    """
    Return the base webhook endpoint queryset.

    Provider and provider-account relationships are selected in the same
    query when optimization is enabled.
    """
    queryset = PaymentProviderWebhookEndpoint.objects.all()

    if optimize:
        queryset = queryset.select_related(
            "provider",
            "provider_account",
        )

    return queryset


def get_webhook_endpoint_by_id(endpoint_id, *, optimize=True):
    """Return a webhook endpoint by primary key, or None if it does not exist."""
    if endpoint_id is None:
        return None

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        pk=endpoint_id
    ).first()


def get_webhook_endpoint_by_name(
    name,
    *,
    provider_id=None,
    optimize=True,
):
    """Return the first endpoint matching a name and optional provider."""
    if not isinstance(name, str) or not name.strip():
        return None

    queryset = get_webhook_endpoint_queryset(optimize=optimize).filter(
        name=name.strip()
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.first()


def get_webhook_endpoints(
    *,
    provider_id=None,
    provider_account_id=None,
    name=None,
    status=None,
    environment=None,
    authentication_type=None,
    is_active=None,
    is_primary=None,
    accepts_deliveries=None,
    event_type=None,
    created_after=None,
    created_before=None,
    last_delivery_after=None,
    last_delivery_before=None,
    optimize=True,
):
    """
    Return webhook endpoints matching the supplied filters.

    All supplied filters are combined using AND semantics.
    """
    queryset = get_webhook_endpoint_queryset(optimize=optimize)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(
            provider_account_id=provider_account_id
        )

    if name is not None:
        if not isinstance(name, str):
            return queryset.none()

        queryset = queryset.filter(name__icontains=name.strip())

    if status is not None:
        queryset = queryset.filter(status=status)

    if environment is not None:
        queryset = queryset.filter(environment=environment)

    if authentication_type is not None:
        queryset = queryset.filter(
            authentication_type=authentication_type
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_primary is not None:
        queryset = queryset.filter(is_primary=is_primary)

    if accepts_deliveries is True:
        queryset = queryset.filter(
            is_active=True,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            url__istartswith="https://",
        )
    elif accepts_deliveries is False:
        queryset = queryset.exclude(
            is_active=True,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            url__istartswith="https://",
        )

    if event_type is not None:
        if not isinstance(event_type, str) or not event_type.strip():
            return queryset.none()

        queryset = queryset.filter(
            subscribed_events__contains=[event_type]
        )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if last_delivery_after is not None:
        queryset = queryset.filter(
            last_delivery_at__gte=last_delivery_after
        )

    if last_delivery_before is not None:
        queryset = queryset.filter(
            last_delivery_at__lte=last_delivery_before
        )

    return queryset


def get_webhook_endpoints_for_provider(
    provider_id,
    *,
    optimize=True,
):
    """Return all webhook endpoints belonging to a provider."""
    if provider_id is None:
        return get_webhook_endpoint_queryset(
            optimize=optimize
        ).none()

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        provider_id=provider_id
    )


def get_webhook_endpoints_for_provider_account(
    provider_account_id,
    *,
    optimize=True,
):
    """Return all endpoints associated with a provider account."""
    if provider_account_id is None:
        return get_webhook_endpoint_queryset(
            optimize=optimize
        ).none()

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        provider_account_id=provider_account_id
    )


def get_webhook_endpoints_by_status(status, *, optimize=True):
    """Return endpoints having the specified status."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=status
    )


def get_pending_webhook_endpoints(*, optimize=True):
    """Return endpoints awaiting activation."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.PENDING
    )


def get_active_webhook_endpoints(*, optimize=True):
    """Return endpoints with active status and active flag."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
        is_active=True,
    )


def get_inactive_webhook_endpoints(*, optimize=True):
    """Return endpoints that are not currently active."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        is_active=False
    )


def get_suspended_webhook_endpoints(*, optimize=True):
    """Return suspended webhook endpoints."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.SUSPENDED
    )


def get_disabled_webhook_endpoints(*, optimize=True):
    """Return disabled webhook endpoints."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.DISABLED
    )


def get_failed_webhook_endpoints(*, optimize=True):
    """Return endpoints whose status is failed."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.FAILED
    )


def get_webhook_endpoints_accepting_deliveries(*, optimize=True):
    """Return active endpoints that can accept webhook deliveries."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
        is_active=True,
        url__istartswith="https://",
    )


def get_webhook_endpoints_not_accepting_deliveries(*, optimize=True):
    """Return endpoints that cannot currently accept webhook deliveries."""
    return get_webhook_endpoint_queryset(optimize=optimize).exclude(
        status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
        is_active=True,
        url__istartswith="https://",
    )


def get_primary_webhook_endpoints(
    *,
    provider_id=None,
    optimize=True,
):
    """Return primary endpoints, optionally scoped to a provider."""
    queryset = get_webhook_endpoint_queryset(optimize=optimize).filter(
        is_primary=True
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_endpoints_with_subscriptions(*, optimize=True):
    """Return endpoints subscribed to at least one event."""
    return get_webhook_endpoint_queryset(optimize=optimize).exclude(
        subscribed_events=[]
    )


def get_webhook_endpoints_subscribed_to(
    event_type,
    *,
    provider_id=None,
    optimize=True,
):
    """Return endpoints subscribed to a specific event type."""
    if not isinstance(event_type, str) or not event_type.strip():
        return get_webhook_endpoint_queryset(
            optimize=optimize
        ).none()

    queryset = get_webhook_endpoint_queryset(optimize=optimize).filter(
        subscribed_events__contains=[event_type]
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_endpoints_by_environment(
    environment,
    *,
    provider_id=None,
    optimize=True,
):
    """Return endpoints configured for a specific environment."""
    queryset = get_webhook_endpoint_queryset(optimize=optimize).filter(
        environment=environment
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_webhook_endpoints_by_authentication_type(
    authentication_type,
    *,
    optimize=True,
):
    """Return endpoints using the specified authentication type."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        authentication_type=authentication_type
    )


def get_webhook_endpoints_with_delivery_activity(*, optimize=True):
    """Return endpoints that have recorded at least one delivery."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        total_delivery_count__gt=0
    )


def get_webhook_endpoints_without_delivery_activity(*, optimize=True):
    """Return endpoints with no recorded deliveries."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        total_delivery_count=0
    )


def get_webhook_endpoints_with_failures(
    *,
    minimum_failures=1,
    optimize=True,
):
    """Return endpoints with at least the specified consecutive failures."""
    if minimum_failures < 0:
        raise ValueError(
            "minimum_failures must be greater than or equal to zero."
        )

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        consecutive_failure_count__gte=minimum_failures
    )


def get_webhook_endpoints_with_successful_deliveries(*, optimize=True):
    """Return endpoints with at least one successful delivery."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        successful_delivery_count__gt=0
    )


def get_webhook_endpoints_with_failed_deliveries(*, optimize=True):
    """Return endpoints with at least one failed delivery."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        failed_delivery_count__gt=0
    )


def get_webhook_endpoints_verified(*, optimize=True):
    """Return endpoints that have been verified."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        last_verified_at__isnull=False
    )


def get_unverified_webhook_endpoints(*, optimize=True):
    """Return endpoints that have not been verified."""
    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        last_verified_at__isnull=True
    )


def get_webhook_endpoints_due_for_verification(
    *,
    before=None,
    optimize=True,
):
    """
    Return endpoints that have never been verified or whose last
    verification is older than the supplied reference time.
    """
    reference_time = before or timezone.now()

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        Q(last_verified_at__isnull=True)
        | Q(last_verified_at__lte=reference_time)
    )


def search_webhook_endpoints(search_term, *, optimize=True):
    """
    Search endpoints by name, description, URL, or suspension reason.

    An empty or invalid search term returns an empty queryset.
    """
    if not isinstance(search_term, str) or not search_term.strip():
        return get_webhook_endpoint_queryset(
            optimize=optimize
        ).none()

    term = search_term.strip()

    return get_webhook_endpoint_queryset(optimize=optimize).filter(
        Q(name__icontains=term)
        | Q(description__icontains=term)
        | Q(url__icontains=term)
        | Q(suspension_reason__icontains=term)
    )


def get_webhook_endpoints_with_authentication(*, optimize=True):
    """Return endpoints configured to use authentication."""
    return get_webhook_endpoint_queryset(optimize=optimize).exclude(
        authentication_type=(
            PaymentProviderWebhookEndpoint.AuthenticationType.NONE
        )
    )


def get_webhook_endpoints_with_signing_secrets(*, optimize=True):
    """Return endpoints with a configured signing secret."""
    return get_webhook_endpoint_queryset(optimize=optimize).exclude(
        signing_secret=""
    )


def get_recent_webhook_endpoints(
    *,
    limit=100,
    provider_id=None,
    optimize=True,
):
    """Return recently created endpoints, optionally scoped to a provider."""
    if limit is not None and limit < 0:
        raise ValueError("limit must be greater than or equal to zero.")

    queryset = get_webhook_endpoint_queryset(optimize=optimize)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    queryset = queryset.order_by("-created_at", "-pk")

    if limit is not None:
        queryset = queryset[:limit]

    return queryset