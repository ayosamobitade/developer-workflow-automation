import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
    PaymentProviderPricingPlan,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderPricingPlanFactory(DjangoModelFactory):
    """Factory for creating payment provider pricing plans."""

    class Meta:
        model = PaymentProviderPricingPlan

    provider = factory.SubFactory(PaymentProviderFactory)
    name = factory.Sequence(lambda n: f"Pricing Plan {n}")
    code = factory.Sequence(lambda n: f"pricing-plan-{n}")
    description = factory.Faker("paragraph")
    plan_type = PaymentProviderPricingPlan.PlanType.STANDARD
    status = PaymentProviderPricingPlan.Status.DRAFT
    is_default = False
    priority = factory.Sequence(lambda n: n % 65536)
    effective_from = None
    effective_until = None
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
        )
        inactive = factory.Trait(
            status=PaymentProviderPricingPlan.Status.INACTIVE,
        )
        archived = factory.Trait(
            status=PaymentProviderPricingPlan.Status.ARCHIVED,
        )
        default = factory.Trait(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )
        standard = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.STANDARD,
        )
        custom = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.CUSTOM,
        )
        enterprise = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.ENTERPRISE,
        )
        volume_based = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.VOLUME_BASED,
        )
        negotiated = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.NEGOTIATED,
        )
        promotional = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.PROMOTIONAL,
        )
        other = factory.Trait(
            plan_type=PaymentProviderPricingPlan.PlanType.OTHER,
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
        without_description = factory.Trait(
            description="",
        )