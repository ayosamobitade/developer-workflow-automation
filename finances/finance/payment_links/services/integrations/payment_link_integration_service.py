from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)
from core.finance.payment_links.selectors.integrations.payment_link_integration_selector import (
    get_payment_link_integration_queryset,
    get_payment_link_integrations,
)


_UPDATEABLE_FIELDS = frozenset(
    {
        "payment_link",
        "payment_link_id",
        "provider",
        "integration_type",
        "name",
        "external_account_id",
        "external_reference",
        "status",
        "is_enabled",
        "is_primary",
        "configuration",
        "credentials_reference",
        "endpoint_url",
        "webhook_url",
        "expires_at",
        "created_by_id",
        "metadata",
    }
)


def _get_integration_for_update(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """Retrieve an integration while holding a database row lock."""
    try:
        return (
            get_payment_link_integration_queryset()
            .select_for_update()
            .get(pk=integration_id)
        )
    except PaymentLinkIntegration.DoesNotExist:
        raise ValidationError(
            {"integration": "The requested payment link integration does not exist."}
        ) from None


def _validate_payload(
    data: Mapping[str, Any],
    *,
    allowed_fields: frozenset[str],
) -> dict[str, Any]:
    """Validate and normalize a service input mapping."""
    if not isinstance(data, Mapping):
        raise ValidationError(
            {"data": "Service data must be a mapping."}
        )

    unsupported_fields = set(data.keys()) - allowed_fields
    if unsupported_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported fields: "
                    + ", ".join(sorted(str(field) for field in unsupported_fields))
                )
            }
        )

    return dict(data)


def _validate_integration(integration: PaymentLinkIntegration) -> None:
    """Run model validation and translate database constraint errors."""
    integration.full_clean()


def _save_integration(
    integration: PaymentLinkIntegration,
    *,
    update_fields: set[str] | None = None,
) -> PaymentLinkIntegration:
    """Validate and persist an integration."""
    _validate_integration(integration)

    if update_fields is None:
        integration.save()
    else:
        integration.save(
            update_fields=sorted(update_fields | {"updated_at"})
        )

    return integration


def _clear_primary_integrations(
    *,
    payment_link_id: UUID | str,
    provider: str,
    exclude_id: UUID | None = None,
) -> None:
    """Ensure that only one integration is primary per link and provider."""
    queryset = get_payment_link_integrations(
        payment_link_id=payment_link_id,
        provider=provider,
        is_primary=True,
    )

    if exclude_id is not None:
        queryset = queryset.exclude(pk=exclude_id)

    queryset.update(is_primary=False)


def _handle_integrity_error(error: IntegrityError) -> ValidationError:
    """Translate database integrity failures into service validation errors."""
    return ValidationError(
        {
            "integration": (
                "The integration could not be saved because it conflicts "
                "with an existing record or database constraint."
            )
        }
    )


def create_payment_link_integration(
    *,
    payment_link_id: UUID | str,
    provider: str,
    name: str,
    integration_type: str = PaymentLinkIntegration.IntegrationType.PAYMENT_PROCESSOR,
    external_account_id: str = "",
    external_reference: str = "",
    status: str = PaymentLinkIntegration.Status.PENDING,
    is_enabled: bool = True,
    is_primary: bool = False,
    configuration: dict[str, Any] | None = None,
    credentials_reference: str = "",
    endpoint_url: str = "",
    webhook_url: str = "",
    expires_at=None,
    created_by_id: UUID | str | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentLinkIntegration:
    """
    Create a payment link integration.

    When the new integration is primary, any existing primary integration
    for the same payment link and provider is demoted in the same transaction.
    """
    if not payment_link_id:
        raise ValidationError(
            {"payment_link_id": "A payment link is required."}
        )

    if not name or not name.strip():
        raise ValidationError(
            {"name": "An integration name is required."}
        )

    if configuration is not None and not isinstance(configuration, dict):
        raise ValidationError(
            {"configuration": "Integration configuration must be a dictionary."}
        )

    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Integration metadata must be a dictionary."}
        )

    integration = PaymentLinkIntegration(
        payment_link_id=payment_link_id,
        provider=provider,
        integration_type=integration_type,
        name=name.strip(),
        external_account_id=external_account_id or "",
        external_reference=external_reference or "",
        status=status,
        is_enabled=is_enabled,
        is_primary=is_primary,
        configuration=configuration if configuration is not None else {},
        credentials_reference=credentials_reference or "",
        endpoint_url=endpoint_url or "",
        webhook_url=webhook_url or "",
        expires_at=expires_at,
        created_by_id=created_by_id,
        metadata=metadata if metadata is not None else {},
    )

    try:
        with transaction.atomic():
            if is_primary:
                _clear_primary_integrations(
                    payment_link_id=payment_link_id,
                    provider=provider,
                )

            _save_integration(integration)

    except IntegrityError as error:
        raise _handle_integrity_error(error) from error

    return integration


