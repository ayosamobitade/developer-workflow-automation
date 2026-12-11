import factory
from factory.django import DjangoModelFactory
from faker import Faker

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


fake = Faker()


class PaymentProviderMerchantAccountFactory(DjangoModelFactory):
    """Factory for creating payment provider merchant accounts."""

    class Meta:
        model = PaymentProviderMerchantAccount

    name = factory.LazyFunction(
        lambda: fake.company()
    )
    display_name = factory.LazyAttribute(
        lambda obj: obj.name
    )
    reference = factory.Sequence(
        lambda n: f"merchant-reference-{n}"
    )
    external_merchant_id = factory.Sequence(
        lambda n: f"external-merchant-{n}"
    )

    merchant_type = PaymentProviderMerchantAccount.MerchantType.COMPANY

    registration_number = factory.Sequence(
        lambda n: f"REG-{n:08d}"
    )
    tax_identification_number = factory.Sequence(
        lambda n: f"TAX-{n:08d}"
    )
    registered_country = "NG"
    registered_address = factory.LazyFunction(
        lambda: {
            "address_line_1": fake.street_address(),
            "city": fake.city(),
            "state": fake.state(),
            "postal_code": fake.postcode(),
            "country": "NG",
        }
    )

    contact_name = factory.LazyFunction(
        lambda: fake.name()
    )
    contact_email = factory.LazyFunction(
        lambda: fake.company_email()
    )
    contact_phone = factory.LazyFunction(
        lambda: fake.phone_number()[:50]
    )
    website_url = factory.LazyFunction(
        lambda: fake.url()
    )

    payment_provider_account = factory.SubFactory(
        PaymentProviderAccountFactory
    )

    status = PaymentProviderMerchantAccount.Status.PENDING
    is_active = False
    verified_at = None
    last_status_changed_at = None

    connection_error = ""
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "integration_type": "merchant",
        }
    )

    created_by = None
    updated_by = None

    class Params:
        verified = factory.Trait(
            status=PaymentProviderMerchantAccount.Status.VERIFIED,
            verified_at=factory.LazyFunction(
                lambda: fake.date_time_this_year(
                    tzinfo=__import__("datetime").timezone.utc
                )
            ),
            is_active=False,
        )

        active = factory.Trait(
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
            verified_at=None,
        )

        suspended = factory.Trait(
            status=PaymentProviderMerchantAccount.Status.SUSPENDED,
            is_active=False,
            verified_at=None,
        )

        rejected = factory.Trait(
            status=PaymentProviderMerchantAccount.Status.REJECTED,
            is_active=False,
            verified_at=None,
        )

        individual = factory.Trait(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.INDIVIDUAL,
        )

        sole_proprietor = factory.Trait(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.SOLE_PROPRIETOR,
        )

        partnership = factory.Trait(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.PARTNERSHIP,
        )

        non_profit = factory.Trait(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.NON_PROFIT,
        )

        government = factory.Trait(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.GOVERNMENT,
        )