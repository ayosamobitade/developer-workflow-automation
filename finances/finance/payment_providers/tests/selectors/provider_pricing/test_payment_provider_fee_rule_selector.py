from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee_rule import (
    PaymentProviderFeeRule,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_factory import (
    PaymentProviderFeeFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_fee_rule_factory import (
    PaymentProviderFeeRuleFactory,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_rule_selector import (
    filter_payment_provider_fee_rules,
    get_active_payment_provider_fee_rules,
    get_payment_provider_fee_rule,
    get_payment_provider_fee_rule_by_code,
    get_payment_provider_fee_rule_by_id,
    get_payment_provider_fee_rule_by_name,
    get_payment_provider_fee_rule_by_provider_and_id,
    get_payment_provider_fee_rule_count,
    get_payment_provider_fee_rule_or_none,
    get_payment_provider_fee_rule_queryset,
    get_payment_provider_fee_rule_rules_by_ids,
    get_payment_provider_fee_rules_by_fee,
    get_payment_provider_fee_rules_by_provider,
    get_payment_provider_fee_rules_for_evaluation,
    payment_provider_fee_rule_exists,
)


pytestmark = pytest.mark.django_db


def create_rule(**overrides):
    return PaymentProviderFeeRuleFactory(**overrides)


def test_get_queryset_returns_queryset_with_related_fee_and_provider():
    queryset = get_payment_provider_fee_rule_queryset()

    assert isinstance(queryset, QuerySet)
    assert queryset.model is PaymentProviderFeeRule
    assert queryset.query.select_related == {
        "fee": {"provider": {}}
    }


def test_get_queryset_can_disable_select_related():
    queryset = get_payment_provider_fee_rule_queryset(
        select_related=(),
    )

    assert queryset.query.select_related is False


def test_get_queryset_applies_requested_prefetch_related():
    queryset = get_payment_provider_fee_rule_queryset(
        prefetch_related=("fee__rules",),
    )

    assert queryset._prefetch_related_lookups == ("fee__rules",)


def test_filter_returns_queryset():
    queryset = filter_payment_provider_fee_rules()

    assert isinstance(queryset, QuerySet)
    assert queryset.model is PaymentProviderFeeRule


def test_filter_by_fee_id():
    fee = PaymentProviderFeeFactory()
    matching = create_rule(fee=fee)
    create_rule()

    results = filter_payment_provider_fee_rules(fee_id=fee.pk)

    assert list(results) == [matching]


def test_filter_by_multiple_fee_ids():
    first_fee = PaymentProviderFeeFactory()
    second_fee = PaymentProviderFeeFactory()
    third_fee = PaymentProviderFeeFactory()

    first = create_rule(fee=first_fee)
    second = create_rule(fee=second_fee)
    create_rule(fee=third_fee)

    results = filter_payment_provider_fee_rules(
        fee_ids=(first_fee.pk, second_fee.pk),
    )

    assert set(results) == {first, second}


def test_filter_by_provider_id():
    matching = create_rule()
    create_rule()

    results = filter_payment_provider_fee_rules(
        provider_id=matching.fee.provider_id,
    )

    assert matching in results
    assert all(
        rule.fee.provider_id == matching.fee.provider_id
        for rule in results
    )


def test_filter_by_provider_ids():
    first = create_rule()
    second = create_rule()
    other = create_rule()

    results = filter_payment_provider_fee_rules(
        provider_ids=(
            first.fee.provider_id,
            second.fee.provider_id,
        ),
    )

    assert first in results
    assert second in results
    assert other not in results


def test_filter_by_exact_name_case_insensitively():
    matching = create_rule(name="International Transfer Rule")
    create_rule(name="Domestic Transfer Rule")

    results = filter_payment_provider_fee_rules(
        name="  INTERNATIONAL TRANSFER RULE  ",
    )

    assert list(results) == [matching]


def test_filter_by_name_contains():
    matching = create_rule(name="International Card Rule")
    create_rule(name="Domestic Bank Rule")

    results = filter_payment_provider_fee_rules(
        name_contains="  card  ",
    )

    assert list(results) == [matching]


def test_filter_by_code_case_insensitively():
    matching = create_rule(code="international-card-rule")
    create_rule(code="domestic-card-rule")

    results = filter_payment_provider_fee_rules(
        code="  INTERNATIONAL-CARD-RULE  ",
    )

    assert list(results) == [matching]


def test_filter_by_rule_type():
    matching = create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
    )

    results = filter_payment_provider_fee_rules(
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )

    assert list(results) == [matching]


def test_filter_by_multiple_rule_types():
    first = create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )
    second = create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.VOLUME,
    )
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
    )

    results = filter_payment_provider_fee_rules(
        rule_types=(
            PaymentProviderFeeRule.RuleType.TIERED,
            PaymentProviderFeeRule.RuleType.VOLUME,
        ),
    )

    assert set(results) == {first, second}


def test_filter_by_action_type():
    matching = create_rule(
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )
    create_rule(
        action_type=PaymentProviderFeeRule.ActionType.OVERRIDE,
    )

    results = filter_payment_provider_fee_rules(
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )

    assert list(results) == [matching]


def test_filter_by_calculation_type():
    matching = create_rule(
        calculation_type=PaymentProviderFeeRule.CalculationType.PERCENTAGE,
        fixed_amount=Decimal("0.0000"),
        percentage=Decimal("1.500000"),
    )
    create_rule()

    results = filter_payment_provider_fee_rules(
        calculation_type=PaymentProviderFeeRule.CalculationType.PERCENTAGE,
    )

    assert list(results) == [matching]


def test_filter_by_application_type():
    matching = create_rule(application_type="INTERNATIONAL")
    create_rule(application_type="DOMESTIC")

    results = filter_payment_provider_fee_rules(
        application_type="INTERNATIONAL",
    )

    assert list(results) == [matching]


def test_filter_by_currency_case_insensitively():
    matching = create_rule(currency="USD")
    create_rule(currency="NGN")

    results = filter_payment_provider_fee_rules(currency=" usd ")

    assert list(results) == [matching]


def test_filter_by_country_code_case_insensitively():
    matching = create_rule(country_code="NG")
    create_rule(country_code="US")

    results = filter_payment_provider_fee_rules(country_code=" ng ")

    assert list(results) == [matching]


def test_filter_by_payment_method_code_case_insensitively():
    matching = create_rule(payment_method_code="card")
    create_rule(payment_method_code="bank_transfer")

    results = filter_payment_provider_fee_rules(
        payment_method_code=" CARD ",
    )

    assert list(results) == [matching]


def test_filter_by_priority():
    matching = create_rule(priority=10)
    create_rule(priority=20)

    results = filter_payment_provider_fee_rules(priority=10)

    assert list(results) == [matching]


def test_filter_by_priority_range():
    first = create_rule(priority=10)
    second = create_rule(priority=20)
    third = create_rule(priority=30)

    results = filter_payment_provider_fee_rules(
        minimum_priority=15,
        maximum_priority=25,
    )

    assert list(results) == [second]
    assert first not in results
    assert third not in results


def test_filter_by_minimum_priority():
    first = create_rule(priority=10)
    second = create_rule(priority=20)

    results = filter_payment_provider_fee_rules(minimum_priority=20)

    assert list(results) == [second]
    assert first not in results


def test_filter_by_maximum_priority():
    first = create_rule(priority=10)
    second = create_rule(priority=20)

    results = filter_payment_provider_fee_rules(maximum_priority=10)

    assert list(results) == [first]
    assert second not in results


def test_filter_by_active_status():
    active = create_rule(is_active=True)
    create_rule(is_active=False)

    results = filter_payment_provider_fee_rules(is_active=True)

    assert list(results) == [active]


def test_filter_by_inactive_status():
    inactive = create_rule(is_active=False)
    create_rule(is_active=True)

    results = filter_payment_provider_fee_rules(is_active=False)

    assert list(results) == [inactive]


def test_filter_by_effective_at_includes_open_ended_rules():
    now = timezone.now()
    effective = create_rule(
        effective_from=now - timedelta(days=1),
        effective_until=now + timedelta(days=1),
    )
    open_ended = create_rule(
        effective_from=None,
        effective_until=None,
    )
    not_started = create_rule(
        effective_from=now + timedelta(days=1),
        effective_until=None,
    )
    expired = create_rule(
        effective_from=None,
        effective_until=now - timedelta(days=1),
    )

    results = filter_payment_provider_fee_rules(effective_at=now)

    assert effective in results
    assert open_ended in results
    assert not_started not in results
    assert expired not in results


