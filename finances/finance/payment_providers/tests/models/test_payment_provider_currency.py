from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)
from core.finance.payment_providers.tests.factories.payment_provider_currency_factory import (
    PaymentProviderCurrencyFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCurrencyFactory:
    def test_factory_creates_currency_with_valid_defaults(self):
        currency = PaymentProviderCurrencyFactory()

        assert isinstance(currency, PaymentProviderCurrency)
        assert currency.pk is not None
        assert currency.provider is not None
        assert currency.currency_code.isalpha()
        assert len(currency.currency_code) == 3
        assert currency.currency_name
        assert currency.decimal_places == 2
        assert currency.status == PaymentProviderCurrency.CurrencyStatus.PENDING
        assert currency.is_active is False
        assert currency.is_default is False
        assert currency.metadata == {}

    def test_factory_generates_unique_currency_codes(self):
        first = PaymentProviderCurrencyFactory()
        second = PaymentProviderCurrencyFactory(provider=first.provider)

        assert first.currency_code != second.currency_code

    def test_active_trait_creates_available_currency(self):
        currency = PaymentProviderCurrencyFactory(active=True)

        assert currency.is_active is True
        assert currency.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE
        assert currency.provider.is_active is True
        assert currency.provider.is_enabled is True
        assert currency.is_available is True

    def test_default_currency_trait_creates_active_default(self):
        currency = PaymentProviderCurrencyFactory(default_currency=True)

        assert currency.is_active is True
        assert currency.is_default is True
        assert currency.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE

    def test_with_limits_trait_sets_valid_transaction_limits(self):
        currency = PaymentProviderCurrencyFactory(with_limits=True)

        assert currency.minimum_transaction_amount == Decimal("1.000000")
        assert currency.maximum_transaction_amount == Decimal("100000.000000")

    def test_with_effective_period_trait_sets_valid_period(self):
        currency = PaymentProviderCurrencyFactory(
            with_effective_period=True
        )

        assert currency.effective_from < timezone.now()
        assert currency.effective_until > timezone.now()

    def test_with_metadata_trait_sets_nested_metadata(self):
        currency = PaymentProviderCurrencyFactory(with_metadata=True)

        assert currency.metadata["source"] == "factory"
        assert currency.metadata["configuration"]["enabled"] is True

    def test_operation_traits_set_expected_support(self):
        currency = PaymentProviderCurrencyFactory(payouts_only=True)

        assert currency.supports_collections is False
        assert currency.supports_payouts is True
        assert currency.supports_refunds is False


class TestPaymentProviderCurrencyModel:
    def test_creates_currency_with_uuid_primary_key(self):
        currency = PaymentProviderCurrencyFactory()

        assert currency.pk is not None
        assert str(currency.pk)
        assert currency._meta.pk.name == "id"

    def test_provider_relationship_uses_supported_currencies_related_name(self):
        currency = PaymentProviderCurrencyFactory()

        assert currency in currency.provider.supported_currencies.all()

    def test_string_representation_includes_currency_code_and_provider_name(self):
        currency = PaymentProviderCurrencyFactory(
            currency_code="USD",
            currency_name="US Dollar",
        )

        assert str(currency) == f"USD - {currency.provider.name}"

    def test_save_normalizes_currency_code_name_and_symbol(self):
        currency = PaymentProviderCurrencyFactory.build(
            currency_code=" usd ",
            currency_name=" US Dollar ",
            currency_symbol=" $ ",
        )

        currency.save()

        assert currency.currency_code == "USD"
        assert currency.currency_name == "US Dollar"
        assert currency.currency_symbol == "$"

    def test_currency_code_is_normalized_to_uppercase(self):
        currency = PaymentProviderCurrencyFactory.build(
            currency_code="ngn"
        )

        currency.save()

        assert currency.currency_code == "NGN"

    def test_currency_symbol_can_be_blank(self):
        currency = PaymentProviderCurrencyFactory(currency_symbol="")

        assert currency.currency_symbol == ""

    def test_model_has_expected_currency_status_choices(self):
        assert set(PaymentProviderCurrency.CurrencyStatus.values) == {
            "ACTIVE",
            "INACTIVE",
            "PENDING",
            "SUSPENDED",
            "RESTRICTED",
        }

    @pytest.mark.parametrize("decimal_places", [0, 1, 2, 3, 4, 5, 6])
    def test_accepts_supported_decimal_places(self, decimal_places):
        currency = PaymentProviderCurrencyFactory.build(
            decimal_places=decimal_places
        )

        currency.full_clean()

        assert currency.decimal_places == decimal_places

    def test_rejects_decimal_places_above_six(self):
        currency = PaymentProviderCurrencyFactory.build(decimal_places=7)

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "decimal_places" in exc_info.value.message_dict

    def test_rejects_negative_decimal_places(self):
        currency = PaymentProviderCurrencyFactory.build(decimal_places=-1)

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "decimal_places" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency_code",
        ["US", "USDD", "12A", "U$D", "ÉUR", "   "],
    )
    def test_rejects_invalid_currency_codes(self, currency_code):
        currency = PaymentProviderCurrencyFactory.build(
            currency_code=currency_code
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "currency_code" in exc_info.value.message_dict

    def test_rejects_empty_currency_name(self):
        currency = PaymentProviderCurrencyFactory.build(currency_name=" ")

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "currency_name" in exc_info.value.message_dict

    def test_rejects_negative_minimum_transaction_amount(self):
        currency = PaymentProviderCurrencyFactory.build(
            minimum_transaction_amount=Decimal("-1.000000")
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "minimum_transaction_amount" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "maximum_amount",
        [Decimal("0"), Decimal("-1.000000")],
    )
    def test_rejects_nonpositive_maximum_transaction_amount(
        self,
        maximum_amount,
    ):
        currency = PaymentProviderCurrencyFactory.build(
            maximum_transaction_amount=maximum_amount
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_accepts_zero_minimum_transaction_amount(self):
        currency = PaymentProviderCurrencyFactory(
            minimum_transaction_amount=Decimal("0.000000")
        )

        assert currency.minimum_transaction_amount == Decimal("0.000000")

    def test_rejects_maximum_amount_below_minimum_amount(self):
        currency = PaymentProviderCurrencyFactory.build(
            minimum_transaction_amount=Decimal("100.000000"),
            maximum_transaction_amount=Decimal("50.000000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_accepts_equal_minimum_and_maximum_amounts(self):
        currency = PaymentProviderCurrencyFactory(
            minimum_transaction_amount=Decimal("100.000000"),
            maximum_transaction_amount=Decimal("100.000000"),
        )

        assert (
            currency.maximum_transaction_amount
            == currency.minimum_transaction_amount
        )

    def test_rejects_effective_until_equal_to_effective_from(self):
        effective_at = timezone.now()
        currency = PaymentProviderCurrencyFactory.build(
            effective_from=effective_at,
            effective_until=effective_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_effective_until_before_effective_from(self):
        effective_at = timezone.now()
        currency = PaymentProviderCurrencyFactory.build(
            effective_from=effective_at,
            effective_until=effective_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_accepts_open_ended_effective_period(self):
        currency = PaymentProviderCurrencyFactory(
            effective_from=timezone.now(),
            effective_until=None,
        )

        assert currency.effective_from is not None
        assert currency.effective_until is None

    def test_rejects_non_dictionary_metadata(self):
        currency = PaymentProviderCurrencyFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_inactive_currency_cannot_be_default(self):
        currency = PaymentProviderCurrencyFactory.build(
            is_active=False,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "is_default" in exc_info.value.message_dict

    def test_active_currency_requires_active_status(self):
        currency = PaymentProviderCurrencyFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_active_currency_requires_active_provider(self):
        provider = PaymentProviderFactory(inactive=True)
        currency = PaymentProviderCurrencyFactory.build(
            provider=provider,
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "provider" in exc_info.value.message_dict

    def test_active_currency_requires_enabled_provider(self):
        provider = PaymentProviderFactory(disabled=True)
        currency = PaymentProviderCurrencyFactory.build(
            provider=provider,
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "provider" in exc_info.value.message_dict

    def test_active_currency_cannot_start_in_the_future(self):
        currency = PaymentProviderCurrencyFactory.build(
            active=True,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "effective_from" in exc_info.value.message_dict

    def test_active_currency_cannot_have_expired_effective_until(self):
        currency = PaymentProviderCurrencyFactory.build(
            active=True,
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_active_currency_must_support_a_primary_operation(self):
        currency = PaymentProviderCurrencyFactory.build(
            active=True,
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            currency.full_clean()

        assert "supports_collections" in exc_info.value.message_dict

    def test_active_currency_can_support_payouts_without_other_primary_operations(
        self,
    ):
        currency = PaymentProviderCurrencyFactory(
            active=True,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
        )

        assert currency.is_active is True
        assert currency.supports_payouts is True

    def test_active_default_currency_is_valid(self):
        currency = PaymentProviderCurrencyFactory(default_currency=True)

        assert currency.is_active is True
        assert currency.is_default is True
        assert currency.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE

    def test_duplicate_provider_currency_code_is_rejected(self):
        first = PaymentProviderCurrencyFactory(currency_code="USD")

        duplicate = PaymentProviderCurrencyFactory.build(
            provider=first.provider,
            currency_code="USD",
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert (
            "currency_code" in exc_info.value.message_dict
            or "__all__" in exc_info.value.message_dict
        )

    def test_same_currency_code_is_allowed_for_different_providers(self):
        first = PaymentProviderCurrencyFactory(currency_code="USD")
        second = PaymentProviderCurrencyFactory(currency_code="USD")

        assert first.provider_id != second.provider_id
        assert first.currency_code == second.currency_code

    def test_provider_cannot_be_deleted_while_currency_exists(self):
        currency = PaymentProviderCurrencyFactory()

        with pytest.raises(ProtectedError):
            currency.provider.delete()

    def test_created_at_and_updated_at_are_populated(self):
        currency = PaymentProviderCurrencyFactory()

        assert currency.created_at is not None
        assert currency.updated_at is not None

    def test_updated_at_changes_when_record_is_saved(self):
        currency = PaymentProviderCurrencyFactory()
        original_updated_at = currency.updated_at

        currency.currency_name = "Updated Currency"
        currency.save()

        currency.refresh_from_db()

        assert currency.updated_at >= original_updated_at
        assert currency.currency_name == "Updated Currency"

    def test_ordering_uses_provider_name_display_order_and_currency_name(self):
        ordering = PaymentProviderCurrency._meta.ordering

        assert ordering == [
            "provider__name",
            "display_order",
            "currency_name",
        ]

    def test_expected_database_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentProviderCurrency._meta.indexes
        }

        assert index_names == {
            "ppcur_provider_active_idx",
            "ppcur_provider_status_idx",
            "ppcur_code_active_idx",
            "ppcur_effective_period_idx",
        }

    def test_expected_database_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderCurrency._meta.constraints
        }

        assert constraint_names == {
            "ppcur_provider_currency_uniq",
            "ppcur_code_not_empty",
            "ppcur_name_not_empty",
            "ppcur_decimal_places_range",
            "ppcur_min_amount_nonnegative",
            "ppcur_max_amount_positive",
            "ppcur_valid_amount_range",
            "ppcur_valid_effective_period",
        }


class TestPaymentProviderCurrencyProperties:
    def test_currency_is_effective_when_no_effective_dates_are_set(self):
        currency = PaymentProviderCurrencyFactory(
            effective_from=None,
            effective_until=None,
        )

        assert currency.is_currently_effective is True

    def test_currency_is_effective_after_its_start_date(self):
        now = timezone.now()
        currency = PaymentProviderCurrencyFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        with patch(
            "core.finance.payment_providers.models.provider_coverage."
            "payment_provider_currency.timezone.now",
            return_value=now,
        ):
            assert currency.is_currently_effective is True

    def test_currency_is_not_effective_before_its_start_date(self):
        now = timezone.now()
        currency = PaymentProviderCurrencyFactory(
            effective_from=now + timedelta(seconds=1),
            effective_until=None,
        )

        with patch(
            "core.finance.payment_providers.models.provider_coverage."
            "payment_provider_currency.timezone.now",
            return_value=now,
        ):
            assert currency.is_currently_effective is False

    def test_currency_is_not_effective_at_or_after_its_expiration(self):
        now = timezone.now()
        currency = PaymentProviderCurrencyFactory(
            effective_from=None,
            effective_until=now,
        )

        with patch(
            "core.finance.payment_providers.models.provider_coverage."
            "payment_provider_currency.timezone.now",
            return_value=now,
        ):
            assert currency.is_currently_effective is False

    def test_available_currency_is_available(self):
        currency = PaymentProviderCurrencyFactory(active=True)

        assert currency.is_available is True

    def test_inactive_currency_is_not_available(self):
        currency = PaymentProviderCurrencyFactory()

        assert currency.is_available is False

    def test_active_currency_with_inactive_provider_is_not_available(self):
        currency = PaymentProviderCurrencyFactory(active=True)
        currency.provider.is_active = False

        assert currency.is_available is False

    def test_active_currency_with_disabled_provider_is_not_available(self):
        currency = PaymentProviderCurrencyFactory(active=True)
        currency.provider.is_enabled = False

        assert currency.is_available is False

    def test_active_currency_outside_effective_period_is_not_available(self):
        currency = PaymentProviderCurrencyFactory(
            active=True,
            effective_until=timezone.now() + timedelta(days=1),
        )
        currency.effective_until = timezone.now() - timedelta(seconds=1)

        assert currency.is_available is False

    def test_supported_operations_returns_enabled_operations_in_order(self):
        currency = PaymentProviderCurrencyFactory(
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )

        assert currency.supported_operations == (
            "collections",
            "payouts",
            "cross_border",
        )

    def test_supported_operations_returns_empty_tuple_when_none_are_supported(
        self,
    ):
        currency = PaymentProviderCurrencyFactory(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=False,
        )

        assert currency.supported_operations == ()

    def test_supported_operations_includes_all_supported_operations(self):
        currency = PaymentProviderCurrencyFactory(
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
        )

        assert currency.supported_operations == (
            "collections",
            "payouts",
            "refunds",
            "cross_border",
        )