import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.notifications.payment_link_notification_log import (
    PaymentLinkNotificationLog,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_configuration_factory import (
    PaymentLinkNotificationConfigurationFactory,
)


class PaymentLinkNotificationLogFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkNotificationLog

    configuration = factory.SubFactory(
        PaymentLinkNotificationConfigurationFactory
    )

    event_type = "payment.succeeded"
    event_reference = factory.Sequence(
        lambda n: f"payment-event-{n}"
    )
    channel = "email"
    status = PaymentLinkNotificationLog.DeliveryStatus.PENDING
    attempt_type = PaymentLinkNotificationLog.AttemptType.INITIAL
    attempt_number = 1

    recipient = factory.LazyAttribute(
        lambda obj: obj.configuration.recipient or "customer@example.com"
    )
    recipient_reference = ""
    provider = "test-provider"
    provider_message_id = ""
    template_reference = "payment-confirmation"
    subject = "Payment received"
    content_reference = ""

    request_metadata = factory.LazyFunction(
        lambda: {
            "event_source": "payment_link",
            "environment": "test",
        }
    )
    response_metadata = factory.LazyFunction(dict)

    error_code = ""
    error_message = ""
    is_retryable = False
    retry_after = None
    scheduled_at = None
    started_at = None
    completed_at = None
    duration_ms = None

    triggered_by_id = None
    correlation_id = factory.Sequence(
        lambda n: f"notification-correlation-{n}"
    )
    idempotency_key = factory.Sequence(
        lambda n: f"notification-idempotency-{n}"
    )
    metadata = factory.LazyFunction(dict)

    @factory.post_generation
    def validate_model(self, create, extracted, **kwargs):
        if create:
            self.full_clean()

    class Params:
        processing = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.PROCESSING,
            started_at=factory.LazyFunction(timezone.now),
        )

        succeeded = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.SUCCEEDED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            provider_message_id="provider-message-success",
        )

        failed = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            error_code="DELIVERY_FAILED",
            error_message="The notification provider rejected the request.",
        )

        retryable_failure = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.FAILED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            error_code="TEMPORARY_FAILURE",
            error_message="The notification provider is temporarily unavailable.",
            is_retryable=True,
            retry_after=factory.LazyFunction(timezone.now),
        )

        skipped = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.SKIPPED,
            completed_at=factory.LazyFunction(timezone.now),
            error_message="Notification was skipped.",
        )

        cancelled = factory.Trait(
            status=PaymentLinkNotificationLog.DeliveryStatus.CANCELLED,
            completed_at=factory.LazyFunction(timezone.now),
            error_message="Notification was cancelled.",
        )

        retry = factory.Trait(
            attempt_type=PaymentLinkNotificationLog.AttemptType.RETRY,
            attempt_number=2,
        )

        email = factory.Trait(channel="email")
        sms = factory.Trait(channel="sms")
        whatsapp = factory.Trait(channel="whatsapp")
        webhook = factory.Trait(channel="webhook")

        with_recipient_reference = factory.Trait(
            recipient_reference="recipient-reference-123"
        )

        with_provider_message = factory.Trait(
            provider_message_id="provider-message-123"
        )

        with_delivery_metadata = factory.Trait(
            request_metadata=factory.LazyFunction(
                lambda: {
                    "request_id": "request-123",
                    "event_source": "payment_link",
                }
            ),
            response_metadata=factory.LazyFunction(
                lambda: {
                    "provider_status": "accepted",
                    "response_reference": "response-123",
                }
            ),
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "automated_notification",
                    "priority": "normal",
                }
            ),
        )

        with_correlation = factory.Trait(
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
        )