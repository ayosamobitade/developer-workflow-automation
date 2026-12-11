import uuid

import factory
from faker import Faker

from core.finance.payment_links.models.destinations.payment_link_destination import (
    PaymentLinkDestination,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


fake = Faker()


class PaymentLinkDestinationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkDestination

    id = factory.LazyFunction(uuid.uuid4)

    payment_link = factory.SubFactory(PaymentLinkFactory)

    name = factory.Sequence(
        lambda n: f"Payment Link Destination {n + 1}"
    )

    destination_type = PaymentLinkDestination.DestinationType.WEBSITE

    url = factory.LazyFunction(fake.url)

    resource_type = ""
    resource_id = ""

    description = factory.Faker("sentence")

    status = PaymentLinkDestination.Status.ACTIVE

    is_default = False
    open_in_new_tab = False

    display_order = factory.Sequence(lambda n: n)

    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            status=PaymentLinkDestination.Status.INACTIVE,
        )

        archived = factory.Trait(
            status=PaymentLinkDestination.Status.ARCHIVED,
        )

        default = factory.Trait(
            is_default=True,
        )

        external = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.WEBSITE,
            url=factory.LazyFunction(fake.url),
            resource_type="",
            resource_id="",
        )

        product = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        course = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.COURSE,
            url="",
            resource_type="course",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        examination = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.EXAMINATION,
            url="",
            resource_type="examination",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        enrollment = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.ENROLLMENT,
            url="",
            resource_type="enrollment",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        invoice = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.INVOICE,
            url="",
            resource_type="invoice",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        document = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.DOCUMENT,
            url="",
            resource_type="document",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        custom_external = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url=factory.LazyFunction(fake.url),
            resource_type="",
            resource_id="",
        )

        custom_internal = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.CUSTOM,
            url="",
            resource_type="custom",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        internal = factory.Trait(
            destination_type=PaymentLinkDestination.DestinationType.PRODUCT,
            url="",
            resource_type="product",
            resource_id=factory.LazyFunction(
                lambda: str(uuid.uuid4())
            ),
        )

        open_in_new_tab_enabled = factory.Trait(
            open_in_new_tab=True,
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "reference": str(uuid.uuid4()),
                }
            ),
        )