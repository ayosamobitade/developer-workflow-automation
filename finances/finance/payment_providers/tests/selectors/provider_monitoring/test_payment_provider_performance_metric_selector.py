from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_performance_metric import (
    PaymentProviderPerformanceMetric,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_performance_metric_selector import (
    PaymentProviderPerformanceMetricSelector,
)
from core.finance.payment_providers.tests.factories.provider_monitoring.payment_provider_performance_metric_factory import (
    PaymentProviderPerformanceMetricFactory,
)


class PaymentProviderPerformanceMetricSelectorTest(TestCase):
    """Tests for PaymentProviderPerformanceMetricSelector."""

    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now()

        cls.metric_one = PaymentProviderPerformanceMetricFactory.create(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("120.50000000"),
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
            source="health_monitor",
            measurement_key="api_latency",
            measured_at=cls.now - timedelta(hours=3),
            metadata={"region": "lagos", "endpoint": "/payments"},
        )

        cls.metric_two = PaymentProviderPerformanceMetricFactory.create(
            provider=cls.metric_one.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("90.00000000"),
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
            source="health_monitor",
            measurement_key="api_latency",
            measured_at=cls.now - timedelta(hours=1),
            metadata={"region": "lagos", "endpoint": "/payments"},
        )

        cls.metric_three = PaymentProviderPerformanceMetricFactory.create(
            provider=cls.metric_one.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            value=Decimal("98.50000000"),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
            source="transaction_processor",
            measurement_key="success_rate",
            measured_at=cls.now - timedelta(minutes=30),
            metadata={"region": "lagos"},
        )

        cls.metric_four = PaymentProviderPerformanceMetricFactory.create(
            metric_type=PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE,
            value=Decimal("1.50000000"),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
            environment=PaymentProviderPerformanceMetric.Environment.TEST,
            source="integration",
            measurement_key="failure_rate",
            measured_at=cls.now - timedelta(minutes=15),
            metadata={},
        )

        cls.metric_five = PaymentProviderPerformanceMetricFactory.create(
            provider=cls.metric_four.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="queue_depth",
            value=Decimal("15.00000000"),
            unit=PaymentProviderPerformanceMetric.Unit.CUSTOM,
            custom_unit="operations",
            environment=PaymentProviderPerformanceMetric.Environment.TEST,
            source="custom_monitor",
            measurement_key="queue_depth",
            measured_at=cls.now - timedelta(minutes=10),
            metadata={"region": "abuja", "queue": "payments"},
        )

    def setUp(self):
        self.selector = PaymentProviderPerformanceMetricSelector
        self.provider = self.metric_one.provider
        self.other_provider = self.metric_four.provider

    def test_get_queryset_returns_queryset(self):
        queryset = self.selector.get_queryset()

        self.assertIsInstance(queryset, QuerySet)
        self.assertEqual(queryset.model, PaymentProviderPerformanceMetric)

    def test_get_queryset_selects_provider_by_default(self):
        queryset = self.selector.get_queryset()

        self.assertIn("provider", queryset.query.select_related)

    def test_get_queryset_can_exclude_provider_relationship(self):
        queryset = self.selector.get_queryset(include_provider=False)

        self.assertFalse(queryset.query.select_related)

    def test_get_all_returns_all_metrics(self):
        self.assertEqual(
            self.selector.get_all().count(),
            PaymentProviderPerformanceMetric.objects.count(),
        )

    def test_get_all_uses_default_ordering(self):
        metrics = list(self.selector.get_all())

        self.assertEqual(
            metrics,
            sorted(
                metrics,
                key=lambda metric: (
                    metric.measured_at,
                    metric.recorded_at,
                ),
                reverse=True,
            ),
        )

    def test_get_by_id_accepts_uuid(self):
        result = self.selector.get_by_id(self.metric_one.id)

        self.assertEqual(result, self.metric_one)

    def test_get_by_id_accepts_uuid_string(self):
        result = self.selector.get_by_id(str(self.metric_one.id))

        self.assertEqual(result, self.metric_one)

    def test_get_by_id_returns_none_for_invalid_uuid(self):
        self.assertIsNone(self.selector.get_by_id("invalid-uuid"))

    def test_get_by_id_returns_none_for_unknown_uuid(self):
        self.assertIsNone(self.selector.get_by_id(uuid4()))

    def test_get_by_id_or_raise_returns_metric(self):
        result = self.selector.get_by_id_or_raise(self.metric_one.id)

        self.assertEqual(result, self.metric_one)

    def test_get_by_id_or_raise_raises_for_invalid_uuid(self):
        with self.assertRaises(
            PaymentProviderPerformanceMetric.DoesNotExist
        ):
            self.selector.get_by_id_or_raise("invalid-uuid")

    def test_get_by_id_or_raise_raises_for_unknown_uuid(self):
        with self.assertRaises(
            PaymentProviderPerformanceMetric.DoesNotExist
        ):
            self.selector.get_by_id_or_raise(uuid4())

    def test_get_for_provider_returns_only_provider_metrics(self):
        results = self.selector.get_for_provider(self.provider.id)

        self.assertGreater(results.count(), 0)
        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_for_provider_accepts_provider_uuid_string(self):
        results = self.selector.get_for_provider(str(self.provider.id))

        self.assertTrue(results.exists())

    def test_get_for_provider_returns_empty_for_invalid_provider_id(self):
        self.assertFalse(
            self.selector.get_for_provider("invalid-uuid").exists()
        )

    def test_get_for_provider_respects_limit(self):
        results = self.selector.get_for_provider(self.provider.id, limit=1)

        self.assertEqual(results.count(), 1)

    def test_get_for_provider_and_type_filters_both_fields(self):
        results = self.selector.get_for_provider_and_type(
            self.provider.id,
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(results.count(), 2)
        self.assertTrue(
            all(
                metric.provider_id == self.provider.id
                and metric.metric_type
                == PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
                for metric in results
            )
        )

    def test_get_for_provider_and_type_respects_limit(self):
        results = self.selector.get_for_provider_and_type(
            self.provider.id,
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_latest_for_provider_returns_newest_measurement(self):
        result = self.selector.get_latest_for_provider(self.provider.id)

        self.assertEqual(result, self.metric_three)

    def test_get_latest_for_provider_returns_none_for_invalid_id(self):
        self.assertIsNone(
            self.selector.get_latest_for_provider("invalid-uuid")
        )

    def test_get_latest_for_providers_returns_matching_providers(self):
        results = self.selector.get_latest_for_providers(
            [self.provider.id, self.other_provider.id]
        )

        returned_provider_ids = {
            metric.provider_id for metric in results
        }

        self.assertEqual(
            returned_provider_ids,
            {self.provider.id, self.other_provider.id},
        )

    def test_get_latest_for_providers_accepts_uuid_strings(self):
        results = self.selector.get_latest_for_providers(
            [str(self.provider.id)]
        )

        self.assertTrue(results.exists())

    def test_get_latest_for_providers_discards_invalid_ids(self):
        results = self.selector.get_latest_for_providers(
            ["invalid-uuid", self.provider.id]
        )

        self.assertTrue(results.exists())
        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_latest_for_providers_returns_empty_for_invalid_ids(self):
        results = self.selector.get_latest_for_providers(["invalid-uuid"])

        self.assertFalse(results.exists())

    def test_get_latest_for_providers_respects_limit(self):
        results = self.selector.get_latest_for_providers(
            [self.provider.id, self.other_provider.id],
            limit=2,
        )

        self.assertEqual(results.count(), 2)

    def test_get_latest_for_provider_and_type_returns_latest_match(self):
        result = self.selector.get_latest_for_provider_and_type(
            self.provider.id,
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(result, self.metric_two)

    def test_get_latest_for_provider_and_type_returns_none_when_missing(self):
        result = self.selector.get_latest_for_provider_and_type(
            self.provider.id,
            PaymentProviderPerformanceMetric.MetricType.CPU_USAGE,
        )

        self.assertIsNone(result)

    def test_get_latest_per_metric_type_returns_one_per_type(self):
        results = list(
            self.selector.get_latest_per_metric_type(
                provider_id=self.provider.id
            )
        )

        metric_types = [metric.metric_type for metric in results]

        self.assertEqual(len(metric_types), len(set(metric_types)))
        self.assertIn(
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            metric_types,
        )
        self.assertIn(
            PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            metric_types,
        )

    def test_get_latest_per_metric_type_filters_environment(self):
        results = self.selector.get_latest_per_metric_type(
            provider_id=self.provider.id,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
        )

        self.assertTrue(
            all(
                metric.environment
                == PaymentProviderPerformanceMetric.Environment.LIVE
                for metric in results
            )
        )

    def test_get_latest_per_metric_type_returns_empty_for_invalid_provider(self):
        results = self.selector.get_latest_per_metric_type(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_get_by_metric_type_returns_matching_metrics(self):
        results = self.selector.get_by_metric_type(
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
        )

        self.assertEqual(results.count(), 2)
        self.assertTrue(
            all(
                metric.metric_type
                == PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
                for metric in results
            )
        )

    def test_get_by_metric_type_respects_limit(self):
        results = self.selector.get_by_metric_type(
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_by_metric_types_returns_matching_types(self):
        results = self.selector.get_by_metric_types(
            [
                PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ]
        )

        self.assertEqual(results.count(), 3)

    def test_get_by_metric_types_accepts_single_string(self):
        results = self.selector.get_by_metric_types(
            PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_get_by_metric_types_ignores_invalid_choices(self):
        results = self.selector.get_by_metric_types(
            [
                "invalid_metric_type",
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ]
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_get_by_metric_types_returns_empty_when_all_choices_invalid(self):
        results = self.selector.get_by_metric_types(["invalid_metric_type"])

        self.assertFalse(results.exists())

    def test_get_by_metric_types_respects_limit(self):
        results = self.selector.get_by_metric_types(
            [
                PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ],
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_by_environment_returns_matching_metrics(self):
        results = self.selector.get_by_environment(
            PaymentProviderPerformanceMetric.Environment.LIVE
        )

        self.assertGreater(results.count(), 0)
        self.assertTrue(
            all(
                metric.environment
                == PaymentProviderPerformanceMetric.Environment.LIVE
                for metric in results
            )
        )

    def test_get_by_environment_respects_limit(self):
        results = self.selector.get_by_environment(
            PaymentProviderPerformanceMetric.Environment.LIVE,
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_by_environments_returns_matching_metrics(self):
        results = self.selector.get_by_environments(
            [
                PaymentProviderPerformanceMetric.Environment.LIVE,
                PaymentProviderPerformanceMetric.Environment.TEST,
            ]
        )

        self.assertEqual(results.count(), 5)

    def test_get_by_environments_accepts_single_string(self):
        results = self.selector.get_by_environments(
            PaymentProviderPerformanceMetric.Environment.TEST
        )

        self.assertEqual(results.count(), 2)

    def test_get_by_environments_returns_empty_for_invalid_choices(self):
        results = self.selector.get_by_environments(["invalid_environment"])

        self.assertFalse(results.exists())

    def test_get_by_environments_respects_limit(self):
        results = self.selector.get_by_environments(
            [
                PaymentProviderPerformanceMetric.Environment.LIVE,
                PaymentProviderPerformanceMetric.Environment.TEST,
            ],
            limit=2,
        )

        self.assertEqual(results.count(), 2)

    def test_get_by_source_normalizes_whitespace(self):
        results = self.selector.get_by_source(" health_monitor ")

        self.assertEqual(results.count(), 2)

    def test_get_by_source_returns_empty_for_blank_source(self):
        results = self.selector.get_by_source("   ")

        self.assertFalse(results.exists())

    def test_get_by_source_respects_limit(self):
        results = self.selector.get_by_source("health_monitor", limit=1)

        self.assertEqual(results.count(), 1)

    def test_get_by_measurement_key_normalizes_whitespace(self):
        results = self.selector.get_by_measurement_key(" api_latency ")

        self.assertEqual(results.count(), 2)

    def test_get_by_measurement_key_returns_empty_for_blank_key(self):
        results = self.selector.get_by_measurement_key(" ")

        self.assertFalse(results.exists())

    def test_get_by_measurement_key_respects_limit(self):
        results = self.selector.get_by_measurement_key(
            "api_latency",
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_by_metric_name_is_case_insensitive(self):
        metric = PaymentProviderPerformanceMetricFactory.create(
            provider=self.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="Database Connections",
            unit=PaymentProviderPerformanceMetric.Unit.NONE,
            value=Decimal("10"),
            measured_at=self.now,
        )

        results = self.selector.get_by_metric_name("database connections")

        self.assertIn(metric, results)

    def test_get_by_metric_name_returns_empty_for_blank_name(self):
        results = self.selector.get_by_metric_name(" ")

        self.assertFalse(results.exists())

    def test_get_by_metric_name_respects_limit(self):
        results = self.selector.get_by_metric_name(
            self.metric_one.metric_name or "Response Time",
            limit=1,
        )

        self.assertLessEqual(results.count(), 1)

    def test_get_by_unit_returns_matching_metrics(self):
        results = self.selector.get_by_unit(
            PaymentProviderPerformanceMetric.Unit.MILLISECONDS
        )

        self.assertEqual(results.count(), 2)

    def test_get_by_unit_respects_limit(self):
        results = self.selector.get_by_unit(
            PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_get_custom_metrics_returns_custom_metrics(self):
        results = self.selector.get_custom_metrics()

        self.assertIn(self.metric_five, results)
        self.assertTrue(
            all(
                metric.metric_type
                == PaymentProviderPerformanceMetric.MetricType.CUSTOM
                for metric in results
            )
        )

    def test_get_custom_metrics_can_filter_provider(self):
        results = self.selector.get_custom_metrics(
            provider_id=self.other_provider.id
        )

        self.assertEqual(list(results), [self.metric_five])

    def test_get_custom_metrics_returns_empty_for_invalid_provider(self):
        results = self.selector.get_custom_metrics(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_get_custom_metrics_respects_limit(self):
        results = self.selector.get_custom_metrics(limit=1)

        self.assertEqual(results.count(), 1)

    def test_get_percentage_metrics_returns_percentage_metric_types(self):
        results = self.selector.get_percentage_metrics()

        expected_types = {
            PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE,
            PaymentProviderPerformanceMetric.MetricType.ERROR_RATE,
            PaymentProviderPerformanceMetric.MetricType.AVAILABILITY,
        }

        self.assertTrue(results.exists())
        self.assertTrue(
            all(metric.metric_type in expected_types for metric in results)
        )

    def test_get_percentage_metrics_can_filter_provider(self):
        results = self.selector.get_percentage_metrics(
            provider_id=self.provider.id
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_get_percentage_metrics_returns_empty_for_invalid_provider(self):
        results = self.selector.get_percentage_metrics(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_get_percentage_metrics_respects_limit(self):
        results = self.selector.get_percentage_metrics(limit=1)

        self.assertEqual(results.count(), 1)

    def test_get_measured_between_includes_boundary_timestamps(self):
        start = self.metric_one.measured_at
        end = self.metric_two.measured_at

        results = self.selector.get_measured_between(start, end)

        self.assertIn(self.metric_one, results)
        self.assertIn(self.metric_two, results)
        self.assertNotIn(self.metric_three, results)

    def test_get_measured_between_can_filter_provider(self):
        results = self.selector.get_measured_between(
            self.now - timedelta(days=1),
            self.now,
            provider_id=self.provider.id,
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_measured_between_returns_empty_for_reversed_range(self):
        results = self.selector.get_measured_between(
            self.metric_two.measured_at,
            self.metric_one.measured_at,
        )

        self.assertFalse(results.exists())

    def test_get_measured_between_returns_empty_for_invalid_range(self):
        results = self.selector.get_measured_between(
            "invalid",
            self.now,
        )

        self.assertFalse(results.exists())

    def test_get_measured_between_returns_empty_for_invalid_provider(self):
        results = self.selector.get_measured_between(
            self.now - timedelta(days=1),
            self.now,
            provider_id="invalid-uuid",
        )

        self.assertFalse(results.exists())

    def test_get_recorded_between_includes_recording_timestamp(self):
        start = self.metric_one.recorded_at - timedelta(seconds=1)
        end = self.metric_one.recorded_at + timedelta(seconds=1)

        results = self.selector.get_recorded_between(start, end)

        self.assertIn(self.metric_one, results)

    def test_get_recorded_between_can_filter_provider(self):
        start = self.metric_one.recorded_at - timedelta(seconds=1)
        end = timezone.now() + timedelta(seconds=1)

        results = self.selector.get_recorded_between(
            start,
            end,
            provider_id=self.provider.id,
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_recorded_between_returns_empty_for_reversed_range(self):
        results = self.selector.get_recorded_between(
            self.metric_two.recorded_at,
            self.metric_one.recorded_at - timedelta(days=1),
        )

        self.assertFalse(results.exists())

    def test_get_measured_since_returns_measurements_after_timestamp(self):
        cutoff = self.now - timedelta(hours=2)

        results = self.selector.get_measured_since(cutoff)

        self.assertIn(self.metric_two, results)
        self.assertIn(self.metric_three, results)
        self.assertNotIn(self.metric_one, results)

    def test_get_measured_since_can_filter_provider(self):
        results = self.selector.get_measured_since(
            self.now - timedelta(days=1),
            provider_id=self.provider.id,
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_measured_since_returns_empty_for_invalid_timestamp(self):
        results = self.selector.get_measured_since("invalid")

        self.assertFalse(results.exists())

    def test_get_measured_before_returns_measurements_before_timestamp(self):
        cutoff = self.now - timedelta(hours=2)

        results = self.selector.get_measured_before(cutoff)

        self.assertIn(self.metric_one, results)
        self.assertNotIn(self.metric_two, results)

    def test_get_measured_before_can_filter_provider(self):
        results = self.selector.get_measured_before(
            self.now,
            provider_id=self.provider.id,
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_measured_before_returns_empty_for_invalid_timestamp(self):
        results = self.selector.get_measured_before("invalid")

        self.assertFalse(results.exists())

    def test_get_recent_returns_measurements_within_hours(self):
        results = self.selector.get_recent(hours=2)

        self.assertIn(self.metric_two, results)
        self.assertIn(self.metric_three, results)
        self.assertNotIn(self.metric_one, results)

    def test_get_recent_can_filter_provider(self):
        results = self.selector.get_recent(
            hours=24,
            provider_id=self.provider.id,
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_recent_can_filter_metric_type(self):
        results = self.selector.get_recent(
            hours=24,
            metric_type=PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_get_recent_returns_empty_for_negative_hours(self):
        results = self.selector.get_recent(hours=-1)

        self.assertFalse(results.exists())

    def test_get_recent_returns_empty_for_non_integer_hours(self):
        results = self.selector.get_recent(hours=1.5)

        self.assertFalse(results.exists())

    def test_get_recent_for_provider_returns_recent_metrics(self):
        results = self.selector.get_recent_for_provider(
            self.provider.id,
            hours=2,
        )

        self.assertIn(self.metric_two, results)
        self.assertIn(self.metric_three, results)
        self.assertNotIn(self.metric_one, results)

    def test_get_recent_for_provider_respects_limit(self):
        results = self.selector.get_recent_for_provider(
            self.provider.id,
            hours=24,
            limit=1,
        )

        self.assertEqual(results.count(), 1)

    def test_filter_metrics_filters_by_provider(self):
        results = self.selector.filter_metrics(
            provider_id=self.provider.id
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_filter_metrics_filters_by_multiple_providers(self):
        results = self.selector.filter_metrics(
            provider_ids=[self.provider.id, self.other_provider.id]
        )

        self.assertEqual(results.count(), 5)

    def test_filter_metrics_returns_empty_for_invalid_provider(self):
        results = self.selector.filter_metrics(provider_id="invalid-uuid")

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_invalid_provider_list(self):
        results = self.selector.filter_metrics(
            provider_ids=["invalid-uuid"]
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_filters_by_metric_type(self):
        results = self.selector.filter_metrics(
            metric_type=PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_filter_metrics_filters_by_multiple_metric_types(self):
        results = self.selector.filter_metrics(
            metric_types=[
                PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ]
        )

        self.assertEqual(results.count(), 3)

    def test_filter_metrics_returns_empty_for_invalid_metric_types(self):
        results = self.selector.filter_metrics(
            metric_types=["invalid_metric_type"]
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_filters_by_metric_name(self):
        metric = PaymentProviderPerformanceMetricFactory.create(
            provider=self.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="Database Connections",
            value=Decimal("12"),
            measured_at=self.now,
        )

        results = self.selector.filter_metrics(
            metric_name="database connections"
        )

        self.assertIn(metric, results)

    def test_filter_metrics_filters_by_metric_name_contains(self):
        metric = PaymentProviderPerformanceMetricFactory.create(
            provider=self.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="Database Connections",
            value=Decimal("12"),
            measured_at=self.now,
        )

        results = self.selector.filter_metrics(
            metric_name_contains="connections"
        )

        self.assertIn(metric, results)

    def test_filter_metrics_filters_by_environment(self):
        results = self.selector.filter_metrics(
            environment=PaymentProviderPerformanceMetric.Environment.TEST
        )

        self.assertEqual(results.count(), 2)

    def test_filter_metrics_filters_by_multiple_environments(self):
        results = self.selector.filter_metrics(
            environments=[
                PaymentProviderPerformanceMetric.Environment.LIVE,
                PaymentProviderPerformanceMetric.Environment.TEST,
            ]
        )

        self.assertEqual(results.count(), 5)

    def test_filter_metrics_returns_empty_for_invalid_environments(self):
        results = self.selector.filter_metrics(
            environments=["invalid_environment"]
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_filters_by_unit(self):
        results = self.selector.filter_metrics(
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS
        )

        self.assertEqual(results.count(), 2)

    def test_filter_metrics_filters_by_multiple_units(self):
        results = self.selector.filter_metrics(
            units=[
                PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
                PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
            ]
        )

        self.assertEqual(results.count(), 3)

    def test_filter_metrics_returns_empty_for_invalid_units(self):
        results = self.selector.filter_metrics(units=["invalid_unit"])

        self.assertFalse(results.exists())

    def test_filter_metrics_normalizes_source(self):
        results = self.selector.filter_metrics(source=" HEALTH_MONITOR ")

        self.assertEqual(results.count(), 2)

    def test_filter_metrics_filters_source_contains(self):
        results = self.selector.filter_metrics(
            source_contains="transaction"
        )

        self.assertEqual(list(results), [self.metric_three])

    def test_filter_metrics_filters_measurement_key(self):
        results = self.selector.filter_metrics(
            measurement_key="api_latency"
        )

        self.assertEqual(results.count(), 2)

    def test_filter_metrics_filters_measured_date_range(self):
        results = self.selector.filter_metrics(
            measured_from=self.metric_one.measured_at,
            measured_to=self.metric_two.measured_at,
        )

        self.assertEqual(
            set(results),
            {self.metric_one, self.metric_two},
        )

    def test_filter_metrics_filters_recorded_date_range(self):
        start = self.metric_one.recorded_at - timedelta(seconds=1)
        end = self.metric_one.recorded_at + timedelta(seconds=1)

        results = self.selector.filter_metrics(
            recorded_from=start,
            recorded_to=end,
        )

        self.assertIn(self.metric_one, results)

    def test_filter_metrics_returns_empty_for_reversed_measured_range(self):
        results = self.selector.filter_metrics(
            measured_from=self.metric_two.measured_at,
            measured_to=self.metric_one.measured_at,
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_reversed_recorded_range(self):
        results = self.selector.filter_metrics(
            recorded_from=self.metric_two.recorded_at,
            recorded_to=self.metric_one.recorded_at - timedelta(days=1),
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_invalid_measured_timestamp(self):
        results = self.selector.filter_metrics(measured_from="invalid")

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_invalid_recorded_timestamp(self):
        results = self.selector.filter_metrics(recorded_to="invalid")

        self.assertFalse(results.exists())

    def test_filter_metrics_filters_minimum_value(self):
        results = self.selector.filter_metrics(min_value="100")

        self.assertEqual(list(results), [self.metric_one])

    def test_filter_metrics_filters_maximum_value(self):
        results = self.selector.filter_metrics(max_value="100")

        self.assertEqual(
            set(results),
            {self.metric_two, self.metric_four, self.metric_five},
        )

    def test_filter_metrics_filters_value_range(self):
        results = self.selector.filter_metrics(
            min_value=Decimal("90"),
            max_value=Decimal("120.5"),
        )

        self.assertEqual(
            set(results),
            {self.metric_one, self.metric_two},
        )

    def test_filter_metrics_returns_empty_for_invalid_minimum_value(self):
        results = self.selector.filter_metrics(min_value="invalid")

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_invalid_maximum_value(self):
        results = self.selector.filter_metrics(max_value="invalid")

        self.assertFalse(results.exists())

    def test_filter_metrics_returns_empty_for_reversed_value_range(self):
        results = self.selector.filter_metrics(
            min_value=200,
            max_value=100,
        )

        self.assertFalse(results.exists())

    def test_filter_metrics_filters_metadata_contains(self):
        results = self.selector.filter_metrics(
            metadata_contains={"region": "lagos"}
        )

        self.assertEqual(
            set(results),
            {self.metric_one, self.metric_two, self.metric_three},
        )

    def test_filter_metrics_returns_empty_for_non_dictionary_metadata_filter(self):
        results = self.selector.filter_metrics(metadata_contains=["lagos"])

        self.assertFalse(results.exists())

    def test_filter_metrics_combines_multiple_filters(self):
        results = self.selector.filter_metrics(
            provider_id=self.provider.id,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
            source="health_monitor",
            min_value=Decimal("100"),
        )

        self.assertEqual(list(results), [self.metric_one])

    def test_search_matches_metric_name(self):
        metric = PaymentProviderPerformanceMetricFactory.create(
            provider=self.provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="Database Connections",
            value=Decimal("12"),
            measured_at=self.now,
        )

        results = self.selector.search("database connections")

        self.assertIn(metric, results)

    def test_search_matches_metric_type(self):
        results = self.selector.search("success_rate")

        self.assertIn(self.metric_three, results)

    def test_search_matches_source(self):
        results = self.selector.search("transaction_processor")

        self.assertEqual(list(results), [self.metric_three])

    def test_search_matches_measurement_key(self):
        results = self.selector.search("api_latency")

        self.assertEqual(results.count(), 2)

    def test_search_matches_custom_unit(self):
        results = self.selector.search("operations")

        self.assertIn(self.metric_five, results)

    def test_search_can_filter_provider(self):
        results = self.selector.search(
            "health_monitor",
            provider_id=self.provider.id,
        )

        self.assertEqual(results.count(), 2)

    def test_search_returns_empty_for_invalid_provider(self):
        results = self.selector.search(
            "health_monitor",
            provider_id="invalid-uuid",
        )

        self.assertFalse(results.exists())

    def test_search_returns_empty_for_blank_term(self):
        results = self.selector.search("   ")

        self.assertFalse(results.exists())

    def test_search_respects_limit(self):
        results = self.selector.search("response_time", limit=1)

        self.assertEqual(results.count(), 1)

    def test_get_metadata_value_returns_existing_value(self):
        result = self.selector.get_metadata_value(
            self.metric_one.id,
            "region",
        )

        self.assertEqual(result, "lagos")

    def test_get_metadata_value_returns_none_for_missing_key(self):
        result = self.selector.get_metadata_value(
            self.metric_one.id,
            "missing",
        )

        self.assertIsNone(result)

    def test_get_metadata_value_returns_none_for_unknown_metric(self):
        result = self.selector.get_metadata_value(uuid4(), "region")

        self.assertIsNone(result)

    def test_get_metadata_value_returns_none_for_invalid_metric_id(self):
        result = self.selector.get_metadata_value("invalid-uuid", "region")

        self.assertIsNone(result)

    def test_get_metadata_value_returns_none_for_blank_key(self):
        result = self.selector.get_metadata_value(self.metric_one.id, " ")

        self.assertIsNone(result)

    def test_get_by_metadata_returns_matching_metrics(self):
        results = self.selector.get_by_metadata("region", "lagos")

        self.assertEqual(
            set(results),
            {self.metric_one, self.metric_two, self.metric_three},
        )

    def test_get_by_metadata_can_filter_provider(self):
        results = self.selector.get_by_metadata(
            "region",
            "lagos",
            provider_id=self.provider.id,
        )

        self.assertEqual(
            set(results),
            {self.metric_one, self.metric_two, self.metric_three},
        )

    def test_get_by_metadata_returns_empty_for_blank_key(self):
        results = self.selector.get_by_metadata(" ", "lagos")

        self.assertFalse(results.exists())

    def test_get_by_metadata_returns_empty_for_invalid_provider(self):
        results = self.selector.get_by_metadata(
            "region",
            "lagos",
            provider_id="invalid-uuid",
        )

        self.assertFalse(results.exists())

    def test_get_with_metadata_returns_non_empty_metadata(self):
        results = self.selector.get_with_metadata()

        self.assertIn(self.metric_one, results)
        self.assertIn(self.metric_two, results)
        self.assertNotIn(self.metric_four, results)

    def test_get_with_metadata_can_filter_provider(self):
        results = self.selector.get_with_metadata(
            provider_id=self.provider.id
        )

        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_with_metadata_returns_empty_for_invalid_provider(self):
        results = self.selector.get_with_metadata(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_get_without_metadata_returns_empty_metadata(self):
        results = self.selector.get_without_metadata()

        self.assertIn(self.metric_four, results)
        self.assertNotIn(self.metric_one, results)

    def test_get_without_metadata_can_filter_provider(self):
        results = self.selector.get_without_metadata(
            provider_id=self.other_provider.id
        )

        self.assertEqual(list(results), [self.metric_four])

    def test_get_without_metadata_returns_empty_for_invalid_provider(self):
        results = self.selector.get_without_metadata(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_get_provider_metric_counts_groups_by_provider(self):
        results = list(self.selector.get_provider_metric_counts())

        counts = {
            item["provider_id"]: item["metric_count"]
            for item in results
        }

        self.assertEqual(counts[self.provider.id], 3)
        self.assertEqual(counts[self.other_provider.id], 2)

    def test_get_metric_type_counts_groups_by_type(self):
        results = list(self.selector.get_metric_type_counts())

        counts = {
            item["metric_type"]: item["metric_count"]
            for item in results
        }

        self.assertEqual(
            counts[PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME],
            2,
        )
        self.assertEqual(
            counts[PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE],
            1,
        )

    def test_get_metric_type_counts_can_filter_provider(self):
        results = list(
            self.selector.get_metric_type_counts(
                provider_id=self.provider.id
            )
        )

        self.assertEqual(sum(item["metric_count"] for item in results), 3)

    def test_get_metric_type_counts_returns_empty_for_invalid_provider(self):
        results = self.selector.get_metric_type_counts(
            provider_id="invalid-uuid"
        )

        self.assertEqual(list(results), [])

    def test_get_environment_counts_groups_by_environment(self):
        results = list(self.selector.get_environment_counts())

        counts = {
            item["environment"]: item["metric_count"]
            for item in results
        }

        self.assertEqual(
            counts[PaymentProviderPerformanceMetric.Environment.LIVE],
            3,
        )
        self.assertEqual(
            counts[PaymentProviderPerformanceMetric.Environment.TEST],
            2,
        )

    def test_get_environment_counts_can_filter_provider(self):
        results = list(
            self.selector.get_environment_counts(
                provider_id=self.provider.id
            )
        )

        self.assertEqual(sum(item["metric_count"] for item in results), 3)

    def test_get_environment_counts_returns_empty_for_invalid_provider(self):
        results = self.selector.get_environment_counts(
            provider_id="invalid-uuid"
        )

        self.assertEqual(list(results), [])

    def test_get_source_counts_groups_by_source(self):
        results = list(self.selector.get_source_counts())

        counts = {
            item["source"]: item["metric_count"]
            for item in results
        }

        self.assertEqual(counts["health_monitor"], 2)
        self.assertEqual(counts["transaction_processor"], 1)

    def test_get_source_counts_can_filter_provider(self):
        results = list(
            self.selector.get_source_counts(
                provider_id=self.provider.id
            )
        )

        self.assertEqual(sum(item["metric_count"] for item in results), 3)

    def test_get_source_counts_returns_empty_for_invalid_provider(self):
        results = self.selector.get_source_counts(
            provider_id="invalid-uuid"
        )

        self.assertEqual(list(results), [])

    def test_get_aggregate_statistics_returns_expected_values(self):
        statistics = self.selector.get_aggregate_statistics(
            self.selector.filter_metrics(
                provider_id=self.provider.id
            )
        )

        self.assertEqual(statistics["count"], 3)
        self.assertEqual(statistics["minimum"], Decimal("90.00000000"))
        self.assertEqual(statistics["maximum"], Decimal("120.50000000"))
        self.assertEqual(statistics["total"], Decimal("309.00000000"))
        self.assertIsNotNone(statistics["average"])
        self.assertEqual(
            statistics["earliest_measurement"],
            self.metric_one.measured_at,
        )
        self.assertEqual(
            statistics["latest_measurement"],
            self.metric_three.measured_at,
        )

    def test_get_aggregate_statistics_uses_all_metrics_by_default(self):
        statistics = self.selector.get_aggregate_statistics()

        self.assertEqual(
            statistics["count"],
            PaymentProviderPerformanceMetric.objects.count(),
        )

    def test_get_aggregate_statistics_returns_empty_values_for_empty_queryset(self):
        statistics = self.selector.get_aggregate_statistics(
            PaymentProviderPerformanceMetric.objects.none()
        )

        self.assertEqual(statistics["count"], 0)
        self.assertIsNone(statistics["average"])
        self.assertIsNone(statistics["minimum"])
        self.assertIsNone(statistics["maximum"])
        self.assertIsNone(statistics["total"])
        self.assertIsNone(statistics["earliest_measurement"])
        self.assertIsNone(statistics["latest_measurement"])

    def test_get_aggregate_statistics_rejects_non_queryset(self):
        with self.assertRaises(TypeError):
            self.selector.get_aggregate_statistics([])

    def test_get_provider_statistics_returns_provider_aggregates(self):
        statistics = self.selector.get_provider_statistics(self.provider.id)

        self.assertEqual(statistics["count"], 3)
        self.assertEqual(statistics["minimum"], Decimal("90.00000000"))
        self.assertEqual(statistics["maximum"], Decimal("120.50000000"))

    def test_get_provider_statistics_filters_by_metric_type(self):
        statistics = self.selector.get_provider_statistics(
            self.provider.id,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(statistics["count"], 2)
        self.assertEqual(statistics["total"], Decimal("210.50000000"))

    def test_get_provider_statistics_filters_by_environment(self):
        statistics = self.selector.get_provider_statistics(
            self.provider.id,
            environment=PaymentProviderPerformanceMetric.Environment.LIVE,
        )

        self.assertEqual(statistics["count"], 3)

    def test_get_provider_statistics_filters_by_measured_range(self):
        statistics = self.selector.get_provider_statistics(
            self.provider.id,
            measured_from=self.metric_two.measured_at,
            measured_to=self.metric_three.measured_at,
        )

        self.assertEqual(statistics["count"], 2)

    def test_get_provider_statistics_returns_empty_for_reversed_range(self):
        statistics = self.selector.get_provider_statistics(
            self.provider.id,
            measured_from=self.metric_three.measured_at,
            measured_to=self.metric_one.measured_at,
        )

        self.assertEqual(statistics, self.selector._empty_statistics())

    def test_get_provider_statistics_returns_empty_for_invalid_provider(self):
        statistics = self.selector.get_provider_statistics("invalid-uuid")

        self.assertEqual(statistics, self.selector._empty_statistics())

    def test_get_average_value_returns_average_for_provider(self):
        average = self.selector.get_average_value(
            provider_id=self.provider.id
        )

        self.assertEqual(
            average,
            Decimal("103.0000000000000000"),
        )

    def test_get_average_value_filters_by_metric_type(self):
        average = self.selector.get_average_value(
            provider_id=self.provider.id,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(
            average,
            Decimal("105.2500000000000000"),
        )

    def test_get_average_value_filters_by_environment(self):
        average = self.selector.get_average_value(
            environment=PaymentProviderPerformanceMetric.Environment.TEST
        )

        self.assertEqual(
            average,
            Decimal("8.2500000000000000"),
        )

    def test_get_average_value_returns_none_for_invalid_provider(self):
        self.assertIsNone(
            self.selector.get_average_value(provider_id="invalid-uuid")
        )

    def test_get_average_value_returns_none_for_empty_queryset(self):
        self.assertIsNone(
            self.selector.get_average_value(
                provider_id=uuid4()
            )
        )

    def test_get_metric_count_returns_total_matching_count(self):
        self.assertEqual(self.selector.get_metric_count(), 5)

    def test_get_metric_count_filters_by_provider(self):
        self.assertEqual(
            self.selector.get_metric_count(provider_id=self.provider.id),
            3,
        )

    def test_get_metric_count_filters_by_metric_type(self):
        self.assertEqual(
            self.selector.get_metric_count(
                metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
            ),
            2,
        )

    def test_get_metric_count_filters_by_environment(self):
        self.assertEqual(
            self.selector.get_metric_count(
                environment=PaymentProviderPerformanceMetric.Environment.TEST
            ),
            2,
        )

    def test_get_metric_count_returns_zero_for_invalid_provider(self):
        self.assertEqual(
            self.selector.get_metric_count(provider_id="invalid-uuid"),
            0,
        )

    def test_has_metrics_returns_true_when_provider_has_metrics(self):
        self.assertTrue(self.selector.has_metrics(self.provider.id))

    def test_has_metrics_returns_false_for_provider_without_metrics(self):
        self.assertFalse(self.selector.has_metrics(uuid4()))

    def test_has_metrics_can_filter_by_metric_type(self):
        self.assertTrue(
            self.selector.has_metrics(
                self.provider.id,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            )
        )

    def test_has_metrics_returns_false_for_missing_metric_type(self):
        self.assertFalse(
            self.selector.has_metrics(
                self.provider.id,
                PaymentProviderPerformanceMetric.MetricType.CPU_USAGE,
            )
        )

    def test_has_metrics_returns_false_for_invalid_provider(self):
        self.assertFalse(self.selector.has_metrics("invalid-uuid"))

    def test_get_provider_metric_count_returns_provider_count(self):
        self.assertEqual(
            self.selector.get_provider_metric_count(self.provider.id),
            3,
        )

    def test_get_provider_metric_count_returns_zero_for_invalid_provider(self):
        self.assertEqual(
            self.selector.get_provider_metric_count("invalid-uuid"),
            0,
        )

    def test_get_value_range_returns_minimum_and_maximum(self):
        result = self.selector.get_value_range(
            provider_id=self.provider.id
        )

        self.assertEqual(result["minimum"], Decimal("90.00000000"))
        self.assertEqual(result["maximum"], Decimal("120.50000000"))

    def test_get_value_range_filters_by_metric_type(self):
        result = self.selector.get_value_range(
            provider_id=self.provider.id,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(result["minimum"], Decimal("90.00000000"))
        self.assertEqual(result["maximum"], Decimal("120.50000000"))

    def test_get_value_range_returns_none_values_for_invalid_provider(self):
        result = self.selector.get_value_range(
            provider_id="invalid-uuid"
        )

        self.assertEqual(
            result,
            {"minimum": None, "maximum": None},
        )

    def test_get_value_range_returns_none_values_for_empty_queryset(self):
        result = self.selector.get_value_range(provider_id=uuid4())

        self.assertEqual(
            result,
            {"minimum": None, "maximum": None},
        )

    def test_get_latest_measurement_time_returns_latest_timestamp(self):
        result = self.selector.get_latest_measurement_time(
            provider_id=self.provider.id
        )

        self.assertEqual(result, self.metric_three.measured_at)

    def test_get_latest_measurement_time_filters_by_metric_type(self):
        result = self.selector.get_latest_measurement_time(
            provider_id=self.provider.id,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(result, self.metric_two.measured_at)

    def test_get_latest_measurement_time_returns_none_for_invalid_provider(self):
        result = self.selector.get_latest_measurement_time(
            provider_id="invalid-uuid"
        )

        self.assertIsNone(result)

    def test_get_latest_measurement_time_returns_none_for_empty_queryset(self):
        result = self.selector.get_latest_measurement_time(
            provider_id=uuid4()
        )

        self.assertIsNone(result)

    def test_get_stale_metrics_returns_measurements_before_cutoff(self):
        cutoff = self.now - timedelta(hours=2)

        results = self.selector.get_stale_metrics(older_than=cutoff)

        self.assertIn(self.metric_one, results)
        self.assertNotIn(self.metric_two, results)

    def test_get_stale_metrics_uses_current_time_by_default(self):
        results = self.selector.get_stale_metrics()

        self.assertEqual(results.count(), 5)

    def test_get_stale_metrics_can_filter_provider(self):
        results = self.selector.get_stale_metrics(
            older_than=self.now,
            provider_id=self.provider.id,
        )

        self.assertEqual(results.count(), 3)
        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_stale_metrics_can_filter_metric_type(self):
        results = self.selector.get_stale_metrics(
            older_than=self.now,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(results.count(), 2)

    def test_get_stale_metrics_returns_empty_for_invalid_cutoff(self):
        results = self.selector.get_stale_metrics(older_than="invalid")

        self.assertFalse(results.exists())

    def test_get_stale_metrics_returns_empty_for_invalid_provider(self):
        results = self.selector.get_stale_metrics(
            older_than=self.now,
            provider_id="invalid-uuid",
        )

        self.assertFalse(results.exists())

    def test_get_greater_than_returns_values_above_threshold(self):
        results = self.selector.get_greater_than(100)

        self.assertEqual(list(results), [self.metric_one])

    def test_get_greater_than_can_filter_provider(self):
        results = self.selector.get_greater_than(
            90,
            provider_id=self.provider.id,
        )

        self.assertEqual(list(results), [self.metric_one])

    def test_get_greater_than_can_filter_metric_type(self):
        results = self.selector.get_greater_than(
            100,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(list(results), [self.metric_one])

    def test_get_greater_than_returns_empty_for_invalid_value(self):
        results = self.selector.get_greater_than("invalid")

        self.assertFalse(results.exists())

    def test_get_greater_than_returns_empty_for_boolean_value(self):
        results = self.selector.get_greater_than(True)

        self.assertFalse(results.exists())

    def test_get_less_than_returns_values_below_threshold(self):
        results = self.selector.get_less_than(100)

        self.assertEqual(
            set(results),
            {self.metric_two, self.metric_four, self.metric_five},
        )

    def test_get_less_than_can_filter_provider(self):
        results = self.selector.get_less_than(
            100,
            provider_id=self.provider.id,
        )

        self.assertEqual(list(results), [self.metric_two])

    def test_get_less_than_can_filter_metric_type(self):
        results = self.selector.get_less_than(
            100,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        self.assertEqual(list(results), [self.metric_two])

    def test_get_less_than_returns_empty_for_invalid_value(self):
        results = self.selector.get_less_than("invalid")

        self.assertFalse(results.exists())

    def test_get_ordered_by_value_defaults_to_descending(self):
        results = list(self.selector.get_ordered_by_value())

        self.assertEqual(
            [metric.value for metric in results],
            sorted(
                [metric.value for metric in results],
                reverse=True,
            ),
        )

    def test_get_ordered_by_value_supports_ascending_order(self):
        results = list(
            self.selector.get_ordered_by_value(descending=False)
        )

        self.assertEqual(
            [metric.value for metric in results],
            sorted(metric.value for metric in results),
        )

    def test_get_ordered_by_value_can_filter_provider(self):
        results = self.selector.get_ordered_by_value(
            provider_id=self.provider.id
        )

        self.assertEqual(results.count(), 3)
        self.assertTrue(
            all(metric.provider_id == self.provider.id for metric in results)
        )

    def test_get_ordered_by_value_can_filter_metric_type(self):
        results = self.selector.get_ordered_by_value(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
        )

        self.assertEqual(results.count(), 2)

    def test_get_ordered_by_value_respects_limit(self):
        results = self.selector.get_ordered_by_value(limit=2)

        self.assertEqual(results.count(), 2)

    def test_get_ordered_by_value_returns_empty_for_invalid_provider(self):
        results = self.selector.get_ordered_by_value(
            provider_id="invalid-uuid"
        )

        self.assertFalse(results.exists())

    def test_normalize_uuid_accepts_uuid(self):
        self.assertEqual(
            self.selector._normalize_uuid(self.metric_one.id),
            self.metric_one.id,
        )

    def test_normalize_uuid_accepts_uuid_string(self):
        self.assertEqual(
            self.selector._normalize_uuid(str(self.metric_one.id)),
            self.metric_one.id,
        )

    def test_normalize_uuid_returns_none_for_invalid_value(self):
        self.assertIsNone(self.selector._normalize_uuid("invalid-uuid"))

    def test_normalize_uuid_returns_none_for_none(self):
        self.assertIsNone(self.selector._normalize_uuid(None))

    def test_normalize_uuid_list_removes_duplicates(self):
        result = self.selector._normalize_uuid_list(
            [
                self.provider.id,
                str(self.provider.id),
                self.other_provider.id,
            ]
        )

        self.assertEqual(
            result,
            [self.provider.id, self.other_provider.id],
        )

    def test_normalize_uuid_list_discards_invalid_values(self):
        result = self.selector._normalize_uuid_list(
            ["invalid-uuid", self.provider.id]
        )

        self.assertEqual(result, [self.provider.id])

    def test_normalize_uuid_list_returns_empty_for_none(self):
        self.assertEqual(self.selector._normalize_uuid_list(None), [])

    def test_normalize_text_strips_whitespace(self):
        self.assertEqual(
            self.selector._normalize_text("  health_monitor  "),
            "health_monitor",
        )

    def test_normalize_text_returns_empty_for_none(self):
        self.assertEqual(self.selector._normalize_text(None), "")

    def test_normalize_choice_list_accepts_valid_choices(self):
        result = self.selector._normalize_choice_list(
            [
                PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ],
            PaymentProviderPerformanceMetric.MetricType,
        )

        self.assertEqual(
            result,
            [
                PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
                PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            ],
        )

    def test_normalize_choice_list_discards_invalid_choices(self):
        result = self.selector._normalize_choice_list(
            [
                "invalid",
                PaymentProviderPerformanceMetric.Environment.LIVE,
            ],
            PaymentProviderPerformanceMetric.Environment,
        )

        self.assertEqual(
            result,
            [PaymentProviderPerformanceMetric.Environment.LIVE],
        )

    def test_normalize_choice_list_accepts_single_string(self):
        result = self.selector._normalize_choice_list(
            PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            PaymentProviderPerformanceMetric.Unit,
        )

        self.assertEqual(
            result,
            [PaymentProviderPerformanceMetric.Unit.MILLISECONDS],
        )

    def test_normalize_choice_list_returns_empty_for_none(self):
        self.assertEqual(
            self.selector._normalize_choice_list(
                None,
                PaymentProviderPerformanceMetric.MetricType,
            ),
            [],
        )

    def test_normalize_limit_accepts_integer(self):
        self.assertEqual(self.selector._normalize_limit(5), 5)

    def test_normalize_limit_accepts_integer_string(self):
        self.assertEqual(self.selector._normalize_limit("5"), 5)

    def test_normalize_limit_accepts_zero(self):
        self.assertEqual(self.selector._normalize_limit(0), 0)

    def test_normalize_limit_rejects_negative_value(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_limit(-1)

    def test_normalize_limit_rejects_invalid_value(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_limit("invalid")

    def test_normalize_decimal_accepts_decimal(self):
        self.assertEqual(
            self.selector._normalize_decimal(Decimal("12.50")),
            Decimal("12.50"),
        )

    def test_normalize_decimal_accepts_integer(self):
        self.assertEqual(
            self.selector._normalize_decimal(12),
            Decimal("12"),
        )

    def test_normalize_decimal_accepts_float(self):
        self.assertEqual(
            self.selector._normalize_decimal(12.5),
            Decimal("12.5"),
        )

    def test_normalize_decimal_accepts_numeric_string(self):
        self.assertEqual(
            self.selector._normalize_decimal("12.50"),
            Decimal("12.50"),
        )

    def test_normalize_decimal_returns_none_for_invalid_value(self):
        self.assertIsNone(self.selector._normalize_decimal("invalid"))

    def test_normalize_decimal_returns_none_for_boolean(self):
        self.assertIsNone(self.selector._normalize_decimal(True))

    def test_normalize_decimal_returns_none_for_non_finite_value(self):
        self.assertIsNone(self.selector._normalize_decimal("NaN"))

    def test_normalize_decimal_returns_none_for_none(self):
        self.assertIsNone(self.selector._normalize_decimal(None))

    def test_is_valid_datetime_range_accepts_ordered_range(self):
        self.assertTrue(
            self.selector._is_valid_datetime_range(
                self.metric_one.measured_at,
                self.metric_two.measured_at,
            )
        )

    def test_is_valid_datetime_range_accepts_equal_timestamps(self):
        self.assertTrue(
            self.selector._is_valid_datetime_range(
                self.metric_one.measured_at,
                self.metric_one.measured_at,
            )
        )

    def test_is_valid_datetime_range_rejects_reversed_range(self):
        self.assertFalse(
            self.selector._is_valid_datetime_range(
                self.metric_two.measured_at,
                self.metric_one.measured_at,
            )
        )

    def test_is_valid_datetime_range_rejects_non_datetime_values(self):
        self.assertFalse(
            self.selector._is_valid_datetime_range(
                "invalid",
                self.metric_one.measured_at,
            )
        )

    def test_empty_statistics_returns_expected_structure(self):
        self.assertEqual(
            self.selector._empty_statistics(),
            {
                "count": 0,
                "average": None,
                "minimum": None,
                "maximum": None,
                "total": None,
                "earliest_measurement": None,
                "latest_measurement": None,
            },
        )

    def test_selector_queries_do_not_modify_metric_records(self):
        original_count = PaymentProviderPerformanceMetric.objects.count()

        list(self.selector.get_all())
        list(self.selector.filter_metrics(provider_id=self.provider.id))
        self.selector.get_aggregate_statistics()

        self.assertEqual(
            PaymentProviderPerformanceMetric.objects.count(),
            original_count,
        )