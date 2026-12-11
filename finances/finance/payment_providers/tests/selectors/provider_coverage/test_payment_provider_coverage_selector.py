from datetime import timedelta

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_coverage import (
    PaymentProviderCoverage,
)
from core.finance.payment_providers.tests.factories.payment_provider_coverage_factory import (
    PaymentProviderCoverageFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_coverage_selector import (
    filter_payment_provider_coverages,
    get_active_payment_provider_coverages,
    get_available_payment_provider_coverages,
    get_effective_payment_provider_coverages,
    get_expired_payment_provider_coverages,
    get_future_payment_provider_coverages,
    get_payment_provider_coverage_by_code,
    get_payment_provider_coverage_by_id,
    get_payment_provider_coverage_by_provider_and_code,
    get_payment_provider_coverage_count,
    get_payment_provider_coverage_count_by_provider,
    get_payment_provider_coverage_count_by_status,
    get_payment_provider_coverage_count_by_type,
    get_payment_provider_coverage_display_list,
    get_payment_provider_coverage_operation_counts,
    get_payment_provider_coverage_status_counts,
    get_payment_provider_coverage_type_counts,
    get_payment_provider_coverages,
    get_payment_provider_coverages_by_provider,
    get_payment_provider_coverages_by_status,
    get_payment_provider_coverages_by_type,
    get_payment_provider_coverages_for_operation,
    get_payment_provider_coverages_supporting_collections,
    get_payment_provider_coverages_supporting_cross_border,
    get_payment_provider_coverages_supporting_payouts,
    get_payment_provider_coverages_supporting_refunds,
    payment_provider_coverage_exists,
    payment_provider_coverage_is_available,
    payment_provider_coverage_queryset,
    search_payment_provider_coverages,
)


pytestmark = pytest.mark.django_db


def create_coverage(**kwargs):
    return PaymentProviderCoverageFactory(**kwargs)


def coverage_ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestPaymentProviderCoverageQueryset:
    def test_returns_all_coverage_records(self):
        first = create_coverage()
        second = create_coverage()

        queryset = payment_provider_coverage_queryset()

        assert queryset.count() == 2
        assert coverage_ids(queryset) == {first.pk, second.pk}

    def test_selects_provider_and_provider_type_relations(self, django_assert_num_queries):
        coverage = create_coverage()

        with django_assert_num_queries(1):
            result = payment_provider_coverage_queryset().get(pk=coverage.pk)
            assert result.provider.name
            assert result.provider.provider_type


class TestPaymentProviderCoverageLookups:
    def test_get_by_id_returns_matching_coverage(self):
        coverage = create_coverage()

        result = get_payment_provider_coverage_by_id(coverage.pk)

        assert result == coverage

    def test_get_by_id_returns_none_for_unknown_id(self):
        coverage = create_coverage()

        assert get_payment_provider_coverage_by_id(None) is None
        assert get_payment_provider_coverage_by_id(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_get_by_provider_and_code_normalizes_code(self):
        coverage = create_coverage(code="AFRICA-COVERAGE")

        result = get_payment_provider_coverage_by_provider_and_code(
            coverage.provider_id,
            "  africa-coverage  ",
        )

        assert result == coverage

    def test_get_by_provider_and_code_does_not_return_another_provider_record(self):
        first = create_coverage(code="SHARED-CODE")
        second_provider = PaymentProviderFactory()

        second = create_coverage(
            provider=second_provider,
            code="SHARED-CODE",
        )

        result = get_payment_provider_coverage_by_provider_and_code(
            first.provider_id,
            second.code,
        )

        assert result == first
        assert result.provider_id != second.provider_id

    @pytest.mark.parametrize("coverage_code", [None, "", " ", "   "])
    def test_get_by_provider_and_code_returns_none_for_blank_code(
        self,
        coverage_code,
    ):
        coverage = create_coverage()

        assert (
            get_payment_provider_coverage_by_provider_and_code(
                coverage.provider_id,
                coverage_code,
            )
            is None
        )

    def test_get_by_code_returns_matching_coverage(self):
        coverage = create_coverage(code="GLOBAL-COVERAGE")

        result = get_payment_provider_coverage_by_code(" global-coverage ")

        assert result == coverage

    def test_get_by_code_uses_display_order_when_codes_are_shared(self):
        first_provider = PaymentProviderFactory(name="Alpha Provider")
        second_provider = PaymentProviderFactory(name="Zulu Provider")

        later = create_coverage(
            provider=second_provider,
            code="SHARED-COVERAGE",
            display_order=0,
        )
        earlier = create_coverage(
            provider=first_provider,
            code="SHARED-COVERAGE",
            display_order=10,
        )

        result = get_payment_provider_coverage_by_code("shared-coverage")

        assert result == earlier
        assert result != later

    @pytest.mark.parametrize("coverage_code", [None, "", " ", "   "])
    def test_get_by_code_returns_none_for_blank_code(self, coverage_code):
        create_coverage()

        assert get_payment_provider_coverage_by_code(coverage_code) is None


class TestPaymentProviderCoverageCollectionSelectors:
    def test_get_all_coverages_returns_every_record(self):
        first = create_coverage()
        second = create_coverage()
        third = create_coverage()

        assert coverage_ids(get_payment_provider_coverages()) == {
            first.pk,
            second.pk,
            third.pk,
        }

    def test_get_coverages_by_provider_limits_results(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()

        first = create_coverage(provider=provider)
        second = create_coverage(provider=provider)
        create_coverage(provider=other_provider)

        queryset = get_payment_provider_coverages_by_provider(provider.pk)

        assert coverage_ids(queryset) == {first.pk, second.pk}

    def test_get_active_coverages_requires_active_flag_and_active_status(self):
        active = create_coverage(active=True)
        create_coverage(pending=True)
        create_coverage(inactive=True)

        queryset = get_active_payment_provider_coverages()

        assert coverage_ids(queryset) == {active.pk}


class TestAvailablePaymentProviderCoverageSelectors:
    def test_returns_currently_available_coverage(self):
        available = create_coverage(active=True)

        queryset = get_available_payment_provider_coverages()

        assert coverage_ids(queryset) == {available.pk}

    def test_excludes_inactive_coverage(self):
        create_coverage(inactive=True)

        assert not get_available_payment_provider_coverages().exists()

    def test_excludes_pending_coverage(self):
        create_coverage(pending=True)

        assert not get_available_payment_provider_coverages().exists()

    def test_excludes_coverage_for_disabled_provider(self):
        provider = PaymentProviderFactory(disabled=True)
        create_coverage(active=True, provider=provider)

        assert not get_available_payment_provider_coverages().exists()

    def test_excludes_coverage_for_inactive_provider(self):
        provider = PaymentProviderFactory(inactive=True)
        create_coverage(provider=provider, is_active=False)

        assert not get_available_payment_provider_coverages().exists()

    def test_filters_by_provider(self):
        first = create_coverage(active=True)
        second_provider = PaymentProviderFactory(enabled=True)
        create_coverage(active=True, provider=second_provider)

        queryset = get_available_payment_provider_coverages(
            provider_id=first.provider_id,
        )

        assert coverage_ids(queryset) == {first.pk}

    def test_filters_by_coverage_type(self):
        matching = create_coverage(
            active=True,
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
        )
        create_coverage(
            active=True,
            coverage_type=PaymentProviderCoverage.CoverageType.REGIONAL,
        )

        queryset = get_available_payment_provider_coverages(
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
        )

        assert coverage_ids(queryset) == {matching.pk}

    @pytest.mark.parametrize(
        ("operation", "factory_trait"),
        [
            ("collections", "collections_only"),
            ("payouts", "payouts_only"),
            ("refunds", "refunds_only"),
            ("cross_border", "cross_border"),
        ],
    )
    def test_filters_by_supported_operation(self, operation, factory_trait):
        matching = create_coverage(active=True, **{factory_trait: True})

        other_traits = {
            "collections_only": "payouts_only",
            "payouts_only": "collections_only",
            "refunds_only": "collections_only",
            "cross_border": "collections_only",
        }
        create_coverage(
            active=True,
            **{other_traits[factory_trait]: True},
        )

        queryset = get_available_payment_provider_coverages(
            operation=operation,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_unknown_operation_returns_empty_queryset(self):
        create_coverage(active=True)

        assert not get_available_payment_provider_coverages(
            operation="chargebacks",
        ).exists()

    def test_excludes_future_effective_coverage(self):
        now = timezone.now()
        coverage = create_coverage(active=True)

        coverage.effective_from = now + timedelta(days=1)
        coverage.is_active = False
        coverage.status = PaymentProviderCoverage.CoverageStatus.PENDING
        coverage.save()

        assert not get_available_payment_provider_coverages().exists()

    def test_excludes_expired_coverage(self):
        now = timezone.now()
        coverage = create_coverage(active=True)

        coverage.effective_until = now - timedelta(days=1)
        coverage.is_active = False
        coverage.status = PaymentProviderCoverage.CoverageStatus.PENDING
        coverage.save()

        assert not get_available_payment_provider_coverages().exists()


class TestPaymentProviderCoverageStatusAndTypeSelectors:
    def test_get_by_status_returns_matching_records(self):
        active = create_coverage(active=True)
        pending = create_coverage(pending=True)
        create_coverage(suspended=True)

        queryset = get_payment_provider_coverages_by_status(
            PaymentProviderCoverage.CoverageStatus.PENDING,
        )

        assert coverage_ids(queryset) == {pending.pk}
        assert active.pk not in coverage_ids(queryset)

    def test_get_by_type_returns_matching_records(self):
        global_coverage = create_coverage(global_coverage=True)
        regional_coverage = create_coverage(regional=True)
        create_coverage(country=True)

        queryset = get_payment_provider_coverages_by_type(
            PaymentProviderCoverage.CoverageType.REGIONAL,
        )

        assert coverage_ids(queryset) == {regional_coverage.pk}
        assert global_coverage.pk not in coverage_ids(queryset)


class TestPaymentProviderCoverageEffectivePeriodSelectors:
    def test_effective_selector_includes_unbounded_periods(self):
        coverage = create_coverage()

        queryset = get_effective_payment_provider_coverages()

        assert coverage.pk in coverage_ids(queryset)

    def test_effective_selector_includes_period_containing_now(self):
        now = timezone.now()
        coverage = create_coverage(
            effective_from=now - timedelta(days=2),
            effective_until=now + timedelta(days=2),
        )

        assert coverage.pk in coverage_ids(
            get_effective_payment_provider_coverages()
        )

    def test_effective_selector_excludes_future_period(self):
        coverage = create_coverage(
            effective_from=timezone.now() + timedelta(days=2),
        )

        assert coverage.pk not in coverage_ids(
            get_effective_payment_provider_coverages()
        )

    def test_effective_selector_excludes_expired_period(self):
        coverage = create_coverage(
            effective_until=timezone.now() - timedelta(days=1),
        )

        assert coverage.pk not in coverage_ids(
            get_effective_payment_provider_coverages()
        )

    def test_effective_selector_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        matching = create_coverage(provider=provider)
        create_coverage()

        queryset = get_effective_payment_provider_coverages(
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_expired_selector_returns_expired_records(self):
        expired = create_coverage(
            effective_until=timezone.now() - timedelta(days=1),
        )
        create_coverage(
            effective_until=timezone.now() + timedelta(days=1),
        )
        create_coverage()

        assert coverage_ids(get_expired_payment_provider_coverages()) == {
            expired.pk
        }

    def test_expired_selector_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        expired = create_coverage(
            provider=provider,
            effective_until=timezone.now() - timedelta(days=1),
        )
        create_coverage(
            effective_until=timezone.now() - timedelta(days=1),
        )

        queryset = get_expired_payment_provider_coverages(
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {expired.pk}

    def test_future_selector_returns_future_records(self):
        future = create_coverage(
            effective_from=timezone.now() + timedelta(days=1),
        )
        create_coverage(
            effective_from=timezone.now() - timedelta(days=1),
        )
        create_coverage()

        assert coverage_ids(get_future_payment_provider_coverages()) == {
            future.pk
        }

    def test_future_selector_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        future = create_coverage(
            provider=provider,
            effective_from=timezone.now() + timedelta(days=1),
        )
        create_coverage(
            effective_from=timezone.now() + timedelta(days=1),
        )

        queryset = get_future_payment_provider_coverages(
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {future.pk}


class TestPaymentProviderCoverageOperationSelectors:
    @pytest.mark.parametrize(
        ("selector", "factory_trait"),
        [
            (
                get_payment_provider_coverages_supporting_collections,
                "collections_only",
            ),
            (
                get_payment_provider_coverages_supporting_payouts,
                "payouts_only",
            ),
            (
                get_payment_provider_coverages_supporting_refunds,
                "refunds_only",
            ),
            (
                get_payment_provider_coverages_supporting_cross_border,
                "cross_border",
            ),
        ],
    )
    def test_operation_selector_returns_matching_records(
        self,
        selector,
        factory_trait,
    ):
        matching = create_coverage(**{factory_trait: True})
        create_coverage(collections_only=True)

        assert coverage_ids(selector()) == {matching.pk}

    @pytest.mark.parametrize(
        ("selector", "factory_trait"),
        [
            (
                get_payment_provider_coverages_supporting_collections,
                "collections_only",
            ),
            (
                get_payment_provider_coverages_supporting_payouts,
                "payouts_only",
            ),
            (
                get_payment_provider_coverages_supporting_refunds,
                "refunds_only",
            ),
            (
                get_payment_provider_coverages_supporting_cross_border,
                "cross_border",
            ),
        ],
    )
    def test_operation_selector_can_filter_by_provider(
        self,
        selector,
        factory_trait,
    ):
        provider = PaymentProviderFactory()
        matching = create_coverage(
            provider=provider,
            **{factory_trait: True},
        )
        create_coverage(**{factory_trait: True})

        queryset = selector(provider_id=provider.pk)

        assert coverage_ids(queryset) == {matching.pk}

    @pytest.mark.parametrize(
        ("operation", "factory_trait"),
        [
            ("collections", "collections_only"),
            ("payouts", "payouts_only"),
            ("refunds", "refunds_only"),
            ("cross_border", "cross_border"),
        ],
    )
    def test_get_for_operation_returns_matching_records(
        self,
        operation,
        factory_trait,
    ):
        matching = create_coverage(**{factory_trait: True})
        create_coverage(collections_only=True)

        queryset = get_payment_provider_coverages_for_operation(operation)

        assert coverage_ids(queryset) == {matching.pk}

    def test_get_for_operation_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        matching = create_coverage(
            provider=provider,
            payouts_only=True,
        )
        create_coverage(payouts_only=True)

        queryset = get_payment_provider_coverages_for_operation(
            "payouts",
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_get_for_operation_can_require_availability(self):
        available = create_coverage(active=True, payouts_only=True)
        create_coverage(payouts_only=True)

        queryset = get_payment_provider_coverages_for_operation(
            "payouts",
            available_only=True,
        )

        assert coverage_ids(queryset) == {available.pk}

    def test_get_for_operation_returns_empty_for_unsupported_operation(self):
        create_coverage()

        queryset = get_payment_provider_coverages_for_operation(
            "chargebacks",
        )

        assert not queryset.exists()


class TestSearchPaymentProviderCoverages:
    @pytest.mark.parametrize(
        "search_term",
        [
            "coverage-alpha",
            "Alpha Coverage",
            "distinctive description",
            "GLOBAL",
        ],
    )
    def test_search_matches_coverage_fields(self, search_term):
        coverage = create_coverage(
            name="Alpha Coverage",
            code="COVERAGE-ALPHA",
            description="A distinctive description for searching.",
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
        )

        queryset = search_payment_provider_coverages(search_term)

        assert coverage.pk in coverage_ids(queryset)

    def test_search_matches_provider_name(self):
        provider = PaymentProviderFactory(name="Unique Provider Name")
        coverage = create_coverage(provider=provider)

        queryset = search_payment_provider_coverages("Unique Provider Name")

        assert coverage.pk in coverage_ids(queryset)

    def test_search_matches_provider_code(self):
        provider = PaymentProviderFactory(code="UNIQUE-PROVIDER-CODE")
        coverage = create_coverage(provider=provider)

        queryset = search_payment_provider_coverages(
            "UNIQUE-PROVIDER-CODE",
        )

        assert coverage.pk in coverage_ids(queryset)

    @pytest.mark.parametrize("search_term", [None, "", " ", "   "])
    def test_search_returns_empty_queryset_for_blank_term(self, search_term):
        create_coverage()

        assert not search_payment_provider_coverages(search_term).exists()

    def test_search_is_case_insensitive(self):
        coverage = create_coverage(name="International Coverage")

        queryset = search_payment_provider_coverages("INTERNATIONAL")

        assert coverage.pk in coverage_ids(queryset)


class TestFilterPaymentProviderCoverages:
    def test_returns_all_records_without_filters(self):
        first = create_coverage()
        second = create_coverage()

        queryset = filter_payment_provider_coverages()

        assert coverage_ids(queryset) == {first.pk, second.pk}

    def test_accepts_a_supplied_queryset(self):
        first = create_coverage()
        second = create_coverage()

        queryset = filter_payment_provider_coverages(
            queryset=PaymentProviderCoverage.objects.filter(pk=first.pk),
        )

        assert coverage_ids(queryset) == {first.pk}
        assert second.pk not in coverage_ids(queryset)

    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = create_coverage(provider=provider)
        create_coverage()

        queryset = filter_payment_provider_coverages(
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_normalized_code(self):
        matching = create_coverage(code="EUROPE-COVERAGE")
        create_coverage()

        queryset = filter_payment_provider_coverages(
            code=" europe-coverage ",
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_partial_name(self):
        matching = create_coverage(name="West Africa Coverage")
        create_coverage(name="European Coverage")

        queryset = filter_payment_provider_coverages(name="AFRICA")

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_coverage_type(self):
        matching = create_coverage(global_coverage=True)
        create_coverage(regional=True)

        queryset = filter_payment_provider_coverages(
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_status(self):
        matching = create_coverage(pending=True)
        create_coverage(inactive=True)

        queryset = filter_payment_provider_coverages(
            status=PaymentProviderCoverage.CoverageStatus.PENDING,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_active_flag(self):
        matching = create_coverage(active=True)
        create_coverage(inactive=True)

        queryset = filter_payment_provider_coverages(is_active=True)

        assert coverage_ids(queryset) == {matching.pk}

    @pytest.mark.parametrize(
        ("filter_name", "matching_trait", "non_matching_trait"),
        [
            (
                "supports_collections",
                "collections_only",
                "payouts_only",
            ),
            (
                "supports_payouts",
                "payouts_only",
                "collections_only",
            ),
            (
                "supports_refunds",
                "refunds_only",
                "collections_only",
            ),
            (
                "supports_cross_border",
                "cross_border",
                "collections_only",
            ),
        ],
    )
    def test_filters_by_operation_support(
        self,
        filter_name,
        matching_trait,
        non_matching_trait,
    ):
        matching = create_coverage(**{matching_trait: True})
        create_coverage(**{non_matching_trait: True})

        queryset = filter_payment_provider_coverages(
            **{filter_name: True},
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_filters_by_effective_period(self):
        effective = create_coverage(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        create_coverage(
            effective_from=timezone.now() + timedelta(days=2),
        )
        create_coverage(
            effective_until=timezone.now() - timedelta(days=1),
        )

        queryset = filter_payment_provider_coverages(effective_only=True)

        assert coverage_ids(queryset) == {effective.pk}

    def test_filters_by_availability(self):
        available = create_coverage(active=True)
        create_coverage(pending=True)
        create_coverage(inactive=True)

        queryset = filter_payment_provider_coverages(available_only=True)

        assert coverage_ids(queryset) == {available.pk}

    def test_combines_multiple_filters(self):
        provider = PaymentProviderFactory(enabled=True)
        matching = create_coverage(
            provider=provider,
            active=True,
            global_coverage=True,
            collections_only=True,
        )
        create_coverage(
            provider=provider,
            active=True,
            regional=True,
            collections_only=True,
        )
        create_coverage(
            active=True,
            global_coverage=True,
            collections_only=True,
        )

        queryset = filter_payment_provider_coverages(
            provider_id=provider.pk,
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
            supports_collections=True,
            effective_only=True,
            available_only=True,
        )

        assert coverage_ids(queryset) == {matching.pk}


class TestPaymentProviderCoverageCounts:
    def test_get_total_count(self):
        create_coverage()
        create_coverage()
        create_coverage()

        assert get_payment_provider_coverage_count() == 3

    def test_get_total_count_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider)
        create_coverage(provider=provider)
        create_coverage()

        assert get_payment_provider_coverage_count(provider.pk) == 2

    def test_get_count_by_status(self):
        create_coverage(active=True)
        create_coverage(active=True)
        create_coverage(pending=True)
        create_coverage(inactive=True)

        counts = get_payment_provider_coverage_count_by_status()

        assert counts[PaymentProviderCoverage.CoverageStatus.ACTIVE] == 2
        assert counts[PaymentProviderCoverage.CoverageStatus.PENDING] == 1
        assert counts[PaymentProviderCoverage.CoverageStatus.INACTIVE] == 1

    def test_get_count_by_status_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider, pending=True)
        create_coverage(pending=True)

        counts = get_payment_provider_coverage_count_by_status(
            provider_id=provider.pk,
        )

        assert counts == {
            PaymentProviderCoverage.CoverageStatus.PENDING: 1,
        }

    def test_get_count_by_type(self):
        create_coverage(global_coverage=True)
        create_coverage(global_coverage=True)
        create_coverage(regional=True)

        counts = get_payment_provider_coverage_count_by_type()

        assert counts[PaymentProviderCoverage.CoverageType.GLOBAL] == 2
        assert counts[PaymentProviderCoverage.CoverageType.REGIONAL] == 1

    def test_get_count_by_type_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider, global_coverage=True)
        create_coverage(regional=True)

        counts = get_payment_provider_coverage_count_by_type(
            provider_id=provider.pk,
        )

        assert counts == {
            PaymentProviderCoverage.CoverageType.GLOBAL: 1,
        }

    def test_get_count_by_provider(self):
        first_provider = PaymentProviderFactory(name="Alpha Provider")
        second_provider = PaymentProviderFactory(name="Beta Provider")
        create_coverage(provider=first_provider)
        create_coverage(provider=first_provider)
        create_coverage(provider=second_provider)

        rows = list(get_payment_provider_coverage_count_by_provider())

        assert len(rows) == 2
        counts = {
            row["provider_id"]: row["count"]
            for row in rows
        }
        assert counts[first_provider.pk] == 2
        assert counts[second_provider.pk] == 1
        assert [row["provider__name"] for row in rows] == [
            "Alpha Provider",
            "Beta Provider",
        ]

    def test_status_counts_include_zero_count_choices(self):
        create_coverage(pending=True)
        create_coverage(active=True)

        counts = get_payment_provider_coverage_status_counts()

        assert set(counts) == {
            value
            for value, _ in PaymentProviderCoverage.CoverageStatus.choices
        }
        assert counts[PaymentProviderCoverage.CoverageStatus.PENDING] == 1
        assert counts[PaymentProviderCoverage.CoverageStatus.ACTIVE] == 1
        assert counts[PaymentProviderCoverage.CoverageStatus.SUSPENDED] == 0

    def test_status_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider, pending=True)
        create_coverage(active=True)

        counts = get_payment_provider_coverage_status_counts(
            provider_id=provider.pk,
        )

        assert counts[PaymentProviderCoverage.CoverageStatus.PENDING] == 1
        assert counts[PaymentProviderCoverage.CoverageStatus.ACTIVE] == 0

    def test_type_counts_include_zero_count_choices(self):
        create_coverage(global_coverage=True)
        create_coverage(country=True)

        counts = get_payment_provider_coverage_type_counts()

        assert set(counts) == {
            value
            for value, _ in PaymentProviderCoverage.CoverageType.choices
        }
        assert counts[PaymentProviderCoverage.CoverageType.GLOBAL] == 1
        assert counts[PaymentProviderCoverage.CoverageType.COUNTRY] == 1
        assert counts[PaymentProviderCoverage.CoverageType.CONTINENTAL] == 0

    def test_type_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider, regional=True)
        create_coverage(global_coverage=True)

        counts = get_payment_provider_coverage_type_counts(
            provider_id=provider.pk,
        )

        assert counts[PaymentProviderCoverage.CoverageType.REGIONAL] == 1
        assert counts[PaymentProviderCoverage.CoverageType.GLOBAL] == 0

    def test_operation_counts(self):
        create_coverage(collections_only=True)
        create_coverage(payouts_only=True)
        create_coverage(refunds_only=True)
        create_coverage(cross_border=True)

        counts = get_payment_provider_coverage_operation_counts()

        assert counts == {
            "collections": 1,
            "payouts": 1,
            "refunds": 1,
            "cross_border": 1,
        }

    def test_operation_counts_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        create_coverage(provider=provider, collections_only=True)
        create_coverage(provider=provider, payouts_only=True)
        create_coverage(refunds_only=True)

        counts = get_payment_provider_coverage_operation_counts(
            provider_id=provider.pk,
        )

        assert counts == {
            "collections": 1,
            "payouts": 1,
            "refunds": 0,
            "cross_border": 0,
        }


class TestPaymentProviderCoverageExistenceAndAvailability:
    def test_exists_returns_true_for_existing_provider_code(self):
        coverage = create_coverage()

        assert payment_provider_coverage_exists(
            coverage.provider_id,
            coverage.code.lower(),
        )

    def test_exists_returns_false_for_unknown_code(self):
        provider = PaymentProviderFactory()

        assert not payment_provider_coverage_exists(
            provider.pk,
            "UNKNOWN-COVERAGE",
        )

    @pytest.mark.parametrize("coverage_code", [None, "", " ", "   "])
    def test_exists_returns_false_for_blank_code(self, coverage_code):
        provider = PaymentProviderFactory()

        assert not payment_provider_coverage_exists(
            provider.pk,
            coverage_code,
        )

    def test_is_available_returns_true_for_available_coverage(self):
        coverage = create_coverage(active=True)

        assert payment_provider_coverage_is_available(
            coverage.provider_id,
            coverage.code.lower(),
        )

    def test_is_available_returns_false_for_inactive_coverage(self):
        coverage = create_coverage(inactive=True)

        assert not payment_provider_coverage_is_available(
            coverage.provider_id,
            coverage.code,
        )

    def test_is_available_checks_requested_operation(self):
        coverage = create_coverage(active=True, payouts_only=True)

        assert payment_provider_coverage_is_available(
            coverage.provider_id,
            coverage.code,
            operation="payouts",
        )
        assert not payment_provider_coverage_is_available(
            coverage.provider_id,
            coverage.code,
            operation="collections",
        )

    def test_is_available_returns_false_for_unsupported_operation(self):
        coverage = create_coverage(active=True)

        assert not payment_provider_coverage_is_available(
            coverage.provider_id,
            coverage.code,
            operation="chargebacks",
        )

    def test_is_available_returns_false_for_blank_code(self):
        provider = PaymentProviderFactory(enabled=True)

        assert not payment_provider_coverage_is_available(
            provider.pk,
            "",
        )


class TestPaymentProviderCoverageDisplayList:
    def test_display_list_orders_by_provider_display_order_and_name(self):
        provider = PaymentProviderFactory(name="Alpha Provider")
        other_provider = PaymentProviderFactory(name="Beta Provider")

        later = create_coverage(
            provider=provider,
            name="Zulu Coverage",
            display_order=2,
        )
        first = create_coverage(
            provider=provider,
            name="Alpha Coverage",
            display_order=1,
        )
        create_coverage(
            provider=other_provider,
            name="Beta Coverage",
            display_order=0,
        )

        results = list(get_payment_provider_coverage_display_list())

        assert results.index(first) < results.index(later)
        assert results[-1].provider_id == other_provider.pk

    def test_display_list_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        matching = create_coverage(provider=provider)
        create_coverage()

        queryset = get_payment_provider_coverage_display_list(
            provider_id=provider.pk,
        )

        assert coverage_ids(queryset) == {matching.pk}

    def test_display_list_active_only_requires_active_flag_and_status(self):
        active = create_coverage(active=True)
        create_coverage(pending=True)
        create_coverage(inactive=True)

        queryset = get_payment_provider_coverage_display_list(
            active_only=True,
        )

        assert coverage_ids(queryset) == {active.pk}