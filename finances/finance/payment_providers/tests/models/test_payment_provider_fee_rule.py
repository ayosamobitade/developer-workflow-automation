from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    PaymentProviderFeeFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_rule_factory import (
    CombinedPaymentProviderFeeRuleFactory,
    PaymentProviderFeeRuleFactory,
    PercentagePaymentProviderFeeRuleFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderFeeRuleFactory:
    def test_creates_valid_fixed_rule(self):
        rule = PaymentProviderFeeRuleFactory()

        assert isinstance(rule, PaymentProviderFeeRule)
        assert rule.pk is not None
        assert rule.fee_id is not None
        assert rule.calculation_type == PaymentProviderFeeRule.CalculationType.FIXED
        assert rule.fixed_amount == Decimal("5.0000")
        assert rule.percentage == Decimal("0.000000")
        assert rule.currency == "NGN"

    def test_creates_valid_percentage_rule(self):
        rule = PercentagePaymentProviderFeeRuleFactory()

        assert rule.calculation_type == PaymentProviderFeeRule.CalculationType.PERCENTAGE
        assert rule.fixed_amount == Decimal("0.0000")
        assert rule.percentage == Decimal("1.500000")
        assert rule.currency == "NGN"

    def test_creates_valid_combined_rule(self):
        rule = CombinedPaymentProviderFeeRuleFactory()

        assert (
            rule.calculation_type
            == PaymentProviderFeeRule.CalculationType.FIXED_AND_PERCENTAGE
        )
        assert rule.fixed_amount == Decimal("5.0000")
        assert rule.percentage == Decimal("1.500000")

    def test_generates_unique_codes_for_same_fee(self):
        fee = PaymentProviderFeeFactory()
        first = PaymentProviderFeeRuleFactory(fee=fee)
        second = PaymentProviderFeeRuleFactory(fee=fee)

        assert first.code != second.code

    def test_generates_unique_names(self):
        first = PaymentProviderFeeRuleFactory()
        second = PaymentProviderFeeRuleFactory()

        assert first.name != second.name

    def test_supports_factory_build_strategy(self):
        rule = PaymentProviderFeeRuleFactory.build()

        assert isinstance(rule, PaymentProviderFeeRule)
        assert rule.pk is None
        assert rule.fee.pk is None


class TestPaymentProviderFeeRuleModel:
    def test_uses_uuid_primary_key(self):
        rule = PaymentProviderFeeRuleFactory()

        assert rule.pk is not None
        assert len(str(rule.pk)) == 36

    def test_uses_expected_default_values(self):
        rule = PaymentProviderFeeRuleFactory()

        assert rule.rule_type == PaymentProviderFeeRule.RuleType.CONDITIONAL
        assert rule.action_type == PaymentProviderFeeRule.ActionType.OVERRIDE
        assert rule.calculation_type == PaymentProviderFeeRule.CalculationType.FIXED
        assert rule.application_type == "ALL"
        assert rule.priority == 100
        assert rule.is_active is True
        assert rule.conditions == {}
        assert rule.metadata == {}

    def test_string_representation_includes_fee_and_rule_name(self):
        rule = PaymentProviderFeeRuleFactory()

        assert str(rule) == f"{rule.fee} - {rule.name}"

    def test_orders_by_fee_priority_and_name(self):
        fee = PaymentProviderFeeFactory()
        lower_priority = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=20,
            name="Lower Priority",
        )
        higher_priority = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=100,
            name="Higher Priority",
        )
        same_priority_later_name = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=20,
            name="Zebra Rule",
        )

        rules = list(PaymentProviderFeeRule.objects.filter(fee=fee))

        assert rules == [
            lower_priority,
            same_priority_later_name,
            higher_priority,
        ]

    def test_saves_created_and_updated_timestamps(self):
        rule = PaymentProviderFeeRuleFactory()

        assert rule.created_at is not None
        assert rule.updated_at is not None

    def test_updates_updated_at_when_saved(self):
        rule = PaymentProviderFeeRuleFactory()
        original_updated_at = rule.updated_at

        rule.description = "Updated rule description"
        rule.save()

        rule.refresh_from_db()
        assert rule.updated_at >= original_updated_at
        assert rule.description == "Updated rule description"

    def test_strips_name_and_normalizes_code_on_save(self):
        rule = PaymentProviderFeeRuleFactory.build(
            fee=PaymentProviderFeeFactory(),
            name="  International Rule  ",
            code="  INTERNATIONAL-RULE  ",
        )

        rule.save()

        assert rule.name == "International Rule"
        assert rule.code == "international-rule"

    def test_normalizes_currency_and_country_code(self):
        rule = PaymentProviderFeeRuleFactory.build(
            fee=PaymentProviderFeeFactory(),
            currency=" usd ",
            country_code=" ng ",
        )

        rule.save()

        assert rule.currency == "USD"
        assert rule.country_code == "NG"

    def test_normalizes_payment_method_code(self):
        rule = PaymentProviderFeeRuleFactory.build(
            fee=PaymentProviderFeeFactory(),
            payment_method_code="  CARD ",
        )

        rule.save()

        assert rule.payment_method_code == "card"

    def test_accepts_optional_empty_market_restrictions(self):
        rule = PercentagePaymentProviderFeeRuleFactory(
            currency="",
            country_code="",
            payment_method_code="",
        )

        assert rule.currency == ""
        assert rule.country_code == ""
        assert rule.payment_method_code == ""

    def test_accepts_valid_json_objects(self):
        conditions = {
            "transaction_channel": "web",
            "risk_score": {"minimum": 10, "maximum": 50},
        }
        metadata = {"source": "pricing-engine", "version": 1}

        rule = PaymentProviderFeeRuleFactory(
            conditions=conditions,
            metadata=metadata,
        )

        assert rule.conditions == conditions
        assert rule.metadata == metadata

    def test_converts_none_conditions_and_metadata_to_empty_objects(self):
        rule = PaymentProviderFeeRuleFactory.build(
            fee=PaymentProviderFeeFactory(),
            conditions=None,
            metadata=None,
        )

        rule.save()

        assert rule.conditions == {}
        assert rule.metadata == {}

    @pytest.mark.parametrize(
        "rule_type",
        PaymentProviderFeeRule.RuleType.values,
    )
    def test_accepts_all_rule_types(self, rule_type):
        rule = PaymentProviderFeeRuleFactory(rule_type=rule_type)

        assert rule.rule_type == rule_type

    @pytest.mark.parametrize(
        "action_type",
        [
            PaymentProviderFeeRule.ActionType.OVERRIDE,
            PaymentProviderFeeRule.ActionType.ADD,
            PaymentProviderFeeRule.ActionType.SUBTRACT,
        ],
    )
    def test_accepts_supported_non_waive_action_types(self, action_type):
        rule = PaymentProviderFeeRuleFactory(action_type=action_type)

        assert rule.action_type == action_type

    @pytest.mark.parametrize(
        "application_type",
        ["ALL", "DOMESTIC", "INTERNATIONAL", "INCOMING", "OUTGOING"],
    )
    def test_accepts_all_application_types(self, application_type):
        rule = PaymentProviderFeeRuleFactory(
            application_type=application_type,
        )

        assert rule.application_type == application_type

    def test_accepts_effective_date_boundaries(self):
        effective_from = timezone.now()
        effective_until = effective_from

        rule = PaymentProviderFeeRuleFactory(
            effective_from=effective_from,
            effective_until=effective_until,
        )

        assert rule.effective_from == effective_from
        assert rule.effective_until == effective_until

    def test_accepts_valid_transaction_amount_range(self):
        rule = PaymentProviderFeeRuleFactory(
            minimum_transaction_amount=Decimal("100.0000"),
            maximum_transaction_amount=Decimal("5000.0000"),
        )

        assert rule.minimum_transaction_amount == Decimal("100.0000")
        assert rule.maximum_transaction_amount == Decimal("5000.0000")

    def test_accepts_equal_minimum_and_maximum_fee(self):
        rule = PaymentProviderFeeRuleFactory(
            minimum_fee=Decimal("5.0000"),
            maximum_fee=Decimal("5.0000"),
        )

        assert rule.minimum_fee == rule.maximum_fee

    def test_accepts_equal_minimum_and_maximum_transaction_amount(self):
        rule = PaymentProviderFeeRuleFactory(
            minimum_transaction_amount=Decimal("100.0000"),
            maximum_transaction_amount=Decimal("100.0000"),
        )

        assert (
            rule.minimum_transaction_amount
            == rule.maximum_transaction_amount
        )

    def test_accepts_percentage_at_zero_for_fixed_rule(self):
        rule = PaymentProviderFeeRuleFactory(
            percentage=Decimal("0"),
        )

        assert rule.percentage == Decimal("0")

    def test_accepts_percentage_at_one_hundred(self):
        rule = PercentagePaymentProviderFeeRuleFactory(
            percentage=Decimal("100"),
        )

        assert rule.percentage == Decimal("100")

    def test_accepts_inactive_rule(self):
        rule = PaymentProviderFeeRuleFactory(is_active=False)

        assert rule.is_active is False

    def test_accepts_zero_priority(self):
        rule = PaymentProviderFeeRuleFactory(priority=0)

        assert rule.priority == 0

    def test_fee_deletion_cascades_to_rules(self):
        rule = PaymentProviderFeeRuleFactory()
        fee = rule.fee
        rule_id = rule.pk

        fee.delete()

        assert not PaymentProviderFeeRule.objects.filter(pk=rule_id).exists()

    def test_rule_can_be_retrieved_through_fee_reverse_relation(self):
        rule = PaymentProviderFeeRuleFactory()

        assert rule in rule.fee.rules.all()


