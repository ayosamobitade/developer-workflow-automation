import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderWebhookEndpointFactory(DjangoModelFactory):
    """Factory for creating payment provider webhook endpoints."""

    class Meta:
        model = PaymentProviderWebhookEndpoint

    provider = factory.SubFactory(PaymentProviderFactory)
    name = factory.Sequence(lambda n: f"Webhook Endpoint {n}")
    description = factory.Faker("paragraph")
    url = factory.Sequence(
        lambda n: f"https://webhooks.example.com/provider/{n}/events"
    )
    environment = PaymentProviderWebhookEndpoint.Environment.LIVE
    status = PaymentProviderWebhookEndpoint.Status.PENDING
    authentication_type = PaymentProviderWebhookEndpoint.AuthenticationType.NONE
    authentication_config = factory.LazyFunction(dict)
    signing_secret = ""
    subscribed_events = factory.LazyFunction(
        lambda: [
            "payment.successful",
            "payment.failed",
        ]
    )
    custom_headers = factory.LazyFunction(dict)
    http_method = "POST"
    timeout_seconds = 30
    maximum_attempts = 5
    retry_interval_seconds = 60
    retry_backoff_multiplier = "2.00"
    maximum_retry_interval_seconds = 3600
    verify_ssl = True
    allow_redirects = False
    consecutive_failure_count = 0
    total_delivery_count = 0
    successful_delivery_count = 0
    failed_delivery_count = 0
    is_primary = False
    is_active = True
    suspension_reason = ""
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
            activated_at=factory.LazyFunction(factory.Faker("date_time", tzinfo=None)),
        )
        inactive = factory.Trait(
            status=PaymentProviderWebhookEndpoint.Status.INACTIVE,
            is_active=False,
        )
        suspended = factory.Trait(
            status=PaymentProviderWebhookEndpoint.Status.SUSPENDED,
            is_active=False,
            suspended_at=factory.LazyFunction(factory.Faker("date_time", tzinfo=None)),
            suspension_reason="Temporarily suspended by administrator.",
        )
        disabled = factory.Trait(
            status=PaymentProviderWebhookEndpoint.Status.DISABLED,
            is_active=False,
            disabled_at=factory.LazyFunction(factory.Faker("date_time", tzinfo=None)),
        )
        failed = factory.Trait(
            status=PaymentProviderWebhookEndpoint.Status.FAILED,
            is_active=False,
        )
        test_environment = factory.Trait(
            environment=PaymentProviderWebhookEndpoint.Environment.TEST,
        )
        both_environments = factory.Trait(
            environment=PaymentProviderWebhookEndpoint.Environment.BOTH,
        )
        bearer_authentication = factory.Trait(
            authentication_type=PaymentProviderWebhookEndpoint.AuthenticationType.BEARER,
            authentication_config=factory.LazyFunction(
                lambda: {"token": "encrypted-test-token"}
            ),
        )
        basic_authentication = factory.Trait(
            authentication_type=PaymentProviderWebhookEndpoint.AuthenticationType.BASIC,
            authentication_config=factory.LazyFunction(
                lambda: {
                    "username": "webhook-user",
                    "password": "encrypted-test-password",
                }
            ),
        )
        api_key_authentication = factory.Trait(
            authentication_type=PaymentProviderWebhookEndpoint.AuthenticationType.API_KEY,
            authentication_config=factory.LazyFunction(
                lambda: {
                    "header": "X-API-Key",
                    "key": "encrypted-test-key",
                }
            ),
        )
        hmac_authentication = factory.Trait(
            authentication_type=PaymentProviderWebhookEndpoint.AuthenticationType.HMAC,
            signing_secret="encrypted-test-signing-secret",
        )
        custom_authentication = factory.Trait(
            authentication_type=PaymentProviderWebhookEndpoint.AuthenticationType.CUSTOM,
            authentication_config=factory.LazyFunction(
                lambda: {"scheme": "custom"}
            ),
        )
        with_custom_headers = factory.Trait(
            custom_headers=factory.LazyFunction(
                lambda: {
                    "X-Webhook-Source": "payment-provider",
                    "X-Integration-Version": "1",
                }
            ),
        )
        without_subscriptions = factory.Trait(
            subscribed_events=factory.LazyFunction(list),
        )
        primary = factory.Trait(
            is_primary=True,
        )
        with_delivery_history = factory.Trait(
            total_delivery_count=10,
            successful_delivery_count=8,
            failed_delivery_count=2,
            consecutive_failure_count=1,
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "configuration": {
                        "enabled": True,
                        "environment": "live",
                    },
                }
            ),
        )
        with_custom_retry_settings = factory.Trait(
            timeout_seconds=45,
            maximum_attempts=8,
            retry_interval_seconds=120,
            retry_backoff_multiplier="1.50",
            maximum_retry_interval_seconds=7200,
        )
        with_redirects = factory.Trait(
            allow_redirects=True,
        )
        without_ssl_verification = factory.Trait(
            verify_ssl=False,
        )