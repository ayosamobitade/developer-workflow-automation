from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_provider_selector import (
    get_payment_method_provider_by_id,
)


def create_payment_method_provider(
    *,
    name,
    code,
    slug="",
    display_name="",
    description="",
    category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
    status=PaymentMethodProvider.Status.ACTIVE,
    website_url="",
    logo_url="",
    supported_payment_method_types=None,
    supported_countries=None,
    supported_currencies=None,
    capabilities=None,
    metadata=None,
    display_order=0,
    is_active=True,
    is_verified=False,
):
    """
    Create and return a payment method provider.

    Related payment method types are assigned after the provider has
    been validated and saved.
    """
    provider = PaymentMethodProvider(
        name=name,
        code=code,
        slug=slug,
        display_name=display_name,
        description=description,
        category=category,
        status=status,
        website_url=website_url,
        logo_url=logo_url,
        supported_countries=(
            supported_countries if supported_countries is not None else []
        ),
        supported_currencies=(
            supported_currencies if supported_currencies is not None else []
        ),
        capabilities=capabilities if capabilities is not None else [],
        metadata=metadata if metadata is not None else {},
        display_order=display_order,
        is_active=is_active,
        is_verified=is_verified,
    )

    provider.full_clean()

    with transaction.atomic():
        provider.save()

        if supported_payment_method_types is not None:
            provider.supported_payment_method_types.set(
                supported_payment_method_types
            )

    return provider


def update_payment_method_provider(
    provider_id,
    *,
    name=None,
    code=None,
    slug=None,
    display_name=None,
    description=None,
    category=None,
    status=None,
    website_url=None,
    logo_url=None,
    supported_payment_method_types=None,
    supported_countries=None,
    supported_currencies=None,
    capabilities=None,
    metadata=None,
    display_order=None,
    is_active=None,
    is_verified=None,
):
    """
    Update a payment method provider.

    Fields passed as None are left unchanged. An explicitly supplied
    empty string, list, or dictionary is treated as an update.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    update_fields = (
        "name",
        "code",
        "slug",
        "display_name",
        "description",
        "category",
        "status",
        "website_url",
        "logo_url",
        "supported_countries",
        "supported_currencies",
        "capabilities",
        "metadata",
        "display_order",
        "is_active",
        "is_verified",
    )

    changed_fields = []

    for field_name in update_fields:
        value = locals()[field_name]
        if value is not None and getattr(provider, field_name) != value:
            setattr(provider, field_name, value)
            changed_fields.append(field_name)

    supported_types_changed = (
        supported_payment_method_types is not None
    )

    if not changed_fields and not supported_types_changed:
        return provider

    with transaction.atomic():
        if changed_fields:
            provider.full_clean()
            provider.save()

        if supported_types_changed:
            provider.supported_payment_method_types.set(
                supported_payment_method_types
            )

    return provider


def set_payment_method_provider_status(provider_id, *, status):
    """
    Set a provider's lifecycle status.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    if provider.status == status:
        return provider

    provider.status = status
    provider.full_clean()
    provider.save(update_fields=["status", "updated_at"])

    return provider


def activate_payment_method_provider(provider_id):
    """
    Set a provider's lifecycle status to ACTIVE.
    """
    return set_payment_method_provider_status(
        provider_id,
        status=PaymentMethodProvider.Status.ACTIVE,
    )


def deactivate_payment_method_provider(provider_id):
    """
    Set a provider's lifecycle status to INACTIVE.
    """
    return set_payment_method_provider_status(
        provider_id,
        status=PaymentMethodProvider.Status.INACTIVE,
    )


def suspend_payment_method_provider(provider_id):
    """
    Set a provider's lifecycle status to SUSPENDED.
    """
    return set_payment_method_provider_status(
        provider_id,
        status=PaymentMethodProvider.Status.SUSPENDED,
    )


def deprecate_payment_method_provider(provider_id):
    """
    Set a provider's lifecycle status to DEPRECATED.
    """
    return set_payment_method_provider_status(
        provider_id,
        status=PaymentMethodProvider.Status.DEPRECATED,
    )


def set_payment_method_provider_active_status(
    provider_id,
    *,
    is_active,
):
    """
    Enable or disable a provider independently of its lifecycle status.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    if provider.is_active == is_active:
        return provider

    provider.is_active = is_active
    provider.save(update_fields=["is_active", "updated_at"])

    return provider


def set_payment_method_provider_verified_status(
    provider_id,
    *,
    is_verified,
):
    """
    Set whether a provider has been verified.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    if provider.is_verified == is_verified:
        return provider

    provider.is_verified = is_verified
    provider.save(update_fields=["is_verified", "updated_at"])

    return provider


def verify_payment_method_provider(provider_id):
    """
    Mark a provider as verified.
    """
    return set_payment_method_provider_verified_status(
        provider_id,
        is_verified=True,
    )


def unverify_payment_method_provider(provider_id):
    """
    Revoke a provider's verified status.
    """
    return set_payment_method_provider_verified_status(
        provider_id,
        is_verified=False,
    )


