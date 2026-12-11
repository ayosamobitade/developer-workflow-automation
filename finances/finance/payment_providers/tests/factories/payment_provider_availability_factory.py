Pythonimport factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_monitoring.payment_provider_availability import (
    PaymentProviderAvailability,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderAvailabilityFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderAvailability

    provider = factory.SubFactory(PaymentProviderFactory)

    status = PaymentProviderAvailability.Status.UNKNOWN
    environment = PaymentProviderAvailability.Environment.UNKNOWN
    availability_type = PaymentProviderAvailability.AvailabilityType.CURRENT

    name = factory.Sequence(lambda n: f"Provider availability {n}")
    description = factory.Faker("sentence")
    availability_percentage = factory.Faker(
        "pydecimal",
        left_digits=3,
        right_digits=2,
        positive=True,
        min_value=0,
        max_value=100,
    )
    uptime_duration_seconds = factory.Faker(
        "random_int",
        min=0,
        max=86400,
    )
    downtime_duration_seconds = factory.Faker(
        "random_int",
        min=0,
        max=3600,
    )

    started_at = None
    ended_at = None
    checked_at = factory.LazyFunction(timezone.now)
    next_check_at = None

    is_available = factory.LazyAttribute(
        lambda obj: obj.status == PaymentProviderAvailability.Status.AVAILABLE
    )
    is_active = True

    source = "automated_monitor"
    metadata = factory.LazyFunction(
        lambda: {
            "monitor": "payment_provider",
            "check_method": "automated",
        }
    )

    class Params:
        available = factory.Trait(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )
        partially_available = factory.Trait(
            status=PaymentProviderAvailability.Status.PARTIALLY_AVAILABLE,
            is_available=False,
        )
        unavailable = factory.Trait(
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
        )
        degraded = factory.Trait(
            status=PaymentProviderAvailability.Status.DEGRADED,
            is_available=False,
        )
        maintenance = factory.Trait(
            status=PaymentProviderAvailability.Status.MAINTENANCE,
            is_available=False,
        )
        live = factory.Trait(
            environment=PaymentProviderAvailability.Environment.LIVE,
        )
        test = factory.Trait(
            environment=PaymentProviderAvailability.Environment.TEST,
        )
        historical = factory.Trait(
            availability_type=PaymentProviderAvailability.AvailabilityType.HISTORICAL,
            started_at=factory.LazyAttribute(
                lambda obj: obj.checked_at - timezone.timedelta(hours=2)
            ),
            ended_at=factory.LazyAttribute(
                lambda obj: obj.checked_at - timezone.timedelta(hours=1)
            ),
        )
        scheduled = factory.Trait(
            availability_type=PaymentProviderAvailability.AvailabilityType.SCHEDULED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.checked_at + timezone.timedelta(hours=1)
            ),
        )
        incident = factory.Trait(
            availability_type=PaymentProviderAvailability.AvailabilityType.INCIDENT,
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
            started_at=factory.LazyAttribute(
                lambda obj: obj.checked_at - timezone.timedelta(minutes=30)
            ),
        )
        inactive = factory.Trait(is_active=False)