from datetime import timedelta
from uuid import uuid4

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)
from core.finance.payment_methods.services.bank_account_methods.bank_account_verification_service import (
    BankAccountVerificationService,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
)


PaymentMethodVerification = apps.get_model(
    "security_and_compliance",
    "PaymentMethodVerification",
)


@pytest.fixture
def bank_account_payment_method():
    return BankAccountPaymentMethodFactory()


@pytest.fixture
def shared_verification(bank_account_payment_method):
    return PaymentMethodVerification.objects.create(
        payment_method=bank_account_payment_method.payment_method,
        verification_type="BANK_ACCOUNT",
        status="PENDING",
    )


@pytest.fixture
def bank_verification(bank_account_payment_method, shared_verification):
    return BankAccountVerificationService.create_verification(
        bank_account_payment_method=bank_account_payment_method,
        payment_method_verification=shared_verification,
    )


def create_shared_verification(
    bank_account_payment_method,
    *,
    status="PENDING",
    completed_at=None,
    failure_reason="",
):
    attributes = {
        "payment_method": bank_account_payment_method.payment_method,
        "verification_type": "BANK_ACCOUNT",
        "status": status,
    }

    if completed_at is not None:
        attributes["completed_at"] = completed_at

    if failure_reason:
        attributes["failure_reason"] = failure_reason

    return PaymentMethodVerification.objects.create(**attributes)


def create_bank_verification(
    *,
    bank_account_payment_method=None,
    shared_status="PENDING",
    completed_at=None,
    failure_reason="",
    **attributes,
):
    bank_account_payment_method = (
        bank_account_payment_method or BankAccountPaymentMethodFactory()
    )
    shared_verification = create_shared_verification(
        bank_account_payment_method,
        status=shared_status,
        completed_at=completed_at,
        failure_reason=failure_reason,
    )

    verification = BankAccountVerificationService.create_verification(
        bank_account_payment_method=bank_account_payment_method,
        payment_method_verification=shared_verification,
        **attributes,
    )

    return verification, shared_verification


