import factory
from factory.django import DjangoModelFactory
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


def get_payment_provider_status(status_value):
    status_definitions = {
        PaymentProviderStatus.StatusChoices.PENDING: {
            "code": "pending",
            "name": "Pending",
        },
        PaymentProviderStatus.StatusChoices.ACTIVE: {
            "code": "active",
            "name": "Active",
        },
        PaymentProviderStatus.StatusChoices.INACTIVE: {
            "code": "inactive",
            "name": "Inactive",
        },
        PaymentProviderStatus.StatusChoices.SUSPENDED: {
            "code": "suspended",
            "name": "Suspended",
        },
        PaymentProviderStatus.StatusChoices.DEGRADED: {
            "code": "degraded",
            "name": "Degraded",
        },
        PaymentProviderStatus.StatusChoices.UNAVAILABLE: {
            "code": "unavailable",
            "name": "Unavailable",
        },
        PaymentProviderStatus.StatusChoices.MAINTENANCE: {
            "code": "maintenance",
            "name": "Maintenance",
        },
    }

    definition = status_definitions[status_value]

    status, _ = PaymentProviderStatus.objects.get_or_create(
        status=status_value,
        defaults={
            "code": definition["code"],
            "name": definition["name"],
            "is_active": True,
            "is_system": True,
            "is_available": status_value
            == PaymentProviderStatus.StatusChoices.ACTIVE,
            "is_terminal": False,
        },
    )

    return status


class PaymentProviderStatusHistoryFactory(DjangoModelFactory):
    """Factory for creating payment provider status history records."""

    class Meta:
        model = PaymentProviderStatusHistory

    provider = factory.SubFactory(PaymentProviderFactory)

    previous_status = factory.LazyFunction(
        lambda: get_payment_provider_status(
            PaymentProviderStatus.StatusChoices.PENDING
        )
    )

    new_status = factory.LazyFunction(
        lambda: get_payment_provider_status(
            PaymentProviderStatus.StatusChoices.ACTIVE
        )
    )

    previous_status_code = ""
    previous_status_name = ""
    new_status_code = ""
    new_status_name = ""

    reason = factory.Faker("sentence")
    source = factory.Iterator(
        [
            "admin",
            "monitor",
            "integration",
            "system",
        ]
    )

    changed_at = factory.LazyFunction(timezone.now)
    metadata = factory.LazyFunction(dict)

    class Params:
        initial_status = factory.Trait(
            previous_status=None,
            previous_status_code="",
            previous_status_name="",
        )

        inactive_transition = factory.Trait(
            previous_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.ACTIVE
                )
            ),
            new_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.INACTIVE
                )
            ),
        )

        suspended_transition = factory.Trait(
            previous_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.ACTIVE
                )
            ),
            new_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.SUSPENDED
                )
            ),
        )

        degraded_transition = factory.Trait(
            previous_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.ACTIVE
                )
            ),
            new_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.DEGRADED
                )
            ),
        )

        maintenance_transition = factory.Trait(
            previous_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.ACTIVE
                )
            ),
            new_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.MAINTENANCE
                )
            ),
        )

        unavailable_transition = factory.Trait(
            previous_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.ACTIVE
                )
            ),
            new_status=factory.LazyFunction(
                lambda: get_payment_provider_status(
                    PaymentProviderStatus.StatusChoices.UNAVAILABLE
                )
            ),
        )

        from_monitor = factory.Trait(
            source="monitor",
            reason="Automated health monitoring detected a status change.",
        )

        from_admin = factory.Trait(
            source="admin",
            reason="Status changed by an administrator.",
        )

        from_integration = factory.Trait(
            source="integration",
            reason="Status updated by an external integration.",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "event_id": "status-change-event",
                    "environment": "production",
                    "automated": True,
                }
            ),
        )

        without_reason = factory.Trait(
            reason="",
        )

        without_source = factory.Trait(
            source="",
        )