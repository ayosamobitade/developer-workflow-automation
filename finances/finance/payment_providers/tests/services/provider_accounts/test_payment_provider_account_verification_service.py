from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)
from core.finance.payment_providers.services.provider_accounts.payment_provider_account_verification_service import (
    TERMINAL_STATUSES,
    add_payment_provider_account_verification_evidence,
    approve_payment_provider_account_verification,
    cancel_payment_provider_account_verification,
    create_payment_provider_account_verification,
    delete_payment_provider_account_verification,
    expire_payment_provider_account_verification,
    fail_payment_provider_account_verification,
    get_latest_payment_provider_account_verification_for_service,
    get_payment_provider_account_verification_service_record,
    get_payment_provider_account_verification_service_record_or_raise,
    list_payment_provider_account_verifications,
    reject_payment_provider_account_verification,
    request_additional_payment_provider_account_verification_information,
    start_payment_provider_account_verification,
    update_payment_provider_account_verification_details,
    update_payment_provider_account_verification_metadata,
    update_payment_provider_account_verification_result,
)
from tests.factories.payment_provider_account_verification_factory import (
    PaymentProviderAccountVerificationFactory,
)


Verification = PaymentProviderAccountVerification

pytestmark = pytest.mark.django_db


@pytest.fixture
def account():
    return PaymentProviderAccountVerificationFactory().payment_provider_account


@pytest.fixture
def other_account():
    return PaymentProviderAccountVerificationFactory().payment_provider_account


def create_verification(account, **kwargs):
    defaults = {
        "payment_provider_account": account,
        "verification_type": Verification.VerificationType.BUSINESS,
        "status": Verification.Status.PENDING,
        "requested_at": timezone.now() - timedelta(minutes=10),
    }
    defaults.update(kwargs)
    return PaymentProviderAccountVerificationFactory(**defaults)


def create_service_verification(account, **kwargs):
    defaults = {
        "payment_provider_account": account,
        "verification_type": Verification.VerificationType.BUSINESS,
    }
    defaults.update(kwargs)
    return create_payment_provider_account_verification(**defaults)


class TestCreatePaymentProviderAccountVerification:
    def test_creates_pending_verification_with_required_fields(self, account):
        verification = create_service_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert verification.pk is not None
        assert verification.payment_provider_account == account
        assert verification.verification_type == Verification.VerificationType.IDENTITY
        assert verification.status == Verification.Status.PENDING
        assert verification.verification_method == (
            Verification.VerificationMethod.PROVIDER_API
        )
        assert verification.initiated_by == Verification.InitiatedBy.SYSTEM
        assert verification.requested_at is not None
        assert verification.completed_at is None
        assert verification.started_at is None

    def test_uses_supplied_optional_fields(self, account):
        requested_at = timezone.now() - timedelta(minutes=5)
        expires_at = timezone.now() + timedelta(days=30)

        verification = create_service_verification(
            account,
            verification_type=Verification.VerificationType.BANK_ACCOUNT,
            verification_method=Verification.VerificationMethod.MICRO_DEPOSIT,
            initiated_by=Verification.InitiatedBy.USER,
            external_reference=" external-123 ",
            provider_reference=" provider-456 ",
            title=" Bank account verification ",
            description=" Verify the settlement account ",
            evidence_reference=" secure://evidence/primary ",
            evidence_references=["secure://evidence/one"],
            result={"provider_status": "received"},
            metadata={"source": "dashboard"},
            requested_at=requested_at,
            expires_at=expires_at,
        )

        assert verification.verification_method == (
            Verification.VerificationMethod.MICRO_DEPOSIT
        )
        assert verification.initiated_by == Verification.InitiatedBy.USER
        assert verification.external_reference == "external-123"
        assert verification.provider_reference == "provider-456"
        assert verification.title == "Bank account verification"
        assert verification.description == "Verify the settlement account"
        assert verification.evidence_reference == "secure://evidence/primary"
        assert verification.evidence_references == ["secure://evidence/one"]
        assert verification.result == {"provider_status": "received"}
        assert verification.metadata == {"source": "dashboard"}
        assert verification.requested_at == requested_at
        assert verification.expires_at == expires_at

    def test_uses_empty_json_defaults_when_values_are_omitted(self, account):
        verification = create_service_verification(account)

        assert verification.evidence_references == []
        assert verification.result == {}
        assert verification.metadata == {}

    def test_creates_a_separate_record_for_each_attempt(self, account):
        first = create_service_verification(account)
        second = create_service_verification(account)

        assert first.pk != second.pk
        assert account.verifications.count() == 2

    @pytest.mark.parametrize(
        "field,value",
        [
            ("verification_type", "invalid_type"),
            ("verification_method", "invalid_method"),
            ("initiated_by", "invalid_initiator"),
        ],
    )
    def test_rejects_invalid_choice_values(self, account, field, value):
        with pytest.raises(ValidationError):
            create_service_verification(
                account,
                **{
                    "verification_type": Verification.VerificationType.BUSINESS,
                    field: value,
                },
            )

    def test_rejects_non_dictionary_result(self, account):
        with pytest.raises(ValidationError):
            create_service_verification(account, result=["invalid"])

    def test_rejects_non_dictionary_metadata(self, account):
        with pytest.raises(ValidationError):
            create_service_verification(account, metadata=["invalid"])

    def test_rejects_non_list_evidence_references(self, account):
        with pytest.raises(ValidationError):
            create_service_verification(account, evidence_references={"invalid": True})


