Pythonimport factory
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)


class PaymentMethodSynchronizationLogFactory(factory.django.DjangoModelFactory):
    """Factory for building payment-method synchronization log entries.

    A synchronization instance must be supplied by the caller because its
    creation requires the payment method and provider relationship factories.
    """

    class Meta:
        model = PaymentMethodSynchronizationLog

    synchronization = None

    event_type = PaymentMethodSynchronizationLog.EventType.CREATED
    outcome = PaymentMethodSynchronizationLog.Outcome.UNKNOWN
    severity = PaymentMethodSynchronizationLog.Severity.INFO
    status = None
    previous_status = None
    direction = None
    trigger = None
    attempt_number = 0

    event_key = factory.Sequence(
        lambda n: f"payment-method-sync-event-{n}"
    )
    correlation_id = factory.Sequence(
        lambda n: f"payment-method-sync-correlation-{n}"
    )
    idempotency_key = ""
    provider_event_reference = ""

    actor_type = PaymentMethodSynchronizationLog.ActorType.SYSTEM
    actor_reference = ""
    source = "payment_methods"
    operation = ""
    message = ""
    error_code = ""
    error_message = ""

    request_summary = factory.LazyFunction(dict)
    response_summary = factory.LazyFunction(dict)
    event_metadata = factory.LazyFunction(dict)

    started_at = None
    completed_at = None
    occurred_at = factory.LazyFunction(timezone.now)
    duration_ms = None

    @factory.post_generation
    def ensure_synchronization(self, create, extracted, **kwargs):
        """Require an explicit synchronization relationship.

        This factory deliberately does not create a synchronization record:
        that model requires related payment-method and provider records, and
        their project factories are not part of this factory's dependencies.
        """
        if self.synchronization_id is None:
            raise ValueError(
                "Pass synchronization=<PaymentMethodSynchronization instance> "
                "when using PaymentMethodSynchronizationLogFactory."
            )

    class Params:
        successful = factory.Trait(
            event_type=PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
            outcome=PaymentMethodSynchronizationLog.Outcome.SUCCESS,
            attempt_number=1,
            status=PaymentMethodSynchronizationLog.Status.SUCCEEDED,
        )
        failed = factory.Trait(
            event_type=PaymentMethodSynchronizationLog.EventType.FAILED,
            outcome=PaymentMethodSynchronizationLog.Outcome.FAILURE,
            severity=PaymentMethodSynchronizationLog.Severity.ERROR,
            attempt_number=1,
            status=PaymentMethodSynchronizationLog.Status.FAILED,
            error_code="SYNC_FAILED",
            error_message="The synchronization attempt failed.",
        )
        started = factory.Trait(
            event_type=PaymentMethodSynchronizationLog.EventType.STARTED,
            outcome=PaymentMethodSynchronizationLog.Outcome.PENDING,
            attempt_number=1,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
        )
        retry_started = factory.Trait(
            event_type=PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            outcome=PaymentMethodSynchronizationLog.Outcome.PENDING,
            trigger=PaymentMethodSynchronizationLog.Trigger.RETRY,
            attempt_number=2,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
        )
        status_changed = factory.Trait(
            event_type=PaymentMethodSynchronizationLog.EventType.STATUS_CHANGED,
            previous_status=PaymentMethodSynchronizationLog.Status.PENDING,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
        )
        with_request = factory.Trait(
            request_summary=factory.LazyFunction(
                lambda: {
                    "method": "POST",
                    "endpoint": "/payment-methods/synchronize",
                }
            ),
        )
        with_response = factory.Trait(
            response_summary=factory.LazyFunction(
                lambda: {
                    "http_status": 200,
                    "result": "accepted",
                }
            ),
        )