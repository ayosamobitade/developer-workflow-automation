import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link_owner import (
    PaymentLinkOwner,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkOwnerFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkOwner
        django_get_or_create = ()

    payment_link = factory.SubFactory(PaymentLinkFactory)

    owner_id = factory.LazyFunction(uuid.uuid4)
    assigned_by_id = factory.LazyFunction(uuid.uuid4)

    is_primary = False
    is_active = True

    assigned_at = factory.LazyFunction(timezone.now)
    revoked_at = None

    notes = factory.Faker("sentence")
    metadata = factory.LazyFunction(dict)

    class Params:
        primary = factory.Trait(
            is_primary=True,
            is_active=True,
        )

        inactive = factory.Trait(
            is_active=False,
            is_primary=False,
        )

        revoked = factory.Trait(
            is_active=False,
            is_primary=False,
            revoked_at=factory.LazyFunction(timezone.now),
        )

        without_assigner = factory.Trait(
            assigned_by_id=None,
        )

        without_notes = factory.Trait(
            notes="",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "assignment_type": "manual",
                }
            ),
        )

        historical = factory.Trait(
            is_active=False,
            is_primary=False,
            assigned_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            revoked_at=factory.LazyFunction(timezone.now),
        )