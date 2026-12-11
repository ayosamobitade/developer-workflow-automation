import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.bank_account_methods.bank import Bank


class BankFactory(DjangoModelFactory):
    class Meta:
        model = Bank
        django_get_or_create = ("country_code", "code")

    name = factory.Sequence(lambda n: f"Example Bank {n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    code = factory.Sequence(lambda n: f"BANK{n:06d}")
    country_code = "NG"
    country_name = "Nigeria"
    bank_type = Bank.BankType.COMMERCIAL
    swift_code = ""
    routing_number = ""
    supports_local_transfers = True
    supports_international_transfers = False
    logo_url = ""
    website_url = ""
    metadata = factory.LazyFunction(dict)
    display_order = factory.Sequence(lambda n: n)
    is_active = True
    is_verified = False

    @factory.lazy_attribute
    def slug(self):
        return ""