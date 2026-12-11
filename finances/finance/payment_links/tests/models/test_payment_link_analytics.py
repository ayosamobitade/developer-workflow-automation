from decimal import Decimal
from datetime import timedelta
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics import (
    PaymentLinkAnalytics,
)
from core.finance.payment_links.tests.factories.payment_link_analytics_factory import (
    PaymentLinkAnalyticsFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAnalyticsModelTests(TestCase):
    def setUp(self):
        self.analytics = PaymentLinkAnalyticsFactory()

    def test_factory_creates_valid_analytics(self):
        self.assertIsInstance(self.analytics, PaymentLinkAnalytics)
        self.assertIsNotNone(self.analytics.pk)
        self.assertEqual(
            self.analytics.organization_id,
            self.analytics.payment_link.organization_id,
        )
        self.assertEqual(
            self.analytics.context_id,
            self.analytics.payment_link.context_id,
        )
        self.analytics.full_clean()

    def test_default_values(self):
        analytics = PaymentLinkAnalyticsFactory(
            total_views=0,
            unique_views=0,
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
            total_unique_visitors=0,
            total_sessions=0,
            total_authenticated_events=0,
            total_internal_events=0,
            total_event_duration_ms=0,
            events_with_duration=0,
            total_amount=Decimal("0"),
            currency="",
            first_event_at=None,
            last_event_at=None,
            last_viewed_at=None,
            last_checkout_at=None,
            last_payment_at=None,
            last_aggregated_at=None,
            metadata={},
        )

        self.assertEqual(analytics.aggregation_version, 1)
        self.assertEqual(analytics.total_views, 0)
        self.assertEqual(analytics.total_amount, Decimal("0"))
        self.assertEqual(analytics.currency, "")
        self.assertEqual(analytics.metadata, {})
        self.assertTrue(analytics.is_stale)
        self.assertFalse(analytics.has_activity)
        self.assertFalse(analytics.has_monetary_activity)

    def test_uuid_primary_key_is_generated(self):
        self.assertIsInstance(self.analytics.pk, type(uuid4()))

    def test_payment_link_relationship_is_one_to_one(self):
        field = PaymentLinkAnalytics._meta.get_field("payment_link")

        self.assertTrue(field.one_to_one)
        self.assertEqual(field.remote_field.on_delete, __import__(
            "django.db.models",
            fromlist=["CASCADE"],
        ).CASCADE)
        self.assertEqual(field.remote_field.related_name, "analytics")

    def test_payment_link_relationship_is_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAnalyticsFactory(
                    payment_link=self.analytics.payment_link
                )

    def test_organization_must_match_payment_link(self):
        self.analytics.organization_id = uuid4()

        with self.assertRaises(ValidationError) as context:
            self.analytics.full_clean()

        self.assertIn("organization_id", context.exception.message_dict)

    def test_context_must_match_payment_link(self):
        self.analytics.context_id = uuid4()

        with self.assertRaises(ValidationError) as context:
            self.analytics.full_clean()

        self.assertIn("context_id", context.exception.message_dict)

    def test_null_context_is_valid_when_payment_link_context_is_null(self):
        analytics = PaymentLinkAnalyticsFactory(context_id=None)

        self.assertIsNone(analytics.context_id)
        analytics.full_clean()

    def test_missing_organization_is_invalid(self):
        self.analytics.organization_id = None

        with self.assertRaises(ValidationError) as context:
            self.analytics.full_clean()

        self.assertIn("organization_id", context.exception.message_dict)

    def test_negative_total_amount_is_invalid(self):
        self.analytics.total_amount = Decimal("-1.0000")

        with self.assertRaises(ValidationError) as context:
            self.analytics.full_clean()

        self.assertIn("total_amount", context.exception.message_dict)

    def test_non_decimal_total_amount_is_invalid(self):
        self.analytics.total_amount = 100

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("total_amount", context.exception.message_dict)

    def test_currency_must_be_three_uppercase_letters(self):
        invalid_currencies = ["ngn", "NG", "NGNN", "12A", " NGN"]

        for currency in invalid_currencies:
            with self.subTest(currency=currency):
                self.analytics.currency = currency

                with self.assertRaises(ValidationError) as context:
                    self.analytics.clean()

                self.assertIn("currency", context.exception.message_dict)

    def test_empty_currency_is_valid(self):
        self.analytics.currency = ""

        self.analytics.full_clean()

        self.assertEqual(self.analytics.currency, "")

    def test_currency_is_not_automatically_normalized_during_clean(self):
        self.analytics.currency = "ngn"

        with self.assertRaises(ValidationError):
            self.analytics.clean()

        self.assertEqual(self.analytics.currency, "ngn")

    def test_metadata_must_be_a_dictionary(self):
        self.analytics.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_aggregation_version_must_be_positive(self):
        self.analytics.aggregation_version = 0

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn(
            "aggregation_version",
            context.exception.message_dict,
        )

    def test_duration_count_cannot_exceed_categorized_events(self):
        self.analytics.total_views = 1
        self.analytics.total_clicks = 0
        self.analytics.total_shares = 0
        self.analytics.total_copies = 0
        self.analytics.total_redirects = 0
        self.analytics.total_checkout_starts = 0
        self.analytics.total_checkout_completions = 0
        self.analytics.total_payment_attempts = 0
        self.analytics.total_successful_payments = 0
        self.analytics.total_failed_payments = 0
        self.analytics.total_cancelled_payments = 0
        self.analytics.total_downloads = 0
        self.analytics.events_with_duration = 2

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn(
            "events_with_duration",
            context.exception.message_dict,
        )

    def test_first_event_cannot_be_after_last_event(self):
        now = timezone.now()
        self.analytics.first_event_at = now
        self.analytics.last_event_at = now - timedelta(minutes=1)

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("last_event_at", context.exception.message_dict)

    def test_last_viewed_at_cannot_exceed_last_event_at(self):
        now = timezone.now()
        self.analytics.last_event_at = now
        self.analytics.last_viewed_at = now + timedelta(minutes=1)

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("last_viewed_at", context.exception.message_dict)

    def test_last_checkout_at_cannot_exceed_last_event_at(self):
        now = timezone.now()
        self.analytics.last_event_at = now
        self.analytics.last_checkout_at = now + timedelta(minutes=1)

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("last_checkout_at", context.exception.message_dict)

    def test_last_payment_at_cannot_exceed_last_event_at(self):
        now = timezone.now()
        self.analytics.last_event_at = now
        self.analytics.last_payment_at = now + timedelta(minutes=1)

        with self.assertRaises(ValidationError) as context:
            self.analytics.clean()

        self.assertIn("last_payment_at", context.exception.message_dict)

    def test_string_representation(self):
        self.assertEqual(
            str(self.analytics),
            f"Analytics for payment link {self.analytics.payment_link_id}",
        )

    def test_model_table_name(self):
        self.assertEqual(
            PaymentLinkAnalytics._meta.db_table,
            "finance_payment_link_analytics",
        )

    def test_model_ordering(self):
        self.assertEqual(
            PaymentLinkAnalytics._meta.ordering,
            ["-updated_at"],
        )

    def test_organization_id_is_indexed(self):
        field = PaymentLinkAnalytics._meta.get_field("organization_id")

        self.assertTrue(field.db_index)

    def test_context_id_is_indexed(self):
        field = PaymentLinkAnalytics._meta.get_field("context_id")

        self.assertTrue(field.db_index)

    def test_created_at_is_indexed(self):
        field = PaymentLinkAnalytics._meta.get_field("created_at")

        self.assertTrue(field.db_index)

    def test_expected_database_indexes_exist(self):
        index_names = {
            index.name
            for index in PaymentLinkAnalytics._meta.indexes
        }

        self.assertTrue(
            {
                "pla_org_updated_idx",
                "pla_org_ctx_updated_idx",
                "pla_org_last_event_idx",
                "pla_org_payment_idx",
            }.issubset(index_names)
        )

    def test_expected_database_constraints_exist(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkAnalytics._meta.constraints
        }

        self.assertTrue(
            {
                "pla_views_nonnegative",
                "pla_unique_views_nonnegative",
                "pla_clicks_nonnegative",
                "pla_shares_nonnegative",
                "pla_copies_nonnegative",
                "pla_redirects_nonnegative",
                "pla_checkout_starts_nonnegative",
                "pla_checkout_completions_nonnegative",
                "pla_payment_attempts_nonnegative",
                "pla_successful_payments_nonnegative",
                "pla_failed_payments_nonnegative",
                "pla_cancelled_payments_nonnegative",
                "pla_downloads_nonnegative",
                "pla_unique_visitors_nonnegative",
                "pla_sessions_nonnegative",
                "pla_authenticated_nonnegative",
                "pla_internal_nonnegative",
                "pla_duration_total_nonnegative",
                "pla_duration_count_nonnegative",
                "pla_amount_nonnegative",
                "pla_event_dates_ordered",
                "pla_view_date_valid",
                "pla_checkout_date_valid",
                "pla_payment_date_valid",
            }.issubset(constraint_names)
        )

    def test_average_event_duration_ms(self):
        self.analytics.total_event_duration_ms = 12000
        self.analytics.events_with_duration = 4

        self.assertEqual(
            self.analytics.average_event_duration_ms,
            3000,
        )

    def test_average_event_duration_is_none_without_duration_events(self):
        self.analytics.events_with_duration = 0

        self.assertIsNone(self.analytics.average_event_duration_ms)

    def test_checkout_conversion_rate(self):
        self.analytics.total_checkout_starts = 20
        self.analytics.total_checkout_completions = 10

        self.assertEqual(self.analytics.checkout_conversion_rate, 50.0)

    def test_checkout_conversion_rate_is_none_without_starts(self):
        self.analytics.total_checkout_starts = 0

        self.assertIsNone(self.analytics.checkout_conversion_rate)

    def test_payment_success_rate(self):
        self.analytics.total_payment_attempts = 20
        self.analytics.total_successful_payments = 15

        self.assertEqual(self.analytics.payment_success_rate, 75.0)

    def test_payment_success_rate_is_none_without_attempts(self):
        self.analytics.total_payment_attempts = 0

        self.assertIsNone(self.analytics.payment_success_rate)

    def test_view_to_checkout_rate(self):
        self.analytics.total_views = 200
        self.analytics.total_checkout_starts = 30

        self.assertEqual(self.analytics.view_to_checkout_rate, 15.0)

    def test_view_to_checkout_rate_is_none_without_views(self):
        self.analytics.total_views = 0

        self.assertIsNone(self.analytics.view_to_checkout_rate)

    def test_view_to_payment_rate(self):
        self.analytics.total_views = 200
        self.analytics.total_successful_payments = 10

        self.assertEqual(self.analytics.view_to_payment_rate, 5.0)

    def test_view_to_payment_rate_is_none_without_views(self):
        self.analytics.total_views = 0

        self.assertIsNone(self.analytics.view_to_payment_rate)

    def test_payment_failure_rate(self):
        self.analytics.total_payment_attempts = 20
        self.analytics.total_failed_payments = 4

        self.assertEqual(self.analytics.payment_failure_rate, 20.0)

    def test_payment_failure_rate_is_none_without_attempts(self):
        self.analytics.total_payment_attempts = 0

        self.assertIsNone(self.analytics.payment_failure_rate)

    def test_engagement_count(self):
        self.analytics.total_clicks = 10
        self.analytics.total_shares = 5
        self.analytics.total_copies = 3
        self.analytics.total_redirects = 2
        self.analytics.total_downloads = 4

        self.assertEqual(self.analytics.engagement_count, 24)

    def test_conversion_count(self):
        self.analytics.total_checkout_completions = 10
        self.analytics.total_successful_payments = 8

        self.assertEqual(self.analytics.conversion_count, 18)

    def test_total_recorded_events(self):
        self.analytics.total_views = 10
        self.analytics.total_clicks = 2
        self.analytics.total_shares = 3
        self.analytics.total_copies = 4
        self.analytics.total_redirects = 5
        self.analytics.total_checkout_starts = 6
        self.analytics.total_checkout_completions = 7
        self.analytics.total_payment_attempts = 8
        self.analytics.total_successful_payments = 9
        self.analytics.total_failed_payments = 10
        self.analytics.total_cancelled_payments = 11
        self.analytics.total_downloads = 12

        self.assertEqual(self.analytics.total_recorded_events, 87)

    def test_has_activity(self):
        self.analytics.total_views = 0
        self.analytics.total_clicks = 0

        self.assertFalse(self.analytics.has_activity)

        self.analytics.total_clicks = 1

        self.assertTrue(self.analytics.has_activity)

    def test_has_monetary_activity(self):
        self.analytics.total_amount = Decimal("0")

        self.assertFalse(self.analytics.has_monetary_activity)

        self.analytics.total_amount = Decimal("0.01")

        self.assertTrue(self.analytics.has_monetary_activity)

    def test_last_activity_at_returns_last_event_at(self):
        timestamp = timezone.now()
        self.analytics.last_event_at = timestamp

        self.assertEqual(self.analytics.last_activity_at, timestamp)

    def test_last_activity_at_is_none_without_events(self):
        self.analytics.last_event_at = None

        self.assertIsNone(self.analytics.last_activity_at)

    def test_is_stale_when_never_aggregated(self):
        self.analytics.last_aggregated_at = None

        self.assertTrue(self.analytics.is_stale)

    def test_is_not_stale_after_aggregation(self):
        self.analytics.last_aggregated_at = timezone.now()

        self.assertFalse(self.analytics.is_stale)

    def test_age_since_last_event_seconds(self):
        self.analytics.last_event_at = timezone.now() - timedelta(seconds=30)

        age = self.analytics.age_since_last_event_seconds

        self.assertGreaterEqual(age, 30)
        self.assertLess(age, 31)

    def test_age_since_last_event_is_none_without_event(self):
        self.analytics.last_event_at = None

        self.assertIsNone(self.analytics.age_since_last_event_seconds)

    def test_age_since_future_event_is_zero(self):
        self.analytics.last_event_at = timezone.now() + timedelta(minutes=5)

        self.assertEqual(self.analytics.age_since_last_event_seconds, 0.0)

    def test_reset_aggregates_resets_counters_and_amount(self):
        self.analytics.reset_aggregates()

        counter_fields = (
            "total_views",
            "unique_views",
            "total_clicks",
            "total_shares",
            "total_copies",
            "total_redirects",
            "total_checkout_starts",
            "total_checkout_completions",
            "total_payment_attempts",
            "total_successful_payments",
            "total_failed_payments",
            "total_cancelled_payments",
            "total_downloads",
            "total_unique_visitors",
            "total_sessions",
            "total_authenticated_events",
            "total_internal_events",
            "total_event_duration_ms",
            "events_with_duration",
        )

        for field_name in counter_fields:
            with self.subTest(field=field_name):
                self.assertEqual(getattr(self.analytics, field_name), 0)

        self.assertEqual(self.analytics.total_amount, Decimal("0"))

    def test_reset_aggregates_clears_event_timestamps(self):
        self.analytics.reset_aggregates()

        self.assertIsNone(self.analytics.first_event_at)
        self.assertIsNone(self.analytics.last_event_at)
        self.assertIsNone(self.analytics.last_viewed_at)
        self.assertIsNone(self.analytics.last_checkout_at)
        self.assertIsNone(self.analytics.last_payment_at)
        self.assertIsNone(self.analytics.last_aggregated_at)

    def test_reset_aggregates_can_save_changes(self):
        self.analytics.reset_aggregates(save=True)
        self.analytics.refresh_from_db()

        self.assertEqual(self.analytics.total_views, 0)
        self.assertEqual(self.analytics.total_amount, Decimal("0"))
        self.assertIsNone(self.analytics.last_event_at)

    def test_reset_aggregates_does_not_change_currency(self):
        original_currency = self.analytics.currency

        self.analytics.reset_aggregates()

        self.assertEqual(self.analytics.currency, original_currency)

    def test_mark_aggregated_uses_current_time_by_default(self):
        before = timezone.now()

        self.analytics.mark_aggregated()

        after = timezone.now()

        self.assertGreaterEqual(self.analytics.last_aggregated_at, before)
        self.assertLessEqual(self.analytics.last_aggregated_at, after)

    def test_mark_aggregated_uses_supplied_timestamp(self):
        timestamp = timezone.now() - timedelta(hours=1)

        self.analytics.mark_aggregated(at=timestamp)

        self.assertEqual(self.analytics.last_aggregated_at, timestamp)

    def test_mark_aggregated_can_save_changes(self):
        timestamp = timezone.now()

        self.analytics.mark_aggregated(at=timestamp, save=True)
        self.analytics.refresh_from_db()

        self.assertEqual(self.analytics.last_aggregated_at, timestamp)

    def test_apply_event_counts_updates_recognized_fields(self):
        self.analytics.apply_event_counts(
            {
                "total_views": 250,
                "unique_views": 180,
                "total_clicks": 40,
                "total_successful_payments": 15,
                "unknown_field": 999,
            }
        )

        self.assertEqual(self.analytics.total_views, 250)
        self.assertEqual(self.analytics.unique_views, 180)
        self.assertEqual(self.analytics.total_clicks, 40)
        self.assertEqual(self.analytics.total_successful_payments, 15)
        self.assertFalse(hasattr(self.analytics, "unknown_field"))

    def test_apply_event_counts_ignores_unrecognized_fields(self):
        original_views = self.analytics.total_views

        self.analytics.apply_event_counts({"unknown_field": 10})

        self.assertEqual(self.analytics.total_views, original_views)

    def test_apply_event_counts_rejects_negative_values(self):
        with self.assertRaises(ValidationError) as context:
            self.analytics.apply_event_counts({"total_views": -1})

        self.assertIn("total_views", context.exception.message_dict)

    def test_apply_event_counts_rejects_non_integer_values(self):
        invalid_values = [1.5, "10", True, None]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    self.analytics.apply_event_counts(
                        {"total_views": value}
                    )

    def test_apply_event_counts_validates_all_values_before_mutating(self):
        original_views = self.analytics.total_views
        original_clicks = self.analytics.total_clicks

        with self.assertRaises(ValidationError):
            self.analytics.apply_event_counts(
                {
                    "total_views": 200,
                    "total_clicks": -1,
                }
            )

        self.assertEqual(self.analytics.total_views, original_views)
        self.assertEqual(self.analytics.total_clicks, original_clicks)

    def test_apply_event_counts_can_save_changes(self):
        self.analytics.apply_event_counts(
            {
                "total_views": 300,
                "total_clicks": 50,
            },
            save=True,
        )
        self.analytics.refresh_from_db()

        self.assertEqual(self.analytics.total_views, 300)
        self.assertEqual(self.analytics.total_clicks, 50)

    def test_apply_monetary_total_updates_amount_and_currency(self):
        self.analytics.apply_monetary_total(
            Decimal("25000.5000"),
            "ngn",
        )

        self.assertEqual(
            self.analytics.total_amount,
            Decimal("25000.5000"),
        )
        self.assertEqual(self.analytics.currency, "NGN")

    def test_apply_monetary_total_rejects_non_decimal_amount(self):
        with self.assertRaises(ValidationError) as context:
            self.analytics.apply_monetary_total(100, "NGN")

        self.assertIn("amount", context.exception.message_dict)

    def test_apply_monetary_total_rejects_negative_amount(self):
        with self.assertRaises(ValidationError) as context:
            self.analytics.apply_monetary_total(
                Decimal("-1"),
                "NGN",
            )

        self.assertIn("amount", context.exception.message_dict)

    def test_apply_monetary_total_rejects_invalid_currency(self):
        invalid_currencies = ["NG", "NGNN", "12A", ""]

        for currency in invalid_currencies:
            with self.subTest(currency=currency):
                with self.assertRaises(ValidationError) as context:
                    self.analytics.apply_monetary_total(
                        Decimal("100"),
                        currency,
                    )

                self.assertIn("currency", context.exception.message_dict)

    def test_apply_monetary_total_validates_before_mutating(self):
        original_amount = self.analytics.total_amount
        original_currency = self.analytics.currency

        with self.assertRaises(ValidationError):
            self.analytics.apply_monetary_total(
                Decimal("-10"),
                "INVALID",
            )

        self.assertEqual(self.analytics.total_amount, original_amount)
        self.assertEqual(self.analytics.currency, original_currency)

    def test_apply_monetary_total_can_save_changes(self):
        self.analytics.apply_monetary_total(
            Decimal("5000.0000"),
            "NGN",
            save=True,
        )
        self.analytics.refresh_from_db()

        self.assertEqual(
            self.analytics.total_amount,
            Decimal("5000.0000"),
        )
        self.assertEqual(self.analytics.currency, "NGN")

    def test_update_event_timestamps(self):
        now = timezone.now()
        first = now - timedelta(days=2)
        last = now
        viewed = now - timedelta(hours=3)
        checkout = now - timedelta(hours=2)
        payment = now - timedelta(hours=1)

        self.analytics.update_event_timestamps(
            first_event_at=first,
            last_event_at=last,
            last_viewed_at=viewed,
            last_checkout_at=checkout,
            last_payment_at=payment,
        )

        self.assertEqual(self.analytics.first_event_at, first)
        self.assertEqual(self.analytics.last_event_at, last)
        self.assertEqual(self.analytics.last_viewed_at, viewed)
        self.assertEqual(self.analytics.last_checkout_at, checkout)
        self.assertEqual(self.analytics.last_payment_at, payment)

    def test_update_event_timestamps_rejects_reversed_event_range(self):
        now = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.analytics.update_event_timestamps(
                first_event_at=now,
                last_event_at=now - timedelta(minutes=1),
            )

        self.assertIn("last_event_at", context.exception.message_dict)

    def test_update_event_timestamps_rejects_view_after_last_event(self):
        now = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.analytics.update_event_timestamps(
                last_event_at=now,
                last_viewed_at=now + timedelta(minutes=1),
            )

        self.assertIn("last_viewed_at", context.exception.message_dict)

    def test_update_event_timestamps_rejects_checkout_after_last_event(self):
        now = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.analytics.update_event_timestamps(
                last_event_at=now,
                last_checkout_at=now + timedelta(minutes=1),
            )

        self.assertIn("last_checkout_at", context.exception.message_dict)

    def test_update_event_timestamps_rejects_payment_after_last_event(self):
        now = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.analytics.update_event_timestamps(
                last_event_at=now,
                last_payment_at=now + timedelta(minutes=1),
            )

        self.assertIn("last_payment_at", context.exception.message_dict)

    def test_update_event_timestamps_can_save_changes(self):
        now = timezone.now()
        first = now - timedelta(days=1)

        self.analytics.update_event_timestamps(
            first_event_at=first,
            last_event_at=now,
            save=True,
        )
        self.analytics.refresh_from_db()

        self.assertEqual(self.analytics.first_event_at, first)
        self.assertEqual(self.analytics.last_event_at, now)

    def test_to_summary_returns_expected_values(self):
        summary = self.analytics.to_summary()

        self.assertEqual(
            summary["payment_link_id"],
            str(self.analytics.payment_link_id),
        )
        self.assertEqual(
            summary["organization_id"],
            str(self.analytics.organization_id),
        )
        self.assertEqual(summary["total_views"], self.analytics.total_views)
        self.assertEqual(
            summary["total_amount"],
            str(self.analytics.total_amount),
        )
        self.assertEqual(summary["currency"], self.analytics.currency)
        self.assertEqual(
            summary["engagement_count"],
            self.analytics.engagement_count,
        )
        self.assertEqual(
            summary["conversion_count"],
            self.analytics.conversion_count,
        )
        self.assertEqual(summary["has_activity"], self.analytics.has_activity)

    def test_to_summary_does_not_expose_unrelated_sensitive_data(self):
        summary = self.analytics.to_summary()

        self.assertNotIn("ip_address", summary)
        self.assertNotIn("user_agent", summary)
        self.assertNotIn("session_key", summary)
        self.assertNotIn("request_id", summary)

    def test_to_summary_includes_null_context(self):
        analytics = PaymentLinkAnalyticsFactory(context_id=None)

        self.assertIsNone(analytics.to_summary()["context_id"])

    def test_created_and_updated_timestamps_are_populated(self):
        self.assertIsNotNone(self.analytics.created_at)
        self.assertIsNotNone(self.analytics.updated_at)

    def test_save_persists_aggregate_values(self):
        self.analytics.total_views = 500
        self.analytics.total_amount = Decimal("250000.0000")
        self.analytics.save()

        self.analytics.refresh_from_db()

        self.assertEqual(self.analytics.total_views, 500)
        self.assertEqual(
            self.analytics.total_amount,
            Decimal("250000.0000"),
        )

    def test_payment_link_deletion_cascades_to_analytics(self):
        analytics = PaymentLinkAnalyticsFactory()
        analytics_id = analytics.pk

        analytics.payment_link.delete()

        self.assertFalse(
            PaymentLinkAnalytics.objects.filter(pk=analytics_id).exists()
        )

    def test_different_payment_links_can_have_separate_analytics(self):
        first = PaymentLinkAnalyticsFactory()
        second = PaymentLinkAnalyticsFactory()

        self.assertNotEqual(first.payment_link_id, second.payment_link_id)
        self.assertNotEqual(first.pk, second.pk)

    def test_bulk_default_metadata_is_independent_between_instances(self):
        first = PaymentLinkAnalyticsFactory(metadata={"source": "first"})
        second = PaymentLinkAnalyticsFactory(metadata={"source": "second"})

        first.metadata["changed"] = True
        first.save()

        second.refresh_from_db()

        self.assertNotIn("changed", second.metadata)

    def test_model_can_be_retrieved_through_payment_link_reverse_relation(self):
        self.assertEqual(
            self.analytics.payment_link.analytics,
            self.analytics,
        )