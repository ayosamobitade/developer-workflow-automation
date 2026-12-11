from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)
from core.finance.payment_links.selectors.usage.payment_link_usage_selector import (
    get_active_payment_link_usage_records,
    get_beneficiary_payment_link_usage_records,
    get_customer_payment_link_usage_records,
    get_exhausted_payment_link_usage_records,
    get_global_payment_link_usage_records,
    get_inactive_payment_link_usage_records,
    get_payment_link_usage_amount_by_currency,
    get_payment_link_usage_by_id,
    get_payment_link_usage_by_id_or_raise,
    get_payment_link_usage_choices,
    get_payment_link_usage_count,
    get_payment_link_usage_exists,
    get_payment_link_usage_queryset,
    get_payment_link_usage_records,
    get_payment_link_usage_records_by_scope,
    get_payment_link_usage_records_by_scope_reference,
    get_payment_link_usage_records_by_status,
    get_payment_link_usage_records_for_context,
    get_payment_link_usage_records_for_currency,
    get_payment_link_usage_records_for_organization,
    get_payment_link_usage_records_for_organization_and_link,
    get_payment_link_usage_records_for_payment_link,
    get_payment_link_usage_records_not_reaching_any_limit,
    get_payment_link_usage_records_never_used,
    get_payment_link_usage_records_outside_period,
    get_payment_link_usage_records_reaching_any_limit,
    get_payment_link_usage_records_with_exhaustion_timestamp,
    get_payment_link_usage_records_with_limits,
    get_payment_link_usage_records_with_usage,
    get_payment_link_usage_records_without_limits,
    get_payment_link_usage_records_without_usage,
    get_payment_link_usage_records_within_period,
    get_payment_link_usage_records_within_usage_window,
    get_payment_link_usage_scope_counts,
    get_payment_link_usage_status_counts,
    get_payment_link_usage_totals,
    get_recent_payment_link_usage_records,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_usage_factory import (
    PaymentLinkUsageFactory,
)


pytestmark = pytest.mark.django_db


def make_usage(
    *,
    payment_link=None,
    scope=PaymentLinkUsage.Scope.GLOBAL,
    scope_reference="",
    status=PaymentLinkUsage.Status.ACTIVE,
    **kwargs,
):
    link = payment_link or PaymentLinkFactory.create()
    defaults = {
        "payment_link": link,
        "organization_id": link.organization_id,
        "context_id": link.context_id,
        "scope": scope,
        "scope_reference": scope_reference,
        "status": status,
        "currency": "NGN",
    }
    defaults.update(kwargs)
    return PaymentLinkUsageFactory.create(**defaults)


@pytest.fixture
def usage_link():
    return PaymentLinkFactory.create()


@pytest.fixture
def usage_records(usage_link):
    now = timezone.now()

    return {
        "global_active": make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.GLOBAL,
            status=PaymentLinkUsage.Status.ACTIVE,
        ),
        "customer_active": make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-001",
            status=PaymentLinkUsage.Status.ACTIVE,
            usage_count=2,
            used_quantity=3,
            used_amount=Decimal("150.00"),
            usage_limit=5,
            quantity_limit=10,
            amount_limit=Decimal("500.00"),
            first_used_at=now - timedelta(days=2),
            last_used_at=now - timedelta(days=1),
        ),
        "beneficiary_exhausted": make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="beneficiary-001",
            status=PaymentLinkUsage.Status.EXHAUSTED,
            usage_count=5,
            used_quantity=10,
            used_amount=Decimal("500.00"),
            usage_limit=5,
            quantity_limit=10,
            amount_limit=Decimal("500.00"),
            first_used_at=now - timedelta(days=3),
            last_used_at=now - timedelta(days=1),
            exhausted_at=now - timedelta(hours=1),
        ),
        "customer_inactive": make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-002",
            status=PaymentLinkUsage.Status.INACTIVE,
            currency="USD",
        ),
    }


def ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestPaymentLinkUsageQueryset:
    def test_returns_all_usage_records(self, usage_records):
        assert get_payment_link_usage_queryset().count() == 4

    def test_selects_payment_link_by_default(self, usage_records):
        queryset = get_payment_link_usage_queryset()

        assert "payment_link" in queryset.query.select_related

    def test_can_disable_related_loading(self, usage_records):
        queryset = get_payment_link_usage_queryset(select_related=False)

        assert not queryset.query.select_related

    def test_accepts_a_custom_queryset(self, usage_records):
        custom_queryset = PaymentLinkUsage.objects.filter(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
        )

        result = get_payment_link_usage_records(queryset=custom_queryset)

        assert result.count() == 2
        assert all(
            item.scope == PaymentLinkUsage.Scope.CUSTOMER
            for item in result
        )


class TestPaymentLinkUsageLookup:
    def test_get_by_id_returns_matching_record(self, usage_records):
        usage = usage_records["global_active"]

        assert get_payment_link_usage_by_id(usage.id) == usage

    def test_get_by_id_returns_none_for_missing_record(self):
        assert get_payment_link_usage_by_id(uuid4()) is None

    def test_get_by_id_accepts_custom_queryset(self, usage_records):
        usage = usage_records["global_active"]
        queryset = PaymentLinkUsage.objects.filter(status=usage.status)

        assert get_payment_link_usage_by_id(
            usage.id,
            queryset=queryset,
        ) == usage

    def test_get_by_id_or_raise_returns_matching_record(self, usage_records):
        usage = usage_records["customer_active"]

        assert get_payment_link_usage_by_id_or_raise(usage.id) == usage

    def test_get_by_id_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkUsage.DoesNotExist):
            get_payment_link_usage_by_id_or_raise(uuid4())

    def test_get_by_id_or_raise_accepts_custom_queryset(self, usage_records):
        usage = usage_records["beneficiary_exhausted"]
        queryset = PaymentLinkUsage.objects.filter(
            status=PaymentLinkUsage.Status.EXHAUSTED,
        )

        assert get_payment_link_usage_by_id_or_raise(
            usage.id,
            queryset=queryset,
        ) == usage


class TestPaymentLinkUsageFiltering:
    def test_filters_by_payment_link(self, usage_records, usage_link):
        other_link = PaymentLinkFactory.create()
        other_usage = make_usage(payment_link=other_link)

        result = get_payment_link_usage_records(
            payment_link_id=usage_link.id,
        )

        assert result.count() == 4
        assert other_usage not in result

    def test_filters_by_organization(self, usage_records):
        usage = usage_records["global_active"]

        result = get_payment_link_usage_records(
            organization_id=usage.organization_id,
        )

        assert result.count() == 4

    def test_filters_by_context(self, usage_records):
        usage = usage_records["global_active"]

        result = get_payment_link_usage_records(
            context_id=usage.context_id,
        )

        if usage.context_id is None:
            assert result.count() == 0
        else:
            assert result.count() == 4

    def test_filters_by_scope(self, usage_records):
        result = get_payment_link_usage_records(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
        )

        assert {item.scope_reference for item in result} == {
            "customer-001",
            "customer-002",
        }

    def test_filters_by_scope_reference(self, usage_records):
        result = get_payment_link_usage_records(
            scope_reference="customer-001",
        )

        assert list(result) == [usage_records["customer_active"]]

    def test_filters_by_status(self, usage_records):
        result = get_payment_link_usage_records(
            status=PaymentLinkUsage.Status.EXHAUSTED,
        )

        assert list(result) == [usage_records["beneficiary_exhausted"]]

    def test_filters_by_multiple_statuses(self, usage_records):
        result = get_payment_link_usage_records(
            statuses=[
                PaymentLinkUsage.Status.ACTIVE,
                PaymentLinkUsage.Status.EXHAUSTED,
            ],
        )

        assert result.count() == 3

    def test_invalid_statuses_produce_empty_queryset(self, usage_records):
        result = get_payment_link_usage_records(
            statuses=["unsupported-status"],
        )

        assert not result.exists()

    def test_mixed_valid_and_invalid_statuses_keep_valid_statuses(
        self,
        usage_records,
    ):
        result = get_payment_link_usage_records(
            statuses=[
                PaymentLinkUsage.Status.INACTIVE,
                "unsupported-status",
            ],
        )

        assert list(result) == [usage_records["customer_inactive"]]

    def test_filters_currency_case_insensitively(self, usage_records):
        result = get_payment_link_usage_records(currency="usd")

        assert list(result) == [usage_records["customer_inactive"]]

    @pytest.mark.parametrize(
        ("filter_name", "expected_count"),
        [
            ("has_usage_limit", 2),
            ("has_quantity_limit", 2),
            ("has_amount_limit", 2),
        ],
    )
    def test_filters_records_with_configured_limits(
        self,
        usage_records,
        filter_name,
        expected_count,
    ):
        assert get_payment_link_usage_records(
            **{filter_name: True},
        ).count() == expected_count

    @pytest.mark.parametrize(
        ("filter_name", "expected_count"),
        [
            ("has_usage_limit", 2),
            ("has_quantity_limit", 2),
            ("has_amount_limit", 2),
        ],
    )
    def test_filters_records_without_configured_limits(
        self,
        usage_records,
        filter_name,
        expected_count,
    ):
        assert get_payment_link_usage_records(
            **{filter_name: False},
        ).count() == expected_count

    def test_filters_usage_limit_reached(self, usage_records):
        result = get_payment_link_usage_records(
            usage_limit_reached=True,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_filters_usage_limit_not_reached(self, usage_records):
        result = get_payment_link_usage_records(
            usage_limit_reached=False,
        )

        assert usage_records["beneficiary_exhausted"] not in result
        assert result.count() == 3

    def test_filters_quantity_limit_reached(self, usage_records):
        result = get_payment_link_usage_records(
            quantity_limit_reached=True,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_filters_quantity_limit_not_reached(self, usage_records):
        result = get_payment_link_usage_records(
            quantity_limit_reached=False,
        )

        assert result.count() == 3
        assert usage_records["beneficiary_exhausted"] not in result

    def test_filters_amount_limit_reached(self, usage_records):
        result = get_payment_link_usage_records(
            amount_limit_reached=True,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_filters_amount_limit_not_reached(self, usage_records):
        result = get_payment_link_usage_records(
            amount_limit_reached=False,
        )

        assert result.count() == 3
        assert usage_records["beneficiary_exhausted"] not in result

    def test_filters_records_reaching_any_limit(self, usage_records):
        result = get_payment_link_usage_records(
            is_limit_reached=True,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_filters_records_not_reaching_any_limit(self, usage_records):
        result = get_payment_link_usage_records(
            is_limit_reached=False,
        )

        assert result.count() == 3

    def test_filters_usable_records(self, usage_records):
        result = get_payment_link_usage_records(is_usable=True)

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_active"],
        }

    def test_filters_unusable_records(self, usage_records):
        result = get_payment_link_usage_records(is_usable=False)

        assert set(result) == {
            usage_records["beneficiary_exhausted"],
            usage_records["customer_inactive"],
        }

    def test_filters_period_start_range(self, usage_link):
        now = timezone.now()
        earlier = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="period-start-earlier",
            period_start=now - timedelta(days=10),
        )
        later = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="period-start-later",
            period_start=now - timedelta(days=2),
        )

        result = get_payment_link_usage_records(
            period_start_from=now - timedelta(days=5),
        )

        assert set(result) == {later}
        assert earlier not in result

    def test_filters_period_end_range(self, usage_link):
        now = timezone.now()
        earlier = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="period-end-earlier",
            period_end=now + timedelta(days=2),
        )
        later = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="period-end-later",
            period_end=now + timedelta(days=10),
        )

        result = get_payment_link_usage_records(
            period_end_to=now + timedelta(days=5),
        )

        assert set(result) == {earlier}
        assert later not in result

    def test_filters_last_used_date_range(self, usage_records):
        now = timezone.now()
        result = get_payment_link_usage_records(
            last_used_from=now - timedelta(days=2),
            last_used_to=now,
        )

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_filters_created_date_range(self, usage_records):
        now = timezone.now()

        result = get_payment_link_usage_records(
            created_from=now - timedelta(days=1),
            created_to=now + timedelta(seconds=1),
        )

        assert result.count() == 4

    def test_filters_updated_date_range(self, usage_records):
        now = timezone.now()

        result = get_payment_link_usage_records(
            updated_from=now - timedelta(days=1),
            updated_to=now + timedelta(seconds=1),
        )

        assert result.count() == 4

    def test_filters_minimum_usage_count(self, usage_records):
        result = get_payment_link_usage_records(min_usage_count=2)

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_filters_maximum_usage_count(self, usage_records):
        result = get_payment_link_usage_records(max_usage_count=2)

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_active"],
            usage_records["customer_inactive"],
        }

    def test_filters_minimum_used_quantity(self, usage_records):
        result = get_payment_link_usage_records(min_used_quantity=3)

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_filters_maximum_used_quantity(self, usage_records):
        result = get_payment_link_usage_records(max_used_quantity=3)

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_active"],
            usage_records["customer_inactive"],
        }

    def test_filters_minimum_used_amount(self, usage_records):
        result = get_payment_link_usage_records(
            min_used_amount=Decimal("150.00"),
        )

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_filters_maximum_used_amount(self, usage_records):
        result = get_payment_link_usage_records(
            max_used_amount="150.00",
        )

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_active"],
            usage_records["customer_inactive"],
        }

    def test_search_matches_scope_reference(self, usage_records):
        result = get_payment_link_usage_records(search="customer-001")

        assert list(result) == [usage_records["customer_active"]]

    def test_filters_exact_metadata(self, usage_link):
        matching = make_usage(
            payment_link=usage_link,
            metadata={"source": "checkout", "campaign": "summer"},
        )
        make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="metadata-other",
            metadata={"source": "manual"},
        )

        result = get_payment_link_usage_records(
            metadata={"source": "checkout", "campaign": "summer"},
        )

        assert list(result) == [matching]

    def test_filters_metadata_containment(self, usage_link):
        matching = make_usage(
            payment_link=usage_link,
            metadata={"source": "checkout", "campaign": "summer"},
        )
        make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="metadata-other",
            metadata={"source": "manual"},
        )

        result = get_payment_link_usage_records(
            metadata_contains={"source": "checkout"},
        )

        assert list(result) == [matching]

    def test_applies_multiple_filters_with_and_semantics(self, usage_records):
        result = get_payment_link_usage_records(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            status=PaymentLinkUsage.Status.ACTIVE,
            currency="ngn",
            min_usage_count=1,
        )

        assert list(result) == [usage_records["customer_active"]]

    def test_applies_single_field_ordering(self, usage_records):
        result = get_payment_link_usage_records(ordering="scope_reference")

        assert list(result) == sorted(
            result,
            key=lambda item: item.scope_reference,
        )

    def test_applies_multiple_field_ordering(self, usage_records):
        result = get_payment_link_usage_records(
            ordering=["status", "-scope_reference"],
        )

        expected = sorted(
            result,
            key=lambda item: (
                item.status,
                item.scope_reference,
            ),
        )
        assert list(result) == expected

    def test_applies_limit(self, usage_records):
        result = get_payment_link_usage_records(
            ordering="scope_reference",
            limit=2,
        )

        assert result.count() == 2

    def test_negative_limit_returns_empty_queryset(self, usage_records):
        result = get_payment_link_usage_records(limit=-1)

        assert not result.exists()

    def test_zero_limit_returns_empty_queryset(self, usage_records):
        result = get_payment_link_usage_records(limit=0)

        assert not result.exists()


