import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_performance_metric import (
    PaymentProviderPerformanceMetric,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderPerformanceMetricFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderPerformanceMetric

    provider = factory.SubFactory(PaymentProviderFactory)
    metric_type = PaymentProviderPerformanceMetric.MetricType.RESPONSE_TIME
    metric_name = ""
    value = factory.Faker(
        "pydecimal",
        left_digits=2,
        right_digits=4,
        positive=True,
    )
    unit = PaymentProviderPerformanceMetric.Unit.MILLISECONDS
    custom_unit = ""
    environment = PaymentProviderPerformanceMetric.Environment.LIVE
    source = "health_monitor"
    measurement_key = factory.Sequence(
        lambda n: f"provider_response_time_{n}"
    )
    measured_at = factory.LazyFunction(timezone.now)
    metadata = factory.LazyFunction(dict)

    class Params:
        success_rate = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.SUCCESS_RATE,
            value=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=4,
                positive=True,
                max_value=100,
            ),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )
        failure_rate = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.FAILURE_RATE,
            value=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=4,
                positive=True,
                max_value=100,
            ),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )
        error_rate = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.ERROR_RATE,
            value=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=4,
                positive=True,
                max_value=100,
            ),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )
        availability = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.AVAILABILITY,
            value=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=4,
                positive=True,
                max_value=100,
            ),
            unit=PaymentProviderPerformanceMetric.Unit.PERCENTAGE,
        )
        throughput = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.TRANSACTION_THROUGHPUT,
            value=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=4,
                positive=True,
                max_value=100,
            ),
            unit=PaymentProviderPerformanceMetric.Unit.REQUESTS_PER_SECOND,
        )
        custom_metric = factory.Trait(
            metric_type=PaymentProviderPerformanceMetric.MetricType.CUSTOM,
            metric_name="custom_processing_duration",
            value="12.50000000",
            unit=PaymentProviderPerformanceMetric.Unit.CUSTOM,
            custom_unit="operations",
        )
        test_environment = factory.Trait(
            environment=PaymentProviderPerformanceMetric.Environment.TEST,
        )
        unknown_environment = factory.Trait(
            environment=PaymentProviderPerformanceMetric.Environment.UNKNOWN,
        )
        custom_source = factory.Trait(
            source="custom_monitor",
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "endpoint": "/v1/transactions",
                    "region": "ng-west",
                    "http_status": 200,
                }
            ),
        )