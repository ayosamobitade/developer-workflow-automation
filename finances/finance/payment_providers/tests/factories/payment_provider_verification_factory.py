import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderVerificationFactory(DjangoModelFactory):
    """Factory for creating payment provider verification records."""

    class Meta:
        model = PaymentProviderVerification

    provider = factory.SubFactory(PaymentProviderFactory)
    verification_type = PaymentProviderVerification.VerificationType.IDENTITY
    status = PaymentProviderVerification.Status.PENDING
    environment = PaymentProviderVerification.Environment.UNKNOWN
    verification_method = PaymentProviderVerification.VerificationMethod.MANUAL
    reference = factory.Sequence(
        lambda n: f"provider-verification-{n}"
    )
    name = factory.Sequence(
        lambda n: f"Provider Verification {n}"
    )
    description = factory.Faker("paragraph")
    requirements = factory.LazyFunction(
        lambda: {
            "identity_document": True,
            "business_registration": True,
        }
    )
    evidence = factory.LazyFunction(dict)
    result = factory.LazyFunction(dict)
    failure_reason = ""
    reviewer = ""
    source = factory.Faker("word")
    score = None
    started_at = None
    completed_at = None
    expires_at = None
    next_review_at = None
    is_active = True
    is_required = False
    is_current = True
    metadata = factory.LazyFunction(dict)

    class Params:
        identity = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
        )
        business = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.BUSINESS,
        )
        compliance = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.COMPLIANCE,
        )
        bank_account = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.BANK_ACCOUNT,
        )
        technical = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.TECHNICAL,
        )
        integration = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.INTEGRATION,
        )
        security = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.SECURITY,
        )
        operational = factory.Trait(
            verification_type=PaymentProviderVerification.VerificationType.OPERATIONAL,
        )

        test_environment = factory.Trait(
            environment=PaymentProviderVerification.Environment.TEST,
        )
        live_environment = factory.Trait(
            environment=PaymentProviderVerification.Environment.LIVE,
        )
        both_environments = factory.Trait(
            environment=PaymentProviderVerification.Environment.BOTH,
        )

        automated = factory.Trait(
            verification_method=PaymentProviderVerification.VerificationMethod.AUTOMATED,
        )
        document_review = factory.Trait(
            verification_method=PaymentProviderVerification.VerificationMethod.DOCUMENT_REVIEW,
        )
        api_check = factory.Trait(
            verification_method=PaymentProviderVerification.VerificationMethod.API_CHECK,
        )
        external_audit = factory.Trait(
            verification_method=PaymentProviderVerification.VerificationMethod.EXTERNAL_AUDIT,
        )

        verified = factory.Trait(
            status=PaymentProviderVerification.Status.VERIFIED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            score=factory.Faker(
                "pydecimal",
                left_digits=2,
                right_digits=2,
                positive=True,
                min_value=70,
                max_value=100,
            ),
            result=factory.LazyFunction(
                lambda: {
                    "verified": True,
                    "findings": [],
                }
            ),
        )
        in_progress = factory.Trait(
            status=PaymentProviderVerification.Status.IN_PROGRESS,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=None,
        )
        requires_review = factory.Trait(
            status=PaymentProviderVerification.Status.REQUIRES_REVIEW,
            reviewer="",
            next_review_at=factory.LazyFunction(timezone.now),
        )
        rejected = factory.Trait(
            status=PaymentProviderVerification.Status.REJECTED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            failure_reason="Verification requirements were not satisfied.",
        )
        failed = factory.Trait(
            status=PaymentProviderVerification.Status.FAILED,
            started_at=factory.LazyFunction(timezone.now),
            completed_at=factory.LazyFunction(timezone.now),
            failure_reason="Verification processing failed.",
        )
        expired = factory.Trait(
            status=PaymentProviderVerification.Status.EXPIRED,
            started_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            completed_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=29)
            ),
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )
        cancelled = factory.Trait(
            status=PaymentProviderVerification.Status.CANCELLED,
        )

        inactive = factory.Trait(
            is_active=False,
            is_current=False,
        )
        required = factory.Trait(
            is_required=True,
        )
        historical = factory.Trait(
            is_current=False,
        )
        with_score = factory.Trait(
            score="95.50",
        )
        with_evidence = factory.Trait(
            evidence=factory.LazyFunction(
                lambda: {
                    "documents": [
                        {
                            "type": "registration_certificate",
                            "reference": "DOC-001",
                        }
                    ]
                }
            ),
        )
        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "review": {
                        "automated": False,
                        "priority": "normal",
                    },
                }
            ),
        )