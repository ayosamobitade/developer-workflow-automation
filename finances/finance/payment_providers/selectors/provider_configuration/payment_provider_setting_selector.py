from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_configuration.payment_provider_setting import (
    PaymentProviderSetting,
)


def get_payment_provider_settings() -> QuerySet:
    """
    Return all payment provider settings with their related provider and
    environment loaded efficiently.
    """
    return PaymentProviderSetting.objects.select_related(
        "provider",
        "environment",
    )


def get_payment_provider_setting_by_id(
    setting_id,
) -> PaymentProviderSetting | None:
    """
    Retrieve a payment provider setting by its primary key.
    """
    return get_payment_provider_settings().filter(
        pk=setting_id,
    ).first()


def get_payment_provider_settings_by_provider(
    provider_id,
) -> QuerySet:
    """
    Return settings belonging to a specific payment provider.
    """
    return get_payment_provider_settings().filter(
        provider_id=provider_id,
    )


def get_payment_provider_settings_by_environment(
    environment_id,
) -> QuerySet:
    """
    Return settings belonging to a specific payment provider environment.
    """
    return get_payment_provider_settings().filter(
        environment_id=environment_id,
    )


def get_payment_provider_setting(
    provider_id,
    environment_id,
    key,
) -> PaymentProviderSetting | None:
    """
    Retrieve a setting by its provider, environment, and key.
    """
    normalized_key = key.strip().lower() if isinstance(key, str) else key

    return get_payment_provider_settings().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        key=normalized_key,
    ).first()


def get_active_payment_provider_settings() -> QuerySet:
    """
    Return active settings whose providers and environments are active.

    Providers must also be enabled for processing.
    """
    return get_payment_provider_settings().filter(
        is_active=True,
        provider__is_active=True,
        provider__is_enabled=True,
        environment__is_active=True,
    )


def get_inactive_payment_provider_settings() -> QuerySet:
    """
    Return settings that have been explicitly deactivated.
    """
    return get_payment_provider_settings().filter(
        is_active=False,
    )


def get_required_payment_provider_settings() -> QuerySet:
    """
    Return settings marked as required by their provider integrations.
    """
    return get_payment_provider_settings().filter(
        is_required=True,
    )


def get_system_payment_provider_settings() -> QuerySet:
    """
    Return platform-defined provider settings.
    """
    return get_payment_provider_settings().filter(
        is_system=True,
    )


def get_active_required_payment_provider_settings() -> QuerySet:
    """
    Return required settings that are active and usable.
    """
    return get_active_payment_provider_settings().filter(
        is_required=True,
    )


def get_active_system_payment_provider_settings() -> QuerySet:
    """
    Return active platform-defined settings.
    """
    return get_active_payment_provider_settings().filter(
        is_system=True,
    )


def get_payment_provider_settings_by_type(
    setting_type: str,
) -> QuerySet:
    """
    Return settings matching the supplied setting value type.
    """
    return get_payment_provider_settings().filter(
        setting_type=setting_type,
    )


def get_payment_provider_settings_by_status(
    *,
    is_active=None,
    is_required=None,
    is_system=None,
) -> QuerySet:
    """
    Filter settings by active, required, and system status.

    Unspecified filters are ignored.
    """
    queryset = get_payment_provider_settings()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_required is not None:
        queryset = queryset.filter(is_required=is_required)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    return queryset


def get_payment_provider_settings_with_filters(
    *,
    provider_id=None,
    environment_id=None,
    setting_type=None,
    key=None,
    is_active=None,
    is_required=None,
    is_system=None,
    created_after=None,
    created_before=None,
) -> QuerySet:
    """
    Retrieve settings using optional provider, environment, type, key,
    status, and creation-date filters.
    """
    queryset = get_payment_provider_settings()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if setting_type is not None:
        queryset = queryset.filter(setting_type=setting_type)

    if key is not None:
        normalized_key = key.strip().lower() if isinstance(key, str) else key
        queryset = queryset.filter(key=normalized_key)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_required is not None:
        queryset = queryset.filter(is_required=is_required)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    return queryset


