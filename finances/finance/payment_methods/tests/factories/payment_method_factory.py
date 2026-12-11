import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


class PaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethod

    payment_method_type = factory.SubFactory(PaymentMethodTypeFactory)
    provider = None
    display_name = factory.Sequence(lambda n: f"Payment Method {n}")
    nickname = ""
    description = factory.Faker("sentence", nb_words=12)
    masked_identifier = factory.Sequence(
        lambda n: f"****{n % 10000:04d}"
    )
    status = PaymentMethod.Status.ACTIVE
    verification_status = PaymentMethod.VerificationStatus.NOT_REQUIRED
    is_active = True
    is_verified = False
    is_reusable = True
    last_used_at = None
    metadata = factory.LazyFunction(dict)

    class Params:
        verified = factory.Trait(
            verification_status=PaymentMethod.VerificationStatus.VERIFIED,
            is_verified=True,
        )

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        """
        Ensure an explicitly assigned provider supports the payment type
        before the model's save-time validation runs.
        """
        provider = kwargs.get("provider")
        payment_method_type = kwargs.get("payment_method_type")

        if provider is not None and payment_method_type is not None:
            provider.supported_payment_method_types.add(
                payment_method_type
            )

        return super()._create(model_class, *args, **kwargs)