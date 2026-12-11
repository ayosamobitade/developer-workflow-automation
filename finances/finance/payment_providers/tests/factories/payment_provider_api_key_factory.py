import uuid
from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.models.provider_credentials.payment_provider_api_key import (
    PaymentProviderApiKey,
)


def _get_payment_provider():
    provider_type, _ = PaymentProviderType.objects.get_or_create(
        type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        defaults={
            "code": "PAYMENT_GATEWAY",
            "name": "Payment Gateway",
            "is_active": True,
        },
    )

    if not provider_type.is_active:
        provider_type.is_active = True
        provider_type.save(update_fields=["is_active", "updated_at"])

    provider_code = f"test-provider-{uuid.uuid4().hex[:12]}"
    return PaymentProvider.objects.create(
        code=provider_code,
        name=f"Test Payment Provider {provider_code}",
        provider_type=provider_type,
        integration_mode=PaymentProvider.IntegrationMode.API,
        is_active=True,
        is_enabled=True,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )


class PaymentProviderApiKeyFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderApiKey

    provider = factory.LazyFunction(_get_payment_provider)
    provider_account = None

    name = factory.Sequence(lambda n: f"Test API Key {n}")
    key_type = PaymentProviderApiKey.KeyType.SECRET
    environment = PaymentProviderApiKey.Environment.TEST

    api_key = factory.Sequence(
        lambda n: f"test_secret_api_key_{n}_{uuid.uuid4().hex}"
    )
    key_prefix = "test_secret"
    scopes = factory.LazyFunction(lambda: ["payments:read", "payments:write"])

    status = PaymentProviderApiKey.Status.PENDING
    is_active = False

    issued_at = factory.LazyFunction(timezone.now)
    expires_at = factory.LazyFunction(
        lambda: timezone.now() + timedelta(days=90)
    )
    last_used_at = None
    revoked_at = None
    last_rotated_at = None

    rotation_failure_count = 0
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "purpose": "automated_test",
        }
    )

    @factory.post_generation
    def active(self, create, extracted, **kwargs):
        if extracted:
            self.status = PaymentProviderApiKey.Status.ACTIVE
            self.is_active = True
            self.revoked_at = None
            if self.expires_at and self.expires_at <= timezone.now():
                self.expires_at = timezone.now() + timedelta(days=30)
            if create:
                self.save()

    @factory.post_generation
    def revoked(self, create, extracted, **kwargs):
        if extracted:
            self.status = PaymentProviderApiKey.Status.REVOKED
            self.is_active = False
            self.revoked_at = timezone.now()
            if create:
                self.save()

    @factory.post_generation
    def expired(self, create, extracted, **kwargs):
        if extracted:
            self.status = PaymentProviderApiKey.Status.EXPIRED
            self.is_active = False
            self.expires_at = timezone.now() - timedelta(days=1)
            if create:
                self.save()