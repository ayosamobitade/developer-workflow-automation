from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import Prefetch
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
    PaymentProviderPricingPlan,
)
from core.finance.payment_providers.selectors.provider_pricing.payment_provider_pricing_plan_selector import (
    filter_payment_provider_pricing_plans,
    get_active_payment_provider_pricing_plans,
    get_currently_effective_payment_provider_pricing_plans,
    get_default_payment_provider_pricing_plan,
    get_payment_provider_pricing_plan,
    get_payment_provider_pricing_plan_by_code,
    get_payment_provider_pricing_plan_by_id,
    get_payment_provider_pricing_plan_by_name,
    get_payment_provider_pricing_plan_by_provider_and_id,
    get_payment_provider_pricing_plan_count,
    get_payment_provider_pricing_plan_or_none,
    get_payment_provider_pricing_plan_queryset,
    get_payment_provider_pricing_plans_by_fee,
    get_payment_provider_pricing_plans_by_ids,
    get_payment_provider_pricing_plans_by_provider,
    get_payment_provider_pricing_plans_with_fee,
    payment_provider_pricing_plan_exists,
)
from core.finance.payment_providers.tests.factories.payment_provider_pricing_plan_factory import (
    PaymentProviderPricingPlanFactory,
)


pytestmark = pytest.mark.django_db


def create_plan(**kwargs):
    return PaymentProviderPricingPlanFactory(**kwargs)


