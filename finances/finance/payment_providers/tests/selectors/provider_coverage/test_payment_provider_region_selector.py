from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_region import (
    PaymentProviderRegion,
)
from core.finance.payment_providers.selectors.provider_coverage import (
    payment_provider_region_selector as selectors,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_region_factory import (
    PaymentProviderRegionFactory,
)


class PaymentProviderRegionSelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.other_provider = PaymentProviderFactory()

        self.active_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="ACTIVE_REGION",
            region_name="Active Region",
            region_type=PaymentProviderRegion.RegionType.CONTINENT,
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=True,
            active=True,
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
            metadata={
                "country_codes": ["NG", "GH"],
                "currency_codes": ["NGN", "GHS"],
            },
        )

        self.pending_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="PENDING_REGION",
            region_name="Pending Region",
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=False,
            metadata={
                "country_codes": ["KE"],
                "currency_codes": ["KES"],
            },
        )

        self.inactive_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="INACTIVE_REGION",
            region_name="Inactive Region",
            region_type=PaymentProviderRegion.RegionType.ECONOMIC_ZONE,
            status=PaymentProviderRegion.CoverageStatus.INACTIVE,
            is_active=False,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=False,
        )

        self.expired_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="EXPIRED_REGION",
            region_name="Expired Region",
            status=PaymentProviderRegion.CoverageStatus.INACTIVE,
            is_active=False,
            effective_from=timezone.now() - timedelta(days=30),
            effective_until=timezone.now() - timedelta(days=1),
        )

        self.future_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="FUTURE_REGION",
            region_name="Future Region",
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
            effective_from=timezone.now() + timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=30),
        )

        self.other_provider_region = PaymentProviderRegionFactory(
            provider=self.other_provider,
            region_code="OTHER_PROVIDER_REGION",
            region_name="Other Provider Region",
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
        )

    def assert_queryset_contains(self, queryset, *regions):
        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {region.pk for region in regions},
        )

    def test_base_queryset_returns_all_regions(self):
        queryset = selectors.get_payment_provider_region_queryset()

        self.assert_queryset_contains(
            queryset,
            self.active_region,
            self.pending_region,
            self.inactive_region,
            self.expired_region,
            self.future_region,
            self.other_provider_region,
        )

    def test_base_queryset_selects_provider_relation(self):
        queryset = selectors.get_payment_provider_region_queryset()

        self.assertIn("provider", queryset.query.select_related)

    def test_get_by_id_returns_matching_region(self):
        result = selectors.get_payment_provider_region_by_id(
            self.active_region.pk
        )

        self.assertEqual(result, self.active_region)

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = selectors.get_payment_provider_region_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        self.assertIsNone(result)

    def test_get_by_id_returns_none_for_empty_id(self):
        self.assertIsNone(selectors.get_payment_provider_region_by_id(None))
        self.assertIsNone(selectors.get_payment_provider_region_by_id(""))

    def test_get_by_code_is_scoped_to_provider(self):
        result = selectors.get_payment_provider_region_by_code(
            self.provider.pk,
            "ACTIVE_REGION",
        )

        self.assertEqual(result, self.active_region)

    def test_get_by_code_is_case_insensitive_and_strips_whitespace(self):
        result = selectors.get_payment_provider_region_by_code(
            self.provider.pk,
            "  active_region  ",
        )

        self.assertEqual(result, self.active_region)

    def test_get_by_code_returns_none_for_unknown_code(self):
        result = selectors.get_payment_provider_region_by_code(
            self.provider.pk,
            "UNKNOWN",
        )

        self.assertIsNone(result)

    def test_get_by_code_returns_none_for_missing_arguments(self):
        self.assertIsNone(
            selectors.get_payment_provider_region_by_code(
                None,
                "ACTIVE_REGION",
            )
        )
        self.assertIsNone(
            selectors.get_payment_provider_region_by_code(
                self.provider.pk,
                "",
            )
        )

    def test_get_by_name_is_scoped_to_provider(self):
        result = selectors.get_payment_provider_region_by_name(
            self.provider.pk,
            "Active Region",
        )

        self.assertEqual(result, self.active_region)

    def test_get_by_name_is_case_insensitive_and_strips_whitespace(self):
        result = selectors.get_payment_provider_region_by_name(
            self.provider.pk,
            "  active region  ",
        )

        self.assertEqual(result, self.active_region)

    def test_get_by_name_returns_none_for_unknown_name(self):
        result = selectors.get_payment_provider_region_by_name(
            self.provider.pk,
            "Unknown Region",
        )

        self.assertIsNone(result)

    def test_get_by_name_returns_none_for_missing_arguments(self):
        self.assertIsNone(
            selectors.get_payment_provider_region_by_name(
                None,
                "Active Region",
            )
        )
        self.assertIsNone(
            selectors.get_payment_provider_region_by_name(
                self.provider.pk,
                "",
            )
        )

    def test_list_all_regions_returns_all_records(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions(),
            self.active_region,
            self.pending_region,
            self.inactive_region,
            self.expired_region,
            self.future_region,
            self.other_provider_region,
        )

    def test_list_by_provider_returns_only_provider_regions(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_provider(
                self.provider.pk
            ),
            self.active_region,
            self.pending_region,
            self.inactive_region,
            self.expired_region,
            self.future_region,
        )

    def test_list_by_provider_returns_empty_queryset_for_missing_provider(self):
        queryset = selectors.list_payment_provider_regions_by_provider(None)

        self.assertFalse(queryset.exists())

    def test_list_active_regions(self):
        self.assert_queryset_contains(
            selectors.list_active_payment_provider_regions(),
            self.active_region,
        )

    def test_list_inactive_regions(self):
        self.assert_queryset_contains(
            selectors.list_inactive_payment_provider_regions(),
            self.pending_region,
            self.inactive_region,
            self.expired_region,
            self.future_region,
            self.other_provider_region,
        )

    def test_list_available_regions_requires_active_status_and_effective_period(
        self,
    ):
        self.assert_queryset_contains(
            selectors.list_available_payment_provider_regions(),
            self.active_region,
        )

    def test_list_unavailable_regions_excludes_available_regions(self):
        self.assert_queryset_contains(
            selectors.list_unavailable_payment_provider_regions(),
            self.pending_region,
            self.inactive_region,
            self.expired_region,
            self.future_region,
            self.other_provider_region,
        )

    def test_list_by_valid_status(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_status(
                PaymentProviderRegion.CoverageStatus.PENDING
            ),
            self.pending_region,
            self.future_region,
            self.other_provider_region,
        )

    def test_list_by_invalid_status_returns_empty_queryset(self):
        queryset = selectors.list_payment_provider_regions_by_status(
            "INVALID_STATUS"
        )

        self.assertFalse(queryset.exists())

    def test_list_by_valid_region_type(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_type(
                PaymentProviderRegion.RegionType.CONTINENT
            ),
            self.active_region,
        )

    def test_list_by_invalid_region_type_returns_empty_queryset(self):
        queryset = selectors.list_payment_provider_regions_by_type(
            "INVALID_TYPE"
        )

        self.assertFalse(queryset.exists())

    def test_list_regions_supporting_collections(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_supporting_collections(),
            self.active_region,
            self.pending_region,
        )

    def test_list_regions_supporting_payouts(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_supporting_payouts(),
            self.active_region,
            self.inactive_region,
        )

    def test_list_regions_supporting_refunds(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_supporting_refunds(),
            self.active_region,
            self.inactive_region,
        )

    def test_list_regions_supporting_cross_border(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_supporting_cross_border(),
            self.active_region,
        )

    def test_list_regions_effective_now_includes_unbounded_periods(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_effective_now(),
            self.active_region,
            self.pending_region,
            self.inactive_region,
            self.other_provider_region,
        )

    def test_list_regions_not_yet_effective(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_not_yet_effective(),
            self.future_region,
        )

    def test_list_expired_regions(self):
        self.assert_queryset_contains(
            selectors.list_expired_payment_provider_regions(),
            self.expired_region,
        )

    def test_list_regions_without_effective_period(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_without_effective_period(),
            self.active_region,
            self.pending_region,
            self.inactive_region,
            self.other_provider_region,
        )

    def test_list_by_operation_collections(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_operation(
                "collections"
            ),
            self.active_region,
            self.pending_region,
        )

    def test_list_by_operation_payouts(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_operation("payouts"),
            self.active_region,
            self.inactive_region,
        )

    def test_list_by_operation_refunds(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_operation("refunds"),
            self.active_region,
            self.inactive_region,
        )

    def test_list_by_operation_cross_border(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_operation(
                "cross_border"
            ),
            self.active_region,
        )

    def test_list_by_invalid_operation_returns_empty_queryset(self):
        queryset = selectors.list_payment_provider_regions_by_operation(
            "invalid"
        )

        self.assertFalse(queryset.exists())


class PaymentProviderRegionFilterSelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.active_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="WEST_AFRICA",
            region_name="West Africa",
            description="Coverage for western African countries.",
            region_type=PaymentProviderRegion.RegionType.GEOGRAPHIC_ZONE,
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=True,
            active=True,
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )
        self.pending_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="EAST_AFRICA",
            region_name="East Africa",
            description="Coverage for eastern African countries.",
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=False,
        )
        self.expired_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="SOUTH_AFRICA",
            region_name="Southern Africa",
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
            status=PaymentProviderRegion.CoverageStatus.INACTIVE,
            is_active=False,
            effective_from=timezone.now() - timedelta(days=10),
            effective_until=timezone.now() - timedelta(days=1),
        )

    def assert_only_region(self, queryset, region):
        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {region.pk},
        )

    def test_filter_by_provider(self):
        queryset = selectors.filter_payment_provider_regions(
            provider_id=self.provider.pk,
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.active_region.pk,
                self.pending_region.pk,
                self.expired_region.pk,
            },
        )

    def test_filter_by_region_code_is_case_insensitive(self):
        queryset = selectors.filter_payment_provider_regions(
            region_code="west_africa",
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_region_name_uses_partial_match(self):
        queryset = selectors.filter_payment_provider_regions(
            region_name="West",
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_region_type(self):
        queryset = selectors.filter_payment_provider_regions(
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.pending_region.pk, self.expired_region.pk},
        )

    def test_filter_by_invalid_region_type_returns_empty_queryset(self):
        queryset = selectors.filter_payment_provider_regions(
            region_type="INVALID",
        )

        self.assertFalse(queryset.exists())

    def test_filter_by_status(self):
        queryset = selectors.filter_payment_provider_regions(
            status=PaymentProviderRegion.CoverageStatus.PENDING,
        )

        self.assert_only_region(queryset, self.pending_region)

    def test_filter_by_invalid_status_returns_empty_queryset(self):
        queryset = selectors.filter_payment_provider_regions(
            status="INVALID",
        )

        self.assertFalse(queryset.exists())

    def test_filter_by_active_true(self):
        queryset = selectors.filter_payment_provider_regions(is_active=True)

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_active_false(self):
        queryset = selectors.filter_payment_provider_regions(is_active=False)

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.pending_region.pk, self.expired_region.pk},
        )

    def test_filter_by_collection_support(self):
        queryset = selectors.filter_payment_provider_regions(
            supports_collections=True,
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_payout_support(self):
        queryset = selectors.filter_payment_provider_regions(
            supports_payouts=True,
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.active_region.pk, self.pending_region.pk},
        )

    def test_filter_by_refund_support(self):
        queryset = selectors.filter_payment_provider_regions(
            supports_refunds=True,
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.pending_region.pk},
        )

    def test_filter_by_cross_border_support(self):
        queryset = selectors.filter_payment_provider_regions(
            supports_cross_border=True,
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_effective_now_true(self):
        queryset = selectors.filter_payment_provider_regions(
            effective_now=True,
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_effective_now_false_includes_expired_regions(self):
        queryset = selectors.filter_payment_provider_regions(
            effective_now=False,
        )

        self.assertIn(self.expired_region, queryset)

    def test_filter_by_search_matches_region_code(self):
        queryset = selectors.filter_payment_provider_regions(
            search="WEST_AFRICA",
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_search_matches_region_name(self):
        queryset = selectors.filter_payment_provider_regions(
            search="West Africa",
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_search_matches_description(self):
        queryset = selectors.filter_payment_provider_regions(
            search="western African",
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_by_search_matches_provider_name(self):
        queryset = selectors.filter_payment_provider_regions(
            search=self.provider.name,
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {
                self.active_region.pk,
                self.pending_region.pk,
                self.expired_region.pk,
            },
        )

    def test_filter_combines_multiple_conditions(self):
        queryset = selectors.filter_payment_provider_regions(
            provider_id=self.provider.pk,
            region_type=PaymentProviderRegion.RegionType.GEOGRAPHIC_ZONE,
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=True,
            supports_collections=True,
            supports_cross_border=True,
        )

        self.assert_only_region(queryset, self.active_region)

    def test_filter_accepts_custom_queryset(self):
        base_queryset = PaymentProviderRegion.objects.filter(
            provider=self.provider,
        )

        queryset = selectors.filter_payment_provider_regions(
            queryset=base_queryset,
            status=PaymentProviderRegion.CoverageStatus.PENDING,
        )

        self.assert_only_region(queryset, self.pending_region)

    def test_filter_returns_distinct_records(self):
        queryset = selectors.filter_payment_provider_regions(
            search="Africa",
        )

        self.assertEqual(
            queryset.count(),
            queryset.values("pk").distinct().count(),
        )

    def test_filter_with_empty_search_does_not_restrict_results(self):
        queryset = selectors.filter_payment_provider_regions(search="   ")

        self.assertEqual(
            queryset.count(),
            PaymentProviderRegion.objects.count(),
        )

    def test_filter_without_arguments_returns_all_regions(self):
        queryset = selectors.filter_payment_provider_regions()

        self.assertEqual(
            queryset.count(),
            PaymentProviderRegion.objects.count(),
        )


class PaymentProviderRegionSearchAndDisplaySelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="NORTH_AMERICA",
            region_name="North America",
            description="Coverage throughout North America.",
            display_order=20,
            metadata={
                "country_codes": ["US", "CA", "MX"],
                "currency_codes": ["USD", "CAD", "MXN"],
            },
        )
        self.second_region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="SOUTH_AMERICA",
            region_name="South America",
            display_order=5,
            metadata={
                "country_codes": ["BR", "AR"],
                "currency_codes": ["BRL", "ARS"],
            },
        )
        self.other_provider = PaymentProviderFactory()
        self.other_region = PaymentProviderRegionFactory(
            provider=self.other_provider,
            region_code="EUROPE",
            region_name="Europe",
            display_order=1,
            metadata={
                "country_codes": ["DE", "FR"],
                "currency_codes": ["EUR"],
            },
        )

    def assert_only_region(self, queryset, region):
        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {region.pk},
        )

    def test_search_matches_region_code(self):
        queryset = selectors.search_payment_provider_regions("NORTH")

        self.assert_only_region(queryset, self.region)

    def test_search_matches_region_name(self):
        queryset = selectors.search_payment_provider_regions("America")

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.region.pk, self.second_region.pk},
        )

    def test_search_matches_description(self):
        queryset = selectors.search_payment_provider_regions("throughout")

        self.assert_only_region(queryset, self.region)

    def test_search_matches_provider_name(self):
        queryset = selectors.search_payment_provider_regions(
            self.provider.name
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {self.region.pk, self.second_region.pk},
        )

    def test_search_strips_search_term(self):
        queryset = selectors.search_payment_provider_regions("  NORTH  ")

        self.assert_only_region(queryset, self.region)

    def test_search_returns_empty_queryset_for_blank_term(self):
        self.assertFalse(
            selectors.search_payment_provider_regions("").exists()
        )
        self.assertFalse(
            selectors.search_payment_provider_regions("   ").exists()
        )

    def test_list_by_display_order_orders_records(self):
        queryset = selectors.list_payment_provider_regions_by_display_order(
            self.provider.pk
        )

        self.assertEqual(
            list(queryset),
            [self.second_region, self.region],
        )

    def test_list_by_display_order_can_return_all_providers(self):
        queryset = selectors.list_payment_provider_regions_by_display_order()

        self.assertEqual(
            list(queryset),
            sorted(
                [self.region, self.second_region, self.other_region],
                key=lambda item: (item.display_order, item.region_name),
            ),
        )

    def test_get_display_order_returns_provider_regions_in_order(self):
        queryset = selectors.get_payment_provider_region_display_order(
            self.provider.pk
        )

        self.assertEqual(
            list(queryset),
            [self.second_region, self.region],
        )

    def test_get_display_order_returns_empty_for_missing_provider(self):
        queryset = selectors.get_payment_provider_region_display_order(None)

        self.assertFalse(queryset.exists())

    def test_list_by_country_code_is_case_insensitive_after_normalization(self):
        queryset = selectors.list_payment_provider_regions_by_country_code(
            "us"
        )

        self.assert_only_region(queryset, self.region)

    def test_list_by_country_code_strips_whitespace(self):
        queryset = selectors.list_payment_provider_regions_by_country_code(
            " CA "
        )

        self.assert_only_region(queryset, self.region)

    def test_list_by_country_code_returns_empty_for_unknown_code(self):
        queryset = selectors.list_payment_provider_regions_by_country_code(
            "ZZ"
        )

        self.assertFalse(queryset.exists())

    def test_list_by_country_code_returns_empty_for_blank_code(self):
        self.assertFalse(
            selectors.list_payment_provider_regions_by_country_code(
                ""
            ).exists()
        )
        self.assertFalse(
            selectors.list_payment_provider_regions_by_country_code(
                "   "
            ).exists()
        )

    def test_list_by_currency_code(self):
        queryset = selectors.list_payment_provider_regions_by_currency_code(
            "usd"
        )

        self.assert_only_region(queryset, self.region)

    def test_list_by_currency_code_strips_whitespace(self):
        queryset = selectors.list_payment_provider_regions_by_currency_code(
            " CAD "
        )

        self.assert_only_region(queryset, self.region)

    def test_list_by_currency_code_returns_empty_for_unknown_code(self):
        queryset = selectors.list_payment_provider_regions_by_currency_code(
            "XXX"
        )

        self.assertFalse(queryset.exists())

    def test_list_by_currency_code_returns_empty_for_blank_code(self):
        self.assertFalse(
            selectors.list_payment_provider_regions_by_currency_code(
                ""
            ).exists()
        )
        self.assertFalse(
            selectors.list_payment_provider_regions_by_currency_code(
                "   "
            ).exists()
        )

    def test_get_region_codes_returns_distinct_codes(self):
        codes = selectors.get_payment_provider_region_codes()

        self.assertCountEqual(
            codes,
            [
                self.region.region_code,
                self.second_region.region_code,
                self.other_region.region_code,
            ],
        )

    def test_get_region_codes_can_be_scoped_to_provider(self):
        codes = selectors.get_payment_provider_region_codes(
            self.provider.pk
        )

        self.assertCountEqual(
            codes,
            [
                self.region.region_code,
                self.second_region.region_code,
            ],
        )

    def test_get_region_names_returns_distinct_names(self):
        names = selectors.get_payment_provider_region_names()

        self.assertCountEqual(
            names,
            [
                self.region.region_name,
                self.second_region.region_name,
                self.other_region.region_name,
            ],
        )

    def test_get_region_names_can_be_scoped_to_provider(self):
        names = selectors.get_payment_provider_region_names(
            self.provider.pk
        )

        self.assertCountEqual(
            names,
            [
                self.region.region_name,
                self.second_region.region_name,
            ],
        )

    def test_get_region_types_returns_all_choice_values(self):
        self.assertEqual(
            selectors.get_payment_provider_region_types(),
            list(PaymentProviderRegion.RegionType.values),
        )

    def test_get_region_statuses_returns_all_choice_values(self):
        self.assertEqual(
            selectors.get_payment_provider_region_statuses(),
            list(PaymentProviderRegion.CoverageStatus.values),
        )


class PaymentProviderRegionAggregationSelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.other_provider = PaymentProviderFactory()

        self.active_region = PaymentProviderRegionFactory(
            provider=self.provider,
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=True,
            active=True,
            region_type=PaymentProviderRegion.RegionType.CONTINENT,
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )
        self.pending_region = PaymentProviderRegionFactory(
            provider=self.provider,
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=True,
            supports_cross_border=False,
        )
        self.other_provider_region = PaymentProviderRegionFactory(
            provider=self.other_provider,
            status=PaymentProviderRegion.CoverageStatus.SUSPENDED,
            is_active=False,
            region_type=PaymentProviderRegion.RegionType.TRADE_BLOC,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
        )

    def test_get_total_region_count(self):
        self.assertEqual(
            selectors.get_payment_provider_region_count(),
            3,
        )

    def test_get_total_region_count_by_provider(self):
        self.assertEqual(
            selectors.get_payment_provider_region_count(
                self.provider.pk
            ),
            2,
        )

    def test_get_count_by_status(self):
        counts = selectors.get_payment_provider_region_count_by_status()

        self.assertEqual(
            counts,
            {
                PaymentProviderRegion.CoverageStatus.ACTIVE: 1,
                PaymentProviderRegion.CoverageStatus.PENDING: 1,
                PaymentProviderRegion.CoverageStatus.SUSPENDED: 1,
            },
        )

    def test_get_count_by_status_can_be_scoped_to_provider(self):
        counts = selectors.get_payment_provider_region_count_by_status(
            self.provider.pk
        )

        self.assertEqual(
            counts,
            {
                PaymentProviderRegion.CoverageStatus.ACTIVE: 1,
                PaymentProviderRegion.CoverageStatus.PENDING: 1,
            },
        )

    def test_get_count_by_type(self):
        counts = selectors.get_payment_provider_region_count_by_type()

        self.assertEqual(
            counts,
            {
                PaymentProviderRegion.RegionType.CONTINENT: 1,
                PaymentProviderRegion.RegionType.SUBCONTINENT: 1,
                PaymentProviderRegion.RegionType.TRADE_BLOC: 1,
            },
        )

    def test_get_count_by_type_can_be_scoped_to_provider(self):
        counts = selectors.get_payment_provider_region_count_by_type(
            self.provider.pk
        )

        self.assertEqual(
            counts,
            {
                PaymentProviderRegion.RegionType.CONTINENT: 1,
                PaymentProviderRegion.RegionType.SUBCONTINENT: 1,
            },
        )

    def test_get_count_by_provider_returns_provider_aggregates(self):
        results = {
            item["provider_id"]: item["total"]
            for item in selectors.get_payment_provider_region_count_by_provider()
        }

        self.assertEqual(
            results,
            {
                self.provider.pk: 2,
                self.other_provider.pk: 1,
            },
        )

    def test_get_operation_counts(self):
        counts = selectors.get_payment_provider_region_operation_counts()

        self.assertEqual(
            counts,
            {
                "collections": 2,
                "payouts": 2,
                "refunds": 2,
                "cross_border": 2,
            },
        )

    def test_get_operation_counts_can_be_scoped_to_provider(self):
        counts = selectors.get_payment_provider_region_operation_counts(
            self.provider.pk
        )

        self.assertEqual(
            counts,
            {
                "collections": 2,
                "payouts": 1,
                "refunds": 1,
                "cross_border": 1,
            },
        )


