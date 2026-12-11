Pythonfrom uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.core_payment_method.payment_method_capability import (
    PaymentMethodCapability,
)


def get_payment_method_capability_queryset() -> QuerySet:
    """
    Return the optimized base queryset for payment method capabilities.

    The payment method type and its category are loaded with the capability
    to avoid additional database queries when accessing related attributes.
    """
    return PaymentMethodCapability.objects.select_related(
        "payment_method_type",
        "payment_method_type__category",
    )


def get_payment_method_capability_by_id(
    capability_id: UUID | str,
) -> PaymentMethodCapability | None:
    """Retrieve a capability by its primary key."""
    return get_payment_method_capability_queryset().filter(
        pk=capability_id,
    ).first()


def get_payment_method_capability_by_code(
    payment_method_type_id: UUID | str,
    code: str,
) -> PaymentMethodCapability | None:
    """Retrieve a capability by code within a payment method type."""
    return get_payment_method_capability_queryset().filter(
        payment_method_type_id=payment_method_type_id,
        code=code,
    ).first()


def get_payment_method_capability_by_name(
    payment_method_type_id: UUID | str,
    name: str,
) -> PaymentMethodCapability | None:
    """Retrieve a capability by name within a payment method type."""
    return get_payment_method_capability_queryset().filter(
        payment_method_type_id=payment_method_type_id,
        name=name,
    ).first()


def get_payment_method_capabilities(
    *,
    payment_method_type_id: UUID | str | None = None,
    is_supported: bool | None = None,
    is_required: bool | None = None,
    code: str | None = None,
    search: str | None = None,
) -> QuerySet:
    """
    Retrieve capabilities using optional filtering criteria.

    Supported filters include payment method type, support status, required
    status, exact capability code, and text search across name, code, and
    description.
    """
    queryset = get_payment_method_capability_queryset()

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    if is_supported is not None:
        queryset = queryset.filter(
            is_supported=is_supported,
        )

    if is_required is not None:
        queryset = queryset.filter(
            is_required=is_required,
        )

    if code:
        queryset = queryset.filter(
            code=code,
        )

    if search:
        search_term = search.strip()

        if search_term:
            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(code__icontains=search_term)
                | Q(description__icontains=search_term)
            )

    return queryset


def get_supported_payment_method_capabilities(
    payment_method_type_id: UUID | str | None = None,
) -> QuerySet:
    """Retrieve capabilities marked as supported."""
    queryset = get_payment_method_capability_queryset().filter(
        is_supported=True,
    )

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    return queryset


def get_unsupported_payment_method_capabilities(
    payment_method_type_id: UUID | str | None = None,
) -> QuerySet:
    """Retrieve capabilities marked as unsupported."""
    queryset = get_payment_method_capability_queryset().filter(
        is_supported=False,
    )

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    return queryset


def get_required_payment_method_capabilities(
    payment_method_type_id: UUID | str | None = None,
    *,
    supported_only: bool = False,
) -> QuerySet:
    """
    Retrieve capabilities marked as required.

    Set supported_only to True to exclude capabilities that are currently
    marked as unsupported.
    """
    queryset = get_payment_method_capability_queryset().filter(
        is_required=True,
    )

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    if supported_only:
        queryset = queryset.filter(
            is_supported=True,
        )

    return queryset


def get_optional_payment_method_capabilities(
    payment_method_type_id: UUID | str | None = None,
    *,
    supported_only: bool = False,
) -> QuerySet:
    """Retrieve capabilities that are not marked as required."""
    queryset = get_payment_method_capability_queryset().filter(
        is_required=False,
    )

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    if supported_only:
        queryset = queryset.filter(
            is_supported=True,
        )

    return queryset


def get_payment_method_capability_configuration(
    capability_id: UUID | str,
) -> dict | None:
    """
    Retrieve the configuration for a capability without loading unrelated
    model fields.

    Return None if the capability does not exist.
    """
    capability = PaymentMethodCapability.objects.filter(
        pk=capability_id,
    ).only(
        "id",
        "configuration",
    ).first()

    if capability is None:
        return None

    return capability.configuration


def payment_method_type_has_capability(
    payment_method_type_id: UUID | str,
    code: str,
    *,
    supported_only: bool = True,
) -> bool:
    """
    Check whether a payment method type has a capability with the given code.

    By default, only capabilities marked as supported are considered
    available.
    """
    queryset = PaymentMethodCapability.objects.filter(
        payment_method_type_id=payment_method_type_id,
        code=code,
    )

    if supported_only:
        queryset = queryset.filter(
            is_supported=True,
        )

    return queryset.exists()


def get_payment_method_capability_count(
    *,
    payment_method_type_id: UUID | str | None = None,
    is_supported: bool | None = None,
    is_required: bool | None = None,
) -> int:
    """Return the number of capabilities matching the supplied filters."""
    queryset = PaymentMethodCapability.objects.all()

    if payment_method_type_id is not None:
        queryset = queryset.filter(
            payment_method_type_id=payment_method_type_id,
        )

    if is_supported is not None:
        queryset = queryset.filter(
            is_supported=is_supported,
        )

    if is_required is not None:
        queryset = queryset.filter(
            is_required=is_required,
        )

    return queryset.count()