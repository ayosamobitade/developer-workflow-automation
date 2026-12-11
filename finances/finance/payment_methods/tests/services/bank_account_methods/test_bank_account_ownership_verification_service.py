from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)
from core.finance.payment_methods.services.bank_account_methods.bank_account_ownership_verification_service import (
    BankAccountOwnershipVerificationService as Service,
)


MODEL = BankAccountOwnershipVerification
OwnershipResult = MODEL.OwnershipResult
OwnershipType = MODEL.OwnershipType
EvidenceType = MODEL.EvidenceType


@pytest.fixture
def bank_account_verification():
    return SimpleNamespace(pk="bank-verification-id")


@pytest.fixture
def assessment():
    instance = MagicMock(spec=MODEL)
    instance.pk = "assessment-id"
    instance.ownership_result = OwnershipResult.PENDING
    instance.valid_until = None
    instance.evidence_reference = ""
    instance.evidence_metadata = {}
    instance.determination_reason = ""
    instance.ownership_percentage = None
    instance.evidence_type = EvidenceType.OTHER
    return instance


@pytest.fixture
def locked_assessment(assessment):
    with patch.object(Service, "_lock_assessment", return_value=assessment):
        yield assessment


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceCreate:
    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_create_creates_pending_assessment(
        self,
        get_existing,
        bank_account_verification,
    ):
        get_existing.return_value = None

        with (
            patch.object(MODEL, "save") as save,
            patch.object(MODEL, "full_clean") as full_clean,
        ):
            result = Service.create(
                bank_account_verification=bank_account_verification,
                ownership_type=OwnershipType.JOINT_OWNER,
                ownership_percentage=40,
                evidence_type=EvidenceType.BANK_STATEMENT,
                evidence_reference="evidence-123",
                evidence_metadata={"source": "secure-storage"},
            )

        assert isinstance(result, MODEL)
        assert result.bank_account_verification is bank_account_verification
        assert result.ownership_result == OwnershipResult.PENDING
        assert result.determined_at is None
        assert result.ownership_type == OwnershipType.JOINT_OWNER
        assert result.ownership_percentage == 40
        assert result.evidence_type == EvidenceType.BANK_STATEMENT
        assert result.evidence_reference == "evidence-123"
        assert result.evidence_metadata == {"source": "secure-storage"}
        full_clean.assert_called_once()
        save.assert_called_once()

    def test_create_rejects_missing_bank_account_verification(self):
        with pytest.raises(ValidationError) as exc:
            Service.create(bank_account_verification=None)

        assert "bank_account_verification" in exc.value.message_dict

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_create_rejects_duplicate_assessment(
        self,
        get_existing,
        bank_account_verification,
    ):
        get_existing.return_value = MagicMock(spec=MODEL)

        with pytest.raises(ValidationError) as exc:
            Service.create(
                bank_account_verification=bank_account_verification,
            )

        assert "bank_account_verification" in exc.value.message_dict

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_create_rejects_fields_outside_creation_allowlist(
        self,
        get_existing,
        bank_account_verification,
    ):
        with pytest.raises(ValidationError) as exc:
            Service.create(
                bank_account_verification=bank_account_verification,
                ownership_result=OwnershipResult.CONFIRMED,
            )

        assert "ownership_result" in exc.value.message_dict
        get_existing.assert_not_called()

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_create_does_not_save_when_model_validation_fails(
        self,
        get_existing,
        bank_account_verification,
    ):
        get_existing.return_value = None

        with (
            patch.object(
                MODEL,
                "full_clean",
                side_effect=ValidationError({"ownership_percentage": "Invalid."}),
            ),
            patch.object(MODEL, "save") as save,
        ):
            with pytest.raises(ValidationError):
                Service.create(
                    bank_account_verification=bank_account_verification,
                    ownership_percentage=150,
                )

        save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceGetOrCreate:
    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_get_or_create_returns_existing_assessment(
        self,
        get_existing,
        bank_account_verification,
    ):
        existing = MagicMock(spec=MODEL)
        get_existing.return_value = existing

        result, created = Service.get_or_create(
            bank_account_verification=bank_account_verification,
            defaults={"ownership_type": OwnershipType.JOINT_OWNER},
        )

        assert result is existing
        assert created is False
        get_existing.assert_called_once_with(
            bank_account_verification.pk,
            select_related=False,
        )

    @patch.object(Service, "create")
    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_get_or_create_creates_when_no_assessment_exists(
        self,
        get_existing,
        create,
        bank_account_verification,
    ):
        get_existing.return_value = None
        created_assessment = MagicMock(spec=MODEL)
        create.return_value = created_assessment

        result, was_created = Service.get_or_create(
            bank_account_verification=bank_account_verification,
            defaults={
                "ownership_type": OwnershipType.BENEFICIAL_OWNER,
                "ownership_percentage": 25,
            },
        )

        assert result is created_assessment
        assert was_created is True
        create.assert_called_once_with(
            bank_account_verification=bank_account_verification,
            ownership_type=OwnershipType.BENEFICIAL_OWNER,
            ownership_percentage=25,
        )

    def test_get_or_create_rejects_missing_bank_verification(self):
        with pytest.raises(ValidationError) as exc:
            Service.get_or_create(bank_account_verification=None)

        assert "bank_account_verification" in exc.value.message_dict

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_get_or_create_rejects_invalid_defaults(
        self,
        get_existing,
        bank_account_verification,
    ):
        with pytest.raises(ValidationError) as exc:
            Service.get_or_create(
                bank_account_verification=bank_account_verification,
                defaults={"ownership_result": OwnershipResult.CONFIRMED},
            )

        assert "ownership_result" in exc.value.message_dict
        get_existing.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceUpdate:
    def test_update_changes_permitted_pending_fields(
        self,
        locked_assessment,
    ):
        result = Service.update(
            locked_assessment,
            ownership_type=OwnershipType.JOINT_OWNER,
            ownership_percentage=35,
            evidence_type=EvidenceType.BANK_STATEMENT,
            evidence_reference="evidence-456",
            evidence_metadata={"source": "secure-storage"},
            valid_until=timezone.now() + timedelta(days=30),
        )

        assert result is locked_assessment
        assert locked_assessment.ownership_type == OwnershipType.JOINT_OWNER
        assert locked_assessment.ownership_percentage == 35
        assert locked_assessment.evidence_type == EvidenceType.BANK_STATEMENT
        assert locked_assessment.evidence_reference == "evidence-456"
        assert locked_assessment.evidence_metadata == {
            "source": "secure-storage"
        }
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_update_rejects_unsupported_fields(self, locked_assessment):
        with pytest.raises(ValidationError) as exc:
            Service.update(
                locked_assessment,
                ownership_result=OwnershipResult.CONFIRMED,
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.full_clean.assert_not_called()
        locked_assessment.save.assert_not_called()

    def test_update_rejects_final_assessment(self, locked_assessment):
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED

        with pytest.raises(ValidationError) as exc:
            Service.update(
                locked_assessment,
                ownership_type=OwnershipType.JOINT_OWNER,
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_update_propagates_model_validation_errors(self, locked_assessment):
        locked_assessment.full_clean.side_effect = ValidationError(
            {"ownership_percentage": "Ownership percentage must be valid."}
        )

        with pytest.raises(ValidationError):
            Service.update(
                locked_assessment,
                ownership_percentage=150,
            )

        locked_assessment.save.assert_not_called()

    def test_update_with_no_changes_still_validates_and_saves(
        self,
        locked_assessment,
    ):
        result = Service.update(locked_assessment)

        assert result is locked_assessment
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceRecordEvidence:
    def test_record_evidence_updates_pending_assessment(self, locked_assessment):
        result = Service.record_evidence(
            locked_assessment,
            evidence_type=EvidenceType.OWNERSHIP_DOCUMENT,
            evidence_reference="secure-evidence-789",
            evidence_metadata={"review": "manual"},
        )

        assert result is locked_assessment
        assert locked_assessment.evidence_type == EvidenceType.OWNERSHIP_DOCUMENT
        assert locked_assessment.evidence_reference == "secure-evidence-789"
        assert locked_assessment.evidence_metadata == {"review": "manual"}
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_record_evidence_defaults_metadata_to_empty_dictionary(
        self,
        locked_assessment,
    ):
        Service.record_evidence(
            locked_assessment,
            evidence_type=EvidenceType.MANUAL_REVIEW,
            evidence_reference="review-123",
        )

        assert locked_assessment.evidence_metadata == {}

    def test_record_evidence_normalizes_missing_reference(
        self,
        locked_assessment,
    ):
        Service.record_evidence(
            locked_assessment,
            evidence_type=EvidenceType.OTHER,
            evidence_reference=None,
        )

        assert locked_assessment.evidence_reference == ""

    def test_record_evidence_rejects_final_assessment(self, locked_assessment):
        locked_assessment.ownership_result = OwnershipResult.NOT_CONFIRMED

        with pytest.raises(ValidationError) as exc:
            Service.record_evidence(
                locked_assessment,
                evidence_type=EvidenceType.BANK_STATEMENT,
                evidence_reference="evidence-123",
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_record_evidence_propagates_invalid_metadata(
        self,
        locked_assessment,
    ):
        locked_assessment.full_clean.side_effect = ValidationError(
            {"evidence_metadata": "Evidence metadata must be a dictionary."}
        )

        with pytest.raises(ValidationError):
            Service.record_evidence(
                locked_assessment,
                evidence_type=EvidenceType.OTHER,
                evidence_reference="evidence-123",
                evidence_metadata=["invalid"],
            )

        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceDetermine:
    @pytest.mark.parametrize(
        "result",
        [
            OwnershipResult.CONFIRMED,
            OwnershipResult.NOT_CONFIRMED,
            OwnershipResult.INCONCLUSIVE,
            OwnershipResult.NOT_REQUIRED,
        ],
    )
    def test_determine_accepts_each_final_result(
        self,
        locked_assessment,
        result,
    ):
        determined_at = timezone.now()
        valid_until = determined_at + timedelta(days=90)

        with patch.object(Service, "_lock_assessment", return_value=locked_assessment):
            if result == OwnershipResult.CONFIRMED:
                locked_assessment.full_clean.side_effect = None
            result_instance = Service.determine(
                locked_assessment,
                result=result,
                determination_reason="Reviewed ownership evidence.",
                determined_at=determined_at,
                valid_until=valid_until,
            )

        assert result_instance is locked_assessment
        assert locked_assessment.ownership_result == result
        assert locked_assessment.determination_reason == (
            "Reviewed ownership evidence."
        )
        assert locked_assessment.determined_at == determined_at
        assert locked_assessment.valid_until == valid_until
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_determine_defaults_determination_time_to_now(
        self,
        locked_assessment,
    ):
        before = timezone.now()

        Service.determine(
            locked_assessment,
            result=OwnershipResult.INCONCLUSIVE,
        )

        after = timezone.now()
        assert before <= locked_assessment.determined_at <= after

    def test_determine_rejects_pending_result(self, locked_assessment):
        with pytest.raises(ValidationError) as exc:
            Service.determine(
                locked_assessment,
                result=OwnershipResult.PENDING,
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_determine_rejects_unknown_result(self, locked_assessment):
        with pytest.raises(ValidationError) as exc:
            Service.determine(
                locked_assessment,
                result="UNKNOWN",
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_determine_rejects_already_final_assessment(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.INCONCLUSIVE

        with pytest.raises(ValidationError) as exc:
            Service.determine(
                locked_assessment,
                result=OwnershipResult.NOT_REQUIRED,
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_determine_propagates_model_validation_error(
        self,
        locked_assessment,
    ):
        locked_assessment.full_clean.side_effect = ValidationError(
            {"determined_at": "A determination timestamp is required."}
        )

        with pytest.raises(ValidationError):
            Service.determine(
                locked_assessment,
                result=OwnershipResult.NOT_REQUIRED,
            )

        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceConfirm:
    def test_confirm_sets_confirmed_result_and_evidence(
        self,
        locked_assessment,
    ):
        determined_at = timezone.now()

        with patch(
            "core.finance.payment_methods.services.bank_account_methods."
            "bank_account_ownership_verification_service.timezone.now",
            return_value=determined_at,
        ):
            result = Service.confirm(
                locked_assessment,
                evidence_reference="ownership-evidence-123",
                evidence_type=EvidenceType.BANK_CONFIRMATION,
                evidence_metadata={"source": "bank"},
                ownership_percentage=60,
                valid_until=determined_at + timedelta(days=180),
                determination_reason="Ownership verified.",
            )

        assert result is locked_assessment
        assert locked_assessment.ownership_result == OwnershipResult.CONFIRMED
        assert locked_assessment.evidence_reference == "ownership-evidence-123"
        assert locked_assessment.evidence_type == EvidenceType.BANK_CONFIRMATION
        assert locked_assessment.evidence_metadata == {"source": "bank"}
        assert locked_assessment.ownership_percentage == 60
        assert locked_assessment.determined_at == determined_at
        assert locked_assessment.valid_until == determined_at + timedelta(days=180)
        assert locked_assessment.determination_reason == "Ownership verified."
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_confirm_preserves_optional_existing_evidence_fields(
        self,
        locked_assessment,
    ):
        locked_assessment.evidence_type = EvidenceType.BANK_STATEMENT
        locked_assessment.evidence_metadata = {"existing": True}
        locked_assessment.ownership_percentage = 25

        Service.confirm(
            locked_assessment,
            evidence_reference="confirmed-evidence",
        )

        assert locked_assessment.evidence_type == EvidenceType.BANK_STATEMENT
        assert locked_assessment.evidence_metadata == {"existing": True}
        assert locked_assessment.ownership_percentage == 25

    def test_confirm_rejects_empty_evidence_reference(
        self,
        locked_assessment,
    ):
        locked_assessment.full_clean.side_effect = ValidationError(
            {"evidence_reference": "An evidence reference is required."}
        )

        with pytest.raises(ValidationError):
            Service.confirm(
                locked_assessment,
                evidence_reference="",
            )

        locked_assessment.save.assert_not_called()

    def test_confirm_rejects_final_assessment(self, locked_assessment):
        locked_assessment.ownership_result = OwnershipResult.NOT_REQUIRED

        with pytest.raises(ValidationError) as exc:
            Service.confirm(
                locked_assessment,
                evidence_reference="evidence-123",
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_confirm_propagates_failed_bank_verification_validation(
        self,
        locked_assessment,
    ):
        locked_assessment.full_clean.side_effect = ValidationError(
            {
                "ownership_result": (
                    "Ownership cannot be confirmed until bank verification succeeds."
                )
            }
        )

        with pytest.raises(ValidationError):
            Service.confirm(
                locked_assessment,
                evidence_reference="evidence-123",
            )

        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceReject:
    def test_reject_records_not_confirmed_result(self, locked_assessment):
        determined_at = timezone.now()

        result = Service.reject(
            locked_assessment,
            determination_reason="Ownership could not be established.",
            evidence_reference="review-evidence-123",
            evidence_type=EvidenceType.MANUAL_REVIEW,
            evidence_metadata={"reviewed": True},
            determined_at=determined_at,
        )

        assert result is locked_assessment
        assert locked_assessment.ownership_result == OwnershipResult.NOT_CONFIRMED
        assert locked_assessment.determination_reason == (
            "Ownership could not be established."
        )
        assert locked_assessment.evidence_reference == "review-evidence-123"
        assert locked_assessment.evidence_type == EvidenceType.MANUAL_REVIEW
        assert locked_assessment.evidence_metadata == {"reviewed": True}
        assert locked_assessment.determined_at == determined_at
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_reject_requires_determination_reason(self, locked_assessment):
        locked_assessment.full_clean.side_effect = ValidationError(
            {
                "determination_reason": (
                    "A determination reason is required when ownership is not confirmed."
                )
            }
        )

        with pytest.raises(ValidationError):
            Service.reject(
                locked_assessment,
                determination_reason="",
            )

        locked_assessment.save.assert_not_called()

    def test_reject_preserves_optional_evidence_when_not_supplied(
        self,
        locked_assessment,
    ):
        locked_assessment.evidence_reference = "existing-evidence"
        locked_assessment.evidence_type = EvidenceType.BANK_STATEMENT
        locked_assessment.evidence_metadata = {"existing": True}

        Service.reject(
            locked_assessment,
            determination_reason="Claim not established.",
        )

        assert locked_assessment.evidence_reference == "existing-evidence"
        assert locked_assessment.evidence_type == EvidenceType.BANK_STATEMENT
        assert locked_assessment.evidence_metadata == {"existing": True}

    def test_reject_defaults_determination_time_to_now(self, locked_assessment):
        before = timezone.now()

        Service.reject(
            locked_assessment,
            determination_reason="Claim not established.",
        )

        after = timezone.now()
        assert before <= locked_assessment.determined_at <= after

    def test_reject_rejects_final_assessment(self, locked_assessment):
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED

        with pytest.raises(ValidationError) as exc:
            Service.reject(
                locked_assessment,
                determination_reason="Rejected.",
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceMarkInconclusive:
    def test_mark_inconclusive_records_result(self, locked_assessment):
        determined_at = timezone.now()

        result = Service.mark_inconclusive(
            locked_assessment,
            determination_reason="Available evidence was insufficient.",
            evidence_reference="inconclusive-evidence",
            evidence_type=EvidenceType.THIRD_PARTY_CONFIRMATION,
            evidence_metadata={"review": "manual"},
            determined_at=determined_at,
        )

        assert result is locked_assessment
        assert locked_assessment.ownership_result == OwnershipResult.INCONCLUSIVE
        assert locked_assessment.determination_reason == (
            "Available evidence was insufficient."
        )
        assert locked_assessment.evidence_reference == "inconclusive-evidence"
        assert locked_assessment.evidence_type == (
            EvidenceType.THIRD_PARTY_CONFIRMATION
        )
        assert locked_assessment.evidence_metadata == {"review": "manual"}
        assert locked_assessment.determined_at == determined_at
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_mark_inconclusive_preserves_existing_evidence(
        self,
        locked_assessment,
    ):
        locked_assessment.evidence_reference = "existing-reference"
        locked_assessment.evidence_type = EvidenceType.BANK_STATEMENT
        locked_assessment.evidence_metadata = {"existing": True}

        Service.mark_inconclusive(
            locked_assessment,
            determination_reason="Insufficient evidence.",
        )

        assert locked_assessment.evidence_reference == "existing-reference"
        assert locked_assessment.evidence_type == EvidenceType.BANK_STATEMENT
        assert locked_assessment.evidence_metadata == {"existing": True}

    def test_mark_inconclusive_defaults_determination_time(
        self,
        locked_assessment,
    ):
        before = timezone.now()

        Service.mark_inconclusive(
            locked_assessment,
            determination_reason="Insufficient evidence.",
        )

        after = timezone.now()
        assert before <= locked_assessment.determined_at <= after

    def test_mark_inconclusive_rejects_final_assessment(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.NOT_CONFIRMED

        with pytest.raises(ValidationError) as exc:
            Service.mark_inconclusive(
                locked_assessment,
                determination_reason="Insufficient evidence.",
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceMarkNotRequired:
    def test_mark_not_required_records_result(self, locked_assessment):
        determined_at = timezone.now()

        result = Service.mark_not_required(
            locked_assessment,
            determination_reason="Ownership assessment is not applicable.",
            determined_at=determined_at,
        )

        assert result is locked_assessment
        assert locked_assessment.ownership_result == OwnershipResult.NOT_REQUIRED
        assert locked_assessment.determination_reason == (
            "Ownership assessment is not applicable."
        )
        assert locked_assessment.determined_at == determined_at
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_mark_not_required_defaults_determination_time(
        self,
        locked_assessment,
    ):
        before = timezone.now()

        Service.mark_not_required(locked_assessment)

        after = timezone.now()
        assert before <= locked_assessment.determined_at <= after

    def test_mark_not_required_rejects_final_assessment(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.INCONCLUSIVE

        with pytest.raises(ValidationError) as exc:
            Service.mark_not_required(locked_assessment)

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceValidity:
    def test_extend_validity_updates_confirmed_assessment(
        self,
        locked_assessment,
    ):
        existing_validity = timezone.now() + timedelta(days=10)
        new_validity = existing_validity + timedelta(days=30)
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.valid_until = existing_validity

        result = Service.extend_validity(
            locked_assessment,
            valid_until=new_validity,
        )

        assert result is locked_assessment
        assert locked_assessment.valid_until == new_validity
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_extend_validity_rejects_non_confirmed_assessment(
        self,
        locked_assessment,
    ):
        with pytest.raises(ValidationError) as exc:
            Service.extend_validity(
                locked_assessment,
                valid_until=timezone.now() + timedelta(days=30),
            )

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_extend_validity_requires_later_date_when_existing_expiry_exists(
        self,
        locked_assessment,
    ):
        existing_validity = timezone.now() + timedelta(days=30)
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.valid_until = existing_validity

        with pytest.raises(ValidationError) as exc:
            Service.extend_validity(
                locked_assessment,
                valid_until=existing_validity,
            )

        assert "valid_until" in exc.value.message_dict
        locked_assessment.save.assert_not_called()

    def test_extend_validity_rejects_earlier_date(
        self,
        locked_assessment,
    ):
        existing_validity = timezone.now() + timedelta(days=30)
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.valid_until = existing_validity

        with pytest.raises(ValidationError):
            Service.extend_validity(
                locked_assessment,
                valid_until=existing_validity - timedelta(days=1),
            )

        locked_assessment.save.assert_not_called()

    def test_extend_validity_allows_setting_expiry_when_none_exists(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.valid_until = None
        new_validity = timezone.now() + timedelta(days=30)

        Service.extend_validity(
            locked_assessment,
            valid_until=new_validity,
        )

        assert locked_assessment.valid_until == new_validity
        locked_assessment.save.assert_called_once()

    def test_extend_validity_propagates_model_validation_error(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.full_clean.side_effect = ValidationError(
            {"valid_until": "Validity cannot precede determination."}
        )

        with pytest.raises(ValidationError):
            Service.extend_validity(
                locked_assessment,
                valid_until=timezone.now() - timedelta(days=1),
            )

        locked_assessment.save.assert_not_called()

    def test_clear_validity_removes_expiry_from_confirmed_assessment(
        self,
        locked_assessment,
    ):
        locked_assessment.ownership_result = OwnershipResult.CONFIRMED
        locked_assessment.valid_until = timezone.now() + timedelta(days=30)

        result = Service.clear_validity(locked_assessment)

        assert result is locked_assessment
        assert locked_assessment.valid_until is None
        locked_assessment.full_clean.assert_called_once()
        locked_assessment.save.assert_called_once()

    def test_clear_validity_rejects_non_confirmed_assessment(
        self,
        locked_assessment,
    ):
        with pytest.raises(ValidationError) as exc:
            Service.clear_validity(locked_assessment)

        assert "ownership_result" in exc.value.message_dict
        locked_assessment.save.assert_not_called()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceDelete:
    @patch.object(MODEL, "delete")
    def test_delete_deletes_only_the_assessment(
        self,
        model_delete,
        assessment,
    ):
        with patch.object(Service, "_lock_assessment", return_value=assessment):
            Service.delete(assessment)

        model_delete.assert_called_once_with()

    def test_delete_locks_assessment_before_deleting(self, assessment):
        with (
            patch.object(
                Service,
                "_lock_assessment",
                return_value=assessment,
            ) as lock,
            patch.object(assessment, "delete") as delete,
        ):
            Service.delete("assessment-id")

        lock.assert_called_once_with("assessment-id")
        delete.assert_called_once_with()


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceRetrieval:
    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_id"
    )
    def test_get_by_id_delegates_to_selector(self, selector):
        expected = MagicMock(spec=MODEL)
        selector.return_value = expected

        result = Service.get_by_id("assessment-id", select_related=False)

        assert result is expected
        selector.assert_called_once_with(
            "assessment-id",
            select_related=False,
        )

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_id"
    )
    def test_get_by_id_returns_none_when_not_found(self, selector):
        selector.return_value = None

        result = Service.get_by_id("missing-id")

        assert result is None

    @patch.object(Service, "get_by_id")
    def test_get_required_returns_assessment(self, get_by_id):
        expected = MagicMock(spec=MODEL)
        get_by_id.return_value = expected

        result = Service.get_required("assessment-id")

        assert result is expected
        get_by_id.assert_called_once_with(
            "assessment-id",
            select_related=True,
        )

    @patch.object(Service, "get_by_id", return_value=None)
    def test_get_required_raises_does_not_exist(self, get_by_id):
        with pytest.raises(MODEL.DoesNotExist):
            Service.get_required("missing-id")

        get_by_id.assert_called_once_with(
            "missing-id",
            select_related=True,
        )

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_by_bank_account_verification"
    )
    def test_get_by_bank_account_verification_delegates_to_selector(
        self,
        selector,
    ):
        expected = MagicMock(spec=MODEL)
        selector.return_value = expected

        result = Service.get_by_bank_account_verification(
            "bank-verification-id",
            select_related=False,
        )

        assert result is expected
        selector.assert_called_once_with(
            "bank-verification-id",
            select_related=False,
        )

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "get_bank_account_ownership_verification_queryset"
    )
    def test_get_queryset_delegates_filters_to_selector(self, selector):
        expected = MagicMock()
        selector.return_value = expected

        result = Service.get_queryset(
            ownership_result=OwnershipResult.PENDING,
            ownership_type=OwnershipType.JOINT_OWNER,
        )

        assert result is expected
        selector.assert_called_once_with(
            ownership_result=OwnershipResult.PENDING,
            ownership_type=OwnershipType.JOINT_OWNER,
        )

    @patch.object(Service, "get_queryset")
    def test_list_returns_lazy_queryset(self, get_queryset):
        expected = MagicMock()
        get_queryset.return_value = expected

        result = Service.list(is_pending=True)

        assert result is expected
        get_queryset.assert_called_once_with(is_pending=True)

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "count_bank_account_ownership_verifications"
    )
    def test_count_delegates_filters_to_selector(self, selector):
        selector.return_value = 7

        result = Service.count(is_final=True)

        assert result == 7
        selector.assert_called_once_with(is_final=True)

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "bank_account_ownership_verification_exists"
    )
    def test_exists_returns_true_when_matching_record_exists(self, selector):
        selector.return_value = True

        result = Service.exists(ownership_result=OwnershipResult.CONFIRMED)

        assert result is True
        selector.assert_called_once_with(
            ownership_result=OwnershipResult.CONFIRMED
        )

    @patch(
        "core.finance.payment_methods.services.bank_account_methods."
        "bank_account_ownership_verification_service."
        "bank_account_ownership_verification_exists"
    )
    def test_exists_returns_false_when_no_matching_record_exists(self, selector):
        selector.return_value = False

        result = Service.exists(ownership_result=OwnershipResult.PENDING)

        assert result is False
        selector.assert_called_once_with(
            ownership_result=OwnershipResult.PENDING
        )


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceLocking:
    def test_lock_assessment_accepts_model_instance(self, assessment):
        assessment.pk = "assessment-id"
        expected = MagicMock(spec=MODEL)

        with patch.object(MODEL.objects, "select_for_update") as select_for_update:
            select_for_update.return_value.select_related.return_value.get.return_value = (
                expected
            )

            result = Service._lock_assessment(assessment)

        assert result is expected
        select_for_update.assert_called_once_with()
        select_for_update.return_value.select_related.assert_called_once_with(
            "bank_account_verification"
        )
        select_for_update.return_value.select_related.return_value.get.assert_called_once_with(
            pk="assessment-id"
        )

    def test_lock_assessment_accepts_primary_key(self):
        expected = MagicMock(spec=MODEL)

        with patch.object(MODEL.objects, "select_for_update") as select_for_update:
            select_for_update.return_value.select_related.return_value.get.return_value = (
                expected
            )

            result = Service._lock_assessment("assessment-id")

        assert result is expected
        select_for_update.return_value.select_related.return_value.get.assert_called_once_with(
            pk="assessment-id"
        )

    def test_lock_assessment_raises_when_record_does_not_exist(self):
        with patch.object(MODEL.objects, "select_for_update") as select_for_update:
            select_for_update.return_value.select_related.return_value.get.side_effect = (
                MODEL.DoesNotExist
            )

            with pytest.raises(MODEL.DoesNotExist) as exc:
                Service._lock_assessment("missing-id")

        assert str(exc.value) == (
            "Bank account ownership verification does not exist."
        )


class TestBankAccountOwnershipVerificationServiceAllowedFields:
    def test_validate_allowed_fields_accepts_creation_fields(self):
        data = {
            "ownership_type": OwnershipType.JOINT_OWNER,
            "ownership_percentage": 50,
            "evidence_type": EvidenceType.BANK_STATEMENT,
            "evidence_reference": "evidence-reference",
            "evidence_metadata": {"source": "secure-storage"},
        }

        Service._validate_allowed_fields(data, Service.CREATE_FIELDS)

    def test_validate_allowed_fields_accepts_update_fields(self):
        data = {
            "ownership_type": OwnershipType.BENEFICIAL_OWNER,
            "ownership_percentage": 75,
            "evidence_type": EvidenceType.OWNERSHIP_DOCUMENT,
            "evidence_reference": "ownership-reference",
            "evidence_metadata": {"reviewed": True},
            "valid_until": timezone.now() + timedelta(days=30),
        }

        Service._validate_allowed_fields(data, Service.UPDATE_FIELDS)

    def test_validate_allowed_fields_rejects_unrecognized_fields(self):
        data = {
            "ownership_type": OwnershipType.ACCOUNT_HOLDER,
            "ownership_result": OwnershipResult.CONFIRMED,
            "determined_at": timezone.now(),
        }

        with pytest.raises(ValidationError) as exc:
            Service._validate_allowed_fields(data, Service.CREATE_FIELDS)

        assert set(exc.value.message_dict) == {
            "ownership_result",
            "determined_at",
        }

    def test_validate_allowed_fields_rejects_fields_in_sorted_order(self):
        data = {
            "z_field": "value",
            "a_field": "value",
        }

        with pytest.raises(ValidationError) as exc:
            Service._validate_allowed_fields(data, set())

        assert list(exc.value.message_dict) == ["a_field", "z_field"]

    def test_creation_and_update_allowlists_are_distinct(self):
        assert "valid_until" not in Service.CREATE_FIELDS
        assert "valid_until" in Service.UPDATE_FIELDS

        protected_fields = {
            "ownership_result",
            "determined_at",
            "determination_reason",
            "bank_account_verification",
            "created_at",
            "updated_at",
        }

        assert Service.CREATE_FIELDS.isdisjoint(protected_fields)
        assert Service.UPDATE_FIELDS.isdisjoint(protected_fields)


@pytest.mark.django_db
class TestBankAccountOwnershipVerificationServiceTransactions:
    def test_mutating_operations_are_atomic(self):
        mutating_methods = (
            "create",
            "get_or_create",
            "update",
            "record_evidence",
            "determine",
            "confirm",
            "reject",
            "mark_inconclusive",
            "mark_not_required",
            "extend_validity",
            "clear_validity",
            "delete",
        )

        for method_name in mutating_methods:
            method = getattr(Service, method_name)
            assert hasattr(method, "atomic")