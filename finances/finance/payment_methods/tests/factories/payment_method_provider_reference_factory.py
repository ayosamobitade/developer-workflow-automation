import factory
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_provider_reference import (
    PaymentMethodProviderReference,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


class PaymentMethodProviderFactory(factory.django.DjangoModelFactory):
    """Factory for PaymentMethodProvider relationship instances."""

    class Meta:
        model = PaymentMethodProvider

    name = factory.Sequence(lambda n: f"Test Payment Provider {n}")
    code = factory.Sequence(lambda n: f"test_provider_{n}")
    category = PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
    status = PaymentMethodProvider.Status.ACTIVE
    is_active = True
    is_verified = True
    supported_countries = factory.LazyFunction(lambda: ["NG"])
    supported_currencies = factory.LazyFunction(lambda: ["NGN"])
    capabilities = factory.LazyFunction(lambda: ["tokenization"])
    metadata = factory.LazyFunction(dict)


class PaymentMethodProviderReferenceFactory(factory.django.DjangoModelFactory):
    """Factory for PaymentMethodProviderReference instances."""

    class Meta:
        model = PaymentMethodProviderReference

    payment_method = factory.SubFactory(PaymentMethodFactory)
    provider = factory.SubFactory(PaymentMethodProviderFactory)

    provider_name = factory.LazyAttribute(
        lambda obj: obj.provider.display_name or obj.provider.name
    )
    reference_type = (
        PaymentMethodProviderReference.ReferenceType.PAYMENT_METHOD
    )
    reference = factory.Sequence(
        lambda n: f"provider-payment-method-reference-{n}"
    )
    environment = PaymentMethodProviderReference.Environment.PRODUCTION
    status = PaymentMethodProviderReference.Status.ACTIVE

    is_primary = False
    is_active = True

    provider_customer_reference = factory.Sequence(
        lambda n: f"provider-customer-{n}"
    )
    provider_account_reference = factory.Sequence(
        lambda n: f"provider-account-{n}"
    )

    provider_metadata = factory.LazyFunction(
        lambda: {
            "integration": "test",
            "external_status": "enabled",
        }
    )

    last_synchronized_at = None
    expires_at = None

    class Params:
        primary = factory.Trait(
            is_primary=True,
            is_active=True,
            status=PaymentMethodProviderReference.Status.ACTIVE,
        )

        pending = factory.Trait(
            status=PaymentMethodProviderReference.Status.PENDING,
            is_active=True,
            is_primary=False,
        )

        inactive = factory.Trait(
            status=PaymentMethodProviderReference.Status.INACTIVE,
            is_active=False,
            is_primary=False,
        )

        expired = factory.Trait(
            status=PaymentMethodProviderReference.Status.EXPIRED,
            is_active=False,
            is_primary=False,
        )

        revoked = factory.Trait(
            status=PaymentMethodProviderReference.Status.REVOKED,
            is_active=False,
            is_primary=False,
        )

        failed = factory.Trait(
            status=PaymentMethodProviderReference.Status.FAILED,
            is_active=False,
            is_primary=False,
        )

        sandbox = factory.Trait(
            environment=PaymentMethodProviderReference.Environment.SANDBOX,
        )

        test_environment = factory.Trait(
            environment=PaymentMethodProviderReference.Environment.TEST,
        )

        development = factory.Trait(
            environment=PaymentMethodProviderReference.Environment.DEVELOPMENT,
        )

        other_environment = factory.Trait(
            environment=PaymentMethodProviderReference.Environment.OTHER,
        )

        customer_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.CUSTOMER,
        )

        account_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.ACCOUNT,
        )

        token_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.TOKEN,
        )

        instrument_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.INSTRUMENT,
        )

        subscription_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.SUBSCRIPTION,
        )

        mandate_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.MANDATE,
        )

        other_reference = factory.Trait(
            reference_type=PaymentMethodProviderReference.ReferenceType.OTHER,
        )

        without_metadata = factory.Trait(
            provider_metadata=factory.LazyFunction(dict),
        )

        without_synchronization = factory.Trait(
            last_synchronized_at=None,
        )

        with_synchronization = factory.Trait(
            last_synchronized_at=factory.LazyFunction(timezone.now),
        )

        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )

        expired_by_date = factory.Trait(
            last_synchronized_at=None,
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )