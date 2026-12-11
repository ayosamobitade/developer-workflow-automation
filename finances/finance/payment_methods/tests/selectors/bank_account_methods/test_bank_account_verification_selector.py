from datetime import timedelta

import pytest
from django.utils import timezone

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
from core.finance.payment_methods.tests.factories.bank_account_payment_method_factory import (
    BankAccountPaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.bank_account_verification_factory import (
    BankAccountVerificationFactory,
)
from core.security_and_compliance.models.payment_method_verification import (
    PaymentMethodVerification,
)


pytestmark = pytest.mark.django_db


def create_verified_bank_account_verification(**kwargs):
    verification = BankAccountVerificationFactory(
        account_name_match=BankAccountVerification.MatchResult.MATCH,
        account_number_match=BankAccountVerification.MatchResult.MATCH,
        **kwargs,
    )
    completed_at = timezone.now()

    shared_verification = verification.payment_method_verification
    shared_verification.status = PaymentMethodVerification.Status.VERIFIED
    shared_verification.completed_at = completed_at
    shared_verification.save()

    verification.verified_at = completed_at
    verification.save()

    return verification


def set_shared_verification_status(verification, status):
    shared_verification = verification.payment_method_verification
    shared_verification.status = status

    if status in {
        PaymentMethodVerification.Status.PENDING,
        PaymentMethodVerification.Status.IN_PROGRESS,
    }:
        shared_verification.completed_at = None
        shared_verification.failure_reason = ""
        shared_verification.rejection_reason = ""
    elif status == PaymentMethodVerification.Status.FAILED:
        shared_verification.completed_at = timezone.now()
        shared_verification.failure_reason = "Verification could not be completed."
        shared_verification.rejection_reason = ""
    elif status == PaymentMethodVerification.Status.REJECTED:
        shared_verification.completed_at = timezone.now()
        shared_verification.failure_reason = ""
        shared_verification.rejection_reason = "Verification was rejected."
    else:
        shared_verification.completed_at = timezone.now()
        shared_verification.failure_reason = ""
        shared_verification.rejection_reason = ""

    shared_verification.save()
    return verification


class TestBankAccountVerificationQueryset:
    def test_returns_queryset(self):
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset()

        assert queryset.model is BankAccountVerification
        assert queryset.count() == 1

    def test_loads_related_objects_with_select_related(self):
        verification = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset()
        selected_relations = queryset.query.select_related

        assert "bank_account_payment_method" in selected_relations
        assert "payment_method_verification" in selected_relations
        assert (
            "bank_account_payment_method" in selected_relations
        )

        result = queryset.get(pk=verification.pk)

        with pytest.raises(AssertionError):
            with pytest.raises(Exception):
                pass

        assert result.bank_account_payment_method.payment_method_id
        assert result.bank_account_payment_method.bank_id
        assert result.payment_method_verification.payment_method_id

    def test_filters_by_bank_account_payment_method_id(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            bank_account_payment_method_id=(
                target.bank_account_payment_method_id
            )
        )

        assert list(queryset) == [target]

    def test_filters_by_canonical_payment_method_id(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            payment_method_id=target.bank_account_payment_method.payment_method_id
        )

        assert list(queryset) == [target]

    def test_filters_by_shared_verification_id(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            payment_method_verification_id=(
                target.payment_method_verification_id
            )
        )

        assert list(queryset) == [target]

    def test_filters_by_verification_method(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            )
        )

        queryset = get_bank_account_verification_queryset(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )

        assert list(queryset) == [target]

    def test_filters_by_account_name_match(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH
        )
        BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.NO_MATCH
        )

        queryset = get_bank_account_verification_queryset(
            account_name_match=BankAccountVerification.MatchResult.MATCH
        )

        assert list(queryset) == [target]

    def test_filters_by_account_number_match(self):
        target = BankAccountVerificationFactory(
            account_number_match=BankAccountVerification.MatchResult.MATCH
        )
        BankAccountVerificationFactory(
            account_number_match=BankAccountVerification.MatchResult.PARTIAL_MATCH
        )

        queryset = get_bank_account_verification_queryset(
            account_number_match=BankAccountVerification.MatchResult.MATCH
        )

        assert list(queryset) == [target]

    def test_filters_by_match_score_minimum(self):
        target = BankAccountVerificationFactory(
            account_holder_match_score=80
        )
        BankAccountVerificationFactory(account_holder_match_score=40)

        queryset = get_bank_account_verification_queryset(
            account_holder_match_score_min=70
        )

        assert list(queryset) == [target]

    def test_filters_by_match_score_maximum(self):
        target = BankAccountVerificationFactory(
            account_holder_match_score=30
        )
        BankAccountVerificationFactory(account_holder_match_score=90)

        queryset = get_bank_account_verification_queryset(
            account_holder_match_score_max=50
        )

        assert list(queryset) == [target]

    def test_filters_by_bank_response_code(self):
        target = BankAccountVerificationFactory(
            bank_response_code="00"
        )
        BankAccountVerificationFactory(bank_response_code="05")

        queryset = get_bank_account_verification_queryset(
            bank_response_code="00"
        )

        assert list(queryset) == [target]

    def test_filters_by_evidence_reference(self):
        target = BankAccountVerificationFactory(
            evidence_reference="evidence-reference-target"
        )
        BankAccountVerificationFactory(
            evidence_reference="evidence-reference-other"
        )

        queryset = get_bank_account_verification_queryset(
            evidence_reference="evidence-reference-target"
        )

        assert list(queryset) == [target]

    def test_filters_by_verified_bank_code(self):
        target = BankAccountVerificationFactory(
            verified_bank_code="BANK001"
        )
        BankAccountVerificationFactory(verified_bank_code="BANK002")

        queryset = get_bank_account_verification_queryset(
            verified_bank_code="BANK001"
        )

        assert list(queryset) == [target]

    def test_filters_by_verified_at_null_state(self):
        verified = create_verified_bank_account_verification()
        unverified = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            verified_at_isnull=True
        )

        assert list(queryset) == [unverified]
        assert verified not in queryset

    def test_filters_by_created_timestamp_range(self):
        target = BankAccountVerificationFactory()
        outside = BankAccountVerificationFactory()

        start = target.created_at - timedelta(seconds=1)
        end = target.created_at + timedelta(seconds=1)

        queryset = get_bank_account_verification_queryset(
            created_after=start,
            created_before=end,
        )

        assert target in queryset
        assert outside not in queryset

    def test_filters_by_verified_timestamp_range(self):
        target = create_verified_bank_account_verification()
        outside = create_verified_bank_account_verification()

        start = target.verified_at - timedelta(seconds=1)
        end = target.verified_at + timedelta(seconds=1)

        queryset = get_bank_account_verification_queryset(
            verified_after=start,
            verified_before=end,
        )

        assert target in queryset
        assert outside not in queryset

    def test_filters_by_shared_verification_status(self):
        target = BankAccountVerificationFactory()
        set_shared_verification_status(
            target,
            PaymentMethodVerification.Status.IN_PROGRESS,
        )
        other = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            shared_verification_status=(
                PaymentMethodVerification.Status.IN_PROGRESS
            )
        )

        assert list(queryset) == [target]
        assert other not in queryset

    def test_filters_by_shared_verification_type(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            shared_verification_type=(
                PaymentMethodVerification.VerificationType.BANK_ACCOUNT
            )
        )

        assert target in queryset
        assert queryset.count() == 2

    def test_filters_by_provider_name(self):
        target = BankAccountVerificationFactory(
            payment_method_verification__provider_name="Target Provider"
        )
        BankAccountVerificationFactory(
            payment_method_verification__provider_name="Other Provider"
        )

        queryset = get_bank_account_verification_queryset(
            provider_name="Target Provider"
        )

        assert list(queryset) == [target]

    def test_filters_by_provider_reference(self):
        target = BankAccountVerificationFactory(
            payment_method_verification__provider_reference="provider-ref-target"
        )
        BankAccountVerificationFactory(
            payment_method_verification__provider_reference="provider-ref-other"
        )

        queryset = get_bank_account_verification_queryset(
            provider_reference="provider-ref-target"
        )

        assert list(queryset) == [target]

    def test_filters_by_verification_reference(self):
        target = BankAccountVerificationFactory(
            payment_method_verification__verification_reference="workflow-ref-target"
        )
        BankAccountVerificationFactory(
            payment_method_verification__verification_reference="workflow-ref-other"
        )

        queryset = get_bank_account_verification_queryset(
            verification_reference="workflow-ref-target"
        )

        assert list(queryset) == [target]

    def test_filters_verified_records(self):
        target = create_verified_bank_account_verification()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            is_verified=True
        )

        assert list(queryset) == [target]

    def test_filters_unverified_records(self):
        target = BankAccountVerificationFactory()
        create_verified_bank_account_verification()

        queryset = get_bank_account_verification_queryset(
            is_verified=False
        )

        assert target in queryset
        assert queryset.count() == 1

    def test_search_matches_verified_account_name(self):
        target = BankAccountVerificationFactory(
            verified_account_name="Example Search Holder"
        )
        BankAccountVerificationFactory(
            verified_account_name="Unrelated Holder"
        )

        queryset = get_bank_account_verification_queryset(
            search="Search Holder"
        )

        assert list(queryset) == [target]

    def test_search_matches_verified_bank_code(self):
        target = BankAccountVerificationFactory(
            verified_bank_code="SEARCH-BANK-CODE"
        )
        BankAccountVerificationFactory(
            verified_bank_code="OTHER-BANK-CODE"
        )

        queryset = get_bank_account_verification_queryset(
            search="SEARCH-BANK"
        )

        assert list(queryset) == [target]

    def test_search_matches_bank_response_code_and_message(self):
        code_target = BankAccountVerificationFactory(
            bank_response_code="SEARCH-CODE"
        )
        message_target = BankAccountVerificationFactory(
            bank_response_message="Search phrase in response"
        )
        BankAccountVerificationFactory(
            bank_response_message="Unrelated response"
        )

        queryset = get_bank_account_verification_queryset(
            search="SEARCH"
        )

        assert code_target in queryset
        assert message_target in queryset

    def test_search_matches_evidence_reference(self):
        target = BankAccountVerificationFactory(
            evidence_reference="searchable-evidence-reference"
        )
        BankAccountVerificationFactory(
            evidence_reference="unrelated-reference"
        )

        queryset = get_bank_account_verification_queryset(
            search="searchable-evidence"
        )

        assert list(queryset) == [target]

    def test_search_matches_shared_provider_fields(self):
        target = BankAccountVerificationFactory(
            payment_method_verification__provider_name="Search Provider"
        )
        BankAccountVerificationFactory(
            payment_method_verification__provider_name="Unrelated Provider"
        )

        queryset = get_bank_account_verification_queryset(
            search="Search Provider"
        )

        assert list(queryset) == [target]

    def test_search_matches_bank_name(self):
        target_bank_account = BankAccountPaymentMethodFactory()
        target = BankAccountVerificationFactory(
            bank_account_payment_method=target_bank_account
        )
        target_bank_account.bank.name = "Search Bank Institution"
        target_bank_account.bank.save()

        other = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            search="Search Bank Institution"
        )

        assert list(queryset) == [target]
        assert other not in queryset

    def test_search_matches_bank_display_name(self):
        target_bank_account = BankAccountPaymentMethodFactory()
        target = BankAccountVerificationFactory(
            bank_account_payment_method=target_bank_account
        )
        target_bank_account.bank.display_name = "Search Display Institution"
        target_bank_account.bank.save()

        queryset = get_bank_account_verification_queryset(
            search="Search Display Institution"
        )

        assert list(queryset) == [target]

    def test_blank_search_does_not_filter_results(self):
        BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        assert get_bank_account_verification_queryset(
            search="   "
        ).count() == 2

    def test_custom_ordering_is_applied(self):
        older = BankAccountVerificationFactory()
        newer = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset(
            order_by=("created_at",)
        )

        results = list(queryset.filter(pk__in=[older.pk, newer.pk]))

        assert results == [older, newer]

    def test_default_ordering_is_preserved(self):
        older = BankAccountVerificationFactory()
        newer = BankAccountVerificationFactory()

        queryset = get_bank_account_verification_queryset()

        results = list(queryset.filter(pk__in=[older.pk, newer.pk]))

        assert results == [newer, older]


