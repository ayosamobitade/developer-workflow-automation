import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_coverage.payment_provider_payment_method import (
    PaymentProviderPaymentMethod,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderPaymentMethodFactory(DjangoModelFactory):
    """Factory for provider-specific payment method configurations."""

    class Meta:
        model = PaymentProviderPaymentMethod

    provider = factory.SubFactory(PaymentProviderFactory)

    method_code = factory.Sequence(lambda n: f"PAYMENT_METHOD_{n:06d}")
    method_name = factory.Sequence(lambda n: f"Payment Method {n}")
    method_type = PaymentProviderPaymentMethod.PaymentMethodType.CARD
    description = ""

    status = PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING
    is_active = False

    supports_collections = True
    supports_payouts = False
    supports_refunds = True
    supports_cross_border = False
    supports_recurring = False

    requires_customer_action = False
    requires_redirect = False
    requires_authorization = False

    minimum_transaction_amount = None
    maximum_transaction_amount = None

    settlement_delay_days = 0

    effective_from = None
    effective_until = None

    display_order = factory.Sequence(lambda n: n)
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            provider=factory.SubFactory(
                PaymentProviderFactory,
                enabled=True,
            ),
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE,
            is_active=True,
        )
        inactive = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
            is_active=False,
        )
        pending = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
            is_active=False,
        )
        suspended = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED,
            is_active=False,
        )
        restricted = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.RESTRICTED,
            is_active=False,
        )

        card = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
        )
        bank_transfer = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.BANK_TRANSFER,
        )
        bank_account = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.BANK_ACCOUNT,
        )
        mobile_money = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.MOBILE_MONEY,
        )
        ussd = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.USSD,
        )
        wallet = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.WALLET,
        )
        direct_debit = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.DIRECT_DEBIT,
        )
        qr_code = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.QR_CODE,
        )
        cash = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CASH,
        )
        cryptocurrency = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CRYPTOCURRENCY,
        )
        buy_now_pay_later = factory.Trait(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.BUY_NOW_PAY_LATER,
        )

        collections_only = factory.Trait(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=False,
        )
        payouts_only = factory.Trait(
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
        )
        refunds_only = factory.Trait(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=True,
        )
        cross_border = factory.Trait(
            supports_cross_border=True,
        )
        recurring = factory.Trait(
            supports_recurring=True,
        )

        requires_customer_action = factory.Trait(
            requires_customer_action=True,
        )
        requires_redirect = factory.Trait(
            requires_redirect=True,
            requires_customer_action=True,
        )
        requires_authorization = factory.Trait(
            requires_authorization=True,
        )

        with_limits = factory.Trait(
            minimum_transaction_amount="10.000000",
            maximum_transaction_amount="100000.000000",
        )
        with_minimum_limit = factory.Trait(
            minimum_transaction_amount="10.000000",
        )
        with_maximum_limit = factory.Trait(
            maximum_transaction_amount="100000.000000",
        )

        with_effective_period = factory.Trait(
            effective_from=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )
        expired = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
            is_active=False,
            effective_from=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )
        future = factory.Trait(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
            is_active=False,
            effective_from=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=1)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "integration_method": "hosted",
                    "configuration_version": 1,
                }
            ),
        )