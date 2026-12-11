import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization import (
    PaymentMethodSynchronization,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)


class PaymentMethodCategoryFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodCategory

    name = factory.Sequence(lambda n: f"Payment Category {n}")
    code = factory.Sequence(lambda n: f"payment_category_{n}")
    description = "Factory-generated payment method category"
    is_active = True


class PaymentMethodTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodType

    category = factory.SubFactory(PaymentMethodCategoryFactory)
    name = factory.Sequence(lambda n: f"Payment Method Type {n}")
    code = factory.Sequence(lambda n: f"payment_method_type_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    description = "Factory-generated payment method type"
    display_order = 0
    is_active = True


class PaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethod

    payment_method_type = factory.SubFactory(PaymentMethodTypeFactory)
    status = PaymentMethod.Status.PENDING
    verification_status = PaymentMethod.VerificationStatus.NOT_REQUIRED
    is_active = False
    is_verified = False
    is_reusable = True
    display_name = factory.Sequence(lambda n: f"Payment Method {n}")
    nickname = ""
    description = "Factory-generated payment method"
    masked_identifier = ""
    metadata = factory.LazyFunction(dict)


class PaymentMethodProviderFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodProvider

    name = factory.Sequence(lambda n: f"Payment Provider {n}")
    code = factory.Sequence(lambda n: f"payment_provider_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    description = "Factory-generated payment method provider"
    category = PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
    status = PaymentMethodProvider.Status.ACTIVE
    supported_countries = factory.LazyFunction(list)
    supported_currencies = factory.LazyFunction(list)
    capabilities = factory.LazyFunction(list)
    metadata = factory.LazyFunction(dict)
    display_order = 0
    is_active = True
    is_verified = False


class PaymentMethodSynchronizationFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodSynchronization

    payment_method = factory.SubFactory(PaymentMethodFactory)
    provider = factory.SubFactory(PaymentMethodProviderFactory)

    resource_type = PaymentMethodSynchronization.ResourceType.PAYMENT_METHOD
    direction = PaymentMethodSynchronization.Direction.BIDIRECTIONAL
    trigger = PaymentMethodSynchronization.Trigger.AUTOMATIC
    status = PaymentMethodSynchronization.Status.PENDING

    is_enabled = True
    synchronization_key = factory.Sequence(
        lambda n: f"payment-method-sync-{n}"
    )
    provider_resource_reference = factory.Sequence(
        lambda n: f"provider-resource-{n}"
    )

    attempt_count = 0
    maximum_attempts = 5

    last_attempted_at = None
    last_succeeded_at = None
    next_attempt_at = None
    started_at = None
    completed_at = None

    last_error_code = ""
    last_error_message = ""

    provider_metadata = factory.LazyFunction(dict)
    synchronization_metadata = factory.LazyFunction(dict)