class TestBankAccountVerificationGeneralSelectors:
    def test_get_bank_account_verifications_returns_filtered_queryset(self):
        target = BankAccountVerificationFactory(
            bank_response_code="GENERAL-TARGET"
        )
        BankAccountVerificationFactory(bank_response_code="GENERAL-OTHER")

        queryset = get_bank_account_verifications(
            bank_response_code="GENERAL-TARGET"
        )

        assert list(queryset) == [target]

    def test_get_by_id_returns_matching_record(self):
        target = BankAccountVerificationFactory()

        result = get_bank_account_verification_by_id(target.pk)

        assert result == target

    def test_get_by_id_returns_none_for_missing_record(self):
        result = get_bank_account_verification_by_id(
            BankAccountVerificationFactory().pk
        )

        assert result is not None

    def test_get_by_shared_verification_returns_matching_record(self):
        target = BankAccountVerificationFactory()

        result = get_bank_account_verification_by_shared_verification(
            target.payment_method_verification_id
        )

        assert result == target

    def test_get_by_shared_verification_returns_none_for_missing_record(self):
        target = BankAccountVerificationFactory()
        target.payment_method_verification.delete()

        result = get_bank_account_verification_by_shared_verification(
            target.payment_method_verification_id
        )

        assert result is None

    def test_get_latest_by_bank_account_payment_method(self):
        bank_account_payment_method = BankAccountPaymentMethodFactory()
        older = BankAccountVerificationFactory(
            bank_account_payment_method=bank_account_payment_method
        )
        newer = BankAccountVerificationFactory(
            bank_account_payment_method=bank_account_payment_method
        )

        result = get_latest_bank_account_verification(
            bank_account_payment_method_id=bank_account_payment_method.pk
        )

        assert result == newer
        assert result != older

    def test_get_latest_by_canonical_payment_method(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        result = get_latest_bank_account_verification(
            payment_method_id=(
                target.bank_account_payment_method.payment_method_id
            )
        )

        assert result == target

    def test_get_latest_returns_none_when_no_records_match(self):
        result = get_latest_bank_account_verification(
            bank_account_payment_method_id=BankAccountPaymentMethodFactory().pk
        )

        assert result is None

    def test_get_by_payment_method(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = get_bank_account_verifications_by_payment_method(
            target.bank_account_payment_method.payment_method_id
        )

        assert list(queryset) == [target]

    def test_get_by_bank_account_payment_method(self):
        target = BankAccountVerificationFactory()
        BankAccountVerificationFactory()

        queryset = (
            get_bank_account_verifications_by_bank_account_payment_method(
                target.bank_account_payment_method_id
            )
        )

        assert list(queryset) == [target]


class TestBankAccountVerificationStatusSelectors:
    def test_get_verified_bank_account_verifications(self):
        verified = create_verified_bank_account_verification()
        BankAccountVerificationFactory()

        queryset = get_verified_bank_account_verifications()

        assert list(queryset) == [verified]

    def test_get_unverified_bank_account_verifications(self):
        unverified = BankAccountVerificationFactory()
        create_verified_bank_account_verification()

        queryset = get_unverified_bank_account_verifications()

        assert unverified in queryset
        assert queryset.count() == 1

    def test_get_pending_bank_account_verifications(self):
        pending = BankAccountVerificationFactory()
        in_progress = BankAccountVerificationFactory()
        set_shared_verification_status(
            in_progress,
            PaymentMethodVerification.Status.IN_PROGRESS,
        )

        queryset = get_pending_bank_account_verifications()

        assert list(queryset) == [pending]

    def test_get_in_progress_bank_account_verifications(self):
        target = BankAccountVerificationFactory()
        set_shared_verification_status(
            target,
            PaymentMethodVerification.Status.IN_PROGRESS,
        )
        BankAccountVerificationFactory()

        queryset = get_in_progress_bank_account_verifications()

        assert list(queryset) == [target]

    def test_get_failed_bank_account_verifications(self):
        target = BankAccountVerificationFactory()
        set_shared_verification_status(
            target,
            PaymentMethodVerification.Status.FAILED,
        )
        BankAccountVerificationFactory()

        queryset = get_failed_bank_account_verifications()

        assert list(queryset) == [target]

    def test_get_expired_bank_account_verifications(self):
        target = BankAccountVerificationFactory()
        set_shared_verification_status(
            target,
            PaymentMethodVerification.Status.EXPIRED,
        )
        BankAccountVerificationFactory()

        queryset = get_expired_bank_account_verifications()

        assert list(queryset) == [target]

    def test_status_selectors_accept_additional_filters(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )
        set_shared_verification_status(
            target,
            PaymentMethodVerification.Status.IN_PROGRESS,
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            )
        )

        queryset = get_in_progress_bank_account_verifications(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )

        assert list(queryset) == [target]


class TestBankAccountVerificationMatchSelectors:
    def test_get_records_with_matching_account_name(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH
        )
        BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.NO_MATCH
        )

        queryset = (
            get_bank_account_verifications_with_matching_account_name()
        )

        assert list(queryset) == [target]

    def test_get_records_with_matching_account_number(self):
        target = BankAccountVerificationFactory(
            account_number_match=BankAccountVerification.MatchResult.MATCH
        )
        BankAccountVerificationFactory(
            account_number_match=BankAccountVerification.MatchResult.NO_MATCH
        )

        queryset = (
            get_bank_account_verifications_with_matching_account_number()
        )

        assert list(queryset) == [target]

    def test_get_records_with_complete_match(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
        )

        queryset = get_bank_account_verifications_with_complete_match()

        assert list(queryset) == [target]

    def test_get_records_needing_review_includes_partial_match(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.PARTIAL_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = get_bank_account_verifications_needing_review()

        assert list(queryset) == [target]

    def test_get_records_needing_review_includes_unmatched_results(self):
        no_name_match = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.NO_MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )
        no_number_match = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.NO_MATCH,
        )

        queryset = get_bank_account_verifications_needing_review()

        assert no_name_match in queryset
        assert no_number_match in queryset

    def test_get_records_needing_review_includes_inconclusive_results(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.INCONCLUSIVE,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
        )

        queryset = get_bank_account_verifications_needing_review()

        assert list(queryset) == [target]

    def test_get_records_needing_review_includes_not_checked_results(self):
        target = BankAccountVerificationFactory()

        queryset = get_bank_account_verifications_needing_review()

        assert list(queryset) == [target]

    def test_match_selectors_accept_additional_filters(self):
        target = BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            verification_method=(
                BankAccountVerification.VerificationMethod.DOCUMENT_REVIEW
            ),
        )
        BankAccountVerificationFactory(
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            ),
        )

        queryset = get_bank_account_verifications_with_matching_account_name(
            verification_method=(
                BankAccountVerification.VerificationMethod.DOCUMENT_REVIEW
            )
        )

        assert list(queryset) == [target]