def test_filter_include_expired_false_also_requires_active_status():
    now = timezone.now()
    active = create_rule(
        is_active=True,
        effective_from=now - timedelta(days=2),
        effective_until=now + timedelta(days=2),
    )
    inactive = create_rule(
        is_active=False,
        effective_from=now - timedelta(days=2),
        effective_until=now + timedelta(days=2),
    )

    results = filter_payment_provider_fee_rules(
        effective_at=now,
        include_expired=False,
    )

    assert active in results
    assert inactive not in results


def test_filter_by_metadata_values():
    matching = create_rule(
        metadata={"source": "campaign", "campaign_id": "summer"},
    )
    create_rule(metadata={"source": "manual"})

    results = filter_payment_provider_fee_rules(
        metadata_filters={"source": "campaign"},
    )

    assert list(results) == [matching]


def test_filter_by_multiple_metadata_values():
    matching = create_rule(
        metadata={"source": "campaign", "campaign_id": "summer"},
    )
    create_rule(
        metadata={"source": "campaign", "campaign_id": "winter"},
    )

    results = filter_payment_provider_fee_rules(
        metadata_filters={
            "source": "campaign",
            "campaign_id": "summer",
        },
    )

    assert list(results) == [matching]


def test_filter_by_condition_values():
    matching = create_rule(
        conditions={"customer_segment": "premium"},
    )
    create_rule(
        conditions={"customer_segment": "standard"},
    )

    results = filter_payment_provider_fee_rules(
        condition_filters={"customer_segment": "premium"},
    )

    assert list(results) == [matching]


def test_filter_by_multiple_condition_values():
    matching = create_rule(
        conditions={
            "customer_segment": "premium",
            "channel": "mobile",
        },
    )
    create_rule(
        conditions={
            "customer_segment": "premium",
            "channel": "web",
        },
    )

    results = filter_payment_provider_fee_rules(
        condition_filters={
            "customer_segment": "premium",
            "channel": "mobile",
        },
    )

    assert list(results) == [matching]


def test_filter_orders_by_fee_priority_and_name():
    fee = PaymentProviderFeeFactory()
    later = create_rule(
        fee=fee,
        priority=20,
        name="Zulu Rule",
    )
    first_alphabetically = create_rule(
        fee=fee,
        priority=10,
        name="Alpha Rule",
    )
    second_alphabetically = create_rule(
        fee=fee,
        priority=10,
        name="Beta Rule",
    )

    results = list(
        filter_payment_provider_fee_rules(fee_id=fee.pk)
    )

    assert results == [
        first_alphabetically,
        second_alphabetically,
        later,
    ]


def test_get_rule_by_primary_key():
    rule = create_rule()

    result = get_payment_provider_fee_rule(rule_id=rule.pk)

    assert result == rule


def test_get_rule_by_primary_key_returns_none_when_missing():
    result = get_payment_provider_fee_rule(
        rule_id="00000000-0000-0000-0000-000000000000",
    )

    assert result is None


def test_get_rule_by_id_alias():
    rule = create_rule()

    result = get_payment_provider_fee_rule_by_id(rule.pk)

    assert result == rule


def test_get_rule_by_code():
    rule = create_rule(code="international-card")

    result = get_payment_provider_fee_rule_by_code(
        fee_id=rule.fee_id,
        code=" INTERNATIONAL-CARD ",
    )

    assert result == rule


@pytest.mark.parametrize("code", ["", " ", None])
def test_get_rule_by_code_returns_none_for_blank_code(code):
    rule = create_rule()

    result = get_payment_provider_fee_rule_by_code(
        fee_id=rule.fee_id,
        code=code,
    )

    assert result is None


def test_get_rule_by_code_is_scoped_to_fee():
    first = create_rule(code="same-code")
    second = create_rule(code="same-code")

    result = get_payment_provider_fee_rule_by_code(
        fee_id=first.fee_id,
        code="same-code",
    )

    assert result == first
    assert result != second


def test_get_rule_by_name():
    rule = create_rule(name="International Card Rule")

    result = get_payment_provider_fee_rule_by_name(
        fee_id=rule.fee_id,
        name="  INTERNATIONAL CARD RULE ",
    )

    assert result == rule


