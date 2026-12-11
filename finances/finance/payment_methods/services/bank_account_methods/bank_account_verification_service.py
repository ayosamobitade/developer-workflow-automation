from typing import Any
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_payment_method import (
    BankAccountPaymentMethod,
)
from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_verification_selector import (
    get_bank_account_verification_by_id,
    get_bank_account_verification_by_shared_verification,
    get_bank_account_verification_queryset,
    get_bank_account_verifications,
    get_bank_account_verifications_by_bank_account_payment_method,
    get_bank_account_verifications_by_method,
    get_bank_account_verifications_by_payment_method,
    get_bank_account_verifications_by_verified_date,
    get_bank_account_verifications_needing_review,
    get_bank_account_verifications_with_complete_match,
    get_bank_account_verifications_with_matching_account_name,
    get_bank_account_verifications_with_matching_account_number,
    get_expired_bank_account_verifications,
    get_failed_bank_account_verifications,
    get_in_progress_bank_account_verifications,
    get_latest_bank_account_verification,
    get_pending_bank_account_verifications,
    get_recent_bank_account_verifications,
    get_unverified_bank_account_verifications,
    get_verified_bank_account_verifications,
)


class BankAccountVerificationService:
    """Application services for bank-account-specific verification records."""

    MODEL = BankAccountVerification

    @staticmethod
    def _normalize_uuid(value: UUID | str, *, field: str) -> UUID:
        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValidationError(
                {field: "A valid UUID is required."}
            ) from exc

    @classmethod
    def _get_record_for_update(
        cls,
        verification_id: UUID | str,
    ) -> BankAccountVerification:
        normalized_id = cls._normalize_uuid(
            verification_id,
            field="verification_id",
        )

        try:
            return (
                cls.MODEL.objects.select_for_update()
                .select_related(
                    "bank_account_payment_method",
                    "bank_account_payment_method__payment_method",
                    "bank_account_payment_method__bank",
                    "payment_method_verification",
                    "payment_method_verification__payment_method",
                )
                .get(pk=normalized_id)
            )
        except cls.MODEL.DoesNotExist as exc:
            raise ValidationError(
                {"verification_id": "Bank account verification was not found."}
            ) from exc

    @classmethod
    def _validate_record(
        cls,
        instance: BankAccountVerification,
    ) -> BankAccountVerification:
        instance.full_clean()
        return instance

    @classmethod
    @transaction.atomic
    def create_verification(
        cls,
        *,
        bank_account_payment_method: BankAccountPaymentMethod,
        payment_method_verification: Any,
        **attributes: Any,
    ) -> BankAccountVerification:
        """
        Create a bank-account verification linked to its shared lifecycle record.

        The shared verification must already exist and must belong to the same
        canonical payment method as the bank-account payment method.
        """
        if not isinstance(
            bank_account_payment_method,
            BankAccountPaymentMethod,
        ):
            raise ValidationError(
                {
                    "bank_account_payment_method":
                        "A valid bank-account payment method is required."
                }
            )

        if payment_method_verification is None:
            raise ValidationError(
                {
                    "payment_method_verification":
                        "A shared payment method verification is required."
                }
            )

        if attributes.get("verified_at") is not None:
            raise ValidationError(
                {
                    "verified_at":
                        "Create the record first, then mark it verified "
                        "after the shared verification succeeds."
                }
            )

        instance = cls.MODEL(
            bank_account_payment_method=bank_account_payment_method,
            payment_method_verification=payment_method_verification,
            **attributes,
        )

        try:
            cls._validate_record(instance)
            instance.save()
        except IntegrityError as exc:
            raise ValidationError(
                "The bank-account verification could not be created. "
                "Check that the shared verification is not already linked."
            ) from exc

        return instance

    @classmethod
    @transaction.atomic
    def update_verification(
        cls,
        verification_id: UUID | str,
        **updates: Any,
    ) -> BankAccountVerification:
        """Update permitted bank-account verification details."""
        instance = cls._get_record_for_update(verification_id)

        protected_fields = {
            "id",
            "pk",
            "created_at",
            "updated_at",
        }
        invalid_fields = protected_fields.intersection(updates)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in invalid_fields
                }
            )

        allowed_fields = {
            "bank_account_payment_method",
            "payment_method_verification",
            "verification_method",
            "account_name_match",
            "account_number_match",
            "account_holder_match_score",
            "bank_response_code",
            "bank_response_message",
            "evidence_reference",
            "evidence_metadata",
            "verified_account_name",
            "verified_bank_code",
            "verified_at",
        }
        unknown_fields = set(updates) - allowed_fields

        if unknown_fields:
            raise ValidationError(
                {
                    field: "Unsupported bank-account verification field."
                    for field in unknown_fields
                }
            )

        for field, value in updates.items():
            setattr(instance, field, value)

        try:
            cls._validate_record(instance)
            instance.save()
        except IntegrityError as exc:
            raise ValidationError(
                "The bank-account verification update violates a "
                "database constraint."
            ) from exc

        return instance

    @classmethod
    @transaction.atomic
    def record_verification_results(
        cls,
        verification_id: UUID | str,
        *,
        account_name_match: str | None = None,
        account_number_match: str | None = None,
        account_holder_match_score: int | None = None,
        bank_response_code: str | None = None,
        bank_response_message: str | None = None,
        evidence_reference: str | None = None,
        evidence_metadata: dict[str, Any] | None = None,
        verified_account_name: str | None = None,
        verified_bank_code: str | None = None,
    ) -> BankAccountVerification:
        """
        Record bank-specific comparison results and non-sensitive evidence data.

        This operation does not change the shared verification lifecycle and
        does not mark the bank account as verified.
        """
        instance = cls._get_record_for_update(verification_id)

        if instance.verified_at is not None:
            raise ValidationError(
                {
                    "verified_at":
                        "Results for a verified bank account cannot be "
                        "changed through this operation."
                }
            )

        updates = {
            "account_name_match": account_name_match,
            "account_number_match": account_number_match,
            "account_holder_match_score": account_holder_match_score,
            "bank_response_code": bank_response_code,
            "bank_response_message": bank_response_message,
            "evidence_reference": evidence_reference,
            "evidence_metadata": evidence_metadata,
            "verified_account_name": verified_account_name,
            "verified_bank_code": verified_bank_code,
        }

        for field, value in updates.items():
            if value is not None:
                setattr(instance, field, value)

        cls._validate_record(instance)
        instance.save()
        return instance

    @classmethod
    @transaction.atomic
    def mark_verified(
        cls,
        verification_id: UUID | str,
        *,
        verified_at: Any | None = None,
        verified_account_name: str | None = None,
        verified_bank_code: str | None = None,
        account_holder_match_score: int | None = None,
        evidence_reference: str | None = None,
        evidence_metadata: dict[str, Any] | None = None,
    ) -> BankAccountVerification:
        """
        Mark a bank account as verified after the shared verification succeeds.

        Both account-name and account-number results must already be MATCH.
        The shared verification lifecycle is never changed by this operation.
        """
        instance = cls._get_record_for_update(verification_id)
        shared_verification = instance.payment_method_verification

        if not shared_verification.is_successful:
            raise ValidationError(
                {
                    "payment_method_verification":
                        "The shared payment method verification must be "
                        "successful before the bank account can be verified."
                }
            )

        if (
            instance.account_name_match
            != cls.MODEL.MatchResult.MATCH
        ):
            raise ValidationError(
                {
                    "account_name_match":
                        "The account name must match before verification."
                }
            )

        if (
            instance.account_number_match
            != cls.MODEL.MatchResult.MATCH
        ):
            raise ValidationError(
                {
                    "account_number_match":
                        "The account number must match before verification."
                }
            )

        if instance.verified_at is not None:
            raise ValidationError(
                {"verified_at": "This bank account is already verified."}
            )

        completion_time = getattr(
            shared_verification,
            "completed_at",
            None,
        )
        verification_time = (
            verified_at
            or completion_time
            or timezone.now()
        )

        instance.verified_at = verification_time

        optional_updates = {
            "verified_account_name": verified_account_name,
            "verified_bank_code": verified_bank_code,
            "account_holder_match_score": account_holder_match_score,
            "evidence_reference": evidence_reference,
            "evidence_metadata": evidence_metadata,
        }

        for field, value in optional_updates.items():
            if value is not None:
                setattr(instance, field, value)

        cls._validate_record(instance)
        instance.save()
        return instance

    @classmethod
    @transaction.atomic
    def revoke_bank_account_verification(
        cls,
        verification_id: UUID | str,
        *,
        account_name_match: str = MODEL.MatchResult.NOT_CHECKED,
        account_number_match: str = MODEL.MatchResult.NOT_CHECKED,
        bank_response_code: str = "",
        bank_response_message: str = "",
    ) -> BankAccountVerification:
        """
        Clear the bank-specific verified state and record the new match results.

        This does not reverse, cancel, or otherwise modify the shared
        PaymentMethodVerification lifecycle.
        """
        instance = cls._get_record_for_update(verification_id)

        instance.verified_at = None
        instance.account_name_match = account_name_match
        instance.account_number_match = account_number_match
        instance.bank_response_code = bank_response_code
        instance.bank_response_message = bank_response_message

        cls._validate_record(instance)
        instance.save()
        return instance

    @classmethod
    @transaction.atomic
    def delete_verification(
        cls,
        verification_id: UUID | str,
    ) -> bool:
        """Delete a bank-account verification without deleting its shared record."""
        instance = cls._get_record_for_update(verification_id)
        instance.delete()
        return True

    @classmethod
    def get_queryset(cls, **filters: Any):
        """Return the optimized verification queryset."""
        return get_bank_account_verification_queryset(**filters)

    @classmethod
    def get_verifications(cls, **filters: Any):
        """Return bank-account verification records matching the filters."""
        return get_bank_account_verifications(**filters)

    @classmethod
    def get_by_id(
        cls,
        verification_id: UUID | str,
    ) -> BankAccountVerification | None:
        """Return a verification by UUID, or None when it does not exist."""
        normalized_id = cls._normalize_uuid(
            verification_id,
            field="verification_id",
        )
        return get_bank_account_verification_by_id(normalized_id)

    @classmethod
    def get_by_shared_verification(
        cls,
        payment_method_verification_id: UUID | str,
    ) -> BankAccountVerification | None:
        """Return the bank-account record linked to a shared verification."""
        normalized_id = cls._normalize_uuid(
            payment_method_verification_id,
            field="payment_method_verification_id",
        )
        return get_bank_account_verification_by_shared_verification(
            normalized_id
        )

    @classmethod
    def get_for_payment_method(
        cls,
        payment_method_id: UUID | str,
    ):
        """Return bank-account verification records for a payment method."""
        normalized_id = cls._normalize_uuid(
            payment_method_id,
            field="payment_method_id",
        )
        return get_bank_account_verifications_by_payment_method(
            normalized_id
        )

    @classmethod
    def get_for_bank_account_payment_method(
        cls,
        bank_account_payment_method_id: UUID | str,
    ):
        """Return records for a bank-account payment method."""
        normalized_id = cls._normalize_uuid(
            bank_account_payment_method_id,
            field="bank_account_payment_method_id",
        )
        return get_bank_account_verifications_by_bank_account_payment_method(
            normalized_id
        )

    @classmethod
    def get_latest(
        cls,
        *,
        bank_account_payment_method_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
    ) -> BankAccountVerification | None:
        """Return the latest matching bank-account verification."""
        if bank_account_payment_method_id is not None:
            bank_account_payment_method_id = cls._normalize_uuid(
                bank_account_payment_method_id,
                field="bank_account_payment_method_id",
            )

        if payment_method_id is not None:
            payment_method_id = cls._normalize_uuid(
                payment_method_id,
                field="payment_method_id",
            )

        return get_latest_bank_account_verification(
            bank_account_payment_method_id=bank_account_payment_method_id,
            payment_method_id=payment_method_id,
        )

    @classmethod
    def get_verified(cls, **filters: Any):
        """Return successfully verified bank-account records."""
        return get_verified_bank_account_verifications(**filters)

    @classmethod
    def get_unverified(cls, **filters: Any):
        """Return bank-account records that are not fully verified."""
        return get_unverified_bank_account_verifications(**filters)

    @classmethod
    def get_pending(cls, **filters: Any):
        """Return records whose shared verification is pending."""
        return get_pending_bank_account_verifications(**filters)

    @classmethod
    def get_in_progress(cls, **filters: Any):
        """Return records whose shared verification is in progress."""
        return get_in_progress_bank_account_verifications(**filters)

    @classmethod
    def get_failed(cls, **filters: Any):
        """Return records whose shared verification failed."""
        return get_failed_bank_account_verifications(**filters)

    @classmethod
    def get_expired(cls, **filters: Any):
        """Return records whose shared verification has expired."""
        return get_expired_bank_account_verifications(**filters)

    @classmethod
    def get_needing_review(cls, **filters: Any):
        """Return records with incomplete or non-matching account results."""
        return get_bank_account_verifications_needing_review(**filters)

    @classmethod
    def get_with_matching_account_name(cls, **filters: Any):
        """Return records with a confirmed account-name match."""
        return get_bank_account_verifications_with_matching_account_name(
            **filters
        )

    @classmethod
    def get_with_matching_account_number(cls, **filters: Any):
        """Return records with a confirmed account-number match."""
        return get_bank_account_verifications_with_matching_account_number(
            **filters
        )

    @classmethod
    def get_with_complete_match(cls, **filters: Any):
        """Return records with both account name and number matching."""
        return get_bank_account_verifications_with_complete_match(
            **filters
        )

    @classmethod
    def get_by_method(
        cls,
        verification_method: str,
        **filters: Any,
    ):
        """Return records created using the specified verification method."""
        return get_bank_account_verifications_by_method(
            verification_method,
            **filters,
        )

    @classmethod
    def get_recent(
        cls,
        *,
        days: int = 30,
        **filters: Any,
    ):
        """Return records created within the requested recent period."""
        return get_recent_bank_account_verifications(
            days=days,
            **filters,
        )

    @classmethod
    def get_by_verified_date(
        cls,
        *,
        start: Any | None = None,
        end: Any | None = None,
        **filters: Any,
    ):
        """Return records verified within an optional timestamp range."""
        return get_bank_account_verifications_by_verified_date(
            start=start,
            end=end,
            **filters,
        )