import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_incident import (
    PaymentProviderHealthIncident,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderHealthIncidentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderHealthIncident

    provider = factory.SubFactory(PaymentProviderFactory)

    incident_type = PaymentProviderHealthIncident.IncidentType.API_FAILURE
    severity = PaymentProviderHealthIncident.Severity.MEDIUM
    status = PaymentProviderHealthIncident.Status.OPEN
    environment = PaymentProviderHealthIncident.Environment.LIVE

    title = factory.Sequence(lambda n: f"Payment provider incident {n + 1}")
    description = factory.Faker("paragraph")
    affected_services = factory.LazyFunction(
        lambda: ["payments", "transfers"]
    )
    affected_regions = factory.LazyFunction(lambda: ["west_africa"])
    affected_countries = factory.LazyFunction(lambda: ["NG"])
    impact_summary = factory.Faker("sentence")
    root_cause = ""
    resolution_summary = ""
    remediation_steps = factory.LazyFunction(list)
    external_reference = factory.Sequence(lambda n: f"INC-{n + 1:06d}")
    source = "health_monitor"
    metadata = factory.LazyFunction(dict)

    started_at = factory.LazyFunction(timezone.now)
    detected_at = None
    acknowledged_at = None
    identified_at = None
    resolved_at = None
    closed_at = None
    last_occurred_at = None

    occurrence_count = 1
    is_customer_visible = False
    is_active = True

    class Params:
        outage = factory.Trait(
            incident_type=PaymentProviderHealthIncident.IncidentType.OUTAGE,
            severity=PaymentProviderHealthIncident.Severity.CRITICAL,
            title=factory.Sequence(lambda n: f"Provider outage {n + 1}"),
            is_customer_visible=True,
        )
        degraded_performance = factory.Trait(
            incident_type=PaymentProviderHealthIncident.IncidentType.DEGRADED_PERFORMANCE,
            severity=PaymentProviderHealthIncident.Severity.HIGH,
        )
        intermittent_failure = factory.Trait(
            incident_type=PaymentProviderHealthIncident.IncidentType.INTERMITTENT_FAILURE,
            severity=PaymentProviderHealthIncident.Severity.MEDIUM,
        )
        security_incident = factory.Trait(
            incident_type=PaymentProviderHealthIncident.IncidentType.SECURITY_INCIDENT,
            severity=PaymentProviderHealthIncident.Severity.CRITICAL,
            is_customer_visible=True,
        )
        test_environment = factory.Trait(
            environment=PaymentProviderHealthIncident.Environment.TEST,
        )
        unknown_environment = factory.Trait(
            environment=PaymentProviderHealthIncident.Environment.UNKNOWN,
        )
        acknowledged = factory.Trait(
            status=PaymentProviderHealthIncident.Status.ACKNOWLEDGED,
            acknowledged_at=factory.LazyFunction(timezone.now),
        )
        identified = factory.Trait(
            status=PaymentProviderHealthIncident.Status.IDENTIFIED,
            identified_at=factory.LazyFunction(timezone.now),
        )
        resolved = factory.Trait(
            status=PaymentProviderHealthIncident.Status.RESOLVED,
            resolved_at=factory.LazyFunction(timezone.now),
            resolution_summary="The incident has been resolved.",
            is_active=False,
        )
        closed = factory.Trait(
            status=PaymentProviderHealthIncident.Status.CLOSED,
            resolved_at=factory.LazyFunction(timezone.now),
            closed_at=factory.LazyFunction(timezone.now),
            resolution_summary="The incident has been resolved and closed.",
            is_active=False,
        )
        reopened = factory.Trait(
            status=PaymentProviderHealthIncident.Status.REOPENED,
            is_active=True,
        )
        customer_visible = factory.Trait(is_customer_visible=True)
        recurring = factory.Trait(
            occurrence_count=3,
            last_occurred_at=factory.LazyFunction(timezone.now),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "monitor": "automated",
                    "alert_id": "alert-123",
                    "source_system": "provider-health",
                }
            ),
        )
        without_affected_services = factory.Trait(
            affected_services=factory.LazyFunction(list),
        )
        without_affected_regions = factory.Trait(
            affected_regions=factory.LazyFunction(list),
        )
        without_affected_countries = factory.Trait(
            affected_countries=factory.LazyFunction(list),
        )