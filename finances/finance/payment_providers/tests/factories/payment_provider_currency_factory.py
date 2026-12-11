from datetime import timedelta

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_coverage.payment_provider_currency import (
    PaymentProviderCurrency,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderCurrencyFactory(DjangoModelFactory):
    """Factory for creating payment provider currency records."""

    class Meta:
        model = PaymentProviderCurrency

    provider = factory.SubFactory(PaymentProviderFactory)
    currency_code = factory.Sequence(
        lambda n: (
            f"{chr(65 + (n // 676) % 26)}"
            f"{chr(65 + (n // 26) % 26)}"
            f"{chr(65 + n % 26)}"
        )
    )
    currency_name = factory.Sequence(lambda n: f"Test Currency {n}")
    currency_symbol = factory.Sequence(lambda n: f"¤{n}")
    decimal_places = 2
    status = PaymentProviderCurrency.CurrencyStatus.PENDING
    is_active = False
    is_default = False
    supports_collections = True
    supports_payouts = False
    supports_refunds = True
    supports_cross_border = False
    minimum_transaction_amount = None
    maximum_transaction_amount = None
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
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            is_active=True,
        )
        inactive = factory.Trait(
            status=PaymentProviderCurrency.CurrencyStatus.INACTIVE,
            is_active=False,
            is_default=False,
        )
        pending = factory.Trait(
            status=PaymentProviderCurrency.CurrencyStatus.PENDING,
            is_active=False,
            is_default=False,
        )
        suspended = factory.Trait(
            status=PaymentProviderCurrency.CurrencyStatus.SUSPENDED,
            is_active=False,
            is_default=False,
        )
        restricted = factory.Trait(
            status=PaymentProviderCurrency.CurrencyStatus.RESTRICTED,
            is_active=False,
            is_default=False,
        )
        default_currency = factory.Trait(
            provider=factory.SubFactory(
                PaymentProviderFactory,
                enabled=True,
            ),
            status=PaymentProviderCurrency.CurrencyStatus.ACTIVE,
            is_active=True,
            is_default=True,
        )
        zero_decimal = factory.Trait(
            decimal_places=0,
        )
        three_decimal = factory.Trait(
            decimal_places=3,
        )
        with_limits = factory.Trait(
            minimum_transaction_amount="1.000000",
            maximum_transaction_amount="100000.000000",
        )
        with_effective_period = factory.Trait(
            effective_from=factory.LazyFunction(
                lambda: timezone.now() - timedelta(days=30)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() + timedelta(days=30)
            ),
        )
        collections_only = factory.Trait(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=False,
        )
        payouts_only = factory.Trait(
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=False,
        )
        refunds_only = factory.Trait(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=True,
            supports_cross_border=False,
        )
        cross_border = factory.Trait(
            supports_cross_border=True,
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