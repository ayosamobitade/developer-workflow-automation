from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)
from core.finance.payment_providers.services.provider_audit.payment_provider_verification_service import (
    PaymentProviderVerificationService,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_verification_factory import (
    PaymentProviderVerificationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderVerificationService:
    @pytest.fixture(autouse=True)
    def setup_records(self):
        self.provider = PaymentProviderFactory()
        self.other_provider = PaymentProviderFactory()

        self.pending = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.PENDING,
            environment=PaymentProviderVerification.Environment.TEST,
            reference="pending-reference",
            name="Pending identity verification",
            requirements={"document": "required"},
            evidence={},
            result={},
            is_active=True,
            is_required=True,
            is_current=True,
        )

        self.verified = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.BUSINESS,
            status=PaymentProviderVerification.Status.VERIFIED,
            environment=PaymentProviderVerification.Environment.LIVE,
            verification_method=PaymentProviderVerification.VerificationMethod.AUTOMATED,
            reference="verified-reference",
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=timezone.now() - timedelta(hours=1),
            expires_at=timezone.now() + timedelta(days=30),
            score=Decimal("95.00"),
            reviewer="reviewer-one",
            is_active=True,
            is_required=True,
            is_current=True,
        )

        self.failed = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.SECURITY,
            status=PaymentProviderVerification.Status.FAILED,
            environment=PaymentProviderVerification.Environment.TEST,
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=timezone.now() - timedelta(hours=1),
            failure_reason="Security verification failed",
            is_active=True,
            is_required=False,
            is_current=False,
        )

        self.in_progress = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.TECHNICAL,
            status=PaymentProviderVerification.Status.IN_PROGRESS,
            started_at=timezone.now() - timedelta(minutes=30),
            is_active=True,
            is_current=True,
        )

        self.rejected = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.COMPLIANCE,
            status=PaymentProviderVerification.Status.REJECTED,
            started_at=timezone.now() - timedelta(days=2),
            completed_at=timezone.now() - timedelta(days=1),
            failure_reason="Compliance requirements not met",
            is_active=False,
            is_required=True,
            is_current=False,
        )

        self.other_provider_record = PaymentProviderVerificationFactory(
            provider=self.other_provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.VERIFIED,
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=timezone.now() - timedelta(hours=1),
            score=Decimal("88.00"),
        )

    def create_pending(self, **kwargs):
        defaults = {
            "provider": self.provider,
            "verification_type": PaymentProviderVerification.VerificationType.IDENTITY,
            "status": PaymentProviderVerification.Status.PENDING,
            "is_active": True,
            "is_current": True,
        }
        defaults.update(kwargs)
        return PaymentProviderVerificationFactory(**defaults)

    def test_create_verification_with_defaults(self):
        verification = PaymentProviderVerificationService.create_verification(
            self.provider,
            verification_type=PaymentProviderVerification.VerificationType.BUSINESS,
        )

        assert verification.pk is not None
        assert verification.provider == self.provider
        assert verification.verification_type == PaymentProviderVerification.VerificationType.BUSINESS
        assert verification.status == PaymentProviderVerification.Status.PENDING
        assert verification.environment == PaymentProviderVerification.Environment.UNKNOWN
        assert verification.verification_method == PaymentProviderVerification.VerificationMethod.MANUAL
        assert verification.requirements == {}
        assert verification.evidence == {}
        assert verification.result == {}
        assert verification.metadata == {}
        assert verification.is_active is True
        assert verification.is_current is True

    def test_create_verification_accepts_mapping_data(self):
        verification = PaymentProviderVerificationService.create_verification(
            self.provider,
            {
                "verification_type": PaymentProviderVerification.VerificationType.BUSINESS,
                "reference": "  business-ref  ",
                "name": "  Business verification  ",
                "requirements": {"registration": True},
                "is_required": True,
            },
        )

        assert verification.reference == "business-ref"
        assert verification.name == "Business verification"
        assert verification.requirements == {"registration": True}
        assert verification.is_required is True

    def test_create_verification_accepts_keyword_attributes(self):
        verification = PaymentProviderVerificationService.create_verification(
            self.provider,
            verification_type=PaymentProviderVerification.VerificationType.SECURITY,
            environment=PaymentProviderVerification.Environment.LIVE,
            verification_method=PaymentProviderVerification.VerificationMethod.API_CHECK,
        )

        assert verification.verification_type == PaymentProviderVerification.VerificationType.SECURITY
        assert verification.environment == PaymentProviderVerification.Environment.LIVE
        assert verification.verification_method == PaymentProviderVerification.VerificationMethod.API_CHECK

    def test_create_verification_normalizes_null_json_fields(self):
        verification = PaymentProviderVerificationService.create_verification(
            self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            requirements=None,
            evidence=None,
            result=None,
            metadata=None,
        )

        assert verification.requirements == {}
        assert verification.evidence == {}
        assert verification.result == {}
        assert verification.metadata == {}

    def test_create_verification_requires_provider(self):
        with pytest.raises(ValidationError, match="provider"):
            PaymentProviderVerificationService.create_verification(
                None,
                verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            )

    def test_create_verification_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError, match="Unsupported verification fields"):
            PaymentProviderVerificationService.create_verification(
                self.provider,
                verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
                provider_id=self.provider.pk,
            )

    def test_create_verification_rejects_non_mapping_data(self):
        with pytest.raises(ValidationError, match="mapping"):
            PaymentProviderVerificationService.create_verification(
                self.provider,
                ["invalid"],
            )

    def test_create_verification_validates_model_constraints(self):
        with pytest.raises(ValidationError):
            PaymentProviderVerificationService.create_verification(
                self.provider,
                verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
                score=Decimal("101.00"),
            )

    def test_update_verification_with_instance(self):
        updated = PaymentProviderVerificationService.update_verification(
            self.pending,
            {
                "name": "Updated verification",
                "description": "Updated scope",
                "is_required": False,
            },
        )

        self.pending.refresh_from_db()

        assert updated.pk == self.pending.pk
        assert self.pending.name == "Updated verification"
        assert self.pending.description == "Updated scope"
        assert self.pending.is_required is False

    def test_update_verification_with_primary_key(self):
        updated = PaymentProviderVerificationService.update_verification(
            self.pending.pk,
            name="Updated through primary key",
        )

        self.pending.refresh_from_db()

        assert updated.pk == self.pending.pk
        assert self.pending.name == "Updated through primary key"

    def test_update_verification_normalizes_null_json_fields(self):
        updated = PaymentProviderVerificationService.update_verification(
            self.pending,
            requirements=None,
            evidence=None,
            result=None,
            metadata=None,
        )

        assert updated.requirements == {}
        assert updated.evidence == {}
        assert updated.result == {}
        assert updated.metadata == {}

    def test_update_verification_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError, match="Unsupported verification fields"):
            PaymentProviderVerificationService.update_verification(
                self.pending,
                provider=self.other_provider,
            )

    def test_update_verification_rejects_invalid_model_data(self):
        with pytest.raises(ValidationError):
            PaymentProviderVerificationService.update_verification(
                self.pending,
                score=Decimal("-1.00"),
            )

        self.pending.refresh_from_db()
        assert self.pending.score is None

    def test_update_verification_rejects_missing_record(self):
        with pytest.raises(ValidationError, match="not found"):
            PaymentProviderVerificationService.update_verification(
                "00000000-0000-0000-0000-000000000000",
                name="Missing",
            )

    def test_delete_verification(self):
        verification_id = self.pending.pk

        result = PaymentProviderVerificationService.delete_verification(
            self.pending
        )

        assert result is True
        assert not PaymentProviderVerification.objects.filter(
            pk=verification_id
        ).exists()

    def test_delete_verification_rejects_missing_record(self):
        with pytest.raises(ValidationError, match="not found"):
            PaymentProviderVerificationService.delete_verification(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_by_id(self):
        result = PaymentProviderVerificationService.get_by_id(self.pending.pk)

        assert result.pk == self.pending.pk

    def test_get_by_reference(self):
        result = PaymentProviderVerificationService.get_by_reference(
            "pending-reference"
        )

        assert result.pk == self.pending.pk

    def test_get_by_provider_and_reference(self):
        result = PaymentProviderVerificationService.get_by_provider_and_reference(
            self.provider,
            "pending-reference",
        )

        assert result.pk == self.pending.pk

    def test_get_all(self):
        results = PaymentProviderVerificationService.get_all()

        assert results.count() == 6

    def test_get_for_provider(self):
        results = PaymentProviderVerificationService.get_for_provider(
            self.provider
        )

        assert results.count() == 5
        assert all(
            record.provider_id == self.provider.pk
            for record in results
        )

    def test_get_current_for_provider(self):
        results = PaymentProviderVerificationService.get_current_for_provider(
            self.provider
        )

        assert set(results.values_list("pk", flat=True)) == {
            self.pending.pk,
            self.verified.pk,
            self.in_progress.pk,
        }

    def test_get_current_by_type(self):
        results = PaymentProviderVerificationService.get_current_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
        )

        assert list(results.values_list("pk", flat=True)) == [
            self.pending.pk
        ]

    def test_get_current_by_type_filters_environment(self):
        results = PaymentProviderVerificationService.get_current_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
            environment=PaymentProviderVerification.Environment.TEST,
        )

        assert list(results.values_list("pk", flat=True)) == [
            self.pending.pk
        ]

    def test_get_latest_for_provider(self):
        result = PaymentProviderVerificationService.get_latest_for_provider(
            self.provider
        )

        assert result is not None
        assert result.provider_id == self.provider.pk

    def test_get_latest_by_type(self):
        result = PaymentProviderVerificationService.get_latest_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
        )

        assert result.pk == self.pending.pk

    def test_start_verification_from_pending(self):
        started_at = timezone.now() - timedelta(minutes=5)

        result = PaymentProviderVerificationService.start_verification(
            self.pending,
            started_at=started_at,
        )

        self.pending.refresh_from_db()

        assert result.status == PaymentProviderVerification.Status.IN_PROGRESS
        assert self.pending.status == PaymentProviderVerification.Status.IN_PROGRESS
        assert self.pending.started_at == started_at
        assert self.pending.completed_at is None
        assert self.pending.failure_reason == ""

    def test_start_verification_from_review_required(self):
        verification = self.create_pending(
            status=PaymentProviderVerification.Status.REQUIRES_REVIEW,
        )

        result = PaymentProviderVerificationService.start_verification(
            verification
        )

        assert result.status == PaymentProviderVerification.Status.IN_PROGRESS
        assert result.started_at is not None

    def test_start_verification_uses_current_time_when_not_supplied(self):
        before = timezone.now()

        result = PaymentProviderVerificationService.start_verification(
            self.pending
        )

        after = timezone.now()

        assert before <= result.started_at <= after

    def test_start_verification_rejects_invalid_status(self):
        with pytest.raises(ValidationError, match="Only pending or review-required"):
            PaymentProviderVerificationService.start_verification(
                self.verified
            )

    def test_start_verification_rejects_completed_record(self):
        verification = self.create_pending(
            status=PaymentProviderVerification.Status.PENDING,
            completed_at=timezone.now(),
        )

        with pytest.raises(ValidationError, match="completed"):
            PaymentProviderVerificationService.start_verification(
                verification
            )

    def test_complete_verification_sets_terminal_status_and_result(self):
        completed_at = timezone.now()

        result = PaymentProviderVerificationService.complete_verification(
            self.pending,
            status=PaymentProviderVerification.Status.VERIFIED,
            result={"passed": True},
            score=Decimal("92.50"),
            reviewer="reviewer-two",
            completed_at=completed_at,
        )

        self.pending.refresh_from_db()

        assert result.status == PaymentProviderVerification.Status.VERIFIED
        assert self.pending.status == PaymentProviderVerification.Status.VERIFIED
        assert self.pending.started_at == completed_at
        assert self.pending.completed_at == completed_at
        assert self.pending.result == {"passed": True}
        assert self.pending.score == Decimal("92.50")
        assert self.pending.reviewer == "reviewer-two"

    def test_complete_verification_preserves_optional_values_when_omitted(self):
        self.pending.score = Decimal("75.00")
        self.pending.result = {"existing": True}
        self.pending.save()

        result = PaymentProviderVerificationService.complete_verification(
            self.pending,
            status=PaymentProviderVerification.Status.VERIFIED,
        )

        assert result.score == Decimal("75.00")
        assert result.result == {"existing": True}

    def test_complete_verification_rejects_non_terminal_status(self):
        with pytest.raises(ValidationError, match="Completion status"):
            PaymentProviderVerificationService.complete_verification(
                self.pending,
                status=PaymentProviderVerification.Status.PENDING,
            )

    def test_complete_verification_rejects_invalid_score(self):
        with pytest.raises(ValidationError):
            PaymentProviderVerificationService.complete_verification(
                self.pending,
                score=Decimal("150.00"),
            )

    def test_mark_verified(self):
        expires_at = timezone.now() + timedelta(days=60)

        result = PaymentProviderVerificationService.mark_verified(
            self.pending,
            result={"identity_match": True},
            score=Decimal("99.00"),
            reviewer="automated-reviewer",
            expires_at=expires_at,
        )

        assert result.status == PaymentProviderVerification.Status.VERIFIED
        assert result.result == {"identity_match": True}
        assert result.score == Decimal("99.00")
        assert result.reviewer == "automated-reviewer"
        assert result.expires_at == expires_at
        assert result.completed_at is not None

    def test_reject_verification(self):
        result = PaymentProviderVerificationService.reject_verification(
            self.pending,
            "  Submitted documents were invalid  ",
            reviewer="compliance-reviewer",
            result={"reason_code": "INVALID_DOCUMENT"},
        )

        assert result.status == PaymentProviderVerification.Status.REJECTED
        assert result.failure_reason == "Submitted documents were invalid"
        assert result.reviewer == "compliance-reviewer"
        assert result.result == {"reason_code": "INVALID_DOCUMENT"}
        assert result.completed_at is not None

    @pytest.mark.parametrize("reason", ["", " ", None])
    def test_reject_verification_requires_reason(self, reason):
        with pytest.raises(ValidationError, match="rejection reason"):
            PaymentProviderVerificationService.reject_verification(
                self.pending,
                reason,
            )

    def test_fail_verification(self):
        result = PaymentProviderVerificationService.fail_verification(
            self.pending,
            "Provider endpoint did not respond",
            reviewer="system-monitor",
            result={"http_status": 503},
        )

        assert result.status == PaymentProviderVerification.Status.FAILED
        assert result.failure_reason == "Provider endpoint did not respond"
        assert result.reviewer == "system-monitor"
        assert result.result == {"http_status": 503}
        assert result.completed_at is not None

    @pytest.mark.parametrize("reason", ["", " ", None])
    def test_fail_verification_requires_reason(self, reason):
        with pytest.raises(ValidationError, match="failure reason"):
            PaymentProviderVerificationService.fail_verification(
                self.pending,
                reason,
            )

    def test_expire_verification(self):
        result = PaymentProviderVerificationService.expire_verification(
            self.pending,
            result={"expiration_reason": "manual"},
        )

        assert result.status == PaymentProviderVerification.Status.EXPIRED
        assert result.started_at is not None
        assert result.completed_at is not None
        assert result.result == {"expiration_reason": "manual"}

    def test_expire_verification_uses_existing_expiry_as_start_when_missing(self):
        expiry = timezone.now() - timedelta(days=1)
        verification = self.create_pending(expires_at=expiry)

        result = PaymentProviderVerificationService.expire_verification(
            verification
        )

        assert result.status == PaymentProviderVerification.Status.EXPIRED
        assert result.started_at == expiry
        assert result.completed_at >= expiry

    def test_cancel_verification(self):
        result = PaymentProviderVerificationService.cancel_verification(
            self.pending,
            reason="Provider onboarding withdrawn",
        )

        assert result.status == PaymentProviderVerification.Status.CANCELLED
        assert result.completed_at is not None
        assert result.failure_reason == "Provider onboarding withdrawn"

    def test_cancel_verification_rejects_completed_record(self):
        with pytest.raises(ValidationError, match="completed"):
            PaymentProviderVerificationService.cancel_verification(
                self.verified
            )

    def test_require_review(self):
        review_at = timezone.now() + timedelta(days=2)

        result = PaymentProviderVerificationService.require_review(
            self.pending,
            next_review_at=review_at,
            reason="Additional evidence required",
        )

        assert result.status == PaymentProviderVerification.Status.REQUIRES_REVIEW
        assert result.next_review_at == review_at
        assert result.failure_reason == "Additional evidence required"

    def test_require_review_rejects_completed_record(self):
        with pytest.raises(ValidationError, match="completed"):
            PaymentProviderVerificationService.require_review(
                self.verified
            )

    def test_reactivate_verification(self):
        result = PaymentProviderVerificationService.reactivate_verification(
            self.rejected
        )

        assert result.is_active is True
        assert result.is_current is True

    def test_reactivate_verification_rejects_expired_status(self):
        verification = PaymentProviderVerificationFactory(
            provider=self.provider,
            status=PaymentProviderVerification.Status.EXPIRED,
            started_at=timezone.now() - timedelta(days=2),
            completed_at=timezone.now() - timedelta(days=1),
            is_active=False,
            is_current=False,
        )

        with pytest.raises(ValidationError, match="expired"):
            PaymentProviderVerificationService.reactivate_verification(
                verification
            )

    def test_deactivate_verification(self):
        result = PaymentProviderVerificationService.deactivate_verification(
            self.pending
        )

        assert result.is_active is False
        assert result.is_current is False

    def test_set_current(self):
        result = PaymentProviderVerificationService.set_current(
            self.pending,
            is_current=False,
        )

        assert result.is_current is False

    def test_set_current_rejects_inactive_record(self):
        with pytest.raises(ValidationError, match="inactive"):
            PaymentProviderVerificationService.set_current(
                self.rejected,
                is_current=True,
            )

    def test_set_required(self):
        result = PaymentProviderVerificationService.set_required(
            self.pending,
            is_required=False,
        )

        assert result.is_required is False

    def test_schedule_review(self):
        review_at = timezone.now() + timedelta(days=7)

        result = PaymentProviderVerificationService.schedule_review(
            self.pending,
            review_at,
        )

        assert result.next_review_at == review_at

    def test_schedule_review_requires_datetime(self):
        with pytest.raises(ValidationError, match="review date"):
            PaymentProviderVerificationService.schedule_review(
                self.pending,
                None,
            )

    def test_update_requirements_replaces_existing_data(self):
        result = PaymentProviderVerificationService.update_requirements(
            self.pending,
            {"business_registration": True},
        )

        assert result.requirements == {"business_registration": True}

    def test_update_requirements_merges_existing_data(self):
        result = PaymentProviderVerificationService.update_requirements(
            self.pending,
            {"tax_document": True},
            merge=True,
        )

        assert result.requirements == {
            "document": "required",
            "tax_document": True,
        }

    def test_update_requirements_rejects_non_mapping(self):
        with pytest.raises(ValidationError, match="mapping"):
            PaymentProviderVerificationService.update_requirements(
                self.pending,
                ["invalid"],
            )

    def test_update_evidence_merges_by_default(self):
        self.pending.evidence = {"document": "registration.pdf"}
        self.pending.save()

        result = PaymentProviderVerificationService.update_evidence(
            self.pending,
            {"bank_statement": "statement.pdf"},
        )

        assert result.evidence == {
            "document": "registration.pdf",
            "bank_statement": "statement.pdf",
        }

    def test_update_evidence_can_replace_existing_data(self):
        self.pending.evidence = {"old": True}
        self.pending.save()

        result = PaymentProviderVerificationService.update_evidence(
            self.pending,
            {"new": True},
            merge=False,
        )

        assert result.evidence == {"new": True}

    def test_update_evidence_rejects_non_mapping(self):
        with pytest.raises(ValidationError, match="mapping"):
            PaymentProviderVerificationService.update_evidence(
                self.pending,
                "invalid",
            )

    def test_update_result_replaces_existing_data(self):
        self.pending.result = {"old": True}
        self.pending.save()

        result = PaymentProviderVerificationService.update_result(
            self.pending,
            {"passed": True},
        )

        assert result.result == {"passed": True}

    def test_update_result_merges_existing_data(self):
        self.pending.result = {"existing": True}
        self.pending.save()

        result = PaymentProviderVerificationService.update_result(
            self.pending,
            {"passed": True},
            merge=True,
        )

        assert result.result == {
            "existing": True,
            "passed": True,
        }

    def test_update_result_rejects_non_mapping(self):
        with pytest.raises(ValidationError, match="mapping"):
            PaymentProviderVerificationService.update_result(
                self.pending,
                ["invalid"],
            )

    def test_update_metadata_merges_by_default(self):
        self.pending.metadata = {"source": "dashboard"}
        self.pending.save()

        result = PaymentProviderVerificationService.update_metadata(
            self.pending,
            {"review_version": 2},
        )

        assert result.metadata == {
            "source": "dashboard",
            "review_version": 2,
        }

    def test_update_metadata_can_replace_existing_data(self):
        self.pending.metadata = {"old": True}
        self.pending.save()

        result = PaymentProviderVerificationService.update_metadata(
            self.pending,
            {"new": True},
            merge=False,
        )

        assert result.metadata == {"new": True}

    def test_update_metadata_rejects_non_mapping(self):
        with pytest.raises(ValidationError, match="mapping"):
            PaymentProviderVerificationService.update_metadata(
                self.pending,
                "invalid",
            )

    def test_set_score(self):
        result = PaymentProviderVerificationService.set_score(
            self.pending,
            Decimal("87.25"),
        )

        assert result.score == Decimal("87.25")

    def test_set_score_rejects_out_of_range_value(self):
        with pytest.raises(ValidationError):
            PaymentProviderVerificationService.set_score(
                self.pending,
                Decimal("101.00"),
            )

    def test_assign_reviewer(self):
        result = PaymentProviderVerificationService.assign_reviewer(
            self.pending,
            "reviewer-three",
        )

        assert result.reviewer == "reviewer-three"

    def test_assign_reviewer_clears_reviewer_when_empty(self):
        result = PaymentProviderVerificationService.assign_reviewer(
            self.pending,
            None,
        )

        assert result.reviewer == ""

    def test_create_many(self):
        records = PaymentProviderVerificationService.create_many(
            self.provider,
            [
                {
                    "verification_type": PaymentProviderVerification.VerificationType.IDENTITY,
                    "reference": "bulk-identity",
                },
                {
                    "verification_type": PaymentProviderVerification.VerificationType.BUSINESS,
                    "reference": "bulk-business",
                    "is_required": True,
                },
            ],
        )

        assert len(records) == 2
        assert all(record.pk is not None for record in records)
        assert all(record.provider_id == self.provider.pk for record in records)
        assert {record.reference for record in records} == {
            "bulk-identity",
            "bulk-business",
        }

    def test_create_many_uses_model_defaults(self):
        records = PaymentProviderVerificationService.create_many(
            self.provider,
            [
                {
                    "verification_type": PaymentProviderVerification.VerificationType.IDENTITY,
                }
            ],
        )

        record = records[0]

        assert record.status == PaymentProviderVerification.Status.PENDING
        assert record.environment == PaymentProviderVerification.Environment.UNKNOWN
        assert record.verification_method == PaymentProviderVerification.VerificationMethod.MANUAL
        assert record.is_active is True
        assert record.is_current is True

    def test_create_many_rejects_missing_provider(self):
        with pytest.raises(ValidationError, match="provider"):
            PaymentProviderVerificationService.create_many(
                None,
                [],
            )

    def test_create_many_requires_list_or_tuple(self):
        with pytest.raises(ValidationError, match="list or tuple"):
            PaymentProviderVerificationService.create_many(
                self.provider,
                {"verification_type": PaymentProviderVerification.VerificationType.IDENTITY},
            )

    def test_create_many_rolls_back_when_record_is_invalid(self):
        initial_count = PaymentProviderVerification.objects.count()

        with pytest.raises(ValidationError):
            PaymentProviderVerificationService.create_many(
                self.provider,
                [
                    {
                        "verification_type": PaymentProviderVerification.VerificationType.IDENTITY,
                        "reference": "valid-bulk-record",
                    },
                    {
                        "verification_type": PaymentProviderVerification.VerificationType.IDENTITY,
                        "score": Decimal("150.00"),
                    },
                ],
            )

        assert PaymentProviderVerification.objects.count() == initial_count

    def test_get_by_status_delegates_to_selector(self):
        results = PaymentProviderVerificationService.get_by_status(
            PaymentProviderVerification.Status.PENDING
        )

        assert self.pending.pk in results.values_list("pk", flat=True)

    def test_get_by_type_delegates_to_selector(self):
        results = PaymentProviderVerificationService.get_by_type(
            PaymentProviderVerification.VerificationType.IDENTITY
        )

        assert self.pending.pk in results.values_list("pk", flat=True)
        assert self.other_provider_record.pk in results.values_list("pk", flat=True)

    def test_get_by_environment_delegates_to_selector(self):
        results = PaymentProviderVerificationService.get_by_environment(
            PaymentProviderVerification.Environment.TEST
        )

        assert self.pending.pk in results.values_list("pk", flat=True)
        assert self.failed.pk in results.values_list("pk", flat=True)

    def test_get_active_and_inactive(self):
        active = PaymentProviderVerificationService.get_active()
        inactive = PaymentProviderVerificationService.get_inactive()

        assert self.pending.pk in active.values_list("pk", flat=True)
        assert self.rejected.pk in inactive.values_list("pk", flat=True)

    def test_get_required_and_current(self):
        required = PaymentProviderVerificationService.get_required()
        current = PaymentProviderVerificationService.get_current()

        assert self.pending.pk in required.values_list("pk", flat=True)
        assert self.pending.pk in current.values_list("pk", flat=True)
        assert self.rejected.pk not in current.values_list("pk", flat=True)

    def test_status_specific_query_methods(self):
        assert self.pending.pk in PaymentProviderVerificationService.get_pending().values_list("pk", flat=True)
        assert self.in_progress.pk in PaymentProviderVerificationService.get_in_progress().values_list("pk", flat=True)
        assert self.verified.pk in PaymentProviderVerificationService.get_verified().values_list("pk", flat=True)
        assert self.rejected.pk in PaymentProviderVerificationService.get_rejected().values_list("pk", flat=True)
        assert self.failed.pk in PaymentProviderVerificationService.get_failed().values_list("pk", flat=True)

    def test_get_requires_attention(self):
        results = PaymentProviderVerificationService.get_requires_attention()

        result_ids = set(results.values_list("pk", flat=True))

        assert self.failed.pk in result_ids
        assert self.rejected.pk in result_ids

    def test_get_successful(self):
        results = PaymentProviderVerificationService.get_successful()

        result_ids = set(results.values_list("pk", flat=True))

        assert self.verified.pk in result_ids
        assert self.other_provider_record.pk in result_ids

    def test_get_expired_by_date(self):
        expired = PaymentProviderVerificationFactory(
            provider=self.provider,
            status=PaymentProviderVerification.Status.VERIFIED,
            started_at=timezone.now() - timedelta(days=3),
            completed_at=timezone.now() - timedelta(days=2),
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = PaymentProviderVerificationService.get_expired_by_date()

        assert expired.pk in results.values_list("pk", flat=True)

    def test_get_expiring_soon(self):
        expiring = PaymentProviderVerificationFactory(
            provider=self.provider,
            status=PaymentProviderVerification.Status.VERIFIED,
            started_at=timezone.now() - timedelta(days=1),
            completed_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=5),
            is_active=True,
        )

        results = PaymentProviderVerificationService.get_expiring_soon(
            within_days=10
        )

        assert expiring.pk in results.values_list("pk", flat=True)

    def test_get_due_for_review(self):
        due = PaymentProviderVerificationFactory(
            provider=self.provider,
            next_review_at=timezone.now() - timedelta(hours=1),
            is_active=True,
        )

        results = PaymentProviderVerificationService.get_due_for_review()

        assert due.pk in results.values_list("pk", flat=True)

    def test_get_overdue_reviews(self):
        overdue = PaymentProviderVerificationFactory(
            provider=self.provider,
            next_review_at=timezone.now() - timedelta(days=1),
            is_active=True,
        )

        cancelled = PaymentProviderVerificationFactory(
            provider=self.provider,
            status=PaymentProviderVerification.Status.CANCELLED,
            next_review_at=timezone.now() - timedelta(days=1),
            is_active=True,
            is_current=False,
        )

        results = PaymentProviderVerificationService.get_overdue_reviews()
        result_ids = set(results.values_list("pk", flat=True))

        assert overdue.pk in result_ids
        assert cancelled.pk not in result_ids

    def test_get_started_completed_and_uncompleted(self):
        started = PaymentProviderVerificationService.get_started()
        completed = PaymentProviderVerificationService.get_completed()
        uncompleted = PaymentProviderVerificationService.get_uncompleted()

        assert self.in_progress.pk in started.values_list("pk", flat=True)
        assert self.verified.pk in completed.values_list("pk", flat=True)
        assert self.pending.pk in uncompleted.values_list("pk", flat=True)

    def test_get_by_verification_method(self):
        results = PaymentProviderVerificationService.get_by_verification_method(
            PaymentProviderVerification.VerificationMethod.AUTOMATED
        )

        assert self.verified.pk in results.values_list("pk", flat=True)

    def test_get_by_reviewer(self):
        results = PaymentProviderVerificationService.get_by_reviewer(
            "reviewer-one"
        )

        assert self.verified.pk in results.values_list("pk", flat=True)

    def test_get_by_source(self):
        record = PaymentProviderVerificationFactory(
            provider=self.provider,
            source="admin-dashboard",
        )

        results = PaymentProviderVerificationService.get_by_source(
            "admin-dashboard"
        )

        assert record.pk in results.values_list("pk", flat=True)

    def test_get_by_score_range(self):
        results = PaymentProviderVerificationService.get_by_score_range(
            minimum=Decimal("90.00"),
            maximum=Decimal("100.00"),
        )

        assert self.verified.pk in results.values_list("pk", flat=True)
        assert self.other_provider_record.pk not in results.values_list("pk", flat=True)

    def test_get_high_scoring_and_low_scoring(self):
        high = PaymentProviderVerificationService.get_high_scoring(
            minimum=90
        )
        low = PaymentProviderVerificationService.get_low_scoring(
            maximum=50
        )

        assert self.verified.pk in high.values_list("pk", flat=True)
        assert self.verified.pk not in low.values_list("pk", flat=True)

    def test_search(self):
        results = PaymentProviderVerificationService.search(
            "pending-reference"
        )

        assert self.pending.pk in results.values_list("pk", flat=True)

    def test_filter_records(self):
        results = PaymentProviderVerificationService.filter_records(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.PENDING,
            environment=PaymentProviderVerification.Environment.TEST,
            is_active=True,
            is_required=True,
            is_current=True,
            reference="pending-reference",
        )

        assert list(results.values_list("pk", flat=True)) == [
            self.pending.pk
        ]

    def test_get_for_provider_and_type(self):
        results = PaymentProviderVerificationService.get_for_provider_and_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
        )

        assert self.pending.pk in results.values_list("pk", flat=True)
        assert self.other_provider_record.pk not in results.values_list("pk", flat=True)

    def test_get_for_provider_and_environment(self):
        results = PaymentProviderVerificationService.get_for_provider_and_environment(
            self.provider,
            PaymentProviderVerification.Environment.TEST,
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert self.pending.pk in result_ids
        assert self.failed.pk in result_ids
        assert self.verified.pk not in result_ids

    def test_get_required_for_provider(self):
        results = PaymentProviderVerificationService.get_required_for_provider(
            self.provider
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert self.pending.pk in result_ids
        assert self.verified.pk in result_ids
        assert self.rejected.pk not in result_ids

    def test_get_unresolved_for_provider(self):
        results = PaymentProviderVerificationService.get_unresolved_for_provider(
            self.provider
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert self.pending.pk in result_ids
        assert self.in_progress.pk in result_ids
        assert self.failed.pk not in result_ids

    def test_get_count_by_status(self):
        counts = {
            row["status"]: row["count"]
            for row in PaymentProviderVerificationService.get_count_by_status(
                self.provider
            )
        }

        assert counts[PaymentProviderVerification.Status.PENDING] == 1
        assert counts[PaymentProviderVerification.Status.VERIFIED] == 1
        assert counts[PaymentProviderVerification.Status.FAILED] == 1

    def test_get_count_by_type(self):
        counts = {
            row["verification_type"]: row["count"]
            for row in PaymentProviderVerificationService.get_count_by_type(
                self.provider
            )
        }

        assert counts[PaymentProviderVerification.VerificationType.IDENTITY] == 1
        assert counts[PaymentProviderVerification.VerificationType.BUSINESS] == 1

    def test_get_count_by_environment(self):
        counts = {
            row["environment"]: row["count"]
            for row in PaymentProviderVerificationService.get_count_by_environment(
                self.provider
            )
        }

        assert counts[PaymentProviderVerification.Environment.TEST] == 2
        assert counts[PaymentProviderVerification.Environment.LIVE] == 1

    def test_get_provider_summary(self):
        summary = PaymentProviderVerificationService.get_provider_summary(
            self.provider
        )

        assert summary["total"] == 5
        assert summary["active"] == 4
        assert summary["current"] == 3
        assert summary["required"] == 3
        assert summary["verified"] == 1
        assert summary["pending"] == 1
        assert summary["failed"] == 1
        assert summary["rejected"] == 1
        assert summary["average_score"] == Decimal("95")

    def test_get_global_summary(self):
        summary = PaymentProviderVerificationService.get_global_summary()

        assert summary["total"] == 6
        assert summary["active"] == 5
        assert summary["current"] == 4
        assert summary["required"] == 3
        assert summary["verified"] == 2
        assert summary["pending"] == 1
        assert summary["failed"] == 1
        assert summary["rejected"] == 1
        assert summary["average_score"] == Decimal("91.5")