import factory

from core.finance.payment_links.models.core.payment_link_configuration import (
    PaymentLinkConfiguration,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkConfigurationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkConfiguration

    payment_link = factory.SubFactory(PaymentLinkFactory)

    collect_customer_name = True
    require_customer_name = False

    collect_customer_email = True
    require_customer_email = True

    collect_customer_phone = False
    require_customer_phone = False

    collect_customer_address = False
    require_customer_address = False

    allow_guest_checkout = True
    allow_customer_to_change_amount = False
    allow_customer_to_change_quantity = False

    require_terms_acceptance = False
    terms_and_conditions_url = ""
    terms_and_conditions_text = ""

    redirect_after_success = False
    success_redirect_url = ""

    redirect_after_failure = False
    failure_redirect_url = ""

    redirect_after_cancellation = False
    cancellation_redirect_url = ""

    success_message = ""
    failure_message = ""

    allow_payment_retry = True
    max_payment_attempts = None
    allow_multiple_payment_methods = True

    metadata = factory.LazyFunction(dict)
    is_active = True

    class Params:
        require_name = factory.Trait(
            collect_customer_name=True,
            require_customer_name=True,
        )

        collect_optional_email = factory.Trait(
            collect_customer_email=True,
            require_customer_email=False,
        )

        no_email_collection = factory.Trait(
            collect_customer_email=False,
            require_customer_email=False,
        )

        require_email = factory.Trait(
            collect_customer_email=True,
            require_customer_email=True,
        )

        collect_phone = factory.Trait(
            collect_customer_phone=True,
            require_customer_phone=False,
        )

        require_phone = factory.Trait(
            collect_customer_phone=True,
            require_customer_phone=True,
        )

        collect_address = factory.Trait(
            collect_customer_address=True,
            require_customer_address=False,
        )

        require_address = factory.Trait(
            collect_customer_address=True,
            require_customer_address=True,
        )

        authenticated_checkout = factory.Trait(
            allow_guest_checkout=False,
        )

        flexible_amount = factory.Trait(
            allow_customer_to_change_amount=True,
        )

        flexible_quantity = factory.Trait(
            allow_customer_to_change_quantity=True,
        )

        terms_required = factory.Trait(
            require_terms_acceptance=True,
            terms_and_conditions_text=(
                "Please read and accept these terms before completing payment."
            ),
        )

        terms_url = factory.Trait(
            require_terms_acceptance=True,
            terms_and_conditions_url="https://example.com/terms",
        )

        success_redirect = factory.Trait(
            redirect_after_success=True,
            success_redirect_url="https://example.com/payment/success",
        )

        failure_redirect = factory.Trait(
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/payment/failure",
        )

        cancellation_redirect = factory.Trait(
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/payment/cancelled",
        )

        all_redirects = factory.Trait(
            redirect_after_success=True,
            success_redirect_url="https://example.com/payment/success",
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/payment/failure",
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/payment/cancelled",
        )

        retry_disabled = factory.Trait(
            allow_payment_retry=False,
        )

        limited_payment_attempts = factory.Trait(
            allow_payment_retry=True,
            max_payment_attempts=3,
        )

        single_payment_method = factory.Trait(
            allow_multiple_payment_methods=False,
        )

        inactive = factory.Trait(
            is_active=False,
        )

        comprehensive_customer_details = factory.Trait(
            collect_customer_name=True,
            require_customer_name=True,
            collect_customer_email=True,
            require_customer_email=True,
            collect_customer_phone=True,
            require_customer_phone=True,
            collect_customer_address=True,
            require_customer_address=True,
        )

        fully_configured = factory.Trait(
            collect_customer_name=True,
            require_customer_name=True,
            collect_customer_email=True,
            require_customer_email=True,
            collect_customer_phone=True,
            require_customer_phone=True,
            collect_customer_address=True,
            require_customer_address=True,
            allow_guest_checkout=False,
            allow_customer_to_change_amount=True,
            allow_customer_to_change_quantity=True,
            require_terms_acceptance=True,
            terms_and_conditions_url="https://example.com/terms",
            terms_and_conditions_text=(
                "Please read and accept these terms before completing payment."
            ),
            redirect_after_success=True,
            success_redirect_url="https://example.com/payment/success",
            redirect_after_failure=True,
            failure_redirect_url="https://example.com/payment/failure",
            redirect_after_cancellation=True,
            cancellation_redirect_url="https://example.com/payment/cancelled",
            success_message="Your payment was successful.",
            failure_message="Your payment could not be completed.",
            allow_payment_retry=True,
            max_payment_attempts=3,
            allow_multiple_payment_methods=True,
            metadata=factory.LazyFunction(
                lambda: {
                    "checkout_version": 1,
                    "source": "factory",
                }
            ),
            is_active=True,
        )