@pytest.mark.parametrize("name", ["", " ", None])
def test_get_rule_by_name_returns_none_for_blank_name(name):
    rule = create_rule()

    result = get_payment_provider_fee_rule_by_name(
        fee_id=rule.fee_id,
        name=name,
    )

    assert result is None


def test_get_rule_by_provider_and_id():
    rule = create_rule()

    result = get_payment_provider_fee_rule_by_provider_and_id(
        provider_id=rule.fee.provider_id,
        rule_id=rule.pk,
    )

    assert result == rule


def test_get_rule_by_provider_and_id_rejects_wrong_provider():
    rule = create_rule()
    other_rule = create_rule()

    result = get_payment_provider_fee_rule_by_provider_and_id(
        provider_id=other_rule.fee.provider_id,
        rule_id=rule.pk,
    )

    assert result is None


def test_get_rules_by_fee():
    fee = PaymentProviderFeeFactory()
    first = create_rule(fee=fee, priority=10)
    second = create_rule(fee=fee, priority=20)
    create_rule()

    results = get_payment_provider_fee_rules_by_fee(fee_id=fee.pk)

    assert list(results) == [first, second]


def test_get_rules_by_fee_filters_by_rule_type():
    fee = PaymentProviderFeeFactory()
    matching = create_rule(
        fee=fee,
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )
    create_rule(
        fee=fee,
        rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
    )

    results = get_payment_provider_fee_rules_by_fee(
        fee_id=fee.pk,
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )

    assert list(results) == [matching]


def test_get_rules_by_fee_filters_by_action_type():
    fee = PaymentProviderFeeFactory()
    matching = create_rule(
        fee=fee,
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )
    create_rule(
        fee=fee,
        action_type=PaymentProviderFeeRule.ActionType.OVERRIDE,
    )

    results = get_payment_provider_fee_rules_by_fee(
        fee_id=fee.pk,
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )

    assert list(results) == [matching]


def test_get_rules_by_fee_filters_by_active_status():
    fee = PaymentProviderFeeFactory()
    active = create_rule(fee=fee, is_active=True)
    create_rule(fee=fee, is_active=False)

    results = get_payment_provider_fee_rules_by_fee(
        fee_id=fee.pk,
        is_active=True,
    )

    assert list(results) == [active]


def test_get_rules_by_provider():
    rule = create_rule()
    matching_provider_id = rule.fee.provider_id
    matching = create_rule(
        fee=PaymentProviderFeeFactory(provider=rule.fee.provider),
    )
    create_rule()

    results = get_payment_provider_fee_rules_by_provider(
        provider_id=matching_provider_id,
    )

    assert rule in results
    assert matching in results
    assert all(
        item.fee.provider_id == matching_provider_id
        for item in results
    )


def test_get_rules_by_provider_can_filter_by_fee():
    rule = create_rule()
    matching = create_rule(fee=rule.fee)
    create_rule()

    results = get_payment_provider_fee_rules_by_provider(
        provider_id=rule.fee.provider_id,
        fee_id=rule.fee_id,
    )

    assert set(results) == {rule, matching}


def test_get_rules_by_provider_can_filter_by_active_status():
    rule = create_rule()
    active = create_rule(
        fee=PaymentProviderFeeFactory(provider=rule.fee.provider),
        is_active=True,
    )
    create_rule(
        fee=PaymentProviderFeeFactory(provider=rule.fee.provider),
        is_active=False,
    )

    results = get_payment_provider_fee_rules_by_provider(
        provider_id=rule.fee.provider_id,
        is_active=True,
    )

    assert rule in results
    assert active in results
    assert all(item.is_active for item in results)


def test_get_active_rules_uses_supplied_time_and_filters_expired_rules():
    now = timezone.now()
    active = create_rule(
        effective_from=now - timedelta(days=1),
        effective_until=now + timedelta(days=1),
        is_active=True,
    )
    create_rule(
        effective_from=now + timedelta(days=1),
        effective_until=None,
        is_active=True,
    )
    create_rule(
        effective_from=None,
        effective_until=now - timedelta(days=1),
        is_active=True,
    )
    create_rule(
        effective_from=None,
        effective_until=None,
        is_active=False,
    )

    results = get_active_payment_provider_fee_rules(at=now)

    assert list(results) == [active]


