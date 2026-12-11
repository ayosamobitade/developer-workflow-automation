import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)


class CardNetworkFactory(DjangoModelFactory):
    """Factory for creating valid card network directory records."""

    class Meta:
        model = CardNetwork
        django_get_or_create = ("code",)

    class Params:
        domestic = factory.Trait(
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code="NG",
            country_name="Nigeria",
        )
        regional = factory.Trait(
            network_type=CardNetwork.NetworkType.REGIONAL,
        )
        international = factory.Trait(
            network_type=CardNetwork.NetworkType.INTERNATIONAL,
            country_code="",
            country_name="",
        )
        inactive = factory.Trait(
            is_active=False,
        )
        unverified = factory.Trait(
            is_verified=False,
        )
        unavailable = factory.Trait(
            is_active=False,
            is_verified=False,
        )
        credit_only = factory.Trait(
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=False,
        )
        debit_only = factory.Trait(
            supports_credit=False,
            supports_debit=True,
            supports_prepaid=False,
        )
        prepaid_only = factory.Trait(
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=True,
        )

    name = factory.Sequence(
        lambda n: f"Card Network {n + 1}"
    )
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    slug = ""
    code = factory.Sequence(
        lambda n: tuple(
            CardNetwork.NetworkCode.values
        )[n % len(CardNetwork.NetworkCode.values)]
    )
    network_type = CardNetwork.NetworkType.INTERNATIONAL
    description = factory.Faker("paragraph")
    country_code = ""
    country_name = ""
    logo_url = factory.Faker("image_url")
    website_url = factory.Faker("url")
    supports_credit = True
    supports_debit = True
    supports_prepaid = True
    supports_virtual_cards = True
    supports_contactless = True
    supports_international_transactions = True
    metadata = factory.LazyFunction(dict)
    display_order = factory.Sequence(lambda n: n)
    is_active = True
    is_verified = True

    @classmethod
    def for_code(cls, code, **kwargs):
        """Create a network using a specific canonical network code."""
        return cls.create(code=code, **kwargs)

    @classmethod
    def for_country(cls, country_code, country_name="", **kwargs):
        """Create a domestic network associated with a country."""
        return cls.create(
            network_type=CardNetwork.NetworkType.DOMESTIC,
            country_code=country_code,
            country_name=country_name,
            **kwargs,
        )

    @classmethod
    def inactive_network(cls, **kwargs):
        """Create an inactive network."""
        return cls.create(is_active=False, **kwargs)

    @classmethod
    def unverified_network(cls, **kwargs):
        """Create an unverified network."""
        return cls.create(is_verified=False, **kwargs)