class TestStartPaymentProviderAccountVerification:
    def test_starts_pending_verification_using_instance(self, account):
        verification = create_verification(account)
        started_at = timezone.now()

        result = start_payment_provider_account_verification(
            verification,
            started_at=started_at,
        )

        verification.refresh_from_db()
        assert result.pk == verification.pk
        assert verification.status == Verification.Status.IN_PROGRESS
        assert verification.started_at == started_at
        assert verification.completed_at is None

    def test_starts_pending_verification_using_uuid(self, account):
        verification = create_verification(account)

        result = start_payment_provider_account_verification(verification.pk)

        assert result.status == Verification.Status.IN_PROGRESS

    def test_starts_verification_scoped_to_account(self, account):
        verification = create_verification(account)

        result = start_payment_provider_account_verification(
            verification.pk,
            account=account,
        )

        assert result.status == Verification.Status.IN_PROGRESS

    def test_resets_previous_information_and_failure_details(self, account):
        verification = create_verification(
            account,
            information_requested="Submit updated documents",
        )
        verification = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Submit updated documents",
        )

        result = start_payment_provider_account_verification(verification)

        assert result.status == Verification.Status.IN_PROGRESS
        assert result.information_requested == ""
        assert result.rejection_reason == ""
        assert result.failure_reason == ""

    def test_updates_provider_references_and_merges_metadata(self, account):
        verification = create_verification(
            account,
            metadata={"existing": "value"},
        )

        result = start_payment_provider_account_verification(
            verification,
            provider_reference="provider-ref",
            external_reference="external-ref",
            metadata={"started_by": "provider"},
        )

        assert result.provider_reference == "provider-ref"
        assert result.external_reference == "external-ref"
        assert result.metadata == {
            "existing": "value",
            "started_by": "provider",
        }

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            start_payment_provider_account_verification(
                verification,
                metadata=["invalid"],
            )

    def test_rejects_expired_verification(self, account):
        verification = create_verification(
            account,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError):
            start_payment_provider_account_verification(verification)

    def test_rejects_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            start_payment_provider_account_verification(verification)

    def test_rejects_verification_outside_supplied_account(self, account, other_account):
        verification = create_verification(account)

        with pytest.raises(Verification.DoesNotExist):
            start_payment_provider_account_verification(
                verification,
                account=other_account,
            )


