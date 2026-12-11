import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)
from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.models.card_payment_methods.card_payment_method import (
    CardPaymentMethod,
)
from core.finance.payment_methods.models.card_payment_methods.card_verification import (
    CardVerification,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.security_and_compliance.payment_method_verification import (
    PaymentMethodVerification,
)
from core.finance.payment_methods.tests.factories.card_payment_method_factory import (
    CardNetworkFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)


class CardPaymentMethodForVerificationFactory(DjangoModelFactory):
    """Create card payment methods for card verification tests."""

    class Meta:
        model = CardPaymentMethod

    payment_method = factory.SubFactory(PaymentMethodFactory)
    card_network = factory.SubFactory(CardNetworkFactory)


class PaymentMethodVerificationForCardFactory(DjangoModelFactory):
    """Create shared card verification lifecycle records."""

    class Meta:
        model = PaymentMethodVerification

    payment_method = factory.SubFactory(PaymentMethodFactory)
    verification_type = PaymentMethodVerification.VerificationType.CARD
    status = PaymentMethodVerification.Status.PENDING
    initiated_at = factory.LazyFunction(timezone.now)
    metadata = factory.LazyFunction(dict)


class CardVerificationFactory(DjangoModelFactory):
    """Create valid card-specific verification records."""

    class Meta:
        model = CardVerification

    card_payment_method = factory.SubFactory(
        CardPaymentMethodForVerificationFactory
    )
    payment_method_verification = factory.LazyAttribute(
        lambda obj: PaymentMethodVerificationForCardFactory(
            payment_method=obj.card_payment_method.payment_method
        )
    )
    verification_method = CardVerification.VerificationMethod.OTHER
    cardholder_name_match = CardVerification.MatchResult.NOT_CHECKED
    card_number_match = CardVerification.MatchResult.NOT_CHECKED
    expiry_match = CardVerification.MatchResult.NOT_CHECKED
    billing_address_match = CardVerification.MatchResult.NOT_CHECKED
    cvv_check_result = CardVerification.MatchResult.NOT_CHECKED
    authentication_result = (
        CardVerification.AuthenticationResult.NOT_CHECKED
    )
    cardholder_match_score = None
    provider_response_code = factory.Sequence(
        lambda n: f"TEST-{n:06d}"
    )
    provider_response_message = "Test verification response."
    authentication_reference = factory.Sequence(
        lambda n: f"auth-reference-{n}"
    )
    evidence_reference = factory.Sequence(
        lambda n: f"evidence-reference-{n}"
    )
    evidence_metadata = factory.LazyFunction(
        lambda: {"source": "test", "reviewed": True}
    )
    verified_cardholder_name = ""
    verified_card_network = None
    verified_last_four = ""
    verified_at = None

    class Params:
        name_matched = factory.Trait(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
        )
        number_matched = factory.Trait(
            card_number_match=CardVerification.MatchResult.MATCH,
        )
        fully_matched = factory.Trait(
            cardholder_name_match=CardVerification.MatchResult.MATCH,
            card_number_match=CardVerification.MatchResult.MATCH,
        )
        authenticated = factory.Trait(
            authentication_result=(
                CardVerification.AuthenticationResult.AUTHENTICATED
            ),
        )