import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)


class PaymentLinkProviderFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkProvider
        skip_postgeneration_save = True

    code = factory.Sequence(lambda n: f"payment-provider-{n}")
    name = factory.Faker("company")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    description = factory.Faker("sentence")

    provider_type = PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
    status = PaymentLinkProvider.Status.ACTIVE
    environment = PaymentLinkProvider.Environment.BOTH

    website_url = factory.Faker("url")
    documentation_url = factory.Faker("url")
    logo_reference = factory.LazyAttribute(
        lambda obj: f"payment-providers/{obj.code}/logo.svg"
    )

    supported_currencies = factory.LazyFunction(
        lambda: ["NGN", "USD", "GBP"],
    )
    supported_countries = factory.LazyFunction(
        lambda: ["NG", "US", "GB"],
    )
    supported_payment_methods = factory.LazyFunction(
        lambda: ["card", "bank-transfer", "ussd"],
    )

    capabilities = factory.LazyFunction(
        lambda: {
            "refunds": True,
            "recurring_payments": True,
            "transaction_verification": True,
        },
    )
    configuration_schema = factory.LazyFunction(
        lambda: {
            "type": "object",
            "properties": {
                "merchant_reference": {
                    "type": "string",
                    "required": True,
                },
            },
        },
    )
    metadata = factory.LazyFunction(
        lambda: {
            "integration_category": "payment",
            "managed_by": "platform",
        },
    )

    is_featured = False
    is_test_mode_supported = True
    is_live_mode_supported = True
    priority = 100

    class Params:
        featured = factory.Trait(
            is_featured=True,
            priority=10,
        )

        sandbox_only = factory.Trait(
            environment=PaymentLinkProvider.Environment.SANDBOX,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        production_only = factory.Trait(
            environment=PaymentLinkProvider.Environment.PRODUCTION,
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        inactive = factory.Trait(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        maintenance = factory.Trait(
            status=PaymentLinkProvider.Status.MAINTENANCE,
        )

        deprecated = factory.Trait(
            status=PaymentLinkProvider.Status.DEPRECATED,
        )

        payment_gateway = factory.Trait(
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        )

        bank = factory.Trait(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )

        mobile_money = factory.Trait(
            provider_type=PaymentLinkProvider.ProviderType.MOBILE_MONEY,
        )

        digital_wallet = factory.Trait(
            provider_type=PaymentLinkProvider.ProviderType.DIGITAL_WALLET,
        )

        other = factory.Trait(
            provider_type=PaymentLinkProvider.ProviderType.OTHER,
        )

        card_only = factory.Trait(
            supported_payment_methods=["card"],
        )

        nigeria_only = factory.Trait(
            supported_countries=["NG"],
            supported_currencies=["NGN"],
        )

        refunds_supported = factory.Trait(
            capabilities=factory.LazyFunction(
                lambda: {"refunds": True},
            ),
        )

        recurring_supported = factory.Trait(
            capabilities=factory.LazyFunction(
                lambda: {"recurring_payments": True},
            ),
        )

        no_supported_currencies = factory.Trait(
            supported_currencies=factory.LazyFunction(list),
        )

        no_supported_countries = factory.Trait(
            supported_countries=factory.LazyFunction(list),
        )

        no_supported_payment_methods = factory.Trait(
            supported_payment_methods=factory.LazyFunction(list),
        )