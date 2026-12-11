import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_accounts.payment_provider_sub_account import (
    PaymentProviderSubAccount,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


class PaymentProviderSubAccountFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderSubAccount
        django_get_or_create = (
            "payment_provider_account",
            "reference",
        )

    name = factory.Sequence(
        lambda n: f"Provider Sub-account {n + 1}"
    )
    reference = factory.Sequence(
        lambda n: f"SUB-ACCOUNT-{n + 1:06d}"
    )
    external_sub_account_id = ""
    payment_provider_account = factory.SubFactory(
        PaymentProviderAccountFactory,
    )
    status = PaymentProviderSubAccount.Status.PENDING
    is_active = False
    connection_error = ""
    metadata = factory.Dict({})
    last_status_changed_at = None