def search_payment_provider_settings(
    search_term: str,
    *,
    provider_id=None,
    environment_id=None,
) -> QuerySet:
    """
    Search settings by key, description, provider name, or environment name.

    Optional provider and environment filters narrow the search. Empty
    search terms return an empty queryset.
    """
    if not search_term or not search_term.strip():
        return get_payment_provider_settings().none()

    search_term = search_term.strip()

    queryset = get_payment_provider_settings().filter(
        Q(key__icontains=search_term)
        | Q(description__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(environment__name__icontains=search_term)
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    return queryset.distinct()


def get_payment_provider_setting_by_key(
    provider_id,
    environment_id,
    key: str,
) -> PaymentProviderSetting | None:
    """
    Retrieve a setting by its normalized key within a provider environment.
    """
    return get_payment_provider_setting(
        provider_id,
        environment_id,
        key,
    )


def get_payment_provider_settings_by_keys(
    provider_id,
    environment_id,
    keys,
    *,
    is_active=None,
) -> QuerySet:
    """
    Return settings matching a collection of keys for a provider environment.
    """
    normalized_keys = [
        key.strip().lower()
        for key in keys
        if isinstance(key, str) and key.strip()
    ]

    if not normalized_keys:
        return get_payment_provider_settings().none()

    queryset = get_payment_provider_settings().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        key__in=normalized_keys,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_active_payment_provider_settings_by_type(
    provider_id,
    environment_id,
    setting_type: str,
) -> QuerySet:
    """
    Return active settings of a specific type for a provider environment.
    """
    return get_active_payment_provider_settings().filter(
        provider_id=provider_id,
        environment_id=environment_id,
        setting_type=setting_type,
    )


def get_payment_provider_settings_ordered(
    *,
    order_by=None,
) -> QuerySet:
    """
    Return settings using caller-specified ordering.

    Defaults to the model's declared ordering.
    """
    queryset = get_payment_provider_settings()

    if order_by:
        return queryset.order_by(*order_by)

    return queryset


def get_payment_provider_settings_by_display_order(
    provider_id,
    environment_id,
    *,
    is_active=None,
) -> QuerySet:
    """
    Return settings for a provider environment ordered for display.
    """
    queryset = get_payment_provider_settings().filter(
        provider_id=provider_id,
        environment_id=environment_id,
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by("display_order", "key")


def get_latest_payment_provider_settings(
    *,
    provider_id=None,
    environment_id=None,
    limit=None,
) -> QuerySet:
    """
    Return the most recently created settings, optionally scoped to a
    provider or environment.

    When supplied, limit restricts the number of returned records.
    """
    queryset = get_payment_provider_settings().order_by(
        "-created_at",
        "-pk",
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if limit is not None:
        queryset = queryset[:max(0, limit)]

    return queryset


def payment_provider_setting_exists(
    *,
    provider_id,
    environment_id,
    key,
    exclude_id=None,
) -> bool:
    """
    Check whether a setting key already exists for a provider environment.
    """
    normalized_key = key.strip().lower() if isinstance(key, str) else key

    queryset = PaymentProviderSetting.objects.filter(
        provider_id=provider_id,
        environment_id=environment_id,
        key=normalized_key,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def payment_provider_has_setting(
    provider_id,
    environment_id,
    key,
    *,
    active_only=False,
) -> bool:
    """
    Check whether a provider environment has a setting with the supplied key.
    """
    normalized_key = key.strip().lower() if isinstance(key, str) else key

    queryset = PaymentProviderSetting.objects.filter(
        provider_id=provider_id,
        environment_id=environment_id,
        key=normalized_key,
    )

    if active_only:
        queryset = queryset.filter(
            is_active=True,
            provider__is_active=True,
            provider__is_enabled=True,
            environment__is_active=True,
        )

    return queryset.exists()


def count_payment_provider_settings(
    *,
    provider_id=None,
    environment_id=None,
    setting_type=None,
    is_active=None,
    is_required=None,
    is_system=None,
) -> int:
    """
    Count settings matching the supplied optional filters.
    """
    queryset = PaymentProviderSetting.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if setting_type is not None:
        queryset = queryset.filter(setting_type=setting_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_required is not None:
        queryset = queryset.filter(is_required=is_required)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    return queryset.count()


def get_payment_provider_setting_type_counts(
    *,
    provider_id=None,
    environment_id=None,
    is_active=None,
) -> dict:
    """
    Return setting counts grouped by setting type.

    The returned dictionary maps each setting type to its record count.
    """
    queryset = PaymentProviderSetting.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if environment_id is not None:
        queryset = queryset.filter(environment_id=environment_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return {
        setting_type: count
        for setting_type, count in queryset.values_list(
            "setting_type",
        ).annotate_count()
    }