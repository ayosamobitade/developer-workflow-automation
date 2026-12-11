from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)
from core.finance.payment_providers.services.provider_audit import (
    payment_provider_risk_assessment_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_risk_assessment_factory import (
    PaymentProviderRiskAssessmentFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def assessment():
    return PaymentProviderRiskAssessmentFactory()


@pytest.fixture
def pending_assessment():
    return PaymentProviderRiskAssessmentFactory(pending=True)


@pytest.fixture
def in_progress_assessment():
    return PaymentProviderRiskAssessmentFactory(in_progress=True)


@pytest.fixture
def under_review_assessment():
    return PaymentProviderRiskAssessmentFactory(under_review=True)


def refresh(assessment):
    assessment.refresh_from_db()
    return assessment


class TestValidationHelpers:
    def test_validate_assessment_data_accepts_mutable_fields(self):
        data = {
            "title": "Updated assessment",
            "description": "Updated description",
            "is_active": False,
            "metadata": {"source": "test"},
        }

        assert service._validate_assessment_data(data) == data

    def test_validate_assessment_data_rejects_non_dictionary(self):
        with pytest.raises(ValidationError):
            service._validate_assessment_data(["invalid"])

    def test_validate_assessment_data_rejects_unknown_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_assessment_data(
                {
                    "title": "Assessment",
                    "unsupported_field": "value",
                }
            )

        assert "unsupported_field" in exc_info.value.message_dict

    def test_validate_metadata_accepts_dictionary(self):
        metadata = {"environment": "production"}

        assert service._validate_metadata(metadata) is metadata

    def test_validate_metadata_rejects_non_dictionary(self):
        with pytest.raises(ValidationError):
            service._validate_metadata(["invalid"])

    def test_get_assessment_or_raise_rejects_missing_assessment(self):
        with pytest.raises(ValidationError):
            service._get_assessment_or_raise(
                PaymentProviderRiskAssessmentFactory().id
            )

    def test_get_assessment_or_raise_rejects_wrong_provider_scope(self, assessment):
        another_assessment = PaymentProviderRiskAssessmentFactory()

        with pytest.raises(ValidationError):
            service._get_assessment_or_raise(
                assessment.id,
                payment_provider_id=another_assessment.payment_provider_id,
            )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderRiskAssessment.Status.APPROVED,
            PaymentProviderRiskAssessment.Status.REJECTED,
            PaymentProviderRiskAssessment.Status.COMPLETED,
            PaymentProviderRiskAssessment.Status.EXPIRED,
            PaymentProviderRiskAssessment.Status.CANCELLED,
        ],
    )
    def test_ensure_not_terminal_rejects_terminal_assessment(self, assessment, status):
        assessment.status = status

        with pytest.raises(ValidationError):
            service._ensure_not_terminal(assessment)


class TestCreateAndUpdate:
    def test_create_assessment(self):
        provider = PaymentProviderRiskAssessmentFactory().payment_provider

        created = service.create_payment_provider_risk_assessment(
            {
                "payment_provider": provider,
                "title": "New provider risk assessment",
                "description": "Initial assessment",
                "assessment_reference": "NEW-RISK-001",
                "assessment_type": PaymentProviderRiskAssessment.AssessmentType.INITIAL,
            }
        )

        assert created.pk is not None
        assert created.payment_provider_id == provider.pk
        assert created.title == "New provider risk assessment"
        assert created.status == PaymentProviderRiskAssessment.Status.DRAFT

    def test_create_assessment_rejects_unknown_field(self, assessment):
        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment(
                {
                    "payment_provider": assessment.payment_provider,
                    "title": "Invalid assessment",
                    "unsupported_field": "value",
                }
            )

    def test_create_assessment_runs_model_validation(self, assessment):
        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment(
                {
                    "payment_provider": assessment.payment_provider,
                    "title": "   ",
                }
            )

    def test_create_assessment_rejects_invalid_score(self, assessment):
        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment(
                {
                    "payment_provider": assessment.payment_provider,
                    "title": "Invalid score assessment",
                    "likelihood_score": 6,
                }
            )

    def test_update_assessment(self, assessment):
        updated = service.update_payment_provider_risk_assessment(
            assessment.id,
            {
                "title": "Updated risk assessment",
                "description": "Updated description",
                "risk_level": PaymentProviderRiskAssessment.RiskLevel.MEDIUM,
            },
        )

        assert updated.title == "Updated risk assessment"
        assert updated.description == "Updated description"
        assert updated.risk_level == PaymentProviderRiskAssessment.RiskLevel.MEDIUM

        persisted = refresh(assessment)
        assert persisted.title == "Updated risk assessment"

    def test_update_assessment_with_provider_scope(self, assessment):
        updated = service.update_payment_provider_risk_assessment(
            assessment.id,
            {"title": "Scoped update"},
            payment_provider_id=assessment.payment_provider_id,
        )

        assert updated.title == "Scoped update"

    def test_update_assessment_rejects_wrong_provider_scope(self, assessment):
        another_assessment = PaymentProviderRiskAssessmentFactory()

        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment(
                assessment.id,
                {"title": "Should not update"},
                payment_provider_id=another_assessment.payment_provider_id,
            )

    def test_update_assessment_rejects_missing_record(self):
        missing_id = PaymentProviderRiskAssessmentFactory().id

        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment(
                missing_id,
                {"title": "Missing assessment"},
            )

    def test_update_assessment_rejects_unknown_field(self, assessment):
        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment(
                assessment.id,
                {"unknown_field": "value"},
            )

    @pytest.mark.parametrize(
        "trait",
        [
            "approved",
            "rejected",
            "completed",
            "expired",
            "cancelled",
        ],
    )
    def test_update_assessment_rejects_terminal_statuses(self, trait):
        assessment = PaymentProviderRiskAssessmentFactory(**{trait: True})

        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment(
                assessment.id,
                {"description": "Not permitted"},
            )