@pytest.mark.django_db
class TestBankAccountVerificationServiceCreation:
    def test_create_verification_creates_record(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        shared_verification = create_shared_verification(
            bank_account_payment_method
        )

        verification = BankAccountVerificationService.create_verification(
            bank_account_payment_method=bank_account_payment_method,
            payment_method_verification=shared_verification,
            verification_method=(
                BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
            ),
            bank_response_code="  SUCCESS  ",
            bank_response_message="  Account inquiry completed.  ",
            evidence_reference="  evidence-123  ",
            verified_account_name="  Sample Account Holder  ",
            verified_bank_code="  BANK001  ",
        )

        verification.refresh_from_db()

        assert verification.pk is not None
        assert verification.bank_account_payment_method == (
            bank_account_payment_method
        )
        assert verification.payment_method_verification == shared_verification
        assert verification.verification_method == (
            BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
        )
        assert verification.bank_response_code == "SUCCESS"
        assert verification.bank_response_message == "Account inquiry completed."
        assert verification.evidence_reference == "evidence-123"
        assert verification.verified_account_name == "Sample Account Holder"
        assert verification.verified_bank_code == "BANK001"
        assert verification.verified_at is None

    def test_create_verification_uses_model_defaults(self):
        verification, _ = create_bank_verification()

        assert verification.verification_method == (
            BankAccountVerification.VerificationMethod.OTHER
        )
        assert verification.account_name_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert verification.account_number_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert verification.account_holder_match_score is None
        assert verification.evidence_metadata == {}
        assert verification.verified_at is None

    def test_create_verification_rejects_invalid_bank_account_payment_method(
        self,
    ):
        shared_verification = create_shared_verification(
            BankAccountPaymentMethodFactory()
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=object(),
                payment_method_verification=shared_verification,
            )

        assert "bank_account_payment_method" in exc_info.value.message_dict

    def test_create_verification_rejects_missing_shared_verification(
        self,
        bank_account_payment_method,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=None,
            )

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_create_verification_rejects_initial_verified_timestamp(
        self,
        bank_account_payment_method,
        shared_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
                verified_at=timezone.now(),
            )

        assert "verified_at" in exc_info.value.message_dict

    def test_create_verification_rejects_wrong_shared_verification_type(
        self,
        bank_account_payment_method,
    ):
        shared_verification = PaymentMethodVerification.objects.create(
            payment_method=bank_account_payment_method.payment_method,
            verification_type="CARD",
            status="PENDING",
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
            )

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_create_verification_rejects_different_canonical_payment_method(
        self,
    ):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        other_bank_account_payment_method = BankAccountPaymentMethodFactory()
        shared_verification = create_shared_verification(
            other_bank_account_payment_method
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
            )

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_create_verification_rejects_invalid_match_score(
        self,
        bank_account_payment_method,
        shared_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
                account_holder_match_score=101,
            )

        assert "account_holder_match_score" in exc_info.value.message_dict

    def test_create_verification_rejects_non_dictionary_evidence_metadata(
        self,
        bank_account_payment_method,
        shared_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
                evidence_metadata=["not", "a", "dictionary"],
            )

        assert "evidence_metadata" in exc_info.value.message_dict

    def test_create_verification_rejects_already_linked_shared_verification(
        self,
    ):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        shared_verification = create_shared_verification(
            bank_account_payment_method
        )

        BankAccountVerificationService.create_verification(
            bank_account_payment_method=bank_account_payment_method,
            payment_method_verification=shared_verification,
        )

        with pytest.raises(ValidationError):
            BankAccountVerificationService.create_verification(
                bank_account_payment_method=bank_account_payment_method,
                payment_method_verification=shared_verification,
            )


@pytest.mark.django_db
class TestBankAccountVerificationServiceUpdate:
    def test_update_verification_updates_allowed_fields(self, bank_verification):
        updated = BankAccountVerificationService.update_verification(
            bank_verification.pk,
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=(
                BankAccountVerification.MatchResult.PARTIAL_MATCH
            ),
            account_holder_match_score=92,
            bank_response_code="MATCHED",
            bank_response_message="Name matched.",
            evidence_reference="evidence-updated",
            evidence_metadata={"source": "bank-api"},
            verified_account_name="Sample Holder",
            verified_bank_code="BANK002",
        )

        updated.refresh_from_db()

        assert updated.verification_method == (
            BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
        )
        assert updated.account_name_match == (
            BankAccountVerification.MatchResult.MATCH
        )
        assert updated.account_number_match == (
            BankAccountVerification.MatchResult.PARTIAL_MATCH
        )
        assert updated.account_holder_match_score == 92
        assert updated.bank_response_code == "MATCHED"
        assert updated.bank_response_message == "Name matched."
        assert updated.evidence_reference == "evidence-updated"
        assert updated.evidence_metadata == {"source": "bank-api"}
        assert updated.verified_account_name == "Sample Holder"
        assert updated.verified_bank_code == "BANK002"

    @pytest.mark.parametrize(
        "protected_field",
        ["id", "pk", "created_at", "updated_at"],
    )
    def test_update_verification_rejects_protected_fields(
        self,
        bank_verification,
        protected_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                **{protected_field: uuid4()},
            )

        assert protected_field in exc_info.value.message_dict

    def test_update_verification_rejects_unknown_fields(self, bank_verification):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                unsupported_attribute="value",
            )

        assert "unsupported_attribute" in exc_info.value.message_dict

    def test_update_verification_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification("invalid-uuid")

        assert "verification_id" in exc_info.value.message_dict

    def test_update_verification_rejects_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification(uuid4())

        assert "verification_id" in exc_info.value.message_dict

    def test_update_verification_rejects_invalid_match_score(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                account_holder_match_score=120,
            )

        assert "account_holder_match_score" in exc_info.value.message_dict

    def test_update_verification_rejects_verified_timestamp_without_matches(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                verified_at=timezone.now(),
            )

    def test_update_verification_rejects_wrong_shared_payment_method(
        self,
        bank_verification,
    ):
        other_bank_account_payment_method = BankAccountPaymentMethodFactory()
        other_shared_verification = create_shared_verification(
            other_bank_account_payment_method
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                payment_method_verification=other_shared_verification,
            )

        assert "payment_method_verification" in exc_info.value.message_dict