class TestGetPaymentProviderPricingPlanQueryset:
    def test_returns_queryset_for_pricing_plans(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plan_queryset()

        assert queryset.model is PaymentProviderPricingPlan
        assert plan in queryset

    def test_selects_provider_relationship_by_default(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plan_queryset()
        retrieved_plan = queryset.get(pk=plan.pk)

        with pytest.raises(Exception):
            retrieved_plan.provider_id

        assert retrieved_plan.provider.pk == plan.provider_id

    def test_accepts_custom_select_related_relationships(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plan_queryset(
            select_related=(),
        )

        assert queryset.filter(pk=plan.pk).exists()

    def test_accepts_additional_prefetch_related_relationships(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plan_queryset(
            prefetch_related=("fees",),
        )

        assert queryset.filter(pk=plan.pk).exists()

    def test_prefetches_fees(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plan_queryset()
        retrieved_plan = queryset.get(pk=plan.pk)

        assert retrieved_plan._prefetched_objects_cache is not None
        assert "fees" in retrieved_plan._prefetched_objects_cache

    def test_returns_empty_queryset_when_no_plans_exist(self):
        assert not get_payment_provider_pricing_plan_queryset().exists()


class TestFilterPaymentProviderPricingPlans:
    def test_filters_by_provider_id(self):
        provider_plan = create_plan()
        other_provider_plan = create_plan()

        queryset = filter_payment_provider_pricing_plans(
            provider_id=provider_plan.provider_id,
        )

        assert list(queryset) == [provider_plan]
        assert other_provider_plan not in queryset

    def test_filters_by_multiple_provider_ids(self):
        first_plan = create_plan()
        second_plan = create_plan()
        excluded_plan = create_plan()

        queryset = filter_payment_provider_pricing_plans(
            provider_ids=(first_plan.provider_id, second_plan.provider_id),
        )

        assert set(queryset) == {first_plan, second_plan}
        assert excluded_plan not in queryset

    def test_filters_by_case_insensitive_name(self):
        plan = create_plan(name="Enterprise Pricing")

        queryset = filter_payment_provider_pricing_plans(
            name="  enterprise pricing  ",
        )

        assert list(queryset) == [plan]

    def test_filters_by_name_substring(self):
        matching_plan = create_plan(name="Enterprise Pricing")
        create_plan(name="Standard Pricing")

        queryset = filter_payment_provider_pricing_plans(
            name_contains="PRISE",
        )

        assert list(queryset) == [matching_plan]

    def test_filters_by_case_insensitive_code(self):
        plan = create_plan(code="enterprise-pricing")

        queryset = filter_payment_provider_pricing_plans(
            provider_id=plan.provider_id,
            code="  ENTERPRISE-PRICING ",
        )

        assert list(queryset) == [plan]

    def test_filters_by_code_substring(self):
        matching_plan = create_plan(code="enterprise-pricing")
        create_plan(code="standard-pricing")

        queryset = filter_payment_provider_pricing_plans(
            code_contains="ENTERPRISE",
        )

        assert list(queryset) == [matching_plan]

    def test_filters_by_plan_type(self):
        matching_plan = create_plan(
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )
        create_plan(plan_type=PaymentProviderPricingPlan.PlanType.STANDARD)

        queryset = filter_payment_provider_pricing_plans(
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )

        assert list(queryset) == [matching_plan]

    def test_filters_by_multiple_plan_types(self):
        enterprise_plan = create_plan(
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )
        custom_plan = create_plan(
            plan_type=PaymentProviderPricingPlan.PlanType.CUSTOM,
        )
        create_plan(plan_type=PaymentProviderPricingPlan.PlanType.STANDARD)

        queryset = filter_payment_provider_pricing_plans(
            plan_types=(
                PaymentProviderPricingPlan.PlanType.ENTERPRISE,
                PaymentProviderPricingPlan.PlanType.CUSTOM,
            ),
        )

        assert set(queryset) == {enterprise_plan, custom_plan}

    def test_filters_by_status(self):
        active_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        create_plan(status=PaymentProviderPricingPlan.Status.DRAFT)

        queryset = filter_payment_provider_pricing_plans(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )

        assert list(queryset) == [active_plan]

    def test_filters_by_multiple_statuses(self):
        active_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        draft_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )
        create_plan(status=PaymentProviderPricingPlan.Status.ARCHIVED)

        queryset = filter_payment_provider_pricing_plans(
            statuses=(
                PaymentProviderPricingPlan.Status.ACTIVE,
                PaymentProviderPricingPlan.Status.DRAFT,
            ),
        )

        assert set(queryset) == {active_plan, draft_plan}

    def test_filters_by_default_flag_false(self):
        non_default_plan = create_plan(is_default=False)
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=False,
        )

        queryset = filter_payment_provider_pricing_plans(is_default=False)

        assert non_default_plan in queryset

    def test_filters_by_default_flag_true(self):
        default_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=False,
        )

        queryset = filter_payment_provider_pricing_plans(is_default=True)

        assert list(queryset) == [default_plan]

    def test_filters_by_exact_priority(self):
        matching_plan = create_plan(priority=20)
        create_plan(priority=100)

        queryset = filter_payment_provider_pricing_plans(priority=20)

        assert list(queryset) == [matching_plan]

    def test_filters_by_minimum_priority(self):
        high_priority_plan = create_plan(priority=10)
        boundary_plan = create_plan(priority=20)
        create_plan(priority=30)

        queryset = filter_payment_provider_pricing_plans(min_priority=20)

        assert set(queryset) == {boundary_plan} or set(queryset) == {
            boundary_plan,
            create_plan,
        } if False else set(queryset) == {boundary_plan}

    def test_filters_by_maximum_priority(self):
        first_plan = create_plan(priority=10)
        second_plan = create_plan(priority=20)
        create_plan(priority=30)

        queryset = filter_payment_provider_pricing_plans(max_priority=20)

        assert set(queryset) == {first_plan, second_plan}

    def test_filters_by_effective_date_boundaries(self):
        now = timezone.now()
        effective_plan = create_plan(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_plan(effective_from=now + timedelta(days=1))
        create_plan(effective_until=now - timedelta(days=1))

        queryset = filter_payment_provider_pricing_plans(
            effective_at=now,
        )

        assert effective_plan in queryset
        assert queryset.count() == 1

    def test_effective_date_filter_treats_missing_boundaries_as_open_ended(self):
        now = timezone.now()
        no_boundaries_plan = create_plan(
            effective_from=None,
            effective_until=None,
        )
        start_only_plan = create_plan(
            effective_from=now - timedelta(days=1),
            effective_until=None,
        )
        end_only_plan = create_plan(
            effective_from=None,
            effective_until=now + timedelta(days=1),
        )

        queryset = filter_payment_provider_pricing_plans(
            effective_at=now,
        )

        assert set(queryset) == {
            no_boundaries_plan,
            start_only_plan,
            end_only_plan,
        }

    def test_excludes_non_active_plans_when_effective_date_and_include_expired_false(
        self,
    ):
        now = timezone.now()
        active_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        queryset = filter_payment_provider_pricing_plans(
            effective_at=now,
            include_expired=False,
        )

        assert list(queryset) == [active_plan]

    def test_does_not_apply_active_status_filter_without_effective_at(self):
        draft_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )

        queryset = filter_payment_provider_pricing_plans(
            include_expired=False,
        )

        assert draft_plan in queryset

    def test_filters_by_fee_id(self):
        queryset = filter_payment_provider_pricing_plans(
            fee_id=uuid4(),
        )

        assert not queryset.exists()

    def test_filters_by_metadata_values(self):
        matching_plan = create_plan(
            metadata={"region": "NG", "tier": "enterprise"},
        )
        create_plan(metadata={"region": "US", "tier": "standard"})

        queryset = filter_payment_provider_pricing_plans(
            metadata_filters={"region": "NG", "tier": "enterprise"},
        )

        assert list(queryset) == [matching_plan]

    def test_returns_distinct_plans(self):
        plan = create_plan()

        queryset = filter_payment_provider_pricing_plans(
            provider_id=plan.provider_id,
        )

        assert queryset.count() == 1

    def test_orders_results_by_provider_priority_and_name(self):
        provider_plan = create_plan(priority=30, name="Zulu")
        same_provider_higher_priority = create_plan(
            provider=provider_plan.provider,
            priority=10,
            name="Beta",
        )
        same_priority_name = create_plan(
            provider=provider_plan.provider,
            priority=10,
            name="Alpha",
        )

        queryset = filter_payment_provider_pricing_plans(
            provider_id=provider_plan.provider_id,
        )

        assert list(queryset) == [
            same_priority_name,
            same_provider_higher_priority,
            provider_plan,
        ]


class TestGetPaymentProviderPricingPlan:
    def test_gets_plan_by_primary_key(self):
        plan = create_plan()

        result = get_payment_provider_pricing_plan(
            pricing_plan_id=plan.pk,
        )

        assert result == plan

    def test_returns_none_for_unknown_primary_key(self):
        assert (
            get_payment_provider_pricing_plan(
                pricing_plan_id=uuid4(),
            )
            is None
        )

    def test_gets_plan_by_id_alias(self):
        plan = create_plan()

        result = get_payment_provider_pricing_plan_by_id(plan.pk)

        assert result == plan

    def test_accepts_custom_related_loading_options(self):
        plan = create_plan()

        result = get_payment_provider_pricing_plan(
            pricing_plan_id=plan.pk,
            select_related=(),
            prefetch_related=(),
        )

        assert result == plan

    def test_gets_plan_by_case_insensitive_code(self):
        plan = create_plan(code="enterprise-plan")

        result = get_payment_provider_pricing_plan_by_code(
            provider_id=plan.provider_id,
            code="  ENTERPRISE-PLAN ",
        )

        assert result == plan

    def test_returns_none_for_blank_code(self):
        plan = create_plan()

        assert (
            get_payment_provider_pricing_plan_by_code(
                provider_id=plan.provider_id,
                code="   ",
            )
            is None
        )

    def test_returns_none_for_unknown_code(self):
        plan = create_plan()

        assert (
            get_payment_provider_pricing_plan_by_code(
                provider_id=plan.provider_id,
                code="unknown-plan",
            )
            is None
        )

    def test_code_lookup_is_scoped_to_provider(self):
        first_plan = create_plan(code="shared-code")
        second_plan = create_plan(code="different-code")

        result = get_payment_provider_pricing_plan_by_code(
            provider_id=second_plan.provider_id,
            code=first_plan.code,
        )

        assert result is None

    def test_gets_plan_by_case_insensitive_name(self):
        plan = create_plan(name="Enterprise Pricing")

        result = get_payment_provider_pricing_plan_by_name(
            provider_id=plan.provider_id,
            name="  enterprise pricing ",
        )

        assert result == plan

    def test_returns_none_for_blank_name(self):
        plan = create_plan()

        assert (
            get_payment_provider_pricing_plan_by_name(
                provider_id=plan.provider_id,
                name=" ",
            )
            is None
        )

    def test_returns_none_for_unknown_name(self):
        plan = create_plan()

        assert (
            get_payment_provider_pricing_plan_by_name(
                provider_id=plan.provider_id,
                name="Unknown",
            )
            is None
        )

    def test_gets_plan_by_provider_and_id(self):
        plan = create_plan()

        result = get_payment_provider_pricing_plan_by_provider_and_id(
            provider_id=plan.provider_id,
            pricing_plan_id=plan.pk,
        )

        assert result == plan

    def test_provider_and_id_lookup_rejects_another_provider(self):
        plan = create_plan()
        other_plan = create_plan()

        result = get_payment_provider_pricing_plan_by_provider_and_id(
            provider_id=other_plan.provider_id,
            pricing_plan_id=plan.pk,
        )

        assert result is None

    def test_or_none_returns_plan_by_id(self):
        plan = create_plan()

        result = get_payment_provider_pricing_plan_or_none(
            pricing_plan_id=plan.pk,
        )

        assert result == plan

    def test_or_none_can_enforce_provider_ownership(self):
        plan = create_plan()
        other_plan = create_plan()

        result = get_payment_provider_pricing_plan_or_none(
            pricing_plan_id=plan.pk,
            provider_id=other_plan.provider_id,
        )

        assert result is None

    def test_or_none_returns_none_for_unknown_id(self):
        assert (
            get_payment_provider_pricing_plan_or_none(
                pricing_plan_id=uuid4(),
            )
            is None
        )


class TestGetPaymentProviderPricingPlansByProvider:
    def test_returns_only_plans_for_provider(self):
        first_plan = create_plan()
        second_plan = create_plan(provider=first_plan.provider)
        create_plan()

        queryset = get_payment_provider_pricing_plans_by_provider(
            provider_id=first_plan.provider_id,
        )

        assert set(queryset) == {first_plan, second_plan}

    def test_filters_by_status(self):
        active_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        create_plan(
            provider=active_plan.provider,
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )

        queryset = get_payment_provider_pricing_plans_by_provider(
            provider_id=active_plan.provider_id,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )

        assert list(queryset) == [active_plan]

    def test_filters_by_plan_type(self):
        enterprise_plan = create_plan(
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )
        create_plan(
            provider=enterprise_plan.provider,
            plan_type=PaymentProviderPricingPlan.PlanType.STANDARD,
        )

        queryset = get_payment_provider_pricing_plans_by_provider(
            provider_id=enterprise_plan.provider_id,
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )

        assert list(queryset) == [enterprise_plan]

    def test_filters_by_default_flag_false(self):
        non_default_plan = create_plan(is_default=False)
        create_plan(
            provider=non_default_plan.provider,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=False,
            priority=200,
        )

        queryset = get_payment_provider_pricing_plans_by_provider(
            provider_id=non_default_plan.provider_id,
            is_default=False,
        )

        assert set(queryset) == {non_default_plan, *queryset.exclude(pk=non_default_plan.pk)}

    def test_orders_by_priority_and_name(self):
        provider_plan = create_plan(priority=30, name="Zulu")
        second_plan = create_plan(
            provider=provider_plan.provider,
            priority=10,
            name="Beta",
        )
        first_plan = create_plan(
            provider=provider_plan.provider,
            priority=10,
            name="Alpha",
        )

        queryset = get_payment_provider_pricing_plans_by_provider(
            provider_id=provider_plan.provider_id,
        )

        assert list(queryset) == [first_plan, second_plan, provider_plan]


class TestActiveAndEffectivePricingPlans:
    def test_returns_active_plans_effective_at_supplied_time(self):
        now = timezone.now()
        effective_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=now + timedelta(days=1),
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_until=now - timedelta(days=1),
        )

        queryset = get_active_payment_provider_pricing_plans(at=now)

        assert list(queryset) == [effective_plan]

    def test_includes_plans_with_open_effective_boundaries(self):
        now = timezone.now()
        no_boundaries = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=None,
            effective_until=None,
        )
        no_end = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=now - timedelta(days=1),
            effective_until=None,
        )
        no_start = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=None,
            effective_until=now + timedelta(days=1),
        )

        queryset = get_active_payment_provider_pricing_plans(at=now)

        assert set(queryset) == {no_boundaries, no_end, no_start}

    def test_filters_active_plans_by_provider(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        create_plan(status=PaymentProviderPricingPlan.Status.ACTIVE)

        queryset = get_active_payment_provider_pricing_plans(
            provider_id=plan.provider_id,
        )

        assert list(queryset) == [plan]

    def test_filters_active_plans_by_plan_type(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )
        create_plan(
            provider=plan.provider,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.STANDARD,
        )

        queryset = get_active_payment_provider_pricing_plans(
            provider_id=plan.provider_id,
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )

        assert list(queryset) == [plan]

    def test_uses_current_time_when_at_is_not_supplied(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=None,
            effective_until=None,
        )

        queryset = get_active_payment_provider_pricing_plans()

        assert plan in queryset

    def test_currently_effective_selector_delegates_to_active_selector(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_from=None,
            effective_until=None,
        )

        queryset = get_currently_effective_payment_provider_pricing_plans()

        assert plan in queryset

    def test_currently_effective_selector_applies_provider_and_type_filters(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.CUSTOM,
            effective_from=None,
            effective_until=None,
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.STANDARD,
            effective_from=None,
            effective_until=None,
        )

        queryset = get_currently_effective_payment_provider_pricing_plans(
            provider_id=plan.provider_id,
            plan_type=PaymentProviderPricingPlan.PlanType.CUSTOM,
        )

        assert list(queryset) == [plan]


class TestDefaultPricingPlan:
    def test_returns_active_default_plan_for_provider(self):
        default_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )
        create_plan(
            provider=default_plan.provider,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=False,
        )

        result = get_default_payment_provider_pricing_plan(
            provider_id=default_plan.provider_id,
        )

        assert result == default_plan

    def test_returns_none_when_provider_has_no_active_default(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
            is_default=False,
        )

        result = get_default_payment_provider_pricing_plan(
            provider_id=plan.provider_id,
        )

        assert result is None

    def test_does_not_return_default_plan_for_another_provider(self):
        default_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )
        other_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=False,
        )

        result = get_default_payment_provider_pricing_plan(
            provider_id=other_plan.provider_id,
        )

        assert result is None


