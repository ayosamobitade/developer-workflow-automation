from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)
from core.finance.payment_providers.tests.factories.payment_provider_commission_factory import (
    PaymentProviderCommissionFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCommissionCreation:
    def test_factory_creates_valid_commission(self):
        commission = PaymentProviderCommissionFactory()

        assert commission.pk is not None
        assert commission.provider is not None
        assert commission.name
        assert commission.code
        assert commission.calculation_type == (
            PaymentProviderCommission.CalculationType.FIXED
        )
        assert commission.fixed_amount == Decimal("100.0000")
        assert commission.percentage == Decimal("0.000000")
        assert commission.currency == "NGN"
        assert commission.is_active is True

    def test_default_values_are_applied(self):
        commission = PaymentProviderCommissionFactory()

        assert commission.commission_type == (
            PaymentProviderCommission.CommissionType.TRANSACTION
        )
        assert commission.direction == PaymentProviderCommission.Direction.EARNED
        assert commission.application_type == (
            PaymentProviderCommission.ApplicationType.ALL
        )
        assert commission.minimum_commission is None
        assert commission.maximum_commission is None
        assert commission.minimum_transaction_amount is None
        assert commission.maximum_transaction_amount is None
        assert commission.metadata == {}

    def test_uuid_primary_key_is_generated(self):
        commission = PaymentProviderCommissionFactory()

        assert commission.pk is not None
        assert str(commission.pk)

    def test_timestamps_are_populated(self):
        commission = PaymentProviderCommissionFactory()

        assert commission.created_at is not None
        assert commission.updated_at is not None

    def test_string_representation(self):
        commission = PaymentProviderCommissionFactory()

        assert str(commission) == (
            f"{commission.provider.name} - {commission.name}"
        )

    def test_provider_relationship_uses_commissions_related_name(self):
        provider = PaymentProviderFactory()
        commission = PaymentProviderCommissionFactory(provider=provider)

        assert provider.commissions.get(pk=commission.pk) == commission

    def test_multiple_commissions_can_belong_to_same_provider(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderCommissionFactory(provider=provider)
        second = PaymentProviderCommissionFactory(provider=provider)

        assert provider.commissions.count() == 2
        assert first.provider_id == second.provider_id

    def test_different_providers_can_use_same_code(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderCommissionFactory(
            provider=first_provider,
            code="standard-commission",
        )
        second = PaymentProviderCommissionFactory(
            provider=second_provider,
            code="standard-commission",
        )

        assert first.code == second.code
        assert first.provider_id != second.provider_id


class TestPaymentProviderCommissionCalculationTypes:
    def test_fixed_commission_is_valid(self):
        commission = PaymentProviderCommissionFactory(
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
            fixed_amount=Decimal("125.5000"),
            percentage=Decimal("0"),
            currency="NGN",
        )

        assert commission.calculation_type == "FIXED"
        assert commission.fixed_amount == Decimal("125.5000")
        assert commission.percentage == Decimal("0")
        assert commission.currency == "NGN"

    def test_percentage_commission_is_valid_without_currency(self):
        commission = PaymentProviderCommissionFactory(
            percentage_based=True,
        )

        assert commission.calculation_type == "PERCENTAGE"
        assert commission.fixed_amount == Decimal("0")
        assert commission.percentage == Decimal("1.500000")
        assert commission.currency == ""

    def test_percentage_commission_can_have_currency(self):
        commission = PaymentProviderCommissionFactory(
            calculation_type=PaymentProviderCommission.CalculationType.PERCENTAGE,
            fixed_amount=Decimal("0"),
            percentage=Decimal("2.5"),
            currency="USD",
        )

        assert commission.currency == "USD"

    def test_combined_commission_is_valid(self):
        commission = PaymentProviderCommissionFactory(combined=True)

        assert commission.calculation_type == "FIXED_AND_PERCENTAGE"
        assert commission.fixed_amount == Decimal("50.0000")
        assert commission.percentage == Decimal("1.500000")
        assert commission.currency == "NGN"

    def test_fixed_commission_requires_positive_fixed_amount(self):
        commission = PaymentProviderCommissionFactory.build(
            fixed_amount=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_fixed_commission_rejects_percentage_component(self):
        commission = PaymentProviderCommissionFactory.build(
            percentage=Decimal("1.5"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_percentage_commission_requires_positive_percentage(self):
        commission = PaymentProviderCommissionFactory.build(
            percentage_based=True,
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_percentage_commission_rejects_fixed_amount_component(self):
        commission = PaymentProviderCommissionFactory.build(
            percentage_based=True,
            fixed_amount=Decimal("10"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_combined_commission_requires_positive_fixed_amount(self):
        commission = PaymentProviderCommissionFactory.build(
            combined=True,
            fixed_amount=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_combined_commission_requires_positive_percentage(self):
        commission = PaymentProviderCommissionFactory.build(
            combined=True,
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_fixed_commission_requires_currency(self):
        commission = PaymentProviderCommissionFactory.build(
            currency="",
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_combined_commission_requires_currency(self):
        commission = PaymentProviderCommissionFactory.build(
            combined=True,
            currency="",
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "currency" in exc_info.value.message_dict


class TestPaymentProviderCommissionValidation:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("fixed_amount", Decimal("-1")),
            ("percentage", Decimal("-0.1")),
            ("percentage", Decimal("100.000001")),
            ("minimum_commission", Decimal("-1")),
            ("maximum_commission", Decimal("-1")),
            ("minimum_transaction_amount", Decimal("-1")),
            ("maximum_transaction_amount", Decimal("-1")),
        ],
    )
    def test_negative_or_out_of_range_values_are_rejected(self, field, value):
        commission = PaymentProviderCommissionFactory.build(**{field: value})

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert field in exc_info.value.message_dict

    def test_percentage_cannot_exceed_one_hundred(self):
        commission = PaymentProviderCommissionFactory.build(
            percentage_based=True,
            percentage=Decimal("100.000001"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_minimum_commission_cannot_exceed_maximum_commission(self):
        commission = PaymentProviderCommissionFactory.build(
            minimum_commission=Decimal("500"),
            maximum_commission=Decimal("100"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "maximum_commission" in exc_info.value.message_dict

    def test_minimum_transaction_amount_cannot_exceed_maximum(self):
        commission = PaymentProviderCommissionFactory.build(
            minimum_transaction_amount=Decimal("1000"),
            maximum_transaction_amount=Decimal("500"),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_effective_until_cannot_precede_effective_from(self):
        now = timezone.now()
        commission = PaymentProviderCommissionFactory.build(
            effective_from=now,
            effective_until=now - timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_name_is_trimmed(self):
        commission = PaymentProviderCommissionFactory.build(
            name="  Transaction Commission  ",
        )

        commission.full_clean()

        assert commission.name == "Transaction Commission"

    def test_blank_name_is_rejected(self):
        commission = PaymentProviderCommissionFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_code_is_trimmed_and_lowercased(self):
        commission = PaymentProviderCommissionFactory.build(
            code="  STANDARD-COMMISSION  ",
        )

        commission.full_clean()

        assert commission.code == "standard-commission"

    def test_blank_code_is_rejected(self):
        commission = PaymentProviderCommissionFactory.build(code="   ")

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("commission_type", "INVALID"),
            ("direction", "INVALID"),
            ("calculation_type", "INVALID"),
            ("application_type", "INVALID"),
        ],
    )
    def test_invalid_choice_values_are_rejected(self, field, value):
        commission = PaymentProviderCommissionFactory.build(
            **{field: value},
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency",
        ["N", "NGNN", "12A", "N G"],
    )
    def test_invalid_currency_is_rejected(self, currency):
        commission = PaymentProviderCommissionFactory.build(
            currency=currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_currency_is_normalized_to_uppercase(self):
        commission = PaymentProviderCommissionFactory.build(
            currency="ngn",
        )

        commission.full_clean()

        assert commission.currency == "NGN"

    @pytest.mark.parametrize(
        "country_code",
        ["N", "NGA", "1G", "N G"],
    )
    def test_invalid_country_code_is_rejected(self, country_code):
        commission = PaymentProviderCommissionFactory.build(
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_country_code_is_normalized_to_uppercase(self):
        commission = PaymentProviderCommissionFactory.build(
            country_code="ng",
        )

        commission.full_clean()

        assert commission.country_code == "NG"

    def test_payment_method_code_is_normalized(self):
        commission = PaymentProviderCommissionFactory.build(
            payment_method_code="  CARD  ",
        )

        commission.full_clean()

        assert commission.payment_method_code == "card"

    def test_metadata_must_be_a_dictionary(self):
        commission = PaymentProviderCommissionFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            commission.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        commission = PaymentProviderCommissionFactory.build(
            metadata=None,
        )

        commission.full_clean()

        assert commission.metadata == {}

    def test_empty_optional_fields_are_valid(self):
        commission = PaymentProviderCommissionFactory.build(
            description="",
            country_code="",
            payment_method_code="",
            minimum_commission=None,
            maximum_commission=None,
            minimum_transaction_amount=None,
            maximum_transaction_amount=None,
            effective_from=None,
            effective_until=None,
        )

        commission.full_clean()


class TestPaymentProviderCommissionChoices:
    @pytest.mark.parametrize(
        "commission_type",
        PaymentProviderCommission.CommissionType.values,
    )
    def test_supported_commission_types_are_valid(self, commission_type):
        commission = PaymentProviderCommissionFactory.build(
            commission_type=commission_type,
        )

        commission.full_clean()

        assert commission.commission_type == commission_type

    @pytest.mark.parametrize(
        "direction",
        PaymentProviderCommission.Direction.values,
    )
    def test_supported_directions_are_valid(self, direction):
        commission = PaymentProviderCommissionFactory.build(
            direction=direction,
        )

        commission.full_clean()

        assert commission.direction == direction

    @pytest.mark.parametrize(
        "application_type",
        PaymentProviderCommission.ApplicationType.values,
    )
    def test_supported_application_types_are_valid(self, application_type):
        commission = PaymentProviderCommissionFactory.build(
            application_type=application_type,
        )

        commission.full_clean()

        assert commission.application_type == application_type


class TestPaymentProviderCommissionPersistence:
    def test_save_runs_full_clean(self):
        commission = PaymentProviderCommissionFactory.build(
            name="   ",
        )

        with pytest.raises(ValidationError):
            commission.save()

    def test_save_persists_normalized_values(self):
        commission = PaymentProviderCommissionFactory.build(
            currency="ngn",
            country_code="ng",
            payment_method_code="CARD",
            code="STANDARD-COMMISSION",
        )

        commission.save()
        commission.refresh_from_db()

        assert commission.currency == "NGN"
        assert commission.country_code == "NG"
        assert commission.payment_method_code == "card"
        assert commission.code == "standard-commission"

    def test_update_changes_updated_at(self):
        commission = PaymentProviderCommissionFactory()
        original_updated_at = commission.updated_at

        commission.name = "Updated Commission"
        commission.save()
        commission.refresh_from_db()

        assert commission.updated_at >= original_updated_at
        assert commission.name == "Updated Commission"

    def test_provider_deletion_cascades_to_commissions(self):
        commission = PaymentProviderCommissionFactory()
        commission_id = commission.pk
        provider = commission.provider

        provider.delete()

        assert not PaymentProviderCommission.objects.filter(
            pk=commission_id,
        ).exists()

    def test_duplicate_code_for_same_provider_is_rejected(self):
        provider = PaymentProviderFactory()
        PaymentProviderCommissionFactory(
            provider=provider,
            code="duplicate-commission",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommissionFactory(
                    provider=provider,
                    code="duplicate-commission",
                )

    def test_same_name_can_be_used_for_different_codes(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderCommissionFactory(
            provider=provider,
            name="Transaction Commission",
            code="transaction-commission",
        )
        second = PaymentProviderCommissionFactory(
            provider=provider,
            name="Transaction Commission",
            code="transaction-commission-secondary",
        )

        assert first.pk != second.pk


class TestPaymentProviderCommissionDatabaseConstraints:
    def test_database_rejects_negative_fixed_amount(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(fixed_amount=Decimal("-1"))

    def test_database_rejects_negative_percentage(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(percentage=Decimal("-1"))

    def test_database_rejects_percentage_above_one_hundred(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(percentage=Decimal("100.000001"))

    def test_database_rejects_negative_minimum_commission(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(minimum_commission=Decimal("-1"))

    def test_database_rejects_negative_maximum_commission(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(maximum_commission=Decimal("-1"))

    def test_database_rejects_minimum_commission_above_maximum(self):
        commission = PaymentProviderCommissionFactory(
            minimum_commission=Decimal("10"),
            maximum_commission=Decimal("100"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(maximum_commission=Decimal("5"))

    def test_database_rejects_negative_minimum_transaction_amount(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(minimum_transaction_amount=Decimal("-1"))

    def test_database_rejects_negative_maximum_transaction_amount(self):
        commission = PaymentProviderCommissionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(maximum_transaction_amount=Decimal("-1"))

    def test_database_rejects_invalid_transaction_amount_range(self):
        commission = PaymentProviderCommissionFactory(
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("500"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(maximum_transaction_amount=Decimal("50"))

    def test_database_rejects_invalid_effective_date_range(self):
        now = timezone.now()
        commission = PaymentProviderCommissionFactory(
            effective_from=now,
            effective_until=now + timedelta(days=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCommission.objects.filter(
                    pk=commission.pk,
                ).update(effective_until=now - timedelta(days=1))


class TestPaymentProviderCommissionQueryBehavior:
    def test_default_ordering_uses_provider_commission_type_and_name(self):
        provider = PaymentProviderFactory()
        first = PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            name="A Commission",
        )
        second = PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            name="B Commission",
        )

        commissions = list(
            PaymentProviderCommission.objects.filter(provider=provider),
        )

        assert commissions.index(first) < commissions.index(second)

    def test_active_and_inactive_commissions_can_be_filtered(self):
        provider = PaymentProviderFactory()
        active = PaymentProviderCommissionFactory(provider=provider)
        inactive = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        active_commissions = PaymentProviderCommission.objects.filter(
            provider=provider,
            is_active=True,
        )
        inactive_commissions = PaymentProviderCommission.objects.filter(
            provider=provider,
            is_active=False,
        )

        assert active in active_commissions
        assert inactive in inactive_commissions

    def test_commission_can_be_filtered_by_country_and_payment_method(self):
        commission = PaymentProviderCommissionFactory(
            country_restricted=True,
            payment_method_restricted=True,
        )

        result = PaymentProviderCommission.objects.filter(
            country_code="NG",
            payment_method_code="card",
        )

        assert commission in result

    def test_commission_can_be_filtered_by_application_type(self):
        commission = PaymentProviderCommissionFactory(international=True)

        result = PaymentProviderCommission.objects.filter(
            application_type=PaymentProviderCommission.ApplicationType.INTERNATIONAL,
        )

        assert commission in result