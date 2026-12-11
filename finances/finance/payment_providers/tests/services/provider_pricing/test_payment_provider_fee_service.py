from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.services.provider_pricing import (
    payment_provider_fee_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    CombinedPaymentProviderFeeFactory,
    PaymentProviderFeeFactory,
    PercentagePaymentProviderFeeFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def make_fixed_fee(**overrides):
    defaults = {
        "fixed_amount": Decimal("10.0000"),
        "percentage": Decimal("0"),
        "calculation_type": PaymentProviderFee.CalculationType.FIXED,
        "currency": "NGN",
    }
    defaults.update(overrides)
    return PaymentProviderFeeFactory(**defaults)


def make_percentage_fee(**overrides):
    defaults = {
        "fixed_amount": Decimal("0"),
        "percentage": Decimal("1.500000"),
        "calculation_type": PaymentProviderFee.CalculationType.PERCENTAGE,
        "currency": "",
    }
    defaults.update(overrides)
    return PaymentProviderFeeFactory(**defaults)


class TestCreatePaymentProviderFee:
    def test_creates_fee_with_supplied_values(self):
        provider = PaymentProviderFactory()

        fee = service.create_payment_provider_fee(
            provider=provider,
            name="  Transaction Charge  ",
            description="Standard transaction charge",
            fixed_amount=Decimal("25.5000"),
            percentage=Decimal("0"),
            calculation_type=PaymentProviderFee.CalculationType.FIXED,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
            application_type=PaymentProviderFee.ApplicationType.ALL,
            currency=" ngn ",
            minimum_fee=Decimal("5.0000"),
            maximum_fee=Decimal("50.0000"),
            is_active=True,
            metadata={"source": "provider_config"},
        )

        assert fee.pk is not None
        assert fee.provider == provider
        assert fee.name == "Transaction Charge"
        assert fee.description == "Standard transaction charge"
        assert fee.fixed_amount == Decimal("25.5000")
        assert fee.percentage == Decimal("0")
        assert fee.currency == "NGN"
        assert fee.minimum_fee == Decimal("5.0000")
        assert fee.maximum_fee == Decimal("50.0000")
        assert fee.is_active is True
        assert fee.metadata == {"source": "provider_config"}

        fee.refresh_from_db()
        assert fee.name == "Transaction Charge"
        assert fee.currency == "NGN"

    def test_uses_service_defaults(self):
        provider = PaymentProviderFactory()

        fee = service.create_payment_provider_fee(
            provider=provider,
            name="Default Fee",
            fixed_amount=Decimal("10.0000"),
            currency="NGN",
        )

        assert fee.fee_type == PaymentProviderFee.FeeType.TRANSACTION
        assert fee.calculation_type == PaymentProviderFee.CalculationType.FIXED
        assert fee.application_type == PaymentProviderFee.ApplicationType.ALL
        assert fee.percentage == Decimal("0")
        assert fee.minimum_fee is None
        assert fee.maximum_fee is None
        assert fee.is_active is True
        assert fee.metadata == {}

    def test_defaults_metadata_to_empty_dictionary(self):
        provider = PaymentProviderFactory()

        fee = service.create_payment_provider_fee(
            provider=provider,
            name="Metadata Default",
            fixed_amount=Decimal("10"),
            currency="NGN",
            metadata=None,
        )

        assert fee.metadata == {}

    def test_creates_percentage_fee_without_fixed_currency(self):
        provider = PaymentProviderFactory()

        fee = service.create_payment_provider_fee(
            provider=provider,
            name="Percentage Charge",
            fixed_amount=Decimal("0"),
            percentage=Decimal("2.5"),
            calculation_type=PaymentProviderFee.CalculationType.PERCENTAGE,
        )

        assert fee.calculation_type == PaymentProviderFee.CalculationType.PERCENTAGE
        assert fee.fixed_amount == Decimal("0")
        assert fee.percentage == Decimal("2.5")
        assert fee.currency == ""

    def test_rejects_duplicate_name_for_same_provider(self):
        provider = PaymentProviderFactory()
        make_fixed_fee(provider=provider, name="Transaction Fee")

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_fee(
                provider=provider,
                name="Transaction Fee",
                fixed_amount=Decimal("5"),
                currency="NGN",
            )

        assert "name" in exc_info.value.message_dict

    def test_allows_same_name_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_fee = service.create_payment_provider_fee(
            provider=first_provider,
            name="Transaction Fee",
            fixed_amount=Decimal("5"),
            currency="NGN",
        )
        second_fee = service.create_payment_provider_fee(
            provider=second_provider,
            name="Transaction Fee",
            fixed_amount=Decimal("5"),
            currency="NGN",
        )

        assert first_fee.pk != second_fee.pk
        assert first_fee.provider_id != second_fee.provider_id

    @pytest.mark.parametrize("name", ["", " ", "   "])
    def test_rejects_blank_name(self, name):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_fee(
                provider=provider,
                name=name,
                fixed_amount=Decimal("5"),
                currency="NGN",
            )

        assert "name" in exc_info.value.message_dict

    def test_rejects_invalid_fee_configuration(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_fee(
                provider=provider,
                name="Invalid Fee",
                fixed_amount=Decimal("0"),
                percentage=Decimal("0"),
                calculation_type=PaymentProviderFee.CalculationType.FIXED,
                currency="NGN",
            )

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_invalid_percentage_fee_configuration(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_fee(
                provider=provider,
                name="Invalid Percentage Fee",
                fixed_amount=Decimal("0"),
                percentage=Decimal("0"),
                calculation_type=PaymentProviderFee.CalculationType.PERCENTAGE,
            )

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_invalid_metadata_type(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_fee(
                provider=provider,
                name="Invalid Metadata",
                fixed_amount=Decimal("5"),
                currency="NGN",
                metadata=["not", "an", "object"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_does_not_persist_fee_when_validation_fails(self):
        provider = PaymentProviderFactory()
        initial_count = PaymentProviderFee.objects.count()

        with pytest.raises(ValidationError):
            service.create_payment_provider_fee(
                provider=provider,
                name="Invalid Fee",
                fixed_amount=Decimal("0"),
                currency="NGN",
            )

        assert PaymentProviderFee.objects.count() == initial_count


class TestUpdatePaymentProviderFee:
    def test_updates_mutable_fields(self):
        fee = make_fixed_fee(name="Original Fee")

        updated = service.update_payment_provider_fee(
            fee=fee,
            name="Updated Fee",
            description="Updated description",
            fixed_amount=Decimal("20.0000"),
            currency=" usd ",
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL,
            metadata={"updated": True},
        )

        assert updated.pk == fee.pk
        assert updated.name == "Updated Fee"
        assert updated.description == "Updated description"
        assert updated.fixed_amount == Decimal("20.0000")
        assert updated.currency == "USD"
        assert updated.application_type == (
            PaymentProviderFee.ApplicationType.INTERNATIONAL
        )
        assert updated.metadata == {"updated": True}

        updated.refresh_from_db()
        assert updated.name == "Updated Fee"
        assert updated.currency == "USD"

    def test_returns_same_instance_when_no_changes_are_supplied(self):
        fee = make_fixed_fee()

        result = service.update_payment_provider_fee(fee=fee)

        assert result is fee

    def test_can_change_provider(self):
        original_provider = PaymentProviderFactory()
        new_provider = PaymentProviderFactory()
        fee = make_fixed_fee(provider=original_provider, name="Provider Fee")

        updated = service.update_payment_provider_fee(
            fee=fee,
            provider=new_provider,
        )

        assert updated.provider_id == new_provider.pk
        updated.refresh_from_db()
        assert updated.provider_id == new_provider.pk

    def test_rejects_duplicate_name_under_same_provider(self):
        provider = PaymentProviderFactory()
        make_fixed_fee(provider=provider, name="Existing Fee")
        fee = make_fixed_fee(provider=provider, name="Fee To Rename")

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(
                fee=fee,
                name="Existing Fee",
            )

        assert "name" in exc_info.value.message_dict
        fee.refresh_from_db()
        assert fee.name == "Fee To Rename"

    def test_allows_name_already_used_by_another_provider(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()
        make_fixed_fee(provider=first_provider, name="Shared Fee")
        fee = make_fixed_fee(provider=second_provider, name="Original Fee")

        updated = service.update_payment_provider_fee(
            fee=fee,
            name="Shared Fee",
        )

        assert updated.name == "Shared Fee"

    def test_allows_fee_to_keep_its_existing_name(self):
        fee = make_fixed_fee(name="Existing Fee")

        updated = service.update_payment_provider_fee(
            fee=fee,
            description="Description changed",
        )

        assert updated.name == "Existing Fee"
        assert updated.description == "Description changed"

    @pytest.mark.parametrize(
        "field",
        ["id", "pk", "created_at", "updated_at", "unknown_field"],
    )
    def test_rejects_fields_outside_mutable_field_allowlist(self, field):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(
                fee=fee,
                **{field: "invalid"},
            )

        assert field in exc_info.value.message_dict

    def test_rejects_invalid_fee_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(fee=object(), name="Updated")

        assert "fee" in exc_info.value.message_dict

    def test_rejects_invalid_updated_configuration(self):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(
                fee=fee,
                fixed_amount=Decimal("0"),
            )

        assert "fixed_amount" in exc_info.value.message_dict
        fee.refresh_from_db()
        assert fee.fixed_amount == Decimal("10.0000")

    def test_rejects_invalid_currency(self):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(
                fee=fee,
                currency="INVALID",
            )

        assert "currency" in exc_info.value.message_dict

    def test_rejects_invalid_effective_date_range(self):
        fee = make_fixed_fee()
        start = timezone.now()
        end = start - timedelta(days=1)

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_fee(
                fee=fee,
                effective_from=start,
                effective_until=end,
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_can_update_active_status(self):
        fee = make_fixed_fee(is_active=True)

        updated = service.update_payment_provider_fee(
            fee=fee,
            is_active=False,
        )

        assert updated.is_active is False
        updated.refresh_from_db()
        assert updated.is_active is False


class TestActivatePaymentProviderFee:
    def test_activates_inactive_fee(self):
        fee = make_fixed_fee(is_active=False)

        result = service.activate_payment_provider_fee(fee=fee)

        assert result is fee
        assert fee.is_active is True
        fee.refresh_from_db()
        assert fee.is_active is True

    def test_is_idempotent_for_active_fee(self):
        fee = make_fixed_fee(is_active=True)

        result = service.activate_payment_provider_fee(fee=fee)

        assert result is fee
        assert fee.is_active is True

    def test_validates_fee_configuration_before_activation(self):
        fee = make_fixed_fee(is_active=False)
        fee.fixed_amount = Decimal("0")

        with pytest.raises(ValidationError):
            service.activate_payment_provider_fee(fee=fee)

        fee.refresh_from_db()
        assert fee.is_active is False

    def test_rejects_invalid_fee_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_fee(fee=object())

        assert "fee" in exc_info.value.message_dict


class TestDeactivatePaymentProviderFee:
    def test_deactivates_active_fee(self):
        fee = make_fixed_fee(is_active=True)

        result = service.deactivate_payment_provider_fee(fee=fee)

        assert result is fee
        assert fee.is_active is False
        fee.refresh_from_db()
        assert fee.is_active is False

    def test_is_idempotent_for_inactive_fee(self):
        fee = make_fixed_fee(is_active=False)

        result = service.deactivate_payment_provider_fee(fee=fee)

        assert result is fee
        assert fee.is_active is False

    def test_rejects_invalid_fee_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            service.deactivate_payment_provider_fee(fee=object())

        assert "fee" in exc_info.value.message_dict


class TestDeletePaymentProviderFee:
    def test_deletes_fee_and_returns_deletion_result(self):
        fee = make_fixed_fee()
        fee_id = fee.pk

        deleted_count, deleted_objects = service.delete_payment_provider_fee(
            fee=fee,
        )

        assert deleted_count >= 1
        assert PaymentProviderFee.objects.filter(pk=fee_id).exists() is False
        assert deleted_objects

    def test_rejects_invalid_fee_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            service.delete_payment_provider_fee(fee=object())

        assert "fee" in exc_info.value.message_dict


class TestCalculatePaymentProviderFee:
    def test_calculates_fixed_fee(self):
        fee = make_fixed_fee(fixed_amount=Decimal("12.5000"))

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1000"),
            transaction_currency="NGN",
        )

        assert result == Decimal("12.5000")

    def test_calculates_percentage_fee(self):
        fee = make_percentage_fee(percentage=Decimal("2.500000"))

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1000"),
        )

        assert result == Decimal("25.0000")

    def test_calculates_combined_fixed_and_percentage_fee(self):
        fee = CombinedPaymentProviderFeeFactory(
            fixed_amount=Decimal("10.0000"),
            percentage=Decimal("2.000000"),
            currency="NGN",
        )

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1000"),
            transaction_currency="NGN",
        )

        assert result == Decimal("30.0000")

    def test_applies_minimum_fee(self):
        fee = make_percentage_fee(
            percentage=Decimal("0.500000"),
            minimum_fee=Decimal("10.0000"),
        )

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
        )

        assert result == Decimal("10.0000")

    def test_applies_maximum_fee(self):
        fee = make_percentage_fee(
            percentage=Decimal("5.000000"),
            maximum_fee=Decimal("20.0000"),
        )

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1000"),
        )

        assert result == Decimal("20.0000")

    def test_applies_minimum_and_maximum_fee_limits(self):
        fee = make_percentage_fee(
            percentage=Decimal("5.000000"),
            minimum_fee=Decimal("10.0000"),
            maximum_fee=Decimal("30.0000"),
        )

        below_minimum = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
        )
        within_limits = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("400"),
        )
        above_maximum = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1000"),
        )

        assert below_minimum == Decimal("10.0000")
        assert within_limits == Decimal("20.0000")
        assert above_maximum == Decimal("30.0000")

    def test_rounds_result_half_up_to_four_decimal_places(self):
        fee = make_percentage_fee(percentage=Decimal("1.000000"))

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("1.23455"),
        )

        assert result == Decimal("0.0123")

    def test_accepts_numeric_string_transaction_amount(self):
        fee = make_percentage_fee(percentage=Decimal("2.000000"))

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount="250.00",
        )

        assert result == Decimal("5.0000")

    def test_accepts_integer_transaction_amount(self):
        fee = make_percentage_fee(percentage=Decimal("2.000000"))

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=250,
        )

        assert result == Decimal("5.0000")

    @pytest.mark.parametrize(
        "amount",
        [
            Decimal("0"),
            Decimal("-1"),
            0,
            -10,
        ],
    )
    def test_rejects_nonpositive_transaction_amount(self, amount):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=amount,
            )

        assert "transaction_amount" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "amount",
        [
            "not-a-number",
            None,
            object(),
        ],
    )
    def test_rejects_invalid_transaction_amount(self, amount):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=amount,
            )

        assert "transaction_amount" in exc_info.value.message_dict

    @pytest.mark.parametrize("amount", ["NaN", "Infinity", "-Infinity"])
    def test_rejects_nonfinite_transaction_amount(self, amount):
        fee = make_fixed_fee()

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=amount,
            )

        assert "transaction_amount" in exc_info.value.message_dict

    def test_rejects_inactive_fee(self):
        fee = make_fixed_fee(is_active=False)

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=Decimal("100"),
            )

        assert "fee" in exc_info.value.message_dict

    def test_rejects_fee_before_effective_start(self):
        now = timezone.now()
        fee = make_fixed_fee(
            effective_from=now + timedelta(hours=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=Decimal("100"),
                at=now,
            )

        assert "fee" in exc_info.value.message_dict

    def test_allows_fee_at_effective_start(self):
        effective_from = timezone.now()
        fee = make_fixed_fee(effective_from=effective_from)

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
            at=effective_from,
        )

        assert result == Decimal("10.0000")

    def test_rejects_expired_fee(self):
        now = timezone.now()
        fee = make_fixed_fee(
            effective_until=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=Decimal("100"),
                at=now,
            )

        assert "fee" in exc_info.value.message_dict

    def test_allows_fee_at_effective_end(self):
        effective_until = timezone.now()
        fee = make_fixed_fee(effective_until=effective_until)

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
            at=effective_until,
        )

        assert result == Decimal("10.0000")

    def test_uses_current_time_when_at_is_not_supplied(self):
        fee = make_fixed_fee()
        now = timezone.now()

        with patch.object(service.timezone, "now", return_value=now):
            result = service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=Decimal("100"),
            )

        assert result == Decimal("10.0000")

    def test_rejects_mismatched_fixed_fee_transaction_currency(self):
        fee = make_fixed_fee(currency="NGN")

        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=fee,
                transaction_amount=Decimal("100"),
                transaction_currency="USD",
            )

        assert "transaction_currency" in exc_info.value.message_dict

    def test_currency_comparison_is_case_insensitive_and_normalized(self):
        fee = make_fixed_fee(currency="NGN")

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
            transaction_currency=" ngn ",
        )

        assert result == Decimal("10.0000")

    def test_does_not_require_transaction_currency_for_fixed_fee(self):
        fee = make_fixed_fee(currency="NGN")

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
        )

        assert result == Decimal("10.0000")

    def test_percentage_fee_does_not_require_matching_currency(self):
        fee = make_percentage_fee()

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("100"),
            transaction_currency="USD",
        )

        assert result == Decimal("1.5000")

    def test_rejects_invalid_fee_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            service.calculate_payment_provider_fee(
                fee=object(),
                transaction_amount=Decimal("100"),
            )

        assert "fee" in exc_info.value.message_dict