class TestPaymentLinkUsageStatusAndScopeSelectors:
    def test_get_active_records(self, usage_records):
        result = get_active_payment_link_usage_records()

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_active"],
        }

    def test_get_exhausted_records(self, usage_records):
        result = get_exhausted_payment_link_usage_records()

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_get_inactive_records(self, usage_records):
        result = get_inactive_payment_link_usage_records()

        assert list(result) == [usage_records["customer_inactive"]]

    def test_get_records_for_scope(self, usage_records, usage_link):
        result = get_payment_link_usage_records_for_scope(
            PaymentLinkUsage.Scope.CUSTOMER,
            payment_link_id=usage_link.id,
        )

        assert result.count() == 2

    def test_get_global_records(self, usage_records):
        result = get_global_payment_link_usage_records()

        assert list(result) == [usage_records["global_active"]]

    def test_get_customer_records(self, usage_records):
        result = get_customer_payment_link_usage_records("customer-001")

        assert list(result) == [usage_records["customer_active"]]

    def test_customer_records_without_reference_are_empty(self, usage_records):
        result = get_customer_payment_link_usage_records()

        assert not result.exists()

    def test_get_beneficiary_records(self, usage_records):
        result = get_beneficiary_payment_link_usage_records(
            "beneficiary-001",
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_beneficiary_records_without_reference_are_empty(
        self,
        usage_records,
    ):
        result = get_beneficiary_payment_link_usage_records()

        assert not result.exists()

    def test_get_records_for_organization(self, usage_records):
        usage = usage_records["global_active"]

        result = get_payment_link_usage_records_for_organization(
            usage.organization_id,
        )

        assert result.count() == 4

    def test_get_records_for_context(self, usage_records):
        usage = usage_records["customer_active"]

        if usage.context_id is None:
            assert not get_payment_link_usage_records_for_context(
                uuid4(),
            ).exists()
        else:
            result = get_payment_link_usage_records_for_context(
                usage.context_id,
            )
            assert result.count() == 4

    def test_get_records_with_limits(self, usage_records):
        result = get_payment_link_usage_records_with_limits()

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_get_records_without_limits(self, usage_records):
        result = get_payment_link_usage_records_without_limits()

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_inactive"],
        }

    def test_get_records_with_usage(self, usage_records):
        result = get_payment_link_usage_records_with_usage()

        assert set(result) == {
            usage_records["customer_active"],
            usage_records["beneficiary_exhausted"],
        }

    def test_get_records_without_usage(self, usage_records):
        result = get_payment_link_usage_records_without_usage()

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_inactive"],
        }

    def test_get_records_reaching_any_limit(self, usage_records):
        result = get_payment_link_usage_records_reaching_any_limit()

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_get_records_not_reaching_any_limit(self, usage_records):
        result = get_payment_link_usage_records_not_reaching_any_limit()

        assert result.count() == 3
        assert usage_records["beneficiary_exhausted"] not in result

    def test_get_records_for_currency(self, usage_records):
        result = get_payment_link_usage_records_for_currency("usd")

        assert list(result) == [usage_records["customer_inactive"]]

    def test_get_records_by_valid_status(self, usage_records):
        result = get_payment_link_usage_records_by_status(
            PaymentLinkUsage.Status.EXHAUSTED,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_get_records_by_invalid_status_returns_none(self, usage_records):
        result = get_payment_link_usage_records_by_status("invalid")

        assert not result.exists()

    def test_get_records_by_valid_scope(self, usage_records):
        result = get_payment_link_usage_records_by_scope(
            PaymentLinkUsage.Scope.BENEFICIARY,
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_get_records_by_invalid_scope_returns_none(self, usage_records):
        result = get_payment_link_usage_records_by_scope("invalid")

        assert not result.exists()

    def test_get_records_for_payment_link(self, usage_records, usage_link):
        result = get_payment_link_usage_records_for_payment_link(
            usage_link.id,
        )

        assert result.count() == 4

    def test_get_records_for_organization_and_link(
        self,
        usage_records,
        usage_link,
    ):
        usage = usage_records["global_active"]

        result = get_payment_link_usage_records_for_organization_and_link(
            usage.organization_id,
            usage_link.id,
        )

        assert result.count() == 4

    def test_get_records_by_scope_reference(self, usage_records):
        result = get_payment_link_usage_records_by_scope_reference(
            "beneficiary-001",
        )

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_empty_scope_reference_returns_none(self, usage_records):
        result = get_payment_link_usage_records_by_scope_reference("")

        assert not result.exists()

    def test_get_records_with_exhaustion_timestamp(self, usage_records):
        result = get_payment_link_usage_records_with_exhaustion_timestamp()

        assert list(result) == [
            usage_records["beneficiary_exhausted"],
        ]

    def test_get_records_never_used(self, usage_records):
        result = get_payment_link_usage_records_never_used()

        assert set(result) == {
            usage_records["global_active"],
            usage_records["customer_inactive"],
        }


class TestPaymentLinkUsagePeriodSelectors:
    def test_get_records_within_period(self, usage_link):
        now = timezone.now()
        within = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="within-period",
            period_start=now - timedelta(days=1),
            period_end=now + timedelta(days=1),
        )
        make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="future-period",
            period_start=now + timedelta(days=1),
            period_end=now + timedelta(days=2),
        )

        result = get_payment_link_usage_records_within_period(at=now)

        assert list(result) == [within]

    def test_unbounded_period_is_within_period(self, usage_link):
        usage = make_usage(payment_link=usage_link)

        result = get_payment_link_usage_records_within_period()

        assert list(result) == [usage]

    def test_get_records_outside_period(self, usage_link):
        now = timezone.now()
        future = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="outside-future",
            period_start=now + timedelta(days=1),
            period_end=now + timedelta(days=2),
        )
        make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="inside-period",
            period_start=now - timedelta(days=1),
            period_end=now + timedelta(days=1),
        )

        result = get_payment_link_usage_records_outside_period(at=now)

        assert list(result) == [future]

    def test_get_records_within_usage_window(self, usage_link):
        now = timezone.now()
        overlapping = make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="window-overlap",
            period_start=now - timedelta(days=2),
            period_end=now + timedelta(days=2),
        )
        make_usage(
            payment_link=usage_link,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="window-before",
            period_start=now - timedelta(days=5),
            period_end=now - timedelta(days=3),
        )

        result = get_payment_link_usage_records_within_usage_window(
            start=now - timedelta(days=1),
            end=now + timedelta(days=1),
        )

        assert list(result) == [overlapping]

    def test_usage_window_includes_unbounded_periods(self, usage_link):
        usage = make_usage(payment_link=usage_link)
        now = timezone.now()

        result = get_payment_link_usage_records_within_usage_window(
            start=now - timedelta(days=1),
            end=now + timedelta(days=1),
        )

        assert list(result) == [usage]

    def test_usage_window_rejects_invalid_range(self):
        now = timezone.now()

        with pytest.raises(ValueError, match="end must be later than start"):
            get_payment_link_usage_records_within_usage_window(
                start=now,
                end=now,
            )

    def test_recent_records_returns_recently_updated_records(self, usage_link):
        recent = make_usage(payment_link=usage_link)

        result = get_recent_payment_link_usage_records(days=1)

        assert list(result) == [recent]

    def test_recent_records_can_be_scoped_to_payment_link(
        self,
        usage_link,
    ):
        other_link = PaymentLinkFactory.create()
        matching = make_usage(payment_link=usage_link)
        make_usage(payment_link=other_link)

        result = get_recent_payment_link_usage_records(
            days=1,
            payment_link_id=usage_link.id,
        )

        assert list(result) == [matching]

    def test_recent_records_rejects_negative_days(self):
        with pytest.raises(ValueError, match="days must be zero or greater"):
            get_recent_payment_link_usage_records(days=-1)

    def test_recent_records_accepts_zero_days(self, usage_link):
        usage = make_usage(payment_link=usage_link)

        result = get_recent_payment_link_usage_records(days=0)

        assert list(result) == [usage]


