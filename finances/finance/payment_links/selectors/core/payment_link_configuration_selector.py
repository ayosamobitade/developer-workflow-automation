from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)


def get_payment_link_configuration_queryset() -> QuerySet[PaymentLinkConfiguration]:
    """
    Return the base queryset for payment link configurations.

    The related payment link is selected eagerly because configuration
    consumers commonly need its identity and operational settings.
    """
    return PaymentLinkConfiguration.objects.select_related("payment_link")


def get_payment_link_configuration_by_id(
    configuration_id: Any,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve a payment link configuration by its primary key.
    """
    if not configuration_id:
        return None

    return get_payment_link_configuration_queryset().filter(
        pk=configuration_id
    ).first()


def get_payment_link_configuration_by_payment_link_id(
    payment_link_id: Any,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve the configuration belonging to a payment link.
    """
    if not payment_link_id:
        return None

    return get_payment_link_configuration_queryset().filter(
        payment_link_id=payment_link_id
    ).first()


def get_active_payment_link_configuration_by_payment_link_id(
    payment_link_id: Any,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve the active configuration belonging to a payment link.
    """
    if not payment_link_id:
        return None

    return get_payment_link_configuration_queryset().filter(
        payment_link_id=payment_link_id,
        is_active=True,
    ).first()


def get_payment_link_configuration_by_payment_link(
    payment_link: Any,
) -> PaymentLinkConfiguration | None:
    """
    Retrieve the configuration belonging to a PaymentLink instance.
    """
    if payment_link is None or not getattr(payment_link, "pk", None):
        return None

    return get_payment_link_configuration_by_payment_link_id(
        payment_link.pk
    )


def list_payment_link_configurations(
    *,
    is_active: bool | None = None,
    payment_link_id: Any | None = None,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    collect_customer_name: bool | None = None,
    collect_customer_email: bool | None = None,
    collect_customer_phone: bool | None = None,
    collect_customer_address: bool | None = None,
    allow_guest_checkout: bool | None = None,
    allow_payment_retry: bool | None = None,
    require_terms_acceptance: bool | None = None,
    has_redirect_configuration: bool | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return configurations filtered by operational and related-link criteria.

    Related organization and context filters are applied through the
    associated PaymentLink without introducing additional database queries.
    """
    queryset = get_payment_link_configuration_queryset()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id
        )

    if context_id is not None:
        queryset = queryset.filter(
            payment_link__context_id=context_id
        )

    if collect_customer_name is not None:
        queryset = queryset.filter(
            collect_customer_name=collect_customer_name
        )

    if collect_customer_email is not None:
        queryset = queryset.filter(
            collect_customer_email=collect_customer_email
        )

    if collect_customer_phone is not None:
        queryset = queryset.filter(
            collect_customer_phone=collect_customer_phone
        )

    if collect_customer_address is not None:
        queryset = queryset.filter(
            collect_customer_address=collect_customer_address
        )

    if allow_guest_checkout is not None:
        queryset = queryset.filter(
            allow_guest_checkout=allow_guest_checkout
        )

    if allow_payment_retry is not None:
        queryset = queryset.filter(
            allow_payment_retry=allow_payment_retry
        )

    if require_terms_acceptance is not None:
        queryset = queryset.filter(
            require_terms_acceptance=require_terms_acceptance
        )

    if has_redirect_configuration is True:
        queryset = queryset.filter(
            redirect_after_success=True
        ) | queryset.filter(
            redirect_after_failure=True
        ) | queryset.filter(
            redirect_after_cancellation=True
        )
    elif has_redirect_configuration is False:
        queryset = queryset.filter(
            redirect_after_success=False,
            redirect_after_failure=False,
            redirect_after_cancellation=False,
        )

    return queryset.distinct()


def list_active_payment_link_configurations(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return active configurations, optionally scoped to an organization
    or platform context.
    """
    return list_payment_link_configurations(
        is_active=True,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_configurations_requiring_customer_information(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return configurations requiring at least one customer information field.
    """
    queryset = list_payment_link_configurations(
        organization_id=organization_id,
        context_id=context_id,
    )

    return queryset.filter(
        collect_customer_name=True,
        require_customer_name=True,
    ) | queryset.filter(
        collect_customer_email=True,
        require_customer_email=True,
    ) | queryset.filter(
        collect_customer_phone=True,
        require_customer_phone=True,
    ) | queryset.filter(
        collect_customer_address=True,
        require_customer_address=True,
    )


def list_payment_link_configurations_with_redirects(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return configurations with at least one enabled post-checkout redirect.
    """
    return list_payment_link_configurations(
        organization_id=organization_id,
        context_id=context_id,
        has_redirect_configuration=True,
    )


def list_payment_link_configurations_allowing_guest_checkout(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return configurations that permit checkout without customer accounts.
    """
    return list_payment_link_configurations(
        organization_id=organization_id,
        context_id=context_id,
        allow_guest_checkout=True,
    )


def list_payment_link_configurations_requiring_terms_acceptance(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> QuerySet[PaymentLinkConfiguration]:
    """
    Return configurations that require customers to accept terms.
    """
    return list_payment_link_configurations(
        organization_id=organization_id,
        context_id=context_id,
        require_terms_acceptance=True,
    )


def payment_link_configuration_exists(
    *,
    payment_link_id: Any,
) -> bool:
    """
    Check whether a payment link already has a configuration.
    """
    if not payment_link_id:
        return False

    return PaymentLinkConfiguration.objects.filter(
        payment_link_id=payment_link_id
    ).exists()


def count_payment_link_configurations(
    *,
    is_active: bool | None = None,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> int:
    """
    Count configurations matching the supplied filters.
    """
    return list_payment_link_configurations(
        is_active=is_active,
        organization_id=organization_id,
        context_id=context_id,
    ).count()


def get_payment_link_configuration_redirect_url(
    configuration: PaymentLinkConfiguration | None,
    outcome: str,
) -> str | None:
    """
    Return the configured redirect URL for a checkout outcome.

    Returns None when no configuration is supplied. Unsupported outcomes
    are delegated to the model method, which raises ValueError.
    """
    if configuration is None:
        return None

    return configuration.get_redirect_url(outcome)