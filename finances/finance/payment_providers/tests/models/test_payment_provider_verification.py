from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)
from core.finance.payment_providers.tests.factories.payment_provider_verification_factory import (
    PaymentProviderVerificationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderVerificationFactory:
    def test_factory_creates_persisted_verification(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.pk is not None
        assert PaymentProviderVerification.objects.filter(
            pk=verification.pk
        ).exists()

    def test_factory_creates_provider_relationship(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.provider is not None
        assert verification.provider.pk is not None
        assert verification in verification.provider.verification_records.all()

    def test_factory_uses_expected_defaults(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.verification_type == (
            PaymentProviderVerification.VerificationType.IDENTITY
        )
        assert verification.status == PaymentProviderVerification.Status.PENDING
        assert verification.environment == (
            PaymentProviderVerification.Environment.UNKNOWN
        )
        assert verification.verification_method == (
            PaymentProviderVerification.VerificationMethod.MANUAL
        )
        assert verification.is_active is True
        assert verification.is_required is False
        assert verification.is_current is True
        assert verification.score is None

    def test_factory_traits_create_valid_specialized_records(self):
        verification = PaymentProviderVerificationFactory(
            verified=True,
            required=True,
            live_environment=True,
            automated=True,
            with_evidence=True,
            with_metadata=True,
        )

        assert verification.status == PaymentProviderVerification.Status.VERIFIED
        assert verification.is_required is True
        assert verification.environment == (
            PaymentProviderVerification.Environment.LIVE
        )
        assert verification.verification_method == (
            PaymentProviderVerification.VerificationMethod.AUTOMATED
        )
        assert verification.completed_at is not None
        assert verification.evidence["documents"]
        assert verification.metadata["source"] == "factory"

    def test_factory_inactive_trait_disables_current_flag(self):
        verification = PaymentProviderVerificationFactory(inactive=True)

        assert verification.is_active is False
        assert verification.is_current is False

    def test_factory_creates_valid_in_progress_record(self):
        verification = PaymentProviderVerificationFactory(in_progress=True)

        assert verification.status == PaymentProviderVerification.Status.IN_PROGRESS
        assert verification.started_at is not None
        assert verification.completed_at is None

    def test_factory_creates_valid_expired_record(self):
        verification = PaymentProviderVerificationFactory(expired=True)

        assert verification.status == PaymentProviderVerification.Status.EXPIRED
        assert verification.completed_at is not None
        assert verification.expires_at < timezone.now()


class TestPaymentProviderVerificationModel:
    def test_primary_key_is_uuid(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.pk is not None
        assert verification.pk.version == 4

    def test_string_representation_uses_name(self):
        verification = PaymentProviderVerificationFactory(
            name="Business Identity Check"
        )

        assert str(verification) == (
            f"{verification.provider_id}: Business Identity Check "
            f"({verification.status})"
        )

    def test_string_representation_uses_verification_type_when_name_is_blank(self):
        verification = PaymentProviderVerificationFactory(
            name="",
            verification_type=PaymentProviderVerification.VerificationType.BUSINESS,
        )

        assert str(verification) == (
            f"{verification.provider_id}: Business Verification "
            f"({verification.status})"
        )

    def test_provider_relationship_uses_expected_related_name(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.provider.verification_records.filter(
            pk=verification.pk
        ).exists()

    def test_provider_deletion_cascades_to_verification(self):
        verification = PaymentProviderVerificationFactory()
        provider = verification.provider
        verification_id = verification.pk

        provider.delete()

        assert not PaymentProviderVerification.objects.filter(
            pk=verification_id
        ).exists()

    def test_model_ordering_is_newest_first(self):
        older = PaymentProviderVerificationFactory()
        newer = PaymentProviderVerificationFactory()

        older.created_at = timezone.now() - timedelta(days=1)
        older.save(update_fields=["created_at"])

        records = list(PaymentProviderVerification.objects.all()[:2])

        assert records[0].pk == newer.pk
        assert records[1].pk == older.pk

    def test_created_at_and_updated_at_are_populated(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.created_at is not None
        assert verification.updated_at is not None

    def test_updated_at_changes_when_record_is_saved(self):
        verification = PaymentProviderVerificationFactory()
        original_updated_at = verification.updated_at

        verification.name = "Updated verification"
        verification.save()

        verification.refresh_from_db()

        assert verification.updated_at >= original_updated_at
        assert verification.name == "Updated verification"

    @pytest.mark.parametrize(
        "verification_type",
        PaymentProviderVerification.VerificationType.values,
    )
    def test_all_verification_types_are_supported(self, verification_type):
        verification = PaymentProviderVerificationFactory(
            verification_type=verification_type
        )

        assert verification.verification_type == verification_type

    @pytest.mark.parametrize(
        "status",
        PaymentProviderVerification.Status.values,
    )
    def test_all_status_choices_are_supported(self, status):
        completed_statuses = {
            PaymentProviderVerification.Status.VERIFIED,
            PaymentProviderVerification.Status.REJECTED,
            PaymentProviderVerification.Status.FAILED,
            PaymentProviderVerification.Status.EXPIRED,
        }
        factory_traits = {
            PaymentProviderVerification.Status.IN_PROGRESS: {
                "in_progress": True,
            },
            PaymentProviderVerification.Status.VERIFIED: {
                "verified": True,
            },
            PaymentProviderVerification.Status.REJECTED: {
                "rejected": True,
            },
            PaymentProviderVerification.Status.FAILED: {
                "failed": True,
            },
            PaymentProviderVerification.Status.EXPIRED: {
                "expired": True,
            },
            PaymentProviderVerification.Status.REQUIRES_REVIEW: {
                "requires_review": True,
            },
            PaymentProviderVerification.Status.CANCELLED: {
                "cancelled": True,
            },
        }

        if status in completed_statuses:
            verification = PaymentProviderVerificationFactory(
                **factory_traits[status]
            )
        elif status in factory_traits:
            verification = PaymentProviderVerificationFactory(
                **factory_traits[status]
            )
        else:
            verification = PaymentProviderVerificationFactory(status=status)

        assert verification.status == status

    @pytest.mark.parametrize(
        "environment",
        PaymentProviderVerification.Environment.values,
    )
    def test_all_environment_choices_are_supported(self, environment):
        verification = PaymentProviderVerificationFactory(
            environment=environment
        )

        assert verification.environment == environment

    @pytest.mark.parametrize(
        "method",
        PaymentProviderVerification.VerificationMethod.values,
    )
    def test_all_verification_methods_are_supported(self, method):
        verification = PaymentProviderVerificationFactory(
            verification_method=method
        )

        assert verification.verification_method == method

    def test_save_strips_text_fields(self):
        verification = PaymentProviderVerificationFactory(
            name="  Identity Review  ",
            reference="  REF-100  ",
            description="  Verification description  ",
            failure_reason="  ",
            reviewer="  Reviewer One  ",
            source="  automated-check  ",
        )

        verification.refresh_from_db()

        assert verification.name == "Identity Review"
        assert verification.reference == "REF-100"
        assert verification.description == "Verification description"
        assert verification.failure_reason == ""
        assert verification.reviewer == "Reviewer One"
        assert verification.source == "automated-check"

    def test_clean_normalizes_none_dictionary_fields(self):
        verification = PaymentProviderVerificationFactory.build(
            requirements=None,
            evidence=None,
            result=None,
            metadata=None,
        )

        verification.clean()

        assert verification.requirements == {}
        assert verification.evidence == {}
        assert verification.result == {}
        assert verification.metadata == {}

    @pytest.mark.parametrize(
        "field_name",
        ["requirements", "evidence", "result", "metadata"],
    )
    def test_clean_rejects_non_dictionary_json_fields(self, field_name):
        verification = PaymentProviderVerificationFactory.build()
        setattr(verification, field_name, ["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "score",
        [Decimal("-0.01"), Decimal("100.01")],
    )
    def test_clean_rejects_score_outside_valid_range(self, score):
        verification = PaymentProviderVerificationFactory.build(
            score=score
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "score" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "score",
        [Decimal("0.00"), Decimal("50.00"), Decimal("100.00")],
    )
    def test_clean_accepts_score_within_valid_range(self, score):
        verification = PaymentProviderVerificationFactory.build(
            score=score
        )

        verification.full_clean()

        assert verification.score == score

    def test_clean_accepts_null_score(self):
        verification = PaymentProviderVerificationFactory.build(score=None)

        verification.full_clean()

        assert verification.score is None

    def test_clean_rejects_completion_before_start(self):
        started_at = timezone.now()
        verification = PaymentProviderVerificationFactory.build(
            status=PaymentProviderVerification.Status.VERIFIED,
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_clean_rejects_expiry_before_start(self):
        started_at = timezone.now()
        verification = PaymentProviderVerificationFactory.build(
            started_at=started_at,
            expires_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderVerification.Status.VERIFIED,
            PaymentProviderVerification.Status.REJECTED,
            PaymentProviderVerification.Status.FAILED,
            PaymentProviderVerification.Status.EXPIRED,
        ],
    )
    def test_clean_requires_completion_time_for_terminal_status(self, status):
        verification = PaymentProviderVerificationFactory.build(
            status=status,
            started_at=None,
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_clean_requires_start_time_for_in_progress_status(self):
        verification = PaymentProviderVerificationFactory.build(
            status=PaymentProviderVerification.Status.IN_PROGRESS,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_clean_rejects_current_inactive_verification(self):
        verification = PaymentProviderVerificationFactory.build(
            is_active=False,
            is_current=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "is_current" in exc_info.value.message_dict

    def test_clean_accepts_inactive_historical_verification(self):
        verification = PaymentProviderVerificationFactory.build(
            is_active=False,
            is_current=False,
        )

        verification.full_clean()

        assert verification.is_active is False
        assert verification.is_current is False

    def test_save_rejects_invalid_score(self):
        verification = PaymentProviderVerificationFactory.build(
            score=Decimal("101.00")
        )

        with pytest.raises(ValidationError):
            verification.save()

    def test_save_rejects_invalid_terminal_status(self):
        verification = PaymentProviderVerificationFactory.build(
            status=PaymentProviderVerification.Status.VERIFIED,
            completed_at=None,
        )

        with pytest.raises(ValidationError):
            verification.save()

    def test_is_verified_property(self):
        verified = PaymentProviderVerificationFactory(verified=True)
        pending = PaymentProviderVerificationFactory()

        assert verified.is_verified is True
        assert pending.is_verified is False

    def test_is_completed_property(self):
        completed = PaymentProviderVerificationFactory(verified=True)
        pending = PaymentProviderVerificationFactory()

        assert completed.is_completed is True
        assert pending.is_completed is False

    def test_is_expired_property_for_expired_status(self):
        verification = PaymentProviderVerificationFactory(expired=True)

        assert verification.is_expired is True

    def test_is_expired_property_for_past_expiry_date(self):
        verification = PaymentProviderVerificationFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert verification.is_expired is True

    def test_is_expired_property_for_future_expiry_date(self):
        verification = PaymentProviderVerificationFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert verification.is_expired is False

    def test_is_expired_property_without_expiry_date(self):
        verification = PaymentProviderVerificationFactory(expires_at=None)

        assert verification.is_expired is False

    def test_duration_seconds_is_none_without_start_time(self):
        verification = PaymentProviderVerificationFactory(
            started_at=None
        )

        assert verification.duration_seconds is None

    def test_duration_seconds_uses_completion_time(self):
        started_at = timezone.now() - timedelta(minutes=5)
        completed_at = started_at + timedelta(minutes=3)

        verification = PaymentProviderVerificationFactory(
            verified=True,
            started_at=started_at,
            completed_at=completed_at,
        )

        assert verification.duration_seconds == 180

    def test_duration_seconds_uses_current_time_when_incomplete(self):
        started_at = timezone.now() - timedelta(seconds=30)
        verification = PaymentProviderVerificationFactory(
            in_progress=True,
            started_at=started_at,
        )

        assert verification.duration_seconds >= 30

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderVerification.Status.REQUIRES_REVIEW,
            PaymentProviderVerification.Status.FAILED,
            PaymentProviderVerification.Status.REJECTED,
            PaymentProviderVerification.Status.EXPIRED,
        ],
    )
    def test_requires_attention_for_attention_statuses(self, status):
        traits = {
            PaymentProviderVerification.Status.REQUIRES_REVIEW: {
                "requires_review": True,
            },
            PaymentProviderVerification.Status.FAILED: {
                "failed": True,
            },
            PaymentProviderVerification.Status.REJECTED: {
                "rejected": True,
            },
            PaymentProviderVerification.Status.EXPIRED: {
                "expired": True,
            },
        }

        verification = PaymentProviderVerificationFactory(
            **traits[status]
        )

        assert verification.requires_attention is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderVerification.Status.PENDING,
            PaymentProviderVerification.Status.IN_PROGRESS,
            PaymentProviderVerification.Status.VERIFIED,
            PaymentProviderVerification.Status.CANCELLED,
        ],
    )
    def test_requires_attention_is_false_for_other_statuses(self, status):
        traits = {
            PaymentProviderVerification.Status.IN_PROGRESS: {
                "in_progress": True,
            },
            PaymentProviderVerification.Status.VERIFIED: {
                "verified": True,
            },
            PaymentProviderVerification.Status.CANCELLED: {
                "cancelled": True,
            },
        }

        verification = PaymentProviderVerificationFactory(
            **traits.get(status, {})
        )

        assert verification.requires_attention is False

    def test_is_successful_for_verified_non_expired_record(self):
        verification = PaymentProviderVerificationFactory(verified=True)

        assert verification.is_successful is True

    def test_is_successful_is_false_for_expired_verified_record(self):
        verification = PaymentProviderVerificationFactory(
            verified=True,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert verification.is_successful is False

    def test_is_successful_is_false_for_non_verified_record(self):
        verification = PaymentProviderVerificationFactory()

        assert verification.is_successful is False

    def test_database_rejects_score_above_maximum(self):
        verification = PaymentProviderVerificationFactory.build(
            score=Decimal("101.00")
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderVerification.objects.bulk_create(
                    [verification]
                )

    def test_database_rejects_current_inactive_record(self):
        verification = PaymentProviderVerificationFactory.build(
            is_active=False,
            is_current=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderVerification.objects.bulk_create(
                    [verification]
                )

    def test_database_rejects_completion_before_start(self):
        started_at = timezone.now()
        verification = PaymentProviderVerificationFactory.build(
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderVerification.objects.bulk_create(
                    [verification]
                )