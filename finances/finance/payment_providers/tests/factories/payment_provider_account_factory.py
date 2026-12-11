import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account import (
    PaymentProviderAccount,
)
from tests.factories.organization_factory import OrganizationFactory
from tests.factories.payment_provider_factory import PaymentProviderFactory
from tests.factories.user_factory import UserFactory


class PaymentProviderAccountFactory(factory.django.DjangoModelFactory):
    """Factory for payment provider accounts."""

    class Meta:
        model = PaymentProviderAccount

    account_name = factory.Sequence(
        lambda n: f"Payment Provider Account {n}"
    )
    account_reference = factory.Sequence(
        lambda n: f"provider-account-{n}"
    )
    external_account_id = factory.Sequence(
        lambda n: f"external-account-{n}"
    )

    organization = factory.SubFactory(OrganizationFactory)
    payment_provider = factory.SubFactory(PaymentProviderFactory)

    status = PaymentProviderAccount.Status.PENDING
    environment = PaymentProviderAccount.Environment.TEST
    is_active = True
    is_default = False

    verified_at = None
    last_status_changed_at = None
    last_connected_at = None
    last_successful_transaction_at = None

    connection_error = ""

    created_by = None
    updated_by = None

    metadata = factory.LazyFunction(dict)

    class Params:
        under_review = factory.Trait(
            status=PaymentProviderAccount.Status.UNDER_REVIEW,
        )

        verified = factory.Trait(
            status=PaymentProviderAccount.Status.VERIFIED,
            verified_at=factory.LazyFunction(timezone.now),
        )

        active = factory.Trait(
            status=PaymentProviderAccount.Status.ACTIVE,
            is_active=True,
        )

        default = factory.Trait(
            status=PaymentProviderAccount.Status.ACTIVE,
            is_active=True,
            is_default=True,
        )

        live = factory.Trait(
            environment=PaymentProviderAccount.Environment.LIVE,
        )

        test = factory.Trait(
            environment=PaymentProviderAccount.Environment.TEST,
        )

        suspended = factory.Trait(
            status=PaymentProviderAccount.Status.SUSPENDED,
            is_active=False,
            is_default=False,
        )

        inactive = factory.Trait(
            status=PaymentProviderAccount.Status.INACTIVE,
            is_active=False,
            is_default=False,
        )

        rejected = factory.Trait(
            status=PaymentProviderAccount.Status.REJECTED,
            is_active=False,
            is_default=False,
        )

        disconnected = factory.Trait(
            status=PaymentProviderAccount.Status.DISCONNECTED,
            is_active=False,
            is_default=False,
        )

        with_creator = factory.Trait(
            created_by=factory.SubFactory(UserFactory),
        )

        with_updater = factory.Trait(
            updated_by=factory.SubFactory(UserFactory),
        )

        with_connection_history = factory.Trait(
            last_connected_at=factory.LazyFunction(timezone.now),
            last_successful_transaction_at=factory.LazyFunction(
                timezone.now
            ),
        )