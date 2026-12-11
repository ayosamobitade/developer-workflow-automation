import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory import (
    PaymentLinkCheckoutFactory,
)


class PaymentLinkCheckoutFormFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkCheckoutForm

    checkout = factory.SubFactory(PaymentLinkCheckoutFactory)
    name = factory.Sequence(lambda n: f"Checkout form {n + 1}")
    description = factory.Faker("sentence")
    status = PaymentLinkCheckoutForm.Status.ACTIVE
    is_enabled = True
    is_required = False
    layout = PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN
    submission_mode = PaymentLinkCheckoutForm.SubmissionMode.INLINE
    submit_button_label = "Continue to payment"
    success_message = "Your information has been submitted successfully."
    show_progress_indicator = True
    allow_customer_to_edit = True
    validate_on_blur = True
    validate_on_submit = True
    settings = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    class Params:
        inactive = factory.Trait(
            status=PaymentLinkCheckoutForm.Status.INACTIVE,
        )
        archived = factory.Trait(
            status=PaymentLinkCheckoutForm.Status.ARCHIVED,
        )
        disabled = factory.Trait(
            is_enabled=False,
        )
        required = factory.Trait(
            is_required=True,
        )
        two_column = factory.Trait(
            layout=PaymentLinkCheckoutForm.Layout.TWO_COLUMN,
        )
        multi_step = factory.Trait(
            submission_mode=PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
            show_progress_indicator=True,
        )
        non_editable = factory.Trait(
            allow_customer_to_edit=False,
        )
        validate_on_submit_only = factory.Trait(
            validate_on_blur=False,
            validate_on_submit=True,
        )
        minimal_validation = factory.Trait(
            validate_on_blur=False,
            validate_on_submit=False,
        )
        with_settings = factory.Trait(
            settings=factory.LazyFunction(
                lambda: {
                    "theme": "default",
                    "show_description": True,
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "version": 1,
                }
            ),
        )