from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)
from core.finance.payment_providers.services.provider_coverage.payment_provider_currency_service import (
    PaymentProviderCurrencyService,
)
from core.finance.payment_providers.tests.factories.payment_provider_currency_factory import (
    PaymentProviderCurrencyFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCurrencyServiceCreation:
    def test_create_currency_with_required_fields(self):
        provider = PaymentProviderFactory.create(enabled=True)

        currency = PaymentProviderCurrencyService.create_currency(
            provider=provider,
            currency_code=" usd ",
            currency_name=" US Dollar ",
        )

        assert currency.pk is not None
        assert currency.provider == provider
        assert currency.currency_code == "USD"
        assert currency.currency_name == "US Dollar"
        assert currency.status == PaymentProviderCurrency.CurrencyStatus.PENDING
        assert currency.is_active is False
        assert currency.is_default is False

    def test_create_currency_accepts_supported_configuration_fields(self):
        provider = PaymentProviderFactory.create(enabled=True)
        effective_from = timezone.now() - timedelta(days=1)

        currency = PaymentProviderCurrencyService.create_currency(
            provider=provider,
            currency_code="EUR",
            currency_name="Euro",
            currency_symbol="€",
            decimal_places=2,
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
            minimum_transaction_amount=Decimal("1.000000"),
            maximum_transaction_amount=Decimal("5000.000000"),
            effective_from=effective_from,
            display_order=5,
            metadata={"region": "EU"},
        )

        assert currency.currency_symbol == "€"
        assert currency.decimal_places == 2
        assert currency.supports_payouts is True
        assert currency.supports_refunds is False
        assert currency.supports_cross_border is True
        assert currency.minimum_transaction_amount == Decimal("1.000000")
        assert currency.maximum_transaction_amount == Decimal("5000.000000")
        assert currency.effective_from == effective_from
        assert currency.display_order == 5
        assert currency.metadata == {"region": "EU"}

    def test_create_currency_requires_provider(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=None,
                currency_code="USD",
                currency_name="US Dollar",
            )

        assert "provider" in exc_info.value.message_dict

    @pytest.mark.parametrize("currency_code", [None, "", "   ", 123])
    def test_create_currency_requires_string_currency_code(self, currency_code):
        provider = PaymentProviderFactory.create(enabled=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=provider,
                currency_code=currency_code,
                currency_name="US Dollar",
            )

        assert "currency_code" in exc_info.value.message_dict

    def test_create_currency_rejects_duplicate_provider_currency(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=provider,
                currency_code=" usd ",
                currency_name="US Dollar",
            )

        assert "currency_code" in exc_info.value.message_dict

    def test_create_currency_allows_same_code_for_different_providers(self):
        first_provider = PaymentProviderFactory.create(enabled=True)
        second_provider = PaymentProviderFactory.create(enabled=True)

        first = PaymentProviderCurrencyService.create_currency(
            provider=first_provider,
            currency_code="USD",
            currency_name="US Dollar",
        )
        second = PaymentProviderCurrencyService.create_currency(
            provider=second_provider,
            currency_code="USD",
            currency_name="US Dollar",
        )

        assert first.currency_code == second.currency_code
        assert first.provider_id != second.provider_id

    def test_create_currency_rejects_fields_not_allowed_during_creation(self):
        provider = PaymentProviderFactory.create(enabled=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=provider,
                currency_code="USD",
                currency_name="US Dollar",
                created_at=timezone.now(),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_create_currency_rejects_invalid_model_configuration(self):
        provider = PaymentProviderFactory.create(enabled=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=provider,
                currency_code="US",
                currency_name="US Dollar",
            )

        assert "currency_code" in exc_info.value.message_dict

    def test_create_currency_rejects_non_dictionary_metadata(self):
        provider = PaymentProviderFactory.create(enabled=True)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.create_currency(
                provider=provider,
                currency_code="USD",
                currency_name="US Dollar",
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict


class TestPaymentProviderCurrencyServiceUpdates:
    def test_update_currency_accepts_model_instance(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
            currency_name="US Dollar",
        )

        updated = PaymentProviderCurrencyService.update_currency(
            currency,
            currency_name="United States Dollar",
            currency_symbol="$",
        )

        assert updated.currency_name == "United States Dollar"
        assert updated.currency_symbol == "$"

    def test_update_currency_accepts_primary_key(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )

        updated = PaymentProviderCurrencyService.update_currency(
            str(currency.pk),
            changes={"currency_name": "American Dollar"},
        )

        assert updated.pk == currency.pk
        assert updated.currency_name == "American Dollar"

    def test_update_currency_accepts_changes_dictionary_and_keyword_values(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )

        updated = PaymentProviderCurrencyService.update_currency(
            currency.pk,
            changes={
                "currency_name": "US Dollar",
                "currency_symbol": "$",
            },
            decimal_places=2,
            metadata={"source": "updated"},
        )

        assert updated.currency_name == "US Dollar"
        assert updated.currency_symbol == "$"
        assert updated.decimal_places == 2
        assert updated.metadata == {"source": "updated"}

    def test_update_currency_normalizes_currency_code(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_code="USD",
        )

        updated = PaymentProviderCurrencyService.update_currency(
            currency,
            currency_code=" eur ",
        )

        assert updated.currency_code == "EUR"

    def test_update_currency_with_no_changes_returns_persisted_instance(self):
        currency = PaymentProviderCurrencyFactory.create()

        result = PaymentProviderCurrencyService.update_currency(currency)

        assert result.pk == currency.pk
        assert result.pk is not None

    def test_update_currency_accepts_empty_changes_dictionary(self):
        currency = PaymentProviderCurrencyFactory.create()

        result = PaymentProviderCurrencyService.update_currency(
            currency,
            changes={},
        )

        assert result.pk == currency.pk

    def test_update_currency_rejects_non_dictionary_changes(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                changes=["invalid"],
            )

        assert "changes" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("id", uuid4()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
            ("unsupported_field", "value"),
        ],
    )
    def test_update_currency_rejects_immutable_or_unknown_fields(self, field, value):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                **{field: value},
            )

        assert field in exc_info.value.message_dict

    def test_update_currency_rejects_default_designation_when_inactive(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_update_currency_rejects_invalid_currency_code(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                currency_code="US",
            )

        assert "currency_code" in exc_info.value.message_dict

    def test_update_currency_rejects_invalid_transaction_limits(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                minimum_transaction_amount=Decimal("100"),
                maximum_transaction_amount=Decimal("50"),
            )

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_update_currency_rejects_invalid_effective_period(self):
        currency = PaymentProviderCurrencyFactory.create()
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                effective_from=now,
                effective_until=now - timedelta(seconds=1),
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_update_currency_rejects_non_dictionary_metadata(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                metadata="invalid",
            )

        assert "metadata" in exc_info.value.message_dict


class TestPaymentProviderCurrencyServiceLifecycle:
    def test_activate_currency_sets_active_status_and_flag(self):
        currency = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
            is_active=False,
        )

        activated = PaymentProviderCurrencyService.activate_currency(currency)

        assert activated.is_active is True
        assert activated.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE

    def test_activate_currency_accepts_primary_key(self):
        currency = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
        )

        activated = PaymentProviderCurrencyService.activate_currency(
            str(currency.pk)
        )

        assert activated.is_active is True
        assert activated.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE

    def test_activate_currency_rejects_inactive_provider(self):
        provider = PaymentProviderFactory.create(enabled=True)
        currency = PaymentProviderCurrencyFactory.create(provider=provider)

        provider.is_active = False
        provider.save(update_fields=["is_active"])

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.activate_currency(currency)

        assert "provider" in exc_info.value.message_dict

    def test_activate_currency_rejects_disabled_provider(self):
        provider = PaymentProviderFactory.create(enabled=True)
        currency = PaymentProviderCurrencyFactory.create(provider=provider)

        provider.is_enabled = False
        provider.save(update_fields=["is_enabled"])

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.activate_currency(currency)

        assert "provider" in exc_info.value.message_dict

    def test_activate_currency_rejects_future_effective_start(self):
        currency = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.activate_currency(currency)

        assert "effective_from" in exc_info.value.message_dict

    def test_activate_currency_rejects_expired_configuration(self):
        currency = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
            effective_until=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.activate_currency(currency)

        assert "effective_until" in exc_info.value.message_dict

    def test_deactivate_currency_clears_active_and_default_flags(self):
        currency = PaymentProviderCurrencyFactory.create(default_currency=True)

        deactivated = PaymentProviderCurrencyService.deactivate_currency(currency)

        assert deactivated.is_active is False
        assert deactivated.is_default is False

    def test_change_currency_status_updates_status(self):
        currency = PaymentProviderCurrencyFactory.create()

        updated = PaymentProviderCurrencyService.change_currency_status(
            currency,
            PaymentProviderCurrency.CurrencyStatus.SUSPENDED,
        )

        assert updated.status == PaymentProviderCurrency.CurrencyStatus.SUSPENDED
        assert updated.is_active is False

    def test_change_currency_status_deactivates_and_clears_default(self):
        currency = PaymentProviderCurrencyFactory.create(default_currency=True)

        updated = PaymentProviderCurrencyService.change_currency_status(
            currency,
            PaymentProviderCurrency.CurrencyStatus.RESTRICTED,
        )

        assert updated.status == PaymentProviderCurrency.CurrencyStatus.RESTRICTED
        assert updated.is_active is False
        assert updated.is_default is False

    def test_change_currency_status_to_active_does_not_activate_record(self):
        currency = PaymentProviderCurrencyFactory.create()

        updated = PaymentProviderCurrencyService.change_currency_status(
            currency,
            PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        assert updated.status == PaymentProviderCurrency.CurrencyStatus.ACTIVE
        assert updated.is_active is False

    def test_change_currency_status_rejects_unsupported_status(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.change_currency_status(
                currency,
                "UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

    def test_set_default_currency_designates_active_currency(self):
        currency = PaymentProviderCurrencyFactory.create(active=True)

        updated = PaymentProviderCurrencyService.set_default_currency(currency)

        assert updated.is_default is True
        assert updated.is_active is True

    def test_set_default_currency_clears_previous_provider_default(self):
        first = PaymentProviderCurrencyFactory.create(default_currency=True)
        second = PaymentProviderCurrencyFactory.create(
            provider=first.provider,
            active=True,
            currency_code="EUR",
        )

        PaymentProviderCurrencyService.set_default_currency(second)

        first.refresh_from_db()
        second.refresh_from_db()

        assert first.is_default is False
        assert second.is_default is True

    def test_set_default_currency_rejects_inactive_currency(self):
        currency = PaymentProviderCurrencyFactory.create()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.set_default_currency(currency)

        assert "is_default" in exc_info.value.message_dict

    def test_set_default_currency_rejects_non_active_status(self):
        currency = PaymentProviderCurrencyFactory.create(
            is_active=True,
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
        )

        currency.status = PaymentProviderCurrency.CurrencyStatus.PENDING
        currency.is_active = False
        currency.save()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.set_default_currency(currency)

        assert "is_default" in exc_info.value.message_dict

    def test_set_default_currency_rejects_future_effective_currency(self):
        currency = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.set_default_currency(currency)

        assert "is_default" in exc_info.value.message_dict

    def test_set_default_currency_rejects_currency_for_disabled_provider(self):
        provider = PaymentProviderFactory.create(enabled=True)
        currency = PaymentProviderCurrencyFactory.create(
            provider=provider,
            active=True,
        )

        provider.is_enabled = False
        provider.save(update_fields=["is_enabled"])

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.set_default_currency(currency)

        assert "provider" in exc_info.value.message_dict

    def test_clear_default_currency_removes_default_designation(self):
        currency = PaymentProviderCurrencyFactory.create(default_currency=True)

        updated = PaymentProviderCurrencyService.clear_default_currency(currency)

        assert updated.is_default is False

    def test_clear_default_currency_is_idempotent(self):
        currency = PaymentProviderCurrencyFactory.create()

        updated = PaymentProviderCurrencyService.clear_default_currency(currency)

        assert updated.is_default is False

    def test_delete_currency_removes_record(self):
        currency = PaymentProviderCurrencyFactory.create()
        currency_id = currency.pk

        result = PaymentProviderCurrencyService.delete_currency(currency)

        assert result is True
        assert not PaymentProviderCurrency.objects.filter(pk=currency_id).exists()

    def test_delete_currency_accepts_primary_key(self):
        currency = PaymentProviderCurrencyFactory.create()
        currency_id = currency.pk

        result = PaymentProviderCurrencyService.delete_currency(str(currency_id))

        assert result is True
        assert not PaymentProviderCurrency.objects.filter(pk=currency_id).exists()


class TestPaymentProviderCurrencyServiceIdentifierValidation:
    def test_get_instance_rejects_unsaved_model_instance(self):
        currency = PaymentProviderCurrency(
            currency_code="USD",
            currency_name="US Dollar",
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                currency_name="Updated",
            )

        assert "currency" in exc_info.value.message_dict

    def test_get_instance_rejects_deleted_model_instance(self):
        currency = PaymentProviderCurrencyFactory.create()
        currency_id = currency.pk
        currency.delete()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.update_currency(
                currency,
                currency_name="Updated",
            )

        assert "currency" in exc_info.value.message_dict
        assert not PaymentProviderCurrency.objects.filter(pk=currency_id).exists()

    @pytest.mark.parametrize("invalid_id", [None, "", "not-a-uuid", 12345])
    def test_get_currency_rejects_invalid_identifier(self, invalid_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.get_currency(invalid_id)

        assert "id" in exc_info.value.message_dict

    def test_get_currency_returns_none_for_valid_but_missing_identifier(self):
        assert PaymentProviderCurrencyService.get_currency(uuid4()) is None

    def test_get_currency_by_provider_and_code_returns_none_without_provider(self):
        assert (
            PaymentProviderCurrencyService.get_currency_by_provider_and_code(
                None,
                "USD",
            )
            is None
        )

    @pytest.mark.parametrize("currency_code", [None, "", "   ", 123])
    def test_get_currency_by_provider_and_code_validates_currency_code(
        self,
        currency_code,
    ):
        provider = PaymentProviderFactory.create(enabled=True)

        with pytest.raises(ValidationError):
            PaymentProviderCurrencyService.get_currency_by_provider_and_code(
                provider.pk,
                currency_code,
            )

    def test_get_currency_by_provider_and_code_normalizes_code(self):
        currency = PaymentProviderCurrencyFactory.create(currency_code="USD")

        result = PaymentProviderCurrencyService.get_currency_by_provider_and_code(
            currency.provider_id,
            " usd ",
        )

        assert result.pk == currency.pk

    def test_get_currency_by_code_returns_none_for_blank_code(self):
        assert PaymentProviderCurrencyService.get_currency_by_code("   ") is None

    def test_get_currency_by_code_normalizes_code(self):
        currency = PaymentProviderCurrencyFactory.create(currency_code="USD")

        result = PaymentProviderCurrencyService.get_currency_by_code(" usd ")

        assert result.pk == currency.pk


class TestPaymentProviderCurrencyServiceListing:
    def test_list_currencies_returns_all_records(self):
        first = PaymentProviderCurrencyFactory.create()
        second = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_currencies()

        assert first.pk in results.values_list("pk", flat=True)
        assert second.pk in results.values_list("pk", flat=True)

    def test_list_provider_currencies_filters_by_provider(self):
        first_provider = PaymentProviderFactory.create(enabled=True)
        second_provider = PaymentProviderFactory.create(enabled=True)
        first = PaymentProviderCurrencyFactory.create(provider=first_provider)
        second = PaymentProviderCurrencyFactory.create(provider=second_provider)

        results = PaymentProviderCurrencyService.list_provider_currencies(
            first_provider.pk
        )

        assert list(results.values_list("pk", flat=True)) == [first.pk]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_list_provider_currencies_returns_empty_for_missing_provider_id(self):
        assert not PaymentProviderCurrencyService.list_provider_currencies(None).exists()

    def test_list_active_currencies_returns_active_records(self):
        active = PaymentProviderCurrencyFactory.create(active=True)
        inactive = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_active_currencies()

        assert active.pk in results.values_list("pk", flat=True)
        assert inactive.pk not in results.values_list("pk", flat=True)

    def test_list_available_currencies_returns_currently_usable_records(self):
        available = PaymentProviderCurrencyFactory.create(active=True)
        unavailable = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_available_currencies()

        assert available.pk in results.values_list("pk", flat=True)
        assert unavailable.pk not in results.values_list("pk", flat=True)

    def test_list_available_currencies_filters_by_provider_code_and_operation(self):
        provider = PaymentProviderFactory.create(enabled=True)
        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            active=True,
            supports_payouts=True,
            currency_code="EUR",
        )
        other_code = PaymentProviderCurrencyFactory.create(
            provider=provider,
            active=True,
            supports_payouts=True,
            currency_code="GBP",
        )
        no_payouts = PaymentProviderCurrencyFactory.create(
            provider=provider,
            active=True,
            supports_payouts=False,
            currency_code="CAD",
        )

        results = PaymentProviderCurrencyService.list_available_currencies(
            provider_id=provider.pk,
            currency_code=" eur ",
            operation="payouts",
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]
        assert other_code.pk not in results.values_list("pk", flat=True)
        assert no_payouts.pk not in results.values_list("pk", flat=True)

    def test_list_available_currencies_returns_empty_for_invalid_operation(self):
        PaymentProviderCurrencyFactory.create(active=True)

        results = PaymentProviderCurrencyService.list_available_currencies(
            operation="unsupported",
        )

        assert not results.exists()

    def test_list_currencies_by_status_filters_status(self):
        active = PaymentProviderCurrencyFactory.create(
            active=True,
        )
        pending = PaymentProviderCurrencyFactory.create(
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        results = PaymentProviderCurrencyService.list_currencies_by_status(
            PaymentProviderCurrency.CurrencyStatus.ACTIVE
        )

        assert active.pk in results.values_list("pk", flat=True)
        assert pending.pk not in results.values_list("pk", flat=True)

    def test_list_currencies_by_code_normalizes_code(self):
        currency = PaymentProviderCurrencyFactory.create(currency_code="USD")

        results = PaymentProviderCurrencyService.list_currencies_by_code(" usd ")

        assert list(results.values_list("pk", flat=True)) == [currency.pk]

    def test_list_currencies_by_code_returns_empty_for_blank_code(self):
        assert not PaymentProviderCurrencyService.list_currencies_by_code(" ").exists()

    def test_list_currencies_by_name_uses_partial_match(self):
        currency = PaymentProviderCurrencyFactory.create(
            currency_name="United States Dollar",
        )

        results = PaymentProviderCurrencyService.list_currencies_by_name("States")

        assert currency.pk in results.values_list("pk", flat=True)

    def test_list_default_currencies_can_be_scoped_to_provider(self):
        first = PaymentProviderCurrencyFactory.create(default_currency=True)
        second_provider = PaymentProviderFactory.create(enabled=True)
        second = PaymentProviderCurrencyFactory.create(
            provider=second_provider,
            default_currency=True,
        )

        results = PaymentProviderCurrencyService.list_default_currencies(
            first.provider_id
        )

        assert list(results.values_list("pk", flat=True)) == [first.pk]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_list_effective_currencies_includes_current_and_unbounded_periods(self):
        current = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        unbounded = PaymentProviderCurrencyFactory.create()
        expired = PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )
        future = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() + timedelta(days=1),
        )

        results = PaymentProviderCurrencyService.list_effective_currencies()

        result_ids = set(results.values_list("pk", flat=True))
        assert current.pk in result_ids
        assert unbounded.pk in result_ids
        assert expired.pk not in result_ids
        assert future.pk not in result_ids

    def test_list_expired_currencies_returns_expired_records(self):
        expired = PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )
        current = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_expired_currencies()

        assert expired.pk in results.values_list("pk", flat=True)
        assert current.pk not in results.values_list("pk", flat=True)

    def test_list_future_currencies_returns_future_records(self):
        future = PaymentProviderCurrencyFactory.create(
            effective_from=timezone.now() + timedelta(days=1),
        )
        current = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_future_currencies()

        assert future.pk in results.values_list("pk", flat=True)
        assert current.pk not in results.values_list("pk", flat=True)

    @pytest.mark.parametrize(
        ("method_name", "field"),
        [
            ("list_currencies_supporting_collections", "supports_collections"),
            ("list_currencies_supporting_payouts", "supports_payouts"),
            ("list_currencies_supporting_refunds", "supports_refunds"),
            ("list_currencies_supporting_cross_border", "supports_cross_border"),
        ],
    )
    def test_operation_support_listing_methods(self, method_name, field):
        supported = PaymentProviderCurrencyFactory.create(**{field: True})
        unsupported = PaymentProviderCurrencyFactory.create(**{field: False})

        results = getattr(PaymentProviderCurrencyService, method_name)()

        result_ids = set(results.values_list("pk", flat=True))
        assert supported.pk in result_ids
        assert unsupported.pk not in result_ids

    def test_list_currencies_for_operation_filters_supported_operation(self):
        supported = PaymentProviderCurrencyFactory.create(supports_payouts=True)
        unsupported = PaymentProviderCurrencyFactory.create(supports_payouts=False)

        results = PaymentProviderCurrencyService.list_currencies_for_operation(
            "payouts"
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert supported.pk in result_ids
        assert unsupported.pk not in result_ids

    def test_list_currencies_for_operation_can_require_availability(self):
        available = PaymentProviderCurrencyFactory.create(
            active=True,
            supports_payouts=True,
        )
        unavailable = PaymentProviderCurrencyFactory.create(
            supports_payouts=True,
        )

        results = PaymentProviderCurrencyService.list_currencies_for_operation(
            "payouts",
            available_only=True,
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert available.pk in result_ids
        assert unavailable.pk not in result_ids

    def test_list_currencies_for_operation_returns_empty_for_unknown_operation(self):
        PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_currencies_for_operation(
            "unknown"
        )

        assert not results.exists()

    def test_search_currencies_finds_currency_code(self):
        currency = PaymentProviderCurrencyFactory.create(currency_code="USD")

        results = PaymentProviderCurrencyService.search_currencies("USD")

        assert currency.pk in results.values_list("pk", flat=True)

    def test_search_currencies_finds_currency_name_and_symbol(self):
        by_name = PaymentProviderCurrencyFactory.create(
            currency_name="Japanese Yen",
        )
        by_symbol = PaymentProviderCurrencyFactory.create(
            currency_symbol="₦",
        )

        name_results = PaymentProviderCurrencyService.search_currencies("Japanese")
        symbol_results = PaymentProviderCurrencyService.search_currencies("₦")

        assert by_name.pk in name_results.values_list("pk", flat=True)
        assert by_symbol.pk in symbol_results.values_list("pk", flat=True)

    def test_search_currencies_returns_empty_for_blank_term(self):
        assert not PaymentProviderCurrencyService.search_currencies(" ").exists()


class TestPaymentProviderCurrencyServiceFiltering:
    def test_filter_currencies_normalizes_code_and_applies_multiple_filters(self):
        provider = PaymentProviderFactory.create(enabled=True)
        matching = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
            currency_name="US Dollar",
            currency_symbol="$",
            decimal_places=2,
            supports_collections=True,
            supports_payouts=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
            currency_name="Euro",
            currency_symbol="€",
            decimal_places=2,
        )

        results = PaymentProviderCurrencyService.filter_currencies(
            provider_id=provider.pk,
            currency_code=" usd ",
            currency_name="Dollar",
            currency_symbol="$",
            decimal_places=2,
            supports_collections=True,
            supports_payouts=True,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_filter_currencies_accepts_custom_queryset(self):
        first = PaymentProviderCurrencyFactory.create(currency_code="USD")
        second = PaymentProviderCurrencyFactory.create(currency_code="EUR")

        results = PaymentProviderCurrencyService.filter_currencies(
            PaymentProviderCurrency.objects.filter(pk=first.pk)
        )

        assert list(results.values_list("pk", flat=True)) == [first.pk]
        assert second.pk not in results.values_list("pk", flat=True)

    def test_filter_currencies_can_filter_effective_records(self):
        effective = PaymentProviderCurrencyFactory.create()
        expired = PaymentProviderCurrencyFactory.create(
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = PaymentProviderCurrencyService.filter_currencies(
            effective_only=True,
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert effective.pk in result_ids
        assert expired.pk not in result_ids

    def test_filter_currencies_can_filter_available_records(self):
        available = PaymentProviderCurrencyFactory.create(active=True)
        unavailable = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.filter_currencies(
            available_only=True,
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert available.pk in result_ids
        assert unavailable.pk not in result_ids

    def test_filter_currencies_can_filter_by_operation(self):
        supported = PaymentProviderCurrencyFactory.create(
            supports_cross_border=True,
        )
        unsupported = PaymentProviderCurrencyFactory.create(
            supports_cross_border=False,
        )

        results = PaymentProviderCurrencyService.filter_currencies(
            operation="cross_border",
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert supported.pk in result_ids
        assert unsupported.pk not in result_ids

    def test_filter_currencies_returns_empty_for_invalid_operation(self):
        PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.filter_currencies(
            operation="invalid",
        )

        assert not results.exists()


class TestPaymentProviderCurrencyServiceCounts:
    def test_get_currency_count_returns_global_and_provider_counts(self):
        provider = PaymentProviderFactory.create(enabled=True)
        first = PaymentProviderCurrencyFactory.create(provider=provider)
        second = PaymentProviderCurrencyFactory.create(provider=provider)
        other_provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(provider=other_provider)

        assert PaymentProviderCurrencyService.get_currency_count() == 3
        assert (
            PaymentProviderCurrencyService.get_currency_count(provider.pk) == 2
        )
        assert first.pk != second.pk

    def test_get_currency_count_by_status_groups_records(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.SUSPENDED,
        )

        counts = PaymentProviderCurrencyService.get_currency_count_by_status(
            provider.pk
        )

        assert counts[PaymentProviderCurrency.CurrencyStatus.PENDING] == 2
        assert counts[PaymentProviderCurrency.CurrencyStatus.SUSPENDED] == 1

    def test_get_currency_count_by_code_groups_currency_codes(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
        )

        counts = PaymentProviderCurrencyService.get_currency_count_by_code(
            provider.pk
        )

        assert counts == {"EUR": 1, "USD": 1}

    def test_get_currency_count_by_provider_groups_providers(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(provider=provider)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
        )

        results = list(PaymentProviderCurrencyService.get_currency_count_by_provider())

        provider_result = next(
            item for item in results if item["provider_id"] == provider.pk
        )
        assert provider_result["count"] == 2
        assert provider_result["provider__name"] == provider.name

    def test_get_currency_status_counts_includes_zero_count_statuses(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
        )

        counts = PaymentProviderCurrencyService.get_currency_status_counts(
            provider.pk
        )

        assert counts[PaymentProviderCurrency.CurrencyStatus.PENDING] == 1
        assert counts[PaymentProviderCurrency.CurrencyStatus.ACTIVE] == 0
        assert counts[PaymentProviderCurrency.CurrencyStatus.RESTRICTED] == 0

    def test_get_currency_operation_counts_counts_each_supported_operation(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=False,
        )

        counts = PaymentProviderCurrencyService.get_currency_operation_counts(
            provider.pk
        )

        assert counts == {
            "collections": 1,
            "payouts": 2,
            "refunds": 1,
            "cross_border": 1,
        }

    def test_get_default_currency_count_can_be_scoped_to_provider(self):
        provider = PaymentProviderFactory.create(enabled=True)
        other_provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            default_currency=True,
        )
        PaymentProviderCurrencyFactory.create(
            provider=other_provider,
            default_currency=True,
        )

        assert PaymentProviderCurrencyService.get_default_currency_count() == 2
        assert PaymentProviderCurrencyService.get_default_currency_count(
            provider.pk
        ) == 1

    def test_get_decimal_place_counts_groups_records(self):
        provider = PaymentProviderFactory.create(enabled=True)
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            decimal_places=0,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
            decimal_places=2,
        )
        PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="GBP",
            decimal_places=2,
        )

        counts = PaymentProviderCurrencyService.get_decimal_place_counts(
            provider.pk
        )

        assert counts == {0: 1, 2: 2}


class TestPaymentProviderCurrencyServiceAvailability:
    def test_currency_exists_returns_true_for_existing_code(self):
        currency = PaymentProviderCurrencyFactory.create(currency_code="USD")

        assert PaymentProviderCurrencyService.currency_exists(
            currency.provider_id,
            " usd ",
        ) is True

    def test_currency_exists_returns_false_for_missing_code(self):
        provider = PaymentProviderFactory.create(enabled=True)

        assert PaymentProviderCurrencyService.currency_exists(
            provider.pk,
            "EUR",
        ) is False

    @pytest.mark.parametrize("currency_code", [None, "", " "])
    def test_currency_exists_returns_false_for_blank_code(self, currency_code):
        provider = PaymentProviderFactory.create(enabled=True)

        assert PaymentProviderCurrencyService.currency_exists(
            provider.pk,
            currency_code,
        ) is False

    def test_is_currency_available_returns_true_for_available_currency(self):
        currency = PaymentProviderCurrencyFactory.create(active=True)

        assert PaymentProviderCurrencyService.is_currency_available(
            currency.provider_id,
            currency.currency_code.lower(),
        ) is True

    def test_is_currency_available_checks_requested_operation(self):
        currency = PaymentProviderCurrencyFactory.create(
            active=True,
            supports_payouts=True,
        )

        assert PaymentProviderCurrencyService.is_currency_available(
            currency.provider_id,
            currency.currency_code,
            operation="payouts",
        ) is True
        assert PaymentProviderCurrencyService.is_currency_available(
            currency.provider_id,
            currency.currency_code,
            operation="cross_border",
        ) is False

    def test_is_currency_available_returns_false_for_invalid_operation(self):
        currency = PaymentProviderCurrencyFactory.create(active=True)

        assert PaymentProviderCurrencyService.is_currency_available(
            currency.provider_id,
            currency.currency_code,
            operation="unsupported",
        ) is False

    @pytest.mark.parametrize("currency_code", [None, "", " "])
    def test_is_currency_available_returns_false_for_blank_code(self, currency_code):
        provider = PaymentProviderFactory.create(enabled=True)

        assert PaymentProviderCurrencyService.is_currency_available(
            provider.pk,
            currency_code,
        ) is False


class TestPaymentProviderCurrencyServiceDisplay:
    def test_get_display_list_orders_records(self):
        provider = PaymentProviderFactory.create(enabled=True)
        later = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
            display_order=20,
            currency_name="Euro",
        )
        earlier = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
            display_order=1,
            currency_name="US Dollar",
        )

        results = list(
            PaymentProviderCurrencyService.get_display_list(provider.pk)
        )

        assert [item.pk for item in results] == [earlier.pk, later.pk]

    def test_get_display_list_active_only_filters_lifecycle_flags(self):
        active = PaymentProviderCurrencyFactory.create(active=True)
        inactive = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.get_display_list(active_only=True)

        result_ids = set(item.pk for item in results)
        assert active.pk in result_ids
        assert inactive.pk not in result_ids

    def test_get_display_list_available_only_checks_provider_and_effective_period(self):
        available = PaymentProviderCurrencyFactory.create(active=True)
        future = PaymentProviderCurrencyFactory.create(
            provider=PaymentProviderFactory.create(enabled=True),
            effective_from=timezone.now() + timedelta(days=1),
        )

        results = PaymentProviderCurrencyService.get_display_list(
            available_only=True
        )

        result_ids = set(item.pk for item in results)
        assert available.pk in result_ids
        assert future.pk not in result_ids

    def test_get_display_order_filters_provider_and_orders_records(self):
        provider = PaymentProviderFactory.create(enabled=True)
        first = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="USD",
            display_order=1,
            currency_name="US Dollar",
        )
        second = PaymentProviderCurrencyFactory.create(
            provider=provider,
            currency_code="EUR",
            display_order=2,
            currency_name="Euro",
        )
        PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.get_display_order(provider.pk)

        assert [item.pk for item in results] == [first.pk, second.pk]


class TestPaymentProviderCurrencyServiceTransactionLimits:
    def test_list_currencies_with_transaction_limits_returns_partially_limited_records(
        self,
    ):
        minimum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10"),
        )
        maximum_only = PaymentProviderCurrencyFactory.create(
            maximum_transaction_amount=Decimal("100"),
        )
        no_limits = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_currencies_with_transaction_limits()

        result_ids = set(results.values_list("pk", flat=True))
        assert minimum_only.pk in result_ids
        assert maximum_only.pk in result_ids
        assert no_limits.pk not in result_ids

    def test_list_currencies_with_complete_transaction_limits_requires_both_values(
        self,
    ):
        complete = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10"),
            maximum_transaction_amount=Decimal("100"),
        )
        partial = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10"),
        )

        results = (
            PaymentProviderCurrencyService.list_currencies_with_complete_transaction_limits()
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert complete.pk in result_ids
        assert partial.pk not in result_ids

    def test_list_currencies_for_transaction_amount_includes_boundary_values(self):
        currency = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10"),
            maximum_transaction_amount=Decimal("100"),
        )

        lower = PaymentProviderCurrencyService.list_currencies_for_transaction_amount(
            "10"
        )
        upper = PaymentProviderCurrencyService.list_currencies_for_transaction_amount(
            Decimal("100")
        )

        assert currency.pk in lower.values_list("pk", flat=True)
        assert currency.pk in upper.values_list("pk", flat=True)

    def test_list_currencies_for_transaction_amount_respects_unbounded_limits(self):
        minimum_only = PaymentProviderCurrencyFactory.create(
            minimum_transaction_amount=Decimal("10"),
        )
        maximum_only = PaymentProviderCurrencyFactory.create(
            maximum_transaction_amount=Decimal("100"),
        )
        unbounded = PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_currencies_for_transaction_amount(
            Decimal("50")
        )

        result_ids = set(results.values_list("pk", flat=True))
        assert minimum_only.pk in result_ids
        assert maximum_only.pk in result_ids
        assert unbounded.pk in result_ids

    def test_list_currencies_for_transaction_amount_returns_empty_for_none(self):
        PaymentProviderCurrencyFactory.create()

        results = PaymentProviderCurrencyService.list_currencies_for_transaction_amount(
            None
        )

        assert not results.exists()

    @pytest.mark.parametrize("amount", ["invalid", object()])
    def test_list_currencies_for_transaction_amount_rejects_invalid_amount(
        self,
        amount,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.list_currencies_for_transaction_amount(
                amount
            )

        assert "amount" in exc_info.value.message_dict

    def test_list_currencies_by_decimal_places_filters_records(self):
        matching = PaymentProviderCurrencyFactory.create(decimal_places=0)
        PaymentProviderCurrencyFactory.create(
            decimal_places=2,
        )

        results = PaymentProviderCurrencyService.list_currencies_by_decimal_places(0)

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    @pytest.mark.parametrize("decimal_places", [-1, 7, 2.5, "2", None])
    def test_list_currencies_by_decimal_places_rejects_invalid_values(
        self,
        decimal_places,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderCurrencyService.list_currencies_by_decimal_places(
                decimal_places
            )

        assert "decimal_places" in exc_info.value.message_dict

    def test_list_currencies_by_decimal_places_accepts_zero_and_six(self):
        zero = PaymentProviderCurrencyFactory.create(decimal_places=0)
        six = PaymentProviderCurrencyFactory.create(decimal_places=6)

        zero_results = PaymentProviderCurrencyService.list_currencies_by_decimal_places(
            0
        )
        six_results = PaymentProviderCurrencyService.list_currencies_by_decimal_places(
            6
        )

        assert zero.pk in zero_results.values_list("pk", flat=True)
        assert six.pk in six_results.values_list("pk", flat=True)