import factory
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)


class BankAccountOwnershipVerificationFactory(factory.django.DjangoModelFactory):
    """
    Factory for BankAccountOwnershipVerification.

    The related BankAccountVerification must be supplied explicitly because
    its construction requires the payment-method and shared-verification
    relationships owned by other factories.
    """

    class Meta:
        model = BankAccountOwnershipVerification

    bank_account_verification = None
    ownership_type = (
        BankAccountOwnershipVerification.OwnershipType.ACCOUNT_HOLDER
    )
    ownership_result = (
        BankAccountOwnershipVerification.OwnershipResult.PENDING
    )
    ownership_percentage = None
    evidence_type = BankAccountOwnershipVerification.EvidenceType.OTHER
    evidence_reference = ""
    evidence_metadata = factory.LazyFunction(dict)
    determination_reason = ""
    determined_at = None
    valid_until = None

    class Params:
        confirmed = factory.Trait(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            ),
            evidence_type=(
                BankAccountOwnershipVerification.EvidenceType.BANK_CONFIRMATION
            ),
            evidence_reference=factory.Sequence(
                lambda n: f"ownership-evidence-{n}"
            ),
            determined_at=factory.LazyFunction(timezone.now),
        )

        not_confirmed = factory.Trait(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.NOT_CONFIRMED
            ),
            determination_reason="Ownership could not be established.",
            determined_at=factory.LazyFunction(timezone.now),
        )

        inconclusive = factory.Trait(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.INCONCLUSIVE
            ),
            determination_reason="The available evidence was inconclusive.",
            determined_at=factory.LazyFunction(timezone.now),
        )

        not_required = factory.Trait(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.NOT_REQUIRED
            ),
            determination_reason="Ownership verification is not required.",
            determined_at=factory.LazyFunction(timezone.now),
        )

        joint_owner = factory.Trait(
            ownership_type=(
                BankAccountOwnershipVerification.OwnershipType.JOINT_OWNER
            ),
        )

        beneficial_owner = factory.Trait(
            ownership_type=(
                BankAccountOwnershipVerification.OwnershipType.BENEFICIAL_OWNER
            ),
        )

        business_owner = factory.Trait(
            ownership_type=(
                BankAccountOwnershipVerification.OwnershipType.BUSINESS_OWNER
            ),
        )

        authorized_signatory = factory.Trait(
            ownership_type=(
                BankAccountOwnershipVerification.OwnershipType.AUTHORIZED_SIGNATORY
            ),
        )

        with_ownership_percentage = factory.Trait(
            ownership_percentage=50,
        )

        with_evidence = factory.Trait(
            evidence_type=(
                BankAccountOwnershipVerification.EvidenceType.OWNERSHIP_DOCUMENT
            ),
            evidence_reference=factory.Sequence(
                lambda n: f"ownership-document-{n}"
            ),
            evidence_metadata=factory.LazyFunction(
                lambda: {
                    "source": "secure_evidence_service",
                    "reviewed": True,
                }
            ),
        )

        with_validity_period = factory.Trait(
            determined_at=factory.LazyFunction(timezone.now),
            valid_until=factory.LazyAttribute(
                lambda obj: (
                    obj.determined_at + timezone.timedelta(days=365)
                )
            ),
        )

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        if kwargs.get("bank_account_verification") is None:
            raise ValueError(
                "bank_account_verification must be supplied when creating "
                "a BankAccountOwnershipVerification."
            )

        return super()._create(model_class, *args, **kwargs)