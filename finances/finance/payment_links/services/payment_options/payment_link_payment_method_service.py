from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)
from core.finance.payment_links.selectors.payment_options.payment_link_payment_method_selector import (
    get_active_payment_link_payment_methods,
    get_available_payment_link_payment_methods,
    get_default_payment_link_payment_method,
    get_featured_payment_link_payment_methods,
    get_payment_link_payment_method_by_id,
    get_payment_link_payment_method_by_id_or_raise,
    get_payment_link_payment_method_choices,
    get_payment_link_payment_method_count,
    get_payment_link_payment_methods,
    get_payment_link_payment_methods_by_provider,
    get_payment_link_payment_methods_requiring_customer_action,
    get_recurring_payment_link_payment_methods,
    get_refundable_payment_link_payment_methods,
    payment_link_payment_method_exists,
)


class PaymentLinkPaymentMethodService:
    """
    Manage payment methods configured on payment links.

    This service owns payment-method creation, updates, availability
    transitions, default selection, and removal. Provider credentials and
    secrets must never be stored or returned by this service.
    """

    UPDATABLE_FIELDS = {
        "method_code",
        "name",
        "display_name",
        "description",
        "environment",
        "is_featured",
        "requires_customer_action",
        "supports_refunds",
        "supports_recurring",
        "minimum_amount",
        "maximum_amount",
        "configuration",
        "metadata",
        "priority",
    }

    STATUS_VALUES = set(PaymentLinkPaymentMethod.Status.values)

    @staticmethod
    def get_by_id(
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod | None:
        """Return a payment method by ID, or None when it does not exist."""
        return get_payment_link_payment_method_by_id(payment_method_id)

    @staticmethod
    def get_by_id_or_raise(
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Return a payment method by ID or raise DoesNotExist."""
        return get_payment_link_payment_method_by_id_or_raise(
            payment_method_id,
        )

    @staticmethod
    def list(
        **filters: Any,
    ):
        """Return payment methods matching the supplied selector filters."""
        return get_payment_link_payment_methods(**filters)

    @staticmethod
    def list_active(
        *,
        payment_link_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        context_id: UUID | str | None = None,
    ):
        """Return active methods whose providers are also active."""
        return get_active_payment_link_payment_methods(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @staticmethod
    def list_available(
        *,
        payment_link_id: UUID | str,
        environment: str | None = None,
        currency: str | None = None,
        amount: Decimal | None = None,
    ):
        """Return active methods matching the supplied checkout criteria."""
        return get_available_payment_link_payment_methods(
            payment_link_id=payment_link_id,
            environment=environment,
            currency=currency,
            amount=amount,
        )

    @staticmethod
    def get_default(
        payment_link_id: UUID | str,
        *,
        active_only: bool = True,
    ) -> PaymentLinkPaymentMethod | None:
        """Return the configured default method for a payment link."""
        return get_default_payment_link_payment_method(
            payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def list_featured(
        payment_link_id: UUID | str,
        *,
        active_only: bool = True,
    ):
        """Return featured methods configured for a payment link."""
        return get_featured_payment_link_payment_methods(
            payment_link_id=payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def list_by_provider(
        provider_id: UUID | str,
        *,
        status: str | None = None,
    ):
        """Return payment methods configured for a provider."""
        return get_payment_link_payment_methods_by_provider(
            provider_id,
            status=status,
        )

    @staticmethod
    def list_requiring_customer_action(
        *,
        payment_link_id: UUID | str | None = None,
        active_only: bool = True,
    ):
        """Return methods requiring an additional customer action."""
        return get_payment_link_payment_methods_requiring_customer_action(
            payment_link_id=payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def list_recurring(
        *,
        payment_link_id: UUID | str | None = None,
        active_only: bool = True,
    ):
        """Return methods supporting recurring payments."""
        return get_recurring_payment_link_payment_methods(
            payment_link_id=payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def list_refundable(
        *,
        payment_link_id: UUID | str | None = None,
        active_only: bool = True,
    ):
        """Return methods supporting refunds."""
        return get_refundable_payment_link_payment_methods(
            payment_link_id=payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def get_checkout_choices(
        payment_link_id: UUID | str,
        *,
        active_only: bool = True,
    ) -> list[dict[str, Any]]:
        """
        Return checkout presentation data.

        The selector deliberately excludes configuration and metadata, so
        sensitive integration settings are not exposed through this method.
        """
        return get_payment_link_payment_method_choices(
            payment_link_id=payment_link_id,
            active_only=active_only,
        )

    @staticmethod
    def count(
        *,
        payment_link_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        organization_id: UUID | str | None = None,
        status: str | None = None,
    ) -> int:
        """Count payment methods matching the supplied filters."""
        return get_payment_link_payment_method_count(
            payment_link_id=payment_link_id,
            provider_id=provider_id,
            organization_id=organization_id,
            status=status,
        )

    @staticmethod
    def exists(
        *,
        payment_link_id: UUID | str,
        provider_id: UUID | str,
        method_code: str,
        exclude_id: UUID | str | None = None,
    ) -> bool:
        """Check whether a method is already configured on a payment link."""
        return payment_link_payment_method_exists(
            payment_link_id=payment_link_id,
            provider_id=provider_id,
            method_code=method_code,
            exclude_id=exclude_id,
        )

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        payment_link_id: UUID | str,
        provider_id: UUID | str,
        method_code: str,
        name: str,
        **attributes: Any,
    ) -> PaymentLinkPaymentMethod:
        """
        Create a payment method after validating its relationships and rules.

        When the new method is marked as default, any existing active default
        for the same payment link is unset in the same transaction.
        """
        is_default = attributes.pop("is_default", False)
        status = attributes.pop(
            "status",
            PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        if status not in cls.STATUS_VALUES:
            raise ValidationError({"status": "Unsupported payment method status."})

        if is_default and status != PaymentLinkPaymentMethod.Status.ACTIVE:
            raise ValidationError(
                {"is_default": "Only an active payment method can be the default method."}
            )

        payment_link = cls._get_payment_link(payment_link_id)
        provider = cls._get_provider(provider_id)

        if is_default:
            cls._unset_existing_default(payment_link_id)

        payment_method = PaymentLinkPaymentMethod(
            payment_link=payment_link,
            provider=provider,
            method_code=method_code,
            name=name,
            status=status,
            is_default=is_default,
            **attributes,
        )

        if status == PaymentLinkPaymentMethod.Status.ACTIVE:
            payment_method.activated_at = (
                payment_method.activated_at or timezone.now()
            )

        payment_method.full_clean()
        payment_method.save()

        return payment_method

    @classmethod
    @transaction.atomic
    def update(
        cls,
        payment_method_id: UUID | str,
        *,
        **attributes: Any,
    ) -> PaymentLinkPaymentMethod:
        """
        Update editable payment-method fields.

        Relationship changes, status transitions, and default selection are
        intentionally handled by dedicated service operations.
        """
        payment_method = cls._get_locked_payment_method(payment_method_id)

        unsupported_fields = set(attributes) - cls.UPDATABLE_FIELDS
        if unsupported_fields:
            raise ValidationError(
                {
                    field: "This field cannot be changed through the update operation."
                    for field in sorted(unsupported_fields)
                }
            )

        if not attributes:
            return payment_method

        for field, value in attributes.items():
            setattr(payment_method, field, value)

        payment_method.full_clean()
        payment_method.save()

        return payment_method

    @classmethod
    @transaction.atomic
    def set_default(
        cls,
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Set an active payment method as the payment link's default."""
        payment_method = cls._get_locked_payment_method(payment_method_id)

        if payment_method.status != PaymentLinkPaymentMethod.Status.ACTIVE:
            raise ValidationError(
                {"status": "Only an active payment method can be the default method."}
            )

        if payment_method.provider.status != payment_method.provider.Status.ACTIVE:
            raise ValidationError(
                {"provider": "The payment method's provider must be active."}
            )

        cls._unset_existing_default(
            payment_method.payment_link_id,
            exclude_id=payment_method.pk,
        )

        payment_method.is_default = True
        payment_method.full_clean()
        payment_method.save()

        return payment_method

    @classmethod
    @transaction.atomic
    def clear_default(
        cls,
        payment_link_id: UUID | str,
    ) -> int:
        """Remove the default designation from all methods on a payment link."""
        return cls._unset_existing_default(payment_link_id)

    @classmethod
    @transaction.atomic
    def activate(
        cls,
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Activate a payment method after validating provider compatibility."""
        payment_method = cls._get_locked_payment_method(payment_method_id)

        payment_method.status = PaymentLinkPaymentMethod.Status.ACTIVE
        payment_method.activated_at = timezone.now()
        payment_method.deactivated_at = None

        payment_method.full_clean()
        payment_method.save()

        return payment_method

    @classmethod
    @transaction.atomic
    def deactivate(
        cls,
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Deactivate a payment method and remove its default designation."""
        return cls._change_status(
            payment_method_id,
            PaymentLinkPaymentMethod.Status.INACTIVE,
        )

    @classmethod
    @transaction.atomic
    def put_into_maintenance(
        cls,
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Mark a payment method as temporarily unavailable."""
        return cls._change_status(
            payment_method_id,
            PaymentLinkPaymentMethod.Status.MAINTENANCE,
        )

    @classmethod
    @transaction.atomic
    def deprecate(
        cls,
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        """Mark a payment method as deprecated."""
        return cls._change_status(
            payment_method_id,
            PaymentLinkPaymentMethod.Status.DEPRECATED,
        )

    @classmethod
    @transaction.atomic
    def delete(
        cls,
        payment_method_id: UUID | str,
    ) -> None:
        """Delete a payment method configuration."""
        payment_method = cls._get_locked_payment_method(payment_method_id)
        payment_method.delete()

    @classmethod
    @transaction.atomic
    def _change_status(
        cls,
        payment_method_id: UUID | str,
        status: str,
    ) -> PaymentLinkPaymentMethod:
        if status not in cls.STATUS_VALUES:
            raise ValidationError({"status": "Unsupported payment method status."})

        payment_method = cls._get_locked_payment_method(payment_method_id)

        payment_method.status = status

        if status == PaymentLinkPaymentMethod.Status.ACTIVE:
            payment_method.activated_at = timezone.now()
            payment_method.deactivated_at = None
        else:
            payment_method.is_default = False
            payment_method.deactivated_at = timezone.now()

        payment_method.full_clean()
        payment_method.save()

        return payment_method

    @staticmethod
    def _get_payment_link(payment_link_id: UUID | str):
        from core.finance.payment_links.models.core.payment_link import (
            PaymentLink,
        )

        try:
            return PaymentLink.objects.get(pk=payment_link_id)
        except PaymentLink.DoesNotExist as exc:
            raise ValidationError(
                {"payment_link": "The selected payment link does not exist."}
            ) from exc

    @staticmethod
    def _get_provider(provider_id: UUID | str):
        from core.finance.payment_links.models.payment_options.payment_link_provider import (
            PaymentLinkProvider,
        )

        try:
            return PaymentLinkProvider.objects.get(pk=provider_id)
        except PaymentLinkProvider.DoesNotExist as exc:
            raise ValidationError(
                {"provider": "The selected payment provider does not exist."}
            ) from exc

    @staticmethod
    def _get_locked_payment_method(
        payment_method_id: UUID | str,
    ) -> PaymentLinkPaymentMethod:
        try:
            return (
                PaymentLinkPaymentMethod.objects.select_for_update()
                .select_related("payment_link", "provider")
                .get(pk=payment_method_id)
            )
        except PaymentLinkPaymentMethod.DoesNotExist as exc:
            raise PaymentLinkPaymentMethod.DoesNotExist(
                f"Payment link payment method '{payment_method_id}' does not exist."
            ) from exc

    @staticmethod
    def _unset_existing_default(
        payment_link_id: UUID | str,
        *,
        exclude_id: UUID | str | None = None,
    ) -> int:
        """
        Unset any existing active default for a payment link.

        The update is restricted to the active default because inactive
        methods may retain a non-default historical configuration.
        """
        queryset = PaymentLinkPaymentMethod.objects.select_for_update().filter(
            payment_link_id=payment_link_id,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        if exclude_id is not None:
            queryset = queryset.exclude(pk=exclude_id)

        return queryset.update(
            is_default=False,
            updated_at=timezone.now(),
        )