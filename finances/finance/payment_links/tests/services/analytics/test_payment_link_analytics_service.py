from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.services.analytics.payment_link_analytics_service import (
    PaymentLinkAnalyticsService,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAnalyticsServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.payment_link = PaymentLinkFactory.create()
        cls.service = PaymentLinkAnalyticsService
        cls.analytics = cls.service.create_for_payment_link(
            cls.payment_link
        )
        cls.organization_id = cls.payment_link.organization_id
        cls.context_id = cls.payment_link.context_id

    def create_payment_link(self, **overrides):
        return PaymentLinkFactory.create(**overrides)

    def create_analytics(self, payment_link=None, **overrides):
        payment_link = payment_link or self.create_payment_link()
        defaults = {
            "metadata": {},
            "aggregation_version": 1,
        }
        defaults.update(overrides)
        return self.service.create_for_payment_link(
            payment_link,
            **defaults,
        )

    def create_event(
        self,
        *,
        payment_link=None,
        event_type="view",
        occurred_at=None,
        amount=None,
        currency="NGN",
        visitor_id=None,
        session_key=None,
        duration_ms=None,
        is_unique_visitor=False,
        is_authenticated=False,
        is_internal=False,
        **overrides,
    ):
        payment_link = payment_link or self.payment_link
        values = {
            "payment_link": payment_link,
            "organization_id": payment_link.organization_id,
            "context_id": payment_link.context_id,
            "event_type": event_type,
            "occurred_at": occurred_at or timezone.now(),
            "amount": amount,
            "currency": currency,
            "visitor_id": visitor_id,
            "session_key": session_key,
            "duration_ms": duration_ms,
            "is_unique_visitor": is_unique_visitor,
            "is_authenticated": is_authenticated,
            "is_internal": is_internal,
        }
        values.update(overrides)
        return PaymentLinkAnalyticsEvent.objects.create(**values)

    def assert_validation_error(self, callable_, field=None):
        with self.assertRaises(ValidationError) as raised:
            callable_()

        if field is not None:
            self.assertIn(field, raised.exception.message_dict)

    def test_get_by_id_returns_record_in_requested_scope(self):
        result = self.service.get_by_id(
            self.analytics.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(result.pk, self.analytics.pk)

    def test_get_by_id_returns_none_for_wrong_organization(self):
        result = self.service.get_by_id(
            self.analytics.pk,
            organization_id=self.create_payment_link().organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_payment_link_returns_record(self):
        result = self.service.get_by_payment_link(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(result.pk, self.analytics.pk)

    def test_get_or_create_for_payment_link_creates_record(self):
        payment_link = self.create_payment_link()

        analytics, created = self.service.get_or_create_for_payment_link(
            payment_link
        )

        self.assertTrue(created)
        self.assertEqual(analytics.payment_link_id, payment_link.pk)
        self.assertEqual(
            analytics.organization_id,
            payment_link.organization_id,
        )
        self.assertEqual(analytics.context_id, payment_link.context_id)

    def test_get_or_create_for_payment_link_returns_existing_record(self):
        analytics, created = self.service.get_or_create_for_payment_link(
            self.payment_link
        )

        self.assertFalse(created)
        self.assertEqual(analytics.pk, self.analytics.pk)

    def test_get_or_create_rejects_unsaved_payment_link(self):
        payment_link = PaymentLinkFactory.build()

        self.assert_validation_error(
            lambda: self.service.get_or_create_for_payment_link(
                payment_link
            ),
            "payment_link",
        )

    def test_get_or_create_rejects_none_payment_link(self):
        self.assert_validation_error(
            lambda: self.service.get_or_create_for_payment_link(None),
            "payment_link",
        )

    def test_create_for_payment_link_creates_empty_analytics(self):
        payment_link = self.create_payment_link()

        analytics = self.service.create_for_payment_link(payment_link)

        self.assertEqual(analytics.payment_link_id, payment_link.pk)
        self.assertEqual(analytics.organization_id, payment_link.organization_id)
        self.assertEqual(analytics.context_id, payment_link.context_id)
        self.assertEqual(analytics.total_views, 0)
        self.assertEqual(analytics.total_amount, Decimal("0"))
        self.assertEqual(analytics.metadata, {})
        self.assertEqual(analytics.aggregation_version, 1)

    def test_create_for_payment_link_preserves_metadata_and_version(self):
        payment_link = self.create_payment_link()
        metadata = {"campaign": "launch", "channel": "email"}

        analytics = self.service.create_for_payment_link(
            payment_link,
            metadata=metadata,
            aggregation_version=3,
        )

        self.assertEqual(analytics.metadata, metadata)
        self.assertEqual(analytics.aggregation_version, 3)

    def test_create_for_payment_link_rejects_unsaved_payment_link(self):
        payment_link = PaymentLinkFactory.build()

        self.assert_validation_error(
            lambda: self.service.create_for_payment_link(payment_link),
            "payment_link",
        )

    def test_create_for_payment_link_rejects_invalid_metadata(self):
        payment_link = self.create_payment_link()

        self.assert_validation_error(
            lambda: self.service.create_for_payment_link(
                payment_link,
                metadata=["invalid"],
            ),
            "metadata",
        )

    def test_create_for_payment_link_rejects_invalid_aggregation_version(self):
        payment_link = self.create_payment_link()

        self.assert_validation_error(
            lambda: self.service.create_for_payment_link(
                payment_link,
                aggregation_version=0,
            ),
            "aggregation_version",
        )

    def test_update_metadata_replaces_metadata(self):
        updated = self.service.update_metadata(
            self.analytics.pk,
            {"source": "campaign"},
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(updated.metadata, {"source": "campaign"})

        self.analytics.refresh_from_db()
        self.assertEqual(self.analytics.metadata, {"source": "campaign"})

    def test_update_metadata_rejects_non_dictionary(self):
        self.assert_validation_error(
            lambda: self.service.update_metadata(
                self.analytics.pk,
                ["invalid"],
                organization_id=self.organization_id,
                context_id=self.context_id,
            ),
            "metadata",
        )

    def test_update_metadata_rejects_record_outside_organization_scope(self):
        self.assert_validation_error(
            lambda: self.service.update_metadata(
                self.analytics.pk,
                {"key": "value"},
                organization_id=self.create_payment_link().organization_id,
            )
        )

    def test_update_metadata_rejects_record_outside_context_scope(self):
        self.assert_validation_error(
            lambda: self.service.update_metadata(
                self.analytics.pk,
                {"key": "value"},
                organization_id=self.organization_id,
                context_id=self.create_payment_link().context_id,
            )
        )

    def test_update_metadata_rejects_missing_record(self):
        self.assert_validation_error(
            lambda: self.service.update_metadata(
                "00000000-0000-0000-0000-000000000001",
                {},
                organization_id=self.organization_id,
            )
        )

    def test_delete_for_payment_link_deletes_analytics_record(self):
        payment_link = self.create_payment_link()
        analytics = self.service.create_for_payment_link(payment_link)

        deleted = self.service.delete_for_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
        )

        self.assertTrue(deleted)
        self.assertFalse(
            type(analytics).objects.filter(pk=analytics.pk).exists()
        )

    def test_delete_for_payment_link_returns_false_when_not_found(self):
        deleted = self.service.delete_for_payment_link(
            self.create_payment_link().pk,
            organization_id=self.organization_id,
        )

        self.assertFalse(deleted)

    def test_delete_for_payment_link_does_not_delete_source_events(self):
        event = self.create_event()
        payment_link_id = self.payment_link.pk

        deleted = self.service.delete_for_payment_link(
            payment_link_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertTrue(deleted)
        self.assertTrue(
            PaymentLinkAnalyticsEvent.objects.filter(pk=event.pk).exists()
        )

    def test_replace_event_counts_updates_supplied_counters(self):
        updated = self.service.replace_event_counts(
            self.analytics.pk,
            {
                "total_views": 12,
                "unique_views": 8,
                "total_clicks": 4,
                "total_checkout_starts": 2,
                "total_successful_payments": 1,
            },
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(updated.total_views, 12)
        self.assertEqual(updated.unique_views, 8)
        self.assertEqual(updated.total_clicks, 4)
        self.assertEqual(updated.total_checkout_starts, 2)
        self.assertEqual(updated.total_successful_payments, 1)

    def test_replace_event_counts_preserves_unsupplied_counters(self):
        self.analytics.total_views = 5
        self.analytics.total_clicks = 3
        self.analytics.save()

        updated = self.service.replace_event_counts(
            self.analytics.pk,
            {"total_views": 10},
            organization_id=self.organization_id,
        )

        self.assertEqual(updated.total_views, 10)
        self.assertEqual(updated.total_clicks, 3)

    def test_replace_event_counts_rejects_non_dictionary(self):
        self.assert_validation_error(
            lambda: self.service.replace_event_counts(
                self.analytics.pk,
                [1, 2],
                organization_id=self.organization_id,
            ),
            "counts",
        )

    def test_replace_event_counts_rejects_negative_values(self):
        self.assert_validation_error(
            lambda: self.service.replace_event_counts(
                self.analytics.pk,
                {"total_views": -1},
                organization_id=self.organization_id,
            )
        )

    def test_replace_event_counts_rejects_boolean_values(self):
        self.assert_validation_error(
            lambda: self.service.replace_event_counts(
                self.analytics.pk,
                {"total_views": True},
                organization_id=self.organization_id,
            )
        )

    def test_replace_event_counts_rejects_non_integer_values(self):
        self.assert_validation_error(
            lambda: self.service.replace_event_counts(
                self.analytics.pk,
                {"total_views": 1.5},
                organization_id=self.organization_id,
            )
        )

    def test_replace_event_counts_rejects_duration_count_above_event_count(self):
        self.assert_validation_error(
            lambda: self.service.replace_event_counts(
                self.analytics.pk,
                {"events_with_duration": 1},
                organization_id=self.organization_id,
            )
        )

    def test_replace_monetary_total_normalizes_currency(self):
        updated = self.service.replace_monetary_total(
            self.analytics.pk,
            Decimal("1250.5000"),
            " ngn ",
            organization_id=self.organization_id,
        )

        self.assertEqual(updated.total_amount, Decimal("1250.5000"))
        self.assertEqual(updated.currency, "NGN")

    def test_replace_monetary_total_rejects_invalid_currency(self):
        self.assert_validation_error(
            lambda: self.service.replace_monetary_total(
                self.analytics.pk,
                Decimal("100"),
                "N1",
                organization_id=self.organization_id,
            ),
            "currency",
        )

    def test_replace_monetary_total_rejects_empty_currency(self):
        self.assert_validation_error(
            lambda: self.service.replace_monetary_total(
                self.analytics.pk,
                Decimal("100"),
                "   ",
                organization_id=self.organization_id,
            ),
            "currency",
        )

    def test_replace_monetary_total_rejects_non_decimal_amount(self):
        self.assert_validation_error(
            lambda: self.service.replace_monetary_total(
                self.analytics.pk,
                100,
                "NGN",
                organization_id=self.organization_id,
            )
        )

    def test_replace_monetary_total_rejects_negative_amount(self):
        self.assert_validation_error(
            lambda: self.service.replace_monetary_total(
                self.analytics.pk,
                Decimal("-1"),
                "NGN",
                organization_id=self.organization_id,
            )
        )

    def test_update_event_timestamps_updates_all_timestamps(self):
        first = timezone.now() - timedelta(hours=2)
        viewed = first + timedelta(minutes=15)
        checkout = first + timedelta(minutes=30)
        payment = first + timedelta(minutes=45)
        last = first + timedelta(hours=1)

        updated = self.service.update_event_timestamps(
            self.analytics.pk,
            organization_id=self.organization_id,
            first_event_at=first,
            last_event_at=last,
            last_viewed_at=viewed,
            last_checkout_at=checkout,
            last_payment_at=payment,
        )

        self.assertEqual(updated.first_event_at, first)
        self.assertEqual(updated.last_event_at, last)
        self.assertEqual(updated.last_viewed_at, viewed)
        self.assertEqual(updated.last_checkout_at, checkout)
        self.assertEqual(updated.last_payment_at, payment)

    def test_update_event_timestamps_rejects_invalid_chronology(self):
        first = timezone.now()
        last = first - timedelta(minutes=1)

        self.assert_validation_error(
            lambda: self.service.update_event_timestamps(
                self.analytics.pk,
                organization_id=self.organization_id,
                first_event_at=first,
                last_event_at=last,
            )
        )

    def test_update_event_timestamps_rejects_event_timestamp_after_last_event(self):
        last = timezone.now()
        viewed = last + timedelta(minutes=1)

        self.assert_validation_error(
            lambda: self.service.update_event_timestamps(
                self.analytics.pk,
                organization_id=self.organization_id,
                last_event_at=last,
                last_viewed_at=viewed,
            )
        )

    def test_mark_aggregated_uses_supplied_timestamp(self):
        timestamp = timezone.now() - timedelta(minutes=5)

        updated = self.service.mark_aggregated(
            self.analytics.pk,
            organization_id=self.organization_id,
            at=timestamp,
        )

        self.assertEqual(updated.last_aggregated_at, timestamp)

    def test_mark_aggregated_uses_current_time_by_default(self):
        before = timezone.now()

        updated = self.service.mark_aggregated(
            self.analytics.pk,
            organization_id=self.organization_id,
        )

        after = timezone.now()

        self.assertGreaterEqual(updated.last_aggregated_at, before)
        self.assertLessEqual(updated.last_aggregated_at, after)

    def test_reset_aggregates_clears_counters_amount_and_timestamps(self):
        timestamp = timezone.now() - timedelta(minutes=1)
        self.analytics.total_views = 10
        self.analytics.unique_views = 7
        self.analytics.total_clicks = 3
        self.analytics.total_event_duration_ms = 500
        self.analytics.events_with_duration = 2
        self.analytics.total_amount = Decimal("250.00")
        self.analytics.currency = "NGN"
        self.analytics.first_event_at = timestamp
        self.analytics.last_event_at = timestamp
        self.analytics.last_viewed_at = timestamp
        self.analytics.last_aggregated_at = timestamp
        self.analytics.save()

        updated = self.service.reset_aggregates(
            self.analytics.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(updated.total_views, 0)
        self.assertEqual(updated.unique_views, 0)
        self.assertEqual(updated.total_clicks, 0)
        self.assertEqual(updated.total_event_duration_ms, 0)
        self.assertEqual(updated.events_with_duration, 0)
        self.assertEqual(updated.total_amount, Decimal("0"))
        self.assertIsNone(updated.first_event_at)
        self.assertIsNone(updated.last_event_at)
        self.assertIsNone(updated.last_viewed_at)
        self.assertIsNone(updated.last_aggregated_at)

    def test_reset_aggregates_can_mark_record_aggregated(self):
        updated = self.service.reset_aggregates(
            self.analytics.pk,
            organization_id=self.organization_id,
            mark_aggregated=True,
        )

        self.assertIsNotNone(updated.last_aggregated_at)

    def test_reset_aggregates_preserves_source_events(self):
        event = self.create_event()

        self.service.reset_aggregates(
            self.analytics.pk,
            organization_id=self.organization_id,
        )

        self.assertTrue(
            PaymentLinkAnalyticsEvent.objects.filter(pk=event.pk).exists()
        )

    def test_normalize_currency_returns_none_for_none(self):
        self.assertIsNone(
            self.service._normalize_currency(None)
        )

    def test_normalize_currency_trims_and_uppercases(self):
        self.assertEqual(
            self.service._normalize_currency(" ngn "),
            "NGN",
        )

    def test_normalize_currency_rejects_non_string(self):
        self.assert_validation_error(
            lambda: self.service._normalize_currency(123),
            "currency",
        )

    def test_normalize_currency_rejects_invalid_code(self):
        for currency in ("N", "NGNN", "N1N"):
            with self.subTest(currency=currency):
                self.assert_validation_error(
                    lambda: self.service._normalize_currency(currency),
                    "currency",
                )

    def test_validate_limit_accepts_nonnegative_integer(self):
        self.service._validate_limit(0)
        self.service._validate_limit(10)
        self.service._validate_limit(None)

    def test_validate_limit_rejects_negative_integer(self):
        self.assert_validation_error(
            lambda: self.service._validate_limit(-1),
            "limit",
        )

    def test_validate_limit_rejects_boolean(self):
        self.assert_validation_error(
            lambda: self.service._validate_limit(True),
            "limit",
        )

    def test_validate_limit_rejects_non_integer(self):
        self.assert_validation_error(
            lambda: self.service._validate_limit(1.5),
            "limit",
        )

    def test_calculate_event_aggregates_counts_event_types_and_unique_values(self):
        base = timezone.now() - timedelta(hours=1)

        self.create_event(
            event_type="view",
            occurred_at=base,
            visitor_id="visitor-1",
            session_key="session-1",
            is_unique_visitor=True,
            duration_ms=100,
            is_authenticated=True,
        )
        self.create_event(
            event_type="view",
            occurred_at=base + timedelta(minutes=1),
            visitor_id="visitor-1",
            session_key="session-1",
            is_unique_visitor=False,
            duration_ms=200,
        )
        self.create_event(
            event_type="click",
            occurred_at=base + timedelta(minutes=2),
            visitor_id="visitor-2",
            session_key="session-2",
            duration_ms=50,
            is_internal=True,
        )
        self.create_event(
            event_type="checkout_started",
            occurred_at=base + timedelta(minutes=3),
            visitor_id="visitor-2",
            session_key="session-2",
        )
        self.create_event(
            event_type="payment_initiated",
            occurred_at=base + timedelta(minutes=4),
            visitor_id="visitor-3",
            session_key="session-3",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(result["total_views"], 2)
        self.assertEqual(result["unique_views"], 1)
        self.assertEqual(result["total_clicks"], 1)
        self.assertEqual(result["total_checkout_starts"], 1)
        self.assertEqual(result["total_payment_attempts"], 1)
        self.assertEqual(result["total_unique_visitors"], 3)
        self.assertEqual(result["total_sessions"], 3)
        self.assertEqual(result["total_authenticated_events"], 1)
        self.assertEqual(result["total_internal_events"], 1)
        self.assertEqual(result["total_event_duration_ms"], 350)
        self.assertEqual(result["events_with_duration"], 3)
        self.assertEqual(result["currency"], "")
        self.assertEqual(result["total_amount"], Decimal("0"))

    def test_calculate_event_aggregates_counts_all_supported_event_types(self):
        event_types = (
            "view",
            "click",
            "share",
            "copy",
            "redirect",
            "checkout_started",
            "checkout_completed",
            "payment_initiated",
            "payment_succeeded",
            "payment_failed",
            "payment_cancelled",
            "download",
        )

        for event_type in event_types:
            self.create_event(event_type=event_type)

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        expected_fields = (
            "total_views",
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
        )

        for field_name in expected_fields:
            with self.subTest(field_name=field_name):
                self.assertEqual(result[field_name], 1)

    def test_calculate_event_aggregates_returns_event_timestamps(self):
        base = timezone.now() - timedelta(hours=2)
        view_time = base + timedelta(minutes=10)
        checkout_time = base + timedelta(minutes=20)
        payment_time = base + timedelta(minutes=30)

        self.create_event(
            event_type="view",
            occurred_at=view_time,
        )
        self.create_event(
            event_type="checkout_completed",
            occurred_at=checkout_time,
        )
        self.create_event(
            event_type="payment_succeeded",
            occurred_at=payment_time,
            amount=Decimal("100.00"),
            currency="NGN",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result["first_event_at"], view_time)
        self.assertEqual(result["last_event_at"], payment_time)
        self.assertEqual(result["last_viewed_at"], view_time)
        self.assertEqual(result["last_checkout_at"], checkout_time)
        self.assertEqual(result["last_payment_at"], payment_time)

    def test_calculate_event_aggregates_sums_successful_payments_for_one_currency(self):
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("100.25"),
            currency="NGN",
        )
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("50.75"),
            currency="NGN",
        )
        self.create_event(
            event_type="payment_failed",
            amount=Decimal("999.00"),
            currency="NGN",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
            currency=" ngn ",
        )

        self.assertEqual(result["total_amount"], Decimal("151.00"))
        self.assertEqual(result["currency"], "NGN")

    def test_calculate_event_aggregates_does_not_combine_multiple_currencies(self):
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("100.00"),
            currency="NGN",
        )
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("25.00"),
            currency="USD",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result["total_amount"], Decimal("0"))
        self.assertEqual(result["currency"], "")

    def test_calculate_event_aggregates_can_select_currency_from_multiple_currencies(self):
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("100.00"),
            currency="NGN",
        )
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("25.00"),
            currency="USD",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
            currency="USD",
        )

        self.assertEqual(result["total_amount"], Decimal("25.00"))
        self.assertEqual(result["currency"], "USD")

    def test_calculate_event_aggregates_applies_date_range(self):
        now = timezone.now()
        included_time = now - timedelta(minutes=30)
        excluded_time = now - timedelta(hours=2)

        self.create_event(
            event_type="view",
            occurred_at=included_time,
        )
        self.create_event(
            event_type="click",
            occurred_at=excluded_time,
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
            since=now - timedelta(hours=1),
            until=now,
        )

        self.assertEqual(result["total_views"], 1)
        self.assertEqual(result["total_clicks"], 0)
        self.assertEqual(result["first_event_at"], included_time)

    def test_calculate_event_aggregates_rejects_reversed_date_range(self):
        now = timezone.now()

        self.assert_validation_error(
            lambda: self.service.calculate_event_aggregates(
                self.payment_link.pk,
                organization_id=self.organization_id,
                since=now,
                until=now - timedelta(minutes=1),
            ),
            "until",
        )

    def test_calculate_event_aggregates_returns_zero_values_without_events(self):
        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result["total_views"], 0)
        self.assertEqual(result["total_clicks"], 0)
        self.assertEqual(result["total_amount"], Decimal("0"))
        self.assertEqual(result["currency"], "")
        self.assertIsNone(result["first_event_at"])
        self.assertIsNone(result["last_event_at"])

    def test_calculate_event_aggregates_excludes_events_from_other_organizations(self):
        other_link = self.create_payment_link()

        self.create_event(
            payment_link=self.payment_link,
            event_type="view",
        )
        self.create_event(
            payment_link=other_link,
            event_type="click",
        )

        result = self.service.calculate_event_aggregates(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result["total_views"], 1)
        self.assertEqual(result["total_clicks"], 0)

    def test_reaggregate_replaces_existing_aggregates_from_source_events(self):
        self.analytics.total_views = 99
        self.analytics.total_clicks = 50
        self.analytics.total_amount = Decimal("999.00")
        self.analytics.currency = "NGN"
        self.analytics.save()

        self.create_event(event_type="view")
        self.create_event(event_type="view")
        self.create_event(event_type="click")

        updated = self.service.reaggregate(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(updated.total_views, 2)
        self.assertEqual(updated.total_clicks, 1)
        self.assertEqual(updated.total_amount, Decimal("0"))
        self.assertEqual(updated.currency, "")
        self.assertIsNotNone(updated.last_aggregated_at)

    def test_reaggregate_updates_aggregation_version(self):
        self.create_event(event_type="view")

        updated = self.service.reaggregate(
            self.payment_link.pk,
            organization_id=self.organization_id,
            aggregation_version=4,
        )

        self.assertEqual(updated.aggregation_version, 4)

    def test_reaggregate_preserves_version_when_not_supplied(self):
        self.analytics.aggregation_version = 3
        self.analytics.save()

        updated = self.service.reaggregate(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(updated.aggregation_version, 3)

    def test_reaggregate_uses_supplied_aggregation_timestamp(self):
        timestamp = timezone.now() - timedelta(minutes=10)

        updated = self.service.reaggregate(
            self.payment_link.pk,
            organization_id=self.organization_id,
            at=timestamp,
        )

        self.assertEqual(updated.last_aggregated_at, timestamp)

    def test_reaggregate_rejects_invalid_aggregation_version(self):
        self.assert_validation_error(
            lambda: self.service.reaggregate(
                self.payment_link.pk,
                organization_id=self.organization_id,
                aggregation_version=0,
            ),
            "aggregation_version",
        )

    def test_reaggregate_rejects_boolean_aggregation_version(self):
        self.assert_validation_error(
            lambda: self.service.reaggregate(
                self.payment_link.pk,
                organization_id=self.organization_id,
                aggregation_version=True,
            ),
            "aggregation_version",
        )

    def test_reaggregate_rejects_missing_analytics_record(self):
        payment_link = self.create_payment_link()

        with self.assertRaises(self.service.MODEL.DoesNotExist):
            self.service.reaggregate(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_reaggregate_rejects_wrong_organization_scope(self):
        with self.assertRaises(self.service.MODEL.DoesNotExist):
            self.service.reaggregate(
                self.payment_link.pk,
                organization_id=self.create_payment_link().organization_id,
            )

    def test_reaggregate_many_reaggregates_distinct_payment_links(self):
        second_link = self.create_payment_link()
        second_analytics = self.service.create_for_payment_link(second_link)

        self.create_event(
            payment_link=self.payment_link,
            event_type="view",
        )
        self.create_event(
            payment_link=second_link,
            event_type="click",
        )

        results = self.service.reaggregate_many(
            [
                self.payment_link.pk,
                second_link.pk,
                self.payment_link.pk,
            ],
            organization_id=self.organization_id,
        )

        self.assertEqual(len(results), 2)
        results_by_link = {
            item.payment_link_id: item for item in results
        }
        self.assertEqual(
            results_by_link[self.payment_link.pk].total_views,
            1,
        )
        self.assertEqual(
            results_by_link[second_link.pk].total_clicks,
            1,
        )
        self.assertEqual(
            results_by_link[second_link.pk].pk,
            second_analytics.pk,
        )

    def test_reaggregate_many_returns_empty_list_for_empty_input(self):
        results = self.service.reaggregate_many(
            [],
            organization_id=self.organization_id,
        )

        self.assertEqual(results, [])

    def test_reaggregate_many_normalizes_currency(self):
        self.create_event(
            event_type="payment_succeeded",
            amount=Decimal("75.00"),
            currency="NGN",
        )

        results = self.service.reaggregate_many(
            [self.payment_link.pk],
            organization_id=self.organization_id,
            currency=" ngn ",
        )

        self.assertEqual(results[0].total_amount, Decimal("75.00"))
        self.assertEqual(results[0].currency, "NGN")

    def test_get_aggregation_candidates_validates_limit(self):
        self.assert_validation_error(
            lambda: self.service.get_aggregation_candidates(
                self.organization_id,
                limit=-1,
            ),
            "limit",
        )

    def test_get_aggregation_candidates_validates_current_version(self):
        self.assert_validation_error(
            lambda: self.service.get_aggregation_candidates(
                self.organization_id,
                current_version=0,
            ),
            "current_version",
        )

    def test_get_unaggregated_or_stale_validates_stale_interval(self):
        self.assert_validation_error(
            lambda: self.service.get_unaggregated_or_stale(
                self.organization_id,
                stale_after_seconds=-1,
            ),
            "stale_after_seconds",
        )

    def test_get_unaggregated_or_stale_rejects_boolean_stale_interval(self):
        self.assert_validation_error(
            lambda: self.service.get_unaggregated_or_stale(
                self.organization_id,
                stale_after_seconds=True,
            ),
            "stale_after_seconds",
        )

    def test_get_unaggregated_or_stale_validates_limit(self):
        self.assert_validation_error(
            lambda: self.service.get_unaggregated_or_stale(
                self.organization_id,
                limit=-1,
            ),
            "limit",
        )

    def test_get_unaggregated_or_stale_returns_unaggregated_records(self):
        result = self.service.get_unaggregated_or_stale(
            self.organization_id,
            context_id=self.context_id,
            now=timezone.now(),
        )

        self.assertIn(self.analytics.pk, result.values_list("pk", flat=True))

    def test_reaggregate_stale_recalculates_unaggregated_records(self):
        self.create_event(event_type="view")

        results = self.service.reaggregate_stale(
            self.organization_id,
            context_id=self.context_id,
            stale_after_seconds=3600,
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].total_views, 1)
        self.assertIsNotNone(results[0].last_aggregated_at)

    def test_get_summary_returns_compact_summary(self):
        self.analytics.total_views = 5
        self.analytics.total_clicks = 2
        self.analytics.total_amount = Decimal("100.00")
        self.analytics.currency = "NGN"
        self.analytics.save()

        summary = self.service.get_summary(
            self.analytics.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            summary["payment_link_id"],
            str(self.payment_link.pk),
        )
        self.assertEqual(summary["total_views"], 5)
        self.assertEqual(summary["total_clicks"], 2)
        self.assertEqual(summary["total_amount"], "100.00")
        self.assertEqual(summary["currency"], "NGN")
        self.assertTrue(summary["has_activity"])
        self.assertTrue(summary["has_monetary_activity"])

    def test_get_summary_rejects_record_outside_scope(self):
        with self.assertRaises(self.service.MODEL.DoesNotExist):
            self.service.get_summary(
                self.analytics.pk,
                organization_id=self.create_payment_link().organization_id,
            )

    def test_get_summary_for_payment_link_returns_summary(self):
        summary = self.service.get_summary_for_payment_link(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIsNotNone(summary)
        self.assertEqual(
            summary["payment_link_id"],
            str(self.payment_link.pk),
        )

    def test_get_summary_for_payment_link_returns_none_when_missing(self):
        payment_link = self.create_payment_link()

        summary = self.service.get_summary_for_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        self.assertIsNone(summary)

    def test_filter_analytics_normalizes_currency(self):
        self.analytics.currency = "NGN"
        self.analytics.total_amount = Decimal("100")
        self.analytics.save()

        results = self.service.filter_analytics(
            organization_id=self.organization_id,
            currency=" ngn ",
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_filter_analytics_rejects_reversed_first_event_range(self):
        now = timezone.now()

        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                first_event_from=now,
                first_event_to=now - timedelta(minutes=1),
            ),
            "first_event_to",
        )

    def test_filter_analytics_rejects_reversed_last_event_range(self):
        now = timezone.now()

        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                last_event_from=now,
                last_event_to=now - timedelta(minutes=1),
            ),
            "last_event_to",
        )

    def test_filter_analytics_rejects_reversed_last_payment_range(self):
        now = timezone.now()

        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                last_payment_from=now,
                last_payment_to=now - timedelta(minutes=1),
            ),
            "last_payment_to",
        )

    def test_filter_analytics_rejects_reversed_aggregation_range(self):
        now = timezone.now()

        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                aggregated_from=now,
                aggregated_to=now - timedelta(minutes=1),
            ),
            "aggregated_to",
        )

    def test_filter_analytics_rejects_negative_minimum_views(self):
        self.assert_validation_error(
            lambda: self.service.filter_analytics(minimum_views=-1),
            "minimum_views",
        )

    def test_filter_analytics_rejects_boolean_minimum_unique_visitors(self):
        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                minimum_unique_visitors=True
            ),
            "minimum_unique_visitors",
        )

    def test_filter_analytics_rejects_non_integer_minimum_views(self):
        self.assert_validation_error(
            lambda: self.service.filter_analytics(minimum_views=1.5),
            "minimum_views",
        )

    def test_filter_analytics_rejects_non_decimal_minimum_amount(self):
        self.assert_validation_error(
            lambda: self.service.filter_analytics(minimum_amount=100),
            "minimum_amount",
        )

    def test_filter_analytics_rejects_negative_minimum_amount(self):
        self.assert_validation_error(
            lambda: self.service.filter_analytics(
                minimum_amount=Decimal("-1")
            ),
            "minimum_amount",
        )

    def test_filter_analytics_passes_filters_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "filter_analytics",
            return_value="filtered",
        ) as selector:
            result = self.service.filter_analytics(
                organization_id=self.organization_id,
                context_id=self.context_id,
                payment_link_ids=[self.payment_link.pk],
                currency=" ngn ",
                has_activity=True,
                has_monetary_activity=False,
                is_stale=True,
                minimum_views=5,
                minimum_unique_visitors=2,
                minimum_amount=Decimal("10"),
                optimize=False,
            )

        self.assertEqual(result, "filtered")
        selector.assert_called_once()
        kwargs = selector.call_args.kwargs
        self.assertEqual(kwargs["currency"], "NGN")
        self.assertEqual(kwargs["minimum_views"], 5)
        self.assertEqual(kwargs["minimum_unique_visitors"], 2)
        self.assertEqual(kwargs["minimum_amount"], Decimal("10"))
        self.assertFalse(kwargs["optimize"])

    def test_get_by_organization_scopes_to_organization(self):
        results = self.service.get_by_organization(
            self.organization_id,
            optimize=False,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_by_context_scopes_to_context(self):
        results = self.service.get_by_context(
            self.organization_id,
            self.context_id,
            optimize=False,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_for_payment_links_returns_requested_records(self):
        results = self.service.get_for_payment_links(
            [self.payment_link.pk],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(list(results), [self.analytics])

    def test_get_active_analytics_returns_records_with_activity(self):
        self.analytics.total_views = 1
        self.analytics.save()

        results = self.service.get_active_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_inactive_analytics_returns_records_without_activity(self):
        results = self.service.get_inactive_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_with_monetary_activity_normalizes_currency(self):
        self.analytics.total_amount = Decimal("50.00")
        self.analytics.currency = "NGN"
        self.analytics.save()

        results = self.service.get_with_monetary_activity(
            self.organization_id,
            context_id=self.context_id,
            currency=" ngn ",
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_stale_analytics_returns_never_aggregated_records(self):
        results = self.service.get_stale_analytics(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_recently_aggregated_returns_records_after_timestamp(self):
        timestamp = timezone.now() - timedelta(minutes=5)
        self.service.mark_aggregated(
            self.analytics.pk,
            organization_id=self.organization_id,
            at=timezone.now(),
        )

        results = self.service.get_recently_aggregated(
            self.organization_id,
            context_id=self.context_id,
            since=timestamp,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_never_aggregated_returns_unaggregated_records(self):
        results = self.service.get_never_aggregated(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, results.values_list("pk", flat=True))

    def test_get_recent_activity_validates_limit(self):
        self.assert_validation_error(
            lambda: self.service.get_recent_activity(
                self.organization_id,
                limit=-1,
            ),
            "limit",
        )

    def test_get_recent_payments_validates_limit(self):
        self.assert_validation_error(
            lambda: self.service.get_recent_payments(
                self.organization_id,
                limit=-1,
            ),
            "limit",
        )

    def test_top_metric_methods_validate_limit(self):
        methods = (
            self.service.get_top_by_metric,
            self.service.get_top_by_views,
            self.service.get_top_by_unique_visitors,
            self.service.get_top_by_successful_payments,
            self.service.get_top_by_revenue,
        )

        for method in methods:
            with self.subTest(method=method.__name__):
                kwargs = {"limit": -1}
                args = [self.organization_id]

                if method == self.service.get_top_by_metric:
                    args.append("total_views")

                self.assert_validation_error(
                    lambda method=method, args=args, kwargs=kwargs: method(
                        *args,
                        **kwargs,
                    ),
                    "limit",
                )

    def test_get_top_by_metric_delegates_metric_and_scope(self):
        with patch.object(
            self.service.SELECTOR,
            "get_top_by_metric",
            return_value="top",
        ) as selector:
            result = self.service.get_top_by_metric(
                self.organization_id,
                "total_views",
                context_id=self.context_id,
                limit=5,
            )

        self.assertEqual(result, "top")
        selector.assert_called_once_with(
            self.organization_id,
            "total_views",
            context_id=self.context_id,
            limit=5,
        )

    def test_get_by_aggregation_version_rejects_zero(self):
        self.assert_validation_error(
            lambda: self.service.get_by_aggregation_version(
                self.organization_id,
                0,
            ),
            "aggregation_version",
        )

    def test_get_by_aggregation_version_rejects_boolean(self):
        self.assert_validation_error(
            lambda: self.service.get_by_aggregation_version(
                self.organization_id,
                True,
            ),
            "aggregation_version",
        )

    def test_get_outdated_aggregation_versions_rejects_invalid_version(self):
        self.assert_validation_error(
            lambda: self.service.get_outdated_aggregation_versions(
                self.organization_id,
                0,
            ),
            "current_version",
        )

    def test_get_analytics_for_reporting_normalizes_currency(self):
        with patch.object(
            self.service.SELECTOR,
            "get_analytics_for_reporting",
            return_value="reporting",
        ) as selector:
            result = self.service.get_analytics_for_reporting(
                self.organization_id,
                currency=" ngn ",
            )

        self.assertEqual(result, "reporting")
        self.assertEqual(
            selector.call_args.kwargs["currency"],
            "NGN",
        )

    def test_get_queryset_for_export_normalizes_currency(self):
        with patch.object(
            self.service.SELECTOR,
            "get_queryset_for_export",
            return_value="export",
        ) as selector:
            result = self.service.get_queryset_for_export(
                self.organization_id,
                currency=" usd ",
            )

        self.assertEqual(result, "export")
        self.assertEqual(
            selector.call_args.kwargs["currency"],
            "USD",
        )

    def test_get_for_reaggregation_validates_limit(self):
        self.assert_validation_error(
            lambda: self.service.get_for_reaggregation(
                self.organization_id,
                limit=-1,
            ),
            "limit",
        )

    def test_get_for_reaggregation_validates_current_version(self):
        self.assert_validation_error(
            lambda: self.service.get_for_reaggregation(
                self.organization_id,
                current_version=0,
            ),
            "current_version",
        )

    def test_get_latest_event_timestamps_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "get_latest_event_timestamps",
            return_value="timestamps",
        ) as selector:
            result = self.service.get_latest_event_timestamps(
                self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result, "timestamps")
        selector.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_get_payment_performance_normalizes_currency(self):
        with patch.object(
            self.service.SELECTOR,
            "get_payment_performance",
            return_value="performance",
        ) as selector:
            result = self.service.get_payment_performance(
                self.organization_id,
                currency=" usd ",
            )

        self.assertEqual(result, "performance")
        self.assertEqual(
            selector.call_args.kwargs["currency"],
            "USD",
        )

    def test_get_engagement_performance_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "get_engagement_performance",
            return_value="engagement",
        ) as selector:
            result = self.service.get_engagement_performance(
                self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result, "engagement")
        selector.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_get_conversion_performance_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "get_conversion_performance",
            return_value="conversion",
        ) as selector:
            result = self.service.get_conversion_performance(
                self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result, "conversion")
        selector.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_aggregate_reporting_methods_delegate_to_selector(self):
        methods = (
            ("get_currency_totals", "get_currency_totals"),
            ("get_aggregate_totals", "get_aggregate_totals"),
            ("get_count", "get_count"),
            ("get_count_with_activity", "get_count_with_activity"),
            ("get_count_stale", "get_count_stale"),
        )

        for service_method_name, selector_method_name in methods:
            with self.subTest(method=service_method_name):
                with patch.object(
                    self.service.SELECTOR,
                    selector_method_name,
                    return_value="result",
                ) as selector:
                    result = getattr(
                        self.service,
                        service_method_name,
                    )(
                        self.organization_id,
                        context_id=self.context_id,
                    )

                self.assertEqual(result, "result")
                selector.assert_called_once_with(
                    self.organization_id,
                    context_id=self.context_id,
                )

    def test_exists_for_payment_link_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "exists_for_payment_link",
            return_value=True,
        ) as selector:
            result = self.service.exists_for_payment_link(
                self.payment_link.pk,
                organization_id=self.organization_id,
            )

        self.assertTrue(result)
        selector.assert_called_once_with(
            self.payment_link.pk,
            organization_id=self.organization_id,
        )

    def test_get_payment_links_with_analytics_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "get_payment_links_with_analytics",
            return_value="payment-links",
        ) as selector:
            result = self.service.get_payment_links_with_analytics(
                self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result, "payment-links")
        selector.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_get_summary_values_delegates_to_selector(self):
        with patch.object(
            self.service.SELECTOR,
            "get_summary_values",
            return_value="summaries",
        ) as selector:
            result = self.service.get_summary_values(
                self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result, "summaries")
        selector.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_get_currency_totals_returns_grouped_totals(self):
        self.analytics.total_amount = Decimal("100.00")
        self.analytics.currency = "NGN"
        self.analytics.save()

        results = list(
            self.service.get_currency_totals(
                self.organization_id,
                context_id=self.context_id,
            )
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["currency"], "NGN")
        self.assertEqual(results[0]["total_amount"], Decimal("100.00"))

    def test_get_aggregate_totals_returns_aggregated_counters(self):
        self.analytics.total_views = 10
        self.analytics.total_clicks = 4
        self.analytics.total_successful_payments = 2
        self.analytics.total_amount = Decimal("250.00")
        self.analytics.save()

        totals = self.service.get_aggregate_totals(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(totals["total_views"], 10)
        self.assertEqual(totals["total_clicks"], 4)
        self.assertEqual(totals["total_successful_payments"], 2)
        self.assertEqual(totals["total_amount"], Decimal("250.00"))

    def test_get_count_returns_records_in_scope(self):
        self.assertEqual(
            self.service.get_count(
                self.organization_id,
                context_id=self.context_id,
            ),
            1,
        )

    def test_get_count_with_activity_counts_active_records(self):
        self.analytics.total_views = 1
        self.analytics.save()

        self.assertEqual(
            self.service.get_count_with_activity(
                self.organization_id,
                context_id=self.context_id,
            ),
            1,
        )

    def test_get_count_stale_counts_never_aggregated_records(self):
        self.assertEqual(
            self.service.get_count_stale(
                self.organization_id,
                context_id=self.context_id,
            ),
            1,
        )

    def test_get_queryset_for_export_returns_queryset(self):
        queryset = self.service.get_queryset_for_export(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, queryset.values_list("pk", flat=True))

    def test_get_for_reaggregation_returns_unaggregated_record(self):
        queryset = self.service.get_for_reaggregation(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.analytics.pk, queryset.values_list("pk", flat=True))