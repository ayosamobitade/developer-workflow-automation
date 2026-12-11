import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class VirtualAccountPaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = VirtualAccountPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)

    account_type = VirtualAccountPaymentMethod.AccountType.STATIC
    account_number = factory.Sequence(
        lambda n: f"{1000000000 + n:010d}"
    )
    account_name = factory.Faker("name")
    bank_name = "Access Bank"
    bank_code = "044"
    provider_reference = factory.Sequence(
        lambda n: f"VIRTUAL-ACCOUNT-{n:08d}"
    )
    provider_name = "Virtual Account Provider"
    country_code = "NG"
    currency = "NGN"

    status = VirtualAccountPaymentMethod.AccountStatus.PENDING
    is_available = True
    is_reusable = True

    expires_at = None
    instructions = "Transfer funds to this account using your banking app."
    metadata = factory.LazyFunction(dict)

    @factory.post_generation
    def active(self, create, extracted, **kwargs):
        """
        Optionally create an active virtual account.

        Usage:
            VirtualAccountPaymentMethodFactory(active=True)
        """
        if extracted:
            self.status = VirtualAccountPaymentMethod.AccountStatus.ACTIVE
            self.is_available = True

            if create:
                self.save()

    @factory.post_generation
    def unavailable(self, create, extracted, **kwargs):
        """
        Optionally create an unavailable virtual account.

        Usage:
            VirtualAccountPaymentMethodFactory(unavailable=True)
        """
        if extracted:
            self.is_available = False

            if self.status == VirtualAccountPaymentMethod.AccountStatus.ACTIVE:
                self.status = VirtualAccountPaymentMethod.AccountStatus.INACTIVE

            if create:
                self.save()

    @factory.post_generation
    def expired(self, create, extracted, **kwargs):
        """
        Optionally create an expired virtual account.

        Usage:
            VirtualAccountPaymentMethodFactory(expired=True)
        """
        if extracted:
            self.status = VirtualAccountPaymentMethod.AccountStatus.EXPIRED
            self.is_available = False
            self.expires_at = timezone.now() - timezone.timedelta(days=1)

            if create:
                self.save()