class TestRequestAdditionalVerificationInformation:
    def test_moves_pending_verification_to_requires_information(self, account):
        verification = create_verification(account)

        result = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Upload a recent statement",
        )

        assert result.status == Verification.Status.REQUIRES_INFORMATION
        assert result.information_requested == "Upload a recent statement"
        assert result.completed_at is None

    def test_moves_in_progress_verification_to_requires_information(self, account):
        verification = create_verification(account)
        verification = start_payment_provider_account_verification(verification)

        result = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Confirm the business address",
        )

        assert result.status == Verification.Status.REQUIRES_INFORMATION
        assert result.information_requested == "Confirm the business address"

    def test_strips_information_requested_text(self, account):
        verification = create_verification(account)

        result = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="  Provide proof of address  ",
        )

        assert result.information_requested == "Provide proof of address"

    def test_merges_result_data(self, account):
        verification = create_verification(
            account,
            result={"provider_code": "pending"},
        )

        result = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Upload a document",
            result={"review_note": "Document is unclear"},
        )

        assert result.result == {
            "provider_code": "pending",
            "review_note": "Document is unclear",
        }

    def test_rejects_blank_information_request(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            request_additional_payment_provider_account_verification_information(
                verification,
                information_requested="   ",
            )

    def test_rejects_non_dictionary_result(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            request_additional_payment_provider_account_verification_information(
                verification,
                information_requested="Upload a document",
                result=["invalid"],
            )

    def test_rejects_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            request_additional_payment_provider_account_verification_information(
                verification,
                information_requested="Upload a document",
            )


class TestApprovePaymentProviderAccountVerification:
    def test_approves_pending_verification(self, account):
        verification = create_verification(account)
        completed_at = timezone.now()

        result = approve_payment_provider_account_verification(
            verification,
            completed_at=completed_at,
        )

        assert result.status == Verification.Status.APPROVED
        assert result.completed_at == completed_at
        assert result.is_terminal
        assert result.is_approved

    def test_approves_in_progress_verification(self, account):
        verification = create_verification(account)
        verification = start_payment_provider_account_verification(verification)

        result = approve_payment_provider_account_verification(verification)

        assert result.status == Verification.Status.APPROVED

    def test_approves_verification_requiring_information(self, account):
        verification = create_verification(account)
        verification = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Submit a document",
        )

        result = approve_payment_provider_account_verification(verification)

        assert result.status == Verification.Status.APPROVED
        assert result.information_requested == ""

    def test_records_reviewer_and_merges_result_and_metadata(self, account):
        verification = create_verification(
            account,
            result={"initial": True},
            metadata={"source": "provider"},
            provider_reference="old-reference",
        )

        result = approve_payment_provider_account_verification(
            verification,
            result={"decision": "approved"},
            metadata={"reviewed": True},
            provider_reference="new-reference",
        )

        assert result.result == {"initial": True, "decision": "approved"}
        assert result.metadata == {"source": "provider", "reviewed": True}
        assert result.provider_reference == "new-reference"

    def test_clears_rejection_failure_and_information_details(self, account):
        verification = create_verification(account)
        verification = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Submit a document",
        )

        result = approve_payment_provider_account_verification(verification)

        assert result.rejection_reason == ""
        assert result.failure_reason == ""
        assert result.information_requested == ""

    def test_rejects_approval_after_expiration(self, account):
        verification = create_verification(
            account,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError):
            approve_payment_provider_account_verification(verification)

    def test_rejects_non_dictionary_result(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            approve_payment_provider_account_verification(
                verification,
                result=["invalid"],
            )

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            approve_payment_provider_account_verification(
                verification,
                metadata=["invalid"],
            )

    def test_rejects_already_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            approve_payment_provider_account_verification(verification)


class TestRejectPaymentProviderAccountVerification:
    def test_rejects_pending_verification(self, account):
        verification = create_verification(account)

        result = reject_payment_provider_account_verification(
            verification,
            rejection_reason="Business documents could not be verified.",
        )

        assert result.status == Verification.Status.REJECTED
        assert result.rejection_reason == (
            "Business documents could not be verified."
        )
        assert result.completed_at is not None

    def test_rejects_in_progress_verification(self, account):
        verification = create_verification(account)
        verification = start_payment_provider_account_verification(verification)

        result = reject_payment_provider_account_verification(
            verification,
            rejection_reason="The submitted details do not match.",
        )

        assert result.status == Verification.Status.REJECTED

    def test_strips_rejection_reason(self, account):
        verification = create_verification(account)

        result = reject_payment_provider_account_verification(
            verification,
            rejection_reason="  Invalid business registration  ",
        )

        assert result.rejection_reason == "Invalid business registration"

    def test_merges_result_data(self, account):
        verification = create_verification(
            account,
            result={"provider_code": "reviewed"},
        )

        result = reject_payment_provider_account_verification(
            verification,
            rejection_reason="Invalid document",
            result={"decision_code": "DOC_INVALID"},
        )

        assert result.result == {
            "provider_code": "reviewed",
            "decision_code": "DOC_INVALID",
        }

    def test_rejects_blank_rejection_reason(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            reject_payment_provider_account_verification(
                verification,
                rejection_reason="  ",
            )

    def test_rejects_non_dictionary_result(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            reject_payment_provider_account_verification(
                verification,
                rejection_reason="Invalid document",
                result=["invalid"],
            )

    def test_rejects_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            reject_payment_provider_account_verification(
                verification,
                rejection_reason="Another decision",
            )


class TestExpirePaymentProviderAccountVerification:
    def test_expires_verification_after_expiration_time(self, account):
        now = timezone.now()
        verification = create_verification(
            account,
            expires_at=now - timedelta(minutes=1),
        )

        result = expire_payment_provider_account_verification(
            verification,
            completed_at=now,
        )

        assert result.status == Verification.Status.EXPIRED
        assert result.completed_at == now
        assert result.is_terminal

    def test_expires_verification_when_completion_time_equals_expiration(self, account):
        expires_at = timezone.now() - timedelta(minutes=1)
        verification = create_verification(
            account,
            expires_at=expires_at,
        )

        result = expire_payment_provider_account_verification(
            verification,
            completed_at=expires_at,
        )

        assert result.status == Verification.Status.EXPIRED

    def test_rejects_expiration_when_expiration_is_missing(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            expire_payment_provider_account_verification(verification)

    def test_rejects_expiration_before_expiry_time(self, account):
        verification = create_verification(
            account,
            expires_at=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            expire_payment_provider_account_verification(verification)

    def test_rejects_expiring_terminal_verification(self, account):
        verification = create_verification(
            account,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        verification = approve_payment_provider_account_verification(
            create_verification(
                account,
                expires_at=timezone.now() + timedelta(days=1),
            )
        )

        with pytest.raises(ValidationError):
            expire_payment_provider_account_verification(verification)


class TestCancelPaymentProviderAccountVerification:
    def test_cancels_pending_verification(self, account):
        verification = create_verification(account)

        result = cancel_payment_provider_account_verification(verification)

        assert result.status == Verification.Status.CANCELLED
        assert result.completed_at is not None
        assert result.is_terminal

    def test_cancels_in_progress_verification(self, account):
        verification = create_verification(account)
        verification = start_payment_provider_account_verification(verification)

        result = cancel_payment_provider_account_verification(verification)

        assert result.status == Verification.Status.CANCELLED

    def test_clears_information_requested(self, account):
        verification = create_verification(account)
        verification = request_additional_payment_provider_account_verification_information(
            verification,
            information_requested="Upload a document",
        )

        result = cancel_payment_provider_account_verification(verification)

        assert result.information_requested == ""

    def test_merges_metadata(self, account):
        verification = create_verification(
            account,
            metadata={"origin": "provider"},
        )

        result = cancel_payment_provider_account_verification(
            verification,
            metadata={"cancelled_by": "operator"},
        )

        assert result.metadata == {
            "origin": "provider",
            "cancelled_by": "operator",
        }

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            cancel_payment_provider_account_verification(
                verification,
                metadata=["invalid"],
            )

    def test_rejects_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            cancel_payment_provider_account_verification(verification)


class TestFailPaymentProviderAccountVerification:
    def test_fails_pending_verification(self, account):
        verification = create_verification(account)

        result = fail_payment_provider_account_verification(
            verification,
            failure_reason="Provider service timed out.",
        )

        assert result.status == Verification.Status.FAILED
        assert result.failure_reason == "Provider service timed out."
        assert result.completed_at is not None
        assert result.is_terminal

    def test_fails_in_progress_verification(self, account):
        verification = create_verification(account)
        verification = start_payment_provider_account_verification(verification)

        result = fail_payment_provider_account_verification(
            verification,
            failure_reason="Provider connection failed.",
        )

        assert result.status == Verification.Status.FAILED

    def test_strips_failure_reason(self, account):
        verification = create_verification(account)

        result = fail_payment_provider_account_verification(
            verification,
            failure_reason="  Provider unavailable  ",
        )

        assert result.failure_reason == "Provider unavailable"

    def test_merges_result_and_metadata(self, account):
        verification = create_verification(
            account,
            result={"attempt": 1},
            metadata={"provider": "example"},
        )

        result = fail_payment_provider_account_verification(
            verification,
            failure_reason="Provider error",
            result={"error_code": "TIMEOUT"},
            metadata={"retryable": True},
        )

        assert result.result == {"attempt": 1, "error_code": "TIMEOUT"}
        assert result.metadata == {
            "provider": "example",
            "retryable": True,
        }

    def test_rejects_blank_failure_reason(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            fail_payment_provider_account_verification(
                verification,
                failure_reason=" ",
            )

    def test_rejects_non_dictionary_result(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            fail_payment_provider_account_verification(
                verification,
                failure_reason="Provider error",
                result=["invalid"],
            )

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            fail_payment_provider_account_verification(
                verification,
                failure_reason="Provider error",
                metadata=["invalid"],
            )

    def test_rejects_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            fail_payment_provider_account_verification(
                verification,
                failure_reason="Another failure",
            )


class TestAddPaymentProviderAccountVerificationEvidence:
    def test_sets_primary_evidence_reference(self, account):
        verification = create_verification(account)

        result = add_payment_provider_account_verification_evidence(
            verification,
            evidence_reference="secure://evidence/primary",
        )

        assert result.evidence_reference == "secure://evidence/primary"

    def test_strips_primary_evidence_reference(self, account):
        verification = create_verification(account)

        result = add_payment_provider_account_verification_evidence(
            verification,
            evidence_reference="  secure://evidence/primary  ",
        )

        assert result.evidence_reference == "secure://evidence/primary"

    def test_appends_evidence_references_by_default(self, account):
        verification = create_verification(
            account,
            evidence_references=["secure://evidence/one"],
        )

        result = add_payment_provider_account_verification_evidence(
            verification,
            evidence_references=["secure://evidence/two"],
        )

        assert result.evidence_references == [
            "secure://evidence/one",
            "secure://evidence/two",
        ]

    def test_replaces_evidence_references_when_requested(self, account):
        verification = create_verification(
            account,
            evidence_references=["secure://evidence/old"],
        )

        result = add_payment_provider_account_verification_evidence(
            verification,
            evidence_references=["secure://evidence/new"],
            replace=True,
        )

        assert result.evidence_references == ["secure://evidence/new"]

    def test_replaces_primary_evidence_reference_when_requested(self, account):
        verification = create_verification(
            account,
            evidence_reference="secure://evidence/old",
        )

        result = add_payment_provider_account_verification_evidence(
            verification,
            evidence_reference="secure://evidence/new",
            replace=True,
        )

        assert result.evidence_reference == "secure://evidence/new"

    def test_rejects_non_list_evidence_references(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            add_payment_provider_account_verification_evidence(
                verification,
                evidence_references={"invalid": True},
            )

    @pytest.mark.parametrize("status", sorted(TERMINAL_STATUSES))
    def test_rejects_evidence_changes_for_terminal_verification(self, account, status):
        verification = create_verification(account)

        if status == Verification.Status.APPROVED:
            verification = approve_payment_provider_account_verification(verification)
        elif status == Verification.Status.REJECTED:
            verification = reject_payment_provider_account_verification(
                verification,
                rejection_reason="Rejected",
            )
        elif status == Verification.Status.EXPIRED:
            verification.expires_at = timezone.now() - timedelta(minutes=1)
            verification.save()
            verification = expire_payment_provider_account_verification(
                verification
            )
        elif status == Verification.Status.CANCELLED:
            verification = cancel_payment_provider_account_verification(verification)
        elif status == Verification.Status.FAILED:
            verification = fail_payment_provider_account_verification(
                verification,
                failure_reason="Failed",
            )

        with pytest.raises(ValidationError):
            add_payment_provider_account_verification_evidence(
                verification,
                evidence_reference="secure://evidence/new",
            )


class TestUpdatePaymentProviderAccountVerificationDetails:
    def test_updates_all_supported_details(self, account):
        verification = create_verification(account)

        result = update_payment_provider_account_verification_details(
            verification,
            title="Updated verification",
            description="Updated description",
            verification_method=Verification.VerificationMethod.MANUAL_REVIEW,
            provider_reference="provider-new",
            external_reference="external-new",
            metadata={"review_channel": "manual"},
        )

        assert result.title == "Updated verification"
        assert result.description == "Updated description"
        assert result.verification_method == (
            Verification.VerificationMethod.MANUAL_REVIEW
        )
        assert result.provider_reference == "provider-new"
        assert result.external_reference == "external-new"
        assert result.metadata == {"review_channel": "manual"}

    def test_strips_updated_text_fields(self, account):
        verification = create_verification(account)

        result = update_payment_provider_account_verification_details(
            verification,
            title="  Verification title  ",
            description="  Verification description  ",
            provider_reference="  provider-ref  ",
            external_reference="  external-ref  ",
        )

        assert result.title == "Verification title"
        assert result.description == "Verification description"
        assert result.provider_reference == "provider-ref"
        assert result.external_reference == "external-ref"

    def test_merges_metadata(self, account):
        verification = create_verification(
            account,
            metadata={"existing": True},
        )

        result = update_payment_provider_account_verification_details(
            verification,
            metadata={"updated": True},
        )

        assert result.metadata == {"existing": True, "updated": True}

    def test_returns_unchanged_instance_when_no_values_are_supplied(self, account):
        verification = create_verification(account)
        original_updated_at = verification.updated_at

        result = update_payment_provider_account_verification_details(verification)

        assert result.pk == verification.pk
        assert result.updated_at == original_updated_at

    def test_rejects_invalid_verification_method(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            update_payment_provider_account_verification_details(
                verification,
                verification_method="invalid_method",
            )

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            update_payment_provider_account_verification_details(
                verification,
                metadata=["invalid"],
            )

    def test_rejects_editing_terminal_verification(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        with pytest.raises(ValidationError):
            update_payment_provider_account_verification_details(
                verification,
                title="Changed title",
            )


class TestUpdatePaymentProviderAccountVerificationResult:
    def test_merges_result_by_default(self, account):
        verification = create_verification(
            account,
            result={"initial": "value"},
        )

        result = update_payment_provider_account_verification_result(
            verification,
            result={"additional": "value"},
        )

        assert result.result == {
            "initial": "value",
            "additional": "value",
        }

    def test_replaces_result_when_merge_is_false(self, account):
        verification = create_verification(
            account,
            result={"initial": "value"},
        )

        result = update_payment_provider_account_verification_result(
            verification,
            result={"replacement": "value"},
            merge=False,
        )

        assert result.result == {"replacement": "value"}

    def test_allows_result_updates_after_completion(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        result = update_payment_provider_account_verification_result(
            verification,
            result={"provider_confirmation": "confirmed"},
        )

        assert result.result == {
            "provider_confirmation": "confirmed",
        }

    def test_rejects_non_dictionary_result(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            update_payment_provider_account_verification_result(
                verification,
                result=["invalid"],
            )


class TestUpdatePaymentProviderAccountVerificationMetadata:
    def test_merges_metadata_by_default(self, account):
        verification = create_verification(
            account,
            metadata={"initial": "value"},
        )

        result = update_payment_provider_account_verification_metadata(
            verification,
            metadata={"additional": "value"},
        )

        assert result.metadata == {
            "initial": "value",
            "additional": "value",
        }

    def test_replaces_metadata_when_merge_is_false(self, account):
        verification = create_verification(
            account,
            metadata={"initial": "value"},
        )

        result = update_payment_provider_account_verification_metadata(
            verification,
            metadata={"replacement": "value"},
            merge=False,
        )

        assert result.metadata == {"replacement": "value"}

    def test_allows_metadata_updates_after_completion(self, account):
        verification = create_verification(account)
        verification = approve_payment_provider_account_verification(verification)

        result = update_payment_provider_account_verification_metadata(
            verification,
            metadata={"reconciled": True},
        )

        assert result.metadata == {"reconciled": True}

    def test_rejects_non_dictionary_metadata(self, account):
        verification = create_verification(account)

        with pytest.raises(ValidationError):
            update_payment_provider_account_verification_metadata(
                verification,
                metadata=["invalid"],
            )


class TestVerificationRetrievalServices:
    def test_gets_record_by_uuid(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_service_record(
            verification.pk
        )

        assert result.pk == verification.pk

    def test_gets_record_by_uuid_scoped_to_account(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_service_record(
            verification.pk,
            account=account,
        )

        assert result.pk == verification.pk

    def test_returns_none_for_missing_record(self):
        result = get_payment_provider_account_verification_service_record(
            Verification.objects.model()._meta.pk.to_python(
                "00000000-0000-0000-0000-000000000001"
            )
        )

        assert result is None

    def test_returns_none_when_record_belongs_to_another_account(
        self,
        account,
        other_account,
    ):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_service_record(
            verification.pk,
            account=other_account,
        )

        assert result is None

    def test_or_raise_returns_existing_record(self, account):
        verification = create_verification(account)

        result = get_payment_provider_account_verification_service_record_or_raise(
            verification.pk
        )

        assert result.pk == verification.pk

    def test_or_raise_raises_for_missing_record(self):
        missing_id = "00000000-0000-0000-0000-000000000001"

        with pytest.raises(Verification.DoesNotExist):
            get_payment_provider_account_verification_service_record_or_raise(
                missing_id
            )

    def test_or_raise_raises_when_account_scope_does_not_match(
        self,
        account,
        other_account,
    ):
        verification = create_verification(account)

        with pytest.raises(Verification.DoesNotExist):
            get_payment_provider_account_verification_service_record_or_raise(
                verification.pk,
                account=other_account,
            )


class TestListPaymentProviderAccountVerifications:
    def test_lists_all_verifications(self, account):
        first = create_verification(account)
        second = create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        results = list_payment_provider_account_verifications(account=account)

        assert set(results) == {first, second}

    def test_filters_by_account_id(self, account, other_account):
        first = create_verification(account)
        create_verification(other_account)

        results = list_payment_provider_account_verifications(
            account_id=account.pk,
        )

        assert list(results) == [first]

    def test_filters_by_verification_type_and_status(self, account):
        matching = create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )
        create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
        )

        results = list_payment_provider_account_verifications(
            account=account,
            verification_type=Verification.VerificationType.IDENTITY,
            status=Verification.Status.PENDING,
        )

        assert list(results) == [matching]

    def test_filters_by_external_and_provider_references(self, account):
        matching = create_verification(
            account,
            external_reference="external-1",
            provider_reference="provider-1",
        )
        create_verification(
            account,
            external_reference="external-2",
            provider_reference="provider-2",
        )

        results = list_payment_provider_account_verifications(
            account=account,
            external_reference="external-1",
            provider_reference="provider-1",
        )

        assert list(results) == [matching]

    def test_filters_by_terminal_state(self, account):
        pending = create_verification(account)
        approved = approve_payment_provider_account_verification(
            create_verification(account)
        )

        terminal_results = list_payment_provider_account_verifications(
            account=account,
            is_terminal=True,
        )
        non_terminal_results = list_payment_provider_account_verifications(
            account=account,
            is_terminal=False,
        )

        assert list(terminal_results) == [approved]
        assert list(non_terminal_results) == [pending]

    def test_filters_by_expiration_state(self, account):
        expired = create_verification(
            account,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        active = create_verification(
            account,
            expires_at=timezone.now() + timedelta(days=1),
        )
        without_expiry = create_verification(account)

        expired_results = list_payment_provider_account_verifications(
            account=account,
            is_expired=True,
        )
        active_results = list_payment_provider_account_verifications(
            account=account,
            is_expired=False,
        )

        assert expired in expired_results
        assert active in active_results
        assert without_expiry in active_results

    def test_accepts_a_supplied_queryset(self, account):
        first = create_verification(account)
        second = create_verification(account)

        results = list_payment_provider_account_verifications(
            account=account,
            queryset=Verification.objects.filter(pk=first.pk),
        )

        assert list(results) == [first]
        assert second not in results

    def test_returns_queryset(self, account):
        create_verification(account)

        results = list_payment_provider_account_verifications(account=account)

        assert hasattr(results, "filter")
        assert hasattr(results, "select_related")


class TestLatestVerificationService:
    def test_returns_latest_verification(self, account):
        older = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=2),
        )
        latest = create_verification(
            account,
            requested_at=timezone.now() - timedelta(days=1),
        )

        result = get_latest_payment_provider_account_verification_for_service(
            account
        )

        assert result.pk == latest.pk
        assert result.pk != older.pk

    def test_filters_latest_verification_by_type(self, account):
        create_verification(
            account,
            verification_type=Verification.VerificationType.BUSINESS,
            requested_at=timezone.now() - timedelta(days=1),
        )
        latest_identity = create_verification(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
            requested_at=timezone.now() - timedelta(hours=1),
        )

        result = get_latest_payment_provider_account_verification_for_service(
            account,
            verification_type=Verification.VerificationType.IDENTITY,
        )

        assert result.pk == latest_identity.pk

    def test_filters_latest_verification_by_status(self, account):
        create_verification(
            account,
            status=Verification.Status.PENDING,
            requested_at=timezone.now() - timedelta(hours=1),
        )
        approved = approve_payment_provider_account_verification(
            create_verification(
                account,
                requested_at=timezone.now() - timedelta(minutes=30),
            )
        )

        result = get_latest_payment_provider_account_verification_for_service(
            account,
            status=Verification.Status.APPROVED,
        )

        assert result.pk == approved.pk

    def test_returns_none_when_no_verification_matches(self, account):
        result = get_latest_payment_provider_account_verification_for_service(
            account,
            verification_type=Verification.VerificationType.TAX,
        )

        assert result is None


class TestDeletePaymentProviderAccountVerification:
    def test_deletes_record_using_instance(self, account):
        verification = create_verification(account)
        verification_id = verification.pk

        result = delete_payment_provider_account_verification(verification)

        assert result is None
        assert not Verification.objects.filter(pk=verification_id).exists()

    def test_deletes_record_using_uuid(self, account):
        verification = create_verification(account)
        verification_id = verification.pk

        delete_payment_provider_account_verification(verification_id)

        assert not Verification.objects.filter(pk=verification_id).exists()

    def test_deletes_record_scoped_to_account(self, account):
        verification = create_verification(account)
        verification_id = verification.pk

        delete_payment_provider_account_verification(
            verification,
            account=account,
        )

        assert not Verification.objects.filter(pk=verification_id).exists()

    def test_rejects_deletion_from_wrong_account(self, account, other_account):
        verification = create_verification(account)

        with pytest.raises(Verification.DoesNotExist):
            delete_payment_provider_account_verification(
                verification,
                account=other_account,
            )

        assert Verification.objects.filter(pk=verification.pk).exists()

    def test_raises_for_missing_uuid(self):
        missing_id = "00000000-0000-0000-0000-000000000001"

        with pytest.raises(Verification.DoesNotExist):
            delete_payment_provider_account_verification(missing_id)