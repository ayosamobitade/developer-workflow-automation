from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics import (
    PaymentLinkAnalytics,
)
from core.finance.payment_links.selectors.analytics.payment_link_analytics_selector import (
    PaymentLinkAnalyticsSelector,
)
from core.finance.payment_links.tests.factories.payment_link_analytics_factory import (
    PaymentLinkAnalyticsFactory,
)


class PaymentLinkAnalyticsSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization_id = uuid4()
        cls.other_organization_id = uuid4()
        cls.context_id = uuid4()
        cls.other_context_id = uuid4()

        cls.analytics_one = PaymentLinkAnalyticsFactory(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            total_views=100,
            unique_views=75,
            total_clicks=30,
            total_checkout_starts=20,
            total_checkout_completions=15,
            total_payment_attempts=12,
            total_successful_payments=10,
            total_failed_payments=2,
            total_unique_visitors=75,
            total_sessions=90,
            total_amount=Decimal("15000.0000"),
            currency="NGN",
        )

        cls.analytics_two = PaymentLinkAnalyticsFactory(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            total_views=50,
            unique_views=40,
            total_clicks=10,
            total_checkout_starts=8,
            total_checkout_completions=6,
            total_payment_attempts=5,
            total_successful_payments=4,
            total_failed_payments=1,
            total_unique_visitors=40,
            total_sessions=45,
            total_amount=Decimal("8000.0000"),
            currency="NGN",
        )

        cls.analytics_three = PaymentLinkAnalyticsFactory(
            organization_id=cls.organization_id,
            context_id=cls.other_context_id,
            total_views=200,
            total_unique_visitors=150,
            total_payment_attempts=20,
            total_successful_payments=18,
            total_amount=Decimal("500.0000"),
            currency="USD",
        )

        cls.analytics_inactive = PaymentLinkAnalyticsFactory(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            total_amount=Decimal("0"),
            currency="",
            total_views=0,
            total_clicks=0,
            total_shares=0,
            total_copies=0,
            total_redirects=0,
            total_checkout_starts=0,
            total_checkout_completions=0,
            total_payment_attempts=0,
            total_successful_payments=0,
            total_failed_payments=0,
            total_cancelled_payments=0,
            total_downloads=0,
            last_event_at=None,
            last_aggregated_at=None,
        )

        cls.analytics_other_organization = PaymentLinkAnalyticsFactory(
            organization_id=cls.other_organization_id,
            context_id=cls.context_id,
            total_views=500,
            total_amount=Decimal("50000.0000"),
            currency="NGN",
        )

    def create_analytics(self, **kwargs):
        defaults = {
            "organization_id": self.organization_id,
            "context_id": self.context_id,
            "total_views": 0,
            "total_clicks": 0,
            "total_shares": 0,
            "total_copies": 0,
            "total_redirects": 0,
            "total_checkout_starts": 0,
            "total_checkout_completions": 0,
            "total_payment_attempts": 0,
            "total_successful_payments": 0,
            "total_failed_payments": 0,
            "total_cancelled_payments": 0,
            "total_downloads": 0,
            "total_unique_visitors": 0,
            "total_sessions": 0,
            "total_amount": Decimal("0"),
            "currency": "",
            "last_event_at": None,
            "last_payment_at": None,
            "last_aggregated_at": None,
        }
        defaults.update(kwargs)
        return PaymentLinkAnalyticsFactory(**defaults)

    def ids(self, queryset):
        return set(queryset.values_list("pk", flat=True))

    def test_base_queryset_returns_all_analytics(self):
        queryset = PaymentLinkAnalyticsSelector.base_queryset()

        self.assertEqual(
            queryset.count(),
            PaymentLinkAnalytics.objects.count(),
        )

    def test_base_queryset_selects_payment_link_by_default(self):
        queryset = PaymentLinkAnalyticsSelector.base_queryset()

        self.assertIn(
            "payment_link",
            queryset.query.select_related,
        )

    def test_base_queryset_can_disable_relation_optimization(self):
        queryset = PaymentLinkAnalyticsSelector.base_queryset(
            optimize=False,
        )

        self.assertFalse(queryset.query.select_related)

    def test_get_by_id_returns_matching_analytics(self):
        result = PaymentLinkAnalyticsSelector.get_by_id(
            self.analytics_one.pk,
        )

        self.assertEqual(result, self.analytics_one)

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = PaymentLinkAnalyticsSelector.get_by_id(uuid4())

        self.assertIsNone(result)

    def test_get_by_id_filters_by_organization(self):
        result = PaymentLinkAnalyticsSelector.get_by_id(
            self.analytics_one.pk,
            organization_id=self.other_organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_id_filters_by_context(self):
        result = PaymentLinkAnalyticsSelector.get_by_id(
            self.analytics_one.pk,
            context_id=self.other_context_id,
        )

        self.assertIsNone(result)

    def test_get_by_id_returns_record_when_all_scope_filters_match(self):
        result = PaymentLinkAnalyticsSelector.get_by_id(
            self.analytics_one.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(result, self.analytics_one)

    def test_get_by_payment_link_returns_matching_analytics(self):
        result = PaymentLinkAnalyticsSelector.get_by_payment_link(
            self.analytics_one.payment_link_id,
        )

        self.assertEqual(result, self.analytics_one)

    def test_get_by_payment_link_returns_none_when_not_found(self):
        result = PaymentLinkAnalyticsSelector.get_by_payment_link(uuid4())

        self.assertIsNone(result)

    def test_get_by_payment_link_filters_by_organization(self):
        result = PaymentLinkAnalyticsSelector.get_by_payment_link(
            self.analytics_one.payment_link_id,
            organization_id=self.other_organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_payment_link_filters_by_context(self):
        result = PaymentLinkAnalyticsSelector.get_by_payment_link(
            self.analytics_one.payment_link_id,
            context_id=self.other_context_id,
        )

        self.assertIsNone(result)

    def test_get_for_payment_links_filters_by_organization_and_link_ids(self):
        queryset = PaymentLinkAnalyticsSelector.get_for_payment_links(
            [
                self.analytics_one.payment_link_id,
                self.analytics_two.payment_link_id,
                self.analytics_other_organization.payment_link_id,
            ],
            organization_id=self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_get_for_payment_links_filters_by_context(self):
        queryset = PaymentLinkAnalyticsSelector.get_for_payment_links(
            [
                self.analytics_one.payment_link_id,
                self.analytics_three.payment_link_id,
            ],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_for_payment_links_returns_empty_queryset_for_empty_ids(self):
        queryset = PaymentLinkAnalyticsSelector.get_for_payment_links(
            [],
            organization_id=self.organization_id,
        )

        self.assertEqual(queryset.count(), 0)

    def test_get_by_organization_returns_only_organization_records(self):
        queryset = PaymentLinkAnalyticsSelector.get_by_organization(
            self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_three.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_by_organization_can_filter_by_context(self):
        queryset = PaymentLinkAnalyticsSelector.get_by_organization(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_by_organization_can_disable_relation_optimization(self):
        queryset = PaymentLinkAnalyticsSelector.get_by_organization(
            self.organization_id,
            optimize=False,
        )

        self.assertFalse(queryset.query.select_related)

    def test_get_by_context_delegates_to_organization_and_context_filtering(self):
        queryset = PaymentLinkAnalyticsSelector.get_by_context(
            self.organization_id,
            self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_all_returns_all_records_when_unfiltered(self):
        queryset = PaymentLinkAnalyticsSelector.get_all()

        self.assertEqual(
            queryset.count(),
            PaymentLinkAnalytics.objects.count(),
        )

    def test_get_all_supports_organization_and_context_filters(self):
        queryset = PaymentLinkAnalyticsSelector.get_all(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_all_can_disable_relation_optimization(self):
        queryset = PaymentLinkAnalyticsSelector.get_all(
            optimize=False,
        )

        self.assertFalse(queryset.query.select_related)

    def test_get_all_uses_default_ordering(self):
        queryset = PaymentLinkAnalyticsSelector.get_all(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            queryset.query.order_by,
            PaymentLinkAnalyticsSelector.DEFAULT_ORDERING,
        )

    def test_filter_analytics_filters_by_payment_link_ids(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            payment_link_ids=[
                self.analytics_one.payment_link_id,
                self.analytics_three.payment_link_id,
            ],
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_three.pk,
            },
        )

    def test_filter_analytics_normalizes_currency(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            currency=" ngn ",
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_filter_analytics_filters_records_with_activity(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            has_activity=True,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_three.pk,
            },
        )

    def test_filter_analytics_filters_records_without_activity(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            has_activity=False,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_inactive.pk},
        )

    def test_filter_analytics_filters_monetary_activity(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            has_monetary_activity=True,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_three.pk,
            },
        )

    def test_filter_analytics_filters_records_without_monetary_activity(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            has_monetary_activity=False,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_inactive.pk},
        )

    def test_filter_analytics_filters_stale_records(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            is_stale=True,
        )

        self.assertIn(self.analytics_inactive.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_one.pk, self.ids(queryset))

    def test_filter_analytics_filters_non_stale_records(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            is_stale=False,
        )

        self.assertNotIn(self.analytics_inactive.pk, self.ids(queryset))

    def test_filter_analytics_supports_event_timestamp_ranges(self):
        now = timezone.now()
        earlier = now - timedelta(days=2)
        later = now + timedelta(days=2)

        self.analytics_one.last_event_at = now
        self.analytics_one.first_event_at = now - timedelta(days=5)
        self.analytics_one.save(
            update_fields=["last_event_at", "first_event_at"],
        )

        self.analytics_two.last_event_at = now - timedelta(days=5)
        self.analytics_two.first_event_at = now - timedelta(days=7)
        self.analytics_two.save(
            update_fields=["last_event_at", "first_event_at"],
        )

        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            last_event_from=earlier,
            last_event_to=later,
        )

        self.assertIn(self.analytics_one.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_two.pk, self.ids(queryset))

    def test_filter_analytics_supports_first_event_timestamp_ranges(self):
        now = timezone.now()
        self.analytics_one.first_event_at = now
        self.analytics_one.last_event_at = now + timedelta(hours=1)
        self.analytics_one.save(
            update_fields=["first_event_at", "last_event_at"],
        )

        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            first_event_from=now - timedelta(minutes=1),
            first_event_to=now + timedelta(minutes=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_filter_analytics_supports_last_payment_timestamp_ranges(self):
        now = timezone.now()
        self.analytics_one.last_payment_at = now
        self.analytics_one.last_event_at = now + timedelta(minutes=1)
        self.analytics_one.save(
            update_fields=["last_payment_at", "last_event_at"],
        )

        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            last_payment_from=now - timedelta(minutes=1),
            last_payment_to=now + timedelta(minutes=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_filter_analytics_supports_aggregation_timestamp_ranges(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            aggregated_from=now - timedelta(minutes=1),
            aggregated_to=now + timedelta(minutes=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_filter_analytics_supports_minimum_views(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            minimum_views=100,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_three.pk,
            },
        )

    def test_filter_analytics_supports_minimum_unique_visitors(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            minimum_unique_visitors=75,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_three.pk,
            },
        )

    def test_filter_analytics_supports_minimum_amount(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            organization_id=self.organization_id,
            minimum_amount=Decimal("10000"),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_filter_analytics_can_disable_relation_optimization(self):
        queryset = PaymentLinkAnalyticsSelector.filter_analytics(
            optimize=False,
        )

        self.assertFalse(queryset.query.select_related)

    def test_get_active_analytics_returns_records_with_activity(self):
        queryset = PaymentLinkAnalyticsSelector.get_active_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_get_inactive_analytics_returns_records_without_activity(self):
        queryset = PaymentLinkAnalyticsSelector.get_inactive_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_inactive.pk},
        )

    def test_get_with_monetary_activity_filters_by_currency(self):
        queryset = PaymentLinkAnalyticsSelector.get_with_monetary_activity(
            self.organization_id,
            context_id=self.context_id,
            currency="ngn",
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_get_stale_analytics_returns_never_aggregated_records(self):
        queryset = PaymentLinkAnalyticsSelector.get_stale_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics_inactive.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_one.pk, self.ids(queryset))

    def test_get_recently_aggregated_excludes_never_aggregated_records(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recently_aggregated(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk, self.analytics_two.pk},
        )
        self.assertNotIn(self.analytics_inactive.pk, self.ids(queryset))

    def test_get_recently_aggregated_supports_since_filter(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        self.analytics_two.last_aggregated_at = now - timedelta(days=5)
        self.analytics_two.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recently_aggregated(
            self.organization_id,
            context_id=self.context_id,
            since=now - timedelta(days=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_recently_aggregated_orders_by_aggregation_time(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        self.analytics_two.last_aggregated_at = now
        self.analytics_two.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recently_aggregated(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            queryset.first(),
            self.analytics_two,
        )

    def test_get_never_aggregated_returns_records_without_aggregation_time(self):
        queryset = PaymentLinkAnalyticsSelector.get_never_aggregated(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_inactive.pk},
        )

    def test_get_recent_activity_excludes_records_without_event_timestamp(self):
        now = timezone.now()
        self.analytics_one.last_event_at = now
        self.analytics_one.save(update_fields=["last_event_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recent_activity(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics_one.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_inactive.pk, self.ids(queryset))

    def test_get_recent_activity_supports_since_filter(self):
        now = timezone.now()
        self.analytics_one.last_event_at = now
        self.analytics_one.save(update_fields=["last_event_at"])

        self.analytics_two.last_event_at = now - timedelta(days=5)
        self.analytics_two.save(update_fields=["last_event_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recent_activity(
            self.organization_id,
            context_id=self.context_id,
            since=now - timedelta(days=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_recent_activity_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_recent_activity(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_recent_activity_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_recent_activity(
                self.organization_id,
                limit=-1,
            )

    def test_get_recent_payments_excludes_records_without_payment_timestamp(self):
        now = timezone.now()
        self.analytics_one.last_payment_at = now
        self.analytics_one.save(update_fields=["last_payment_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recent_payments(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics_one.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_inactive.pk, self.ids(queryset))

    def test_get_recent_payments_supports_since_filter(self):
        now = timezone.now()
        self.analytics_one.last_payment_at = now
        self.analytics_one.save(update_fields=["last_payment_at"])

        self.analytics_two.last_payment_at = now - timedelta(days=5)
        self.analytics_two.save(update_fields=["last_payment_at"])

        queryset = PaymentLinkAnalyticsSelector.get_recent_payments(
            self.organization_id,
            context_id=self.context_id,
            since=now - timedelta(days=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_recent_payments_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_recent_payments(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_recent_payments_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_recent_payments(
                self.organization_id,
                limit=-1,
            )

    def test_get_top_by_metric_orders_by_requested_metric(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_metric(
            self.organization_id,
            "total_views",
            context_id=self.context_id,
        )

        self.assertEqual(
            list(queryset),
            [
                self.analytics_one,
                self.analytics_two,
                self.analytics_inactive,
            ],
        )

    def test_get_top_by_metric_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_metric(
            self.organization_id,
            "total_views",
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)
        self.assertEqual(queryset.first(), self.analytics_one)

    def test_get_top_by_metric_returns_empty_queryset_for_zero_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_metric(
            self.organization_id,
            "total_views",
            limit=0,
        )

        self.assertEqual(queryset.count(), 0)

    def test_get_top_by_metric_rejects_unsupported_metric(self):
        with self.assertRaisesMessage(
            ValueError,
            "Unsupported analytics metric: unsupported_metric",
        ):
            PaymentLinkAnalyticsSelector.get_top_by_metric(
                self.organization_id,
                "unsupported_metric",
            )

    def test_get_top_by_metric_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_top_by_metric(
                self.organization_id,
                "total_views",
                limit=-1,
            )

    def test_get_top_by_views_uses_total_views_metric(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_views(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.first(), self.analytics_one)

    def test_get_top_by_unique_visitors_uses_unique_visitor_metric(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_unique_visitors(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.first(), self.analytics_one)

    def test_get_top_by_successful_payments_uses_success_metric(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_successful_payments(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.first(), self.analytics_one)

    def test_get_top_by_revenue_returns_positive_revenue_records(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_revenue(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_three.pk,
            },
        )

    def test_get_top_by_revenue_filters_by_currency(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_revenue(
            self.organization_id,
            currency="ngn",
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_get_top_by_revenue_orders_by_amount(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_revenue(
            self.organization_id,
            currency="NGN",
        )

        self.assertEqual(
            queryset.first(),
            self.analytics_one,
        )

    def test_get_top_by_revenue_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_top_by_revenue(
            self.organization_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_top_by_revenue_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_top_by_revenue(
                self.organization_id,
                limit=-1,
            )

    def test_get_by_aggregation_version_filters_by_version(self):
        self.analytics_one.aggregation_version = 2
        self.analytics_one.save(update_fields=["aggregation_version"])

        queryset = PaymentLinkAnalyticsSelector.get_by_aggregation_version(
            self.organization_id,
            2,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_outdated_aggregation_versions_returns_older_versions(self):
        self.analytics_one.aggregation_version = 3
        self.analytics_one.save(update_fields=["aggregation_version"])

        self.analytics_two.aggregation_version = 1
        self.analytics_two.save(update_fields=["aggregation_version"])

        queryset = (
            PaymentLinkAnalyticsSelector.get_outdated_aggregation_versions(
                self.organization_id,
                2,
                context_id=self.context_id,
            )
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_aggregation_candidates_filters_by_stale_time(self):
        now = timezone.now()
        stale_before = now - timedelta(hours=1)

        self.analytics_one.last_aggregated_at = now
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        self.analytics_two.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_two.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_aggregation_candidates(
            self.organization_id,
            context_id=self.context_id,
            stale_before=stale_before,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_aggregation_candidates_filters_by_current_version(self):
        self.analytics_one.aggregation_version = 2
        self.analytics_one.save(update_fields=["aggregation_version"])

        queryset = PaymentLinkAnalyticsSelector.get_aggregation_candidates(
            self.organization_id,
            context_id=self.context_id,
            current_version=2,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_aggregation_candidates_combines_staleness_and_version_filters(self):
        now = timezone.now()
        stale_before = now - timedelta(hours=1)

        self.analytics_one.last_aggregated_at = now
        self.analytics_one.aggregation_version = 1
        self.analytics_one.save(
            update_fields=["last_aggregated_at", "aggregation_version"],
        )

        self.analytics_two.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_two.aggregation_version = 1
        self.analytics_two.save(
            update_fields=["last_aggregated_at", "aggregation_version"],
        )

        self.analytics_inactive.aggregation_version = 2
        self.analytics_inactive.save(update_fields=["aggregation_version"])

        queryset = PaymentLinkAnalyticsSelector.get_aggregation_candidates(
            self.organization_id,
            context_id=self.context_id,
            stale_before=stale_before,
            current_version=2,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_two.pk},
        )

    def test_get_aggregation_candidates_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_aggregation_candidates(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_aggregation_candidates_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_aggregation_candidates(
                self.organization_id,
                limit=-1,
            )

    def test_get_unaggregated_or_stale_returns_never_aggregated_records(self):
        now = timezone.now()

        queryset = PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
            self.organization_id,
            context_id=self.context_id,
            now=now,
        )

        self.assertIn(self.analytics_inactive.pk, self.ids(queryset))

    def test_get_unaggregated_or_stale_includes_old_aggregations(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        self.analytics_two.last_aggregated_at = now
        self.analytics_two.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
            self.organization_id,
            context_id=self.context_id,
            stale_after_seconds=3600,
            now=now,
        )

        self.assertIn(self.analytics_one.pk, self.ids(queryset))
        self.assertIn(self.analytics_inactive.pk, self.ids(queryset))
        self.assertNotIn(self.analytics_two.pk, self.ids(queryset))

    def test_get_unaggregated_or_stale_supports_zero_stale_interval(self):
        now = timezone.now()
        self.analytics_one.last_aggregated_at = now - timedelta(seconds=1)
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
            self.organization_id,
            context_id=self.context_id,
            stale_after_seconds=0,
            now=now,
        )

        self.assertIn(self.analytics_one.pk, self.ids(queryset))

    def test_get_unaggregated_or_stale_rejects_negative_stale_interval(self):
        with self.assertRaisesMessage(
            ValueError,
            "Stale interval cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
                self.organization_id,
                stale_after_seconds=-1,
            )

    def test_get_unaggregated_or_stale_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_unaggregated_or_stale_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_unaggregated_or_stale(
                self.organization_id,
                limit=-1,
            )

    def test_get_payment_links_with_analytics_loads_payment_link_relation(self):
        queryset = (
            PaymentLinkAnalyticsSelector.get_payment_links_with_analytics(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertIn(
            "payment_link",
            queryset.query.select_related,
        )

    def test_get_payment_links_with_analytics_filters_by_scope(self):
        queryset = (
            PaymentLinkAnalyticsSelector.get_payment_links_with_analytics(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_summary_values_returns_values_queryset(self):
        queryset = PaymentLinkAnalyticsSelector.get_summary_values(
            self.organization_id,
            context_id=self.context_id,
        )

        result = queryset.get(pk=self.analytics_one.pk)

        self.assertIsInstance(result, dict)
        self.assertEqual(
            result["payment_link_id"],
            self.analytics_one.payment_link_id,
        )
        self.assertEqual(result["total_views"], 100)
        self.assertEqual(result["currency"], "NGN")

    def test_get_summary_values_excludes_unrequested_fields(self):
        queryset = PaymentLinkAnalyticsSelector.get_summary_values(
            self.organization_id,
            context_id=self.context_id,
        )

        result = queryset.get(pk=self.analytics_one.pk)

        self.assertNotIn("metadata", result)
        self.assertNotIn("organization_id", result)
        self.assertNotIn("payment_link", result)

    def test_get_summary_values_filters_by_organization_and_context(self):
        queryset = PaymentLinkAnalyticsSelector.get_summary_values(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            {row["payment_link_id"] for row in queryset},
            {
                self.analytics_one.payment_link_id,
                self.analytics_two.payment_link_id,
                self.analytics_inactive.payment_link_id,
            },
        )

    def test_get_analytics_for_reporting_applies_currency_and_date_filters(self):
        now = timezone.now()
        self.analytics_one.last_event_at = now
        self.analytics_one.save(update_fields=["last_event_at"])

        self.analytics_two.last_event_at = now - timedelta(days=5)
        self.analytics_two.save(update_fields=["last_event_at"])

        queryset = PaymentLinkAnalyticsSelector.get_analytics_for_reporting(
            self.organization_id,
            context_id=self.context_id,
            currency="ngn",
            last_event_from=now - timedelta(days=1),
            last_event_to=now + timedelta(days=1),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_one.pk},
        )

    def test_get_currency_totals_groups_amounts_by_currency(self):
        queryset = PaymentLinkAnalyticsSelector.get_currency_totals(
            self.organization_id,
        )

        totals = {
            row["currency"]: row["total_amount"]
            for row in queryset
        }

        self.assertEqual(
            totals["NGN"],
            Decimal("73000"),
        )
        self.assertEqual(
            totals["USD"],
            Decimal("500"),
        )

    def test_get_currency_totals_supports_context_filter(self):
        queryset = PaymentLinkAnalyticsSelector.get_currency_totals(
            self.organization_id,
            context_id=self.context_id,
        )

        totals = {
            row["currency"]: row["total_amount"]
            for row in queryset
        }

        self.assertEqual(
            totals,
            {"NGN": Decimal("23000")},
        )

    def test_get_aggregate_totals_sums_all_counters_and_amounts(self):
        totals = PaymentLinkAnalyticsSelector.get_aggregate_totals(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(totals["total_views"], 150)
        self.assertEqual(totals["unique_views"], 115)
        self.assertEqual(totals["total_clicks"], 40)
        self.assertEqual(totals["total_checkout_starts"], 28)
        self.assertEqual(totals["total_checkout_completions"], 21)
        self.assertEqual(totals["total_payment_attempts"], 17)
        self.assertEqual(totals["total_successful_payments"], 14)
        self.assertEqual(totals["total_failed_payments"], 3)
        self.assertEqual(
            totals["total_amount"],
            Decimal("23000"),
        )

    def test_get_aggregate_totals_returns_zero_values_for_empty_scope(self):
        totals = PaymentLinkAnalyticsSelector.get_aggregate_totals(
            uuid4(),
        )

        self.assertEqual(totals["total_views"], 0)
        self.assertEqual(totals["total_amount"], Decimal("0"))
        self.assertEqual(totals["total_event_duration_ms"], 0)

    def test_get_aggregate_totals_does_not_mix_contexts(self):
        totals = PaymentLinkAnalyticsSelector.get_aggregate_totals(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            totals["total_amount"],
            Decimal("23000"),
        )

    def test_get_count_returns_organization_record_count(self):
        count = PaymentLinkAnalyticsSelector.get_count(
            self.organization_id,
        )

        self.assertEqual(count, 4)

    def test_get_count_supports_context_filter(self):
        count = PaymentLinkAnalyticsSelector.get_count(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(count, 3)

    def test_get_count_with_activity_returns_active_record_count(self):
        count = PaymentLinkAnalyticsSelector.get_count_with_activity(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(count, 2)

    def test_get_count_stale_returns_never_aggregated_record_count(self):
        count = PaymentLinkAnalyticsSelector.get_count_stale(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(count, 1)

    def test_exists_for_payment_link_returns_true_for_existing_record(self):
        result = PaymentLinkAnalyticsSelector.exists_for_payment_link(
            self.analytics_one.payment_link_id,
        )

        self.assertTrue(result)

    def test_exists_for_payment_link_returns_false_for_unknown_link(self):
        result = PaymentLinkAnalyticsSelector.exists_for_payment_link(
            uuid4(),
        )

        self.assertFalse(result)

    def test_exists_for_payment_link_can_filter_by_organization(self):
        result = PaymentLinkAnalyticsSelector.exists_for_payment_link(
            self.analytics_one.payment_link_id,
            organization_id=self.other_organization_id,
        )

        self.assertFalse(result)

    def test_get_queryset_for_export_returns_organization_records(self):
        queryset = PaymentLinkAnalyticsSelector.get_queryset_for_export(
            self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_three.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_queryset_for_export_filters_by_context(self):
        queryset = PaymentLinkAnalyticsSelector.get_queryset_for_export(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_queryset_for_export_normalizes_currency(self):
        queryset = PaymentLinkAnalyticsSelector.get_queryset_for_export(
            self.organization_id,
            currency="ngn",
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_one.pk,
                self.analytics_two.pk,
            },
        )

    def test_get_queryset_for_export_orders_by_last_event(self):
        now = timezone.now()
        self.analytics_one.last_event_at = now - timedelta(hours=2)
        self.analytics_one.save(update_fields=["last_event_at"])

        self.analytics_two.last_event_at = now
        self.analytics_two.save(update_fields=["last_event_at"])

        queryset = PaymentLinkAnalyticsSelector.get_queryset_for_export(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(queryset.first(), self.analytics_two)

    def test_get_for_reaggregation_filters_by_current_version(self):
        self.analytics_one.aggregation_version = 2
        self.analytics_one.save(update_fields=["aggregation_version"])

        queryset = PaymentLinkAnalyticsSelector.get_for_reaggregation(
            self.organization_id,
            context_id=self.context_id,
            current_version=2,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_for_reaggregation_filters_by_stale_time(self):
        now = timezone.now()
        stale_before = now - timedelta(hours=1)

        self.analytics_one.last_aggregated_at = now
        self.analytics_one.save(update_fields=["last_aggregated_at"])

        self.analytics_two.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_two.save(update_fields=["last_aggregated_at"])

        queryset = PaymentLinkAnalyticsSelector.get_for_reaggregation(
            self.organization_id,
            context_id=self.context_id,
            stale_before=stale_before,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.analytics_two.pk,
                self.analytics_inactive.pk,
            },
        )

    def test_get_for_reaggregation_combines_version_and_stale_filters(self):
        now = timezone.now()
        stale_before = now - timedelta(hours=1)

        self.analytics_one.last_aggregated_at = now
        self.analytics_one.aggregation_version = 1
        self.analytics_one.save(
            update_fields=["last_aggregated_at", "aggregation_version"],
        )

        self.analytics_two.last_aggregated_at = now - timedelta(hours=2)
        self.analytics_two.aggregation_version = 1
        self.analytics_two.save(
            update_fields=["last_aggregated_at", "aggregation_version"],
        )

        self.analytics_inactive.aggregation_version = 2
        self.analytics_inactive.save(update_fields=["aggregation_version"])

        queryset = PaymentLinkAnalyticsSelector.get_for_reaggregation(
            self.organization_id,
            context_id=self.context_id,
            current_version=2,
            stale_before=stale_before,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.analytics_two.pk},
        )

    def test_get_for_reaggregation_supports_limit(self):
        queryset = PaymentLinkAnalyticsSelector.get_for_reaggregation(
            self.organization_id,
            context_id=self.context_id,
            limit=1,
        )

        self.assertEqual(queryset.count(), 1)

    def test_get_for_reaggregation_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "Limit cannot be negative.",
        ):
            PaymentLinkAnalyticsSelector.get_for_reaggregation(
                self.organization_id,
                limit=-1,
            )

    def test_get_latest_event_timestamps_excludes_records_without_last_event(self):
        now = timezone.now()
        self.analytics_one.first_event_at = now - timedelta(hours=1)
        self.analytics_one.last_event_at = now
        self.analytics_one.save(
            update_fields=["first_event_at", "last_event_at"],
        )

        queryset = (
            PaymentLinkAnalyticsSelector.get_latest_event_timestamps(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        results = list(queryset)

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["payment_link_id"],
            self.analytics_one.payment_link_id,
        )
        self.assertNotIn(
            "metadata",
            results[0],
        )

    def test_get_latest_event_timestamps_returns_expected_fields(self):
        now = timezone.now()
        self.analytics_one.last_event_at = now
        self.analytics_one.save(update_fields=["last_event_at"])

        result = (
            PaymentLinkAnalyticsSelector.get_latest_event_timestamps(
                self.organization_id,
                context_id=self.context_id,
            )
        ).get()

        self.assertEqual(
            set(result),
            {
                "payment_link_id",
                "first_event_at",
                "last_event_at",
                "last_viewed_at",
                "last_checkout_at",
                "last_payment_at",
            },
        )

    def test_get_payment_performance_returns_expected_fields(self):
        queryset = PaymentLinkAnalyticsSelector.get_payment_performance(
            self.organization_id,
            context_id=self.context_id,
        )

        result = queryset.get(
            payment_link_id=self.analytics_one.payment_link_id,
        )

        self.assertEqual(result["currency"], "NGN")
        self.assertEqual(result["total_amount"], Decimal("15000"))
        self.assertEqual(result["total_payment_attempts"], 12)
        self.assertEqual(result["total_successful_payments"], 10)
        self.assertEqual(result["total_failed_payments"], 2)

    def test_get_payment_performance_filters_by_currency(self):
        queryset = PaymentLinkAnalyticsSelector.get_payment_performance(
            self.organization_id,
            currency="ngn",
        )

        self.assertEqual(
            {row["payment_link_id"] for row in queryset},
            {
                self.analytics_one.payment_link_id,
                self.analytics_two.payment_link_id,
            },
        )

    def test_get_engagement_performance_returns_expected_fields(self):
        queryset = PaymentLinkAnalyticsSelector.get_engagement_performance(
            self.organization_id,
            context_id=self.context_id,
        )

        result = queryset.get(
            payment_link_id=self.analytics_one.payment_link_id,
        )

        self.assertEqual(result["total_views"], 100)
        self.assertEqual(result["unique_views"], 75)
        self.assertEqual(result["total_clicks"], 30)
        self.assertEqual(result["total_unique_visitors"], 75)
        self.assertEqual(result["total_sessions"], 90)
        self.assertNotIn("metadata", result)

    def test_get_conversion_performance_returns_expected_fields(self):
        queryset = PaymentLinkAnalyticsSelector.get_conversion_performance(
            self.organization_id,
            context_id=self.context_id,
        )

        result = queryset.get(
            payment_link_id=self.analytics_one.payment_link_id,
        )

        self.assertEqual(result["total_views"], 100)
        self.assertEqual(result["total_checkout_starts"], 20)
        self.assertEqual(result["total_checkout_completions"], 15)
        self.assertEqual(result["total_payment_attempts"], 12)
        self.assertEqual(result["total_successful_payments"], 10)
        self.assertEqual(result["total_failed_payments"], 2)

    def test_selector_methods_do_not_return_other_organizations_records(self):
        querysets = (
            PaymentLinkAnalyticsSelector.get_by_organization(
                self.organization_id,
            ),
            PaymentLinkAnalyticsSelector.get_active_analytics(
                self.organization_id,
            ),
            PaymentLinkAnalyticsSelector.get_inactive_analytics(
                self.organization_id,
            ),
            PaymentLinkAnalyticsSelector.get_stale_analytics(
                self.organization_id,
            ),
            PaymentLinkAnalyticsSelector.get_queryset_for_export(
                self.organization_id,
            ),
        )

        for queryset in querysets:
            with self.subTest(queryset=queryset.query):
                self.assertNotIn(
                    self.analytics_other_organization.pk,
                    self.ids(queryset),
                )

    def test_selector_returns_queryset_objects_without_mutating_records(self):
        original_views = self.analytics_one.total_views

        result = PaymentLinkAnalyticsSelector.get_by_id(
            self.analytics_one.pk,
        )

        self.assertEqual(result.total_views, original_views)

        self.analytics_one.refresh_from_db()
        self.assertEqual(self.analytics_one.total_views, original_views)