class TestDeleteAndReadOperations:
    def test_delete_non_terminal_assessment(self, assessment):
        assessment_id = assessment.id

        result = service.delete_payment_provider_risk_assessment(assessment_id)

        assert result is True
        assert not PaymentProviderRiskAssessment.objects.filter(
            id=assessment_id
        ).exists()

    def test_delete_assessment_with_provider_scope(self, assessment):
        result = service.delete_payment_provider_risk_assessment(
            assessment.id,
            payment_provider_id=assessment.payment_provider_id,
        )

        assert result is True
        assert not PaymentProviderRiskAssessment.objects.filter(
            id=assessment.id
        ).exists()

    def test_delete_rejects_missing_assessment(self):
        missing_id = PaymentProviderRiskAssessmentFactory().id

        with pytest.raises(ValidationError):
            service.delete_payment_provider_risk_assessment(missing_id)

    def test_delete_rejects_wrong_provider_scope(self, assessment):
        another_assessment = PaymentProviderRiskAssessmentFactory()

        with pytest.raises(ValidationError):
            service.delete_payment_provider_risk_assessment(
                assessment.id,
                payment_provider_id=another_assessment.payment_provider_id,
            )

    @pytest.mark.parametrize(
        "trait",
        [
            "approved",
            "rejected",
            "completed",
            "expired",
            "cancelled",
        ],
    )
    def test_delete_rejects_terminal_assessment(self, trait):
        assessment = PaymentProviderRiskAssessmentFactory(**{trait: True})

        with pytest.raises(ValidationError):
            service.delete_payment_provider_risk_assessment(assessment.id)

    def test_validate_data_without_persisting(self, assessment):
        original_title = assessment.title

        result = service.validate_payment_provider_risk_assessment_data(
            {"title": "Temporary validated title"},
            assessment_id=assessment.id,
        )

        assert result is True
        assert refresh(assessment).title == original_title

    def test_validate_new_assessment_data_without_persisting(self, assessment):
        result = service.validate_payment_provider_risk_assessment_data(
            {
                "payment_provider": assessment.payment_provider,
                "title": "Validated new assessment",
            }
        )

        assert result is True

    def test_validate_data_rejects_missing_assessment(self):
        missing_id = PaymentProviderRiskAssessmentFactory().id

        with pytest.raises(ValidationError):
            service.validate_payment_provider_risk_assessment_data(
                {"title": "Updated title"},
                assessment_id=missing_id,
            )

    def test_validate_data_rejects_invalid_fields(self, assessment):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_risk_assessment_data(
                {"unsupported_field": "value"},
                assessment_id=assessment.id,
            )

    def test_get_assessment_or_raise(self, assessment):
        result = service.get_payment_provider_risk_assessment_or_raise(
            assessment.id
        )

        assert result.pk == assessment.pk

    def test_get_assessment_or_raise_with_provider_scope(self, assessment):
        result = service.get_payment_provider_risk_assessment_or_raise(
            assessment.id,
            payment_provider_id=assessment.payment_provider_id,
        )

        assert result.pk == assessment.pk

    def test_get_assessment_service_data_by_id(self, assessment):
        result = service.get_payment_provider_risk_assessment_service_data_by_id(
            assessment.id
        )

        assert result["id"] == str(assessment.id)
        assert result["title"] == assessment.title
        assert result["payment_provider_id"] == assessment.payment_provider_id

    def test_get_service_data_rejects_invalid_instance(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_risk_assessment_service_data(
                object()
            )

    def test_get_service_data_includes_details_for_non_sensitive_assessment(
        self,
        assessment,
    ):
        assessment.findings = [{"finding": "Control weakness"}]
        assessment.evidence = [{"reference": "evidence-001"}]
        assessment.metadata = {"source": "internal"}
        assessment.save()

        result = service.get_payment_provider_risk_assessment_service_data(
            assessment
        )

        assert result["findings"] == [{"finding": "Control weakness"}]
        assert result["evidence"] == [{"reference": "evidence-001"}]
        assert result["metadata"] == {"source": "internal"}

    def test_sensitive_service_data_omits_detailed_fields_by_default(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            sensitive=True,
            with_comprehensive_findings=True,
        )

        result = service.get_payment_provider_risk_assessment_service_data(
            assessment
        )

        assert result["is_sensitive"] is True
        assert "findings" not in result
        assert "evidence" not in result
        assert "assessment_scope" not in result
        assert "metadata" not in result

    def test_sensitive_service_data_can_be_explicitly_included(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            sensitive=True,
            with_comprehensive_findings=True,
        )

        result = service.get_payment_provider_risk_assessment_service_data(
            assessment,
            include_sensitive=True,
        )

        assert "findings" in result
        assert "evidence" in result
        assert "assessment_scope" in result
        assert "metadata" in result

    def test_service_data_includes_derived_properties(self, assessment):
        result = service.get_payment_provider_risk_assessment_service_data(
            assessment
        )

        assert result["is_completed"] == assessment.is_completed
        assert result["is_approved"] == assessment.is_approved
        assert result["requires_attention"] == assessment.requires_attention
        assert result["is_expired"] == assessment.is_expired
        assert (
            result["is_overdue_for_review"]
            == assessment.is_overdue_for_review
        )


class TestAssessmentLifecycle:
    def test_submit_draft_assessment(self, assessment):
        result = service.submit_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.PENDING
        assert refresh(assessment).status == PaymentProviderRiskAssessment.Status.PENDING

    def test_submit_rejects_non_draft_assessment(self, pending_assessment):
        with pytest.raises(ValidationError):
            service.submit_payment_provider_risk_assessment(
                pending_assessment.id
            )

    def test_submit_rejects_wrong_provider_scope(self, assessment):
        another_assessment = PaymentProviderRiskAssessmentFactory()

        with pytest.raises(ValidationError):
            service.submit_payment_provider_risk_assessment(
                assessment.id,
                payment_provider_id=another_assessment.payment_provider_id,
            )

    def test_start_pending_assessment(self, pending_assessment):
        result = service.start_payment_provider_risk_assessment(
            pending_assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.IN_PROGRESS
        assert result.assessed_at is not None

    def test_start_pending_assessment_preserves_existing_assessed_at(
        self,
        pending_assessment,
    ):
        assessed_at = timezone.now() - timedelta(hours=2)
        pending_assessment.assessed_at = assessed_at
        pending_assessment.save()

        result = service.start_payment_provider_risk_assessment(
            pending_assessment.id
        )

        assert result.assessed_at == assessed_at

    def test_start_rejects_non_pending_assessment(self, assessment):
        with pytest.raises(ValidationError):
            service.start_payment_provider_risk_assessment(assessment.id)

    def test_submit_in_progress_assessment_for_review(
        self,
        in_progress_assessment,
    ):
        result = service.submit_payment_provider_risk_assessment_for_review(
            in_progress_assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.UNDER_REVIEW
        assert result.assessed_at is not None

    def test_submit_for_review_rejects_non_in_progress_assessment(
        self,
        pending_assessment,
    ):
        with pytest.raises(ValidationError):
            service.submit_payment_provider_risk_assessment_for_review(
                pending_assessment.id
            )

    def test_record_approved_review(self, in_progress_assessment):
        result = service.record_payment_provider_risk_assessment_review(
            in_progress_assessment.id,
            decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            review_notes="Approved after review",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.APPROVED
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.APPROVED
        assert result.reviewed_at is not None
        assert result.approved_at is not None
        assert result.review_notes == "Approved after review"

    def test_record_rejected_review(self, under_review_assessment):
        result = service.record_payment_provider_risk_assessment_review(
            under_review_assessment.id,
            decision=PaymentProviderRiskAssessment.ReviewDecision.REJECTED,
            review_notes="Insufficient controls",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.REJECTED
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.REJECTED
        assert result.reviewed_at is not None
        assert result.approved_at is None
        assert result.review_notes == "Insufficient controls"

    def test_record_revision_required_review(self, in_progress_assessment):
        result = service.record_payment_provider_risk_assessment_review(
            in_progress_assessment.id,
            decision=PaymentProviderRiskAssessment.ReviewDecision.REVISION_REQUIRED,
            review_notes="Additional evidence required",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.IN_PROGRESS
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.REVISION_REQUIRED
        assert result.reviewed_at is not None
        assert result.approved_at is None

    def test_record_review_normalizes_decision(self, in_progress_assessment):
        result = service.record_payment_provider_risk_assessment_review(
            in_progress_assessment.id,
            decision="  approved  ",
        )

        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.APPROVED

    def test_record_review_rejects_invalid_decision(self, in_progress_assessment):
        with pytest.raises(ValidationError):
            service.record_payment_provider_risk_assessment_review(
                in_progress_assessment.id,
                decision="INVALID",
            )

    def test_record_review_rejects_non_string_decision(self, in_progress_assessment):
        with pytest.raises(ValidationError):
            service.record_payment_provider_risk_assessment_review(
                in_progress_assessment.id,
                decision=None,
            )

    def test_record_review_rejects_pending_decision(self, in_progress_assessment):
        with pytest.raises(ValidationError):
            service.record_payment_provider_risk_assessment_review(
                in_progress_assessment.id,
                decision=PaymentProviderRiskAssessment.ReviewDecision.PENDING,
            )

    def test_record_review_rejects_non_reviewable_status(self, assessment):
        with pytest.raises(ValidationError):
            service.record_payment_provider_risk_assessment_review(
                assessment.id,
                decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            )

    def test_record_review_rejects_non_string_notes(self, in_progress_assessment):
        with pytest.raises(ValidationError):
            service.record_payment_provider_risk_assessment_review(
                in_progress_assessment.id,
                decision=PaymentProviderRiskAssessment.ReviewDecision.REJECTED,
                review_notes=123,
            )

    def test_record_review_strips_review_notes(self, in_progress_assessment):
        result = service.record_payment_provider_risk_assessment_review(
            in_progress_assessment.id,
            decision=PaymentProviderRiskAssessment.ReviewDecision.REJECTED,
            review_notes="  Please address the findings.  ",
        )

        assert result.review_notes == "Please address the findings."

    def test_approve_assessment(self, in_progress_assessment):
        result = service.approve_payment_provider_risk_assessment(
            in_progress_assessment.id,
            review_notes="Approved",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.APPROVED
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.APPROVED
        assert result.approved_at is not None

    def test_reject_assessment(self, in_progress_assessment):
        result = service.reject_payment_provider_risk_assessment(
            in_progress_assessment.id,
            review_notes="Rejected",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.REJECTED
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.REJECTED
        assert result.approved_at is None

    def test_request_revision(self, under_review_assessment):
        result = service.request_payment_provider_risk_assessment_revision(
            under_review_assessment.id,
            review_notes="Please revise the assessment",
        )

        assert result.status == PaymentProviderRiskAssessment.Status.IN_PROGRESS
        assert result.review_decision == PaymentProviderRiskAssessment.ReviewDecision.REVISION_REQUIRED

    def test_complete_in_progress_assessment(self, in_progress_assessment):
        result = service.complete_payment_provider_risk_assessment(
            in_progress_assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.COMPLETED

    def test_complete_rejects_non_in_progress_assessment(self, pending_assessment):
        with pytest.raises(ValidationError):
            service.complete_payment_provider_risk_assessment(
                pending_assessment.id
            )

    def test_expire_assessment_after_expiry_date(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            expires_at=timezone.now() - timedelta(days=1),
        )

        result = service.expire_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.EXPIRED

    def test_expire_rejects_assessment_without_expiry_date(self, assessment):
        with pytest.raises(ValidationError):
            service.expire_payment_provider_risk_assessment(assessment.id)

    def test_expire_rejects_assessment_with_future_expiry_date(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            expires_at=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.expire_payment_provider_risk_assessment(assessment.id)

    def test_expiring_already_expired_assessment_is_idempotent(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            expired_assessment=True,
        )

        result = service.expire_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.pk == assessment.pk
        assert result.status == PaymentProviderRiskAssessment.Status.EXPIRED

    def test_expire_rejects_other_terminal_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            completed=True,
            expires_at=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.expire_payment_provider_risk_assessment(assessment.id)

    def test_cancel_assessment(self, assessment):
        result = service.cancel_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.status == PaymentProviderRiskAssessment.Status.CANCELLED

    @pytest.mark.parametrize(
        "trait",
        ["approved", "rejected", "completed", "expired", "cancelled"],
    )
    def test_cancel_rejects_terminal_assessment(self, trait):
        assessment = PaymentProviderRiskAssessmentFactory(**{trait: True})

        with pytest.raises(ValidationError):
            service.cancel_payment_provider_risk_assessment(assessment.id)


class TestActivationAndAssignments:
    def test_activate_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(inactive=True)

        result = service.activate_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.is_active is True
        assert refresh(assessment).is_active is True

    def test_activate_rejects_terminal_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            service.activate_payment_provider_risk_assessment(assessment.id)

    def test_deactivate_assessment(self, assessment):
        result = service.deactivate_payment_provider_risk_assessment(
            assessment.id
        )

        assert result.is_active is False
        assert refresh(assessment).is_active is False

    @pytest.mark.parametrize(
        "trait",
        ["approved", "rejected", "completed", "expired", "cancelled"],
    )
    def test_deactivate_rejects_completed_assessment(self, trait):
        assessment = PaymentProviderRiskAssessmentFactory(**{trait: True})

        with pytest.raises(ValidationError):
            service.deactivate_payment_provider_risk_assessment(
                assessment.id
            )

    def test_assign_owner_can_clear_existing_owner(self, assessment):
        result = service.assign_payment_provider_risk_assessment_owner(
            assessment.id,
            owner=None,
        )

        assert result.owner_id is None

    def test_assign_assessor_can_clear_existing_assessor(self, assessment):
        result = service.assign_payment_provider_risk_assessment_assessor(
            assessment.id,
            assessed_by=None,
        )

        assert result.assessed_by_id is None

    def test_assign_reviewer_can_clear_existing_reviewer(self, assessment):
        result = service.assign_payment_provider_risk_assessment_reviewer(
            assessment.id,
            reviewed_by=None,
        )

        assert result.reviewed_by_id is None

    @pytest.mark.parametrize(
        "operation,kwargs",
        [
            (
                service.assign_payment_provider_risk_assessment_owner,
                {"owner": None},
            ),
            (
                service.assign_payment_provider_risk_assessment_assessor,
                {"assessed_by": None},
            ),
            (
                service.assign_payment_provider_risk_assessment_reviewer,
                {"reviewed_by": None},
            ),
        ],
    )
    def test_assignments_reject_terminal_assessments(
        self,
        operation,
        kwargs,
    ):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            operation(assessment.id, **kwargs)


class TestMetadataAndTags:
    def test_update_metadata_merges_by_default(self, assessment):
        assessment.metadata = {
            "existing": "value",
            "shared": "old",
        }
        assessment.save()

        result = service.update_payment_provider_risk_assessment_metadata(
            assessment.id,
            {
                "new": "value",
                "shared": "updated",
            },
        )

        assert result.metadata == {
            "existing": "value",
            "shared": "updated",
            "new": "value",
        }

    def test_update_metadata_replaces_when_merge_is_false(self, assessment):
        assessment.metadata = {"existing": "value"}
        assessment.save()

        result = service.update_payment_provider_risk_assessment_metadata(
            assessment.id,
            {"replacement": "value"},
            merge=False,
        )

        assert result.metadata == {"replacement": "value"}

    def test_update_metadata_rejects_non_dictionary(self, assessment):
        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment_metadata(
                assessment.id,
                ["invalid"],
            )

    def test_update_metadata_rejects_terminal_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            service.update_payment_provider_risk_assessment_metadata(
                assessment.id,
                {"key": "value"},
            )

    def test_remove_metadata_keys(self, assessment):
        assessment.metadata = {
            "keep": "value",
            "remove": "value",
            "also_remove": "value",
        }
        assessment.save()

        result = service.remove_payment_provider_risk_assessment_metadata_keys(
            assessment.id,
            ["remove", "also_remove"],
        )

        assert result.metadata == {"keep": "value"}

    def test_remove_metadata_keys_rejects_string(self, assessment):
        with pytest.raises(ValidationError):
            service.remove_payment_provider_risk_assessment_metadata_keys(
                assessment.id,
                "remove",
            )

    def test_remove_metadata_keys_rejects_non_string_key(self, assessment):
        with pytest.raises(ValidationError):
            service.remove_payment_provider_risk_assessment_metadata_keys(
                assessment.id,
                ["valid", 123],
            )

    def test_add_tags_normalizes_and_deduplicates(self, assessment):
        assessment.tags = ["existing", "shared"]
        assessment.save()

        result = service.add_payment_provider_risk_assessment_tags(
            assessment.id,
            [" new ", "shared", "", "another"],
        )

        assert result.tags == [
            "existing",
            "shared",
            "new",
            "another",
        ]

    def test_add_tags_rejects_string(self, assessment):
        with pytest.raises(ValidationError):
            service.add_payment_provider_risk_assessment_tags(
                assessment.id,
                "single-tag",
            )

    def test_add_tags_rejects_non_string_items(self, assessment):
        with pytest.raises(ValidationError):
            service.add_payment_provider_risk_assessment_tags(
                assessment.id,
                ["valid", 123],
            )

    def test_remove_tags(self, assessment):
        assessment.tags = ["security", "financial", "operational"]
        assessment.save()

        result = service.remove_payment_provider_risk_assessment_tags(
            assessment.id,
            [" financial ", "operational"],
        )

        assert result.tags == ["security"]

    def test_remove_tags_ignores_non_string_items(self, assessment):
        assessment.tags = ["security", "financial"]
        assessment.save()

        result = service.remove_payment_provider_risk_assessment_tags(
            assessment.id,
            ["financial", 123],
        )

        assert result.tags == ["security"]

    def test_remove_tags_rejects_string_argument(self, assessment):
        with pytest.raises(ValidationError):
            service.remove_payment_provider_risk_assessment_tags(
                assessment.id,
                "security",
            )

    def test_metadata_and_tag_operations_reject_terminal_assessments(self):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        operations = [
            lambda: service.remove_payment_provider_risk_assessment_metadata_keys(
                assessment.id,
                ["key"],
            ),
            lambda: service.add_payment_provider_risk_assessment_tags(
                assessment.id,
                ["tag"],
            ),
            lambda: service.remove_payment_provider_risk_assessment_tags(
                assessment.id,
                ["tag"],
            ),
        ]

        for operation in operations:
            with pytest.raises(ValidationError):
                operation()


class TestSchedulingAndExpiry:
    def test_schedule_next_review(self, assessment):
        next_review_at = timezone.now() + timedelta(days=30)

        result = service.schedule_payment_provider_risk_assessment_review(
            assessment.id,
            next_review_at,
        )

        assert result.next_review_at == next_review_at

    def test_clear_next_review_schedule(self, assessment):
        result = service.schedule_payment_provider_risk_assessment_review(
            assessment.id,
            None,
        )

        assert result.next_review_at is None

    def test_set_expiry_date(self, assessment):
        expires_at = timezone.now() + timedelta(days=90)

        result = service.set_payment_provider_risk_assessment_expiry(
            assessment.id,
            expires_at,
        )

        assert result.expires_at == expires_at

    def test_clear_expiry_date(self, assessment):
        result = service.set_payment_provider_risk_assessment_expiry(
            assessment.id,
            None,
        )

        assert result.expires_at is None

    def test_schedule_review_rejects_terminal_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            service.schedule_payment_provider_risk_assessment_review(
                assessment.id,
                timezone.now() + timedelta(days=1),
            )

    def test_set_expiry_rejects_terminal_assessment(self):
        assessment = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            service.set_payment_provider_risk_assessment_expiry(
                assessment.id,
                timezone.now() + timedelta(days=1),
            )


class TestAssessmentRevisions:
    def test_create_revision_preserves_source_and_increments_version(
        self,
        assessment,
    ):
        assessment.version = 3
        assessment.metadata = {"source_key": "source_value"}
        assessment.tags = ["security", "financial"]
        assessment.save()

        revision = service.create_payment_provider_risk_assessment_revision(
            assessment.id,
            {"description": "Revised assessment description"},
        )

        assert revision.pk != assessment.pk
        assert revision.payment_provider_id == assessment.payment_provider_id
        assert revision.version == 4
        assert revision.status == PaymentProviderRiskAssessment.Status.DRAFT
        assert revision.risk_level == PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED
        assert revision.review_decision == PaymentProviderRiskAssessment.ReviewDecision.PENDING
        assert revision.description == "Revised assessment description"
        assert revision.metadata == {"source_key": "source_value"}
        assert revision.tags == ["security", "financial"]
        assert revision.likelihood_score is None
        assert revision.impact_score is None
        assert revision.inherent_risk_score is None
        assert revision.residual_risk_score is None
        assert revision.risk_score is None
        assert revision.reviewed_at is None
        assert revision.approved_at is None
        assert revision.assessed_at is None

        original = refresh(assessment)
        assert original.version == 4
        assert original.status == assessment.status

    def test_revision_uses_next_version_and_draft_status(self, assessment):
        revision = service.create_payment_provider_risk_assessment_revision(
            assessment.id,
            {},
        )

        assert revision.version == assessment.version + 1
        assert revision.status == PaymentProviderRiskAssessment.Status.DRAFT

    @pytest.mark.parametrize(
        "field_name,value",
        [
            ("payment_provider_id", None),
            ("version", 10),
            ("status", PaymentProviderRiskAssessment.Status.PENDING),
            ("review_decision", PaymentProviderRiskAssessment.ReviewDecision.APPROVED),
            ("reviewed_by_id", None),
            ("reviewed_at", timezone.now()),
            ("approved_at", timezone.now()),
            ("assessed_at", timezone.now()),
            ("risk_level", PaymentProviderRiskAssessment.RiskLevel.HIGH),
        ],
    )
    def test_revision_rejects_protected_fields(
        self,
        assessment,
        field_name,
        value,
    ):
        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment_revision(
                assessment.id,
                {field_name: value},
            )

    def test_revision_rejects_unknown_fields(self, assessment):
        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment_revision(
                assessment.id,
                {"unknown_field": "value"},
            )

    def test_revision_rejects_missing_source_assessment(self):
        missing_id = PaymentProviderRiskAssessmentFactory().id

        with pytest.raises(ValidationError):
            service.create_payment_provider_risk_assessment_revision(
                missing_id,
                {},
            )

    def test_revision_can_override_mutable_fields(self, assessment):
        revision = service.create_payment_provider_risk_assessment_revision(
            assessment.id,
            {
                "title": "Revised risk title",
                "risk_category": PaymentProviderRiskAssessment.RiskCategory.SECURITY,
                "treatment_strategy": PaymentProviderRiskAssessment.TreatmentStrategy.MITIGATE,
            },
        )

        assert revision.title == "Revised risk title"
        assert revision.risk_category == PaymentProviderRiskAssessment.RiskCategory.SECURITY
        assert revision.treatment_strategy == PaymentProviderRiskAssessment.TreatmentStrategy.MITIGATE


class TestBulkActivation:
    def test_bulk_activate_assessments(self):
        assessments = [
            PaymentProviderRiskAssessmentFactory(inactive=True)
            for _ in range(3)
        ]

        result = service.bulk_activate_payment_provider_risk_assessments(
            [item.id for item in assessments]
        )

        assert result == 3

        for item in assessments:
            assert refresh(item).is_active is True

    def test_bulk_deactivate_assessments(self):
        assessments = [
            PaymentProviderRiskAssessmentFactory()
            for _ in range(3)
        ]

        result = service.bulk_deactivate_payment_provider_risk_assessments(
            [item.id for item in assessments]
        )

        assert result == 3

        for item in assessments:
            assert refresh(item).is_active is False

    def test_bulk_activation_deduplicates_ids(self, assessment):
        result = service.bulk_activate_payment_provider_risk_assessments(
            [assessment.id, assessment.id]
        )

        assert result == 1
        assert refresh(assessment).is_active is True

    def test_bulk_deactivation_returns_zero_for_empty_ids(self):
        result = service.bulk_deactivate_payment_provider_risk_assessments([])

        assert result == 0

    def test_bulk_activation_rejects_string_ids(self, assessment):
        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_risk_assessments(
                str(assessment.id)
            )

    def test_bulk_activation_rejects_missing_ids(self, assessment):
        missing_id = PaymentProviderRiskAssessmentFactory().id

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_risk_assessments(
                [assessment.id, missing_id]
            )

        assert refresh(assessment).is_active is True

    def test_bulk_activation_rejects_wrong_provider_scope(self, assessment):
        another_assessment = PaymentProviderRiskAssessmentFactory()

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_risk_assessments(
                [assessment.id],
                payment_provider_id=another_assessment.payment_provider_id,
            )

    def test_bulk_activation_rejects_terminal_assessment_atomically(
        self,
        assessment,
    ):
        terminal = PaymentProviderRiskAssessmentFactory(completed=True)
        assessment.is_active = False
        assessment.save()

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_risk_assessments(
                [assessment.id, terminal.id]
            )

        assert refresh(assessment).is_active is False

    def test_bulk_deactivation_rejects_terminal_assessment(self):
        terminal = PaymentProviderRiskAssessmentFactory(completed=True)

        with pytest.raises(ValidationError):
            service.bulk_deactivate_payment_provider_risk_assessments(
                [terminal.id]
            )


class TestServiceQueryWrappers:
    def test_get_assessments_service_applies_provider_and_active_filters(
        self,
        assessment,
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
        )
        PaymentProviderRiskAssessmentFactory()

        results = service.get_payment_provider_risk_assessments_service(
            payment_provider_id=assessment.payment_provider_id,
            is_active=True,
        )

        assert set(results.values_list("id", flat=True)) == {
            assessment.id,
            matching.id,
        }

    def test_filter_assessments_service(self, assessment):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        results = service.filter_payment_provider_risk_assessments_service(
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        assert list(results.values_list("id", flat=True)) == [matching.id]

    def test_get_assessments_by_provider_service(self, assessment):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
        )
        PaymentProviderRiskAssessmentFactory()

        results = service.get_payment_provider_risk_assessments_by_provider_service(
            assessment.payment_provider_id
        )

        assert set(results.values_list("id", flat=True)) == {
            assessment.id,
            matching.id,
        }

    def test_get_active_assessments_service(self, assessment):
        inactive = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
            inactive=True,
        )

        results = service.get_active_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert assessment.id in results.values_list("id", flat=True)
        assert inactive.id not in results.values_list("id", flat=True)

    def test_get_inactive_assessments_service(self, assessment):
        inactive = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
            inactive=True,
        )

        results = service.get_inactive_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert list(results.values_list("id", flat=True)) == [inactive.id]

    def test_get_assessments_by_status_service(self):
        pending = PaymentProviderRiskAssessmentFactory(pending=True)

        results = service.get_payment_provider_risk_assessments_by_status_service(
            PaymentProviderRiskAssessment.Status.PENDING,
            pending.payment_provider_id,
        )

        assert list(results.values_list("id", flat=True)) == [pending.id]

    def test_get_assessments_by_risk_level_service(self):
        high = PaymentProviderRiskAssessmentFactory(high_risk=True)

        results = service.get_payment_provider_risk_assessments_by_risk_level_service(
            PaymentProviderRiskAssessment.RiskLevel.HIGH,
            high.payment_provider_id,
        )

        assert list(results.values_list("id", flat=True)) == [high.id]

    def test_get_assessments_by_category_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            risk_category=PaymentProviderRiskAssessment.RiskCategory.SECURITY,
        )

        results = service.get_payment_provider_risk_assessments_by_category_service(
            PaymentProviderRiskAssessment.RiskCategory.SECURITY,
            assessment.payment_provider_id,
        )

        assert list(results.values_list("id", flat=True)) == [assessment.id]

    def test_get_assessments_requiring_attention_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(high_risk=True)

        results = service.get_payment_provider_risk_assessments_requiring_attention_service(
            assessment.payment_provider_id
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_overdue_assessments_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(overdue_review=True)

        results = service.get_overdue_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_expired_assessments_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = service.get_expired_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_pending_assessments_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(pending=True)

        results = service.get_pending_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert list(results.values_list("id", flat=True)) == [assessment.id]

    def test_get_under_review_assessments_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(under_review=True)

        results = service.get_payment_provider_risk_assessments_under_review_service(
            assessment.payment_provider_id
        )

        assert list(results.values_list("id", flat=True)) == [assessment.id]

    def test_get_approved_assessments_service(self):
        assessment = PaymentProviderRiskAssessmentFactory(approved=True)

        results = service.get_approved_payment_provider_risk_assessments_service(
            assessment.payment_provider_id
        )

        assert list(results.values_list("id", flat=True)) == [assessment.id]

    def test_get_assessments_by_compliance_record_service(self):
        results = service.get_payment_provider_risk_assessments_by_compliance_record_service(
            None
        )

        assert results.count() == PaymentProviderRiskAssessment.objects.filter(
            compliance_record__isnull=True
        ).count()

    def test_get_assessments_by_owner_service(self, assessment):
        results = service.get_payment_provider_risk_assessments_by_owner_service(
            None
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_assessments_by_assessor_service(self, assessment):
        results = service.get_payment_provider_risk_assessments_by_assessor_service(
            None
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_assessments_by_reviewer_service(self, assessment):
        results = service.get_payment_provider_risk_assessments_by_reviewer_service(
            None
        )

        assert assessment.id in results.values_list("id", flat=True)

    def test_get_assessment_by_reference_service(self, assessment):
        result = service.get_payment_provider_risk_assessment_by_reference_service(
            assessment.assessment_reference,
            assessment.payment_provider_id,
        )

        assert result.pk == assessment.pk

    def test_get_assessment_by_external_id_service(self, assessment):
        result = service.get_payment_provider_risk_assessment_by_external_id_service(
            assessment.external_id,
            assessment.payment_provider_id,
        )

        assert result.pk == assessment.pk

    def test_exists_service_by_id(self, assessment):
        assert service.payment_provider_risk_assessment_exists_service(
            assessment_id=assessment.id
        ) is True

    def test_exists_service_by_reference(self, assessment):
        assert service.payment_provider_risk_assessment_exists_service(
            assessment_reference=assessment.assessment_reference,
            payment_provider_id=assessment.payment_provider_id,
        ) is True

    def test_exists_service_returns_false_for_missing_record(self):
        assert service.payment_provider_risk_assessment_exists_service(
            external_id="missing-external-risk-id"
        ) is False

    def test_count_service(self, assessment):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
        )

        result = service.count_payment_provider_risk_assessments_service(
            payment_provider_id=assessment.payment_provider_id,
        )

        assert result == 2
        assert matching.payment_provider_id == assessment.payment_provider_id

    def test_count_service_applies_filters(self):
        assessment = PaymentProviderRiskAssessmentFactory(high_risk=True)

        result = service.count_payment_provider_risk_assessments_service(
            payment_provider_id=assessment.payment_provider_id,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        assert result == 1


class TestAssessmentStatistics:
    def test_statistics_return_expected_keys_and_counts(self):
        provider = PaymentProviderRiskAssessmentFactory().payment_provider

        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            inactive=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            pending=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            in_progress=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            under_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            approved=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            rejected=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            completed=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            expired_assessment=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            cancelled=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            low_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            medium_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            high_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            critical_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=provider,
            overdue_review=True,
        )

        statistics = service.get_payment_provider_risk_assessment_statistics(
            payment_provider_id=provider.pk
        )

        assert statistics["total"] == 15
        assert statistics["active"] == 14
        assert statistics["inactive"] == 1
        assert statistics["draft"] == 2
        assert statistics["pending"] == 1
        assert statistics["in_progress"] == 1
        assert statistics["under_review"] == 1
        assert statistics["approved"] == 1
        assert statistics["rejected"] == 1
        assert statistics["completed"] == 1
        assert statistics["expired"] == 1
        assert statistics["cancelled"] == 1
        assert statistics["low_risk"] == 1
        assert statistics["medium_risk"] == 1
        assert statistics["high_risk"] == 1
        assert statistics["critical_risk"] == 1
        assert statistics["requiring_attention"] >= 4
        assert statistics["overdue_for_review"] == 1
        assert statistics["expired_by_date"] == 1

    def test_statistics_can_be_scoped_to_provider(self):
        first = PaymentProviderRiskAssessmentFactory()
        PaymentProviderRiskAssessmentFactory(
            payment_provider=first.payment_provider,
        )
        PaymentProviderRiskAssessmentFactory()

        statistics = service.get_payment_provider_risk_assessment_statistics(
            payment_provider_id=first.payment_provider_id
        )

        assert statistics["total"] == 2

    def test_risk_distribution_includes_all_risk_levels(self):
        assessment = PaymentProviderRiskAssessmentFactory(low_risk=True)
        PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
            high_risk=True,
        )

        distribution = service.get_payment_provider_risk_assessment_risk_distribution(
            payment_provider_id=assessment.payment_provider_id
        )

        assert set(distribution) == set(
            PaymentProviderRiskAssessment.RiskLevel.values
        )
        assert distribution[PaymentProviderRiskAssessment.RiskLevel.LOW] == 1
        assert distribution[PaymentProviderRiskAssessment.RiskLevel.HIGH] == 1

    def test_status_distribution_includes_all_statuses(self):
        assessment = PaymentProviderRiskAssessmentFactory(pending=True)
        PaymentProviderRiskAssessmentFactory(
            payment_provider=assessment.payment_provider,
            in_progress=True,
        )

        distribution = service.get_payment_provider_risk_assessment_status_distribution(
            payment_provider_id=assessment.payment_provider_id
        )

        assert set(distribution) == set(
            PaymentProviderRiskAssessment.Status.values
        )
        assert distribution[PaymentProviderRiskAssessment.Status.PENDING] == 1
        assert distribution[PaymentProviderRiskAssessment.Status.IN_PROGRESS] == 1

    def test_risk_distribution_without_provider_scope(self):
        PaymentProviderRiskAssessmentFactory(low_risk=True)
        PaymentProviderRiskAssessmentFactory(high_risk=True)

        distribution = service.get_payment_provider_risk_assessment_risk_distribution()

        assert distribution[PaymentProviderRiskAssessment.RiskLevel.LOW] >= 1
        assert distribution[PaymentProviderRiskAssessment.RiskLevel.HIGH] >= 1

    def test_status_distribution_without_provider_scope(self):
        PaymentProviderRiskAssessmentFactory(pending=True)
        PaymentProviderRiskAssessmentFactory(approved=True)

        distribution = service.get_payment_provider_risk_assessment_status_distribution()

        assert distribution[PaymentProviderRiskAssessment.Status.PENDING] >= 1
        assert distribution[PaymentProviderRiskAssessment.Status.APPROVED] >= 1


class TestQuerysetService:
    def test_queryset_service_returns_queryset(self, assessment):
        queryset = service.get_payment_provider_risk_assessment_queryset_service()

        assert queryset.model is PaymentProviderRiskAssessment
        assert assessment.id in queryset.values_list("id", flat=True)

    def test_queryset_service_accepts_select_related(self, assessment):
        queryset = service.get_payment_provider_risk_assessment_queryset_service(
            select_related=("payment_provider",)
        )

        result = queryset.get(pk=assessment.pk)

        assert "payment_provider" in result._state.fields_cache

    def test_queryset_service_accepts_prefetch_related(self, assessment):
        queryset = service.get_payment_provider_risk_assessment_queryset_service(
            prefetch_related=("payment_provider__risk_assessments",)
        )

        result = queryset.get(pk=assessment.pk)

        assert "risk_assessments" in result.payment_provider._prefetched_objects_cache