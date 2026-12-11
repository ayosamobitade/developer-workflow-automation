Pythonimport factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.alternative_payment_methods.ussd_payment_method import (
    USSDPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class USSDPaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = USSDPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)

    provider_type = USSDPaymentMethod.USSDProviderType.BANK
    provider_name = factory.Sequence(lambda n: f"Test Bank {n}")

    channel_type = USSDPaymentMethod.USSDChannelType.BANKING
    channel_name = factory.Sequence(lambda n: f"Banking Channel {n}")

    ussd_code = factory.Sequence(lambda n: f"*737{n}#")

    country_code = "NG"
    currency = "NGN"

    instructions = "Dial the USSD code from your registered mobile number."

    is_available = True
    requires_mobile_number = True
    supports_smartphone = True
    supports_feature_phone = True

    metadata = factory.LazyFunction(dict)

    class Params:
        bank = factory.Trait(
            provider_type=USSDPaymentMethod.USSDProviderType.BANK,
        )

        mobile_network = factory.Trait(
            provider_type=USSDPaymentMethod.USSDProviderType.MOBILE_NETWORK,
        )

        payment_provider = factory.Trait(
            provider_type=USSDPaymentMethod.USSDProviderType.PAYMENT_PROVIDER,
        )

        financial_institution = factory.Trait(
            provider_type=USSDPaymentMethod.USSDProviderType.FINANCIAL_INSTITUTION,
        )

        other_provider = factory.Trait(
            provider_type=USSDPaymentMethod.USSDProviderType.OTHER,
            provider_name=factory.Sequence(
                lambda n: f"Other USSD Provider {n}"
            ),
        )

        banking = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.BANKING,
        )

        mobile_money = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.MOBILE_MONEY,
        )

        bill_payment = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.BILL_PAYMENT,
        )

        merchant_payment = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.MERCHANT_PAYMENT,
        )

        account_services = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.ACCOUNT_SERVICES,
        )

        other_channel = factory.Trait(
            channel_type=USSDPaymentMethod.USSDChannelType.OTHER,
            channel_name=factory.Sequence(
                lambda n: f"Other USSD Channel {n}"
            ),
        )

        unavailable = factory.Trait(
            is_available=False,
        )

        smartphone_only = factory.Trait(
            supports_smartphone=True,
            supports_feature_phone=False,
        )

        feature_phone_only = factory.Trait(
            supports_smartphone=False,
            supports_feature_phone=True,
        )

        no_supported_phone = factory.Trait(
            supports_smartphone=False,
            supports_feature_phone=False,
        )

        no_mobile_number_required = factory.Trait(
            requires_mobile_number=False,
        )

        without_instructions = factory.Trait(
            instructions="",
        )

        without_country = factory.Trait(
            country_code="",
        )

        without_currency = factory.Trait(
            currency="",
        )

        without_provider_name = factory.Trait(
            provider_name="",
        )

        without_channel_name = factory.Trait(
            channel_name="",
        )

        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )