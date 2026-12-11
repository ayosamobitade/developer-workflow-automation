from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import QuerySet, Q

from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)


def get_payment_link_payment_method_queryset() -> QuerySet[PaymentLinkPaymentMethod]:
    """
    Return the base payment method queryset with its related objects loaded.

    PaymentLink and PaymentLinkProvider are accessed by model properties,
    validation methods, and checkout-facing consumers. Loading both relations
    here avoids additional queries when iterating over selector results.
    """
    return PaymentLinkPaymentMethod.objects.select_related(
        "payment_link",
        "provider",
    )


def get_payment_link_payment_method_by_id(
    payment_method_id: UUID | str,
) -> PaymentLinkPaymentMethod | None:
    """Retrieve a payment method by its primary key."""
    return (
        get_payment_link_payment_method_queryset()
        .filter(pk=payment_method_id)
        .first()
    )


def get_payment_link_payment_method_by_id_or_raise(
    payment_method_id: UUID | str,
) -> PaymentLinkPaymentMethod:
    """Retrieve a payment method by primary key or raise DoesNotExist."""
    return get_payment_link_payment_method_queryset().get(
        pk=payment_method_id,
    )


def get_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    environment: str | None = None,
    method_code: str | None = None,
    is_default: bool | None = None,
    is_featured: bool | None = None,
    requires_customer_action: bool | None = None,
    supports_refunds: bool | None = None,
    supports_recurring: bool | None = None,
    minimum_amount: Decimal | None = None,
    maximum_amount: Decimal | None = None,
    search: str | None = None,
    ordering: tuple[str, ...] | list[str] | None = None,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """
    Retrieve payment methods using optional relationship and field filters.

    Organization and context filters are applied through the associated
    PaymentLink. They do not introduce additional model dependencies.
    """
    queryset = get_payment_link_payment_method_queryset()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id,
        )

    if context_id is not None:
        queryset = queryset.filter(
            payment_link__context_id=context_id,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    if environment is not None:
        queryset = queryset.filter(environment=environment)

    if method_code is not None:
        queryset = queryset.filter(method_code=method_code)

    if is_default is not None:
        queryset = queryset.filter(is_default=is_default)

    if is_featured is not None:
        queryset = queryset.filter(is_featured=is_featured)

    if requires_customer_action is not None:
        queryset = queryset.filter(
            requires_customer_action=requires_customer_action,
        )

    if supports_refunds is not None:
        queryset = queryset.filter(supports_refunds=supports_refunds)

    if supports_recurring is not None:
        queryset = queryset.filter(supports_recurring=supports_recurring)

    if minimum_amount is not None:
        queryset = queryset.filter(
            Q(minimum_amount__isnull=True)
            | Q(minimum_amount__lte=minimum_amount)
        )

    if maximum_amount is not None:
        queryset = queryset.filter(
            Q(maximum_amount__isnull=True)
            | Q(maximum_amount__gte=maximum_amount)
        )

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(display_name__icontains=search)
                | Q(description__icontains=search)
                | Q(method_code__icontains=search)
                | Q(provider__name__icontains=search)
                | Q(provider__display_name__icontains=search)
            )

    if ordering:
        allowed_ordering = {
            "priority",
            "-priority",
            "name",
            "-name",
            "display_name",
            "-display_name",
            "created_at",
            "-created_at",
            "updated_at",
            "-updated_at",
            "status",
            "-status",
            "method_code",
            "-method_code",
        }
        valid_ordering = [
            field for field in ordering if field in allowed_ordering
        ]
        if valid_ordering:
            queryset = queryset.order_by(*valid_ordering)

    return queryset


def get_active_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """
    Retrieve active payment methods.

    Provider status is included in the database filter so methods belonging
    to inactive, maintenance, or deprecated providers are excluded.
    """
    queryset = get_payment_link_payment_method_queryset().filter(
        status=PaymentLinkPaymentMethod.Status.ACTIVE,
        provider__status="active",
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id,
        )

    if context_id is not None:
        queryset = queryset.filter(
            payment_link__context_id=context_id,
        )

    return queryset.order_by("priority", "name")