def test_get_active_rules_filters_by_fee_and_provider():
    rule = create_rule()
    matching = create_rule(fee=rule.fee)
    create_rule()

    results = get_active_payment_provider_fee_rules(
        fee_id=rule.fee_id,
        provider_id=rule.fee.provider_id,
    )

    assert set(results) == {rule, matching}


def test_get_active_rules_filters_by_rule_and_action_type():
    matching = create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.PROMOTIONAL,
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )

    results = get_active_payment_provider_fee_rules(
        rule_type=PaymentProviderFeeRule.RuleType.PROMOTIONAL,
        action_type=PaymentProviderFeeRule.ActionType.ADD,
    )

    assert list(results) == [matching]


def test_get_active_rules_filters_by_transaction_characteristics():
    matching = create_rule(
        application_type="INTERNATIONAL",
        currency="USD",
        country_code="US",
        payment_method_code="card",
    )
    create_rule(
        application_type="DOMESTIC",
        currency="USD",
        country_code="US",
        payment_method_code="card",
    )

    results = get_active_payment_provider_fee_rules(
        application_type="INTERNATIONAL",
        currency="usd",
        country_code="us",
        payment_method_code="CARD",
    )

    assert list(results) == [matching]


def test_get_rules_by_ids():
    first = create_rule()
    second = create_rule()
    third = create_rule()

    results = get_payment_provider_fee_rule_rules_by_ids(
        rule_ids=(first.pk, second.pk),
    )

    assert set(results) == {first, second}
    assert third not in results


def test_get_rules_by_ids_can_filter_by_fee():
    first = create_rule()
    matching = create_rule(fee=first.fee)
    other = create_rule()

    results = get_payment_provider_fee_rule_rules_by_ids(
        rule_ids=(first.pk, matching.pk, other.pk),
        fee_id=first.fee_id,
    )

    assert set(results) == {first, matching}


def test_get_rules_by_ids_can_filter_by_provider():
    first = create_rule()
    matching = create_rule(fee=first.fee)
    other = create_rule()

    results = get_payment_provider_fee_rule_rules_by_ids(
        rule_ids=(first.pk, matching.pk, other.pk),
        provider_id=first.fee.provider_id,
    )

    assert set(results) == {first, matching}


def test_get_rules_for_evaluation_matches_transaction_amount_boundaries():
    fee = PaymentProviderFeeFactory()
    matching = create_rule(
        fee=fee,
        minimum_transaction_amount=Decimal("100.0000"),
        maximum_transaction_amount=Decimal("500.0000"),
    )
    create_rule(
        fee=fee,
        minimum_transaction_amount=Decimal("200.0000"),
        maximum_transaction_amount=Decimal("300.0000"),
    )

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        transaction_amount=Decimal("100.0000"),
    )

    assert list(results) == [matching]


def test_get_rules_for_evaluation_excludes_rules_outside_amount_range():
    fee = PaymentProviderFeeFactory()
    create_rule(
        fee=fee,
        minimum_transaction_amount=Decimal("100.0000"),
        maximum_transaction_amount=Decimal("500.0000"),
    )
    create_rule(
        fee=fee,
        minimum_transaction_amount=Decimal("600.0000"),
        maximum_transaction_amount=None,
    )

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        transaction_amount=Decimal("50.0000"),
    )

    assert results.count() == 0


def test_get_rules_for_evaluation_treats_missing_amount_bounds_as_open_ended():
    fee = PaymentProviderFeeFactory()
    unrestricted = create_rule(fee=fee)
    lower_bounded = create_rule(
        fee=fee,
        minimum_transaction_amount=Decimal("100.0000"),
    )
    upper_bounded = create_rule(
        fee=fee,
        maximum_transaction_amount=Decimal("500.0000"),
    )

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        transaction_amount=Decimal("200.0000"),
    )

    assert set(results) == {
        unrestricted,
        lower_bounded,
        upper_bounded,
    }


def test_get_rules_for_evaluation_matches_restricted_and_unrestricted_currency():
    fee = PaymentProviderFeeFactory()
    unrestricted = create_rule(fee=fee, currency="")
    matching = create_rule(fee=fee, currency="USD")
    create_rule(fee=fee, currency="NGN")

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        currency="usd",
    )

    assert set(results) == {unrestricted, matching}


def test_get_rules_for_evaluation_matches_restricted_and_unrestricted_country():
    fee = PaymentProviderFeeFactory()
    unrestricted = create_rule(fee=fee, country_code="")
    matching = create_rule(fee=fee, country_code="NG")
    create_rule(fee=fee, country_code="US")

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        country_code="ng",
    )

    assert set(results) == {unrestricted, matching}


def test_get_rules_for_evaluation_matches_restricted_and_unrestricted_payment_method():
    fee = PaymentProviderFeeFactory()
    unrestricted = create_rule(fee=fee, payment_method_code="")
    matching = create_rule(fee=fee, payment_method_code="card")
    create_rule(fee=fee, payment_method_code="bank_transfer")

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        payment_method_code="CARD",
    )

    assert set(results) == {unrestricted, matching}


def test_get_rules_for_evaluation_treats_all_application_type_as_unrestricted():
    fee = PaymentProviderFeeFactory()
    unrestricted = create_rule(fee=fee, application_type="ALL")
    matching = create_rule(fee=fee, application_type="INCOMING")
    create_rule(fee=fee, application_type="OUTGOING")

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        application_type="INCOMING",
    )

    assert set(results) == {unrestricted, matching}


def test_get_rules_for_evaluation_excludes_inactive_and_ineffective_rules():
    now = timezone.now()
    fee = PaymentProviderFeeFactory()
    active = create_rule(
        fee=fee,
        is_active=True,
        effective_from=now - timedelta(days=1),
        effective_until=now + timedelta(days=1),
    )
    create_rule(
        fee=fee,
        is_active=False,
        effective_from=None,
        effective_until=None,
    )
    create_rule(
        fee=fee,
        is_active=True,
        effective_from=now + timedelta(days=1),
        effective_until=None,
    )
    create_rule(
        fee=fee,
        is_active=True,
        effective_from=None,
        effective_until=now - timedelta(days=1),
    )

    results = get_payment_provider_fee_rules_for_evaluation(
        fee_id=fee.pk,
        at=now,
    )

    assert list(results) == [active]


def test_get_rules_for_evaluation_orders_by_priority_then_name():
    fee = PaymentProviderFeeFactory()
    later = create_rule(
        fee=fee,
        priority=20,
        name="Zulu Rule",
    )
    first_alphabetically = create_rule(
        fee=fee,
        priority=10,
        name="Alpha Rule",
    )
    second_alphabetically = create_rule(
        fee=fee,
        priority=10,
        name="Beta Rule",
    )

    results = list(
        get_payment_provider_fee_rules_for_evaluation(
            fee_id=fee.pk,
        )
    )

    assert results == [
        first_alphabetically,
        second_alphabetically,
        later,
    ]


def test_get_rule_or_none_returns_rule():
    rule = create_rule()

    result = get_payment_provider_fee_rule_or_none(rule_id=rule.pk)

    assert result == rule


def test_get_rule_or_none_returns_none_when_missing():
    result = get_payment_provider_fee_rule_or_none(
        rule_id="00000000-0000-0000-0000-000000000000",
    )

    assert result is None


def test_get_rule_or_none_can_enforce_fee_ownership():
    rule = create_rule()
    other = create_rule()

    result = get_payment_provider_fee_rule_or_none(
        rule_id=rule.pk,
        fee_id=other.fee_id,
    )

    assert result is None


def test_get_rule_or_none_can_enforce_provider_ownership():
    rule = create_rule()
    other = create_rule()

    result = get_payment_provider_fee_rule_or_none(
        rule_id=rule.pk,
        provider_id=other.fee.provider_id,
    )

    assert result is None


def test_rule_exists_by_code():
    rule = create_rule(code="international-card")

    assert payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        code=" INTERNATIONAL-CARD ",
    )


def test_rule_exists_by_name():
    rule = create_rule(name="International Card Rule")

    assert payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        name=" INTERNATIONAL CARD RULE ",
    )


def test_rule_exists_returns_false_when_no_match():
    rule = create_rule()

    assert not payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        code="missing-rule",
    )
    assert not payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        name="Missing Rule",
    )