def update_payment_link_integration(
    integration_id: UUID | str,
    *,
    data: Mapping[str, Any],
) -> PaymentLinkIntegration:
    """
    Update an integration using an explicit allowlist of mutable fields.

    Primary integration changes are coordinated with other integrations
    belonging to the resulting payment link and provider.
    """
    changes = _validate_payload(
        data,
        allowed_fields=_UPDATEABLE_FIELDS,
    )

    if not changes:
        raise ValidationError(
            {"data": "At least one field must be supplied for an update."}
        )

    if "name" in changes:
        name = changes["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValidationError(
                {"name": "An integration name is required."}
            )
        changes["name"] = name.strip()

    for field in ("configuration", "metadata"):
        if field in changes and not isinstance(changes[field], dict):
            raise ValidationError(
                {field: f"Integration {field} must be a dictionary."}
            )

    try:
        with transaction.atomic():
            integration = _get_integration_for_update(integration_id)

            old_payment_link_id = integration.payment_link_id
            old_provider = integration.provider

            for field, value in changes.items():
                setattr(integration, field, value)

            if integration.is_primary:
                _clear_primary_integrations(
                    payment_link_id=integration.payment_link_id,
                    provider=integration.provider,
                    exclude_id=integration.pk,
                )

            _save_integration(
                integration,
                update_fields=set(changes.keys()),
            )

            if (
                integration.is_primary
                and (
                    old_payment_link_id != integration.payment_link_id
                    or old_provider != integration.provider
                )
            ):
                _clear_primary_integrations(
                    payment_link_id=old_payment_link_id,
                    provider=old_provider,
                    exclude_id=integration.pk,
                )

    except IntegrityError as error:
        raise _handle_integrity_error(error) from error

    return integration


def delete_payment_link_integration(
    integration_id: UUID | str,
) -> None:
    """Delete a payment link integration."""
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)
        integration.delete()


def activate_payment_link_integration(
    integration_id: UUID | str,
    *,
    activated_at=None,
) -> PaymentLinkIntegration:
    """Activate an integration and clear any previous revocation timestamp."""
    try:
        with transaction.atomic():
            integration = _get_integration_for_update(integration_id)

            if integration.is_expired:
                raise ValidationError(
                    {"integration": "An expired integration cannot be activated."}
                )

            timestamp = activated_at or timezone.now()
            integration.activate(
                activated_at=timestamp,
                save=False,
            )

            _save_integration(
                integration,
                update_fields={
                    "status",
                    "activated_at",
                    "revoked_at",
                    "is_enabled",
                },
            )

    except IntegrityError as error:
        raise _handle_integrity_error(error) from error

    return integration


def deactivate_payment_link_integration(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """Disable an integration without changing its status or credentials."""
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)
        integration.deactivate(save=False)

        _save_integration(
            integration,
            update_fields={"is_enabled"},
        )

    return integration


def revoke_payment_link_integration(
    integration_id: UUID | str,
    *,
    revoked_at=None,
) -> PaymentLinkIntegration:
    """Revoke an integration and disable it."""
    try:
        with transaction.atomic():
            integration = _get_integration_for_update(integration_id)
            integration.revoke(
                revoked_at=revoked_at,
                save=False,
            )

            _save_integration(
                integration,
                update_fields={
                    "status",
                    "revoked_at",
                    "is_enabled",
                },
            )

    except IntegrityError as error:
        raise _handle_integrity_error(error) from error

    return integration


def set_primary_payment_link_integration(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """
    Set an integration as primary for its payment link and provider.

    Any existing primary integration for the same provider and payment link
    is demoted atomically.
    """
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)

        _clear_primary_integrations(
            payment_link_id=integration.payment_link_id,
            provider=integration.provider,
            exclude_id=integration.pk,
        )

        integration.is_primary = True
        _save_integration(
            integration,
            update_fields={"is_primary"},
        )

    return integration


def clear_primary_payment_link_integration(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """Remove the primary designation from an integration."""
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)

        if integration.is_primary:
            integration.is_primary = False
            _save_integration(
                integration,
                update_fields={"is_primary"},
            )

    return integration