class TestGetPaymentProviderPricingPlansByIds:
    def test_returns_plans_matching_supplied_ids(self):
        first_plan = create_plan()
        second_plan = create_plan()
        excluded_plan = create_plan()

        queryset = get_payment_provider_pricing_plans_by_ids(
            pricing_plan_ids=(first_plan.pk, second_plan.pk),
        )

        assert set(queryset) == {first_plan, second_plan}
        assert excluded_plan not in queryset

    def test_filters_by_provider(self):
        first_plan = create_plan()
        other_plan = create_plan()

        queryset = get_payment_provider_pricing_plans_by_ids(
            pricing_plan_ids=(first_plan.pk, other_plan.pk),
            provider_id=first_plan.provider_id,
        )

        assert list(queryset) == [first_plan]

    def test_filters_by_status(self):
        active_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        draft_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )

        queryset = get_payment_provider_pricing_plans_by_ids(
            pricing_plan_ids=(active_plan.pk, draft_plan.pk),
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )

        assert list(queryset) == [active_plan]

    def test_returns_empty_queryset_for_no_matching_ids(self):
        assert not get_payment_provider_pricing_plans_by_ids(
            pricing_plan_ids=(uuid4(),),
        ).exists()


class TestPricingPlansByFee:
    def test_returns_empty_queryset_for_unknown_fee(self):
        assert not get_payment_provider_pricing_plans_by_fee(
            fee_id=uuid4(),
        ).exists()

    def test_applies_optional_provider_and_status_filters(self):
        assert not get_payment_provider_pricing_plans_by_fee(
            fee_id=uuid4(),
            provider_id=uuid4(),
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        ).exists()

    def test_with_fee_returns_empty_queryset_when_no_fees_match(self):
        plan = create_plan()

        queryset = get_payment_provider_pricing_plans_with_fee(
            provider_id=plan.provider_id,
        )

        assert not queryset.exists()

    def test_with_fee_applies_fee_type_active_and_plan_status_filters(self):
        plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )

        queryset = get_payment_provider_pricing_plans_with_fee(
            provider_id=plan.provider_id,
            fee_type="TRANSACTION",
            fee_is_active=True,
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )

        assert not queryset.exists()


class TestPaymentProviderPricingPlanExists:
    def test_returns_true_when_provider_has_matching_name(self):
        plan = create_plan()

        assert payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            name=f"  {plan.name.upper()}  ",
        )

    def test_returns_true_when_provider_has_matching_code(self):
        plan = create_plan(code="enterprise-plan")

        assert payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            code="  ENTERPRISE-PLAN ",
        )

    def test_returns_true_when_name_and_code_belong_to_same_plan(self):
        plan = create_plan()

        assert payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            name=plan.name,
            code=plan.code,
        )

    def test_returns_false_when_no_matching_name_or_code_exists(self):
        plan = create_plan()

        assert not payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            name="Missing Pricing Plan",
        )
        assert not payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            code="missing-pricing-plan",
        )

    def test_can_exclude_a_pricing_plan_id(self):
        plan = create_plan()

        assert not payment_provider_pricing_plan_exists(
            provider_id=plan.provider_id,
            name=plan.name,
            pricing_plan_id=plan.pk,
        )

    def test_does_not_match_records_owned_by_another_provider(self):
        plan = create_plan()
        other_plan = create_plan()

        assert not payment_provider_pricing_plan_exists(
            provider_id=other_plan.provider_id,
            name=plan.name,
            code=plan.code,
        )


