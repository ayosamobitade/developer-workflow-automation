from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_ownership_verification_selector import (
    bank_account_ownership_verification_exists,
    count_bank_account_ownership_verifications,
    get_bank_account_ownership_verification_by_bank_account_verification,
    get_bank_account_ownership_verification_by_id,
    get_bank_account_ownership_verification_queryset,
)


class BankAccountOwnershipVerificationService:
    """
    Manage ownership assessments associated with bank-account verifications.

    This service owns ownership-assessment state changes and business
    validation. Shared payment-method verification lifecycle management
    remains the responsibility of PaymentMethodVerification services.

    Evidence documents and sensitive identity information must remain in
    approved secure evidence storage. This service only accepts non-sensitive
    evidence references and metadata.
    """

    MODEL = BankAccountOwnershipVerification

    CREATE_FIELDS = {
        "ownership_type",
        "ownership_percentage",
        "evidence_type",
        "evidence_reference",
        "evidence_metadata",
    }

    UPDATE_FIELDS = {
        "ownership_type",
        "ownership_percentage",
        "evidence_type",
        "evidence_reference",
        "evidence_metadata",
        "valid_until",
    }

    FINAL_RESULTS = MODEL.FINAL_RESULTS

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        bank_account_verification,
        **data,
    ):
        """
        Create a pending ownership assessment.

        The linked BankAccountVerification must already exist. A bank-account
        verification can have only one ownership assessment.
        """
        if bank_account_verification is None:
            raise ValidationError(
                {
                    "bank_account_verification": (
                        "A bank-account verification is required."
                    )
                }
            )

        cls._validate_allowed_fields(data, cls.CREATE_FIELDS)

        existing = (
            get_bank_account_ownership_verification_by_bank_account_verification(
                bank_account_verification.pk,
                select_related=False,
            )
        )
        if existing is not None:
            raise ValidationError(
                {
                    "bank_account_verification": (
                        "An ownership assessment already exists for this "
                        "bank-account verification."
                    )
                }
            )

        assessment = cls.MODEL(
            bank_account_verification=bank_account_verification,
            ownership_result=cls.MODEL.OwnershipResult.PENDING,
            determined_at=None,
            **data,
        )
        assessment.full_clean()
        assessment.save()

        return assessment

    @classmethod
    @transaction.atomic
    def get_or_create(
        cls,
        *,
        bank_account_verification,
        defaults=None,
    ):
        """
        Return the existing assessment or create a pending assessment.

        Defaults may contain only fields permitted during creation.
        """
        if bank_account_verification is None:
            raise ValidationError(
                {
                    "bank_account_verification": (
                        "A bank-account verification is required."
                    )
                }
            )

        defaults = dict(defaults or {})
        cls._validate_allowed_fields(defaults, cls.CREATE_FIELDS)

        assessment = (
            get_bank_account_ownership_verification_by_bank_account_verification(
                bank_account_verification.pk,
                select_related=False,
            )
        )
        if assessment is not None:
            return assessment, False

        assessment = cls.create(
            bank_account_verification=bank_account_verification,
            **defaults,
        )
        return assessment, True

    @classmethod
    @transaction.atomic
    def update(
        cls,
        assessment,
        **changes,
    ):
        """
        Update permitted ownership-assessment details.

        Ownership results and determination timestamps must be changed
        through determine(), not through this general update operation.
        """
        cls._validate_allowed_fields(changes, cls.UPDATE_FIELDS)

        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can be updated "
                        "through this operation."
                    )
                }
            )

        for field, value in changes.items():
            setattr(instance, field, value)

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def record_evidence(
        cls,
        assessment,
        *,
        evidence_type,
        evidence_reference,
        evidence_metadata=None,
    ):
        """
        Record or replace non-sensitive ownership evidence information.

        The evidence itself must be stored by an approved secure evidence
        service. Only its reference and non-sensitive metadata are accepted.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Evidence can only be changed while the ownership "
                        "assessment is pending."
                    )
                }
            )

        instance.evidence_type = evidence_type
        instance.evidence_reference = evidence_reference or ""
        instance.evidence_metadata = (
            {} if evidence_metadata is None else evidence_metadata
        )

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def determine(
        cls,
        assessment,
        *,
        result,
        determination_reason="",
        determined_at=None,
        valid_until=None,
    ):
        """
        Record a final ownership determination.

        Supported final results are CONFIRMED, NOT_CONFIRMED, INCONCLUSIVE,
        and NOT_REQUIRED. The model validates the evidence requirements and
        verifies that a confirmed result has a successful linked
        bank-account verification.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can receive "
                        "a final determination."
                    )
                }
            )

        if result not in cls.FINAL_RESULTS:
            raise ValidationError(
                {
                    "ownership_result": (
                        "A valid final ownership result is required."
                    )
                }
            )

        instance.ownership_result = result
        instance.determination_reason = determination_reason or ""
        instance.determined_at = determined_at or timezone.now()
        instance.valid_until = valid_until

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def confirm(
        cls,
        assessment,
        *,
        evidence_reference,
        evidence_type=None,
        evidence_metadata=None,
        ownership_percentage=None,
        valid_until=None,
        determination_reason="",
    ):
        """
        Confirm ownership after the linked bank-account verification succeeds.

        A non-empty evidence reference is mandatory. The model additionally
        checks the linked BankAccountVerification.is_verified property.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can be confirmed."
                    )
                }
            )

        instance.ownership_result = cls.MODEL.OwnershipResult.CONFIRMED
        instance.evidence_reference = evidence_reference or ""
        instance.determination_reason = determination_reason or ""
        instance.determined_at = timezone.now()
        instance.valid_until = valid_until

        if evidence_type is not None:
            instance.evidence_type = evidence_type

        if evidence_metadata is not None:
            instance.evidence_metadata = evidence_metadata

        if ownership_percentage is not None:
            instance.ownership_percentage = ownership_percentage

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def reject(
        cls,
        assessment,
        *,
        determination_reason,
        evidence_reference=None,
        evidence_type=None,
        evidence_metadata=None,
        determined_at=None,
    ):
        """
        Record that the claimed ownership relationship was not established.

        A non-empty determination reason is required by the model.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can be rejected."
                    )
                }
            )

        instance.ownership_result = cls.MODEL.OwnershipResult.NOT_CONFIRMED
        instance.determination_reason = determination_reason or ""
        instance.determined_at = determined_at or timezone.now()

        if evidence_reference is not None:
            instance.evidence_reference = evidence_reference

        if evidence_type is not None:
            instance.evidence_type = evidence_type

        if evidence_metadata is not None:
            instance.evidence_metadata = evidence_metadata

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def mark_inconclusive(
        cls,
        assessment,
        *,
        determination_reason="",
        evidence_reference=None,
        evidence_type=None,
        evidence_metadata=None,
        determined_at=None,
    ):
        """
        Record an inconclusive ownership determination.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can be "
                        "marked inconclusive."
                    )
                }
            )

        instance.ownership_result = cls.MODEL.OwnershipResult.INCONCLUSIVE
        instance.determination_reason = determination_reason or ""
        instance.determined_at = determined_at or timezone.now()

        if evidence_reference is not None:
            instance.evidence_reference = evidence_reference

        if evidence_type is not None:
            instance.evidence_type = evidence_type

        if evidence_metadata is not None:
            instance.evidence_metadata = evidence_metadata

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def mark_not_required(
        cls,
        assessment,
        *,
        determination_reason="",
        determined_at=None,
    ):
        """
        Mark ownership verification as unnecessary for the assessment.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.PENDING:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only pending ownership assessments can be marked "
                        "as not required."
                    )
                }
            )

        instance.ownership_result = cls.MODEL.OwnershipResult.NOT_REQUIRED
        instance.determination_reason = determination_reason or ""
        instance.determined_at = determined_at or timezone.now()

        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def extend_validity(
        cls,
        assessment,
        *,
        valid_until,
    ):
        """
        Extend the validity period of a confirmed ownership determination.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.CONFIRMED:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only confirmed ownership assessments can have "
                        "their validity extended."
                    )
                }
            )

        if instance.valid_until is not None and valid_until is not None:
            if valid_until <= instance.valid_until:
                raise ValidationError(
                    {
                        "valid_until": (
                            "The new validity date must be later than the "
                            "existing validity date."
                        )
                    }
                )

        instance.valid_until = valid_until
        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def clear_validity(cls, assessment):
        """
        Remove the expiry date from a confirmed ownership determination.

        A null validity date means the determination has no scheduled expiry.
        """
        instance = cls._lock_assessment(assessment)

        if instance.ownership_result != cls.MODEL.OwnershipResult.CONFIRMED:
            raise ValidationError(
                {
                    "ownership_result": (
                        "Only confirmed ownership assessments can have "
                        "their validity cleared."
                    )
                }
            )

        instance.valid_until = None
        instance.full_clean()
        instance.save()

        return instance

    @classmethod
    @transaction.atomic
    def delete(cls, assessment):
        """
        Delete an ownership assessment.

        Deletion does not delete the linked bank-account verification because
        the ownership assessment is the dependent side of the relationship.
        """
        instance = cls._lock_assessment(assessment)
        instance.delete()

    @classmethod
    def get_by_id(cls, assessment_id, *, select_related=True):
        """
        Return an ownership assessment by primary key, or None.
        """
        return get_bank_account_ownership_verification_by_id(
            assessment_id,
            select_related=select_related,
        )

    @classmethod
    def get_required(cls, assessment_id, *, select_related=True):
        """
        Return an ownership assessment or raise its DoesNotExist exception.
        """
        assessment = cls.get_by_id(
            assessment_id,
            select_related=select_related,
        )
        if assessment is None:
            raise cls.MODEL.DoesNotExist(
                "Bank account ownership verification does not exist."
            )

        return assessment

    @classmethod
    def get_by_bank_account_verification(
        cls,
        bank_account_verification_id,
        *,
        select_related=True,
    ):
        """
        Return the ownership assessment for a bank-account verification.
        """
        return (
            get_bank_account_ownership_verification_by_bank_account_verification(
                bank_account_verification_id,
                select_related=select_related,
            )
        )

    @classmethod
    def get_queryset(cls, **filters):
        """
        Return a lazy queryset of ownership assessments matching the filters.
        """
        return get_bank_account_ownership_verification_queryset(**filters)

    @classmethod
    def list(cls, **filters):
        """
        Return a lazy queryset of ownership assessments matching the filters.
        """
        return cls.get_queryset(**filters)

    @classmethod
    def count(cls, **filters):
        """
        Return the number of ownership assessments matching the filters.
        """
        return count_bank_account_ownership_verifications(**filters)

    @classmethod
    def exists(cls, **filters):
        """
        Return whether an ownership assessment matching the filters exists.
        """
        return bank_account_ownership_verification_exists(**filters)

    @classmethod
    def _lock_assessment(cls, assessment):
        """
        Retrieve and lock an assessment before applying a state change.
        """
        if isinstance(assessment, cls.MODEL):
            assessment_id = assessment.pk
        else:
            assessment_id = assessment

        try:
            return (
                cls.MODEL.objects.select_for_update()
                .select_related("bank_account_verification")
                .get(pk=assessment_id)
            )
        except cls.MODEL.DoesNotExist:
            raise cls.MODEL.DoesNotExist(
                "Bank account ownership verification does not exist."
            )

    @staticmethod
    def _validate_allowed_fields(data, allowed_fields):
        """
        Reject unsupported fields instead of silently accepting them.
        """
        unexpected_fields = set(data) - allowed_fields
        if unexpected_fields:
            raise ValidationError(
                {
                    field: "This field cannot be changed through this operation."
                    for field in sorted(unexpected_fields)
                }
            )