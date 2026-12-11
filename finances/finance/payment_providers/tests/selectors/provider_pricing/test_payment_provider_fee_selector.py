from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_fee_selector import (
    filter_payment_provider_fees,
    get_active_payment_provider_fees,
    get_payment_provider_fee,
    get_payment_provider_fee_by_id,
    get_payment_provider_fee_by_name,
    get_payment_provider_fee_by_provider_and_id,
    get_payment_provider_fee_count,
    get_payment_provider_fee_or_none,
    get_payment_provider_fee_queryset,
    get_payment_provider_fees_by_ids,
    get_payment_provider_fees_by_pricing_plan,
    get_payment_provider_fees_by_provider,
    get_payment_provider_fees_for_pricing_plan,
    payment_provider_fee_exists,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def other_provider():
    return PaymentProviderFactory()


def create_fee(provider, **overrides):
    values = {
        "provider": provider,
        "name": "Transaction Fee",
        "description": "",
        "fee_type": PaymentProviderFee.FeeType.TRANSACTION,
        "calculation_type": PaymentProviderFee.CalculationType.FIXED,
        "application_type": PaymentProviderFee.ApplicationType.ALL,
        "fixed_amount": Decimal("10.0000"),
        "percentage": Decimal("0"),
        "currency": "NGN",
        "minimum_fee": None,
        "maximum_fee": None,
        "is_active": True,
        "effective_from": None,
        "effective_until": None,
        "metadata": {},
    }
    values.update(overrides)
    return PaymentProviderFee.objects.create(**values)


def fee_names(queryset):
    return set(queryset.values_list("name", flat=True))


class TestGetPaymentProviderFeeQueryset:
    def test_returns_all_fees(self, provider):
        first = create_fee(provider, name="First Fee")
        second = create_fee(provider, name="Second Fee")

        queryset = get_payment_provider_fee_queryset()

        assert queryset.count() == 2
        assert {first.pk, second.pk} == set(queryset.values_list("pk", flat=True))

    def test_selects_provider_by_default(self, provider):
        fee = create_fee(provider)

        queryset = get_payment_provider_fee_queryset()

        assert queryset.query.select_related is not False
        assert queryset.get(pk=fee.pk).provider.pk == provider.pk

    def test_accepts_custom_related_loading_options(self, provider):
        fee = create_fee(provider)

        queryset = get_payment_provider_fee_queryset(
            select_related=(),
            prefetch_related=(),
        )

        assert queryset.get(pk=fee.pk).pk == fee.pk


class TestFilterPaymentProviderFees:
    def test_returns_all_fees_when_no_filters_are_supplied(self, provider):
        create_fee(provider, name="First Fee")
        create_fee(provider, name="Second Fee")

        assert filter_payment_provider_fees().count() == 2

    def test_filters_by_provider_id(self, provider, other_provider):
        matching = create_fee(provider, name="Matching Fee")
        create_fee(other_provider, name="Other Fee")

        queryset = filter_payment_provider_fees(provider_id=provider.pk)

        assert list(queryset) == [matching]

    def test_filters_by_multiple_provider_ids(self, provider, other_provider):
        first = create_fee(provider, name="First Fee")
        second = create_fee(other_provider, name="Second Fee")
        third_provider = PaymentProviderFactory()
        create_fee(third_provider, name="Third Fee")

        queryset = filter_payment_provider_fees(
            provider_ids=[provider.pk, other_provider.pk]
        )

        assert {first.pk, second.pk} == set(queryset.values_list("pk", flat=True))

    def test_filters_by_exact_name_case_insensitively(self, provider):
        matching = create_fee(provider, name="Settlement Fee")
        create_fee(provider, name="Withdrawal Fee")

        queryset = filter_payment_provider_fees(name="  settlement fee  ")

        assert list(queryset) == [matching]

    def test_filters_by_name_substring(self, provider):
        first = create_fee(provider, name="Domestic Transaction Fee")
        second = create_fee(provider, name="International Transaction Fee")
        create_fee(provider, name="Monthly Fee")

        queryset = filter_payment_provider_fees(
            name_contains="transaction"
        )

        assert {first.pk, second.pk} == set(queryset.values_list("pk", flat=True))

    def test_filters_by_fee_type(self, provider):
        matching = create_fee(
            provider,
            name="Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )
        create_fee(provider, name="Transaction Fee")

        queryset = filter_payment_provider_fees(
            fee_type=PaymentProviderFee.FeeType.PROCESSING
        )

        assert list(queryset) == [matching]

    def test_filters_by_multiple_fee_types(self, provider):
        first = create_fee(
            provider,
            name="Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )
        second = create_fee(
            provider,
            name="Settlement Fee",
            fee_type=PaymentProviderFee.FeeType.SETTLEMENT,
        )
        create_fee(provider, name="Transaction Fee")

        queryset = filter_payment_provider_fees(
            fee_types=[
                PaymentProviderFee.FeeType.PROCESSING,
                PaymentProviderFee.FeeType.SETTLEMENT,
            ]
        )

        assert {first.pk, second.pk} == set(queryset.values_list("pk", flat=True))

    def test_filters_by_calculation_type(self, provider):
        matching = create_fee(
            provider,
            name="Percentage Fee",
            calculation_type=PaymentProviderFee.CalculationType.PERCENTAGE,
            fixed_amount=Decimal("0"),
            percentage=Decimal("1.500000"),
            currency="",
        )
        create_fee(provider, name="Fixed Fee")

        queryset = filter_payment_provider_fees(
            calculation_type=PaymentProviderFee.CalculationType.PERCENTAGE
        )

        assert list(queryset) == [matching]

    def test_filters_by_application_type(self, provider):
        matching = create_fee(
            provider,
            name="International Fee",
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL,
        )
        create_fee(provider, name="Domestic Fee")

        queryset = filter_payment_provider_fees(
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL
        )

        assert list(queryset) == [matching]

    def test_filters_by_currency_case_insensitively(self, provider):
        matching = create_fee(provider, name="NGN Fee", currency="NGN")
        create_fee(provider, name="USD Fee", currency="USD")

        queryset = filter_payment_provider_fees(currency="ngn")

        assert list(queryset) == [matching]

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_status(self, provider, is_active):
        matching = create_fee(
            provider,
            name="Matching Fee",
            is_active=is_active,
        )
        create_fee(
            provider,
            name="Nonmatching Fee",
            is_active=not is_active,
        )

        queryset = filter_payment_provider_fees(is_active=is_active)

        assert list(queryset) == [matching]

    def test_filters_by_effective_start_and_end_dates(self, provider):
        now = timezone.now()
        effective = create_fee(
            provider,
            name="Effective Fee",
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_fee(
            provider,
            name="Future Fee",
            effective_from=now + timedelta(days=2),
            effective_until=now + timedelta(days=3),
        )
        create_fee(
            provider,
            name="Expired Fee",
            effective_from=now - timedelta(days=3),
            effective_until=now - timedelta(days=2),
        )

        queryset = filter_payment_provider_fees(effective_at=now)

        assert effective in queryset
        assert fee_names(queryset) == {"Effective Fee"}

    def test_effective_date_filter_includes_open_ended_boundaries(self, provider):
        now = timezone.now()
        no_dates = create_fee(provider, name="No Dates")
        no_end = create_fee(
            provider,
            name="No End",
            effective_from=now - timedelta(days=1),
        )
        no_start = create_fee(
            provider,
            name="No Start",
            effective_until=now + timedelta(days=1),
        )

        queryset = filter_payment_provider_fees(effective_at=now)

        assert {no_dates.pk, no_end.pk, no_start.pk}.issubset(
            set(queryset.values_list("pk", flat=True))
        )

    def test_include_expired_false_requires_active_fee_when_effective_at_is_set(
        self, provider
    ):
        now = timezone.now()
        active_fee = create_fee(
            provider,
            name="Active Fee",
            is_active=True,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_fee(
            provider,
            name="Inactive Fee",
            is_active=False,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        queryset = filter_payment_provider_fees(
            effective_at=now,
            include_expired=False,
        )

        assert list(queryset) == [active_fee]

    def test_filters_by_metadata_values(self, provider):
        matching = create_fee(
            provider,
            name="Matching Fee",
            metadata={"channel": "card", "region": "NG"},
        )
        create_fee(
            provider,
            name="Other Fee",
            metadata={"channel": "bank", "region": "NG"},
        )

        queryset = filter_payment_provider_fees(
            metadata_filters={"channel": "card"}
        )

        assert list(queryset) == [matching]

    def test_combines_multiple_filters(self, provider, other_provider):
        matching = create_fee(
            provider,
            name="Card Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            currency="NGN",
            metadata={"channel": "card"},
        )
        create_fee(
            provider,
            name="Bank Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            currency="NGN",
            metadata={"channel": "bank"},
        )
        create_fee(
            other_provider,
            name="Other Card Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            currency="NGN",
            metadata={"channel": "card"},
        )

        queryset = filter_payment_provider_fees(
            provider_id=provider.pk,
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            currency="NGN",
            metadata_filters={"channel": "card"},
        )

        assert list(queryset) == [matching]

    def test_orders_results_by_provider_fee_type_and_name(self, provider):
        first = create_fee(
            provider,
            name="Zeta Fee",
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )
        second = create_fee(
            provider,
            name="Alpha Fee",
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )
        third = create_fee(
            provider,
            name="Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )

        queryset = filter_payment_provider_fees()

        assert list(queryset) == [third, second, first]


class TestGetPaymentProviderFee:
    def test_returns_fee_by_id(self, provider):
        fee = create_fee(provider)

        result = get_payment_provider_fee(fee_id=fee.pk)

        assert result == fee

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_fee(fee_id="00000000-0000-0000-0000-000000000000")

        assert result is None

    def test_get_by_id_delegates_to_primary_lookup(self, provider):
        fee = create_fee(provider)

        result = get_payment_provider_fee_by_id(fee.pk)

        assert result == fee

    def test_get_by_name_is_provider_scoped_and_case_insensitive(
        self, provider, other_provider
    ):
        fee = create_fee(provider, name="Settlement Fee")
        create_fee(other_provider, name="Settlement Fee")

        result = get_payment_provider_fee_by_name(
            provider_id=provider.pk,
            name=" settlement fee ",
        )

        assert result == fee

    def test_get_by_name_returns_none_for_blank_name(self, provider):
        create_fee(provider)

        assert (
            get_payment_provider_fee_by_name(
                provider_id=provider.pk,
                name="   ",
            )
            is None
        )

    def test_get_by_name_returns_none_for_unknown_name(self, provider):
        assert (
            get_payment_provider_fee_by_name(
                provider_id=provider.pk,
                name="Missing Fee",
            )
            is None
        )

    def test_get_by_provider_and_id_requires_matching_provider(
        self, provider, other_provider
    ):
        fee = create_fee(provider)

        assert (
            get_payment_provider_fee_by_provider_and_id(
                provider_id=provider.pk,
                fee_id=fee.pk,
            )
            == fee
        )
        assert (
            get_payment_provider_fee_by_provider_and_id(
                provider_id=other_provider.pk,
                fee_id=fee.pk,
            )
            is None
        )


class TestGetPaymentProviderFeesByProvider:
    def test_returns_only_fees_for_provider(self, provider, other_provider):
        first = create_fee(provider, name="First Fee")
        second = create_fee(provider, name="Second Fee")
        create_fee(other_provider, name="Other Provider Fee")

        queryset = get_payment_provider_fees_by_provider(
            provider_id=provider.pk
        )

        assert {first.pk, second.pk} == set(
            queryset.values_list("pk", flat=True)
        )

    @pytest.mark.parametrize("is_active", [True, False])
    def test_can_filter_provider_fees_by_active_status(self, provider, is_active):
        matching = create_fee(
            provider,
            name="Matching Fee",
            is_active=is_active,
        )
        create_fee(
            provider,
            name="Other Fee",
            is_active=not is_active,
        )

        queryset = get_payment_provider_fees_by_provider(
            provider_id=provider.pk,
            is_active=is_active,
        )

        assert list(queryset) == [matching]

    def test_orders_provider_fees_by_type_and_name(self, provider):
        first = create_fee(
            provider,
            name="Zeta Transaction",
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )
        second = create_fee(
            provider,
            name="Alpha Transaction",
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )
        third = create_fee(
            provider,
            name="Processing",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )

        queryset = get_payment_provider_fees_by_provider(
            provider_id=provider.pk
        )

        assert list(queryset) == [second, first, third]


class TestGetActivePaymentProviderFees:
    def test_returns_only_active_effective_fees(self, provider):
        now = timezone.now()
        active = create_fee(
            provider,
            name="Active Fee",
            is_active=True,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_fee(
            provider,
            name="Inactive Fee",
            is_active=False,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_fee(
            provider,
            name="Future Fee",
            is_active=True,
            effective_from=now + timedelta(days=1),
        )
        create_fee(
            provider,
            name="Expired Fee",
            is_active=True,
            effective_until=now - timedelta(days=1),
        )

        queryset = get_active_payment_provider_fees(at=now)

        assert active in queryset
        assert fee_names(queryset) == {"Active Fee"}

    def test_includes_open_ended_effective_fees(self, provider):
        no_dates = create_fee(provider, name="No Dates")
        no_start = create_fee(
            provider,
            name="No Start",
            effective_until=timezone.now() + timedelta(days=1),
        )
        no_end = create_fee(
            provider,
            name="No End",
            effective_from=timezone.now() - timedelta(days=1),
        )

        queryset = get_active_payment_provider_fees()

        assert {no_dates.pk, no_start.pk, no_end.pk}.issubset(
            set(queryset.values_list("pk", flat=True))
        )

    def test_can_filter_active_fees_by_provider(self, provider, other_provider):
        matching = create_fee(provider, name="Matching Fee")
        create_fee(other_provider, name="Other Fee")

        queryset = get_active_payment_provider_fees(
            provider_id=provider.pk
        )

        assert list(queryset) == [matching]

    def test_can_filter_active_fees_by_fee_type(self, provider):
        matching = create_fee(
            provider,
            name="Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )
        create_fee(provider, name="Transaction Fee")

        queryset = get_active_payment_provider_fees(
            fee_type=PaymentProviderFee.FeeType.PROCESSING
        )

        assert list(queryset) == [matching]

    def test_can_filter_active_fees_by_application_type(self, provider):
        matching = create_fee(
            provider,
            name="International Fee",
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL,
        )
        create_fee(provider, name="Domestic Fee")

        queryset = get_active_payment_provider_fees(
            application_type=PaymentProviderFee.ApplicationType.INTERNATIONAL
        )

        assert list(queryset) == [matching]

    def test_can_filter_active_fees_by_currency(self, provider):
        matching = create_fee(provider, name="NGN Fee", currency="NGN")
        create_fee(provider, name="USD Fee", currency="USD")

        queryset = get_active_payment_provider_fees(currency="ngn")

        assert list(queryset) == [matching]

    def test_returns_distinct_results(self, provider):
        create_fee(provider, name="First Fee")
        create_fee(provider, name="Second Fee")

        queryset = get_active_payment_provider_fees()

        ids = list(queryset.values_list("pk", flat=True))
        assert len(ids) == len(set(ids))


class TestGetPaymentProviderFeesByIds:
    def test_returns_fees_matching_ids(self, provider, other_provider):
        first = create_fee(provider, name="First Fee")
        second = create_fee(provider, name="Second Fee")
        third = create_fee(other_provider, name="Third Fee")

        queryset = get_payment_provider_fees_by_ids(
            fee_ids=[first.pk, third.pk],
        )

        assert {first.pk, third.pk} == set(
            queryset.values_list("pk", flat=True)
        )
        assert second.pk not in set(queryset.values_list("pk", flat=True))

    def test_can_restrict_ids_to_provider(self, provider, other_provider):
        first = create_fee(provider, name="First Fee")
        second = create_fee(other_provider, name="Second Fee")

        queryset = get_payment_provider_fees_by_ids(
            fee_ids=[first.pk, second.pk],
            provider_id=provider.pk,
        )

        assert list(queryset) == [first]

    def test_returns_empty_queryset_for_unknown_ids(self):
        queryset = get_payment_provider_fees_by_ids(
            fee_ids=["00000000-0000-0000-0000-000000000000"]
        )

        assert queryset.count() == 0


class TestPricingPlanFeeSelectors:
    def test_returns_fees_assigned_to_pricing_plan(self, provider):
        from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
            PaymentProviderPricingPlan,
        )

        plan = PaymentProviderPricingPlan.objects.create(
            provider=provider,
            name="Standard Plan",
            code="standard-plan",
        )
        first = create_fee(provider, name="First Fee")
        second = create_fee(provider, name="Second Fee")
        create_fee(provider, name="Unassigned Fee")
        plan.fees.add(first, second)

        queryset = get_payment_provider_fees_for_pricing_plan(
            pricing_plan_id=plan.pk
        )

        assert {first.pk, second.pk} == set(
            queryset.values_list("pk", flat=True)
        )

    def test_can_filter_pricing_plan_fees_by_provider(self, provider, other_provider):
        from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
            PaymentProviderPricingPlan,
        )

        plan = PaymentProviderPricingPlan.objects.create(
            provider=provider,
            name="Standard Plan",
            code="standard-plan",
        )
        own_fee = create_fee(provider, name="Own Fee")
        other_fee = create_fee(other_provider, name="Other Fee")

        plan.fees.add(own_fee, other_fee)

        queryset = get_payment_provider_fees_by_pricing_plan(
            pricing_plan_id=plan.pk,
            provider_id=provider.pk,
        )

        assert list(queryset) == [own_fee]

    def test_pricing_plan_fee_selector_returns_distinct_fees(self, provider):
        from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
            PaymentProviderPricingPlan,
        )

        plan = PaymentProviderPricingPlan.objects.create(
            provider=provider,
            name="Standard Plan",
            code="standard-plan",
        )
        fee = create_fee(provider)
        plan.fees.add(fee)

        queryset = get_payment_provider_fees_by_pricing_plan(
            pricing_plan_id=plan.pk
        )

        assert queryset.count() == 1
        assert queryset.get() == fee


class TestGetPaymentProviderFeeOrNone:
    def test_returns_fee_by_id(self, provider):
        fee = create_fee(provider)

        assert get_payment_provider_fee_or_none(fee_id=fee.pk) == fee

    def test_returns_none_for_unknown_id(self):
        assert (
            get_payment_provider_fee_or_none(
                fee_id="00000000-0000-0000-0000-000000000000"
            )
            is None
        )

    def test_can_restrict_lookup_to_provider(self, provider, other_provider):
        fee = create_fee(provider)

        assert (
            get_payment_provider_fee_or_none(
                fee_id=fee.pk,
                provider_id=provider.pk,
            )
            == fee
        )
        assert (
            get_payment_provider_fee_or_none(
                fee_id=fee.pk,
                provider_id=other_provider.pk,
            )
            is None
        )


class TestPaymentProviderFeeExists:
    def test_returns_true_when_provider_has_matching_fee(self, provider):
        create_fee(provider, name="Settlement Fee")

        assert payment_provider_fee_exists(
            provider_id=provider.pk,
            name=" settlement fee ",
        )

    def test_returns_false_when_name_does_not_exist(self, provider):
        create_fee(provider, name="Settlement Fee")

        assert not payment_provider_fee_exists(
            provider_id=provider.pk,
            name="Missing Fee",
        )

    def test_is_scoped_to_provider(self, provider, other_provider):
        create_fee(provider, name="Settlement Fee")

        assert not payment_provider_fee_exists(
            provider_id=other_provider.pk,
            name="Settlement Fee",
        )

    def test_can_exclude_current_fee_id(self, provider):
        fee = create_fee(provider, name="Settlement Fee")

        assert not payment_provider_fee_exists(
            provider_id=provider.pk,
            name="Settlement Fee",
            fee_id=fee.pk,
        )

    def test_detects_another_fee_with_same_name_when_current_fee_is_excluded(
        self, provider
    ):
        first = create_fee(provider, name="First Fee")
        second = create_fee(provider, name="Second Fee")

        second.name = first.name
        second.save(update_fields=["name"])

        assert payment_provider_fee_exists(
            provider_id=provider.pk,
            name=first.name,
            fee_id=first.pk,
        )


class TestGetPaymentProviderFeeCount:
    def test_counts_all_fees(self, provider, other_provider):
        create_fee(provider, name="First Fee")
        create_fee(provider, name="Second Fee")
        create_fee(other_provider, name="Third Fee")

        assert get_payment_provider_fee_count() == 3

    def test_counts_fees_for_provider(self, provider, other_provider):
        create_fee(provider, name="First Fee")
        create_fee(provider, name="Second Fee")
        create_fee(other_provider, name="Third Fee")

        assert get_payment_provider_fee_count(provider_id=provider.pk) == 2

    @pytest.mark.parametrize("is_active", [True, False])
    def test_counts_by_active_status(self, provider, is_active):
        create_fee(provider, name="Matching Fee", is_active=is_active)
        create_fee(provider, name="Other Fee", is_active=not is_active)

        assert (
            get_payment_provider_fee_count(
                provider_id=provider.pk,
                is_active=is_active,
            )
            == 1
        )

    def test_counts_by_fee_type(self, provider):
        create_fee(
            provider,
            name="Processing Fee",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
        )
        create_fee(
            provider,
            name="Transaction Fee",
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
        )

        assert (
            get_payment_provider_fee_count(
                provider_id=provider.pk,
                fee_type=PaymentProviderFee.FeeType.PROCESSING,
            )
            == 1
        )

    def test_combines_count_filters(self, provider, other_provider):
        create_fee(
            provider,
            name="Active Processing",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            is_active=True,
        )
        create_fee(
            provider,
            name="Inactive Processing",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            is_active=False,
        )
        create_fee(
            other_provider,
            name="Other Provider Processing",
            fee_type=PaymentProviderFee.FeeType.PROCESSING,
            is_active=True,
        )

        assert (
            get_payment_provider_fee_count(
                provider_id=provider.pk,
                is_active=True,
                fee_type=PaymentProviderFee.FeeType.PROCESSING,
            )
            == 1
        )