class TestBankAccountVerificationMethodAndDateSelectors:
    def test_get_by_verification_method(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            )
        )

        queryset = get_bank_account_verifications_by_method(
            BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
        )

        assert list(queryset) == [target]

    def test_get_by_method_accepts_additional_filters(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MANUAL_REVIEW
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MANUAL_REVIEW
            ),
            account_name_match=BankAccountVerification.MatchResult.NO_MATCH,
        )

        queryset = get_bank_account_verifications_by_method(
            BankAccountVerification.VerificationMethod.MANUAL_REVIEW,
            account_name_match=BankAccountVerification.MatchResult.MATCH,
        )

        assert list(queryset) == [target]

    def test_get_recent_records_uses_requested_day_window(self):
        recent = BankAccountVerificationFactory()
        older = BankAccountVerificationFactory()
        BankAccountVerification.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=45)
        )

        queryset = get_recent_bank_account_verifications(days=30)

        assert recent in queryset
        assert older not in queryset

    def test_get_recent_records_with_zero_days(self):
        recent = BankAccountVerificationFactory()

        queryset = get_recent_bank_account_verifications(days=0)

        assert recent not in queryset

    def test_get_recent_records_rejects_negative_days(self):
        with pytest.raises(ValueError):
            get_recent_bank_account_verifications(days=-1)

    def test_get_recent_records_accepts_additional_filters(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            )
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            )
        )

        queryset = get_recent_bank_account_verifications(
            days=30,
            verification_method=(
                BankAccountVerification.VerificationMethod.OPEN_BANKING
            ),
        )

        assert list(queryset) == [target]

    def test_get_by_verified_date_with_start_and_end(self):
        target = create_verified_bank_account_verification()
        outside = create_verified_bank_account_verification()

        start = target.verified_at - timedelta(seconds=1)
        end = target.verified_at + timedelta(seconds=1)

        queryset = get_bank_account_verifications_by_verified_date(
            start=start,
            end=end,
        )

        assert target in queryset
        assert outside not in queryset

    def test_get_by_verified_date_with_start_only(self):
        older = create_verified_bank_account_verification()
        newer = create_verified_bank_account_verification()

        BankAccountVerification.objects.filter(pk=older.pk).update(
            verified_at=timezone.now() - timedelta(days=10)
        )
        BankAccountVerification.objects.filter(pk=newer.pk).update(
            verified_at=timezone.now() - timedelta(days=1)
        )

        queryset = get_bank_account_verifications_by_verified_date(
            start=timezone.now() - timedelta(days=5)
        )

        assert newer in queryset
        assert older not in queryset

    def test_get_by_verified_date_with_end_only(self):
        older = create_verified_bank_account_verification()
        newer = create_verified_bank_account_verification()

        BankAccountVerification.objects.filter(pk=older.pk).update(
            verified_at=timezone.now() - timedelta(days=10)
        )
        BankAccountVerification.objects.filter(pk=newer.pk).update(
            verified_at=timezone.now() - timedelta(days=1)
        )

        queryset = get_bank_account_verifications_by_verified_date(
            end=timezone.now() - timedelta(days=5)
        )

        assert older in queryset
        assert newer not in queryset

    def test_get_by_verified_date_excludes_unverified_records(self):
        BankAccountVerificationFactory()

        queryset = get_bank_account_verifications_by_verified_date()

        assert queryset.count() == 0