def record_payment_link_integration_success(
    integration_id: UUID | str,
    *,
    occurred_at=None,
) -> PaymentLinkIntegration:
    """Record a successful operation and clear the previous error."""
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)

        integration.record_success(
            occurred_at=occurred_at,
            save=False,
        )

        _save_integration(
            integration,
            update_fields={
                "last_success_at",
                "last_error",
            },
        )

    return integration


def record_payment_link_integration_failure(
    integration_id: UUID | str,
    error: str,
    *,
    occurred_at=None,
) -> PaymentLinkIntegration:
    """Record an integration failure and its associated error message."""
    if error is None or not str(error).strip():
        raise ValidationError(
            {"error": "A non-empty failure description is required."}
        )

    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)

        integration.record_failure(
            error=str(error),
            occurred_at=occurred_at,
            save=False,
        )

        _save_integration(
            integration,
            update_fields={
                "last_failure_at",
                "last_error",
            },
        )

    return integration


def mark_payment_link_integration_verified(
    integration_id: UUID | str,
    *,
    verified_at=None,
) -> PaymentLinkIntegration:
    """Record a successful verification timestamp."""
    with transaction.atomic():
        integration = _get_integration_for_update(integration_id)

        integration.mark_verified(
            verified_at=verified_at,
            save=False,
        )

        _save_integration(
            integration,
            update_fields={"last_verified_at"},
        )

    return integration


def update_payment_link_integration_configuration(
    integration_id: UUID | str,
    *,
    configuration: dict[str, Any],
) -> PaymentLinkIntegration:
    """Replace the non-sensitive provider configuration."""
    if not isinstance(configuration, dict):
        raise ValidationError(
            {"configuration": "Integration configuration must be a dictionary."}
        )

    return update_payment_link_integration(
        integration_id,
        data={"configuration": configuration},
    )


def update_payment_link_integration_credentials_reference(
    integration_id: UUID | str,
    *,
    credentials_reference: str,
) -> PaymentLinkIntegration:
    """Update the reference to credentials held in secure storage."""
    if not isinstance(credentials_reference, str):
        raise ValidationError(
            {
                "credentials_reference": (
                    "The credentials reference must be a string."
                )
            }
        )

    return update_payment_link_integration(
        integration_id,
        data={"credentials_reference": credentials_reference},
    )


def extend_payment_link_integration_expiration(
    integration_id: UUID | str,
    *,
    expires_at,
) -> PaymentLinkIntegration:
    """Set or extend the integration expiration timestamp."""
    if expires_at is not None and expires_at <= timezone.now():
        raise ValidationError(
            {"expires_at": "The expiration timestamp must be in the future."}
        )

    return update_payment_link_integration(
        integration_id,
        data={"expires_at": expires_at},
    )


def clear_payment_link_integration_expiration(
    integration_id: UUID | str,
) -> PaymentLinkIntegration:
    """Remove an integration's expiration timestamp."""
    return update_payment_link_integration(
        integration_id,
        data={"expires_at": None},
    )


def get_or_create_payment_link_integration(
    *,
    payment_link_id: UUID | str,
    provider: str,
    name: str,
    external_account_id: str = "",
    defaults: Mapping[str, Any] | None = None,
) -> tuple[PaymentLinkIntegration, bool]:
    """
    Retrieve an existing provider-account integration or create one.

    The lookup is scoped to the payment link, provider, and external account.
    An empty external account identifier is treated as a non-unique value,
    consistent with the model's conditional unique constraint.
    """
    if not external_account_id:
        raise ValidationError(
            {
                "external_account_id": (
                    "An external account identifier is required for "
                    "get-or-create operations."
                )
            }
        )

    creation_data = _validate_payload(
        defaults or {},
        allowed_fields=frozenset(
            {
                "integration_type",
                "external_reference",
                "status",
                "is_enabled",
                "is_primary",
                "configuration",
                "credentials_reference",
                "endpoint_url",
                "webhook_url",
                "expires_at",
                "created_by_id",
                "metadata",
            }
        ),
    )

    try:
        with transaction.atomic():
            existing = (
                get_payment_link_integrations(
                    payment_link_id=payment_link_id,
                    provider=provider,
                    external_account_id=external_account_id,
                )
                .select_for_update()
                .first()
            )

            if existing is not None:
                return existing, False

            integration = create_payment_link_integration(
                payment_link_id=payment_link_id,
                provider=provider,
                name=name,
                external_account_id=external_account_id,
                **creation_data,
            )

    except IntegrityError as error:
        raise _handle_integrity_error(error) from error

    return integration, True