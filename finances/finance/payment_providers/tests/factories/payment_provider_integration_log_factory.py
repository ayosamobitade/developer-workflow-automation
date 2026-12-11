import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderIntegrationLogFactory(DjangoModelFactory):
    """Factory for creating payment provider integration log records."""

    class Meta:
        model = PaymentProviderIntegrationLog

    provider = factory.SubFactory(PaymentProviderFactory)
    event_type = PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED
    status = PaymentProviderIntegrationLog.Status.PENDING
    environment = PaymentProviderIntegrationLog.Environment.UNKNOWN
    severity = PaymentProviderIntegrationLog.Severity.INFO
    trigger_type = PaymentProviderIntegrationLog.TriggerType.MANUAL

    reference = factory.Sequence(lambda n: f"integration-reference-{n}")
    correlation_id = factory.Sequence(lambda n: f"integration-correlation-{n}")
    operation = factory.Sequence(lambda n: f"integration-operation-{n}")
    name = factory.Sequence(lambda n: f"Integration Event {n}")
    description = factory.Faker("paragraph")
    message = factory.Faker("sentence")

    request_data = factory.LazyFunction(
        lambda: {
            "method": "POST",
            "endpoint": "/api/v1/payment",
            "payload": {"amount": 1000, "currency": "NGN"},
        }
    )
    response_data = factory.LazyFunction(dict)
    context = factory.LazyFunction(dict)

    error_code = ""
    error_message = ""
    initiated_by = factory.Faker("user_name")
    source = factory.Sequence(lambda n: f"payment-integration-service-{n}")

    duration_ms = None
    retry_count = 0
    started_at = None
    completed_at = None

    is_active = True
    is_sensitive = False
    metadata = factory.LazyFunction(dict)

    class Params:
        integration_started = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_STARTED,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=factory.LazyFunction(timezone.now),
        )
        integration_completed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_COMPLETED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=2)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        integration_failed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.INTEGRATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            error_code="INTEGRATION_ERROR",
            error_message="The integration operation failed.",
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        configuration_created = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.CONFIGURATION_CREATED,
        )
        configuration_updated = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.CONFIGURATION_UPDATED,
        )
        connection_established = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.CONNECTION_ESTABLISHED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=factory.LazyFunction(timezone.now),
        )
        connection_lost = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.CONNECTION_LOST,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.WARNING,
            error_code="CONNECTION_LOST",
            error_message="The provider connection was lost.",
            completed_at=factory.LazyFunction(timezone.now),
        )
        authentication_succeeded = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.AUTHENTICATION_SUCCEEDED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            completed_at=factory.LazyFunction(timezone.now),
        )
        authentication_failed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.AUTHENTICATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            error_code="AUTHENTICATION_FAILED",
            error_message="Provider authentication failed.",
            completed_at=factory.LazyFunction(timezone.now),
        )
        api_test = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.API_TEST,
        )
        webhook_configured = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.WEBHOOK_CONFIGURED,
        )
        synchronization_started = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.SYNCHRONIZATION_STARTED,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=factory.LazyFunction(timezone.now),
        )
        synchronization_completed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.SYNCHRONIZATION_COMPLETED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=5)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        synchronization_failed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.SYNCHRONIZATION_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            error_code="SYNC_FAILED",
            error_message="Provider synchronization failed.",
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        environment_changed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.ENVIRONMENT_CHANGED,
        )
        deployment_started = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.DEPLOYMENT_STARTED,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=factory.LazyFunction(timezone.now),
        )
        deployment_completed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.DEPLOYMENT_COMPLETED,
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=3)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        deployment_failed = factory.Trait(
            event_type=PaymentProviderIntegrationLog.EventType.DEPLOYMENT_FAILED,
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.CRITICAL,
            error_code="DEPLOYMENT_FAILED",
            error_message="Provider deployment failed.",
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )

        test_environment = factory.Trait(
            environment=PaymentProviderIntegrationLog.Environment.TEST,
        )
        live_environment = factory.Trait(
            environment=PaymentProviderIntegrationLog.Environment.LIVE,
        )
        both_environments = factory.Trait(
            environment=PaymentProviderIntegrationLog.Environment.BOTH,
        )

        debug = factory.Trait(
            severity=PaymentProviderIntegrationLog.Severity.DEBUG,
        )
        info = factory.Trait(
            severity=PaymentProviderIntegrationLog.Severity.INFO,
        )
        warning = factory.Trait(
            severity=PaymentProviderIntegrationLog.Severity.WARNING,
        )
        error = factory.Trait(
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
        )
        critical = factory.Trait(
            severity=PaymentProviderIntegrationLog.Severity.CRITICAL,
        )

        automatic = factory.Trait(
            trigger_type=PaymentProviderIntegrationLog.TriggerType.AUTOMATIC,
        )
        scheduled = factory.Trait(
            trigger_type=PaymentProviderIntegrationLog.TriggerType.SCHEDULED,
        )
        system = factory.Trait(
            trigger_type=PaymentProviderIntegrationLog.TriggerType.SYSTEM,
        )
        webhook = factory.Trait(
            trigger_type=PaymentProviderIntegrationLog.TriggerType.WEBHOOK,
        )
        api_triggered = factory.Trait(
            trigger_type=PaymentProviderIntegrationLog.TriggerType.API,
        )

        in_progress = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            started_at=factory.LazyFunction(timezone.now),
        )
        successful = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.SUCCESS,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
            error_code="",
            error_message="",
        )
        failed = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
            error_code="OPERATION_FAILED",
            error_message="The operation failed.",
        )
        partial = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.PARTIAL,
            severity=PaymentProviderIntegrationLog.Severity.WARNING,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(minutes=1)
            ),
            completed_at=factory.LazyFunction(timezone.now),
        )
        cancelled = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.CANCELLED,
        )
        skipped = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.SKIPPED,
        )

        inactive = factory.Trait(is_active=False)
        sensitive = factory.Trait(is_sensitive=True)
        with_error = factory.Trait(
            status=PaymentProviderIntegrationLog.Status.FAILED,
            severity=PaymentProviderIntegrationLog.Severity.ERROR,
            error_code="FACTORY_ERROR",
            error_message="An error generated by the factory.",
            completed_at=factory.LazyFunction(timezone.now),
        )
        with_request_data = factory.Trait(
            request_data=factory.LazyFunction(
                lambda: {
                    "method": "POST",
                    "endpoint": "/api/v1/transactions",
                    "headers": {"content_type": "application/json"},
                    "payload": {"amount": 2500, "currency": "NGN"},
                }
            )
        )
        with_response_data = factory.Trait(
            response_data=factory.LazyFunction(
                lambda: {
                    "status_code": 200,
                    "body": {"success": True, "reference": "provider-reference"},
                }
            )
        )
        with_context = factory.Trait(
            context=factory.LazyFunction(
                lambda: {
                    "organization_id": "organization-123",
                    "integration_version": "1.0.0",
                }
            )
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "created_by": "factory",
                    "component": "payment_provider_integration",
                }
            )
        )
        with_retries = factory.Trait(retry_count=3)
        with_duration = factory.Trait(duration_ms=1500)