from decimal import Decimal

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_currency_selector import (
    filter_payment_provider_currencies,
    get_active_payment_provider_currencies,
    get_available_payment_provider_currencies,
    get_default_payment_provider_currencies,
    get_effective_payment_provider_currencies,
    get_expired_payment_provider_currencies,
    get_future_payment_provider_currencies,
    get_payment_provider_currencies,
    get_payment_provider_currencies_by_code,
    get_payment_provider_currencies_by_decimal_places,
    get_payment_provider_currencies_by_name,
    get_payment_provider_currencies_by_provider,
    get_payment_provider_currencies_by_status,
    get_payment_provider_currencies_by_transaction_amount,
    get_payment_provider_currencies_for_operation,
    get_payment_provider_currencies_supporting_collections,
    get_payment_provider_currencies_supporting_cross_border,
    get_payment_provider_currencies_supporting_payouts,
    get_payment_provider_currencies_supporting_refunds,
    get_payment_provider_currencies_with_complete_transaction_limits,
    get_payment_provider_currencies_with_transaction_limits,
    get_payment_provider_currency_by_id,
    get_payment_provider_currency_by_provider_and_code,
    get_payment_provider_currency_by_code,
    get_payment_provider_currency_count,
    get_payment_provider_currency_count_by_code,
    get_payment_provider_currency_count_by_provider,
    get_payment_provider_currency_count_by_status,
    get_payment_provider_currency_decimal_place_counts,
    get_payment_provider_currency_default_count,
    get_payment_provider_currency_display_list,
    get_payment_provider_currency_display_order,
    get_payment_provider_currency_operation_counts,
    get_payment_provider_currency_status_counts,
    payment_provider_currency_exists,
    payment_provider_currency_is_available,
    search_payment_provider_currencies,
)


