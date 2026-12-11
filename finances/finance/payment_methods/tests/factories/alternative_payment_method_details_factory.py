import factory
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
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

    name = factory.Sequence(lambda n: f"Alternative Category {n}")
    code = factory.Sequence(lambda n: f"alternative_category_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    is_active = True


class PaymentMethodTypeFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodType

    category = factory.SubFactory(PaymentMethodCategoryFactory)
    name = factory.Sequence(lambda n: f"Alternative Payment Type {n}")
    code = factory.Sequence(lambda n: f"alternative_type_{n}")
    display_name = factory.LazyAttribute(lambda obj: obj.name)
    is_active = True


class PaymentMethodFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethod

    payment_method_type = factory.SubFactory(PaymentMethodTypeFactory)
    display_name = factory.Sequence(lambda n: f"Alternative Payment Method {n}")
    status = PaymentMethod.Status.PENDING
    verification_status = PaymentMethod.VerificationStatus.NOT_REQUIRED
    is_active = False
    is_verified = False
    is_reusable = True
    metadata = factory.LazyFunction(dict)


class AlternativePaymentMethodDetailsFactory(DjangoModelFactory):
    class Meta:
        model = AlternativePaymentMethodDetails

    payment_method = factory.SubFactory(PaymentMethodFactory)
    customer_action_type = (
        AlternativePaymentMethodDetails.CustomerActionType.NONE
    )
    requires_customer_action = False
    customer_action_instructions = ""
    customer_action_label = ""
    country_code = ""
    currency_code = ""
    metadata = factory.LazyFunction(dict)

    class Params:
        redirect_action = factory.Trait(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
            customer_action_label="Continue to payment provider",
            customer_action_instructions=(
                "Continue to the payment provider to complete the payment."
            ),
        )
        authorization_action = factory.Trait(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.AUTHORIZATION
            ),
            requires_customer_action=True,
            customer_action_label="Authorize payment",
            customer_action_instructions=(
                "Authorize the payment using the provider's secure flow."
            ),
        )
        confirmation_action = factory.Trait(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.CONFIRMATION
            ),
            requires_customer_action=True,
            customer_action_label="Confirm payment",
            customer_action_instructions=(
                "Confirm the payment using the instructions provided."
            ),
        )
        ussd_action = factory.Trait(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
            customer_action_label="Complete USSD payment",
            customer_action_instructions=(
                "Follow the USSD instructions to complete the payment."
            ),
        )
        other_action = factory.Trait(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.OTHER
            ),
            requires_customer_action=True,
            customer_action_label="Complete payment action",
            customer_action_instructions=(
                "Follow the additional instructions to complete payment."
            ),
        )
        nigerian_naira = factory.Trait(
            country_code="NG",
            currency_code="NGN",
        )