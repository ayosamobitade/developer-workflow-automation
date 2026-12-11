from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_verification import (
    BankAccountVerification,
)
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.bank_account_verification_factory import (
    BankAccountVerificationFactory,
    PaymentMethodVerificationFactory,
)
from core.security_and_compliance.models.payment_method_verification import (
    PaymentMethodVerification,
)


pytestmark = pytest.mark.django_db


class TestBankAccountVerificationCreation:
    def test_factory_creates_persisted_instance(self):
        verification = BankAccountVerificationFactory()

        assert verification.pk is not None
        assert isinstance(verification.pk, type(verification.id))
        assert BankAccountVerification.objects.filter(
            pk=verification.pk
        ).exists()

    def test_factory_creates_required_relationships(self):
        verification = BankAccountVerificationFactory()

        assert verification.bank_account_payment_method_id is not None
        assert verification.payment_method_verification_id is not None
        assert verification.payment_method_verification.payment_method_id == (
            verification.bank_account_payment_method.payment_method_id
        )
        assert (
            verification.payment_method_verification.verification_type
            == PaymentMethodVerification.VerificationType.BANK_ACCOUNT
        )

    def test_factory_uses_pending_shared_verification_by_default(self):
        verification = BankAccountVerificationFactory()

        assert (
            verification.payment_method_verification.status
            == PaymentMethodVerification.Status.PENDING
        )
        assert verification.payment_method_verification.completed_at is None
        assert verification.verified_at is None
        assert not verification.is_verified

    def test_uuid_primary_key_is_generated(self):
        verification = BankAccountVerificationFactory()

        assert verification.id is not None
        assert verification.id.version == 4

    def test_default_field_values(self):
        verification = BankAccountVerificationFactory()

        assert (
            verification.verification_method
            == BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
        )
        assert (
            verification.account_name_match
            == BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert (
            verification.account_number_match
            == BankAccountVerification.MatchResult.NOT_CHECKED
        )
        assert verification.account_holder_match_score is None
        assert verification.bank_response_code == ""
        assert verification.bank_response_message == ""
        assert verification.evidence_reference == ""
        assert verification.evidence_metadata == {}
        assert verification.verified_account_name == ""
        assert verification.verified_bank_code == ""
        assert verification.verified_at is None

    def test_factory_accepts_custom_field_values(self):
        verification = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            ),
            account_name_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            account_holder_match_score=85,
            bank_response_code="00",
            bank_response_message="Account details partially matched.",
            evidence_reference="evidence-ref-123",
            evidence_metadata={"source": "bank_api", "attempt": 1},
            verified_account_name="Example Account Holder",
            verified_bank_code="TEST001",
        )

        assert (
            verification.verification_method
            == BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
        )
        assert (
            verification.account_name_match
            == BankAccountVerification.MatchResult.PARTIAL_MATCH
        )
        assert (
            verification.account_number_match
            == BankAccountVerification.MatchResult.MATCH
        )
        assert verification.account_holder_match_score == 85
        assert verification.bank_response_code == "00"
        assert verification.evidence_reference == "evidence-ref-123"
        assert verification.evidence_metadata == {
            "source": "bank_api",
            "attempt": 1,
        }


class TestBankAccountVerificationMetadata:
    def test_model_metadata(self):
        assert (
            BankAccountVerification._meta.db_table
            == "finance_bank_account_verifications"
        )
        assert (
            BankAccountVerification._meta.verbose_name
            == "Bank Account Verification"
        )
        assert (
            BankAccountVerification._meta.verbose_name_plural
            == "Bank Account Verifications"
        )
        assert BankAccountVerification._meta.ordering == ("-created_at",)

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name for index in BankAccountVerification._meta.indexes
        }

        assert "bav_method_method_idx" in index_names
        assert "bav_match_results_idx" in index_names
        assert "bav_verified_at_idx" in index_names

    def test_expected_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in BankAccountVerification._meta.constraints
        }

        assert "bav_verified_matches_account" in constraint_names
        assert "bav_match_score_max_100" in constraint_names

    def test_ordering_uses_newest_records_first(self):
        older = BankAccountVerificationFactory()
        newer = BankAccountVerificationFactory()

        assert list(
            BankAccountVerification.objects.filter(
                pk__in=[older.pk, newer.pk]
            )
        ) == [newer, older]