def set_payment_method_provider_display_order(
    provider_id,
    *,
    display_order,
):
    """
    Update a provider's position in display ordering.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    if provider.display_order == display_order:
        return provider

    provider.display_order = display_order
    provider.full_clean()
    provider.save(update_fields=["display_order", "updated_at"])

    return provider


def set_payment_method_provider_supported_payment_method_types(
    provider_id,
    *,
    payment_method_type_ids,
):
    """
    Replace the payment method types supported by a provider.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    with transaction.atomic():
        provider.supported_payment_method_types.set(
            payment_method_type_ids
        )

    return provider


def add_payment_method_provider_supported_payment_method_types(
    provider_id,
    *,
    payment_method_type_ids,
):
    """
    Add payment method types to a provider's supported types.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    with transaction.atomic():
        provider.supported_payment_method_types.add(
            *payment_method_type_ids
        )

    return provider


def remove_payment_method_provider_supported_payment_method_types(
    provider_id,
    *,
    payment_method_type_ids,
):
    """
    Remove payment method types from a provider's supported types.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    with transaction.atomic():
        provider.supported_payment_method_types.remove(
            *payment_method_type_ids
        )

    return provider


def delete_payment_method_provider(provider_id):
    """
    Delete a payment method provider.
    """
    provider = get_payment_method_provider_by_id(provider_id)

    if provider is None:
        raise PaymentMethodProvider.DoesNotExist(
            f"Payment method provider '{provider_id}' does not exist."
        )

    provider.delete()


def get_or_create_payment_method_provider(
    *,
    name,
    code,
    defaults=None,
):
    """
    Retrieve a provider by code or create it when it does not exist.

    The supplied name and code take precedence over values in defaults.
    """
    provider = get_payment_method_provider_by_id(
        PaymentMethodProvider.objects.filter(code=code)
        .values_list("pk", flat=True)
        .first()
    ) if PaymentMethodProvider.objects.filter(code=code).exists() else None

    if provider is not None:
        return provider, False

    creation_values = dict(defaults or {})
    creation_values.update(
        {
            "name": name,
            "code": code,
        }
    )

    provider = PaymentMethodProvider(**creation_values)
    provider.full_clean()

    try:
        with transaction.atomic():
            provider.save()
        return provider, True
    except IntegrityError:
        existing_provider = PaymentMethodProvider.objects.filter(
            code=code
        ).first()

        if existing_provider is not None:
            return existing_provider, False

        raise


def bulk_update_payment_method_provider_active_status(
    provider_ids,
    *,
    is_active,
):
    """
    Bulk update the active flag for the supplied provider IDs.

    Duplicate IDs are ignored. Providers already having the requested
    value are not updated. This operation uses QuerySet.update and
    therefore does not invoke model save methods or update timestamps.
    """
    unique_ids = list(dict.fromkeys(provider_ids))

    if not unique_ids:
        return 0

    return PaymentMethodProvider.objects.filter(
        pk__in=unique_ids
    ).exclude(
        is_active=is_active
    ).update(
        is_active=is_active
    )


def bulk_update_payment_method_provider_verified_status(
    provider_ids,
    *,
    is_verified,
):
    """
    Bulk update verification status for the supplied provider IDs.

    Duplicate IDs are ignored. Providers already having the requested
    value are not updated. This operation uses QuerySet.update and
    therefore does not invoke model save methods or update timestamps.
    """
    unique_ids = list(dict.fromkeys(provider_ids))

    if not unique_ids:
        return 0

    return PaymentMethodProvider.objects.filter(
        pk__in=unique_ids
    ).exclude(
        is_verified=is_verified
    ).update(
        is_verified=is_verified
    )


def reorder_payment_method_providers(provider_order):
    """
    Reassign display order according to the supplied provider IDs.

    The first provider receives order zero. Duplicate IDs are ignored.
    Providers not included in the sequence are left unchanged.

    Returns the number of providers whose display order changed.
    Raises PaymentMethodProvider.DoesNotExist if any supplied ID does
    not identify an existing provider.
    """
    unique_ids = list(dict.fromkeys(provider_order))

    if not unique_ids:
        return 0

    providers = PaymentMethodProvider.objects.filter(
        pk__in=unique_ids
    )

    providers_by_id = {
        provider.pk: provider
        for provider in providers
    }

    missing_ids = [
        provider_id
        for provider_id in unique_ids
        if provider_id not in providers_by_id
    ]

    if missing_ids:
        raise PaymentMethodProvider.DoesNotExist(
            "Payment method providers do not exist: "
            + ", ".join(str(provider_id) for provider_id in missing_ids)
        )

    changed_providers = []

    for display_order, provider_id in enumerate(unique_ids):
        provider = providers_by_id[provider_id]

        if provider.display_order != display_order:
            provider.display_order = display_order
            changed_providers.append(provider)

    if changed_providers:
        with transaction.atomic():
            PaymentMethodProvider.objects.bulk_update(
                changed_providers,
                ["display_order"],
            )

    return len(changed_providers)