class PaymentProviderCurrencyService:
    """Application services for managing provider currency configurations."""

    MODEL = PaymentProviderCurrency

    UPDATEABLE_FIELDS = {
        "provider",
        "currency_code",
        "currency_name",
        "currency_symbol",
        "decimal_places",
        "status",
        "is_active",
        "is_default",
        "supports_collections",
        "supports_payouts",
        "supports_refunds",
        "supports_cross_border",
        "minimum_transaction_amount",
        "maximum_transaction_amount",
        "effective_from",
        "effective_until",
        "display_order",
        "metadata",
    }

    @staticmethod
    def _normalize_uuid(value, *, field="id"):
        """Normalize UUID-like identifiers and raise a field validation error."""
        if value is None:
            raise ValidationError({field: "A valid identifier is required."})

        try:
            return value if hasattr(value, "hex") else PaymentProviderCurrency._meta.pk.to_python(value)
        except (TypeError, ValueError, ValidationError):
            raise ValidationError({field: "A valid identifier is required."})

    @staticmethod
    def _normalize_currency_code(currency_code):
        if not isinstance(currency_code, str) or not currency_code.strip():
            raise ValidationError(
                {"currency_code": "A currency code is required."}
            )
        return currency_code.strip().upper()

    @classmethod
    def _get_instance(cls, currency, *, for_update=False):
        """Resolve a model instance or primary key to a currency record."""
        if isinstance(currency, cls.MODEL):
            if currency.pk is None:
                raise ValidationError(
                    {"currency": "The currency configuration has not been saved."}
                )
            queryset = cls.MODEL.objects
            if for_update:
                queryset = queryset.select_for_update()
            try:
                return queryset.get(pk=currency.pk)
            except cls.MODEL.DoesNotExist:
                raise ValidationError(
                    {"currency": "The currency configuration does not exist."}
                )

        currency_id = cls._normalize_uuid(currency)
        queryset = cls.MODEL.objects
        if for_update:
            queryset = queryset.select_for_update()

        try:
            return queryset.get(pk=currency_id)
        except cls.MODEL.DoesNotExist:
            raise ValidationError(
                {"currency": "The currency configuration does not exist."}
            )

    @classmethod
    def _save_instance(cls, instance, *, force_insert=False):
        """Validate and persist a currency configuration."""
        try:
            instance.full_clean()
            if force_insert:
                instance.save(force_insert=True)
            else:
                instance.save()
        except IntegrityError as exc:
            raise ValidationError(
                {"currency": "The currency configuration conflicts with an existing record."}
            ) from exc
        return instance

    @classmethod
    @transaction.atomic
    def create_currency(cls, *, provider, currency_code, currency_name, **kwargs):
        """
        Create a provider currency configuration.

        Model validation remains authoritative for currency rules, provider
        eligibility, effective dates, transaction limits, and operation support.
        """
        if provider is None:
            raise ValidationError({"provider": "A payment provider is required."})

        normalized_code = cls._normalize_currency_code(currency_code)

        if payment_provider_currency_exists(
            provider.pk,
            normalized_code,
        ):
            raise ValidationError(
                {
                    "currency_code": (
                        "This provider already has a configuration for this currency."
                    )
                }
            )

        unexpected_fields = set(kwargs) - (
            cls.UPDATEABLE_FIELDS - {"provider", "currency_code", "currency_name"}
        )
        if unexpected_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied when creating a currency."
                    for field in sorted(unexpected_fields)
                }
            )

        currency = cls.MODEL(
            provider=provider,
            currency_code=normalized_code,
            currency_name=currency_name,
            **kwargs,
        )
        return cls._save_instance(currency, force_insert=True)

    @classmethod
    @transaction.atomic
    def update_currency(cls, currency, *, changes=None, **kwargs):
        """
        Update editable currency configuration fields.

        Accepts either a changes dictionary or keyword field values. Immutable
        identity and timestamp fields are not writable through this service.
        """
        updates = {}
        if changes is not None:
            if not isinstance(changes, dict):
                raise ValidationError(
                    {"changes": "Updates must be supplied as a dictionary."}
                )
            updates.update(changes)
        updates.update(kwargs)

        if not updates:
            return cls._get_instance(currency)

        invalid_fields = set(updates) - cls.UPDATEABLE_FIELDS
        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in sorted(invalid_fields)
                }
            )

        instance = cls._get_instance(currency, for_update=True)

        if "currency_code" in updates:
            updates["currency_code"] = cls._normalize_currency_code(
                updates["currency_code"]
            )

        for field, value in updates.items():
            setattr(instance, field, value)

        if instance.is_default and not instance.is_active:
            raise ValidationError(
                {"is_default": "An inactive currency cannot be the provider default."}
            )

        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def activate_currency(cls, currency):
        """Activate a currency after validating its configuration and provider."""
        instance = cls._get_instance(currency, for_update=True)

        instance.status = cls.MODEL.CurrencyStatus.ACTIVE
        instance.is_active = True

        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def deactivate_currency(cls, currency):
        """Deactivate a currency and remove its default designation."""
        instance = cls._get_instance(currency, for_update=True)

        instance.is_active = False
        instance.is_default = False

        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def change_currency_status(cls, currency, status):
        """Change the lifecycle status of a currency configuration."""
        valid_statuses = {
            value for value, _label in cls.MODEL.CurrencyStatus.choices
        }
        if status not in valid_statuses:
            raise ValidationError({"status": "Unsupported currency status."})

        instance = cls._get_instance(currency, for_update=True)
        instance.status = status

        if status != cls.MODEL.CurrencyStatus.ACTIVE:
            instance.is_active = False
            instance.is_default = False

        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def set_default_currency(cls, currency):
        """
        Designate an active currency as the provider's default.

        Existing default designations for the same provider are cleared within
        the transaction before the requested currency is saved.
        """
        instance = cls._get_instance(currency, for_update=True)

        if not instance.is_active:
            raise ValidationError(
                {"is_default": "Only an active currency can be the provider default."}
            )

        if instance.status != cls.MODEL.CurrencyStatus.ACTIVE:
            raise ValidationError(
                {
                    "status": (
                        "Only a currency with ACTIVE status can be the provider default."
                    )
                }
            )

        if not instance.is_currently_effective:
            raise ValidationError(
                {
                    "effective_from": (
                        "Only a currently effective currency can be the provider default."
                    )
                }
            )

        if not instance.provider.is_active or not instance.provider.is_enabled:
            raise ValidationError(
                {
                    "provider": (
                        "The provider must be active and enabled to set a default currency."
                    )
                }
            )

        cls.MODEL.objects.select_for_update().filter(
            provider_id=instance.provider_id,
            is_default=True,
        ).exclude(pk=instance.pk).update(is_default=False)

        instance.is_default = True
        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def clear_default_currency(cls, currency):
        """Remove the default designation from a currency configuration."""
        instance = cls._get_instance(currency, for_update=True)

        if not instance.is_default:
            return instance

        instance.is_default = False
        return cls._save_instance(instance)

    @classmethod
    @transaction.atomic
    def delete_currency(cls, currency):
        """Delete a currency configuration."""
        instance = cls._get_instance(currency, for_update=True)
        instance.delete()
        return True

    @classmethod
    def get_currency(cls, currency_id):
        """Retrieve a currency configuration by primary key."""
        normalized_id = cls._normalize_uuid(currency_id)
        return get_payment_provider_currency_by_id(normalized_id)

    @classmethod
    def get_currency_by_provider_and_code(cls, provider_id, currency_code):
        """Retrieve a provider currency by provider identifier and currency code."""
        if provider_id is None:
            return None

        normalized_code = cls._normalize_currency_code(currency_code)
        return get_payment_provider_currency_by_provider_and_code(
            provider_id,
            normalized_code,
        )

    @classmethod
    def get_currency_by_code(cls, currency_code):
        """Retrieve the first matching currency configuration across providers."""
        if not currency_code or not currency_code.strip():
            return None
        return get_payment_provider_currency_by_code(
            cls._normalize_currency_code(currency_code)
        )

    @classmethod
    def list_currencies(cls):
        """Return all provider currency configurations."""
        return get_payment_provider_currencies()

    @classmethod
    def list_provider_currencies(cls, provider_id):
        """Return currency configurations belonging to a provider."""
        if provider_id is None:
            return cls.MODEL.objects.none()
        return get_payment_provider_currencies_by_provider(provider_id)

    @classmethod
    def list_active_currencies(cls):
        """Return records marked active with ACTIVE status."""
        return get_active_payment_provider_currencies()

    @classmethod
    def list_available_currencies(
        cls,
        *,
        provider_id=None,
        currency_code=None,
        operation=None,
        is_default=None,
    ):
        """Return currencies currently usable for the requested criteria."""
        if currency_code is not None:
            currency_code = cls._normalize_currency_code(currency_code)

        return get_available_payment_provider_currencies(
            provider_id=provider_id,
            currency_code=currency_code,
            operation=operation,
            is_default=is_default,
        )

    @classmethod
    def list_currencies_by_status(cls, status):
        """Return currency configurations matching a lifecycle status."""
        return get_payment_provider_currencies_by_status(status)

    @classmethod
    def list_currencies_by_code(cls, currency_code):
        """Return all configurations matching a normalized currency code."""
        if not currency_code or not currency_code.strip():
            return cls.MODEL.objects.none()
        return get_payment_provider_currencies_by_code(
            cls._normalize_currency_code(currency_code)
        )

    @classmethod
    def list_currencies_by_name(cls, currency_name):
        """Return configurations whose currency name contains the supplied text."""
        return get_payment_provider_currencies_by_name(currency_name)

    @classmethod
    def list_default_currencies(cls, provider_id=None):
        """Return currencies designated as provider defaults."""
        return get_default_payment_provider_currencies(provider_id)

    @classmethod
    def list_effective_currencies(cls, provider_id=None):
        """Return currencies whose configured effective period includes now."""
        return get_effective_payment_provider_currencies(provider_id)

    @classmethod
    def list_expired_currencies(cls, provider_id=None):
        """Return currencies whose effective expiration has passed."""
        return get_expired_payment_provider_currencies(provider_id)

    @classmethod
    def list_future_currencies(cls, provider_id=None):
        """Return currencies whose effective start is in the future."""
        return get_future_payment_provider_currencies(provider_id)

    @classmethod
    def list_currencies_supporting_collections(cls, provider_id=None):
        return get_payment_provider_currencies_supporting_collections(provider_id)

    @classmethod
    def list_currencies_supporting_payouts(cls, provider_id=None):
        return get_payment_provider_currencies_supporting_payouts(provider_id)

    @classmethod
    def list_currencies_supporting_refunds(cls, provider_id=None):
        return get_payment_provider_currencies_supporting_refunds(provider_id)

    @classmethod
    def list_currencies_supporting_cross_border(cls, provider_id=None):
        return get_payment_provider_currencies_supporting_cross_border(provider_id)

    @classmethod
    def list_currencies_for_operation(
        cls,
        operation,
        *,
        provider_id=None,
        available_only=False,
    ):
        """Return currencies supporting a payment operation."""
        return get_payment_provider_currencies_for_operation(
            operation,
            provider_id=provider_id,
            available_only=available_only,
        )

    @classmethod
    def search_currencies(cls, search_term):
        """Search currency code, name, symbol, status, or provider details."""
        return search_payment_provider_currencies(search_term)

    @classmethod
    def filter_currencies(
        cls,
        queryset=None,
        *,
        provider_id=None,
        currency_code=None,
        currency_name=None,
        currency_symbol=None,
        status=None,
        is_active=None,
        is_default=None,
        decimal_places=None,
        supports_collections=None,
        supports_payouts=None,
        supports_refunds=None,
        supports_cross_border=None,
        effective_only=False,
        available_only=False,
        operation=None,
    ):
        """Apply the selector's supported currency filters."""
        if currency_code:
            currency_code = cls._normalize_currency_code(currency_code)

        return filter_payment_provider_currencies(
            queryset,
            provider_id=provider_id,
            currency_code=currency_code,
            currency_name=currency_name,
            currency_symbol=currency_symbol,
            status=status,
            is_active=is_active,
            is_default=is_default,
            decimal_places=decimal_places,
            supports_collections=supports_collections,
            supports_payouts=supports_payouts,
            supports_refunds=supports_refunds,
            supports_cross_border=supports_cross_border,
            effective_only=effective_only,
            available_only=available_only,
            operation=operation,
        )

    @classmethod
    def get_currency_count(cls, provider_id=None):
        return get_payment_provider_currency_count(provider_id)

    @classmethod
    def get_currency_count_by_status(cls, provider_id=None):
        return get_payment_provider_currency_count_by_status(provider_id)

    @classmethod
    def get_currency_count_by_code(cls, provider_id=None):
        return get_payment_provider_currency_count_by_code(provider_id)

    @classmethod
    def get_currency_count_by_provider(cls):
        return get_payment_provider_currency_count_by_provider()

    @classmethod
    def get_currency_status_counts(cls, provider_id=None):
        return get_payment_provider_currency_status_counts(provider_id)

    @classmethod
    def get_currency_operation_counts(cls, provider_id=None):
        return get_payment_provider_currency_operation_counts(provider_id)

    @classmethod
    def get_default_currency_count(cls, provider_id=None):
        return get_payment_provider_currency_default_count(provider_id)

    @classmethod
    def get_decimal_place_counts(cls, provider_id=None):
        return get_payment_provider_currency_decimal_place_counts(provider_id)

    @classmethod
    def currency_exists(cls, provider_id, currency_code):
        if not currency_code or not currency_code.strip():
            return False
        return payment_provider_currency_exists(
            provider_id,
            cls._normalize_currency_code(currency_code),
        )

    @classmethod
    def is_currency_available(
        cls,
        provider_id,
        currency_code,
        operation=None,
    ):
        if not currency_code or not currency_code.strip():
            return False

        return payment_provider_currency_is_available(
            provider_id,
            cls._normalize_currency_code(currency_code),
            operation=operation,
        )

    @classmethod
    def get_display_list(
        cls,
        provider_id=None,
        *,
        active_only=False,
        available_only=False,
    ):
        return get_payment_provider_currency_display_list(
            provider_id,
            active_only=active_only,
            available_only=available_only,
        )

    @classmethod
    def get_display_order(cls, provider_id):
        return get_payment_provider_currency_display_order(provider_id)

    @classmethod
    def list_currencies_with_transaction_limits(cls, provider_id=None):
        return get_payment_provider_currencies_with_transaction_limits(
            provider_id
        )

    @classmethod
    def list_currencies_with_complete_transaction_limits(cls, provider_id=None):
        return get_payment_provider_currencies_with_complete_transaction_limits(
            provider_id
        )

    @classmethod
    def list_currencies_for_transaction_amount(cls, amount, provider_id=None):
        if amount is not None:
            try:
                amount = Decimal(str(amount))
            except (TypeError, ValueError, ArithmeticError):
                raise ValidationError(
                    {"amount": "A valid transaction amount is required."}
                )

        return get_payment_provider_currencies_by_transaction_amount(
            amount,
            provider_id,
        )

    @classmethod
    def list_currencies_by_decimal_places(cls, decimal_places, provider_id=None):
        if not isinstance(decimal_places, int) or not 0 <= decimal_places <= 6:
            raise ValidationError(
                {
                    "decimal_places": (
                        "Decimal places must be an integer between 0 and 6."
                    )
                }
            )

        return get_payment_provider_currencies_by_decimal_places(
            decimal_places,
            provider_id,
        )