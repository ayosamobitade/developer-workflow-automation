import factory
from factory.django import DjangoModelFactory
from faker import Faker

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)
from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory import (
    PaymentLinkCheckoutFactory,
)

fake = Faker()


class PaymentLinkCheckoutFormFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkCheckoutForm

    checkout = factory.SubFactory(PaymentLinkCheckoutFactory)
    name = factory.Sequence(lambda n: f"Checkout form {n}")
    description = factory.Faker("paragraph")
    is_enabled = True
    is_required = False
    status = PaymentLinkCheckoutForm.Status.ACTIVE
    layout = PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN
    submission_mode = PaymentLinkCheckoutForm.SubmissionMode.INLINE
    submit_button_label = "Continue to payment"
    success_message = "Your information has been submitted."
    show_progress_indicator = True
    allow_customer_to_edit = True
    validate_on_blur = True
    validate_on_submit = True
    settings = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)


class PaymentLinkCheckoutFieldFactory(DjangoModelFactory):
    class Meta:
        model = PaymentLinkCheckoutField

    form = factory.SubFactory(PaymentLinkCheckoutFormFactory)
    name = factory.Sequence(lambda n: f"customer_field_{n}")
    label = factory.LazyAttribute(
        lambda obj: obj.name.replace("_", " ").title()
    )
    field_key = factory.Sequence(lambda n: f"customer-field-{n}")
    field_type = PaymentLinkCheckoutField.FieldType.TEXT
    status = PaymentLinkCheckoutField.Status.ACTIVE
    placeholder = factory.LazyAttribute(
        lambda obj: f"Enter {obj.label.lower()}"
    )
    help_text = ""
    default_value = ""
    is_required = False
    is_visible = True
    is_read_only = False
    is_customer_editable = True
    width = PaymentLinkCheckoutField.Width.FULL
    position = factory.Sequence(lambda n: n)
    min_length = None
    max_length = None
    minimum_value = None
    maximum_value = None
    allowed_extensions = factory.LazyFunction(list)
    max_file_size_mb = None
    options = factory.LazyFunction(list)
    validation_rules = factory.LazyFunction(dict)
    conditional_rules = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    class Params:
        required = factory.Trait(
            is_required=True,
        )

        hidden = factory.Trait(
            is_visible=False,
        )

        read_only = factory.Trait(
            is_read_only=True,
            is_customer_editable=False,
        )

        half_width = factory.Trait(
            width=PaymentLinkCheckoutField.Width.HALF,
        )

        third_width = factory.Trait(
            width=PaymentLinkCheckoutField.Width.THIRD,
        )

        inactive = factory.Trait(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        archived = factory.Trait(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        with_length_constraints = factory.Trait(
            min_length=2,
            max_length=100,
        )

        with_value_constraints = factory.Trait(
            minimum_value="1.0000",
            maximum_value="1000.0000",
        )

        selection = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.SELECT,
            options=factory.LazyFunction(
                lambda: [
                    {"value": "option_one", "label": "Option One"},
                    {"value": "option_two", "label": "Option Two"},
                ]
            ),
        )

        radio = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.RADIO,
            options=factory.LazyFunction(
                lambda: [
                    {"value": "yes", "label": "Yes"},
                    {"value": "no", "label": "No"},
                ]
            ),
        )

        multi_select = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
            options=factory.LazyFunction(
                lambda: [
                    {"value": "first", "label": "First"},
                    {"value": "second", "label": "Second"},
                ]
            ),
        )

        file_upload = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=factory.LazyFunction(
                lambda: ["pdf", "jpg", "png"]
            ),
            max_file_size_mb=10,
        )

        email = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
            validation_rules=factory.LazyFunction(
                lambda: {"format": "email"}
            ),
        )

        number = factory.Trait(
            field_type=PaymentLinkCheckoutField.FieldType.NUMBER,
            minimum_value="0.0000",
            maximum_value="100000.0000",
        )

        with_conditional_rules = factory.Trait(
            conditional_rules=factory.LazyFunction(
                lambda: {
                    "depends_on": "customer-type",
                    "operator": "equals",
                    "value": "business",
                }
            ),
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {"source": "checkout", "version": 1}
            ),
        )