@pytest.mark.django_db
class TestBankAccountVerificationServiceResults:
    def test_record_verification_results_updates_supplied_values(
        self,
        bank_verification,
    ):
        updated = BankAccountVerificationService.record_verification_results(
            bank_verification.pk,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=(
                BankAccountVerification.MatchResult.PARTIAL_MATCH
            ),
            account_holder_match_score=88,
            bank_response_code="00",
            bank_response_message="Account name confirmed.",
            evidence_reference="verification-evidence-001",
            evidence_metadata={"provider": "bank"},
            verified_account_name="Sample Account Holder",
            verified_bank_code="BANK003",
        )

        updated.refresh_from_db()

        assert updated.account_name_match == (
            BankAccountVerification.MatchResult.MATCH
        )
        assert updated.account_number_match == (
            BankAccountVerification.MatchResult.PARTIAL_MATCH
        )
        assert updated.account_holder_match_score == 88
        assert updated.bank_response_code == "00"
        assert updated.bank_response_message == "Account name confirmed."
        assert updated.evidence_reference == "verification-evidence-001"
        assert updated.evidence_metadata == {"provider": "bank"}
        assert updated.verified_account_name == "Sample Account Holder"
        assert updated.verified_bank_code == "BANK003"
        assert updated.verified_at is None

    def test_record_verification_results_preserves_omitted_values(
        self,
        bank_verification,
    ):
        BankAccountVerificationService.record_verification_results(
            bank_verification.pk,
            bank_response_code="NEW-CODE",
        )

        bank_verification.refresh_from_db()

        assert bank_verification.bank_response_code == "NEW-CODE"
        assert bank_verification.account_name_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert bank_verification.account_number_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert bank_verification.evidence_metadata == {}

    def test_record_verification_results_rejects_verified_record(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        BankAccountVerificationService.mark_verified(verification.pk)

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.record_verification_results(
                verification.pk,
                bank_response_code="CHANGED",
            )

        assert "verified_at" in exc_info.value.message_dict

    def test_record_verification_results_rejects_invalid_score(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.record_verification_results(
                bank_verification.pk,
                account_holder_match_score=-1,
            )

        assert "account_holder_match_score" in exc_info.value.message_dict

    def test_record_verification_results_rejects_non_dictionary_metadata(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.record_verification_results(
                bank_verification.pk,
                evidence_metadata="invalid",
            )

        assert "evidence_metadata" in exc_info.value.message_dict

    def test_record_verification_results_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.record_verification_results(
                uuid4(),
                bank_response_code="00",
            )


@pytest.mark.django_db
class TestBankAccountVerificationServiceMarkVerified:
    def test_mark_verified_after_shared_verification_succeeds(self):
        completed_at = timezone.now()
        verification, shared_verification = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        verified = BankAccountVerificationService.mark_verified(
            verification.pk,
            verified_account_name="Sample Account Holder",
            verified_bank_code="BANK004",
            account_holder_match_score=99,
            evidence_reference="verified-evidence",
            evidence_metadata={"method": "account-name-inquiry"},
        )

        verified.refresh_from_db()
        shared_verification.refresh_from_db()

        assert verified.verified_at == completed_at
        assert verified.is_verified is True
        assert verified.verified_account_name == "Sample Account Holder"
        assert verified.verified_bank_code == "BANK004"
        assert verified.account_holder_match_score == 99
        assert verified.evidence_reference == "verified-evidence"
        assert verified.evidence_metadata == {
            "method": "account-name-inquiry"
        }
        assert shared_verification.status == "VERIFIED"

    def test_mark_verified_uses_supplied_timestamp(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        verified_at = completed_at - timedelta(minutes=5)

        verified = BankAccountVerificationService.mark_verified(
            verification.pk,
            verified_at=verified_at,
        )

        assert verified.verified_at == verified_at

    def test_mark_verified_rejects_unsuccessful_shared_verification(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.mark_verified(
                bank_verification.pk,
            )

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_mark_verified_rejects_unmatched_account_name(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.mark_verified(verification.pk)

        assert "account_name_match" in exc_info.value.message_dict

    def test_mark_verified_rejects_unmatched_account_number(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.NO_MATCH,
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.mark_verified(verification.pk)

        assert "account_number_match" in exc_info.value.message_dict

    def test_mark_verified_rejects_timestamp_after_shared_completion(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.mark_verified(
                verification.pk,
                verified_at=completed_at + timedelta(seconds=1),
            )

        assert "verified_at" in exc_info.value.message_dict

    def test_mark_verified_rejects_already_verified_record(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        BankAccountVerificationService.mark_verified(verification.pk)

        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.mark_verified(verification.pk)

        assert "verified_at" in exc_info.value.message_dict

    def test_mark_verified_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.mark_verified(uuid4())


@pytest.mark.django_db
class TestBankAccountVerificationServiceRevocation:
    def test_revoke_clears_verified_timestamp_and_updates_results(
        self,
        bank_verification,
    ):
        revoked = BankAccountVerificationService.revoke_bank_account_verification(
            bank_verification.pk,
            account_name_match=BankAccountVerification.MatchResult.NO_MATCH,
            account_number_match=(
                BankAccountVerification.MatchResult.INCONCLUSIVE
            ),
            bank_response_code="REVOKED",
            bank_response_message="The account details require review.",
        )

        revoked.refresh_from_db()

        assert revoked.verified_at is None
        assert revoked.account_name_match == (
            BankAccountVerification.MatchResult.NO_MATCH
        )
        assert revoked.account_number_match == (
            BankAccountVerification.MatchResult.INCONCLUSIVE
        )
        assert revoked.bank_response_code == "REVOKED"
        assert revoked.bank_response_message == (
            "The account details require review."
        )

    def test_revoke_uses_default_match_results(self, bank_verification):
        revoked = BankAccountVerificationService.revoke_bank_account_verification(
            bank_verification.pk,
        )

        assert revoked.verified_at is None
        assert revoked.account_name_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert revoked.account_number_match == (
            BankAccountVerification.MatchResult.NOT_CHECKED
        )

    def test_revoke_rejects_invalid_match_result(self, bank_verification):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.revoke_bank_account_verification(
                bank_verification.pk,
                account_name_match="INVALID",
            )

    def test_revoke_does_not_change_shared_verification_status(
        self,
        bank_verification,
    ):
        shared_verification = bank_verification.payment_method_verification

        BankAccountVerificationService.revoke_bank_account_verification(
            bank_verification.pk,
        )

        shared_verification.refresh_from_db()
        assert shared_verification.status == "PENDING"

    def test_revoke_of_successful_shared_verification_is_rejected(self):
        completed_at = timezone.now()
        verification, shared_verification = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationService.mark_verified(verification.pk)

        with pytest.raises(ValidationError):
            BankAccountVerificationService.revoke_bank_account_verification(
                verification.pk,
            )

        verification.refresh_from_db()
        shared_verification.refresh_from_db()

        assert verification.verified_at is not None
        assert shared_verification.status == "VERIFIED"

    def test_revoke_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.revoke_bank_account_verification(
                uuid4(),
            )


@pytest.mark.django_db
class TestBankAccountVerificationServiceDeletion:
    def test_delete_verification_deletes_bank_account_record(
        self,
        bank_verification,
    ):
        verification_id = bank_verification.pk
        shared_verification_id = (
            bank_verification.payment_method_verification_id
        )

        result = BankAccountVerificationService.delete_verification(
            verification_id,
        )

        assert result is True
        assert not BankAccountVerification.objects.filter(
            pk=verification_id
        ).exists()
        assert PaymentMethodVerification.objects.filter(
            pk=shared_verification_id
        ).exists()

    def test_delete_verification_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.delete_verification(uuid4())

    def test_delete_verification_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService.delete_verification("not-a-uuid")

        assert "verification_id" in exc_info.value.message_dict


@pytest.mark.django_db
class TestBankAccountVerificationServiceUUIDHandling:
    def test_normalize_uuid_accepts_uuid_instance(self):
        value = uuid4()

        assert BankAccountVerificationService._normalize_uuid(
            value,
            field="verification_id",
        ) == value

    def test_normalize_uuid_accepts_uuid_string(self):
        value = uuid4()

        assert BankAccountVerificationService._normalize_uuid(
            str(value),
            field="verification_id",
        ) == value

    @pytest.mark.parametrize("value", ["invalid", None, object()])
    def test_normalize_uuid_rejects_invalid_values(self, value):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService._normalize_uuid(
                value,
                field="verification_id",
            )

        assert "verification_id" in exc_info.value.message_dict

    def test_get_record_for_update_returns_record(self, bank_verification):
        result = BankAccountVerificationService._get_record_for_update(
            str(bank_verification.pk)
        )

        assert result.pk == bank_verification.pk

    def test_get_record_for_update_rejects_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            BankAccountVerificationService._get_record_for_update(uuid4())

        assert "verification_id" in exc_info.value.message_dict


@pytest.mark.django_db
class TestBankAccountVerificationServiceQueryMethods:
    def test_get_queryset_returns_optimized_queryset(self, bank_verification):
        queryset = BankAccountVerificationService.get_queryset()

        assert queryset.model is BankAccountVerification
        assert queryset.filter(pk=bank_verification.pk).exists()

    def test_get_queryset_applies_filters(self, bank_verification):
        queryset = BankAccountVerificationService.get_queryset(
            bank_response_code="FILTER-ME",
        )

        assert queryset.count() == 0

    def test_get_verifications_returns_matching_records(self, bank_verification):
        queryset = BankAccountVerificationService.get_verifications(
            bank_account_payment_method_id=(
                bank_verification.bank_account_payment_method_id
            ),
        )

        assert list(queryset) == [bank_verification]

    def test_get_by_id_accepts_uuid(self, bank_verification):
        result = BankAccountVerificationService.get_by_id(
            bank_verification.pk
        )

        assert result.pk == bank_verification.pk

    def test_get_by_id_accepts_uuid_string(self, bank_verification):
        result = BankAccountVerificationService.get_by_id(
            str(bank_verification.pk)
        )

        assert result.pk == bank_verification.pk

    def test_get_by_id_returns_none_for_missing_record(self):
        assert BankAccountVerificationService.get_by_id(uuid4()) is None

    def test_get_by_id_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_by_id("invalid")

    def test_get_by_shared_verification_returns_record(
        self,
        bank_verification,
    ):
        result = BankAccountVerificationService.get_by_shared_verification(
            bank_verification.payment_method_verification_id
        )

        assert result.pk == bank_verification.pk

    def test_get_by_shared_verification_returns_none_for_unknown_id(self):
        assert (
            BankAccountVerificationService.get_by_shared_verification(uuid4())
            is None
        )

    def test_get_by_shared_verification_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_by_shared_verification(
                "invalid"
            )

    def test_get_for_payment_method_returns_matching_records(
        self,
        bank_verification,
    ):
        queryset = BankAccountVerificationService.get_for_payment_method(
            bank_verification.bank_account_payment_method.payment_method_id
        )

        assert bank_verification.pk in queryset.values_list("pk", flat=True)

    def test_get_for_payment_method_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_for_payment_method("invalid")

    def test_get_for_bank_account_payment_method_returns_matching_records(
        self,
        bank_verification,
    ):
        queryset = (
            BankAccountVerificationService.get_for_bank_account_payment_method(
                bank_verification.bank_account_payment_method_id
            )
        )

        assert list(queryset) == [bank_verification]

    def test_get_for_bank_account_payment_method_rejects_invalid_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_for_bank_account_payment_method(
                "invalid"
            )

    def test_get_latest_returns_latest_record(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        first, _ = create_bank_verification(
            bank_account_payment_method=bank_account_payment_method,
        )
        second, _ = create_bank_verification(
            bank_account_payment_method=bank_account_payment_method,
        )

        first.created_at = timezone.now() - timedelta(days=1)
        first.save(update_fields=["created_at"])

        result = BankAccountVerificationService.get_latest(
            bank_account_payment_method_id=bank_account_payment_method.pk,
        )

        assert result.pk == second.pk

    def test_get_latest_returns_none_when_no_records_exist(self):
        assert BankAccountVerificationService.get_latest() is None

    def test_get_latest_filters_by_payment_method(self):
        verification, _ = create_bank_verification()

        result = BankAccountVerificationService.get_latest(
            payment_method_id=(
                verification.bank_account_payment_method.payment_method_id
            ),
        )

        assert result.pk == verification.pk

    def test_get_latest_rejects_invalid_bank_account_payment_method_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_latest(
                bank_account_payment_method_id="invalid",
            )

    def test_get_latest_rejects_invalid_payment_method_uuid(self):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.get_latest(
                payment_method_id="invalid",
            )

    def test_get_verified_returns_successful_records(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationService.mark_verified(verification.pk)

        queryset = BankAccountVerificationService.get_verified()

        assert list(queryset) == [verification]

    def test_get_unverified_returns_unverified_records(self, bank_verification):
        queryset = BankAccountVerificationService.get_unverified()

        assert bank_verification.pk in queryset.values_list("pk", flat=True)

    def test_get_pending_returns_pending_records(self, bank_verification):
        queryset = BankAccountVerificationService.get_pending()

        assert bank_verification.pk in queryset.values_list("pk", flat=True)

    def test_get_in_progress_returns_in_progress_records(self):
        verification, _ = create_bank_verification(
            shared_status="IN_PROGRESS",
        )

        queryset = BankAccountVerificationService.get_in_progress()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_failed_returns_failed_records(self):
        verification, _ = create_bank_verification(
            shared_status="FAILED",
            completed_at=timezone.now(),
            failure_reason="The bank could not confirm the account.",
        )

        queryset = BankAccountVerificationService.get_failed()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_expired_returns_expired_records(self):
        verification, _ = create_bank_verification(
            shared_status="EXPIRED",
            completed_at=timezone.now(),
        )

        queryset = BankAccountVerificationService.get_expired()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_needing_review_returns_incomplete_matches(self):
        verification, _ = create_bank_verification(
            account_name_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = BankAccountVerificationService.get_needing_review()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_with_matching_account_name_returns_matches(self):
        verification, _ = create_bank_verification(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = (
            BankAccountVerificationService.get_with_matching_account_name()
        )

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_with_matching_account_number_returns_matches(self):
        verification, _ = create_bank_verification(
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = (
            BankAccountVerificationService.get_with_matching_account_number()
        )

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_with_complete_match_returns_both_matches(self):
        verification, _ = create_bank_verification(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = BankAccountVerificationService.get_with_complete_match()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_by_method_returns_requested_method(self):
        verification, _ = create_bank_verification(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            ),
        )

        queryset = BankAccountVerificationService.get_by_method(
            BankAccountVerification.VerificationMethod.MICRO_DEPOSIT,
        )

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_recent_returns_recent_records(self, bank_verification):
        queryset = BankAccountVerificationService.get_recent(days=30)

        assert bank_verification.pk in queryset.values_list("pk", flat=True)

    def test_get_recent_zero_days_includes_records_created_now(self):
        verification, _ = create_bank_verification()

        queryset = BankAccountVerificationService.get_recent(days=0)

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_recent_rejects_negative_days(self):
        with pytest.raises(ValueError, match="days must be greater than"):
            BankAccountVerificationService.get_recent(days=-1)

    def test_get_by_verified_date_returns_verified_records(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationService.mark_verified(verification.pk)

        queryset = BankAccountVerificationService.get_by_verified_date()

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_by_verified_date_applies_start_and_end(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationService.mark_verified(verification.pk)

        start = completed_at - timedelta(minutes=1)
        end = completed_at + timedelta(minutes=1)

        queryset = BankAccountVerificationService.get_by_verified_date(
            start=start,
            end=end,
        )

        assert verification.pk in queryset.values_list("pk", flat=True)

    def test_get_by_verified_date_excludes_unverified_records(
        self,
        bank_verification,
    ):
        queryset = BankAccountVerificationService.get_by_verified_date()

        assert bank_verification.pk not in queryset.values_list("pk", flat=True)

    def test_get_by_verified_date_can_apply_additional_filters(self):
        completed_at = timezone.now()
        verification, _ = create_bank_verification(
            shared_status="VERIFIED",
            completed_at=completed_at,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            verified_bank_code="BANK-DATE",
        )
        BankAccountVerificationService.mark_verified(verification.pk)

        queryset = BankAccountVerificationService.get_by_verified_date(
            verified_bank_code="BANK-DATE",
        )

        assert list(queryset) == [verification]


@pytest.mark.django_db
class TestBankAccountVerificationServiceTransactions:
    def test_failed_update_does_not_persist_invalid_changes(
        self,
        bank_verification,
    ):
        original_code = bank_verification.bank_response_code

        with pytest.raises(ValidationError):
            BankAccountVerificationService.update_verification(
                bank_verification.pk,
                bank_response_code="SHOULD-NOT-PERSIST",
                account_holder_match_score=101,
            )

        bank_verification.refresh_from_db()

        assert bank_verification.bank_response_code == original_code
        assert bank_verification.account_holder_match_score is None

    def test_failed_result_recording_does_not_persist_invalid_changes(
        self,
        bank_verification,
    ):
        with pytest.raises(ValidationError):
            BankAccountVerificationService.record_verification_results(
                bank_verification.pk,
                bank_response_code="SHOULD-NOT-PERSIST",
                evidence_metadata=[],
            )

        bank_verification.refresh_from_db()

        assert bank_verification.bank_response_code == ""
        assert bank_verification.evidence_metadata == {}

    def test_successful_update_returns_persisted_instance(self, bank_verification):
        updated = BankAccountVerificationService.update_verification(
            bank_verification.pk,
            bank_response_code="PERSISTED",
        )

        persisted = BankAccountVerification.objects.get(
            pk=bank_verification.pk
        )

        assert updated.pk == persisted.pk
        assert persisted.bank_response_code == "PERSISTED"