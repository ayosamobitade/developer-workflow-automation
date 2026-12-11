import uuid

import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.models.core.payment_link_version import (
    PaymentLinkVersion,
)


def create_payment_link():
    return PaymentLink.objects.create(
        organization_id=uuid.uuid4(),
        name="Tuition Payment",
        title="Pay Tuition Fees",
        amount_type=PaymentLink.AmountType.FIXED,
        amount="25000.0000",
        currency="NGN",
    )


class PaymentLinkVersionFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkVersion

    payment_link = factory.LazyFunction(create_payment_link)
    version_number = factory.Sequence(lambda n: n + 1)

    snapshot = factory.LazyAttribute(
        lambda obj: {
            "name": obj.payment_link.name,
            "title": obj.payment_link.title,
            "description": obj.payment_link.description,
            "link_type": obj.payment_link.link_type,
            "purpose": obj.payment_link.purpose,
            "amount_type": obj.payment_link.amount_type,
            "amount": str(obj.payment_link.amount),
            "currency": obj.payment_link.currency,
            "is_public": obj.payment_link.is_public,
            "requires_authentication": (
                obj.payment_link.requires_authentication
            ),
            "allow_partial_payment": (
                obj.payment_link.allow_partial_payment
            ),
            "allow_overpayment": obj.payment_link.allow_overpayment,
            "max_uses": obj.payment_link.max_uses,
            "max_uses_per_customer": (
                obj.payment_link.max_uses_per_customer
            ),
            "starts_at": (
                obj.payment_link.starts_at.isoformat()
                if obj.payment_link.starts_at
                else None
            ),
            "expires_at": (
                obj.payment_link.expires_at.isoformat()
                if obj.payment_link.expires_at
                else None
            ),
            "metadata": obj.payment_link.metadata,
        }
    )

    changed_fields = factory.LazyFunction(
        lambda: ["title", "amount"]
    )
    change_summary = factory.Faker(
        "sentence",
        nb_words=6,
    )
    change_reason = factory.Faker("paragraph")
    created_by_id = factory.LazyFunction(uuid.uuid4)