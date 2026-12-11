import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderAuditLogFactory(DjangoModelFactory):
    """Factory for creating payment provider audit log records."""

    class Meta:
        model = PaymentProviderAuditLog

    payment_provider = factory.SubFactory(PaymentProviderFactory)
    actor = None
    actor_identifier = factory.Sequence(
        lambda n: f"payment-provider-audit-actor-{n}"
    )

    action = PaymentProviderAuditLog.Action.UPDATED
    category = PaymentProviderAuditLog.Category.CONFIGURATION
    severity = PaymentProviderAuditLog.Severity.INFO
    outcome = PaymentProviderAuditLog.Outcome.SUCCESS
    source = PaymentProviderAuditLog.Source.SYSTEM

    event_type = factory.Sequence(
        lambda n: f"provider.configuration.updated.{n}"
    )
    description = factory.Faker("sentence")

    target_type = "PaymentProviderConfiguration"
    target_id = factory.Sequence(
        lambda n: f"provider-configuration-{n}"
    )
    target_label = factory.Sequence(
        lambda n: f"Payment provider configuration {n}"
    )

    changes = factory.LazyFunction(
        lambda: {
            "enabled": {
                "previous": False,
                "current": True,
            },
        }
    )
    previous_state = factory.LazyFunction(
        lambda: {
            "enabled": False,
            "environment": "test",
        }
    )
    new_state = factory.LazyFunction(
        lambda: {
            "enabled": True,
            "environment": "test",
        }
    )
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "automated": True,
        }
    )

    correlation_id = factory.Sequence(
        lambda n: f"payment-provider-audit-correlation-{n}"
    )
    request_id = factory.Sequence(
        lambda n: f"payment-provider-audit-request-{n}"
    )

    ip_address = factory.Faker("ipv4")
    user_agent = factory.Faker("user_agent")
    occurred_at = factory.LazyFunction(timezone.now)

    class Params:
        created = factory.Trait(
            action=PaymentProviderAuditLog.Action.CREATED,
            category=PaymentProviderAuditLog.Category.PROVIDER,
            event_type="provider.created",
            target_type="PaymentProvider",
            target_label="Payment provider",
            changes=factory.LazyFunction(
                lambda: {
                    "created": True,
                }
            ),
            previous_state=None,
            new_state=factory.LazyFunction(
                lambda: {
                    "is_active": True,
                }
            ),
        )

        updated = factory.Trait(
            action=PaymentProviderAuditLog.Action.UPDATED,
            category=PaymentProviderAuditLog.Category.CONFIGURATION,
            event_type="provider.configuration.updated",
        )

        deleted = factory.Trait(
            action=PaymentProviderAuditLog.Action.DELETED,
            category=PaymentProviderAuditLog.Category.PROVIDER,
            event_type="provider.deleted",
            target_type="PaymentProvider",
            target_label="Deleted payment provider",
            new_state=None,
        )

        activated = factory.Trait(
            action=PaymentProviderAuditLog.Action.ACTIVATED,
            category=PaymentProviderAuditLog.Category.PROVIDER,
            event_type="provider.activated",
        )

        deactivated = factory.Trait(
            action=PaymentProviderAuditLog.Action.DEACTIVATED,
            category=PaymentProviderAuditLog.Category.PROVIDER,
            event_type="provider.deactivated",
        )

        security = factory.Trait(
            category=PaymentProviderAuditLog.Category.SECURITY,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            source=PaymentProviderAuditLog.Source.ADMIN,
            event_type="provider.security.change",
        )

        critical = factory.Trait(
            severity=PaymentProviderAuditLog.Severity.CRITICAL,
        )

        high_severity = factory.Trait(
            severity=PaymentProviderAuditLog.Severity.HIGH,
        )

        medium_severity = factory.Trait(
            severity=PaymentProviderAuditLog.Severity.MEDIUM,
        )

        low_severity = factory.Trait(
            severity=PaymentProviderAuditLog.Severity.LOW,
        )

        failed = factory.Trait(
            outcome=PaymentProviderAuditLog.Outcome.FAILURE,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            event_type="provider.operation.failed",
        )

        denied = factory.Trait(
            outcome=PaymentProviderAuditLog.Outcome.DENIED,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            event_type="provider.operation.denied",
        )

        partial = factory.Trait(
            outcome=PaymentProviderAuditLog.Outcome.PARTIAL,
        )

        pending = factory.Trait(
            outcome=PaymentProviderAuditLog.Outcome.PENDING,
        )

        admin = factory.Trait(
            source=PaymentProviderAuditLog.Source.ADMIN,
        )

        api = factory.Trait(
            source=PaymentProviderAuditLog.Source.API,
        )

        webhook = factory.Trait(
            source=PaymentProviderAuditLog.Source.WEBHOOK,
        )

        background = factory.Trait(
            source=PaymentProviderAuditLog.Source.BACKGROUND,
        )

        automation = factory.Trait(
            source=PaymentProviderAuditLog.Source.AUTOMATION,
        )

        external = factory.Trait(
            source=PaymentProviderAuditLog.Source.EXTERNAL,
        )

        credential = factory.Trait(
            action=PaymentProviderAuditLog.Action.CREDENTIAL_ROTATED,
            category=PaymentProviderAuditLog.Category.CREDENTIAL,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            event_type="provider.credential.rotated",
            target_type="PaymentProviderCredential",
            target_label="Payment provider credential",
        )

        credential_revoked = factory.Trait(
            action=PaymentProviderAuditLog.Action.CREDENTIAL_REVOKED,
            category=PaymentProviderAuditLog.Category.CREDENTIAL,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            event_type="provider.credential.revoked",
            target_type="PaymentProviderCredential",
            target_label="Payment provider credential",
        )

        verification = factory.Trait(
            action=PaymentProviderAuditLog.Action.VERIFIED,
            category=PaymentProviderAuditLog.Category.VERIFICATION,
            event_type="provider.verification.completed",
        )

        verification_failed = factory.Trait(
            action=PaymentProviderAuditLog.Action.VERIFICATION_FAILED,
            category=PaymentProviderAuditLog.Category.VERIFICATION,
            outcome=PaymentProviderAuditLog.Outcome.FAILURE,
            severity=PaymentProviderAuditLog.Severity.HIGH,
            event_type="provider.verification.failed",
        )

        configuration = factory.Trait(
            action=PaymentProviderAuditLog.Action.CONFIGURED,
            category=PaymentProviderAuditLog.Category.CONFIGURATION,
            event_type="provider.configuration.updated",
        )

        transaction = factory.Trait(
            category=PaymentProviderAuditLog.Category.TRANSACTION,
            target_type="PaymentProviderTransaction",
            target_label="Payment provider transaction",
            event_type="provider.transaction.updated",
        )

        webhook_event = factory.Trait(
            category=PaymentProviderAuditLog.Category.WEBHOOK,
            source=PaymentProviderAuditLog.Source.WEBHOOK,
            target_type="PaymentProviderWebhook",
            target_label="Payment provider webhook",
            event_type="provider.webhook.received",
        )

        routing = factory.Trait(
            category=PaymentProviderAuditLog.Category.ROUTING,
            target_type="PaymentProviderRoutingRule",
            target_label="Payment provider routing rule",
            event_type="provider.routing.updated",
        )

        compliance = factory.Trait(
            category=PaymentProviderAuditLog.Category.COMPLIANCE,
            target_type="PaymentProviderComplianceRecord",
            target_label="Payment provider compliance record",
            event_type="provider.compliance.updated",
        )

        monitoring = factory.Trait(
            category=PaymentProviderAuditLog.Category.MONITORING,
            target_type="PaymentProviderHealthCheck",
            target_label="Payment provider health check",
            event_type="provider.monitoring.updated",
        )

        without_actor = factory.Trait(
            actor=None,
            actor_identifier="",
        )

        without_target = factory.Trait(
            target_type="",
            target_id="",
            target_label="",
        )

        without_snapshots = factory.Trait(
            previous_state=None,
            new_state=None,
        )

        without_changes = factory.Trait(
            changes=factory.LazyFunction(dict),
        )

        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )

        without_request_context = factory.Trait(
            correlation_id="",
            request_id="",
            ip_address=None,
            user_agent="",
        )

        without_description = factory.Trait(
            description="",
        )

        without_ip_address = factory.Trait(
            ip_address=None,
        )