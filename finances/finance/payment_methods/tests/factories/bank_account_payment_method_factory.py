import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.bank_account_methods.bank import Bank
from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)


class PaymentMethodCategoryFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodCategory

    name = factory.Sequence(lambda n: f"Bank Payment Category {n}")
    code = factory.Sequence(lambda n: f"bank_category_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    description = "Bank payment methods."
    display_order = 0
    is_active = True


class PaymentMethodTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodType

    category = factory.SubFactory(PaymentMethodCategoryFactory)
    name = factory.Sequence(lambda n: f"Bank Account {n}")
    code = factory.Sequence(lambda n: f"bank_account_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    description = "Bank account payment instrument."
    display_order = 0
    is_active = True


class PaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethod

    payment_method_type = factory.SubFactory(PaymentMethodTypeFactory)
    display_name = factory.Sequence(lambda n: f"Bank Payment Method {n}")
    nickname = ""
    description = "Bank account payment method."
    masked_identifier = ""
    status = PaymentMethod.Status.ACTIVE
    verification_status = PaymentMethod.VerificationStatus.NOT_REQUIRED
    is_active = True
    is_verified = False
    is_reusable = True
    metadata = factory.Dict({})


class BankFactory(DjangoModelFactory):
    class Meta:
        model = Bank

    name = factory.Sequence(lambda n: f"Test Bank {n}")
    code = factory.Sequence(lambda n: f"test_bank_{n}")
    country_code = "NG"
    country_name = "Nigeria"
    bank_type = Bank.BankType.COMMERCIAL
    supports_local_transfers = True
    supports_international_transfers = False
    metadata = factory.Dict({})
    display_order = 0
    is_active = True
    is_verified = True


class BankAccountPaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = BankAccountPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)
    bank = factory.SubFactory(BankFactory)