class TestPaymentLinkUsageAggregations:
    def test_get_usage_count_without_filters(self, usage_records):
        assert get_payment_link_usage_count() == 4

    def test_get_usage_count_with_filters(self, usage_records):
        usage = usage_records["global_active"]

        assert get_payment_link_usage_count(
            payment_link_id=usage.payment_link_id,
            organization_id=usage.organization_id,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            status=PaymentLinkUsage.Status.ACTIVE,
        ) == 1

    def test_get_usage_totals(self, usage_records):
        totals = get_payment_link_usage_totals()

        assert totals == {
            "total_usage_count": 7,
            "total_used_quantity": 13,
            "total_used_amount": Decimal("650.00"),
        }

    def test_get_usage_totals_with_filters(self, usage_records):
        totals = get_payment_link_usage_totals(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            status=PaymentLinkUsage.Status.ACTIVE,
        )

        assert totals == {
            "total_usage_count": 2,
            "total_used_quantity": 3,
            "total_used_amount": Decimal("150.00"),
        }

    def test_get_usage_totals_for_empty_queryset(self):
        totals = get_payment_link_usage_totals(
            organization_id=uuid4(),
        )

        assert totals == {
            "total_usage_count": 0,
            "total_used_quantity": 0,
            "total_used_amount": Decimal("0.00"),
        }

    def test_get_status_counts(self, usage_records):
        assert get_payment_link_usage_status_counts() == {
            PaymentLinkUsage.Status.ACTIVE: 2,
            PaymentLinkUsage.Status.EXHAUSTED: 1,
            PaymentLinkUsage.Status.INACTIVE: 1,
        }

    def test_get_status_counts_with_payment_link_filter(
        self,
        usage_records,
        usage_link,
    ):
        assert get_payment_link_usage_status_counts(
            payment_link_id=usage_link.id,
        ) == {
            PaymentLinkUsage.Status.ACTIVE: 2,
            PaymentLinkUsage.Status.EXHAUSTED: 1,
            PaymentLinkUsage.Status.INACTIVE: 1,
        }

    def test_get_scope_counts(self, usage_records):
        assert get_payment_link_usage_scope_counts() == {
            PaymentLinkUsage.Scope.GLOBAL: 1,
            PaymentLinkUsage.Scope.CUSTOMER: 2,
            PaymentLinkUsage.Scope.BENEFICIARY: 1,
        }

    def test_get_scope_counts_with_payment_link_filter(
        self,
        usage_records,
        usage_link,
    ):
        assert get_payment_link_usage_scope_counts(
            payment_link_id=usage_link.id,
        ) == {
            PaymentLinkUsage.Scope.GLOBAL: 1,
            PaymentLinkUsage.Scope.CUSTOMER: 2,
            PaymentLinkUsage.Scope.BENEFICIARY: 1,
        }

    def test_get_amount_totals_by_currency(self, usage_records):
        assert get_payment_link_usage_amount_by_currency() == {
            "NGN": Decimal("650.00"),
            "USD": Decimal("0.00"),
        }

    def test_get_amount_totals_by_currency_with_filters(self, usage_records):
        usage = usage_records["global_active"]

        assert get_payment_link_usage_amount_by_currency(
            payment_link_id=usage.payment_link_id,
            organization_id=usage.organization_id,
            status=PaymentLinkUsage.Status.ACTIVE,
        ) == {
            "NGN": Decimal("150.00"),
        }


class TestPaymentLinkUsageExistenceAndChoices:
    def test_exists_by_usage_id(self, usage_records):
        usage = usage_records["global_active"]

        assert get_payment_link_usage_exists(usage_id=usage.id) is True

    def test_exists_by_combined_filters(self, usage_records):
        usage = usage_records["customer_active"]

        assert get_payment_link_usage_exists(
            usage_id=usage.id,
            payment_link_id=usage.payment_link_id,
            organization_id=usage.organization_id,
            scope=usage.scope,
            scope_reference=usage.scope_reference,
            status=usage.status,
        ) is True

    def test_exists_returns_false_for_nonmatching_filters(self, usage_records):
        usage = usage_records["global_active"]

        assert get_payment_link_usage_exists(
            usage_id=usage.id,
            status=PaymentLinkUsage.Status.EXHAUSTED,
        ) is False

    def test_exists_returns_false_for_missing_record(self):
        assert get_payment_link_usage_exists(usage_id=uuid4()) is False

    def test_exists_without_filters_returns_true_when_records_exist(
        self,
        usage_records,
    ):
        assert get_payment_link_usage_exists() is True

    def test_exists_without_filters_returns_false_when_empty(self):
        assert get_payment_link_usage_exists() is False

    def test_returns_scope_and_status_choices(self):
        choices = get_payment_link_usage_choices()

        assert choices == {
            "scopes": list(PaymentLinkUsage.Scope.choices),
            "statuses": list(PaymentLinkUsage.Status.choices),
        }