def get_available_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str,
    environment: str | None = None,
    currency: str | None = None,
    amount: Decimal | None = None,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """
    Retrieve active methods available for a payment link.

    Environment, currency, and amount filters are applied where they can be
    represented reliably by database fields. Provider currency support is
    stored in JSON, so callers needing full provider capability validation
    should use the model's supports_currency() and supports_amount() methods
    on the returned objects.
    """
    queryset = get_active_payment_link_payment_methods(
        payment_link_id=payment_link_id,
    )

    if environment == PaymentLinkPaymentMethod.Environment.SANDBOX:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkPaymentMethod.Environment.SANDBOX,
                PaymentLinkPaymentMethod.Environment.BOTH,
            ],
            provider__environment__in=["sandbox", "both"],
        )
    elif environment == PaymentLinkPaymentMethod.Environment.PRODUCTION:
        queryset = queryset.filter(
            environment__in=[
                PaymentLinkPaymentMethod.Environment.PRODUCTION,
                PaymentLinkPaymentMethod.Environment.BOTH,
            ],
            provider__environment__in=["production", "both"],
        )

    if amount is not None:
        queryset = queryset.filter(
            Q(minimum_amount__isnull=True)
            | Q(minimum_amount__lte=amount),
            Q(maximum_amount__isnull=True)
            | Q(maximum_amount__gte=amount),
        )

    if currency:
        queryset = queryset.filter(
            payment_link__currency__iexact=currency,
        )

    return queryset.order_by("-is_default", "-is_featured", "priority", "name")


def get_default_payment_link_payment_method(
    payment_link_id: UUID | str,
    *,
    active_only: bool = True,
) -> PaymentLinkPaymentMethod | None:
    """Retrieve the default payment method for a payment link."""
    queryset = get_payment_link_payment_method_queryset().filter(
        payment_link_id=payment_link_id,
        is_default=True,
    )

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return queryset.first()


def get_featured_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str,
    active_only: bool = True,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """Retrieve featured payment methods for a payment link."""
    queryset = get_payment_link_payment_method_queryset().filter(
        payment_link_id=payment_link_id,
        is_featured=True,
    )

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return queryset.order_by("priority", "name")


def get_payment_link_payment_methods_by_provider(
    provider_id: UUID | str,
    *,
    status: str | None = None,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """Retrieve payment methods configured for a provider."""
    queryset = get_payment_link_payment_method_queryset().filter(
        provider_id=provider_id,
    )

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset.order_by("priority", "name")


def get_payment_link_payment_methods_requiring_customer_action(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = True,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """Retrieve methods that require an additional customer action."""
    queryset = get_payment_link_payment_method_queryset().filter(
        requires_customer_action=True,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return queryset.order_by("priority", "name")


def get_recurring_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = True,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """Retrieve payment methods that support recurring payments."""
    queryset = get_payment_link_payment_method_queryset().filter(
        supports_recurring=True,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return queryset.order_by("priority", "name")


def get_refundable_payment_link_payment_methods(
    *,
    payment_link_id: UUID | str | None = None,
    active_only: bool = True,
) -> QuerySet[PaymentLinkPaymentMethod]:
    """Retrieve payment methods that support refunds."""
    queryset = get_payment_link_payment_method_queryset().filter(
        supports_refunds=True,
    )

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return queryset.order_by("priority", "name")


def get_payment_link_payment_method_count(
    *,
    payment_link_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    status: str | None = None,
) -> int:
    """Return the number of payment methods matching the supplied filters."""
    queryset = PaymentLinkPaymentMethod.objects.all()

    if payment_link_id is not None:
        queryset = queryset.filter(payment_link_id=payment_link_id)

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)

    if organization_id is not None:
        queryset = queryset.filter(
            payment_link__organization_id=organization_id,
        )

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset.count()


def payment_link_payment_method_exists(
    *,
    payment_link_id: UUID | str,
    provider_id: UUID | str,
    method_code: str,
    exclude_id: UUID | str | None = None,
) -> bool:
    """Check whether a provider method is already configured on a link."""
    queryset = PaymentLinkPaymentMethod.objects.filter(
        payment_link_id=payment_link_id,
        provider_id=provider_id,
        method_code=method_code,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    return queryset.exists()


def get_payment_link_payment_method_choices(
    *,
    payment_link_id: UUID | str,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    """
    Return compact payment method data for checkout selection interfaces.

    This selector intentionally returns only presentation and capability
    information. Provider credentials and sensitive configuration are never
    included.
    """
    queryset = PaymentLinkPaymentMethod.objects.filter(
        payment_link_id=payment_link_id,
    ).select_related("provider")

    if active_only:
        queryset = queryset.filter(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
            provider__status="active",
        )

    return list(
        queryset.order_by(
            "-is_default",
            "-is_featured",
            "priority",
            "name",
        ).values(
            "id",
            "method_code",
            "name",
            "display_name",
            "description",
            "status",
            "environment",
            "is_default",
            "is_featured",
            "requires_customer_action",
            "supports_refunds",
            "supports_recurring",
            "minimum_amount",
            "maximum_amount",
            "priority",
            "provider_id",
            "provider__code",
            "provider__name",
            "provider__display_name",
        )
    )