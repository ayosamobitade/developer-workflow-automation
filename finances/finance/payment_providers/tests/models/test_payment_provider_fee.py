from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    CombinedPaymentProviderFeeFactory,
    PaymentProviderFeeFactory,
    PercentagePaymentProviderFeeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderFeeFactory:
    def test_factory_creates_valid_fixed_fee(self):
        fee = PaymentProviderFeeFactory()

        assert isinstance(fee, PaymentProviderFee)
        assert fee.pk is not None
        assert fee.provider_id is not None
        assert fee.name
        assert fee.calculation_type == PaymentProviderFee.CalculationType.FIXED
        assert fee.fixed_amount == Decimal("10.0000")
        assert fee.percentage == Decimal("0.000000")
        assert fee.currency == "NGN"
        assert fee.is_active is True
        assert fee.metadata == {}

    def test_factory_creates_percentage_fee(self):
        fee = PercentagePaymentProviderFeeFactory()

        assert fee.calculation_type == PaymentProviderFee.CalculationType.PERCENTAGE
        assert fee.fixed_amount == Decimal("0.0000")
        assert fee.percentage == Decimal("1.500000")
        assert fee.currency == ""

    def test_factory_creates_combined_fee(self):
        fee = CombinedPaymentProviderFeeFactory()

        assert (
            fee.calculation_type
            == PaymentProviderFee.CalculationType.FIXED_AND_PERCENTAGE
        )
        assert fee.fixed_amount == Decimal("10.0000")
        assert fee.percentage == Decimal("1.500000")
        assert fee.currency == "NGN"

    def test_factory_generates_unique_names(self):
        first = PaymentProviderFeeFactory()
        second = PaymentProviderFeeFactory(provider=first.provider)

        assert first.name != second.name

    def test_factory_accepts_field_overrides(self):
        fee = PaymentProviderFeeFactory(
            name="Custom Transaction Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            fixed_amount=Decimal("25.5000"),
            currency="USD",
            is_active=False,
            metadata={"origin": "test"},
        )

        assert fee.name == "Custom Transaction Fee"
        assert fee.fee_type == PaymentProviderFee.FeeType.PROCESSING
        assert fee.fixed_amount == Decimal("25.5000")
        assert fee.currency == "USD"
        assert fee.is_active is False
        assert fee.metadata == {"origin": "test"}


class TestPaymentProviderFeeFields:
    def test_primary_key_is_uuid(self):
        fee = PaymentProviderFeeFactory()

        assert fee.pk is not None
        assert fee._meta.pk.get_internal_type() == "UUIDField"

    def test_default_values(self):
        fee = PaymentProviderFeeFactory()

        assert fee.fee_type == PaymentProviderFee.FeeType.TRANSACTION
        assert fee.calculation_type == PaymentProviderFee.CalculationType.FIXED
        assert fee.application_type == PaymentProviderFee.ApplicationType.ALL
        assert fee.fixed_amount == Decimal("10.0000")
        assert fee.percentage == Decimal("0.000000")
        assert fee.is_active is True
        assert fee.minimum_fee is None
        assert fee.maximum_fee is None
        assert fee.effective_from is None
        assert fee.effective_until is None
        assert fee.metadata == {}

    def test_string_representation(self):
        fee = PaymentProviderFeeFactory(name="Transaction Fee")

        assert str(fee) == f"{fee.provider.name} - Transaction Fee"

    def test_provider_reverse_relationship(self):
        fee = PaymentProviderFeeFactory()

        assert fee in fee.provider.fees.all()

    def test_ordering(self):
        provider = PaymentProviderFactory()
        later = PaymentProviderFeeFactory(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.WITHDRAWAL,
            name="Withdrawal Fee",
        )
        earlier = PaymentProviderFeeFactory(
            provider=provider,
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            name="Processing Fee",
        )

        results = list(
            PaymentProviderFee.objects.filter(provider=provider)
        )

        assert results == [earlier, later]

    def test_timestamps_are_populated(self):
        fee = PaymentProviderFeeFactory()

        assert fee.created_at is not None
        assert fee.updated_at is not None

    def test_save_updates_updated_at(self):
        fee = PaymentProviderFeeFactory()
        original_updated_at = fee.updated_at

        fee.description = "Updated description"
        fee.save()

        fee.refresh_from_db()

        assert fee.updated_at >= original_updated_at