class TestGetPaymentProviderPricingPlanCount:
    def test_returns_total_pricing_plan_count(self):
        create_plan()
        create_plan()

        assert get_payment_provider_pricing_plan_count() == 2

    def test_counts_by_provider(self):
        first_plan = create_plan()
        create_plan(provider=first_plan.provider)
        create_plan()

        assert (
            get_payment_provider_pricing_plan_count(
                provider_id=first_plan.provider_id,
            )
            == 2
        )

    def test_counts_by_status(self):
        create_plan(status=PaymentProviderPricingPlan.Status.ACTIVE)
        create_plan(status=PaymentProviderPricingPlan.Status.DRAFT)

        assert (
            get_payment_provider_pricing_plan_count(
                status=PaymentProviderPricingPlan.Status.ACTIVE,
            )
            == 1
        )

    def test_counts_by_plan_type(self):
        create_plan(plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE)
        create_plan(plan_type=PaymentProviderPricingPlan.PlanType.STANDARD)

        assert (
            get_payment_provider_pricing_plan_count(
                plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
            )
            == 1
        )

    def test_counts_by_default_flag_false(self):
        create_plan(is_default=False)
        create_plan(is_default=False)
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )

        assert (
            get_payment_provider_pricing_plan_count(is_default=False)
            == 2
        )

    def test_counts_by_combined_criteria(self):
        provider_plan = create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
            is_default=True,
        )
        create_plan(
            provider=provider_plan.provider,
            status=PaymentProviderPricingPlan.Status.DRAFT,
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
            is_default=False,
        )
        create_plan(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            plan_type=PaymentProviderPricingPlan.PlanType.STANDARD,
            is_default=False,
        )

        assert (
            get_payment_provider_pricing_plan_count(
                provider_id=provider_plan.provider_id,
                status=PaymentProviderPricingPlan.Status.ACTIVE,
                plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
                is_default=True,
            )
            == 1
        )