class TestBankAccountVerificationChoices:
    def test_verification_method_choices(self):
        expected = {
            "ACCOUNT_NAME_INQUIRY",
            "MICRO_DEPOSIT",
            "BANK_CONFIRMATION",
            "OPEN_BANKING",
            "DOCUMENT_REVIEW",
            "MANUAL_REVIEW",
            "OTHER",
        }

        actual = {
            value
            for value, _label in (
                BankAccountVerification.VerificationMethod.choices
            )
        }

        assert actual == expected

    def test_match_result_choices(self):
        expected = {
            "MATCH",
            "PARTIAL_MATCH",
            "NO_MATCH",
            "INCONCLUSIVE",
            "NOT_CHECKED",
        }

        actual = {
            value
            for value, _label in BankAccountVerification.MatchResult.choices
        }

        assert actual == expected


class TestBankAccountVerificationRelationships:
    def test_payment_method_property_returns_canonical_payment_method(self):
        verification = BankAccountVerificationFactory()

        assert verification.payment_method == (
            verification.bank_account_payment_method.payment_method
        )

    def test_shared_verification_property_returns_related_record(self):
        verification = BankAccountVerificationFactory()

        assert verification.shared_verification == (
            verification.payment_method_verification
        )

    def test_bank_account_payment_method_reverse_relationship(self):
        verification = BankAccountVerificationFactory()

        assert verification in (
            verification.bank_account_payment_method.bank_account_verifications.all()
        )

    def test_shared_verification_reverse_relationship(self):
        verification = BankAccountVerificationFactory()

        assert (
            verification.payment_method_verification.bank_account_verification
            == verification
        )

    def test_shared_verification_is_one_to_one(self):
        verification = BankAccountVerificationFactory()

        duplicate = BankAccountVerificationFactory.build(
            bank_account_payment_method=verification.bank_account_payment_method,
            payment_method_verification=verification.payment_method_verification,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_deleting_bank_account_payment_method_cascades(self):
        verification = BankAccountVerificationFactory()
        verification_id = verification.pk
        bank_account_payment_method = (
            verification.bank_account_payment_method
        )

        bank_account_payment_method.delete()

        assert not BankAccountVerification.objects.filter(
            pk=verification_id
        ).exists()

    def test_deleting_shared_verification_cascades(self):
        verification = BankAccountVerificationFactory()
        verification_id = verification.pk
        shared_verification = verification.payment_method_verification

        shared_verification.delete()

        assert not BankAccountVerification.objects.filter(
            pk=verification_id
        ).exists()


class TestBankAccountVerificationProperties:
    def test_is_name_match_returns_true_for_match(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH
        )

        assert verification.is_name_match

    @pytest.mark.parametrize(
        "match_result",
        [
            BankAccountVerification.MatchResult.PARTIAL_MATCH,
            BankAccountVerification.MatchResult.NO_MATCH,
            BankAccountVerification.MatchResult.INCONCLUSIVE,
            BankAccountVerification.MatchResult.NOT_CHECKED,
        ],
    )
    def test_is_name_match_returns_false_for_non_match(self, match_result):
        verification = BankAccountVerificationFactory(
            account_name_match=match_result
        )

        assert not verification.is_name_match

    def test_is_account_number_match_returns_true_for_match(self):
        verification = BankAccountVerificationFactory(
            account_number_match=BankAccountVerification.MatchResult.MATCH
        )

        assert verification.is_account_number_match

    @pytest.mark.parametrize(
        "match_result",
        [
            BankAccountVerification.MatchResult.PARTIAL_MATCH,
            BankAccountVerification.MatchResult.NO_MATCH,
            BankAccountVerification.MatchResult.INCONCLUSIVE,
            BankAccountVerification.MatchResult.NOT_CHECKED,
        ],
    )
    def test_is_account_number_match_returns_false_for_non_match(
        self, match_result
    ):
        verification = BankAccountVerificationFactory(
            account_number_match=match_result
        )

        assert not verification.is_account_number_match

    @pytest.mark.parametrize(
        "name_match,number_match,expected",
        [
            (
                BankAccountVerification.MatchResult.MATCH,
                BankAccountVerification.MatchResult.MATCH,
                True,
            ),
            (
                BankAccountVerification.MatchResult.MATCH,
                BankAccountVerification.MatchResult.PARTIAL_MATCH,
                False,
            ),
            (
                BankAccountVerification.MatchResult.PARTIAL_MATCH,
                BankAccountVerification.MatchResult.MATCH,
                False,
            ),
            (
                BankAccountVerification.MatchResult.NO_MATCH,
                BankAccountVerification.MatchResult.NO_MATCH,
                False,
            ),
        ],
    )
    def test_has_complete_match(self, name_match, number_match, expected):
        verification = BankAccountVerificationFactory(
            account_name_match=name_match,
            account_number_match=number_match,
        )

        assert verification.has_complete_match is expected

    def test_is_verified_requires_success_timestamp_and_both_matches(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        assert not verification.is_verified

    def test_is_verified_for_successful_shared_verification(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        completed_at = timezone.now()
        shared_verification = verification.payment_method_verification
        shared_verification.status = PaymentMethodVerification.Status.VERIFIED
        shared_verification.completed_at = completed_at
        shared_verification.save()

        verification.verified_at = completed_at
        verification.save()

        assert verification.is_verified

    def test_is_verified_is_false_when_shared_verification_is_not_successful(
        self,
    ):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        verification.verified_at = timezone.now()

        assert not verification.is_verified


class TestBankAccountVerificationValidation:
    def test_rejects_non_dictionary_evidence_metadata(self):
        verification = BankAccountVerificationFactory.build(
            evidence_metadata=["invalid", "metadata"]
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "evidence_metadata" in exc_info.value.message_dict

    def test_rejects_wrong_shared_verification_type(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        shared_verification = PaymentMethodVerificationFactory(
            payment_method=bank_account_payment_method.payment_method,
            verification_type=PaymentMethodVerification.VerificationType.CARD,
        )
        verification = BankAccountVerificationFactory.build(
            bank_account_payment_method=bank_account_payment_method,
            payment_method_verification=shared_verification,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_rejects_shared_verification_for_different_payment_method(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        other_payment_method_verification = (
            PaymentMethodVerificationFactory()
        )
        verification = BankAccountVerificationFactory.build(
            bank_account_payment_method=bank_account_payment_method,
            payment_method_verification=other_payment_method_verification,
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "payment_method_verification" in exc_info.value.message_dict

    def test_rejects_verified_timestamp_for_unsuccessful_shared_verification(
        self,
    ):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        verification.verified_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_successful_shared_verification_without_verified_at(self):
        verification = BankAccountVerificationFactory()
        shared_verification = verification.payment_method_verification
        shared_verification.status = PaymentMethodVerification.Status.VERIFIED
        shared_verification.completed_at = timezone.now()
        shared_verification.save()

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_verified_at_after_shared_completion_time(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        initiated_at = verification.payment_method_verification.initiated_at
        completed_at = initiated_at + timedelta(minutes=5)
        shared_verification = verification.payment_method_verification
        shared_verification.status = PaymentMethodVerification.Status.VERIFIED
        shared_verification.completed_at = completed_at
        shared_verification.save()

        verification.verified_at = completed_at + timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_verified_at_without_matching_account_name(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        shared_verification = verification.payment_method_verification
        completed_at = timezone.now()
        shared_verification.status = PaymentMethodVerification.Status.VERIFIED
        shared_verification.completed_at = completed_at
        shared_verification.save()

        verification.verified_at = completed_at

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "account_name_match" in exc_info.value.message_dict

    def test_rejects_verified_at_without_matching_account_number(self):
        verification = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.NO_MATCH,
        )
        shared_verification = verification.payment_method_verification
        completed_at = timezone.now()
        shared_verification.status = PaymentMethodVerification.Status.VERIFIED
        shared_verification.completed_at = completed_at
        shared_verification.save()

        verification.verified_at = completed_at

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "account_number_match" in exc_info.value.message_dict

    @pytest.mark.parametrize("score", [-1, 101])
    def test_rejects_match_score_outside_range(self, score):
        verification = BankAccountVerificationFactory.build(
            account_holder_match_score=score
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "account_holder_match_score" in exc_info.value.message_dict

    @pytest.mark.parametrize("score", [0, 1, 50, 99, 100])
    def test_accepts_match_score_within_range(self, score):
        verification = BankAccountVerificationFactory(
            account_holder_match_score=score
        )

        assert verification.account_holder_match_score == score

    def test_rejects_invalid_verification_method_choice(self):
        verification = BankAccountVerificationFactory.build(
            verification_method="INVALID_METHOD"
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "verification_method" in exc_info.value.message_dict

    def test_rejects_invalid_account_name_match_choice(self):
        verification = BankAccountVerificationFactory.build(
            account_name_match="INVALID_MATCH"
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "account_name_match" in exc_info.value.message_dict

    def test_rejects_invalid_account_number_match_choice(self):
        verification = BankAccountVerificationFactory.build(
            account_number_match="INVALID_MATCH"
        )

        with pytest.raises(ValidationError) as exc_info:
            verification.full_clean()

        assert "account_number_match" in exc_info.value.message_dict


class TestBankAccountVerificationTextNormalization:
    def test_save_trims_all_normalized_text_fields(self):
        verification = BankAccountVerificationFactory(
            bank_response_code="  00  ",
            bank_response_message="  Account confirmed.  ",
            evidence_reference="  evidence-ref-456  ",
            verified_account_name="  Example Account Holder  ",
            verified_bank_code="  TEST002  ",
        )

        assert verification.bank_response_code == "00"
        assert verification.bank_response_message == "Account confirmed."
        assert verification.evidence_reference == "evidence-ref-456"
        assert verification.verified_account_name == "Example Account Holder"
        assert verification.verified_bank_code == "TEST002"

    def test_save_trims_text_fields_when_updated(self):
        verification = BankAccountVerificationFactory()

        verification.bank_response_code = "  UPDATED  "
        verification.bank_response_message = "  Updated response  "
        verification.evidence_reference = "  updated-evidence  "
        verification.verified_account_name = "  Updated Holder  "
        verification.verified_bank_code = "  UPDATED001  "
        verification.save()

        verification.refresh_from_db()

        assert verification.bank_response_code == "UPDATED"
        assert verification.bank_response_message == "Updated response"
        assert verification.evidence_reference == "updated-evidence"
        assert verification.verified_account_name == "Updated Holder"
        assert verification.verified_bank_code == "UPDATED001"


class TestBankAccountVerificationStringRepresentation:
    def test_string_representation(self):
        verification = BankAccountVerificationFactory()

        assert str(verification) == (
            f"Bank account verification {verification.pk} for payment method "
            f"{verification.bank_account_payment_method_id}"
        )


class TestBankAccountVerificationDatabaseConstraints:
    def test_database_rejects_verified_timestamp_without_both_matches(self):
        verification = BankAccountVerificationFactory()
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                BankAccountVerification.objects.filter(
                    pk=verification.pk
                ).update(
                    verified_at=timezone.now(),
                    account_name_match=BankAccountVerification.MatchResult.MATCH,
                    account_number_match=BankAccountVerification.MatchResult.NO_MATCH,
                )

    def test_database_rejects_match_score_above_100(self):
        verification = BankAccountVerificationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                BankAccountVerification.objects.filter(
                    pk=verification.pk
                ).update(account_holder_match_score=101)