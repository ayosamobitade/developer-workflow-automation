import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_coverage.payment_provider_coverage import (
    PaymentProviderCoverage,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderCoverageFactory(DjangoModelFactory):
    """Factory for creating payment provider coverage configurations."""

    class Meta:
        model = PaymentProviderCoverage

    provider = factory.SubFactory(PaymentProviderFactory)
    name = factory.Sequence(lambda n: f"Payment Provider Coverage {n}")
    code = factory.Sequence(lambda n: f"COVERAGE-{n}")
    description = factory.Faker("paragraph")
    coverage_type = PaymentProviderCoverage.CoverageType.CUSTOM
    status = PaymentProviderCoverage.CoverageStatus.PENDING
    is_active = False
    supports_collections = True
    supports_payouts = False
    supports_refunds = True
    supports_cross_border = False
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
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
        )
        inactive = factory.Trait(
            status=PaymentProviderCoverage.CoverageStatus.INACTIVE,
            is_active=False,
        )
        pending = factory.Trait(
            status=PaymentProviderCoverage.CoverageStatus.PENDING,
            is_active=False,
        )
        suspended = factory.Trait(
            status=PaymentProviderCoverage.CoverageStatus.SUSPENDED,
            is_active=False,
        )
        restricted = factory.Trait(
            status=PaymentProviderCoverage.CoverageStatus.RESTRICTED,
            is_active=False,
        )
        global_coverage = factory.Trait(
            coverage_type=PaymentProviderCoverage.CoverageType.GLOBAL,
        )
        continental = factory.Trait(
            coverage_type=PaymentProviderCoverage.CoverageType.CONTINENTAL,
        )
        regional = factory.Trait(
            coverage_type=PaymentProviderCoverage.CoverageType.REGIONAL,
        )
        country = factory.Trait(
            coverage_type=PaymentProviderCoverage.CoverageType.COUNTRY,
        )
        custom = factory.Trait(
            coverage_type=PaymentProviderCoverage.CoverageType.CUSTOM,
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