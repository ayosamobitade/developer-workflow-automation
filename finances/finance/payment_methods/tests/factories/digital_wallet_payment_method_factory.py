import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class DigitalWalletPaymentMethodFactory(DjangoModelFactory):
    """Factory for creating digital wallet payment method details."""

    class Meta:
        model = DigitalWalletPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)

    wallet_provider = (
        DigitalWalletPaymentMethod.WalletProvider.APPLE_PAY
    )
    wallet_provider_name = ""
    wallet_type = DigitalWalletPaymentMethod.WalletType.MOBILE_WALLET
    wallet_display_name = factory.Sequence(
        lambda n: f"Digital Wallet {n + 1}"
    )
    masked_wallet_identifier = factory.Sequence(
        lambda n: f"wallet-****-{n + 1:04d}"
    )
    is_tokenized = False
    metadata = factory.LazyFunction(dict)

    class Params:
        apple_pay = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.APPLE_PAY,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.DEVICE_WALLET,
            wallet_display_name="Apple Pay",
            is_tokenized=True,
        )

        google_pay = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.GOOGLE_PAY,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.DEVICE_WALLET,
            wallet_display_name="Google Pay",
            is_tokenized=True,
        )

        samsung_pay = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.SAMSUNG_PAY,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.DEVICE_WALLET,
            wallet_display_name="Samsung Pay",
            is_tokenized=True,
        )

        paypal = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.PAYPAL,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.ONLINE_WALLET,
            wallet_display_name="PayPal",
        )

        amazon_pay = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.AMAZON_PAY,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.ONLINE_WALLET,
            wallet_display_name="Amazon Pay",
        )

        payoneer = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.PAYONEER,
            wallet_provider_name="",
            wallet_type=DigitalWalletPaymentMethod.WalletType.ONLINE_WALLET,
            wallet_display_name="Payoneer",
        )

        other_provider = factory.Trait(
            wallet_provider=DigitalWalletPaymentMethod.WalletProvider.OTHER,
            wallet_provider_name="Custom Wallet Provider",
            wallet_type=DigitalWalletPaymentMethod.WalletType.OTHER,
            wallet_display_name="Custom Digital Wallet",
        )

        mobile_wallet = factory.Trait(
            wallet_type=DigitalWalletPaymentMethod.WalletType.MOBILE_WALLET,
        )

        online_wallet = factory.Trait(
            wallet_type=DigitalWalletPaymentMethod.WalletType.ONLINE_WALLET,
        )

        device_wallet = factory.Trait(
            wallet_type=DigitalWalletPaymentMethod.WalletType.DEVICE_WALLET,
        )

        merchant_wallet = factory.Trait(
            wallet_type=DigitalWalletPaymentMethod.WalletType.MERCHANT_WALLET,
        )

        tokenized = factory.Trait(
            is_tokenized=True,
        )

        not_tokenized = factory.Trait(
            is_tokenized=False,
        )

        without_identifier = factory.Trait(
            masked_wallet_identifier="",
        )

        without_display_name = factory.Trait(
            wallet_display_name="",
        )