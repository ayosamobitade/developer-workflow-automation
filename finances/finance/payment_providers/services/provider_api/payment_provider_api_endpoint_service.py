from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_providers.models.provider_api.payment_provider_api_endpoint import (
    PaymentProviderAPIEndpoint,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_endpoint_selector import (
    get_payment_provider_api_endpoint_by_code,
    get_payment_provider_api_endpoint_by_id,
)


ENDPOINT_UPDATE_FIELDS = frozenset(
    {
        "code",
        "name",
        "description",
        "endpoint_url",
        "http_method",
        "environment",
        "api_version",
        "timeout_seconds",
        "retry_attempts",
        "retry_delay_seconds",
        "default_headers",
        "default_query_params",
        "is_active",
        "display_order",
        "metadata",
    }
)


@transaction.atomic
def create_payment_provider_api_endpoint(
    *,
    payment_provider,
    code: str,
    name: str,
    endpoint_url: str,
    **kwargs: Any,
) -> PaymentProviderAPIEndpoint:
    """
    Create and validate an API endpoint for a payment provider.

    Provider credentials, API keys, access tokens, and other secrets must
    remain in the provider credentials domain. Endpoint configuration must
    contain only non-sensitive request settings.
    """
    endpoint = PaymentProviderAPIEndpoint(
        payment_provider=payment_provider,
        code=code,
        name=name,
        endpoint_url=endpoint_url,
        **kwargs,
    )

    endpoint.full_clean()
    endpoint.save()

    return endpoint


@transaction.atomic
def update_payment_provider_api_endpoint(
    *,
    endpoint_id: UUID | str,
    **validated_data: Any,
) -> PaymentProviderAPIEndpoint:
    """
    Update an existing endpoint using an explicit set of editable fields.

    The endpoint is locked during the update to prevent concurrent writes
    from silently overwriting one another.
    """
    if not validated_data:
        raise ValidationError(
            "At least one field must be supplied for an endpoint update."
        )

    unsupported_fields = set(validated_data) - ENDPOINT_UPDATE_FIELDS

    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be updated through the endpoint service."
                for field in sorted(unsupported_fields)
            }
        )

    endpoint = (
        PaymentProviderAPIEndpoint.objects.select_for_update()
        .select_related("payment_provider")
        .filter(pk=endpoint_id)
        .first()
    )

    if endpoint is None:
        raise ValidationError(
            {"endpoint_id": "The requested payment provider API endpoint does not exist."}
        )

    for field, value in validated_data.items():
        setattr(endpoint, field, value)

    endpoint.full_clean()
    endpoint.save(update_fields=tuple(validated_data) + ("updated_at",))

    return endpoint


@transaction.atomic
def activate_payment_provider_api_endpoint(
    *,
    endpoint_id: UUID | str,
) -> PaymentProviderAPIEndpoint:
    """
    Activate an endpoint after validating its configuration and provider
    environment support.
    """
    endpoint = _get_endpoint_for_update(endpoint_id)

    endpoint.is_active = True
    endpoint.full_clean()
    endpoint.save(update_fields=("is_active", "updated_at"))

    return endpoint


@transaction.atomic
def deactivate_payment_provider_api_endpoint(
    *,
    endpoint_id: UUID | str,
) -> PaymentProviderAPIEndpoint:
    """
    Deactivate an endpoint without deleting its configuration.
    """
    endpoint = _get_endpoint_for_update(endpoint_id)

    if endpoint.is_active:
        endpoint.is_active = False
        endpoint.save(update_fields=("is_active", "updated_at"))

    return endpoint


@transaction.atomic
def delete_payment_provider_api_endpoint(
    *,
    endpoint_id: UUID | str,
) -> None:
    """
    Delete an endpoint configuration.

    Related provider records are protected by the model's foreign-key
    relationship and Django's deletion constraints.
    """
    endpoint = _get_endpoint_for_update(endpoint_id)
    endpoint.delete()


def get_or_raise_payment_provider_api_endpoint(
    *,
    endpoint_id: UUID | str,
) -> PaymentProviderAPIEndpoint:
    """
    Retrieve an endpoint by ID or raise a validation error when it does not
    exist.
    """
    endpoint = get_payment_provider_api_endpoint_by_id(endpoint_id)

    if endpoint is None:
        raise ValidationError(
            {"endpoint_id": "The requested payment provider API endpoint does not exist."}
        )

    return endpoint


def get_or_raise_payment_provider_api_endpoint_by_code(
    *,
    payment_provider_id: UUID | str,
    environment: str,
    code: str,
) -> PaymentProviderAPIEndpoint:
    """
    Retrieve an endpoint by provider, environment, and code.

    This lookup includes inactive endpoints. Use the operational resolver
    when an active endpoint is required.
    """
    endpoint = get_payment_provider_api_endpoint_by_code(
        payment_provider_id=payment_provider_id,
        environment=environment,
        code=code,
    )

    if endpoint is None:
        raise ValidationError(
            {
                "code": (
                    "No payment provider API endpoint matches the supplied "
                    "provider, environment, and code."
                )
            }
        )

    return endpoint


def resolve_payment_provider_api_endpoint(
    *,
    payment_provider_id: UUID | str,
    environment: str,
    code: str,
) -> PaymentProviderAPIEndpoint:
    """
    Resolve an active endpoint for an operational API request.

    Inactive endpoints are deliberately excluded. The provider must also
    support the requested environment.
    """
    normalized_environment = environment.strip().upper()

    if normalized_environment not in PaymentProviderAPIEndpoint.Environment.values:
        raise ValidationError(
            {"environment": "Select a valid endpoint environment."}
        )

    endpoint = get_payment_provider_api_endpoint_by_code(
        payment_provider_id=payment_provider_id,
        environment=normalized_environment,
        code=code,
    )

    if endpoint is None or not endpoint.is_active:
        raise ValidationError(
            {
                "endpoint": (
                    "No active payment provider API endpoint matches the "
                    "supplied provider, environment, and code."
                )
            }
        )

    provider = endpoint.payment_provider

    if normalized_environment == PaymentProviderAPIEndpoint.Environment.TEST:
        if not provider.is_test_mode_supported:
            raise ValidationError(
                {"environment": "This payment provider does not support test mode."}
            )
    elif normalized_environment == PaymentProviderAPIEndpoint.Environment.LIVE:
        if not provider.is_live_mode_supported:
            raise ValidationError(
                {"environment": "This payment provider does not support live mode."}
            )

    return endpoint


def _get_endpoint_for_update(
    endpoint_id: UUID | str,
) -> PaymentProviderAPIEndpoint:
    """
    Retrieve and lock an endpoint for a state-changing operation.

    This helper is intended to be called inside an atomic transaction.
    """
    endpoint = (
        PaymentProviderAPIEndpoint.objects.select_for_update()
        .select_related("payment_provider")
        .filter(pk=endpoint_id)
        .first()
    )

    if endpoint is None:
        raise ValidationError(
            {"endpoint_id": "The requested payment provider API endpoint does not exist."}
        )

    return endpoint