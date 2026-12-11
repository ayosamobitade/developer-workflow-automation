from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_capability import (
    PaymentProviderCapability,
)


def get_payment_provider_capability_queryset() -> QuerySet:
    """
    Return the base queryset for payment provider capabilities.

    Related provider and provider-type objects are loaded eagerly to avoid
    additional database queries when accessing provider details.
    """
    return PaymentProviderCapability.objects.select_related(
        "provider",
        "provider__provider_type",
    )


def get_payment_provider_capabilities() -> QuerySet:
    """Return all payment provider capabilities."""
    return get_payment_provider_capability_queryset()


def get_payment_provider_capability_by_id(
    capability_id,
) -> PaymentProviderCapability | None:
    """Retrieve a capability by its primary key."""
    return get_payment_provider_capability_queryset().filter(
        pk=capability_id,
    ).first()


def get_payment_provider_capability_by_provider_and_code(
    provider_id,
    code: str,
) -> PaymentProviderCapability | None:
    """Retrieve a capability using its provider and normalized code."""
    if not code:
        return None

    return get_payment_provider_capability_queryset().filter(
        provider_id=provider_id,
        code=code.strip().lower(),
    ).first()


def get_payment_provider_capabilities_by_provider(
    provider_id,
) -> QuerySet:
    """Return all capabilities belonging to a provider."""
    return get_payment_provider_capability_queryset().filter(
        provider_id=provider_id,
    )


def get_supported_payment_provider_capabilities() -> QuerySet:
    """Return capabilities marked as supported."""
    return get_payment_provider_capability_queryset().filter(
        is_supported=True,
    )


def get_enabled_payment_provider_capabilities() -> QuerySet:
    """Return capabilities marked as enabled."""
    return get_payment_provider_capability_queryset().filter(
        is_enabled=True,
        is_supported=True,
    )


def get_available_payment_provider_capabilities(
    availability_mode: str | None = None,
    effective_at=None,
) -> QuerySet:
    """
    Return capabilities available for provider operations.

    A capability is considered available when it is supported, enabled,
    belongs to an active and enabled provider, and is within its effective
    date range.

    If availability_mode is supplied, capabilities supporting that mode
    and capabilities supporting both environments are returned.
    """
    effective_at = effective_at or timezone.now()

    queryset = get_payment_provider_capability_queryset().filter(
        is_supported=True,
        is_enabled=True,
        provider__is_active=True,
        provider__is_enabled=True,
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=effective_at),
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gt=effective_at),
    )

    if availability_mode:
        queryset = queryset.filter(
            Q(availability_mode=availability_mode)
            | Q(
                availability_mode=(
                    PaymentProviderCapability.AvailabilityMode.BOTH
                )
            ),
        )

    return queryset


def get_available_payment_provider_capabilities_by_provider(
    provider_id,
    availability_mode: str | None = None,
    effective_at=None,
) -> QuerySet:
    """Return currently available capabilities for a specific provider."""
    return get_available_payment_provider_capabilities(
        availability_mode=availability_mode,
        effective_at=effective_at,
    ).filter(
        provider_id=provider_id,
    )


def get_payment_provider_capabilities_by_category(
    category: str,
) -> QuerySet:
    """Return capabilities belonging to a category."""
    return get_payment_provider_capability_queryset().filter(
        category=category,
    )


def get_payment_provider_capabilities_by_availability_mode(
    availability_mode: str,
) -> QuerySet:
    """Return capabilities configured for an availability mode."""
    return get_payment_provider_capability_queryset().filter(
        availability_mode=availability_mode,
    )


def get_payment_provider_capabilities_requiring_authorization() -> QuerySet:
    """Return capabilities that require additional authorization."""
    return get_payment_provider_capability_queryset().filter(
        requires_authorization=True,
    )


def get_payment_provider_capabilities_requiring_verification() -> QuerySet:
    """Return capabilities that require verification."""
    return get_payment_provider_capability_queryset().filter(
        requires_verification=True,
    )


def get_system_payment_provider_capabilities() -> QuerySet:
    """Return platform-defined capabilities."""
    return get_payment_provider_capability_queryset().filter(
        is_system=True,
    )


def get_custom_payment_provider_capabilities() -> QuerySet:
    """Return capabilities that are not platform-defined."""
    return get_payment_provider_capability_queryset().filter(
        is_system=False,
    )


def search_payment_provider_capabilities(
    search_term: str,
    provider_id=None,
    category: str | None = None,
    supported_only: bool = False,
    enabled_only: bool = False,
) -> QuerySet:
    """
    Search capabilities by code, name, or description.

    Optional filters allow callers to narrow results by provider, category,
    support status, and enabled status.
    """
    queryset = get_payment_provider_capability_queryset()

    if search_term and search_term.strip():
        term = search_term.strip()
        queryset = queryset.filter(
            Q(code__icontains=term)
            | Q(name__icontains=term)
            | Q(description__icontains=term)
        )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if category:
        queryset = queryset.filter(category=category)

    if supported_only:
        queryset = queryset.filter(is_supported=True)

    if enabled_only:
        queryset = queryset.filter(
            is_enabled=True,
            is_supported=True,
        )

    return queryset.distinct()