class PaymentProviderRegionExistenceAndMetadataSelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.region = PaymentProviderRegionFactory(
            provider=self.provider,
            region_code="CENTRAL_ASIA",
            metadata={
                "country_codes": ["KZ", "UZ"],
                "currency_codes": ["KZT", "UZS"],
                "custom": {"source": "test"},
            },
        )

    def test_exists_returns_true_for_existing_region(self):
        self.assertTrue(
            selectors.payment_provider_region_exists(
                self.provider.pk,
                "CENTRAL_ASIA",
            )
        )

    def test_exists_is_case_insensitive(self):
        self.assertTrue(
            selectors.payment_provider_region_exists(
                self.provider.pk,
                "central_asia",
            )
        )

    def test_exists_returns_false_for_unknown_region(self):
        self.assertFalse(
            selectors.payment_provider_region_exists(
                self.provider.pk,
                "UNKNOWN",
            )
        )

    def test_exists_returns_false_for_missing_provider(self):
        self.assertFalse(
            selectors.payment_provider_region_exists(
                None,
                "CENTRAL_ASIA",
            )
        )

    def test_exists_returns_false_for_blank_code(self):
        self.assertFalse(
            selectors.payment_provider_region_exists(
                self.provider.pk,
                "",
            )
        )

    def test_is_available_returns_false_for_pending_region(self):
        self.assertFalse(
            selectors.payment_provider_region_is_available(
                self.provider.pk,
                self.region.region_code,
            )
        )

    def test_is_available_returns_true_for_available_region(self):
        region = PaymentProviderRegionFactory(
            provider=self.provider,
            active=True,
            region_code="AVAILABLE_REGION",
        )

        self.assertTrue(
            selectors.payment_provider_region_is_available(
                self.provider.pk,
                region.region_code,
            )
        )

    def test_is_available_returns_false_for_expired_region(self):
        region = PaymentProviderRegionFactory(
            provider=self.provider,
            status=PaymentProviderRegion.CoverageStatus.INACTIVE,
            is_active=False,
            region_code="EXPIRED_REGION",
            effective_from=timezone.now() - timedelta(days=10),
            effective_until=timezone.now() - timedelta(days=1),
        )

        self.assertFalse(
            selectors.payment_provider_region_is_available(
                self.provider.pk,
                region.region_code,
            )
        )

    def test_is_available_returns_false_for_missing_arguments(self):
        self.assertFalse(
            selectors.payment_provider_region_is_available(
                None,
                "CENTRAL_ASIA",
            )
        )
        self.assertFalse(
            selectors.payment_provider_region_is_available(
                self.provider.pk,
                "",
            )
        )

    def test_get_metadata_returns_region_metadata(self):
        metadata = selectors.get_payment_provider_region_metadata(
            self.region.pk
        )

        self.assertEqual(metadata, self.region.metadata)

    def test_get_metadata_returns_empty_dictionary_for_unknown_id(self):
        metadata = selectors.get_payment_provider_region_metadata(
            "00000000-0000-0000-0000-000000000000"
        )

        self.assertEqual(metadata, {})

    def test_get_metadata_returns_empty_dictionary_for_missing_id(self):
        self.assertEqual(
            selectors.get_payment_provider_region_metadata(None),
            {},
        )

    def test_get_effective_period_returns_boundaries(self):
        start = timezone.now()
        end = start + timedelta(days=30)

        self.region.effective_from = start
        self.region.effective_until = end
        self.region.save()

        result = selectors.get_payment_provider_region_effective_period(
            self.region.pk
        )

        self.assertEqual(
            result,
            {
                "effective_from": self.region.effective_from,
                "effective_until": self.region.effective_until,
            },
        )

    def test_get_effective_period_returns_none_for_unknown_id(self):
        result = selectors.get_payment_provider_region_effective_period(
            "00000000-0000-0000-0000-000000000000"
        )

        self.assertIsNone(result)

    def test_get_effective_period_returns_none_for_missing_id(self):
        self.assertIsNone(
            selectors.get_payment_provider_region_effective_period(None)
        )


