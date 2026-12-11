import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_endpoint_factory import (
    PaymentProviderWebhookEndpointFactory,
)


class PaymentProviderWebhookSignatureFactory(DjangoModelFactory):
    """Factory for creating payment provider webhook signature records."""

    class Meta:
        model = PaymentProviderWebhookSignature

    endpoint = factory.SubFactory(PaymentProviderWebhookEndpointFactory)
    event = None
    algorithm = PaymentProviderWebhookSignature.Algorithm.HMAC_SHA256
    verification_status = (
        PaymentProviderWebhookSignature.VerificationStatus.PENDING
    )
    signature_header = "X-Webhook-Signature"
    signature_value_hash = factory.Sequence(
        lambda n: f"{n:064x}"
    )
    payload_hash = factory.Sequence(
        lambda n: f"{n:064x}"
    )
    signed_at = factory.LazyFunction(timezone.now)
    verified_at = None
    verification_error_code = ""
    verification_error_message = ""
    key_identifier = "webhook-key-v1"
    verification_duration_ms = 12
    is_active = True
    metadata = factory.LazyFunction(dict)

    class Params:
        verified = factory.Trait(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
            ),
            verified_at=factory.LazyFunction(timezone.now),
            verification_error_code="",
            verification_error_message="",
        )

        failed = factory.Trait(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.FAILED
            ),
            verified_at=None,
            verification_error_code="INVALID_SIGNATURE",
            verification_error_message=(
                "The supplied webhook signature could not be verified."
            ),
        )

        skipped = factory.Trait(
            verification_status=(
                PaymentProviderWebhookSignature.VerificationStatus.SKIPPED
            ),
            verified_at=None,
            verification_error_code="",
            verification_error_message="",
        )

        inactive = factory.Trait(
            is_active=False,
        )

        without_event = factory.Trait(
            event=None,
        )

        without_signature_metadata = factory.Trait(
            signature_header="",
            signature_value_hash="",
            payload_hash="",
            signed_at=None,
            key_identifier="",
            verification_duration_ms=None,
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "verification": {
                        "attempt": 1,
                        "provider": "test",
                    },
                }
            ),
        )

        hmac_sha384 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA384,
        )

        hmac_sha512 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.HMAC_SHA512,
        )

        rsa_sha256 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.RSA_SHA256,
        )

        rsa_sha384 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.RSA_SHA384,
        )

        rsa_sha512 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.RSA_SHA512,
        )

        ecdsa_sha256 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.ECDSA_SHA256,
        )

        ecdsa_sha384 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.ECDSA_SHA384,
        )

        ecdsa_sha512 = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.ECDSA_SHA512,
        )

        unknown_algorithm = factory.Trait(
            algorithm=PaymentProviderWebhookSignature.Algorithm.UNKNOWN,
        )