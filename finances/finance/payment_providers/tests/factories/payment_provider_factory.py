import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)


class PaymentProviderFactory(DjangoModelFactory):
    """Factory for creating payment provider records."""

    class Meta:
        model = PaymentProvider

    code = factory.Sequence(lambda n: f"payment-provider-{n}")
    name = factory.Sequence(lambda n: f"Payment Provider {n}")
    legal_name = factory.LazyAttribute(
        lambda obj: f"{obj.name} Limited"
    )
    description = factory.Faker("paragraph")
    provider_type = factory.SubFactory(PaymentProviderTypeFactory)
    integration_mode = PaymentProvider.IntegrationMode.API
    website_url = factory.Faker(
        "url",
        schemes=["https"],
    )
    documentation_url = factory.Faker(
        "url",
        schemes=["https"],
    )
    support_email = factory.Faker("company_email")
    support_phone = factory.Faker("phone_number")
    logo_url = factory.Faker(
        "image_url",
        width=300,
        height=300,
    )
    is_active = True
    is_enabled = False
    is_test_mode_supported = True
    is_live_mode_supported = True
    is_system = False
    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            is_active=False,
            is_enabled=False,
        )
        enabled = factory.Trait(
            is_active=True,
            is_enabled=True,
        )
        disabled = factory.Trait(
            is_active=True,
            is_enabled=False,
        )
        system = factory.Trait(
            is_system=True,
        )
        test_only = factory.Trait(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        live_only = factory.Trait(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )
        sandbox = factory.Trait(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        hosted_checkout = factory.Trait(
            integration_mode=PaymentProvider.IntegrationMode.HOSTED_CHECKOUT,
        )
        redirect = factory.Trait(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )
        embedded = factory.Trait(
            integration_mode=PaymentProvider.IntegrationMode.EMBEDDED,
        )
        webhook = factory.Trait(
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )
        manual = factory.Trait(
            integration_mode=PaymentProvider.IntegrationMode.MANUAL,
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "configuration": {
                        "enabled": True,
                        "environment": "test",
                    },
                }
            ),
        )