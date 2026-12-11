import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.destinations.payment_link_reference import (
    PaymentLinkReference,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkReferenceFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkReference

    class Params:
        product = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.PRODUCT,
            resource_type="product",
            resource_id=factory.Sequence(lambda n: f"product-{n}"),
        )
        course = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.COURSE,
            resource_type="course",
            resource_id=factory.Sequence(lambda n: f"course-{n}"),
        )
        examination = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.EXAMINATION,
            resource_type="examination",
            resource_id=factory.Sequence(lambda n: f"examination-{n}"),
        )
        enrollment = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.ENROLLMENT,
            resource_type="enrollment",
            resource_id=factory.Sequence(lambda n: f"enrollment-{n}"),
        )
        invoice = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.INVOICE,
            resource_type="invoice",
            resource_id=factory.Sequence(lambda n: f"invoice-{n}"),
        )
        document = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.DOCUMENT,
            resource_type="document",
            resource_id=factory.Sequence(lambda n: f"document-{n}"),
        )
        external = factory.Trait(
            reference_type=PaymentLinkReference.ReferenceType.EXTERNAL,
            external_reference=factory.Sequence(
                lambda n: f"external-{n}"
            ),
        )
        internal = factory.Trait(
            resource_type="custom_resource",
            resource_id=factory.Sequence(
                lambda n: f"resource-{n}"
            ),
        )
        inactive = factory.Trait(
            status=PaymentLinkReference.Status.INACTIVE,
        )
        archived = factory.Trait(
            status=PaymentLinkReference.Status.ARCHIVED,
        )
        primary = factory.Trait(
            is_primary=True,
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "verified": True,
                }
            ),
        )

    payment_link = factory.SubFactory(PaymentLinkFactory)

    name = factory.Sequence(
        lambda n: f"Payment Link Reference {n}"
    )

    reference_type = PaymentLinkReference.ReferenceType.GENERAL

    reference_code = factory.Sequence(
        lambda n: f"PLREF-{n:08d}"
    )

    resource_type = ""
    resource_id = ""
    external_reference = ""

    description = factory.Faker("sentence")

    status = PaymentLinkReference.Status.ACTIVE

    is_primary = False

    display_order = factory.Sequence(lambda n: n)

    metadata = factory.LazyFunction(dict)