class TestPaymentProviderFeeRetrieval:
    def test_get_payment_provider_fee_by_id_returns_fee(self):
        fee = make_fixed_fee()

        result = service.get_payment_provider_fee_by_id(
            fee_id=fee.pk,
        )

        assert result.pk == fee.pk

    def test_get_payment_provider_fee_by_id_returns_none_for_unknown_id(self):
        result = service.get_payment_provider_fee_by_id(
            fee_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_get_payment_provider_fee_by_id_forwards_related_loading_options(self):
        fee = make_fixed_fee()

        with patch.object(
            service,
            "get_payment_provider_fee",
            return_value=fee,
        ) as selector:
            result = service.get_payment_provider_fee_by_id(
                fee_id=fee.pk,
                select_related=("provider",),
                prefetch_related=(),
            )

        assert result is fee
        selector.assert_called_once_with(
            fee_id=fee.pk,
            select_related=("provider",),
            prefetch_related=(),
        )

    def test_get_payment_provider_fee_for_provider_returns_owned_fee(self):
        fee = make_fixed_fee()

        result = service.get_payment_provider_fee_for_provider(
            provider_id=fee.provider_id,
            fee_id=fee.pk,
        )

        assert result.pk == fee.pk

    def test_get_payment_provider_fee_for_provider_rejects_other_provider(self):
        fee = make_fixed_fee()
        other_provider = PaymentProviderFactory()

        result = service.get_payment_provider_fee_for_provider(
            provider_id=other_provider.pk,
            fee_id=fee.pk,
        )

        assert result is None

    def test_get_payment_provider_fee_by_provider_and_name_is_case_insensitive(self):
        fee = make_fixed_fee(name="International Fee")

        result = service.get_payment_provider_fee_by_provider_and_name(
            provider_id=fee.provider_id,
            name="international fee",
        )

        assert result.pk == fee.pk

    def test_get_payment_provider_fee_by_provider_and_name_returns_none_for_wrong_provider(
        self,
    ):
        fee = make_fixed_fee()
        other_provider = PaymentProviderFactory()

        result = service.get_payment_provider_fee_by_provider_and_name(
            provider_id=other_provider.pk,
            name=fee.name,
        )

        assert result is None

    def test_get_payment_provider_fees_applies_filters(self):
        provider = PaymentProviderFactory()
        matching_fee = make_fixed_fee(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
            is_active=True,
        )
        make_fixed_fee(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.SETTLEMENT,
            is_active=True,
        )
        make_fixed_fee(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
            is_active=False,
        )

        results = service.get_payment_provider_fees(
            provider_id=provider.pk,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
            is_active=True,
        )

        assert list(results) == [matching_fee]

    def test_get_provider_payment_fees_returns_provider_fees(self):
        provider = PaymentProviderFactory()
        first_fee = make_fixed_fee(provider=provider)
        second_fee = make_fixed_fee(provider=provider)
        make_fixed_fee()

        results = service.get_provider_payment_fees(
            provider_id=provider.pk,
        )

        assert set(results) == {first_fee, second_fee}

    def test_get_provider_payment_fees_can_filter_active_status(self):
        provider = PaymentProviderFactory()
        active_fee = make_fixed_fee(provider=provider, is_active=True)
        make_fixed_fee(provider=provider, is_active=False)

        results = service.get_provider_payment_fees(
            provider_id=provider.pk,
            is_active=True,
        )

        assert list(results) == [active_fee]

    def test_get_active_provider_payment_fees_returns_active_fees(self):
        provider = PaymentProviderFactory()
        active_fee = make_fixed_fee(provider=provider, is_active=True)
        make_fixed_fee(provider=provider, is_active=False)

        results = service.get_active_provider_payment_fees(
            provider_id=provider.pk,
        )

        assert list(results) == [active_fee]

    def test_get_active_provider_payment_fees_filters_by_fee_type(self):
        provider = PaymentProviderFactory()
        matching_fee = make_fixed_fee(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )
        make_fixed_fee(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.SETTLEMENT,
        )

        results = service.get_active_provider_payment_fees(
            provider_id=provider.pk,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )

        assert list(results) == [matching_fee]

    def test_get_active_provider_payment_fees_filters_by_application_type(self):
        provider = PaymentProviderFactory()
        matching_fee = make_fixed_fee(
            provider=provider,
            application_type=PaymentProviderFee.ApplicationType.DOMESTIC,
        )
        make_fixed_fee(
            provider=provider,
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL,
        )

        results = service.get_active_provider_payment_fees(
            provider_id=provider.pk,
            application_type=PaymentProviderFee.ApplicationType.DOMESTIC,
        )

        assert list(results) == [matching_fee]

    def test_get_active_provider_payment_fees_filters_by_currency(self):
        provider = PaymentProviderFactory()
        matching_fee = make_fixed_fee(provider=provider, currency="NGN")
        make_fixed_fee(provider=provider, currency="USD")

        results = service.get_active_provider_payment_fees(
            provider_id=provider.pk,
            currency="ngn",
        )

        assert list(results) == [matching_fee]

    def test_get_active_provider_payment_fees_respects_effective_time(self):
        provider = PaymentProviderFactory()
        now = timezone.now()
        active_fee = make_fixed_fee(
            provider=provider,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        make_fixed_fee(
            provider=provider,
            effective_from=now + timedelta(days=1),
        )
        make_fixed_fee(
            provider=provider,
            effective_until=now - timedelta(days=1),
        )

        results = service.get_active_provider_payment_fees(
            provider_id=provider.pk,
            at=now,
        )

        assert list(results) == [active_fee]

    def test_get_payment_provider_fees_by_primary_keys_returns_matching_fees(self):
        first_fee = make_fixed_fee()
        second_fee = make_fixed_fee()
        third_fee = make_fixed_fee()

        results = service.get_payment_provider_fees_by_primary_keys(
            fee_ids=[first_fee.pk, second_fee.pk],
        )

        assert set(results) == {first_fee, second_fee}
        assert third_fee not in results

    def test_get_payment_provider_fees_by_primary_keys_can_restrict_provider(self):
        provider = PaymentProviderFactory()
        fee = make_fixed_fee(provider=provider)
        other_fee = make_fixed_fee()

        results = service.get_payment_provider_fees_by_primary_keys(
            fee_ids=[fee.pk, other_fee.pk],
            provider_id=provider.pk,
        )

        assert list(results) == [fee]

    def test_get_payment_provider_fees_for_plan_delegates_to_selector(self):
        expected = PaymentProviderFee.objects.none()

        with patch.object(
            service,
            "get_payment_provider_fees_by_pricing_plan",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fees_for_plan(
                pricing_plan_id="plan-id",
                provider_id="provider-id",
            )

        assert result is expected
        selector.assert_called_once_with(
            pricing_plan_id="plan-id",
            provider_id="provider-id",
        )

    def test_get_payment_provider_fee_or_none_by_id_returns_fee(self):
        fee = make_fixed_fee()

        result = service.get_payment_provider_fee_or_none_by_id(
            fee_id=fee.pk,
        )

        assert result.pk == fee.pk

    def test_get_payment_provider_fee_or_none_by_id_enforces_provider(self):
        fee = make_fixed_fee()
        other_provider = PaymentProviderFactory()

        result = service.get_payment_provider_fee_or_none_by_id(
            fee_id=fee.pk,
            provider_id=other_provider.pk,
        )

        assert result is None

    def test_get_payment_provider_fee_or_none_by_id_returns_none_for_missing_fee(self):
        result = service.get_payment_provider_fee_or_none_by_id(
            fee_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is None


class TestPaymentProviderFeeNameExists:
    def test_returns_true_when_provider_has_fee_name(self):
        fee = make_fixed_fee(name="Processing Fee")

        result = service.payment_provider_fee_name_exists(
            provider_id=fee.provider_id,
            name="Processing Fee",
        )

        assert result is True

    def test_name_lookup_is_case_insensitive(self):
        fee = make_fixed_fee(name="Processing Fee")

        result = service.payment_provider_fee_name_exists(
            provider_id=fee.provider_id,
            name="processing fee",
        )

        assert result is True

    def test_returns_false_when_name_does_not_exist(self):
        provider = PaymentProviderFactory()

        result = service.payment_provider_fee_name_exists(
            provider_id=provider.pk,
            name="Missing Fee",
        )

        assert result is False

    def test_returns_false_for_another_provider(self):
        fee = make_fixed_fee()
        other_provider = PaymentProviderFactory()

        result = service.payment_provider_fee_name_exists(
            provider_id=other_provider.pk,
            name=fee.name,
        )

        assert result is False

    def test_can_exclude_current_fee_id(self):
        fee = make_fixed_fee(name="Existing Fee")

        result = service.payment_provider_fee_name_exists(
            provider_id=fee.provider_id,
            name=fee.name,
            exclude_fee_id=fee.pk,
        )

        assert result is False

    def test_returns_true_when_another_fee_has_excluded_name(self):
        provider = PaymentProviderFactory()
        make_fixed_fee(provider=provider, name="Existing Fee")
        another_fee = make_fixed_fee(provider=provider, name="Another Fee")

        result = service.payment_provider_fee_name_exists(
            provider_id=provider.pk,
            name="Existing Fee",
            exclude_fee_id=another_fee.pk,
        )

        assert result is True

    def test_can_check_provider_without_name_filter(self):
        fee = make_fixed_fee()

        result = service.payment_provider_fee_name_exists(
            provider_id=fee.provider_id,
        )

        assert result is True

    def test_returns_false_for_provider_without_fees(self):
        provider = PaymentProviderFactory()

        result = service.payment_provider_fee_name_exists(
            provider_id=provider.pk,
        )

        assert result is False


class TestPaymentProviderFeeServiceSelectorDelegation:
    def test_get_payment_provider_fee_for_provider_delegates_arguments(self):
        expected = make_fixed_fee()

        with patch.object(
            service,
            "get_payment_provider_fee_by_provider_and_id",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fee_for_provider(
                provider_id=expected.provider_id,
                fee_id=expected.pk,
            )

        assert result is expected
        selector.assert_called_once_with(
            provider_id=expected.provider_id,
            fee_id=expected.pk,
        )

    def test_get_payment_provider_fee_by_provider_and_name_delegates_arguments(self):
        expected = make_fixed_fee(name="Named Fee")

        with patch.object(
            service,
            "get_payment_provider_fee_by_name",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fee_by_provider_and_name(
                provider_id=expected.provider_id,
                name="Named Fee",
            )

        assert result is expected
        selector.assert_called_once_with(
            provider_id=expected.provider_id,
            name="Named Fee",
        )

    def test_get_payment_provider_fees_forwards_filters(self):
        expected = PaymentProviderFee.objects.none()
        filters = {
            "provider_id": "provider-id",
            "fee_type": PaymentProviderFee.FeeType.TRANSACTION,
            "is_active": True,
        }

        with patch.object(
            service,
            "filter_payment_provider_fees",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fees(**filters)

        assert result is expected
        selector.assert_called_once_with(**filters)

    def test_get_provider_payment_fees_forwards_filters(self):
        expected = PaymentProviderFee.objects.none()

        with patch.object(
            service,
            "get_payment_provider_fees_by_provider",
            return_value=expected,
        ) as selector:
            result = service.get_provider_payment_fees(
                provider_id="provider-id",
                is_active=False,
            )

        assert result is expected
        selector.assert_called_once_with(
            provider_id="provider-id",
            is_active=False,
        )

    def test_get_active_provider_payment_fees_forwards_filters(self):
        expected = PaymentProviderFee.objects.none()

        with patch.object(
            service,
            "get_active_payment_provider_fees",
            return_value=expected,
        ) as selector:
            result = service.get_active_provider_payment_fees(
                provider_id="provider-id",
                fee_type=PaymentProviderFee.FeeType.REFUND,
                application_type=PaymentProviderFee.ApplicationType.OUTGOING,
                currency="NGN",
                at=timezone.now(),
            )

        selector.assert_called_once()
        assert result is expected
        kwargs = selector.call_args.kwargs
        assert kwargs["provider_id"] == "provider-id"
        assert kwargs["fee_type"] == PaymentProviderFee.FeeType.REFUND
        assert kwargs["application_type"] == PaymentProviderFee.ApplicationType.OUTGOING
        assert kwargs["currency"] == "NGN"
        assert kwargs["at"] is not None

    def test_get_payment_provider_fees_by_primary_keys_forwards_filters(self):
        expected = PaymentProviderFee.objects.none()

        with patch.object(
            service,
            "get_payment_provider_fees_by_ids",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fees_by_primary_keys(
                fee_ids=["fee-id"],
                provider_id="provider-id",
            )

        assert result is expected
        selector.assert_called_once_with(
            fee_ids=["fee-id"],
            provider_id="provider-id",
        )

    def test_get_payment_provider_fee_or_none_by_id_forwards_filters(self):
        expected = make_fixed_fee()

        with patch.object(
            service,
            "get_payment_provider_fee_or_none",
            return_value=expected,
        ) as selector:
            result = service.get_payment_provider_fee_or_none_by_id(
                fee_id=expected.pk,
                provider_id=expected.provider_id,
            )

        assert result is expected
        selector.assert_called_once_with(
            fee_id=expected.pk,
            provider_id=expected.provider_id,
        )

    def test_payment_provider_fee_name_exists_forwards_exclusion(self):
        with patch.object(
            service,
            "payment_provider_fee_exists",
            return_value=True,
        ) as selector:
            result = service.payment_provider_fee_name_exists(
                provider_id="provider-id",
                name="Processing Fee",
                exclude_fee_id="fee-id",
            )

        assert result is True
        selector.assert_called_once_with(
            provider_id="provider-id",
            name="Processing Fee",
            fee_id="fee-id",
        )


class TestPaymentProviderFeeFactoryCompatibility:
    def test_percentage_factory_creates_calculable_fee(self):
        fee = PercentagePaymentProviderFeeFactory(
            percentage=Decimal("2.000000"),
        )

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("500"),
        )

        assert result == Decimal("10.0000")

    def test_combined_factory_creates_calculable_fee(self):
        fee = CombinedPaymentProviderFeeFactory(
            fixed_amount=Decimal("5.0000"),
            percentage=Decimal("2.000000"),
            currency="NGN",
        )

        result = service.calculate_payment_provider_fee(
            fee=fee,
            transaction_amount=Decimal("500"),
            transaction_currency="NGN",
        )

        assert result == Decimal("15.0000")