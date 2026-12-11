import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_status_history import (
    PaymentLinkStatusHistory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkStatusHistoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkStatusHistory

    payment_link = factory.SubFactory(PaymentLinkFactory)

    previous_status = PaymentLink.Status.DRAFT
    new_status = PaymentLink.Status.ACTIVE

    changed_by_id = factory.LazyFunction(uuid.uuid4)
    change_source = PaymentLinkStatusHistory.ChangeSource.USER

    reason = factory.Faker("sentence")
    metadata = factory.LazyFunction(dict)

    changed_at = factory.LazyFunction(timezone.now)

    class Params:
        initial_status = factory.Trait(
            previous_status=None,
        )

        user_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.USER,
        )

        system_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM,
            changed_by_id=None,
        )

        automated_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.AUTOMATION,
            changed_by_id=None,
        )

        payment_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
            changed_by_id=None,
        )

        api_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.API,
        )

        admin_change = factory.Trait(
            change_source=PaymentLinkStatusHistory.ChangeSource.ADMIN,
        )

        activation = factory.Trait(
            previous_status=PaymentLink.Status.DRAFT,
            new_status=PaymentLink.Status.ACTIVE,
        )

        pause = factory.Trait(
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.PAUSED,
        )

        resume = factory.Trait(
            previous_status=PaymentLink.Status.PAUSED,
            new_status=PaymentLink.Status.ACTIVE,
        )

        expiration = factory.Trait(
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.EXPIRED,
            change_source=PaymentLinkStatusHistory.ChangeSource.SYSTEM,
            changed_by_id=None,
        )

        completion = factory.Trait(
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.COMPLETED,
            change_source=PaymentLinkStatusHistory.ChangeSource.PAYMENT,
            changed_by_id=None,
        )

        cancellation = factory.Trait(
            previous_status=PaymentLink.Status.ACTIVE,
            new_status=PaymentLink.Status.CANCELLED,
        )

        archival = factory.Trait(
            previous_status=PaymentLink.Status.COMPLETED,
            new_status=PaymentLink.Status.ARCHIVED,
        )

        with_reason = factory.Trait(
            reason="Status changed following an administrative review.",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "payment_link_service",
                    "request_id": str(uuid.uuid4()),
                }
            ),
        )

        without_actor = factory.Trait(
            changed_by_id=None,
        )

        historical = factory.Trait(
            changed_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
        )