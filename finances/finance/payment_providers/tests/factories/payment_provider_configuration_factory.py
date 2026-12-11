import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)
from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)


class PaymentProviderTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderType
        django_get_or_create = ("type",)

    code = "payment-gateway"
    name = "Payment Gateway"
    type = PaymentProviderType.TypeChoices.PAYMENT_GATEWAY
    description = "Payment gateway provider type."
    is_active = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProvider
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"test-payment-provider-{n}")
    name = factory.Sequence(lambda n: f"Test Payment Provider {n}")
    legal_name = factory.LazyAttribute(
        lambda obj: f"{obj.name} Limited"
    )
    description = "Payment provider created for automated tests."
    provider_type = factory.SubFactory(PaymentProviderTypeFactory)
    integration_mode = PaymentProvider.IntegrationMode.API
    website_url = "https://provider.example.com"
    documentation_url = "https://provider.example.com/docs"
    support_email = "support@provider.example.com"
    support_phone = "+10000000000"
    logo_url = "https://provider.example.com/logo.png"
    is_active = True
    is_enabled = True
    is_test_mode_supported = True
    is_live_mode_supported = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderEnvironmentFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderEnvironment
        django_get_or_create = ("code",)

    code = "sandbox"
    name = "Sandbox"
    environment_type = PaymentProviderEnvironment.EnvironmentType.SANDBOX
    description = "Non-live payment processing environment."
    is_test = True
    is_live = False
    is_active = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderConfigurationFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderConfiguration

    provider = factory.SubFactory(PaymentProviderFactory)
    environment = factory.SubFactory(PaymentProviderEnvironmentFactory)
    name = factory.Sequence(
        lambda n: f"Payment Provider Configuration {n}"
    )
    description = "Configuration created for automated tests."
    configuration = factory.LazyFunction(
        lambda: {
            "base_url": "https://sandbox.provider.example.com",
            "request_timeout": 30,
            "retry_attempts": 3,
            "verify_ssl": True,
            "features": {
                "refunds": True,
                "webhooks": True,
            },
        }
    )
    version = 1
    is_active = True
    is_default = False
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(
        lambda: {
            "source": "automated_test",
            "purpose": "factory_fixture",
        }
    )