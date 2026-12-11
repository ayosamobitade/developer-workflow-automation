from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)
from core.finance.payment_providers.services.provider_pricing.payment_provider_fee_rule_service import (
    activate_payment_provider_fee_rule,
    activate_payment_provider_fee_rule_by_id,
    bulk_activate_payment_provider_fee_rules,
    bulk_create_payment_provider_fee_rules,
    bulk_deactivate_payment_provider_fee_rules,
    clear_payment_provider_fee_rule_schedule,
    count_payment_provider_fee_rules,
    create_payment_provider_fee_rule,
    deactivate_payment_provider_fee_rule,
    deactivate_payment_provider_fee_rule_by_id,
    delete_payment_provider_fee_rule,
    delete_payment_provider_fee_rule_by_id,
    list_active_payment_provider_fee_rules,
    list_payment_provider_fee_rules,
    list_payment_provider_fee_rules_by_fee,
    list_payment_provider_fee_rules_by_provider,
    list_payment_provider_fee_rules_for_evaluation,
    payment_provider_fee_rule_code_exists,
    payment_provider_fee_rule_name_exists,
    retrieve_payment_provider_fee_rule,
    retrieve_payment_provider_fee_rule_by_code,
    retrieve_payment_provider_fee_rule_by_name,
    retrieve_payment_provider_fee_rule_for_provider,
    schedule_payment_provider_fee_rule,
    update_payment_provider_fee_rule,
    update_payment_provider_fee_rule_by_id,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    PaymentProviderFeeFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_rule_factory import (
    PaymentProviderFeeRuleFactory,
)


pytestmark = pytest.mark.django_db


def valid_rule_data(**overrides):
    data = {
        "name": "International Transfer Rule",
        "code": "international-transfer-rule",
        "rule_type": PaymentProviderFeeRule.RuleType.CONDITIONAL,
        "action_type": PaymentProviderFeeRule.ActionType.OVERRIDE,
        "calculation_type": PaymentProviderFeeRule.CalculationType.FIXED,
        "fixed_amount": Decimal("5.0000"),
        "percentage": Decimal("0.000000"),
        "currency": "NGN",
        "country_code": "NG",
        "payment_method_code": "bank_transfer",
        "application_type": "INTERNATIONAL",
        "conditions": {"transaction_type": "international"},
        "priority": 50,
        "is_active": True,
        "metadata": {"source": "test"},
    }
    data.update(overrides)
    return data


class TestCreatePaymentProviderFeeRule:
    def test_creates_rule_with_fee_and_data(self):
        fee = PaymentProviderFeeFactory()

        rule = create_payment_provider_fee_rule(
            fee=fee,
            data=valid_rule_data(),
        )

        assert rule.pk is not None
        assert rule.fee == fee
        assert rule.name == "International Transfer Rule"
        assert rule.code == "international-transfer-rule"
        assert rule.rule_type == PaymentProviderFeeRule.RuleType.CONDITIONAL
        assert rule.fixed_amount == Decimal("5.0000")
        assert rule.currency == "NGN"
        assert rule.country_code == "NG"
        assert rule.payment_method_code == "bank_transfer"
        assert rule.conditions == {"transaction_type": "international"}
        assert rule.metadata == {"source": "test"}

    def test_keyword_arguments_are_accepted(self):
        fee = PaymentProviderFeeFactory()

        rule = create_payment_provider_fee_rule(
            fee=fee,
            name="Keyword Rule",
            code="keyword-rule",
            fixed_amount=Decimal("8.0000"),
            percentage=Decimal("0.000000"),
        )

        assert rule.fee == fee
        assert rule.name == "Keyword Rule"
        assert rule.code == "keyword-rule"

    def test_keyword_arguments_override_data_values(self):
        fee = PaymentProviderFeeFactory()

        rule = create_payment_provider_fee_rule(
            fee=fee,
            data=valid_rule_data(name="Original Name"),
            name="Overridden Name",
        )

        assert rule.name == "Overridden Name"

    def test_fee_argument_overrides_fee_in_data(self):
        supplied_fee = PaymentProviderFeeFactory()
        other_fee = PaymentProviderFeeFactory()

        rule = create_payment_provider_fee_rule(
            fee=supplied_fee,
            data=valid_rule_data(fee=other_fee),
        )

        assert rule.fee == supplied_fee

    def test_normalizes_string_fields_before_saving(self):
        fee = PaymentProviderFeeFactory()

        rule = create_payment_provider_fee_rule(
            fee=fee,
            data=valid_rule_data(
                name="  Normalized Rule  ",
                code="  NORMALIZED-RULE  ",
                currency="usd",
                country_code="ng",
                payment_method_code="  CARD  ",
            ),
        )

        assert rule.name == "Normalized Rule"
        assert rule.code == "normalized-rule"
        assert rule.currency == "USD"
        assert rule.country_code == "NG"
        assert rule.payment_method_code == "card"

    def test_rejects_unsupported_fields(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_fee_rule(
                fee=fee,
                data=valid_rule_data(created_at=timezone.now()),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_rejects_non_dictionary_data(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_fee_rule(
                fee=fee,
                data="invalid",
            )

        assert "detail" in exc_info.value.message_dict

    def test_rejects_invalid_model_configuration(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_fee_rule(
                fee=fee,
                data=valid_rule_data(fixed_amount=Decimal("0.0000")),
            )

    def test_translates_integrity_error_to_validation_error(self):
        fee = PaymentProviderFeeFactory()

        with patch.object(
            PaymentProviderFeeRule,
            "save",
            side_effect=IntegrityError("database constraint failure"),
        ):
            with pytest.raises(ValidationError) as exc_info:
                create_payment_provider_fee_rule(
                    fee=fee,
                    data=valid_rule_data(),
                )

        assert "detail" in exc_info.value.message_dict


class TestUpdatePaymentProviderFeeRule:
    def test_updates_supplied_fields(self):
        rule = PaymentProviderFeeRuleFactory()

        updated = update_payment_provider_fee_rule(
            rule=rule,
            data={
                "name": "Updated Rule",
                "description": "Updated description",
                "priority": 25,
            },
        )

        assert updated.pk == rule.pk
        assert updated.name == "Updated Rule"
        assert updated.description == "Updated description"
        assert updated.priority == 25

    def test_updates_using_keyword_arguments(self):
        rule = PaymentProviderFeeRuleFactory()

        updated = update_payment_provider_fee_rule(
            rule=rule,
            name="Keyword Updated Rule",
        )

        assert updated.name == "Keyword Updated Rule"

    def test_normalizes_updated_string_fields(self):
        rule = PaymentProviderFeeRuleFactory()

        updated = update_payment_provider_fee_rule(
            rule=rule,
            name="  Updated Name  ",
            code="  UPDATED-CODE  ",
            currency="usd",
            country_code="ng",
            payment_method_code="  CARD  ",
        )

        assert updated.name == "Updated Name"
        assert updated.code == "updated-code"
        assert updated.currency == "USD"
        assert updated.country_code == "NG"
        assert updated.payment_method_code == "card"

    def test_preserves_fields_not_in_update_data(self):
        rule = PaymentProviderFeeRuleFactory(
            description="Original description",
            priority=80,
        )

        updated = update_payment_provider_fee_rule(
            rule=rule,
            name="Changed Name",
        )

        assert updated.description == "Original description"
        assert updated.priority == 80

    def test_rejects_invalid_rule_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_fee_rule(
                rule=object(),
                name="Invalid",
            )

        assert "rule" in exc_info.value.message_dict

    def test_rejects_unsupported_update_fields(self):
        rule = PaymentProviderFeeRuleFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_fee_rule(
                rule=rule,
                created_at=timezone.now(),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_rejects_invalid_updated_configuration(self):
        rule = PaymentProviderFeeRuleFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_fee_rule(
                rule=rule,
                fixed_amount=Decimal("0.0000"),
            )

    def test_translates_integrity_error_to_validation_error(self):
        rule = PaymentProviderFeeRuleFactory()

        with patch.object(
            PaymentProviderFeeRule,
            "save",
            side_effect=IntegrityError("database constraint failure"),
        ):
            with pytest.raises(ValidationError) as exc_info:
                update_payment_provider_fee_rule(
                    rule=rule,
                    name="Updated Rule",
                )

        assert "detail" in exc_info.value.message_dict

    def test_update_by_id_updates_matching_rule(self):
        rule = PaymentProviderFeeRuleFactory()

        updated = update_payment_provider_fee_rule_by_id(
            rule_id=rule.pk,
            data={"name": "Updated By ID"},
        )

        assert updated.pk == rule.pk
        assert updated.name == "Updated By ID"

    def test_update_by_id_enforces_fee_ownership(self):
        rule = PaymentProviderFeeRuleFactory()
        another_fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_fee_rule_by_id(
                rule_id=rule.pk,
                fee_id=another_fee.pk,
                name="Should Not Update",
            )

        assert "rule" in exc_info.value.message_dict
        rule.refresh_from_db()
        assert rule.name != "Should Not Update"

    def test_update_by_id_enforces_provider_ownership(self):
        rule = PaymentProviderFeeRuleFactory()
        another_fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_fee_rule_by_id(
                rule_id=rule.pk,
                provider_id=another_fee.provider_id,
                name="Should Not Update",
            )

        rule.refresh_from_db()
        assert rule.name != "Should Not Update"

    def test_update_by_id_rejects_missing_rule(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_fee_rule_by_id(
                rule_id="00000000-0000-0000-0000-000000000000",
                name="Missing Rule",
            )

        assert "rule" in exc_info.value.message_dict


class TestDeletePaymentProviderFeeRule:
    def test_deletes_persisted_rule(self):
        rule = PaymentProviderFeeRuleFactory()
        rule_id = rule.pk

        deleted_count, deleted_objects = delete_payment_provider_fee_rule(
            rule=rule,
        )

        assert deleted_count >= 1
        assert PaymentProviderFeeRule.objects.filter(pk=rule_id).exists() is False
        assert deleted_objects

    def test_rejects_invalid_rule_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_fee_rule(rule=object())

        assert "rule" in exc_info.value.message_dict

    def test_rejects_unsaved_rule(self):
        rule = PaymentProviderFeeRuleFactory.build()

        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_fee_rule(rule=rule)

        assert "rule" in exc_info.value.message_dict

    def test_deletes_rule_by_id(self):
        rule = PaymentProviderFeeRuleFactory()
        rule_id = rule.pk

        deleted_count, _ = delete_payment_provider_fee_rule_by_id(
            rule_id=rule_id,
        )

        assert deleted_count >= 1
        assert PaymentProviderFeeRule.objects.filter(pk=rule_id).exists() is False

    def test_delete_by_id_enforces_fee_ownership(self):
        rule = PaymentProviderFeeRuleFactory()
        another_fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            delete_payment_provider_fee_rule_by_id(
                rule_id=rule.pk,
                fee_id=another_fee.pk,
            )

        assert PaymentProviderFeeRule.objects.filter(pk=rule.pk).exists()

    def test_delete_by_id_rejects_missing_rule(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_fee_rule_by_id(
                rule_id="00000000-0000-0000-0000-000000000000",
            )

        assert "rule" in exc_info.value.message_dict


class TestRetrievePaymentProviderFeeRule:
    def test_retrieves_rule_by_id(self):
        rule = PaymentProviderFeeRuleFactory()

        retrieved = retrieve_payment_provider_fee_rule(rule_id=rule.pk)

        assert retrieved == rule

    def test_returns_none_for_unknown_id(self):
        retrieved = retrieve_payment_provider_fee_rule(
            rule_id="00000000-0000-0000-0000-000000000000",
        )

        assert retrieved is None

    def test_retrieves_rule_by_code_within_fee(self):
        rule = PaymentProviderFeeRuleFactory(code="unique-rule-code")

        retrieved = retrieve_payment_provider_fee_rule_by_code(
            fee_id=rule.fee_id,
            code=" UNIQUE-RULE-CODE ",
        )

        assert retrieved == rule

    def test_returns_none_for_code_from_another_fee(self):
        rule = PaymentProviderFeeRuleFactory()
        another_fee = PaymentProviderFeeFactory()

        retrieved = retrieve_payment_provider_fee_rule_by_code(
            fee_id=another_fee.pk,
            code=rule.code,
        )

        assert retrieved is None

    def test_retrieves_rule_by_name_within_fee(self):
        rule = PaymentProviderFeeRuleFactory(name="Unique Rule Name")

        retrieved = retrieve_payment_provider_fee_rule_by_name(
            fee_id=rule.fee_id,
            name=" UNIQUE RULE NAME ",
        )

        assert retrieved == rule

    def test_returns_none_for_blank_code_or_name(self):
        rule = PaymentProviderFeeRuleFactory()

        assert (
            retrieve_payment_provider_fee_rule_by_code(
                fee_id=rule.fee_id,
                code=" ",
            )
            is None
        )
        assert (
            retrieve_payment_provider_fee_rule_by_name(
                fee_id=rule.fee_id,
                name=" ",
            )
            is None
        )

    def test_retrieves_rule_only_for_matching_provider(self):
        rule = PaymentProviderFeeRuleFactory()

        retrieved = retrieve_payment_provider_fee_rule_for_provider(
            provider_id=rule.fee.provider_id,
            rule_id=rule.pk,
        )

        assert retrieved == rule

    def test_provider_retrieval_rejects_another_provider(self):
        rule = PaymentProviderFeeRuleFactory()
        another_fee = PaymentProviderFeeFactory()

        retrieved = retrieve_payment_provider_fee_rule_for_provider(
            provider_id=another_fee.provider_id,
            rule_id=rule.pk,
        )

        assert retrieved is None


class TestListPaymentProviderFeeRules:
    def test_lists_rules_using_selector_filters(self):
        fee = PaymentProviderFeeFactory()
        matching = PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.TIERED,
            currency="USD",
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
            currency="NGN",
        )

        results = list(
            list_payment_provider_fee_rules(
                fee_id=fee.pk,
                rule_type=PaymentProviderFeeRule.RuleType.TIERED,
                currency="usd",
            )
        )

        assert results == [matching]

    def test_lists_rules_by_fee(self):
        fee = PaymentProviderFeeFactory()
        first = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=10,
            name="First Rule",
        )
        second = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=20,
            name="Second Rule",
        )
        PaymentProviderFeeRuleFactory()

        results = list(list_payment_provider_fee_rules_by_fee(fee_id=fee.pk))

        assert results == [first, second]

    def test_filters_rules_by_fee_rule_type_and_active_status(self):
        fee = PaymentProviderFeeFactory()
        matching = PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.TIERED,
            is_active=True,
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
            is_active=True,
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.TIERED,
            is_active=False,
        )

        results = list(
            list_payment_provider_fee_rules_by_fee(
                fee_id=fee.pk,
                rule_type=PaymentProviderFeeRule.RuleType.TIERED,
                is_active=True,
            )
        )

        assert results == [matching]

    def test_lists_rules_by_provider(self):
        fee = PaymentProviderFeeFactory()
        matching = PaymentProviderFeeRuleFactory(fee=fee)
        PaymentProviderFeeRuleFactory()

        results = list(
            list_payment_provider_fee_rules_by_provider(
                provider_id=fee.provider_id,
            )
        )

        assert matching in results
        assert all(
            rule.fee.provider_id == fee.provider_id
            for rule in results
        )

    def test_filters_provider_rules_by_fee(self):
        fee = PaymentProviderFeeFactory()
        matching = PaymentProviderFeeRuleFactory(fee=fee)
        another_fee = PaymentProviderFeeFactory(provider=fee.provider)
        PaymentProviderFeeRuleFactory(fee=another_fee)

        results = list(
            list_payment_provider_fee_rules_by_provider(
                provider_id=fee.provider_id,
                fee_id=fee.pk,
            )
        )

        assert results == [matching]

    def test_lists_only_active_effective_rules(self):
        fee = PaymentProviderFeeFactory()
        now = timezone.now()

        active = PaymentProviderFeeRuleFactory(
            fee=fee,
            is_active=True,
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            is_active=False,
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            is_active=True,
            effective_from=now + timedelta(hours=1),
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            is_active=True,
            effective_until=now - timedelta(hours=1),
        )

        results = list(
            list_active_payment_provider_fee_rules(
                fee_id=fee.pk,
                at=now,
            )
        )

        assert results == [active]

    def test_active_rule_listing_applies_market_and_transaction_filters(self):
        fee = PaymentProviderFeeFactory()
        matching = PaymentProviderFeeRuleFactory(
            fee=fee,
            currency="USD",
            country_code="US",
            payment_method_code="card",
            application_type="INTERNATIONAL",
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            currency="NGN",
            country_code="NG",
            payment_method_code="bank_transfer",
            application_type="DOMESTIC",
        )

        results = list(
            list_active_payment_provider_fee_rules(
                fee_id=fee.pk,
                currency="USD",
                country_code="US",
                payment_method_code="card",
                application_type="INTERNATIONAL",
            )
        )

        assert results == [matching]

    def test_lists_rules_matching_evaluation_criteria(self):
        fee = PaymentProviderFeeFactory()
        now = timezone.now()

        matching = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=10,
            currency="USD",
            country_code="US",
            payment_method_code="card",
            application_type="INTERNATIONAL",
            minimum_transaction_amount=Decimal("100.0000"),
            maximum_transaction_amount=Decimal("500.0000"),
            effective_from=now - timedelta(hours=1),
            effective_until=now + timedelta(hours=1),
        )
        unrestricted = PaymentProviderFeeRuleFactory(
            fee=fee,
            priority=20,
            currency="",
            country_code="",
            payment_method_code="",
            application_type="ALL",
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            currency="NGN",
            country_code="NG",
            payment_method_code="bank_transfer",
            application_type="DOMESTIC",
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            is_active=False,
        )

        results = list(
            list_payment_provider_fee_rules_for_evaluation(
                fee_id=fee.pk,
                at=now,
                transaction_amount=Decimal("250.0000"),
                currency="USD",
                country_code="US",
                payment_method_code="card",
                application_type="INTERNATIONAL",
            )
        )

        assert results == [matching, unrestricted]

    def test_evaluation_excludes_rules_outside_transaction_amount_range(self):
        fee = PaymentProviderFeeFactory()
        rule = PaymentProviderFeeRuleFactory(
            fee=fee,
            minimum_transaction_amount=Decimal("100.0000"),
            maximum_transaction_amount=Decimal("200.0000"),
        )

        results = list(
            list_payment_provider_fee_rules_for_evaluation(
                fee_id=fee.pk,
                transaction_amount=Decimal("250.0000"),
            )
        )

        assert rule not in results


class TestPaymentProviderFeeRuleStateManagement:
    def test_activates_rule(self):
        rule = PaymentProviderFeeRuleFactory(is_active=False)

        updated = activate_payment_provider_fee_rule(rule=rule)

        assert updated.is_active is True
        rule.refresh_from_db()
        assert rule.is_active is True

    def test_deactivates_rule(self):
        rule = PaymentProviderFeeRuleFactory(is_active=True)

        updated = deactivate_payment_provider_fee_rule(rule=rule)

        assert updated.is_active is False
        rule.refresh_from_db()
        assert rule.is_active is False

    def test_activates_rule_by_id(self):
        rule = PaymentProviderFeeRuleFactory(is_active=False)

        updated = activate_payment_provider_fee_rule_by_id(
            rule_id=rule.pk,
            fee_id=rule.fee_id,
        )

        assert updated.is_active is True

    def test_deactivates_rule_by_id(self):
        rule = PaymentProviderFeeRuleFactory(is_active=True)

        updated = deactivate_payment_provider_fee_rule_by_id(
            rule_id=rule.pk,
            provider_id=rule.fee.provider_id,
        )

        assert updated.is_active is False

    def test_activation_by_id_rejects_wrong_fee(self):
        rule = PaymentProviderFeeRuleFactory(is_active=False)
        another_fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            activate_payment_provider_fee_rule_by_id(
                rule_id=rule.pk,
                fee_id=another_fee.pk,
            )

        rule.refresh_from_db()
        assert rule.is_active is False

    def test_deactivation_by_id_rejects_missing_rule(self):
        with pytest.raises(ValidationError):
            deactivate_payment_provider_fee_rule_by_id(
                rule_id="00000000-0000-0000-0000-000000000000",
            )


class TestPaymentProviderFeeRuleScheduling:
    def test_schedules_rule(self):
        rule = PaymentProviderFeeRuleFactory()
        effective_from = timezone.now() + timedelta(days=1)
        effective_until = effective_from + timedelta(days=30)

        updated = schedule_payment_provider_fee_rule(
            rule=rule,
            effective_from=effective_from,
            effective_until=effective_until,
        )

        assert updated.effective_from == effective_from
        assert updated.effective_until == effective_until

    def test_rejects_invalid_schedule(self):
        rule = PaymentProviderFeeRuleFactory()
        effective_from = timezone.now()
        effective_until = effective_from - timedelta(days=1)

        with pytest.raises(ValidationError):
            schedule_payment_provider_fee_rule(
                rule=rule,
                effective_from=effective_from,
                effective_until=effective_until,
            )

    def test_clears_existing_schedule(self):
        rule = PaymentProviderFeeRuleFactory(
            effective_from=timezone.now(),
            effective_until=timezone.now() + timedelta(days=1),
        )

        updated = clear_payment_provider_fee_rule_schedule(rule=rule)

        assert updated.effective_from is None
        assert updated.effective_until is None


class TestPaymentProviderFeeRuleExistenceAndCount:
    def test_checks_code_existence(self):
        rule = PaymentProviderFeeRuleFactory(code="existing-rule-code")

        assert payment_provider_fee_rule_code_exists(
            fee_id=rule.fee_id,
            code="existing-rule-code",
        )
        assert not payment_provider_fee_rule_code_exists(
            fee_id=rule.fee_id,
            code="missing-rule-code",
        )

    def test_code_existence_can_exclude_current_rule(self):
        rule = PaymentProviderFeeRuleFactory(code="existing-rule-code")

        assert not payment_provider_fee_rule_code_exists(
            fee_id=rule.fee_id,
            code=rule.code,
            rule_id=rule.pk,
        )

    def test_checks_name_existence(self):
        rule = PaymentProviderFeeRuleFactory(name="Existing Rule Name")

        assert payment_provider_fee_rule_name_exists(
            fee_id=rule.fee_id,
            name="Existing Rule Name",
        )
        assert not payment_provider_fee_rule_name_exists(
            fee_id=rule.fee_id,
            name="Missing Rule Name",
        )

    def test_name_existence_can_exclude_current_rule(self):
        rule = PaymentProviderFeeRuleFactory(name="Existing Rule Name")

        assert not payment_provider_fee_rule_name_exists(
            fee_id=rule.fee_id,
            name=rule.name,
            rule_id=rule.pk,
        )

    def test_counts_rules_by_fee_and_status(self):
        fee = PaymentProviderFeeFactory()
        PaymentProviderFeeRuleFactory(fee=fee, is_active=True)
        PaymentProviderFeeRuleFactory(fee=fee, is_active=True)
        PaymentProviderFeeRuleFactory(fee=fee, is_active=False)
        PaymentProviderFeeRuleFactory()

        assert count_payment_provider_fee_rules(fee_id=fee.pk) == 3
        assert (
            count_payment_provider_fee_rules(
                fee_id=fee.pk,
                is_active=True,
            )
            == 2
        )
        assert (
            count_payment_provider_fee_rules(
                fee_id=fee.pk,
                is_active=False,
            )
            == 1
        )

    def test_counts_rules_by_provider_and_rule_type(self):
        fee = PaymentProviderFeeFactory()
        PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.TIERED,
        )
        PaymentProviderFeeRuleFactory(
            fee=fee,
            rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
        )
        PaymentProviderFeeRuleFactory()

        assert (
            count_payment_provider_fee_rules(
                provider_id=fee.provider_id,
                rule_type=PaymentProviderFeeRule.RuleType.TIERED,
            )
            == 1
        )


class TestBulkPaymentProviderFeeRuleOperations:
    def test_bulk_creates_rules_for_fee(self):
        fee = PaymentProviderFeeFactory()

        created = bulk_create_payment_provider_fee_rules(
            fee=fee,
            rules=[
                valid_rule_data(
                    name="Bulk Rule One",
                    code="bulk-rule-one",
                ),
                valid_rule_data(
                    name="Bulk Rule Two",
                    code="bulk-rule-two",
                    priority=200,
                ),
            ],
        )

        assert len(created) == 2
        assert all(rule.pk is not None for rule in created)
        assert all(rule.fee_id == fee.pk for rule in created)
        assert {rule.code for rule in created} == {
            "bulk-rule-one",
            "bulk-rule-two",
        }

    def test_bulk_create_rejects_string_input(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            bulk_create_payment_provider_fee_rules(
                fee=fee,
                rules="invalid",
            )

        assert "rules" in exc_info.value.message_dict

    def test_bulk_create_rejects_dictionary_input(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            bulk_create_payment_provider_fee_rules(
                fee=fee,
                rules=valid_rule_data(),
            )

    def test_bulk_create_rejects_non_dictionary_item(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            bulk_create_payment_provider_fee_rules(
                fee=fee,
                rules=[
                    valid_rule_data(
                        name="Valid Bulk Rule",
                        code="valid-bulk-rule",
                    ),
                    "invalid",
                ],
            )

        assert "rules" in exc_info.value.message_dict
        assert PaymentProviderFeeRule.objects.filter(fee=fee).count() == 0

    def test_bulk_create_rolls_back_when_an_item_is_invalid(self):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError):
            bulk_create_payment_provider_fee_rules(
                fee=fee,
                rules=[
                    valid_rule_data(
                        name="First Bulk Rule",
                        code="first-bulk-rule",
                    ),
                    valid_rule_data(
                        name="Invalid Bulk Rule",
                        code="invalid-bulk-rule",
                        fixed_amount=Decimal("0.0000"),
                    ),
                ],
            )

        assert PaymentProviderFeeRule.objects.filter(fee=fee).count() == 0

    def test_bulk_deactivates_selected_active_rules(self):
        fee = PaymentProviderFeeFactory()
        first = PaymentProviderFeeRuleFactory(fee=fee, is_active=True)
        second = PaymentProviderFeeRuleFactory(fee=fee, is_active=True)
        inactive = PaymentProviderFeeRuleFactory(fee=fee, is_active=False)
        another_fee_rule = PaymentProviderFeeRuleFactory(is_active=True)

        count = bulk_deactivate_payment_provider_fee_rules(
            fee_id=fee.pk,
            rule_ids=[
                first.pk,
                second.pk,
                inactive.pk,
                another_fee_rule.pk,
            ],
        )

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        inactive.refresh_from_db()
        another_fee_rule.refresh_from_db()

        assert first.is_active is False
        assert second.is_active is False
        assert inactive.is_active is False
        assert another_fee_rule.is_active is True

    def test_bulk_activates_selected_inactive_rules(self):
        fee = PaymentProviderFeeFactory()
        first = PaymentProviderFeeRuleFactory(fee=fee, is_active=False)
        second = PaymentProviderFeeRuleFactory(fee=fee, is_active=False)
        active = PaymentProviderFeeRuleFactory(fee=fee, is_active=True)
        another_fee_rule = PaymentProviderFeeRuleFactory(is_active=False)

        count = bulk_activate_payment_provider_fee_rules(
            fee_id=fee.pk,
            rule_ids=[
                first.pk,
                second.pk,
                active.pk,
                another_fee_rule.pk,
            ],
        )

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        active.refresh_from_db()
        another_fee_rule.refresh_from_db()

        assert first.is_active is True
        assert second.is_active is True
        assert active.is_active is True
        assert another_fee_rule.is_active is False

    @pytest.mark.parametrize(
        "operation",
        [
            bulk_activate_payment_provider_fee_rules,
            bulk_deactivate_payment_provider_fee_rules,
        ],
    )
    def test_bulk_status_operations_reject_string_ids(self, operation):
        fee = PaymentProviderFeeFactory()

        with pytest.raises(ValidationError) as exc_info:
            operation(
                fee_id=fee.pk,
                rule_ids="not-an-iterable-of-ids",
            )

        assert "rule_ids" in exc_info.value.message_dict

    def test_bulk_operations_return_zero_for_unmatched_ids(self):
        fee = PaymentProviderFeeFactory()

        assert (
            bulk_activate_payment_provider_fee_rules(
                fee_id=fee.pk,
                rule_ids=[],
            )
            == 0
        )
        assert (
            bulk_deactivate_payment_provider_fee_rules(
                fee_id=fee.pk,
                rule_ids=[],
            )
            == 0
        )