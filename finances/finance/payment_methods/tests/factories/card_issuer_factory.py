import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)
from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)


def get_default_card_network():
    """
    Retrieve or create a reusable Visa network for issuer factory instances.

    This avoids depending on a separate CardNetworkFactory while ensuring
    every generated CardIssuer has a valid persisted network relationship.
    """
    network, _created = CardNetwork.objects.get_or_create(
        code=CardNetwork.NetworkCode.VISA,
        defaults={
            "name": "Visa",
            "display_name": "Visa",
            "network_type": CardNetwork.NetworkType.INTERNATIONAL,
            "supports_credit": True,
            "supports_debit": True,
            "supports_prepaid": True,
            "supports_virtual_cards": True,
            "supports_contactless": True,
            "supports_international_transactions": True,
            "is_active": True,
            "is_verified": True,
        },
    )
    return network


class CardIssuerFactory(DjangoModelFactory):
    """Factory for creating valid CardIssuer model instances."""

    class Meta:
        model = CardIssuer

    card_network = factory.LazyFunction(get_default_card_network)

    name = factory.Sequence(
        lambda n: f"Test Card Issuer {n + 1}"
    )
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    code = factory.Sequence(
        lambda n: f"ISSUER{n + 1:06d}"
    )

    issuer_type = CardIssuer.IssuerType.BANK

    description = factory.Faker("paragraph")
    country_code = "NG"
    country_name = "Nigeria"

    logo_url = factory.LazyAttribute(
        lambda obj: (
            f"https://example.com/logos/"
            f"{obj.country_code.lower()}-{obj.code.lower()}.png"
        )
    )
    website_url = factory.LazyAttribute(
        lambda obj: (
            f"https://www.{obj.code.lower()}.example.com"
        )
    )

    supports_credit = True
    supports_debit = True
    supports_prepaid = False
    supports_virtual_cards = False
    supports_contactless = True
    supports_international_cards = True

    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "integration_enabled": True,
        }
    )

    display_order = factory.Sequence(lambda n: n)
    is_active = True
    is_verified = True

    @factory.lazy_attribute
    def slug(self):
        return ""

    @classmethod
    def for_network(cls, card_network, **kwargs):
        """Create an issuer associated with a specific card network."""
        return cls.create(card_network=card_network, **kwargs)

    @classmethod
    def inactive(cls, **kwargs):
        """Create an inactive issuer."""
        return cls.create(is_active=False, **kwargs)

    @classmethod
    def unverified(cls, **kwargs):
        """Create an unverified issuer."""
        return cls.create(is_verified=False, **kwargs)

    @classmethod
    def unavailable(cls, **kwargs):
        """Create an issuer that cannot be selected for new card methods."""
        return cls.create(
            is_active=False,
            is_verified=False,
            **kwargs,
        )

    @classmethod
    def credit_only(cls, **kwargs):
        """Create an issuer that supports credit cards only."""
        return cls.create(
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
            **kwargs,
        )

    @classmethod
    def debit_only(cls, **kwargs):
        """Create an issuer that supports debit cards only."""
        return cls.create(
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
            **kwargs,
        )

    @classmethod
    def prepaid_only(cls, **kwargs):
        """Create an issuer that supports prepaid cards only."""
        return cls.create(
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
            **kwargs,
        )

    @classmethod
    def fintech(cls, **kwargs):
        """Create a fintech card issuer."""
        return cls.create(
            issuer_type=CardIssuer.IssuerType.FINTECH,
            **kwargs,
        )

    @classmethod
    def for_country(cls, country_code, country_name="", **kwargs):
        """Create an issuer for a specified country."""
        return cls.create(
            country_code=country_code,
            country_name=country_name,
            **kwargs,
        )