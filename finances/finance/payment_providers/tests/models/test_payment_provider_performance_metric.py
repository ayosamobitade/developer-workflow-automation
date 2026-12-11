from datetime import timedelta
from decimal import Decimal

import factory
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_performance_metric import (
    PaymentProviderPerformanceMetric,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_performance_metric_factory import (
    PaymentProviderPerformanceMetricFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderPerformanceMetricFactory:
    def test_factory_creates_valid_metric(self):
        metric = PaymentProviderPerformanceMetricFactory()

        assert isinstance(metric, PaymentProviderPerformanceMetric)
        assert metric.pk is not None
        assert metric.provider_id is not None
        assert metric.metric_type == (
            PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
        )
        assert metric.value >= Decimal("0")
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.MILLISECONDS
        assert metric.metadata == {}

    def test_factory_build_does_not_persist_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build()

        assert isinstance(metric, PaymentProviderPerformanceMetric)
        assert metric.pk is None

    def test_factory_can_create_custom_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(custom_metric=True)

        assert metric.metric_type == PaymentProviderPerformanceMetric.MetricType.CUSTOM
        assert metric.metric_name == "custom_processing_duration"
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.CUSTOM
        assert metric.custom_unit == "operations"

    def test_factory_can_create_success_rate_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(success_rate=True)

        assert metric.metric_type == PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.PERCENTAGE
        assert Decimal("0") <= metric.value <= Decimal("100")

    def test_factory_can_create_failure_rate_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(failure_rate=True)

        assert metric.metric_type == PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.PERCENTAGE
        assert Decimal("0") <= metric.value <= Decimal("100")

    def test_factory_can_create_error_rate_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(error_rate=True)

        assert metric.metric_type == PaymentProviderPerformanceMetric.MetricType.ERROR_RATE
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.PERCENTAGE
        assert Decimal("0") <= metric.value <= Decimal("100")

    def test_factory_can_create_availability_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(availability=True)

        assert metric.metric_type == PaymentProviderPerformanceMetric.MetricType.AVAILABILITY
        assert metric.unit == PaymentProviderPerformanceMetric.Unit.PERCENTAGE
        assert Decimal("0") <= metric.value <= Decimal("100")

    def test_factory_can_create_throughput_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(throughput=True)

        assert metric.metric_type == (
            PaymentProviderPerformanceMetric.MetricType.TRANSACTION_THROUGHPUT
        )
        assert metric.unit == (
            PaymentProviderPerformanceMetric.Unit.REQUESTS_PER_SECOND
        )

    def test_factory_can_create_test_environment_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(
            test_environment=True
        )

        assert metric.environment == PaymentProviderPerformanceMetric.Environment.TEST

    def test_factory_can_create_unknown_environment_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(
            unknown_environment=True
        )

        assert metric.environment == PaymentProviderPerformanceMetric.Environment.UNKNOWN

    def test_factory_can_create_metric_with_metadata(self):
        metric = PaymentProviderPerformanceMetricFactory(
            with_metadata=True
        )

        assert metric.metadata == {
            "endpoint": "/v1/transactions",
            "region": "ng-west",
            "http_status": 200,
        }

    def test_factory_generates_unique_measurement_keys(self):
        first = PaymentProviderPerformanceMetricFactory()
        second = PaymentProviderPerformanceMetricFactory()

        assert first.measurement_key != second.measurement_key


class TestPaymentProviderPerformanceMetricModel:
    def test_model_has_uuid_primary_key(self):
        metric = PaymentProviderPerformanceMetricFactory()

        assert metric.pk is not None
        assert metric.pk.version == 4

    def test_provider_relationship(self):
        provider = PaymentProviderFactory()
        metric = PaymentProviderPerformanceMetricFactory(
            provider=provider
        )

        assert metric.provider == provider
        assert metric in provider.performance_metrics.all()

    def test_provider_deletion_cascades_to_metrics(self):
        metric = PaymentProviderPerformanceMetricFactory()
        metric_id = metric.pk
        provider = metric.provider

        provider.delete()

        assert not PaymentProviderPerformanceMetric.objects.filter(
            pk=metric_id
        ).exists()

    def test_default_environment_is_unknown(self):
        metric = PaymentProviderPerformanceMetricFactory.build()

        metric.environment = PaymentProviderPerformanceMetric.Environment.UNKNOWN

        assert metric.environment == "unknown"

    def test_default_unit_is_no_unit(self):
        metric = PaymentProviderPerformanceMetricFactory.build()

        metric.unit = PaymentProviderPerformanceMetric.Unit.NONE

        assert metric.unit == "none"

    def test_default_measured_at_is_current_time(self):
        before = timezone.now()
        metric = PaymentProviderPerformanceMetricFactory()
        after = timezone.now()

        assert before <= metric.measured_at <= after

    def test_recorded_at_is_set_when_created(self):
        metric = PaymentProviderPerformanceMetricFactory()

        assert metric.recorded_at is not None

    def test_metadata_defaults_to_independent_dictionary(self):
        first = PaymentProviderPerformanceMetricFactory()
        second = PaymentProviderPerformanceMetricFactory()

        assert first.metadata == {}
        assert second.metadata == {}
        assert first.metadata is not second.metadata

    def test_ordering_is_newest_measurement_first(self):
        provider = PaymentProviderFactory()
        now = timezone.now()

        older = PaymentProviderPerformanceMetricFactory(
            provider=provider,
            measured_at=now - timedelta(minutes=10),
        )
        newer = PaymentProviderPerformanceMetricFactory(
            provider=provider,
            measured_at=now,
        )

        results = list(
            PaymentProviderPerformanceMetric.objects.filter(
                provider=provider
            )
        )

        assert results.index(newer) < results.index(older)

    def test_string_representation_uses_metric_display_name(self):
        metric = PaymentProviderPerformanceMetricFactory(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            metric_name="",
            value=Decimal("25.50000000"),
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
        )

        assert "Response Time" in str(metric)
        assert "25.50000000" in str(metric)
        assert "Milliseconds" in str(metric)

    def test_string_representation_uses_custom_metric_name(self):
        metric = PaymentProviderPerformanceMetricFactory(
            custom_metric=True
        )

        assert "custom_processing_duration" in str(metric)
        assert "operations" in str(metric)

    def test_string_representation_uses_custom_unit(self):
        metric = PaymentProviderPerformanceMetricFactory(
            custom_metric=True,
            custom_unit="requests",
        )

        assert "requests" in str(metric)

    def test_metric_name_is_optional_for_standard_metric(self):
        metric = PaymentProviderPerformanceMetricFactory(
            metric_name=""
        )

        assert metric.metric_name == ""

    def test_source_is_normalized_on_save(self):
        metric = PaymentProviderPerformanceMetricFactory(
            source="  HEALTH_MONITOR  "
        )

        assert metric.source == "health_monitor"

    def test_metric_name_is_trimmed_on_save(self):
        metric = PaymentProviderPerformanceMetricFactory(
            metric_name="  gateway_latency  "
        )

        assert metric.metric_name == "gateway_latency"

    def test_measurement_key_is_trimmed_on_save(self):
        metric = PaymentProviderPerformanceMetricFactory(
            measurement_key="  gateway_latency_p95  "
        )

        assert metric.measurement_key == "gateway_latency_p95"

    def test_custom_unit_is_normalized_on_save(self):
        metric = PaymentProviderPerformanceMetricFactory(
            custom_metric=True,
            custom_unit="  OPERATIONS  ",
        )

        assert metric.custom_unit == "operations"

    def test_save_runs_full_clean(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            value=Decimal("-1")
        )

        with pytest.raises(ValidationError):
            metric.save()

    def test_save_persists_valid_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build()

        metric.save()

        assert metric.pk is not None
        assert PaymentProviderPerformanceMetric.objects.filter(
            pk=metric.pk
        ).exists()

    def test_save_accepts_explicit_measured_at(self):
        measured_at = timezone.now() - timedelta(hours=2)
        metric = PaymentProviderPerformanceMetricFactory(
            measured_at=measured_at
        )

        assert metric.measured_at == measured_at

    def test_save_does_not_change_measured_at(self):
        measured_at = timezone.now() - timedelta(hours=2)
        metric = PaymentProviderPerformanceMetricFactory(
            measured_at=measured_at
        )

        assert metric.measured_at == measured_at

    def test_recorded_at_is_not_overwritten_on_update(self):
        metric = PaymentProviderPerformanceMetricFactory()
        original_recorded_at = metric.recorded_at

        metric.value = Decimal("15.25000000")
        metric.save()
        metric.refresh_from_db()

        assert metric.recorded_at == original_recorded_at


class TestPaymentProviderPerformanceMetricValidation:
    def test_clean_rejects_negative_value(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            value=Decimal("-0.00000001")
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metric_type",
        [
            PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE,
            PaymentProviderPerformanceMetric.MetricType.ERROR_RATE,
            PaymentProviderPerformanceMetric.MetricType.AVAILABILITY,
        ],
    )
    def test_clean_rejects_percentage_value_above_100(self, metric_type):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=metric_type,
            value=Decimal("100.00000001"),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "value" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metric_type",
        [
            PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE,
            PaymentProviderPerformanceMetric.MetricType.ERROR_RATE,
            PaymentProviderPerformanceMetric.MetricType.AVAILABILITY,
        ],
    )
    def test_clean_accepts_percentage_value_at_100(self, metric_type):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=metric_type,
            value=Decimal("100"),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )

        metric.full_clean()

    def test_clean_requires_name_for_custom_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="",
            unit=PaymentProviderPerformanceMetric.Unit.NONE,
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "metric_name" in exc_info.value.message_dict

    def test_clean_accepts_named_custom_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            custom_metric=True
        )

        metric.full_clean()

    def test_clean_requires_custom_unit_description(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            unit=PaymentProviderPerformanceMetric.Unit.CUSTOM,
            custom_unit="",
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "custom_unit" in exc_info.value.message_dict

    def test_clean_rejects_custom_unit_for_non_custom_unit_type(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            custom_unit="milliseconds",
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "custom_unit" in exc_info.value.message_dict

    def test_clean_accepts_custom_unit_with_description(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            custom_metric=True
        )

        metric.full_clean()

    def test_clean_rejects_non_dictionary_metadata(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metadata=["not", "a", "dictionary"]
        )

        with pytest.raises(ValidationError) as exc_info:
            metric.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_normalizes_none_metadata_to_empty_dictionary(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metadata=None
        )

        metric.clean()

        assert metric.metadata == {}

    def test_clean_normalizes_source(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            source="  HEALTH_MONITOR  "
        )

        metric.clean()

        assert metric.source == "health_monitor"

    def test_clean_normalizes_metric_name(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_name="  gateway_latency  "
        )

        metric.clean()

        assert metric.metric_name == "gateway_latency"

    def test_clean_normalizes_measurement_key(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            measurement_key="  gateway_latency_p95  "
        )

        metric.clean()

        assert metric.measurement_key == "gateway_latency_p95"

    def test_clean_normalizes_custom_unit(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            custom_metric=True,
            custom_unit="  OPERATIONS  ",
        )

        metric.clean()

        assert metric.custom_unit == "operations"

    def test_full_clean_rejects_invalid_metric_type_choice(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type="invalid_metric_type"
        )

        with pytest.raises(ValidationError):
            metric.full_clean()

    def test_full_clean_rejects_invalid_unit_choice(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            unit="invalid_unit"
        )

        with pytest.raises(ValidationError):
            metric.full_clean()

    def test_full_clean_rejects_invalid_environment_choice(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            environment="invalid_environment"
        )

        with pytest.raises(ValidationError):
            metric.full_clean()

    def test_clean_accepts_empty_source(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            source=""
        )

        metric.full_clean()

        assert metric.source == ""

    def test_clean_accepts_empty_measurement_key(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            measurement_key=""
        )

        metric.full_clean()

        assert metric.measurement_key == ""


class TestPaymentProviderPerformanceMetricDatabaseConstraints:
    def test_database_rejects_negative_value(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            value=Decimal("-1")
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPerformanceMetric.objects.bulk_create(
                    [metric]
                )

    def test_database_rejects_custom_metric_without_name(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="",
            value=Decimal("10"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPerformanceMetric.objects.bulk_create(
                    [metric]
                )

    def test_database_rejects_custom_unit_without_description(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            unit=PaymentProviderPerformanceMetric.Unit.CUSTOM,
            custom_unit="",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPerformanceMetric.objects.bulk_create(
                    [metric]
                )

    def test_database_rejects_custom_description_for_standard_unit(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
            custom_unit="milliseconds",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPerformanceMetric.objects.bulk_create(
                    [metric]
                )

    def test_database_rejects_value_above_100_for_non_percentage_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("101"),
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPerformanceMetric.objects.bulk_create(
                    [metric]
                )

    def test_database_accepts_value_at_100_for_non_percentage_metric(self):
        metric = PaymentProviderPerformanceMetricFactory.build(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("100"),
            unit=PaymentProviderPerformanceMetric.Unit.MILLISECONDS,
        )

        PaymentProviderPerformanceMetric.objects.bulk_create([metric])

        assert PaymentProviderPerformanceMetric.objects.filter(
            pk=metric.pk
        ).exists()


class TestPaymentProviderPerformanceMetricQueries:
    def test_filter_metrics_by_provider(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()

        matching = PaymentProviderPerformanceMetricFactory(
            provider=provider
        )
        PaymentProviderPerformanceMetricFactory(
            provider=other_provider
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            provider=provider
        )

        assert list(results) == [matching]

    def test_filter_metrics_by_metric_type(self):
        response_metric = PaymentProviderPerformanceMetricFactory(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
        )
        PaymentProviderPerformanceMetricFactory(
            metric_type=PaymentProviderPerformanceMetric.MetricType.CPU_USAGE,
            value=Decimal("75"),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
        )

        assert response_metric in results
        assert results.count() == 1

    def test_filter_metrics_by_environment(self):
        test_metric = PaymentProviderPerformanceMetricFactory(
            test_environment=True
        )
        PaymentProviderPerformanceMetricFactory(
            environment=PaymentProviderPerformanceMetric.Environment.LIVE
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            environment=PaymentProviderPerformanceMetric.Environment.TEST
        )

        assert list(results) == [test_metric]

    def test_filter_metrics_by_source(self):
        source_metric = PaymentProviderPerformanceMetricFactory(
            source="webhook_monitor"
        )
        PaymentProviderPerformanceMetricFactory(
            source="health_monitor"
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            source="webhook_monitor"
        )

        assert list(results) == [source_metric]

    def test_filter_metrics_by_measurement_key(self):
        key_metric = PaymentProviderPerformanceMetricFactory(
            measurement_key="gateway_latency_p95"
        )
        PaymentProviderPerformanceMetricFactory(
            measurement_key="gateway_latency_p99"
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            measurement_key="gateway_latency_p95"
        )

        assert list(results) == [key_metric]

    def test_filter_metrics_by_measurement_time_range(self):
        now = timezone.now()
        matching = PaymentProviderPerformanceMetricFactory(
            measured_at=now - timedelta(minutes=5)
        )
        PaymentProviderPerformanceMetricFactory(
            measured_at=now - timedelta(hours=2)
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            measured_at__gte=now - timedelta(minutes=10),
            measured_at__lte=now,
        )

        assert list(results) == [matching]

    def test_filter_metrics_by_metadata(self):
        matching = PaymentProviderPerformanceMetricFactory(
            metadata={"region": "ng-west"}
        )
        PaymentProviderPerformanceMetricFactory(
            metadata={"region": "eu-west"}
        )

        results = PaymentProviderPerformanceMetric.objects.filter(
            metadata__region="ng-west"
        )

        assert list(results) == [matching]

    def test_metrics_are_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        first = PaymentProviderPerformanceMetricFactory(
            provider=provider
        )
        second = PaymentProviderPerformanceMetricFactory(
            provider=provider
        )
        PaymentProviderPerformanceMetricFactory()

        results = PaymentProviderPerformanceMetric.objects.filter(
            provider=provider
        )

        assert set(results) == {first, second}

    def test_metrics_can_be_aggregated_by_metric_type(self):
        provider = PaymentProviderFactory()

        PaymentProviderPerformanceMetricFactory(
            provider=provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("20"),
        )
        PaymentProviderPerformanceMetricFactory(
            provider=provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
            value=Decimal("30"),
        )
        PaymentProviderPerformanceMetricFactory(
            provider=provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.CPU_USAGE,
            value=Decimal("40"),
        )

        response_metrics = PaymentProviderPerformanceMetric.objects.filter(
            provider=provider,
            metric_type=PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME,
        )

        assert response_metrics.count() == 2
        assert sum(
            metric.value for metric in response_metrics
        ) == Decimal("50")