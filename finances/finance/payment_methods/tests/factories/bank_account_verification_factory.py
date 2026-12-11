import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
    PaymentMethodFactory,
)
from core.security_and_compliance.models.payment_method_verification import (
    PaymentMethodVerification,
)


class PaymentMethodVerificationFactory(DjangoModelFactory):
    class Meta:
        model = PaymentMethodVerification

    payment_method = factory.SubFactory(PaymentMethodFactory)
    verification_type = (
        PaymentMethodVerification.VerificationType.BANK_ACCOUNT
    )
    status = PaymentMethodVerification.Status.PENDING
    provider_name = "Test Verification Provider"
    provider_reference = factory.Sequence(
        lambda n: f"provider-reference-{n}"
    )
    verification_reference = factory.Sequence(
        lambda n: f"verification-reference-{n}"
    )
    initiated_at = factory.LazyFunction(timezone.now)
    completed_at = None
    expires_at = None
    failure_reason = ""
    rejection_reason = ""
    metadata = factory.LazyFunction(dict)


class BankAccountVerificationFactory(DjangoModelFactory):
    class Meta:
        model = BankAccountVerification

    bank_account_payment_method = factory.SubFactory(
        BankAccountPaymentMethodFactory
    )
    payment_method_verification = factory.LazyAttribute(
        lambda obj: PaymentMethodVerificationFactory(
            payment_method=obj.bank_account_payment_method.payment_method,
            verification_type=(
                PaymentMethodVerification.VerificationType.BANK_ACCOUNT
            ),
        )
    )
    verification_method = (
        BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
    )
    account_name_match = BankAccountVerification.MatchResult.NOT_CHECKED
    account_number_match = BankAccountVerification.MatchResult.NOT_CHECKED
    account_holder_match_score = None
    bank_response_code = ""
    bank_response_message = ""
    evidence_reference = ""
    evidence_metadata = factory.LazyFunction(dict)
    verified_account_name = ""
    verified_bank_code = ""
    verified_at = None