def test_rule_exists_can_check_code_and_name_together():
    rule = create_rule(
        code="international-card",
        name="International Card Rule",
    )

    assert payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        code="international-card",
        name="International Card Rule",
    )


def test_rule_exists_excludes_supplied_rule_id():
    rule = create_rule(code="international-card")

    assert not payment_provider_fee_rule_exists(
        fee_id=rule.fee_id,
        code="international-card",
        rule_id=rule.pk,
    )


def test_rule_exists_is_scoped_to_fee():
    first = create_rule(code="same-code")
    second = create_rule(code="same-code")

    assert payment_provider_fee_rule_exists(
        fee_id=first.fee_id,
        code="same-code",
    )
    assert payment_provider_fee_rule_exists(
        fee_id=second.fee_id,
        code="same-code",
    )


def test_get_rule_count_returns_total_count():
    create_rule()
    create_rule()
    create_rule()

    assert get_payment_provider_fee_rule_count() == 3


def test_get_rule_count_filters_by_fee():
    fee = PaymentProviderFeeFactory()
    create_rule(fee=fee)
    create_rule(fee=fee)
    create_rule()

    assert get_payment_provider_fee_rule_count(fee_id=fee.pk) == 2


def test_get_rule_count_filters_by_provider():
    rule = create_rule()
    create_rule(
        fee=PaymentProviderFeeFactory(provider=rule.fee.provider),
    )
    create_rule()

    assert (
        get_payment_provider_fee_rule_count(
            provider_id=rule.fee.provider_id,
        )
        == 2
    )


def test_get_rule_count_filters_by_rule_type():
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.TIERED,
    )
    create_rule(
        rule_type=PaymentProviderFeeRule.RuleType.CONDITIONAL,
    )

    assert (
        get_payment_provider_fee_rule_count(
            rule_type=PaymentProviderFeeRule.RuleType.TIERED,
        )
        == 2
    )


def test_get_rule_count_filters_by_action_type():
    create_rule(action_type=PaymentProviderFeeRule.ActionType.ADD)
    create_rule(action_type=PaymentProviderFeeRule.ActionType.ADD)
    create_rule(action_type=PaymentProviderFeeRule.ActionType.OVERRIDE)

    assert (
        get_payment_provider_fee_rule_count(
            action_type=PaymentProviderFeeRule.ActionType.ADD,
        )
        == 2
    )


def test_get_rule_count_filters_by_active_status():
    create_rule(is_active=True)
    create_rule(is_active=True)
    create_rule(is_active=False)

    assert get_payment_provider_fee_rule_count(is_active=True) == 2
    assert get_payment_provider_fee_rule_count(is_active=False) == 1


def test_related_fee_and_provider_are_selected_by_default():
    rule = create_rule()

    result = get_payment_provider_fee_rule(rule_id=rule.pk)

    assert result is not None
    assert "fee" in result._state.fields_cache
    assert "provider" in result.fee._state.fields_cache


def test_custom_select_related_can_disable_related_loading():
    rule = create_rule()

    result = get_payment_provider_fee_rule(
        rule_id=rule.pk,
        select_related=(),
    )

    assert result is not None
    assert "fee" not in result._state.fields_cache


def test_filter_accepts_custom_prefetch_related():
    rule = create_rule()

    results = filter_payment_provider_fee_rules(
        fee_id=rule.fee_id,
        prefetch_related=("fee__rules",),
    )

    assert results.count() == 1
    assert results._prefetch_related_lookups == ("fee__rules",)


def test_get_rules_by_fee_returns_queryset_with_expected_ordering():
    fee = PaymentProviderFeeFactory()
    second = create_rule(fee=fee, priority=20)
    first = create_rule(fee=fee, priority=10)

    results = get_payment_provider_fee_rules_by_fee(fee_id=fee.pk)

    assert isinstance(results, QuerySet)
    assert list(results) == [first, second]


def test_get_active_rules_defaults_to_current_time():
    now = timezone.now()
    active = create_rule(
        effective_from=now - timedelta(minutes=1),
        effective_until=now + timedelta(minutes=1),
    )
    create_rule(
        effective_from=now + timedelta(days=1),
        effective_until=None,
    )

    results = get_active_payment_provider_fee_rules()

    assert active in results