class PaymentProviderRegionDateRangeSelectorTestCase(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.other_provider = PaymentProviderFactory()

        now = timezone.now()

        self.region = PaymentProviderRegionFactory(
            provider=self.provider,
            effective_from=now - timedelta(days=10),
            effective_until=now + timedelta(days=10),
        )
        self.other_region = PaymentProviderRegionFactory(
            provider=self.other_provider,
            effective_from=now - timedelta(days=5),
            effective_until=now + timedelta(days=5),
        )
        self.no_start_region = PaymentProviderRegionFactory(
            provider=self.provider,
            effective_from=None,
            effective_until=now + timedelta(days=15),
        )
        self.no_expiration_region = PaymentProviderRegionFactory(
            provider=self.provider,
            effective_from=now - timedelta(days=15),
            effective_until=None,
        )
        self.no_period_region = PaymentProviderRegionFactory(
            provider=self.provider,
            effective_from=None,
            effective_until=None,
        )

    def assert_queryset_contains(self, queryset, *regions):
        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {region.pk for region in regions},
        )

    def test_list_regions_with_effective_start(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_with_effective_start(),
            self.region,
            self.other_region,
            self.no_expiration_region,
        )

    def test_list_regions_with_effective_start_can_be_provider_scoped(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_with_effective_start(
                self.provider.pk
            ),
            self.region,
            self.no_expiration_region,
        )

    def test_list_regions_with_expiration(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_with_expiration(),
            self.region,
            self.other_region,
            self.no_start_region,
        )

    def test_list_regions_with_expiration_can_be_provider_scoped(self):
        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_with_expiration(
                self.provider.pk
            ),
            self.region,
            self.no_start_region,
        )

    def test_list_by_effective_expiration_range(self):
        now = timezone.now()

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_effective_expiration_range(
                now + timedelta(days=4),
                now + timedelta(days=11),
            ),
            self.region,
            self.other_region,
        )

    def test_list_by_effective_expiration_range_can_be_provider_scoped(self):
        now = timezone.now()

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_effective_expiration_range(
                now + timedelta(days=4),
                now + timedelta(days=11),
                provider_id=self.provider.pk,
            ),
            self.region,
        )

    def test_list_by_effective_expiration_range_returns_empty_for_missing_bounds(
        self,
    ):
        self.assertFalse(
            selectors.list_payment_provider_regions_by_effective_expiration_range(
                None,
                timezone.now(),
            ).exists()
        )

    def test_list_by_effective_expiration_range_returns_empty_for_reversed_bounds(
        self,
    ):
        now = timezone.now()

        self.assertFalse(
            selectors.list_payment_provider_regions_by_effective_expiration_range(
                now + timedelta(days=1),
                now,
            ).exists()
        )

    def test_list_by_created_range_includes_records_in_range(self):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_created_range(
                start,
                end,
            ),
            self.region,
            self.other_region,
            self.no_start_region,
            self.no_expiration_region,
            self.no_period_region,
        )

    def test_list_by_created_range_can_be_provider_scoped(self):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_created_range(
                start,
                end,
                provider_id=self.provider.pk,
            ),
            self.region,
            self.no_start_region,
            self.no_expiration_region,
            self.no_period_region,
        )

    def test_list_by_created_range_returns_empty_for_missing_bounds(self):
        self.assertFalse(
            selectors.list_payment_provider_regions_by_created_range(
                None,
                timezone.now(),
            ).exists()
        )

    def test_list_by_created_range_returns_empty_for_reversed_bounds(self):
        now = timezone.now()

        self.assertFalse(
            selectors.list_payment_provider_regions_by_created_range(
                now + timedelta(minutes=1),
                now,
            ).exists()
        )

    def test_list_by_updated_range_includes_records_in_range(self):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_updated_range(
                start,
                end,
            ),
            self.region,
            self.other_region,
            self.no_start_region,
            self.no_expiration_region,
            self.no_period_region,
        )

    def test_list_by_updated_range_can_be_provider_scoped(self):
        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        self.assert_queryset_contains(
            selectors.list_payment_provider_regions_by_updated_range(
                start,
                end,
                provider_id=self.provider.pk,
            ),
            self.region,
            self.no_start_region,
            self.no_expiration_region,
            self.no_period_region,
        )

    def test_list_by_updated_range_returns_empty_for_missing_bounds(self):
        self.assertFalse(
            selectors.list_payment_provider_regions_by_updated_range(
                None,
                timezone.now(),
            ).exists()
        )

    def test_list_by_updated_range_returns_empty_for_reversed_bounds(self):
        now = timezone.now()

        self.assertFalse(
            selectors.list_payment_provider_regions_by_updated_range(
                now + timedelta(minutes=1),
                now,
            ).exists()
        )