class TestPaymentProviderFeeRuleValidation:
    def test_rejects_blank_name(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.name = "   "

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_blank_code(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.code = "   "

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_rejects_invalid_rule_type(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.rule_type = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "rule_type" in exc_info.value.message_dict

    def test_rejects_invalid_action_type(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.action_type = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "action_type" in exc_info.value.message_dict

    def test_rejects_invalid_calculation_type(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.calculation_type = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "calculation_type" in exc_info.value.message_dict

    def test_rejects_invalid_application_type(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.application_type = "INVALID"

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "application_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "fixed_amount",
        [Decimal("-0.0001"), Decimal("-1.0000")],
    )
    def test_rejects_negative_fixed_amount(self, fixed_amount):
        rule = PaymentProviderFeeRuleFactory()
        rule.fixed_amount = fixed_amount

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "percentage",
        [Decimal("-0.000001"), Decimal("100.000001"), Decimal("101")],
    )
    def test_rejects_percentage_outside_valid_range(self, percentage):
        rule = PercentagePaymentProviderFeeRuleFactory()
        rule.percentage = percentage

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_fixed_rule_without_positive_fixed_amount(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.fixed_amount = Decimal("0")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_fixed_rule_with_percentage_component(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.percentage = Decimal("1.5")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_percentage_rule_without_positive_percentage(self):
        rule = PercentagePaymentProviderFeeRuleFactory()
        rule.percentage = Decimal("0")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_percentage_rule_with_fixed_component(self):
        rule = PercentagePaymentProviderFeeRuleFactory()
        rule.fixed_amount = Decimal("1.0000")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_combined_rule_without_positive_fixed_amount(self):
        rule = CombinedPaymentProviderFeeRuleFactory()
        rule.fixed_amount = Decimal("0")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_combined_rule_without_positive_percentage(self):
        rule = CombinedPaymentProviderFeeRuleFactory()
        rule.percentage = Decimal("0")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "percentage" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "minimum_fee,maximum_fee",
        [
            (Decimal("-1"), Decimal("10")),
            (Decimal("1"), Decimal("-1")),
        ],
    )
    def test_rejects_negative_fee_limits(self, minimum_fee, maximum_fee):
        rule = PaymentProviderFeeRuleFactory()
        rule.minimum_fee = minimum_fee
        rule.maximum_fee = maximum_fee

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert (
            "minimum_fee" in exc_info.value.message_dict
            or "maximum_fee" in exc_info.value.message_dict
        )

    def test_rejects_minimum_fee_greater_than_maximum_fee(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.minimum_fee = Decimal("20")
        rule.maximum_fee = Decimal("10")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "maximum_fee" in exc_info.value.message_dict

    def test_rejects_negative_minimum_transaction_amount(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.minimum_transaction_amount = Decimal("-1")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "minimum_transaction_amount" in exc_info.value.message_dict

    def test_rejects_negative_maximum_transaction_amount(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.maximum_transaction_amount = Decimal("-1")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_rejects_minimum_transaction_amount_greater_than_maximum(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.minimum_transaction_amount = Decimal("500")
        rule.maximum_transaction_amount = Decimal("100")

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_rejects_effective_until_before_effective_from(self):
        effective_from = timezone.now()
        rule = PaymentProviderFeeRuleFactory()
        rule.effective_from = effective_from
        rule.effective_until = effective_from - timedelta(days=1)

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    @pytest.mark.parametrize("currency", ["US", "USDX", "12A", "U$D"])
    def test_rejects_invalid_currency(self, currency):
        rule = PaymentProviderFeeRuleFactory()
        rule.currency = currency

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize("country_code", ["N", "NGA", "1G", "N!"])
    def test_rejects_invalid_country_code(self, country_code):
        rule = PaymentProviderFeeRuleFactory()
        rule.country_code = country_code

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_rejects_non_object_conditions(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.conditions = ["web", "mobile"]

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "conditions" in exc_info.value.message_dict

    def test_rejects_non_object_metadata(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.metadata = ["unexpected"]

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_waive_action_with_fixed_component(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.action_type = PaymentProviderFeeRule.ActionType.WAIVE

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "fixed_amount" in exc_info.value.message_dict

    def test_rejects_waive_action_with_percentage_component(self):
        rule = PercentagePaymentProviderFeeRuleFactory()
        rule.action_type = PaymentProviderFeeRule.ActionType.WAIVE

        with pytest.raises(ValidationError) as exc_info:
            rule.full_clean()

        assert "percentage" in exc_info.value.message_dict

    def test_rejects_duplicate_code_for_same_fee(self):
        first = PaymentProviderFeeRuleFactory()
        duplicate = PaymentProviderFeeRuleFactory(
            fee=first.fee,
            code=first.code,
        ) if False else None

        duplicate = PaymentProviderFeeRule(
            fee=first.fee,
            name="Duplicate Rule",
            code=first.code,
            calculation_type=PaymentProviderFeeRule.CalculationType.FIXED,
            fixed_amount=Decimal("5.0000"),
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_allows_same_code_for_different_fees(self):
        first = PaymentProviderFeeRuleFactory()
        second_fee = PaymentProviderFeeFactory()

        second = PaymentProviderFeeRuleFactory(
            fee=second_fee,
            code=first.code,
        )

        assert second.code == first.code

    def test_rejects_duplicate_code_on_save(self):
        first = PaymentProviderFeeRuleFactory()
        duplicate = PaymentProviderFeeRule(
            fee=first.fee,
            name="Duplicate Rule",
            code=first.code,
            calculation_type=PaymentProviderFeeRule.CalculationType.FIXED,
            fixed_amount=Decimal("5.0000"),
            percentage=Decimal("0"),
        )

        with pytest.raises(ValidationError):
            duplicate.save()

    def test_rejects_negative_priority(self):
        rule = PaymentProviderFeeRuleFactory()
        rule.priority = -1

        with pytest.raises(ValidationError):
            rule.full_clean()


class TestPaymentProviderFeeRuleDatabaseConstraints:
    def test_database_enforces_unique_fee_and_code(self):
        first = PaymentProviderFeeRuleFactory()
        duplicate = PaymentProviderFeeRule(
            fee=first.fee,
            name="Duplicate Rule",
            code=first.code,
            calculation_type=PaymentProviderFeeRule.CalculationType.FIXED,
            fixed_amount=Decimal("5.0000"),
            percentage=Decimal("0"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([duplicate])

    def test_database_rejects_negative_fixed_amount(self):
        rule = PaymentProviderFeeRule(
            fee=PaymentProviderFeeFactory(),
            name="Negative Fixed Amount",
            code="negative-fixed-amount",
            fixed_amount=Decimal("-1"),
            percentage=Decimal("0"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([rule])

    def test_database_rejects_percentage_above_one_hundred(self):
        rule = PaymentProviderFeeRule(
            fee=PaymentProviderFeeFactory(),
            name="Excessive Percentage",
            code="excessive-percentage",
            calculation_type=PaymentProviderFeeRule.CalculationType.PERCENTAGE,
            fixed_amount=Decimal("0"),
            percentage=Decimal("100.000001"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([rule])

    def test_database_rejects_minimum_fee_greater_than_maximum_fee(self):
        rule = PaymentProviderFeeRule(
            fee=PaymentProviderFeeFactory(),
            name="Invalid Fee Range",
            code="invalid-fee-range",
            fixed_amount=Decimal("5"),
            percentage=Decimal("0"),
            minimum_fee=Decimal("20"),
            maximum_fee=Decimal("10"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([rule])

    def test_database_rejects_invalid_transaction_amount_range(self):
        rule = PaymentProviderFeeRule(
            fee=PaymentProviderFeeFactory(),
            name="Invalid Transaction Range",
            code="invalid-transaction-range",
            fixed_amount=Decimal("5"),
            percentage=Decimal("0"),
            minimum_transaction_amount=Decimal("500"),
            maximum_transaction_amount=Decimal("100"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([rule])

    def test_database_rejects_invalid_effective_date_range(self):
        effective_from = timezone.now()
        rule = PaymentProviderFeeRule(
            fee=PaymentProviderFeeFactory(),
            name="Invalid Effective Range",
            code="invalid-effective-range",
            fixed_amount=Decimal("5"),
            percentage=Decimal("0"),
            effective_from=effective_from,
            effective_until=effective_from - timedelta(days=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeeRule.objects.bulk_create([rule])

    def test_rule_is_deleted_when_parent_fee_is_deleted(self):
        rule = PaymentProviderFeeRuleFactory()
        rule_id = rule.pk

        rule.fee.delete()

        assert not PaymentProviderFeeRule.objects.filter(pk=rule_id).exists()