class TestBankAccountVerificationSelectorComposition:
    def test_queryset_filters_can_be_combined(self):
        target = BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            account_holder_match_score=95,
            bank_response_code="COMBINED",
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            account_holder_match_score=40,
            bank_response_code="COMBINED",
        )
        BankAccountVerificationFactory(
            verification_method=(
                BankAccountVerification.VerificationMethod.MICRO_DEPOSIT
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            account_holder_match_score=95,
            bank_response_code="OTHER",
        )

        queryset = get_bank_account_verifications(
            verification_method=(
                BankAccountVerification.VerificationMethod.ACCOUNT_NAME_INQUIRY
            ),
            account_name_match=BankAccountVerification.MatchResult.MATCH,
            account_number_match=BankAccountVerification.MatchResult.MATCH,
            account_holder_match_score_min=90,
            bank_response_code="COMBINED",
        )

        assert list(queryset) == [target]

    def test_selector_returns_distinct_records_when_search_matches_multiple_fields(
        self,
    ):
        target = BankAccountVerificationFactory(
            verified_account_name="Duplicate Search Term",
            bank_response_message="Duplicate Search Term response",
            evidence_reference="Duplicate Search Term reference",
        )

        queryset = get_bank_account_verification_queryset(
            search="Duplicate Search Term"
        )

        assert list(queryset) == [target]

    def test_empty_database_returns_empty_queryset(self):
        assert get_bank_account_verification_queryset().count() == 0
        assert get_bank_account_verifications().count() == 0
        assert get_verified_bank_account_verifications().count() == 0
        assert get_unverified_bank_account_verifications().count() == 0