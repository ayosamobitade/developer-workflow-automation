from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)
from tests.factories.payment_provider_account_verification_factory import (
    PaymentProviderAccountVerificationFactory,
)


pytestmark = pytest.mark.django_db

Verification = PaymentProviderAccountVerification
VerificationType = Verification.VerificationType
VerificationStatus = Verification.Status
VerificationMethod = Verification.VerificationMethod
InitiatedBy = Verification.InitiatedBy


class TestPaymentProviderAccountVerificationFactory:
    def test_factory_creates_valid_pending_verification(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification.pk is not None
        assert verification.payment_provider_account_id is not None
        assert verification.verification_type == VerificationType.BUSINESS
        assert verification.status == VerificationStatus.PENDING
        assert verification.verification_method == VerificationMethod.PROVIDER_API
        assert verification.initiated_by == InitiatedBy.SYSTEM
        assert verification.requested_at is not None
        assert verification.completed_at is None

    @pytest.mark.parametrize(
        ("trait", "expected_status"),
        [
            ("in_progress", VerificationStatus.IN_PROGRESS),
            ("requires_information", VerificationStatus.REQUIRES_INFORMATION),
            ("approved", VerificationStatus.APPROVED),
            ("rejected", VerificationStatus.REJECTED),
            ("expired", VerificationStatus.EXPIRED),
            ("cancelled", VerificationStatus.CANCELLED),
            ("failed", VerificationStatus.FAILED),
        ],
    )
    def test_factory_status_traits_create_valid_records(
        self,
        trait,
        expected_status,
    ):
        verification = PaymentProviderAccountVerificationFactory(**{
            trait: True,
        })

        assert verification.status == expected_status
        if expected_status == VerificationStatus.IN_PROGRESS:
            assert verification.started_at is not None
        if expected_status in {
            VerificationStatus.APPROVED,
            VerificationStatus.REJECTED,
            VerificationStatus.EXPIRED,
            VerificationStatus.CANCELLED,
            VerificationStatus.FAILED,
        }:
            assert verification.completed_at is not None

    def test_factory_can_create_identity_verification(self):
        verification = PaymentProviderAccountVerificationFactory(
            identity=True
        )

        assert verification.verification_type == VerificationType.IDENTITY

    def test_factory_can_create_bank_account_verification(self):
        verification = PaymentProviderAccountVerificationFactory(
            bank_account=True
        )

        assert verification.verification_type == VerificationType.BANK_ACCOUNT
        assert verification.verification_method == VerificationMethod.MICRO_DEPOSIT

    def test_factory_can_create_manual_review(self):
        verification = PaymentProviderAccountVerificationFactory(
            manual_review=True
        )

        assert verification.verification_method == VerificationMethod.MANUAL_REVIEW
        assert verification.initiated_by == InitiatedBy.ADMIN


class TestPaymentProviderAccountVerificationCreation:
    def test_creates_verification_with_expected_defaults(self):
        verification = PaymentProviderAccountVerificationFactory()

        verification.refresh_from_db()

        assert verification.status == VerificationStatus.PENDING
        assert verification.verification_method == VerificationMethod.PROVIDER_API
        assert verification.initiated_by == InitiatedBy.SYSTEM
        assert verification.requested_by is None
        assert verification.reviewed_by is None
        assert verification.evidence_references == []
        assert verification.result == {}
        assert verification.metadata == {}

    def test_generates_uuid_primary_key(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification.pk is not None
        assert len(str(verification.pk)) == 36

    def test_allows_multiple_verifications_for_same_account(self):
        account = PaymentProviderAccountVerificationFactory().payment_provider_account

        first = PaymentProviderAccountVerificationFactory(
            payment_provider_account=account,
            verification_type=VerificationType.BUSINESS,
        )
        second = PaymentProviderAccountVerificationFactory(
            payment_provider_account=account,
            verification_type=VerificationType.IDENTITY,
        )

        assert first.payment_provider_account_id == second.payment_provider_account_id
        assert first.pk != second.pk
        assert account.verifications.count() == 3

    def test_persists_external_and_provider_references(self):
        verification = PaymentProviderAccountVerificationFactory(
            external_reference="external-verification-123",
            provider_reference="provider-reference-456",
        )

        verification.refresh_from_db()

        assert verification.external_reference == "external-verification-123"
        assert verification.provider_reference == "provider-reference-456"

    def test_persists_json_fields(self):
        result = {"decision": "approved", "score": 98}
        metadata = {"source": "provider-api", "attempt": 1}
        evidence = ["secure://evidence/document-1"]

        verification = PaymentProviderAccountVerificationFactory(
            result=result,
            metadata=metadata,
            evidence_references=evidence,
        )

        verification.refresh_from_db()

        assert verification.result == result
        assert verification.metadata == metadata
        assert verification.evidence_references == evidence

    def test_sets_audit_timestamps(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification.created_at is not None
        assert verification.updated_at is not None
        assert verification.requested_at is not None

    def test_uses_account_reverse_relationship(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification in verification.payment_provider_account.verifications.all()


class TestPaymentProviderAccountVerificationProperties:
    def test_is_pending(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification.is_pending is True
        assert verification.is_in_progress is False
        assert verification.is_approved is False
        assert verification.is_rejected is False
        assert verification.is_terminal is False

    def test_is_in_progress(self):
        verification = PaymentProviderAccountVerificationFactory(
            in_progress=True
        )

        assert verification.is_in_progress is True
        assert verification.is_pending is False
        assert verification.is_terminal is False

    def test_is_approved(self):
        verification = PaymentProviderAccountVerificationFactory(
            approved=True
        )

        assert verification.is_approved is True
        assert verification.is_terminal is True
        assert verification.is_rejected is False

    def test_is_rejected(self):
        verification = PaymentProviderAccountVerificationFactory(
            rejected=True
        )

        assert verification.is_rejected is True
        assert verification.is_terminal is True
        assert verification.is_approved is False

    @pytest.mark.parametrize(
        "trait",
        ["approved", "rejected", "expired", "cancelled", "failed"],
    )
    def test_terminal_statuses_are_terminal(self, trait):
        verification = PaymentProviderAccountVerificationFactory(**{
            trait: True,
        })

        assert verification.is_terminal is True

    def test_non_terminal_statuses_are_not_terminal(self):
        verification = PaymentProviderAccountVerificationFactory()

        assert verification.is_terminal is False

        verification = PaymentProviderAccountVerificationFactory(
            in_progress=True
        )

        assert verification.is_terminal is False

    def test_is_expired_when_expiration_is_in_the_past(self):
        verification = PaymentProviderAccountVerificationFactory(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        assert verification.is_expired is True

    def test_is_not_expired_when_expiration_is_in_the_future(self):
        verification = PaymentProviderAccountVerificationFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert verification.is_expired is False

    def test_is_not_expired_without_expiration_timestamp(self):
        verification = PaymentProviderAccountVerificationFactory(
            expires_at=None
        )

        assert verification.is_expired is False


class TestPaymentProviderAccountVerificationRepresentation:
    def test_string_representation_contains_account_and_display_values(self):
        verification = PaymentProviderAccountVerificationFactory()

        representation = str(verification)

        assert verification.payment_provider_account.account_name in representation
        assert verification.get_verification_type_display() in representation
        assert verification.get_status_display() in representation

    def test_string_representation_reflects_status(self):
        verification = PaymentProviderAccountVerificationFactory(
            approved=True
        )

        assert "Approved" in str(verification)


class TestPaymentProviderAccountVerificationNormalization:
    def test_strips_external_reference(self):
        verification = PaymentProviderAccountVerificationFactory(
            external_reference="  external-123  "
        )

        assert verification.external_reference == "external-123"

    def test_strips_provider_reference(self):
        verification = PaymentProviderAccountVerificationFactory(
            provider_reference="  provider-123  "
        )

        assert verification.provider_reference == "provider-123"

    def test_strips_evidence_reference(self):
        verification = PaymentProviderAccountVerificationFactory(
            evidence_reference="  secure://evidence/123  "
        )

        assert verification.evidence_reference == "secure://evidence/123"

    def test_strips_text_fields(self):
        verification = PaymentProviderAccountVerificationFactory(
            title="  Business verification  ",
            description="  Verify business details.  ",
        )

        assert verification.title == "Business verification"
        assert verification.description == "Verify business details."

    def test_strips_rejection_reason(self):
        verification = PaymentProviderAccountVerificationFactory(
            rejected=True,
            rejection_reason="  Documents were insufficient.  ",
        )

        assert verification.rejection_reason == "Documents were insufficient."

    def test_strips_failure_reason(self):
        verification = PaymentProviderAccountVerificationFactory(
            failed=True,
            failure_reason="  Provider unavailable.  ",
        )

        assert verification.failure_reason == "Provider unavailable."

    def test_strips_information_requested(self):
        verification = PaymentProviderAccountVerificationFactory(
            requires_information=True,
            information_requested="  Upload proof of address.  ",
        )

        assert verification.information_requested == "Upload proof of address."


class TestPaymentProviderAccountVerificationValidation:
    def test_rejects_invalid_verification_type(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            verification_type="invalid-type"
        )

        with pytest.raises(ValidationError):
            verification.full_clean()

    def test_rejects_invalid_verification_method(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            verification_method="invalid-method"
        )

        with pytest.raises(ValidationError):
            verification.full_clean()

    def test_rejects_invalid_status(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status="invalid-status"
        )

        with pytest.raises(ValidationError):
            verification.full_clean()

    def test_rejects_invalid_initiator(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            initiated_by="invalid-initiator"
        )

        with pytest.raises(ValidationError):
            verification.full_clean()

    def test_rejects_non_dictionary_result(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            result=["not", "an", "object"]
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "result" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            metadata=["not", "an", "object"]
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_non_list_evidence_references(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            evidence_references={"document": "secure://document/1"}
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "evidence_references" in exc_info.value.message_dict

    def test_requires_started_at_for_in_progress_status(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.IN_PROGRESS,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_requires_completed_at_for_terminal_status(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.APPROVED,
            started_at=None,
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_completed_at_for_non_terminal_status(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.PENDING,
            completed_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_requires_rejection_reason(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.REJECTED,
            started_at=None,
            completed_at=timezone.now(),
            rejection_reason="",
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "rejection_reason" in exc_info.value.message_dict

    def test_requires_failure_reason(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.FAILED,
            started_at=None,
            completed_at=timezone.now(),
            failure_reason="",
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "failure_reason" in exc_info.value.message_dict

    def test_requires_information_description_for_information_status(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.REQUIRES_INFORMATION,
            information_requested="",
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "information_requested" in exc_info.value.message_dict

    def test_rejects_start_before_request(self):
        requested_at = timezone.now()

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            status=VerificationStatus.IN_PROGRESS,
            started_at=requested_at - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_rejects_completion_before_request(self):
        requested_at = timezone.now()

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            status=VerificationStatus.APPROVED,
            started_at=requested_at,
            completed_at=requested_at - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_completion_before_start(self):
        requested_at = timezone.now()

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            status=VerificationStatus.APPROVED,
            started_at=requested_at + timedelta(minutes=2),
            completed_at=requested_at + timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_expiration_at_request_timestamp(self):
        requested_at = timezone.now()

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            expires_at=requested_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_rejects_expiration_before_request(self):
        requested_at = timezone.now()

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            expires_at=requested_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field",
        ["requested_at", "started_at", "completed_at"],
    )
    def test_rejects_future_lifecycle_timestamps(self, field):
        requested_at = timezone.now() - timedelta(minutes=10)
        future = timezone.now() + timedelta(minutes=10)

        values = {
            "requested_at": requested_at,
            "status": VerificationStatus.PENDING,
            "started_at": None,
            "completed_at": None,
        }

        if field == "requested_at":
            values["requested_at"] = future
        elif field == "started_at":
            values.update(
                status=VerificationStatus.IN_PROGRESS,
                started_at=future,
            )
        else:
            values.update(
                status=VerificationStatus.APPROVED,
                started_at=requested_at,
                completed_at=future,
            )

        verification = PaymentProviderAccountVerificationFactory.build(
            **values
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert field in exc_info.value.message_dict

    def test_rejects_approved_verification_that_is_already_expired(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.APPROVED,
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=timezone.now() - timedelta(hours=1),
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_accepts_valid_in_progress_verification(self):
        requested_at = timezone.now() - timedelta(minutes=5)

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            status=VerificationStatus.IN_PROGRESS,
            started_at=requested_at + timedelta(minutes=1),
        )

        verification.full_clean()

    def test_accepts_valid_approved_verification(self):
        requested_at = timezone.now() - timedelta(hours=1)

        verification = PaymentProviderAccountVerificationFactory.build(
            requested_at=requested_at,
            status=VerificationStatus.APPROVED,
            started_at=requested_at + timedelta(minutes=5),
            completed_at=requested_at + timedelta(minutes=30),
            expires_at=timezone.now() + timedelta(days=30),
        )

        verification.full_clean()


class TestPaymentProviderAccountVerificationDatabaseConstraints:
    def test_database_rejects_empty_verification_type(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    verification_type=""
                )

    def test_database_rejects_empty_status(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    status=""
                )

    def test_database_rejects_empty_verification_method(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    verification_method=""
                )

    def test_database_rejects_start_before_request(self):
        verification = PaymentProviderAccountVerificationFactory()
        earlier = verification.requested_at - timedelta(minutes=1)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    started_at=earlier
                )

    def test_database_rejects_completion_before_request(self):
        verification = PaymentProviderAccountVerificationFactory()
        earlier = verification.requested_at - timedelta(minutes=1)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    status=VerificationStatus.APPROVED,
                    completed_at=earlier,
                )

    def test_database_rejects_expiration_not_after_request(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    expires_at=verification.requested_at
                )

    def test_database_rejects_terminal_status_without_completion(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    status=VerificationStatus.APPROVED,
                    completed_at=None,
                )

    def test_database_rejects_non_terminal_status_with_completion(self):
        verification = PaymentProviderAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Verification.objects.filter(pk=verification.pk).update(
                    status=VerificationStatus.PENDING,
                    completed_at=timezone.now(),
                )


class TestPaymentProviderAccountVerificationPersistence:
    def test_save_runs_model_validation(self):
        verification = PaymentProviderAccountVerificationFactory.build(
            status=VerificationStatus.IN_PROGRESS,
            started_at=None,
        )

        with pytest.raises(ValidationError):
            verification.save()

    def test_save_normalizes_fields_before_persisting(self):
        verification = PaymentProviderAccountVerificationFactory(
            external_reference="  external-ref  ",
            provider_reference="  provider-ref  ",
            evidence_reference="  secure://evidence/ref  ",
            title="  Verification title  ",
        )

        verification.refresh_from_db()

        assert verification.external_reference == "external-ref"
        assert verification.provider_reference == "provider-ref"
        assert verification.evidence_reference == "secure://evidence/ref"
        assert verification.title == "Verification title"

    def test_save_updates_updated_at(self):
        verification = PaymentProviderAccountVerificationFactory()
        previous_updated_at = verification.updated_at

        verification.title = "Updated verification title"
        verification.save()
        verification.refresh_from_db()

        assert verification.updated_at >= previous_updated_at

    def test_account_deletion_cascades_to_verifications(self):
        verification = PaymentProviderAccountVerificationFactory()
        account = verification.payment_provider_account
        verification_id = verification.pk

        account.delete()

        assert not Verification.objects.filter(pk=verification_id).exists()