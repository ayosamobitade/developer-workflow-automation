import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
    PaymentProviderWebhookAttempt,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_delivery_factory import (
    PaymentProviderWebhookDeliveryFactory,
)


class PaymentProviderWebhookAttemptFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderWebhookAttempt
        skip_postgeneration_save = True

    delivery = factory.SubFactory(PaymentProviderWebhookDeliveryFactory)
    attempt_number = factory.Sequence(lambda n: n + 1)
    status = PaymentProviderWebhookAttempt.Status.PENDING

    request_url = "https://example.com/webhooks/payment-provider"
    http_method = "POST"
    request_headers = factory.LazyFunction(dict)
    request_body = ""
    request_body_hash = ""

    response_status_code = None
    response_headers = factory.LazyFunction(dict)
    response_body = ""
    response_body_hash = ""

    started_at = factory.LazyFunction(timezone.now)
    completed_at = None
    duration_ms = None
    timeout_seconds = 30

    error_code = ""
    error_message = ""
    error_details = factory.LazyFunction(dict)

    is_retryable = False
    retry_scheduled_at = None
    remote_request_id = ""
    metadata = factory.LazyFunction(dict)

    class Params:
        processing = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.PROCESSING,
            completed_at=None,
        )

        succeeded = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            response_status_code=200,
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(seconds=1)
            ),
            duration_ms=1000,
        )

        failed = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(seconds=1)
            ),
            error_code="DELIVERY_FAILED",
            error_message="The remote endpoint returned an unsuccessful response.",
        )

        retryable_failed = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(seconds=1)
            ),
            error_code="DELIVERY_FAILED",
            error_message="The remote endpoint returned an unsuccessful response.",
            is_retryable=True,
            retry_scheduled_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(minutes=1)
            ),
        )

        timed_out = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(seconds=30)
            ),
            error_code="REQUEST_TIMEOUT",
            error_message="The webhook request timed out.",
        )

        aborted = factory.Trait(
            status=PaymentProviderWebhookAttempt.Status.ABORTED,
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at + timezone.timedelta(seconds=1)
            ),
        )

    @factory.post_generation
    def ensure_valid_timestamps(self, create, extracted, **kwargs):
        if self.completed_at is not None and self.started_at is not None:
            if self.completed_at < self.started_at:
                self.completed_at = self.started_at + timezone.timedelta(
                    milliseconds=1
                )