import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)


class PaymentProviderAccountVerificationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderAccountVerification

    payment_provider_account = factory.SubFactory(
        PaymentProviderAccountFactory
    )

    verification_type = (
        PaymentProviderAccountVerification.VerificationType.BUSINESS
    )
    verification_method = (
        PaymentProviderAccountVerification.VerificationMethod.PROVIDER_API
    )
    status = PaymentProviderAccountVerification.Status.PENDING

    external_reference = factory.Sequence(
        lambda n: f"verification-reference-{n}"
    )
    provider_reference = factory.Sequence(
        lambda n: f"provider-verification-{n}"
    )

    title = "Business verification"
    description = "Verify the payment provider business account."

    rejection_reason = ""
    failure_reason = ""
    information_requested = ""

    evidence_reference = ""
    evidence_references = factory.LazyFunction(list)

    initiated_by = PaymentProviderAccountVerification.InitiatedBy.SYSTEM
    requested_by = None
    reviewed_by = None

    result = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    requested_at = factory.LazyFunction(timezone.now)
    started_at = None
    completed_at = None
    expires_at = None

    class Params:
        in_progress = factory.Trait(
            status=PaymentProviderAccountVerification.Status.IN_PROGRESS,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
        )

        requires_information = factory.Trait(
            status=(
                PaymentProviderAccountVerification.Status.REQUIRES_INFORMATION
            ),
            information_requested="Please provide the required business documents.",
        )

        approved = factory.Trait(
            status=PaymentProviderAccountVerification.Status.APPROVED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at or obj.requested_at
            ),
            result=factory.LazyFunction(
                lambda: {"decision": "approved"}
            ),
        )

        rejected = factory.Trait(
            status=PaymentProviderAccountVerification.Status.REJECTED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at or obj.requested_at
            ),
            rejection_reason="Verification requirements were not met.",
        )

        expired = factory.Trait(
            status=PaymentProviderAccountVerification.Status.EXPIRED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at or obj.requested_at
            ),
        )

        cancelled = factory.Trait(
            status=PaymentProviderAccountVerification.Status.CANCELLED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at or obj.requested_at
            ),
        )

        failed = factory.Trait(
            status=PaymentProviderAccountVerification.Status.FAILED,
            started_at=factory.LazyAttribute(
                lambda obj: obj.requested_at
            ),
            completed_at=factory.LazyAttribute(
                lambda obj: obj.started_at or obj.requested_at
            ),
            failure_reason="The verification provider returned an error.",
        )

        identity = factory.Trait(
            verification_type=(
                PaymentProviderAccountVerification.VerificationType.IDENTITY
            ),
        )

        bank_account = factory.Trait(
            verification_type=(
                PaymentProviderAccountVerification.VerificationType.BANK_ACCOUNT
            ),
            verification_method=(
                PaymentProviderAccountVerification.VerificationMethod.MICRO_DEPOSIT
            ),
        )

        manual_review = factory.Trait(
            verification_method=(
                PaymentProviderAccountVerification.VerificationMethod.MANUAL_REVIEW
            ),
            initiated_by=(
                PaymentProviderAccountVerification.InitiatedBy.ADMIN
            ),
        )