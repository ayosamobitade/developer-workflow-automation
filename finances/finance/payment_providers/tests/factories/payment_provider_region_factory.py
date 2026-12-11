import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_coverage.payment_provider_region import (
    PaymentProviderRegion,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderRegionFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderRegion
        django_get_or_create = ("provider", "region_code")

    provider = factory.SubFactory(PaymentProviderFactory)

    region_code = factory.Sequence(lambda n: f"REGION_{n:06d}")
    region_name = factory.Faker("country")
    region_type = PaymentProviderRegion.RegionType.OTHER
    description = factory.Faker("sentence")
    status = PaymentProviderRegion.CoverageStatus.PENDING
    is_active = False

    supports_collections = True
    supports_payouts = False
    supports_refunds = True
    supports_cross_border = False

    display_order = factory.Sequence(lambda n: n)
    effective_from = None
    effective_until = None

    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            provider=factory.SubFactory(
                PaymentProviderFactory,
                is_active=True,
                is_enabled=True,
            ),
            status=PaymentProviderRegion.CoverageStatus.ACTIVE,
            is_active=True,
        )

        inactive = factory.Trait(
            status=PaymentProviderRegion.CoverageStatus.INACTIVE,
            is_active=False,
        )

        pending = factory.Trait(
            status=PaymentProviderRegion.CoverageStatus.PENDING,
            is_active=False,
        )

        suspended = factory.Trait(
            status=PaymentProviderRegion.CoverageStatus.SUSPENDED,
            is_active=False,
        )

        restricted = factory.Trait(
            status=PaymentProviderRegion.CoverageStatus.RESTRICTED,
            is_active=False,
        )

        continent = factory.Trait(
            region_type=PaymentProviderRegion.RegionType.CONTINENT,
        )

        subcontinent = factory.Trait(
            region_type=PaymentProviderRegion.RegionType.SUBCONTINENT,
        )

        economic_zone = factory.Trait(
            region_type=PaymentProviderRegion.RegionType.ECONOMIC_ZONE,
        )

        trade_bloc = factory.Trait(
            region_type=PaymentProviderRegion.RegionType.TRADE_BLOC,
        )

        geographic_zone = factory.Trait(
            region_type=PaymentProviderRegion.RegionType.GEOGRAPHIC_ZONE,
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

        with_effective_period = factory.Trait(
            effective_from=factory.LazyFunction(timezone.now),
            effective_until=factory.LazyAttribute(
                lambda obj: (
                    obj.effective_from + timezone.timedelta(days=365)
                )
            ),
        )

        expired = factory.Trait(
            effective_from=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=365)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )

        future = factory.Trait(
            effective_from=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=1)
            ),
            effective_until=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=366)
            ),
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "country_codes": ["NG", "GH", "KE"],
                    "currency_codes": ["NGN", "GHS", "KES"],
                    "source": "factory",
                }
            ),
        )

        with_description = factory.Trait(
            description="Payment services are supported throughout this region."
        )

        first_display = factory.Trait(display_order=0)
        later_display = factory.Trait(display_order=100)