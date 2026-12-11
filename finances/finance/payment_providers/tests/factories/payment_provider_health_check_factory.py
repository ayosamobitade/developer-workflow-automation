import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderHealthCheckFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderHealthCheck

    provider = factory.SubFactory(PaymentProviderFactory)

    check_type = PaymentProviderHealthCheck.CheckType.API
    status = PaymentProviderHealthCheck.Status.HEALTHY
    environment = PaymentProviderHealthCheck.Environment.LIVE

    name = factory.Sequence(lambda n: f"Health Check {n + 1}")
    endpoint = factory.Faker(
        "url",
        schemes=["https"],
        domains=["api.example.com"],
    )
    description = factory.Faker(
        "sentence",
        nb_words=12,
    )

    response_status_code = 200
    response_time_ms = factory.Faker(
        "random_int",
        min=20,
        max=500,
    )
    timeout_ms = 5000

    error_code = ""
    error_message = ""
    response_summary = "Health check completed successfully."

    checked_at = factory.LazyFunction(timezone.now)
    completed_at = factory.LazyAttribute(
        lambda obj: obj.checked_at + timezone.timedelta(
            milliseconds=obj.response_time_ms or 0
        )
    )

    is_successful = True
    is_active = True

    metadata = factory.LazyFunction(
        lambda: {
            "source": "automated_monitor",
            "monitor_version": "1.0",
        }
    )

    class Params:
        connectivity = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            name="Connectivity Check",
        )
        authentication = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.AUTHENTICATION,
            name="Authentication Check",
        )
        payment_initialization = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.PAYMENT_INITIALIZATION,
            name="Payment Initialization Check",
        )
        payment_verification = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.PAYMENT_VERIFICATION,
            name="Payment Verification Check",
        )
        webhook = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            name="Webhook Check",
        )
        database = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.DATABASE,
            name="Database Check",
        )
        custom = factory.Trait(
            check_type=PaymentProviderHealthCheck.CheckType.CUSTOM,
            name="Custom Health Check",
        )

        degraded = factory.Trait(
            status=PaymentProviderHealthCheck.Status.DEGRADED,
            is_successful=False,
            response_status_code=503,
            error_code="SERVICE_DEGRADED",
            error_message="The provider is responding with degraded performance.",
            response_summary="Provider response is slower than expected.",
        )
        unhealthy = factory.Trait(
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            is_successful=False,
            response_status_code=503,
            error_code="SERVICE_UNAVAILABLE",
            error_message="The provider service is unavailable.",
            response_summary="Provider service is unavailable.",
        )
        timeout = factory.Trait(
            status=PaymentProviderHealthCheck.Status.TIMEOUT,
            is_successful=False,
            response_status_code=None,
            response_time_ms=None,
            timeout_ms=5000,
            error_code="HEALTH_CHECK_TIMEOUT",
            error_message="The health check timed out.",
            response_summary="No response received before timeout.",
        )
        error = factory.Trait(
            status=PaymentProviderHealthCheck.Status.ERROR,
            is_successful=False,
            response_status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
            error_message="An internal provider error occurred.",
            response_summary="The provider returned an error.",
        )
        skipped = factory.Trait(
            status=PaymentProviderHealthCheck.Status.SKIPPED,
            is_successful=False,
            response_status_code=None,
            response_time_ms=None,
            response_summary="Health check was skipped.",
        )

        test_environment = factory.Trait(
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        unknown_environment = factory.Trait(
            environment=PaymentProviderHealthCheck.Environment.UNKNOWN,
        )
        inactive = factory.Trait(
            is_active=False,
        )
        without_response = factory.Trait(
            response_status_code=None,
            response_time_ms=None,
            completed_at=None,
            response_summary="No response data recorded.",
        )
        with_metadata = factory.Trait(
            metadata={
                "source": "automated_monitor",
                "monitor_version": "1.0",
                "region": "africa-west",
                "attempt": 1,
            }
        )