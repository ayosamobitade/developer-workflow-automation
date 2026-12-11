import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class PaymentMethodAuditLogFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodAuditLog

    payment_method = factory.SubFactory(PaymentMethodFactory)

    event_type = PaymentMethodAuditLog.EventType.CREATED
    actor_type = PaymentMethodAuditLog.ActorType.SYSTEM
    actor_id = factory.Sequence(lambda n: f"system-actor-{n:06d}")
    actor_name = factory.Faker("name")
    actor_email = factory.Faker("email")
    severity = PaymentMethodAuditLog.Severity.INFO

    description = factory.Faker("sentence")
    changes = factory.LazyFunction(
        lambda: {
            "status": {
                "before": "PENDING",
                "after": "ACTIVE",
            }
        }
    )
    metadata = factory.LazyFunction(
        lambda: {
            "source": "automated_test",
            "environment": "test",
        }
    )

    correlation_id = factory.Sequence(
        lambda n: f"payment-correlation-{n:08d}"
    )
    request_id = factory.Sequence(
        lambda n: f"payment-request-{n:08d}"
    )
    source = "payment_methods"
    ip_address = "192.0.2.10"
    user_agent = "PaymentMethodAuditLogFactory/1.0"

    class Params:
        critical = factory.Trait(
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
        )
        warning = factory.Trait(
            severity=PaymentMethodAuditLog.Severity.WARNING,
        )
        error = factory.Trait(
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        verification_failed = factory.Trait(
            event_type=PaymentMethodAuditLog.EventType.VERIFICATION_FAILED,
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        provider_sync_failed = factory.Trait(
            event_type=PaymentMethodAuditLog.EventType.PROVIDER_SYNC_FAILED,
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        without_payment_method = factory.Trait(
            payment_method=None,
            payment_method_id_snapshot=factory.Sequence(
                lambda n: f"deleted-payment-method-{n:06d}"
            ),
        )
        without_changes = factory.Trait(
            changes=factory.LazyFunction(dict),
        )
        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )
        without_actor = factory.Trait(
            actor_type=PaymentMethodAuditLog.ActorType.UNKNOWN,
            actor_id="",
            actor_name="",
            actor_email="",
        )
        user_actor = factory.Trait(
            actor_type=PaymentMethodAuditLog.ActorType.USER,
            actor_name=factory.Faker("name"),
            actor_email=factory.Faker("email"),
        )
        provider_actor = factory.Trait(
            actor_type=PaymentMethodAuditLog.ActorType.PROVIDER,
            actor_name="Payment Provider",
            actor_email="",
        )