def get_effective_payment_provider_capabilities(
    effective_at=None,
    provider_id=None,
) -> QuerySet:
    """
    Return capabilities whose effective date range includes a given moment.

    This selector evaluates the effective date range only. It does not
    require the capability or its provider to be enabled.
    """
    effective_at = effective_at or timezone.now()

    queryset = get_payment_provider_capability_queryset().filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=effective_at),
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gt=effective_at),
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_scheduled_payment_provider_capabilities(
    reference_time=None,
    provider_id=None,
) -> QuerySet:
    """Return capabilities whose effective start date is in the future."""
    reference_time = reference_time or timezone.now()

    queryset = get_payment_provider_capability_queryset().filter(
        effective_from__gt=reference_time,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def get_expired_payment_provider_capabilities(
    reference_time=None,
    provider_id=None,
) -> QuerySet:
    """Return capabilities whose effective end date has passed."""
    reference_time = reference_time or timezone.now()

    queryset = get_payment_provider_capability_queryset().filter(
        effective_until__lte=reference_time,
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    return queryset


def filter_payment_provider_capabilities(
    queryset: QuerySet | None = None,
    *,
    provider_id=None,
    category: str | None = None,
    availability_mode: str | None = None,
    is_supported: bool | None = None,
    is_enabled: bool | None = None,
    requires_authorization: bool | None = None,
    requires_verification: bool | None = None,
    is_system: bool | None = None,
    effective_at=None,
    currently_available: bool = False,
) -> QuerySet:
    """
    Apply optional filters to a payment provider capability queryset.

    When no queryset is supplied, the optimized base queryset is used.
    """
    queryset = queryset if queryset is not None else (
        get_payment_provider_capability_queryset()
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if category is not None:
        queryset = queryset.filter(category=category)

    if availability_mode is not None:
        queryset = queryset.filter(availability_mode=availability_mode)

    if is_supported is not None:
        queryset = queryset.filter(is_supported=is_supported)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if requires_authorization is not None:
        queryset = queryset.filter(
            requires_authorization=requires_authorization,
        )

    if requires_verification is not None:
        queryset = queryset.filter(
            requires_verification=requires_verification,
        )

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=effective_at),
        ).filter(
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=effective_at),
        )

    if currently_available:
        reference_time = effective_at or timezone.now()

        queryset = queryset.filter(
            is_supported=True,
            is_enabled=True,
            provider__is_active=True,
            provider__is_enabled=True,
        ).filter(
            Q(effective_from__isnull=True)
            | Q(effective_from__lte=reference_time),
        ).filter(
            Q(effective_until__isnull=True)
            | Q(effective_until__gt=reference_time),
        )

    return queryset


def payment_provider_capability_exists(
    provider_id,
    code: str,
) -> bool:
    """Check whether a provider already has a capability with the code."""
    if not code:
        return False

    return PaymentProviderCapability.objects.filter(
        provider_id=provider_id,
        code=code.strip().lower(),
    ).exists()


def provider_has_available_payment_provider_capability(
    provider_id,
    category: str | None = None,
    availability_mode: str | None = None,
    effective_at=None,
) -> bool:
    """Check whether a provider has at least one available capability."""
    queryset = get_available_payment_provider_capabilities_by_provider(
        provider_id=provider_id,
        availability_mode=availability_mode,
        effective_at=effective_at,
    )

    if category:
        queryset = queryset.filter(category=category)

    return queryset.exists()


def get_payment_provider_capability_categories(
    provider_id=None,
    supported_only: bool = False,
) -> QuerySet:
    """Return distinct capability categories, optionally scoped to a provider."""
    queryset = PaymentProviderCapability.objects.all()

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if supported_only:
        queryset = queryset.filter(is_supported=True)

    return queryset.order_by().values_list(
        "category",
        flat=True,
    ).distinct()


def get_payment_provider_capability_codes(
    provider_id,
    supported_only: bool = False,
) -> QuerySet:
    """Return capability codes configured for a provider."""
    queryset = PaymentProviderCapability.objects.filter(
        provider_id=provider_id,
    )

    if supported_only:
        queryset = queryset.filter(is_supported=True)

    return queryset.order_by().values_list(
        "code",
        flat=True,
    )


def get_payment_provider_capability_count_by_provider(
    provider_id,
    *,
    supported_only: bool = False,
    enabled_only: bool = False,
) -> int:
    """Return the number of capabilities configured for a provider."""
    queryset = PaymentProviderCapability.objects.filter(
        provider_id=provider_id,
    )

    if supported_only:
        queryset = queryset.filter(is_supported=True)

    if enabled_only:
        queryset = queryset.filter(
            is_enabled=True,
            is_supported=True,
        )

    return queryset.count()