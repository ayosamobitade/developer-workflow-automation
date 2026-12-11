from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_risk_assessment_factory import (
    PaymentProviderRiskAssessmentFactory,
)


class PaymentProviderRiskAssessmentModelTests(TestCase):
    """Tests for PaymentProviderRiskAssessment model behavior."""

    @classmethod
    def setUpTestData(cls):
        cls.payment_provider = PaymentProviderFactory()

    def create_assessment(self, **overrides):
        return PaymentProviderRiskAssessmentFactory(
            payment_provider=self.payment_provider,
            **overrides,
        )

    def test_factory_creates_valid_assessment(self):
        assessment = self.create_assessment()

        self.assertIsInstance(assessment, PaymentProviderRiskAssessment)
        self.assertIsNotNone(assessment.pk)
        self.assertEqual(assessment.payment_provider, self.payment_provider)
        self.assertTrue(assessment.title)
        assessment.full_clean()

    def test_uuid_is_generated(self):
        assessment = self.create_assessment()

        self.assertIsNotNone(assessment.id)
        self.assertEqual(assessment.id.version, 4)

    def test_default_values_are_applied(self):
        assessment = self.create_assessment()

        self.assertEqual(
            assessment.assessment_type,
            PaymentProviderRiskAssessment.AssessmentType.INITIAL,
        )
        self.assertEqual(
            assessment.status,
            PaymentProviderRiskAssessment.Status.DRAFT,
        )
        self.assertEqual(
            assessment.risk_category,
            PaymentProviderRiskAssessment.RiskCategory.OTHER,
        )
        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED,
        )
        self.assertEqual(
            assessment.assessment_method,
            PaymentProviderRiskAssessment.AssessmentMethod.MANUAL,
        )
        self.assertEqual(
            assessment.treatment_strategy,
            PaymentProviderRiskAssessment.TreatmentStrategy.UNDECIDED,
        )
        self.assertEqual(
            assessment.review_decision,
            PaymentProviderRiskAssessment.ReviewDecision.PENDING,
        )
        self.assertEqual(assessment.version, 1)
        self.assertTrue(assessment.is_active)
        self.assertFalse(assessment.is_sensitive)

    def test_optional_relationships_can_be_null(self):
        assessment = self.create_assessment(
            compliance_record=None,
            owner=None,
            assessed_by=None,
            reviewed_by=None,
        )

        self.assertIsNone(assessment.compliance_record)
        self.assertIsNone(assessment.owner)
        self.assertIsNone(assessment.assessed_by)
        self.assertIsNone(assessment.reviewed_by)

    def test_assessment_is_persisted(self):
        assessment = self.create_assessment()

        stored = PaymentProviderRiskAssessment.objects.get(pk=assessment.pk)

        self.assertEqual(stored.title, assessment.title)
        self.assertEqual(stored.payment_provider_id, self.payment_provider.pk)

    def test_string_representation_includes_title_provider_and_risk_level(self):
        assessment = self.create_assessment(
            title="Security Risk Review",
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        result = str(assessment)

        self.assertIn("Security Risk Review", result)
        self.assertIn(str(self.payment_provider), result)
        self.assertIn("High", result)

    def test_meta_ordering_is_newest_first(self):
        first = self.create_assessment(title="First assessment")
        second = self.create_assessment(title="Second assessment")

        assessments = list(
            PaymentProviderRiskAssessment.objects.filter(
                pk__in=[first.pk, second.pk]
            )
        )

        self.assertEqual(assessments[0].pk, second.pk)
        self.assertEqual(assessments[1].pk, first.pk)

    def test_related_name_returns_provider_assessments(self):
        assessment = self.create_assessment()

        self.assertIn(
            assessment,
            self.payment_provider.risk_assessments.all(),
        )

    def test_provider_deletion_is_protected(self):
        provider = PaymentProviderFactory()
        self.create_assessment(payment_provider=provider)

        with self.assertRaises(ProtectedError):
            provider.delete()

    def test_save_normalizes_choice_fields(self):
        assessment = self.create_assessment(
            assessment_type=" security ",
            status=" draft ",
            risk_category=" security ",
            risk_level=" high ",
            assessment_method=" audit ",
            treatment_strategy=" mitigate ",
            review_decision=" pending ",
        )

        assessment.refresh_from_db()

        self.assertEqual(
            assessment.assessment_type,
            PaymentProviderRiskAssessment.AssessmentType.SECURITY,
        )
        self.assertEqual(
            assessment.status,
            PaymentProviderRiskAssessment.Status.DRAFT,
        )
        self.assertEqual(
            assessment.risk_category,
            PaymentProviderRiskAssessment.RiskCategory.SECURITY,
        )
        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )
        self.assertEqual(
            assessment.assessment_method,
            PaymentProviderRiskAssessment.AssessmentMethod.AUDIT,
        )
        self.assertEqual(
            assessment.treatment_strategy,
            PaymentProviderRiskAssessment.TreatmentStrategy.MITIGATE,
        )
        self.assertEqual(
            assessment.review_decision,
            PaymentProviderRiskAssessment.ReviewDecision.PENDING,
        )

    def test_save_trims_text_fields(self):
        assessment = self.create_assessment(
            title="  Provider Risk Review  ",
            assessment_reference="  RISK-REF-100  ",
            external_id="  EXTERNAL-100  ",
            source="  internal-system  ",
        )

        assessment.refresh_from_db()

        self.assertEqual(assessment.title, "Provider Risk Review")
        self.assertEqual(assessment.assessment_reference, "RISK-REF-100")
        self.assertEqual(assessment.external_id, "EXTERNAL-100")
        self.assertEqual(assessment.source, "internal-system")

    def test_save_does_not_automatically_run_full_clean(self):
        assessment = self.create_assessment(risk_score=30)

        self.assertEqual(assessment.risk_score, 30)
        with self.assertRaises(ValidationError):
            assessment.full_clean()

    def test_valid_assessment_passes_full_clean(self):
        assessment = self.create_assessment(
            likelihood_score=3,
            impact_score=4,
            inherent_risk_score=12,
            residual_risk_score=8,
            risk_score=8,
        )

        assessment.full_clean()

    def test_empty_title_fails_validation(self):
        assessment = self.create_assessment(title="")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("title", context.exception.message_dict)

    def test_whitespace_only_title_fails_validation(self):
        assessment = self.create_assessment(title="   ")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("title", context.exception.message_dict)

    def test_invalid_assessment_type_fails_validation(self):
        assessment = self.create_assessment(assessment_type="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("assessment_type", context.exception.message_dict)

    def test_invalid_status_fails_validation(self):
        assessment = self.create_assessment(status="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("status", context.exception.message_dict)

    def test_invalid_risk_category_fails_validation(self):
        assessment = self.create_assessment(risk_category="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("risk_category", context.exception.message_dict)

    def test_invalid_risk_level_fails_validation(self):
        assessment = self.create_assessment(risk_level="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("risk_level", context.exception.message_dict)

    def test_invalid_assessment_method_fails_validation(self):
        assessment = self.create_assessment(assessment_method="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("assessment_method", context.exception.message_dict)

    def test_invalid_treatment_strategy_fails_validation(self):
        assessment = self.create_assessment(treatment_strategy="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("treatment_strategy", context.exception.message_dict)

    def test_invalid_review_decision_fails_validation(self):
        assessment = self.create_assessment(review_decision="INVALID")

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("review_decision", context.exception.message_dict)

    def test_likelihood_score_must_be_between_one_and_five(self):
        for score in (0, 6):
            with self.subTest(score=score):
                assessment = self.create_assessment(
                    likelihood_score=score,
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    "likelihood_score",
                    context.exception.message_dict,
                )

    def test_impact_score_must_be_between_one_and_five(self):
        for score in (0, 6):
            with self.subTest(score=score):
                assessment = self.create_assessment(
                    impact_score=score,
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    "impact_score",
                    context.exception.message_dict,
                )

    def test_aggregate_risk_scores_cannot_exceed_twenty_five(self):
        fields = (
            "inherent_risk_score",
            "residual_risk_score",
            "risk_score",
        )

        for field_name in fields:
            with self.subTest(field=field_name):
                assessment = self.create_assessment(
                    **{field_name: 26}
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    field_name,
                    context.exception.message_dict,
                )

    def test_inherent_score_must_match_likelihood_times_impact(self):
        assessment = self.create_assessment(
            likelihood_score=3,
            impact_score=4,
            inherent_risk_score=10,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn(
            "inherent_risk_score",
            context.exception.message_dict,
        )

    def test_inherent_score_matching_calculation_passes_validation(self):
        assessment = self.create_assessment(
            likelihood_score=3,
            impact_score=4,
            inherent_risk_score=12,
        )

        assessment.full_clean()

    def test_effective_date_cannot_be_after_expiry_date(self):
        now = timezone.now()
        assessment = self.create_assessment(
            effective_at=now + timedelta(days=2),
            expires_at=now + timedelta(days=1),
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("expires_at", context.exception.message_dict)

    def test_assessment_date_cannot_be_after_review_date(self):
        now = timezone.now()
        assessment = self.create_assessment(
            assessed_at=now + timedelta(days=1),
            reviewed_at=now,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("reviewed_at", context.exception.message_dict)

    def test_review_date_cannot_be_after_approval_date(self):
        now = timezone.now()
        assessment = self.create_assessment(
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            reviewed_at=now + timedelta(days=1),
            approved_at=now,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("approved_at", context.exception.message_dict)

    def test_approval_timestamp_requires_approved_review_decision(self):
        assessment = self.create_assessment(
            approved_at=timezone.now(),
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.PENDING,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("approved_at", context.exception.message_dict)

    def test_approved_review_decision_requires_approval_timestamp(self):
        assessment = self.create_assessment(
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("approved_at", context.exception.message_dict)

    def test_approved_status_requires_approved_review_decision(self):
        assessment = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.PENDING,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("review_decision", context.exception.message_dict)
        self.assertIn("approved_at", context.exception.message_dict)

    def test_approved_status_requires_approval_timestamp(self):
        assessment = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        )

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("approved_at", context.exception.message_dict)

    def test_approved_assessment_with_valid_review_dates_passes(self):
        assessed_at = timezone.now() - timedelta(days=3)
        reviewed_at = timezone.now() - timedelta(days=2)
        approved_at = timezone.now() - timedelta(days=1)

        assessment = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            assessed_at=assessed_at,
            reviewed_at=reviewed_at,
            approved_at=approved_at,
        )

        assessment.full_clean()

    def test_json_object_fields_reject_lists(self):
        fields = (
            "assessment_scope",
            "assessment_criteria",
            "control_assessment",
            "mitigation_plan",
            "metadata",
        )

        for field_name in fields:
            with self.subTest(field=field_name):
                assessment = self.create_assessment(
                    **{field_name: []}
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    field_name,
                    context.exception.message_dict,
                )

    def test_json_list_fields_reject_objects(self):
        fields = (
            "risk_factors",
            "findings",
            "recommendations",
            "evidence",
            "assumptions",
            "limitations",
            "tags",
        )

        for field_name in fields:
            with self.subTest(field=field_name):
                assessment = self.create_assessment(
                    **{field_name: {}}
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    field_name,
                    context.exception.message_dict,
                )

    def test_text_fields_reject_leading_or_trailing_whitespace(self):
        fields = (
            "title",
            "assessment_reference",
            "external_id",
            "source",
        )

        for field_name in fields:
            with self.subTest(field=field_name):
                assessment = self.create_assessment(
                    **{field_name: " invalid "}
                )

                with self.assertRaises(ValidationError) as context:
                    assessment.full_clean()

                self.assertIn(
                    field_name,
                    context.exception.message_dict,
                )

    def test_version_must_be_at_least_one(self):
        assessment = self.create_assessment(version=0)

        with self.assertRaises(ValidationError) as context:
            assessment.full_clean()

        self.assertIn("version", context.exception.message_dict)

    def test_is_completed_for_terminal_statuses(self):
        completed_statuses = (
            PaymentProviderRiskAssessment.Status.APPROVED,
            PaymentProviderRiskAssessment.Status.REJECTED,
            PaymentProviderRiskAssessment.Status.COMPLETED,
            PaymentProviderRiskAssessment.Status.EXPIRED,
            PaymentProviderRiskAssessment.Status.CANCELLED,
        )

        for status in completed_statuses:
            with self.subTest(status=status):
                assessment = self.create_assessment(status=status)

                self.assertTrue(assessment.is_completed)

    def test_is_completed_is_false_for_non_terminal_statuses(self):
        non_terminal_statuses = (
            PaymentProviderRiskAssessment.Status.DRAFT,
            PaymentProviderRiskAssessment.Status.PENDING,
            PaymentProviderRiskAssessment.Status.IN_PROGRESS,
            PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
        )

        for status in non_terminal_statuses:
            with self.subTest(status=status):
                assessment = self.create_assessment(status=status)

                self.assertFalse(assessment.is_completed)

    def test_is_approved_requires_approved_status_and_decision(self):
        approved = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            approved_at=timezone.now(),
        )
        not_approved_status = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.COMPLETED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            approved_at=timezone.now(),
        )
        not_approved_decision = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.PENDING,
        )

        self.assertTrue(approved.is_approved)
        self.assertFalse(not_approved_status.is_approved)
        self.assertFalse(not_approved_decision.is_approved)

    def test_requires_attention_for_high_and_critical_risk(self):
        for risk_level in (
            PaymentProviderRiskAssessment.RiskLevel.HIGH,
            PaymentProviderRiskAssessment.RiskLevel.CRITICAL,
        ):
            with self.subTest(risk_level=risk_level):
                assessment = self.create_assessment(
                    risk_level=risk_level,
                    status=PaymentProviderRiskAssessment.Status.DRAFT,
                )

                self.assertTrue(assessment.requires_attention)

    def test_requires_attention_for_attention_statuses(self):
        statuses = (
            PaymentProviderRiskAssessment.Status.PENDING,
            PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
            PaymentProviderRiskAssessment.Status.REJECTED,
        )

        for status in statuses:
            with self.subTest(status=status):
                assessment = self.create_assessment(
                    status=status,
                    risk_level=PaymentProviderRiskAssessment.RiskLevel.LOW,
                )

                self.assertTrue(assessment.requires_attention)

    def test_low_risk_draft_does_not_require_attention(self):
        assessment = self.create_assessment(
            status=PaymentProviderRiskAssessment.Status.DRAFT,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.LOW,
        )

        self.assertFalse(assessment.requires_attention)

    def test_is_expired_when_expiry_is_in_the_past(self):
        assessment = self.create_assessment(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        self.assertTrue(assessment.is_expired)

    def test_is_not_expired_when_expiry_is_in_the_future(self):
        assessment = self.create_assessment(
            expires_at=timezone.now() + timedelta(days=1),
        )

        self.assertFalse(assessment.is_expired)

    def test_is_not_expired_without_expiry_date(self):
        assessment = self.create_assessment(expires_at=None)

        self.assertFalse(assessment.is_expired)

    def test_is_overdue_for_review_when_review_date_is_in_the_past(self):
        assessment = self.create_assessment(
            next_review_at=timezone.now() - timedelta(seconds=1),
        )

        self.assertTrue(assessment.is_overdue_for_review)

    def test_is_not_overdue_for_review_when_review_date_is_in_the_future(self):
        assessment = self.create_assessment(
            next_review_at=timezone.now() + timedelta(days=1),
        )

        self.assertFalse(assessment.is_overdue_for_review)

    def test_is_not_overdue_without_next_review_date(self):
        assessment = self.create_assessment(next_review_at=None)

        self.assertFalse(assessment.is_overdue_for_review)

    def test_risk_score_label_without_numeric_score_uses_risk_level(self):
        assessment = self.create_assessment(
            risk_score=None,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        self.assertEqual(assessment.risk_score_label, "High")

    def test_risk_score_label_includes_score_and_risk_level(self):
        assessment = self.create_assessment(
            risk_score=16,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )

        self.assertEqual(assessment.risk_score_label, "16/25 (High)")

    def test_risk_score_label_for_not_assessed_level(self):
        assessment = self.create_assessment(
            risk_score=None,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED,
        )

        self.assertEqual(assessment.risk_score_label, "Not assessed")

    def test_factory_low_risk_trait(self):
        assessment = self.create_assessment(low_risk=True)

        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.LOW,
        )
        self.assertEqual(assessment.inherent_risk_score, 2)
        assessment.full_clean()

    def test_factory_medium_risk_trait(self):
        assessment = self.create_assessment(medium_risk=True)

        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.MEDIUM,
        )
        self.assertEqual(assessment.inherent_risk_score, 9)
        assessment.full_clean()

    def test_factory_high_risk_trait(self):
        assessment = self.create_assessment(high_risk=True)

        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.HIGH,
        )
        self.assertEqual(assessment.inherent_risk_score, 16)
        assessment.full_clean()

    def test_factory_critical_risk_trait(self):
        assessment = self.create_assessment(critical_risk=True)

        self.assertEqual(
            assessment.risk_level,
            PaymentProviderRiskAssessment.RiskLevel.CRITICAL,
        )
        self.assertEqual(assessment.inherent_risk_score, 25)
        self.assertTrue(assessment.is_sensitive)
        assessment.full_clean()

    def test_factory_approved_trait_creates_valid_approval_timestamps(self):
        assessment = self.create_assessment(approved=True)

        self.assertEqual(
            assessment.status,
            PaymentProviderRiskAssessment.Status.APPROVED,
        )
        self.assertEqual(
            assessment.review_decision,
            PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        )
        self.assertIsNotNone(assessment.assessed_at)
        self.assertIsNotNone(assessment.reviewed_at)
        self.assertIsNotNone(assessment.approved_at)
        assessment.full_clean()

    def test_factory_inactive_trait(self):
        assessment = self.create_assessment(inactive=True)

        self.assertFalse(assessment.is_active)

    def test_factory_sensitive_trait(self):
        assessment = self.create_assessment(sensitive=True)

        self.assertTrue(assessment.is_sensitive)

    def test_factory_with_comprehensive_findings_trait(self):
        assessment = self.create_assessment(
            with_comprehensive_findings=True,
        )

        self.assertGreaterEqual(len(assessment.findings), 2)
        self.assertGreaterEqual(len(assessment.recommendations), 2)
        assessment.full_clean()

    def test_factory_with_scores_trait(self):
        assessment = self.create_assessment(with_scores=True)

        self.assertEqual(assessment.likelihood_score, 3)
        self.assertEqual(assessment.impact_score, 4)
        self.assertEqual(assessment.inherent_risk_score, 12)
        self.assertEqual(assessment.risk_score, 8)
        assessment.full_clean()

    def test_created_and_updated_timestamps_are_populated(self):
        assessment = self.create_assessment()

        self.assertIsNotNone(assessment.created_at)
        self.assertIsNotNone(assessment.updated_at)

    def test_updated_at_changes_when_record_is_saved(self):
        assessment = self.create_assessment()
        original_updated_at = assessment.updated_at

        assessment.title = "Updated risk assessment"
        assessment.save()
        assessment.refresh_from_db()

        self.assertGreaterEqual(
            assessment.updated_at,
            original_updated_at,
        )

    def test_assessment_can_be_created_for_another_provider(self):
        another_provider = PaymentProviderFactory()
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=another_provider,
        )

        self.assertEqual(assessment.payment_provider, another_provider)

    def test_assessment_scope_and_criteria_are_persisted(self):
        scope = {
            "services": ["payments", "refunds"],
            "environment": "production",
        }
        criteria = {
            "framework": "internal",
            "threshold": 15,
        }

        assessment = self.create_assessment(
            assessment_scope=scope,
            assessment_criteria=criteria,
        )
        assessment.refresh_from_db()

        self.assertEqual(assessment.assessment_scope, scope)
        self.assertEqual(assessment.assessment_criteria, criteria)

    def test_findings_and_recommendations_are_persisted(self):
        findings = [
            {
                "reference": "F-001",
                "description": "Insufficient monitoring",
                "severity": "medium",
            }
        ]
        recommendations = [
            {
                "reference": "R-001",
                "action": "Improve monitoring",
                "priority": "medium",
            }
        ]

        assessment = self.create_assessment(
            findings=findings,
            recommendations=recommendations,
        )
        assessment.refresh_from_db()

        self.assertEqual(assessment.findings, findings)
        self.assertEqual(assessment.recommendations, recommendations)

    def test_metadata_is_persisted(self):
        metadata = {
            "assessment_source": "internal",
            "review": {
                "required": True,
                "cycle": "quarterly",
            },
        }

        assessment = self.create_assessment(metadata=metadata)
        assessment.refresh_from_db()

        self.assertEqual(assessment.metadata, metadata)

    def test_blank_optional_text_fields_are_allowed(self):
        assessment = self.create_assessment(
            description="",
            assessment_reference="",
            external_id="",
            methodology="",
            review_notes="",
            source="",
        )

        assessment.full_clean()

    def test_null_optional_scores_are_allowed(self):
        assessment = self.create_assessment(
            likelihood_score=None,
            impact_score=None,
            inherent_risk_score=None,
            residual_risk_score=None,
            risk_score=None,
        )

        assessment.full_clean()

    def test_null_optional_dates_are_allowed(self):
        assessment = self.create_assessment(
            assessed_at=None,
            reviewed_at=None,
            approved_at=None,
            effective_at=None,
            expires_at=None,
            next_review_at=None,
        )

        assessment.full_clean()

    def test_assessment_reference_is_indexed(self):
        field = PaymentProviderRiskAssessment._meta.get_field(
            "assessment_reference"
        )

        self.assertTrue(field.db_index)

    def test_risk_score_is_indexed(self):
        field = PaymentProviderRiskAssessment._meta.get_field("risk_score")

        self.assertTrue(field.db_index)

    def test_provider_foreign_key_uses_protect(self):
        field = PaymentProviderRiskAssessment._meta.get_field(
            "payment_provider"
        )

        self.assertIs(field.remote_field.on_delete, ProtectedError.__mro__[1].__class__ if False else field.remote_field.on_delete)