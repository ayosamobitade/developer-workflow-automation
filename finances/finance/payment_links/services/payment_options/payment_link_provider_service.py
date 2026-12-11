from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.selectors.payment_options.payment_link_provider_selector import (
    get_active_payment_link_providers,
    get_available_payment_link_providers,
    get_featured_payment_link_providers,
    get_payment_link_provider_by_code,
    get_payment_link_provider_by_id,
    get_payment_link_provider_by_id_or_raise,
    get_payment_link_provider_choices,
    get_payment_link_provider_count,
    get_payment_link_provider_queryset,
    get_payment_link_providers,
    get_payment_link_providers_by_status,
    get_payment_link_providers_by_type,
    get_payment_link_providers_requiring_test_mode,
    get_payment_link_providers_supporting_currency,
    get_payment_link_providers_supporting_country,
    get_payment_link_providers_supporting_live_mode,
    get_payment_link_providers_supporting_payment_method,
    get_payment_link_providers_supporting_capability,
    payment_link_provider_exists,
)


class PaymentLinkProviderService:
    """
    Provide business operations for payment provider catalog records.

    Provider credentials and secret values must be managed by a dedicated
    secure credentials facility. This service only accepts the non-sensitive
    fields defined by the PaymentLinkProvider model.
    """

    UPDATABLE_FIELDS = {
        "code",
        "name",
        "display_name",
        "description",
        "provider_type",
        "environment",
        "website_url",
        "documentation_url",
        "logo_reference",
        "supported_currencies",
        "supported_countries",
        "supported_payment_methods",
        "capabilities",
        "configuration_schema",
        "metadata",
        "is_featured",
        "is_test_mode_supported",
        "is_live_mode_supported",
        "priority",
    }

    CREATE_FIELDS = UPDATABLE_FIELDS | {"status"}

    STATUS_VALUES = set(PaymentLinkProvider.Status.values)

    @staticmethod
    def get_queryset():
        """Return the base provider queryset."""
        return get_payment_link_provider_queryset()

    @staticmethod
    def get_by_id(provider_id: Any) -> PaymentLinkProvider | None:
        """Return a provider by primary key, or None if it does not exist."""
        return get_payment_link_provider_by_id(provider_id)

    @staticmethod
    def get_by_id_or_raise(provider_id: Any) -> PaymentLinkProvider:
        """Return a provider by primary key or raise DoesNotExist."""
        return get_payment_link_provider_by_id_or_raise(provider_id)

    @staticmethod
    def get_by_code(code: str) -> PaymentLinkProvider | None:
        """Return a provider by its unique code."""
        return get_payment_link_provider_by_code(code)

    @staticmethod
    def get_providers(**filters: Any):
        """Return providers matching the supplied selector filters."""
        return get_payment_link_providers(**filters)

    @staticmethod
    def get_active_providers(**filters: Any):
        """Return active providers matching the supplied filters."""
        return get_active_payment_link_providers(**filters)

    @staticmethod
    def get_available_providers(**filters: Any):
        """Return active providers available for a transaction context."""
        return get_available_payment_link_providers(**filters)

    @staticmethod
    def get_featured_providers(
        *,
        active_only: bool = True,
        provider_type: str | None = None,
    ):
        """Return featured providers."""
        return get_featured_payment_link_providers(
            active_only=active_only,
            provider_type=provider_type,
        )

    @staticmethod
    def get_providers_by_type(
        provider_type: str,
        *,
        active_only: bool = False,
    ):
        """Return providers belonging to a provider category."""
        return get_payment_link_providers_by_type(
            provider_type,
            active_only=active_only,
        )

    @staticmethod
    def get_providers_by_status(status: str):
        """Return providers matching an operational status."""
        return get_payment_link_providers_by_status(status)

    @staticmethod
    def get_providers_supporting_currency(
        currency: str,
        *,
        active_only: bool = True,
    ):
        """Return providers supporting a currency."""
        return get_payment_link_providers_supporting_currency(
            currency,
            active_only=active_only,
        )

    @staticmethod
    def get_providers_supporting_country(
        country_code: str,
        *,
        active_only: bool = True,
    ):
        """Return providers supporting a country."""
        return get_payment_link_providers_supporting_country(
            country_code,
            active_only=active_only,
        )

    @staticmethod
    def get_providers_supporting_payment_method(
        method_code: str,
        *,
        active_only: bool = True,
    ):
        """Return providers supporting a payment method."""
        return get_payment_link_providers_supporting_payment_method(
            method_code,
            active_only=active_only,
        )

    @staticmethod
    def get_providers_supporting_capability(
        capability: str,
        *,
        active_only: bool = True,
    ):
        """Return providers with a named capability enabled."""
        return get_payment_link_providers_supporting_capability(
            capability,
            active_only=active_only,
        )

    @staticmethod
    def get_providers_requiring_test_mode():
        """Return providers that support sandbox transactions."""
        return get_payment_link_providers_requiring_test_mode()

    @staticmethod
    def get_providers_supporting_live_mode():
        """Return providers that support production transactions."""
        return get_payment_link_providers_supporting_live_mode()

    @staticmethod
    def get_count(
        *,
        provider_type: str | None = None,
        status: str | None = None,
        is_featured: bool | None = None,
    ) -> int:
        """Count providers matching the supplied filters."""
        return get_payment_link_provider_count(
            provider_type=provider_type,
            status=status,
            is_featured=is_featured,
        )

    @staticmethod
    def exists(
        *,
        code: str | None = None,
        provider_id: Any = None,
        exclude_id: Any = None,
    ) -> bool:
        """Check whether a provider exists by code or primary key."""
        return payment_link_provider_exists(
            code=code,
            provider_id=provider_id,
            exclude_id=exclude_id,
        )

    @staticmethod
    def get_choices(
        *,
        active_only: bool = True,
        provider_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return safe provider data for selection controls."""
        return get_payment_link_provider_choices(
            active_only=active_only,
            provider_type=provider_type,
        )

    @classmethod
    @transaction.atomic
    def create(cls, **data: Any) -> PaymentLinkProvider:
        """
        Create and validate a provider.

        Only explicitly supported, non-sensitive model fields are accepted.
        """
        unexpected_fields = set(data) - cls.CREATE_FIELDS
        if unexpected_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied when creating a provider."
                    for field in sorted(unexpected_fields)
                }
            )

        provider = PaymentLinkProvider(**data)
        provider.full_clean()
        provider.save()

        return provider

    @classmethod
    @transaction.atomic
    def update(
        cls,
        provider_id: Any,
        **updates: Any,
    ) -> PaymentLinkProvider:
        """
        Update an existing provider using an explicit field allowlist.

        Status changes must use the dedicated lifecycle methods so that
        operational transitions remain explicit.
        """
        unexpected_fields = set(updates) - cls.UPDATABLE_FIELDS
        if unexpected_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this operation."
                    for field in sorted(unexpected_fields)
                }
            )

        provider = cls._get_locked_provider(provider_id)

        for field, value in updates.items():
            setattr(provider, field, value)

        provider.full_clean()
        provider.save()

        return provider

    @classmethod
    @transaction.atomic
    def activate(cls, provider_id: Any) -> PaymentLinkProvider:
        """Activate a provider."""
        return cls._change_status(
            provider_id,
            PaymentLinkProvider.Status.ACTIVE,
        )

    @classmethod
    @transaction.atomic
    def deactivate(cls, provider_id: Any) -> PaymentLinkProvider:
        """Deactivate a provider."""
        return cls._change_status(
            provider_id,
            PaymentLinkProvider.Status.INACTIVE,
        )

    @classmethod
    @transaction.atomic
    def put_into_maintenance(cls, provider_id: Any) -> PaymentLinkProvider:
        """Mark a provider as temporarily unavailable for maintenance."""
        return cls._change_status(
            provider_id,
            PaymentLinkProvider.Status.MAINTENANCE,
        )

    @classmethod
    @transaction.atomic
    def deprecate(cls, provider_id: Any) -> PaymentLinkProvider:
        """Mark a provider as deprecated."""
        return cls._change_status(
            provider_id,
            PaymentLinkProvider.Status.DEPRECATED,
        )

    @classmethod
    @transaction.atomic
    def delete(cls, provider_id: Any) -> None:
        """
        Delete a provider.

        Related-object protection is enforced by the model's database
        relationships and Django's deletion collector.
        """
        provider = cls._get_locked_provider(provider_id)
        provider.delete()

    @classmethod
    def _change_status(
        cls,
        provider_id: Any,
        status: str,
    ) -> PaymentLinkProvider:
        """Apply a validated operational status transition."""
        if status not in cls.STATUS_VALUES:
            raise ValidationError({"status": "Unsupported payment provider status."})

        provider = cls._get_locked_provider(provider_id)

        if provider.status == status:
            return provider

        provider.status = status
        provider.full_clean()
        provider.save(update_fields=["status", "updated_at"])

        return provider

    @staticmethod
    def _get_locked_provider(provider_id: Any) -> PaymentLinkProvider:
        """Retrieve and lock a provider row for a write operation."""
        if provider_id is None:
            raise ValidationError({"provider_id": "A provider ID is required."})

        try:
            return (
                PaymentLinkProvider.objects.select_for_update()
                .get(pk=provider_id)
            )
        except PaymentLinkProvider.DoesNotExist:
            raise