class TestPaymentProviderFeeChoices:
    @pytest.mark.parametrize("fee_type", PaymentProviderFee.FeeType.values)
    def test_accepts_all_fee_types(self, fee_type):
        fee = PaymentProviderFeeFactory(fee_type=fee_type)

        assert fee.fee_type == fee_type

    @pytest.mark.parametrize(
        "calculation_type",
        PaymentProviderFee.CalculationType.values,
    )
    def test_accepts_all_calculation_types(self, calculation_type):
        if calculation_type == PaymentProviderFee.CalculationType.FIXED:
            fee = PaymentProviderFeeFactory(
                calculation_type=calculation_type,
                fixed_amount=Decimal("10.0000"),
                percentage=Decimal("0"),
                currency="NGN",
            )
        elif calculation_type == PaymentProviderFee.CalculationType.PERCENTAGE:
            fee = PaymentProviderFeeFactory(
                calculation_type=calculation_type,
                fixed_amount=Decimal("0"),
                percentage=Decimal("1.500000"),
                currency="",
            )
        else:
            fee = PaymentProviderFeeFactory(
                calculation_type=calculation_type,
                fixed_amount=Decimal("10.0000"),
                percentage=Decimal("1.500000"),
                currency="NGN",
            )

        assert fee.calculation_type == calculation_type

    @pytest.mark.parametrize(
        "application_type",
        PaymentProviderFee.ApplicationType.values,
    )
    def test_accepts_all_application_types(self, application_type):
        fee = PaymentProviderFeeFactory(application_type=application_type)

        assert fee.application_type == application_type

    def test_rejects_invalid_fee_type(self):
        fee = PaymentProviderFeeFactory.build(fee_type="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "fee_type" in exc_info.value.message_dict

    def test_rejects_invalid_calculation_type(self):
        fee = PaymentProviderFeeFactory.build(calculation_type="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "calculation_type" in exc_info.value.message_dict

    def test_rejects_invalid_application_type(self):
        fee = PaymentProviderFeeFactory.build(application_type="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "application_type" in exc_info.value.message_dict


class TestPaymentProviderFeeValidation:
    def test_strips_fee_name(self):
        fee = PaymentProviderFeeFactory.build(name="  Transaction Fee  ")

        fee.full_clean()

        assert fee.name == "Transaction Fee"

    def test_rejects_blank_fee_name(self):
        fee = PaymentProviderFeeFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_normalizes_currency_to_uppercase(self):
        fee = PaymentProviderFeeFactory.build(currency="ngn")

        fee.full_clean()

        assert fee.currency == "NGN"

    def test_strips_currency_whitespace(self):
        fee = PaymentProviderFeeFactory.build(currency=" ngn ")

        fee.full_clean()

        assert fee.currency == "NGN"

    @pytest.mark.parametrize(
        "currency",
        ["N", "NG", "NGNN", "12N", "N!N", "   "],
    )
    def test_rejects_invalid_currency_for_fixed_fee(self, currency):
        fee = PaymentProviderFeeFactory.build(currency=currency)

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_rejects_missing_currency_for_fixed_fee(self):
        fee = PaymentProviderFeeFactory.build(currency="")

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_rejects_negative_fixed_amount(self):
        fee = PaymentProviderFeeFactory.build(
            fixed_amount=Decimal("-1.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_zero_fixed_amount(self):
        fee = PaymentProviderFeeFactory.build(
            fixed_amount=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_percentage_component_on_fixed_fee(self):
        fee = PaymentProviderFeeFactory.build(
            percentage=Decimal("1.000000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_negative_percentage(self):
        fee = PercentagePaymentProviderFeeFactory.build(
            percentage=Decimal("-1.000000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_percentage_above_one_hundred(self):
        fee = PercentagePaymentProviderFeeFactory.build(
            percentage=Decimal("100.000001"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_zero_percentage_fee(self):
        fee = PercentagePaymentProviderFeeFactory.build(
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_fixed_amount_on_percentage_fee(self):
        fee = PercentagePaymentProviderFeeFactory.build(
            fixed_amount=Decimal("1.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_combined_fee_without_fixed_amount(self):
        fee = CombinedPaymentProviderFeeFactory.build(
            fixed_amount=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_combined_fee_without_percentage(self):
        fee = CombinedPaymentProviderFeeFactory.build(
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_negative_minimum_fee(self):
        fee = PaymentProviderFeeFactory.build(
            minimum_fee=Decimal("-1.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "minimum_fee" in exc_info.value.message_dict

    def test_rejects_negative_maximum_fee(self):
        fee = PaymentProviderFeeFactory.build(
            maximum_fee=Decimal("-1.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "maximum_fee" in exc_info.value.message_dict

    def test_rejects_minimum_fee_greater_than_maximum_fee(self):
        fee = PaymentProviderFeeFactory.build(
            minimum_fee=Decimal("20.0000"),
            maximum_fee=Decimal("10.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "maximum_fee" in exc_info.value.message_dict

    def test_accepts_equal_minimum_and_maximum_fee(self):
        fee = PaymentProviderFeeFactory(
            minimum_fee=Decimal("10.0000"),
            maximum_fee=Decimal("10.0000"),
        )

        assert fee.minimum_fee == fee.maximum_fee

    def test_accepts_minimum_fee_without_maximum_fee(self):
        fee = PaymentProviderFeeFactory(
            minimum_fee=Decimal("5.0000"),
            maximum_fee=None,
        )

        assert fee.minimum_fee == Decimal("5.0000")
        assert fee.maximum_fee is None

    def test_accepts_maximum_fee_without_minimum_fee(self):
        fee = PaymentProviderFeeFactory(
            minimum_fee=None,
            maximum_fee=Decimal("20.0000"),
        )

        assert fee.minimum_fee is None
        assert fee.maximum_fee == Decimal("20.0000")

    def test_rejects_invalid_effective_date_range(self):
        now = timezone.now()
        fee = PaymentProviderFeeFactory.build(
            effective_from=now,
            effective_until=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_accepts_equal_effective_dates(self):
        now = timezone.now()
        fee = PaymentProviderFeeFactory(
            effective_from=now,
            effective_until=now,
        )

        assert fee.effective_from == fee.effective_until

    def test_accepts_open_ended_effective_period(self):
        fee = PaymentProviderFeeFactory(
            effective_from=timezone.now(),
            effective_until=None,
        )

        assert fee.effective_from is not None
        assert fee.effective_until is None

    def test_normalizes_none_metadata_to_empty_dictionary(self):
        fee = PaymentProviderFeeFactory.build(metadata=None)

        fee.full_clean()

        assert fee.metadata == {}

    def test_rejects_non_dictionary_metadata(self):
        fee = PaymentProviderFeeFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            fee.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_nested_dictionary_metadata(self):
        metadata = {
            "source": "gateway",
            "configuration": {
                "tier": "enterprise",
                "enabled": True,
            },
        }
        fee = PaymentProviderFeeFactory(metadata=metadata)

        assert fee.metadata == metadata


class TestPaymentProviderFeeCalculationRules:
    def test_valid_fixed_fee(self):
        fee = PaymentProviderFeeFactory(
            calculation_type=PaymentProviderFee.CalculationType.FIXED,
            fixed_amount=Decimal("50.0000"),
            percentage=Decimal("0"),
            currency="NGN",
        )

        assert fee.fixed_amount == Decimal("50.0000")

    def test_valid_percentage_fee(self):
        fee = PercentagePaymentProviderFeeFactory(
            percentage=Decimal("2.500000"),
        )

        assert fee.percentage == Decimal("2.500000")

    def test_valid_combined_fee(self):
        fee = CombinedPaymentProviderFeeFactory(
            fixed_amount=Decimal("25.0000"),
            percentage=Decimal("1.250000"),
        )

        assert fee.fixed_amount == Decimal("25.0000")
        assert fee.percentage == Decimal("1.250000")

    def test_percentage_fee_may_use_optional_currency(self):
        fee = PercentagePaymentProviderFeeFactory(currency="usd")

        assert fee.currency == "USD"

    def test_percentage_fee_may_omit_currency(self):
        fee = PercentagePaymentProviderFeeFactory(currency="")

        assert fee.currency == ""

    def test_fixed_fee_accepts_smallest_positive_amount(self):
        fee = PaymentProviderFeeFactory(
            fixed_amount=Decimal("0.0001"),
        )

        assert fee.fixed_amount == Decimal("0.0001")

    def test_percentage_fee_accepts_one_hundred_percent(self):
        fee = PercentagePaymentProviderFeeFactory(
            percentage=Decimal("100.000000"),
        )

        assert fee.percentage == Decimal("100.000000")


class TestPaymentProviderFeePersistence:
    def test_save_runs_model_validation(self):
        fee = PaymentProviderFeeFactory.build(name="   ")

        with pytest.raises(ValidationError):
            fee.save()

    def test_save_persists_normalized_name_and_currency(self):
        fee = PaymentProviderFeeFactory.build(
            name="  Settlement Fee  ",
            currency="ngn",
        )

        fee.save()
        fee.refresh_from_db()

        assert fee.name == "Settlement Fee"
        assert fee.currency == "NGN"

    def test_provider_and_name_must_be_unique(self):
        provider = PaymentProviderFactory()
        PaymentProviderFeeFactory(
            provider=provider,
            name="Unique Provider Fee",
        )

        with pytest.raises(ValidationError):
            PaymentProviderFeeFactory(
                provider=provider,
                name="Unique Provider Fee",
            )

    def test_same_name_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderFeeFactory(
            provider=first_provider,
            name="Transaction Fee",
        )
        second = PaymentProviderFeeFactory(
            provider=second_provider,
            name="Transaction Fee",
        )

        assert first.pk != second.pk

    def test_different_names_are_allowed_for_same_provider(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderFeeFactory(
            provider=provider,
            name="Transaction Fee",
        )
        second = PaymentProviderFeeFactory(
            provider=provider,
            name="Processing Fee",
        )

        assert first.pk != second.pk

    def test_database_rejects_negative_fixed_amount(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.filter(pk=fee.pk).update(
                    fixed_amount=Decimal("-1.0000"),
                )

    def test_database_rejects_negative_percentage(self):
        fee = PercentagePaymentProviderFeeFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.filter(pk=fee.pk).update(
                    percentage=Decimal("-1.000000"),
                )

    def test_database_rejects_negative_minimum_fee(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.filter(pk=fee.pk).update(
                    minimum_fee=Decimal("-1.0000"),
                )

    def test_database_rejects_negative_maximum_fee(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.filter(pk=fee.pk).update(
                    maximum_fee=Decimal("-1.0000"),
                )

    def test_database_rejects_invalid_effective_date_range(self):
        fee = PaymentProviderFeeFactory()
        now = timezone.now()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.filter(pk=fee.pk).update(
                    effective_from=now,
                    effective_until=now - timedelta(seconds=1),
                )

    def test_database_unique_constraint_rejects_duplicate_provider_name(self):
        provider = PaymentProviderFactory()
        PaymentProviderFeeFactory(
            provider=provider,
            name="Duplicate Fee",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFee.objects.create(
                    provider=provider,
                    name="Duplicate Fee",
                    fee_type=PaymentProviderFee.FeeType.TRANSACTION,
                    calculation_type=PaymentProviderFee.CalculationType.FIXED,
                    application_type=PaymentProviderFee.ApplicationType.ALL,
                    fixed_amount=Decimal("10.0000"),
                    percentage=Decimal("0"),
                    currency="NGN",
                    metadata={},
                )

    def test_deleting_provider_cascades_to_its_fees(self):
        provider = PaymentProviderFactory()
        fee = PaymentProviderFeeFactory(provider=provider)
        fee_id = fee.pk

        provider.delete()

        assert not PaymentProviderFee.objects.filter(pk=fee_id).exists()


class TestPaymentProviderFeeUpdates:
    def test_can_update_description(self):
        fee = PaymentProviderFeeFactory()

        fee.description = "Updated fee description."
        fee.save()
        fee.refresh_from_db()

        assert fee.description == "Updated fee description."

    def test_can_update_fee_type(self):
        fee = PaymentProviderFeeFactory(
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )

        fee.fee_type = PaymentProviderFee.FeeType.SETTLEMENT
        fee.save()
        fee.refresh_from_db()

        assert fee.fee_type == PaymentProviderFee.FeeType.SETTLEMENT

    def test_can_deactivate_fee(self):
        fee = PaymentProviderFeeFactory(is_active=True)

        fee.is_active = False
        fee.save()
        fee.refresh_from_db()

        assert fee.is_active is False

    def test_can_reactivate_fee(self):
        fee = PaymentProviderFeeFactory(is_active=False)

        fee.is_active = True
        fee.save()
        fee.refresh_from_db()

        assert fee.is_active is True

    def test_can_update_metadata(self):
        fee = PaymentProviderFeeFactory()

        fee.metadata = {"updated": True, "revision": 2}
        fee.save()
        fee.refresh_from_db()

        assert fee.metadata == {"updated": True, "revision": 2}

    def test_can_update_effective_period(self):
        fee = PaymentProviderFeeFactory()
        start = timezone.now()
        end = start + timedelta(days=30)

        fee.effective_from = start
        fee.effective_until = end
        fee.save()
        fee.refresh_from_db()

        assert fee.effective_from == start
        assert fee.effective_until == end

    def test_can_change_provider(self):
        fee = PaymentProviderFeeFactory()
        new_provider = PaymentProviderFactory()

        fee.provider = new_provider
        fee.save()
        fee.refresh_from_db()

        assert fee.provider_id == new_provider.pk