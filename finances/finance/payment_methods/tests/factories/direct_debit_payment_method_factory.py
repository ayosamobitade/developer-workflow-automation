import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class DirectDebitPaymentMethodFactory(DjangoModelFactory):
    """Factory for creating valid direct debit payment method records."""

    class Meta:
        model = DirectDebitPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)

    debit_scheme = DirectDebitPaymentMethod.DebitScheme.SEPA_CORE
    debit_scheme_name = ""

    account_type = DirectDebitPaymentMethod.AccountType.CHECKING
    account_holder_type = (
        DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
    )

    account_holder_name = factory.Faker("name")
    bank_name = factory.Faker("company")
    bank_country = "NG"
    currency = "NGN"

    masked_account_identifier = factory.Sequence(
        lambda n: f"account-****-{n:04d}"
    )

    branch_name = factory.Faker("city")
    is_recurring_allowed = True

    metadata = factory.LazyFunction(dict)

    class Params:
        sepa_core = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_CORE,
            debit_scheme_name="",
            bank_country="DE",
            currency="EUR",
        )

        sepa_b2b = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.SEPA_B2B,
            debit_scheme_name="",
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.BUSINESS
            ),
            account_type=DirectDebitPaymentMethod.AccountType.BUSINESS,
            bank_country="DE",
            currency="EUR",
        )

        ach = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.ACH,
            debit_scheme_name="",
            bank_country="US",
            currency="USD",
        )

        bacs = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.BACS,
            debit_scheme_name="",
            bank_country="GB",
            currency="GBP",
        )

        becs = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.BECS,
            debit_scheme_name="",
            bank_country="AU",
            currency="AUD",
        )

        pad = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.PAD,
            debit_scheme_name="",
            bank_country="CA",
            currency="CAD",
        )

        other_scheme = factory.Trait(
            debit_scheme=DirectDebitPaymentMethod.DebitScheme.OTHER,
            debit_scheme_name="Custom Direct Debit Scheme",
        )

        checking_account = factory.Trait(
            account_type=DirectDebitPaymentMethod.AccountType.CHECKING,
        )

        savings_account = factory.Trait(
            account_type=DirectDebitPaymentMethod.AccountType.SAVINGS,
        )

        current_account = factory.Trait(
            account_type=DirectDebitPaymentMethod.AccountType.CURRENT,
        )

        business_account = factory.Trait(
            account_type=DirectDebitPaymentMethod.AccountType.BUSINESS,
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.BUSINESS
            ),
        )

        individual_account = factory.Trait(
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
            ),
        )

        other_account_type = factory.Trait(
            account_type=DirectDebitPaymentMethod.AccountType.OTHER,
        )

        other_account_holder = factory.Trait(
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.OTHER
            ),
        )

        recurring_allowed = factory.Trait(
            is_recurring_allowed=True,
        )

        recurring_disallowed = factory.Trait(
            is_recurring_allowed=False,
        )

        without_masked_identifier = factory.Trait(
            masked_account_identifier="",
        )

        without_bank_details = factory.Trait(
            bank_name="",
            branch_name="",
            bank_country="",
            currency="",
        )

        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )