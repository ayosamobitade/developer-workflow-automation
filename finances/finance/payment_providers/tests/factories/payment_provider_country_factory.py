import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)


class PaymentProviderTypeSubFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderType
        django_get_or_create = ("type",)

    code = "PAYMENT_GATEWAY"
    name = "Payment Gateway"
    type = PaymentProviderType.TypeChoices.PAYMENT_GATEWAY
    description = "Payment gateway provider type."
    is_active = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderSubFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProvider

    code = factory.Sequence(lambda n: f"test-payment-provider-{n}")
    name = factory.Sequence(lambda n: f"Test Payment Provider {n}")
    legal_name = ""
    description = "Payment provider created for tests."
    provider_type = factory.SubFactory(PaymentProviderTypeSubFactory)
    integration_mode = PaymentProvider.IntegrationMode.API
    website_url = ""
    documentation_url = ""
    support_email = ""
    support_phone = ""
    logo_url = ""
    is_active = True
    is_enabled = True
    is_test_mode_supported = True
    is_live_mode_supported = True
    is_system = False
    display_order = 0
    metadata = factory.LazyFunction(dict)


class PaymentProviderCountryFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderCountry

    provider = factory.SubFactory(PaymentProviderSubFactory)
    country_code = factory.Sequence(
        lambda n: (
            chr(65 + (n // 26) % 26)
            + chr(65 + n % 26)
        )
    )
    country_name = factory.Sequence(lambda n: f"Test Country {n}")
    alpha3_code = ""
    numeric_code = ""
    status = PaymentProviderCountry.CoverageStatus.PENDING
    is_active = False
    supports_collections = True
    supports_payouts = False
    supports_refunds = True
    supports_cross_border = False
    display_order = 0
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=True,
        )
        inactive = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.INACTIVE,
            is_active=False,
        )
        pending = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.PENDING,
            is_active=False,
        )
        suspended = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.SUSPENDED,
            is_active=False,
        )
        restricted = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.RESTRICTED,
            is_active=False,
        )
        supports_all_operations = factory.Trait(
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
        )
        effective_now = factory.Trait(
            effective_from=factory.LazyFunction(timezone.now),
            effective_until=None,
        )
        expired = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.INACTIVE,
            is_active=False,
            effective_from=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )
        future = factory.Trait(
            status=PaymentProviderCountry.CoverageStatus.PENDING,
            is_active=False,
            effective_from=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=1)
            ),
        )