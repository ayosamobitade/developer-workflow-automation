from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)


def get_payment_provider_configurations() -> QuerySet:
    """
    Return all payment provider configurations with their related provider
    and environment loaded efficiently.
    """
    return PaymentProviderConfiguration.objects.select_related(
        "provider",
        "environment",
    )


def get_payment_provider_configuration_by_id(
    configuration_id,
) -> PaymentProviderConfiguration | None:
    """
    Retrieve a payment provider configuration by its primary key.
    """
    return get_payment_provider_configurations().filter(
        pk=configuration_id,
    ).first()


def get_payment_provider_configurations_by_provider(
    provider_id,
) -> QuerySet:
    """
    Return configurations belonging to a specific payment provider.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
    )


def get_payment_provider_configurations_by_environment(
    environment_id,
) -> QuerySet:
    """
    Return configurations belonging to a specific payment environment.
    """
    return get_payment_provider_configurations().filter(
        environment_id=environment_id,
    )


def get_payment_provider_configuration(
    provider_id,
    environment_id,
    name,
) -> PaymentProviderConfiguration | None:
    """
    Retrieve a configuration by its provider, environment, and name.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        name=name,
    ).first()


def get_active_payment_provider_configurations() -> QuerySet:
    """
    Return active configurations whose providers are active and enabled.
    """
    return get_payment_provider_configurations().filter(
        is_active=True,
        provider__is_active=True,
        provider__is_enabled=True,
    )


def get_inactive_payment_provider_configurations() -> QuerySet:
    """
    Return configurations that have been explicitly deactivated.
    """
    return get_payment_provider_configurations().filter(
        is_active=False,
    )


def get_default_payment_provider_configurations() -> QuerySet:
    """
    Return configurations marked as the default for their provider and
    environment.
    """
    return get_payment_provider_configurations().filter(
        is_default=True,
    )


def get_default_payment_provider_configuration(
    provider_id,
    environment_id,
) -> PaymentProviderConfiguration | None:
    """
    Retrieve the default configuration for a provider in an environment.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        is_default=True,
    ).first()


def get_active_default_payment_provider_configuration(
    provider_id,
    environment_id,
) -> PaymentProviderConfiguration | None:
    """
    Retrieve the active default configuration for a provider in an
    environment, provided the provider is active and enabled.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        is_default=True,
        is_active=True,
        provider__is_active=True,
        provider__is_enabled=True,
    ).first()


def get_payment_provider_configurations_by_status(
    *,
    is_active=None,
    is_default=None,
) -> QuerySet:
    """
    Filter configurations by their active and default status.

    Unspecified filters are ignored.
    """
    queryset = get_payment_provider_configurations()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    return queryset


def get_currently_effective_payment_provider_configurations(
    *,
    provider_id=None,
    environment_id=None,
    at=None,
) -> QuerySet:
    """
    Return active configurations effective at the supplied moment.

    A missing effective_from means the configuration has no lower time
    boundary. A missing effective_until means it has no upper time boundary.
    """
    effective_at = at or timezone.now()

    queryset = get_active_payment_provider_configurations().filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=effective_at),
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gt=effective_at),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    return queryset


def get_expired_payment_provider_configurations(
    *,
    at=None,
) -> QuerySet:
    """
    Return active configurations whose effective period has expired.
    """
    effective_at = at or timezone.now()

    return get_active_payment_provider_configurations().filter(
        effective_until__isnull=False,
        effective_until__lte=effective_at,
    )


def get_scheduled_payment_provider_configurations(
    *,
    at=None,
) -> QuerySet:
    """
    Return active configurations whose effective period has not started.
    """
    effective_at = at or timezone.now()

    return get_active_payment_provider_configurations().filter(
        effective_from__gt=effective_at,
    )


def search_payment_provider_configurations(
    search_term: str,
) -> QuerySet:
    """
    Search configurations by name, description, provider name, or
    environment name.
    """
    if not search_term or not search_term.strip():
        return get_payment_provider_configurations().none()

    search_term = search_term.strip()

    return get_payment_provider_configurations().filter(
        Q(name__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(environment__name__icontains=search_term)
    ).distinct()


def get_payment_provider_configurations_with_filters(
    *,
    provider_id=None,
    environment_id=None,
    is_active=None,
    is_default=None,
    version=None,
    effective_at=None,
) -> QuerySet:
    """
    Retrieve configurations using optional provider, environment, status,
    version, and effective-period filters.
    """
    queryset = get_payment_provider_configurations()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if version is not None:
        queryset = queryset.filter(version=version)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=effective_at),
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=effective_at),
        )

    return queryset


def get_latest_payment_provider_configuration_version(
    provider_id,
    environment_id,
) -> PaymentProviderConfiguration | None:
    """
    Retrieve the highest-version configuration for a provider and
    environment.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
        environment_id=environment_id,
    ).order_by("-version", "-created_at").first()


def get_payment_provider_configuration_versions(
    provider_id,
    environment_id,
) -> QuerySet:
    """
    Return all configuration versions for a provider and environment,
    ordered from newest version to oldest.
    """
    return get_payment_provider_configurations().filter(
        provider_id=provider_id,
        environment_id=environment_id,
    ).order_by("-version", "-created_at")


def get_payment_provider_configurations_ordered(
    *,
    order_by=None,
) -> QuerySet:
    """
    Return configurations using a caller-specified ordering.

    Defaults to the model's declared ordering.
    """
    queryset = get_payment_provider_configurations()

    if order_by:
        return queryset.order_by(*order_by)

    return queryset


def payment_provider_configuration_exists(
    *,
    provider_id,
    environment_id,
    name,
    exclude_id=None,
) -> bool:
    """
    Check whether a configuration name already exists for a provider and
    environment.
    """
    queryset = PaymentProviderConfiguration.objects.filter(
        provider_id=provider_id,
        environment_id=environment_id,
        name=name,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def payment_provider_has_default_configuration(
    provider_id,
    environment_id,
    *,
    exclude_id=None,
) -> bool:
    """
    Check whether a provider and environment already have a default
    configuration.
    """
    queryset = PaymentProviderConfiguration.objects.filter(
        provider_id=provider_id,
        environment_id=environment_id,
        is_default=True,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def count_payment_provider_configurations(
    *,
    provider_id=None,
    environment_id=None,
    is_active=None,
    is_default=None,
) -> int:
    """
    Count configurations matching the supplied optional filters.
    """
    queryset = PaymentProviderConfiguration.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    return queryset.count()