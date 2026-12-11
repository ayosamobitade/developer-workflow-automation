from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_verification import (
    PaymentProviderVerification,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_verification_selector import (
    PaymentProviderVerificationSelector,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_verification_factory import (
    PaymentProviderVerificationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderVerificationSelector:
    """Tests for payment provider verification selector queries."""

    @pytest.fixture(autouse=True)
    def setup_records(self):
        self.provider = PaymentProviderFactory()
        self.other_provider = PaymentProviderFactory()

        self.pending = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.PENDING,
            environment=PaymentProviderVerification.Environment.TEST,
            verification_method=PaymentProviderVerification.VerificationMethod.MANUAL,
            reference="pending-reference",
            name="Identity Pending",
            reviewer="Reviewer One",
            source="admin-dashboard",
            score=Decimal("45.00"),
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
            name="Business Verified",
            reviewer="Reviewer Two",
            source="verification-service",
            score=Decimal("95.00"),
            started_at=timezone.now() - timedelta(days=2),
            completed_at=timezone.now() - timedelta(days=1),
            expires_at=timezone.now() + timedelta(days=30),
            is_active=True,
            is_required=True,
            is_current=True,
        )

        self.failed = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.SECURITY,
            status=PaymentProviderVerification.Status.FAILED,
            environment=PaymentProviderVerification.Environment.TEST,
            verification_method=PaymentProviderVerification.VerificationMethod.API_CHECK,
            reference="failed-reference",
            name="Security Failed",
            reviewer="Reviewer One",
            source="monitoring-service",
            failure_reason="Security check failed.",
            started_at=timezone.now() - timedelta(days=2),
            completed_at=timezone.now() - timedelta(days=1),
            is_active=True,
            is_required=False,
            is_current=False,
        )

        self.in_progress = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.TECHNICAL,
            status=PaymentProviderVerification.Status.IN_PROGRESS,
            environment=PaymentProviderVerification.Environment.BOTH,
            verification_method=PaymentProviderVerification.VerificationMethod.EXTERNAL_AUDIT,
            reference="in-progress-reference",
            started_at=timezone.now() - timedelta(hours=2),
            completed_at=None,
            is_active=True,
            is_required=False,
            is_current=True,
        )

        self.rejected = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.COMPLIANCE,
            status=PaymentProviderVerification.Status.REJECTED,
            reference="rejected-reference",
            started_at=timezone.now() - timedelta(days=3),
            completed_at=timezone.now() - timedelta(days=2),
            failure_reason="Compliance requirements were not met.",
            is_active=False,
            is_required=True,
            is_current=False,
        )

        self.requires_review = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.BANK_ACCOUNT,
            status=PaymentProviderVerification.Status.REQUIRES_REVIEW,
            reference="review-reference",
            next_review_at=timezone.now() - timedelta(hours=1),
            is_active=True,
            is_required=True,
            is_current=True,
        )

        self.cancelled = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.OTHER,
            status=PaymentProviderVerification.Status.CANCELLED,
            reference="cancelled-reference",
            is_active=True,
            is_required=False,
            is_current=False,
        )

        self.expired_by_date = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.INTEGRATION,
            status=PaymentProviderVerification.Status.VERIFIED,
            reference="date-expired-reference",
            started_at=timezone.now() - timedelta(days=10),
            completed_at=timezone.now() - timedelta(days=9),
            expires_at=timezone.now() - timedelta(days=1),
            is_active=True,
            is_required=False,
            is_current=False,
        )

        self.explicitly_expired = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.OPERATIONAL,
            status=PaymentProviderVerification.Status.EXPIRED,
            reference="explicitly-expired-reference",
            started_at=timezone.now() - timedelta(days=10),
            completed_at=timezone.now() - timedelta(days=9),
            expires_at=timezone.now() - timedelta(days=1),
            is_active=False,
            is_required=False,
            is_current=False,
        )

        self.other_provider_record = PaymentProviderVerificationFactory(
            provider=self.other_provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.VERIFIED,
            reference="other-provider-reference",
            started_at=timezone.now() - timedelta(days=2),
            completed_at=timezone.now() - timedelta(days=1),
            score=Decimal("88.00"),
        )

    def test_get_queryset_returns_queryset(self):
        queryset = PaymentProviderVerificationSelector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderVerification

    def test_get_queryset_selects_provider_relationships(self):
        queryset = PaymentProviderVerificationSelector.get_queryset()

        assert "provider" in queryset.query.select_related
        assert "provider_type" in queryset.query.select_related["provider"]

    def test_get_by_id_returns_matching_record(self):
        result = PaymentProviderVerificationSelector.get_by_id(
            self.pending.pk
        )

        assert result == self.pending

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = PaymentProviderVerificationSelector.get_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_reference_returns_matching_record(self):
        result = PaymentProviderVerificationSelector.get_by_reference(
            "pending-reference"
        )

        assert result == self.pending

    def test_get_by_reference_strips_whitespace(self):
        result = PaymentProviderVerificationSelector.get_by_reference(
            "  pending-reference  "
        )

        assert result == self.pending

    @pytest.mark.parametrize("reference", ["", None])
    def test_get_by_reference_returns_none_for_empty_reference(self, reference):
        assert (
            PaymentProviderVerificationSelector.get_by_reference(reference)
            is None
        )

    def test_get_by_provider_and_reference_accepts_provider_instance(self):
        result = (
            PaymentProviderVerificationSelector.get_by_provider_and_reference(
                self.provider,
                "pending-reference",
            )
        )

        assert result == self.pending

    def test_get_by_provider_and_reference_accepts_provider_id(self):
        result = (
            PaymentProviderVerificationSelector.get_by_provider_and_reference(
                self.provider.pk,
                "pending-reference",
            )
        )

        assert result == self.pending

    def test_get_by_provider_and_reference_does_not_return_other_provider_record(
        self,
    ):
        result = (
            PaymentProviderVerificationSelector.get_by_provider_and_reference(
                self.provider,
                "other-provider-reference",
            )
        )

        assert result is None

    def test_get_by_provider_and_reference_returns_none_for_empty_reference(
        self,
    ):
        result = (
            PaymentProviderVerificationSelector.get_by_provider_and_reference(
                self.provider,
                "",
            )
        )

        assert result is None

    def test_get_all_returns_all_records(self):
        queryset = PaymentProviderVerificationSelector.get_all()

        assert queryset.count() == 10

    def test_get_for_provider_accepts_provider_instance(self):
        queryset = PaymentProviderVerificationSelector.get_for_provider(
            self.provider
        )

        assert queryset.count() == 9
        assert all(
            record.provider_id == self.provider.pk for record in queryset
        )

    def test_get_for_provider_accepts_provider_id(self):
        queryset = PaymentProviderVerificationSelector.get_for_provider(
            self.provider.pk
        )

        assert queryset.count() == 9

    def test_get_current_for_provider_returns_only_active_current_records(
        self,
    ):
        queryset = (
            PaymentProviderVerificationSelector.get_current_for_provider(
                self.provider
            )
        )

        assert set(queryset) == {
            self.pending,
            self.verified,
            self.in_progress,
            self.requires_review,
        }

    def test_get_current_by_type_filters_provider_and_type(self):
        queryset = PaymentProviderVerificationSelector.get_current_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
        )

        assert list(queryset) == [self.pending]

    def test_get_current_by_type_filters_environment(self):
        queryset = PaymentProviderVerificationSelector.get_current_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
            environment=PaymentProviderVerification.Environment.TEST,
        )

        assert list(queryset) == [self.pending]

    def test_get_current_by_type_returns_empty_for_nonmatching_environment(
        self,
    ):
        queryset = PaymentProviderVerificationSelector.get_current_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
            environment=PaymentProviderVerification.Environment.LIVE,
        )

        assert not queryset.exists()

    def test_get_latest_for_provider_returns_latest_record(self):
        result = PaymentProviderVerificationSelector.get_latest_for_provider(
            self.provider
        )

        expected = (
            PaymentProviderVerification.objects.filter(
                provider=self.provider
            )
            .order_by("-created_at")
            .first()
        )

        assert result == expected

    def test_get_by_status_returns_matching_records(self):
        queryset = PaymentProviderVerificationSelector.get_by_status(
            PaymentProviderVerification.Status.PENDING
        )

        assert list(queryset) == [self.pending]

    def test_get_by_type_returns_matching_records(self):
        queryset = PaymentProviderVerificationSelector.get_by_type(
            PaymentProviderVerification.VerificationType.IDENTITY
        )

        assert set(queryset) == {
            self.pending,
            self.other_provider_record,
        }

    def test_get_by_environment_returns_matching_records(self):
        queryset = PaymentProviderVerificationSelector.get_by_environment(
            PaymentProviderVerification.Environment.TEST
        )

        assert set(queryset) == {
            self.pending,
            self.failed,
        }

    def test_get_active_returns_only_active_records(self):
        queryset = PaymentProviderVerificationSelector.get_active()

        assert self.pending in queryset
        assert self.verified in queryset
        assert self.rejected not in queryset
        assert self.explicitly_expired not in queryset

    def test_get_inactive_returns_only_inactive_records(self):
        queryset = PaymentProviderVerificationSelector.get_inactive()

        assert set(queryset) == {
            self.rejected,
            self.explicitly_expired,
        }

    def test_get_required_returns_required_records(self):
        queryset = PaymentProviderVerificationSelector.get_required()

        assert set(queryset) == {
            self.pending,
            self.verified,
            self.rejected,
            self.requires_review,
        }

    def test_get_current_returns_active_current_records(self):
        queryset = PaymentProviderVerificationSelector.get_current()

        assert self.pending in queryset
        assert self.verified in queryset
        assert self.in_progress in queryset
        assert self.requires_review in queryset
        assert self.failed not in queryset
        assert self.rejected not in queryset

    @pytest.mark.parametrize(
        ("selector_method", "expected"),
        [
            ("get_pending", "pending"),
            ("get_in_progress", "in_progress"),
            ("get_verified", "verified"),
            ("get_rejected", "rejected"),
            ("get_failed", "failed"),
            ("get_expired", "explicitly_expired"),
            ("get_requires_review", "requires_review"),
            ("get_cancelled", "cancelled"),
        ],
    )
    def test_status_specific_selectors(self, selector_method, expected):
        result = getattr(PaymentProviderVerificationSelector, selector_method)()

        expected_record = getattr(self, expected)

        assert list(result) == [expected_record]

    def test_get_requires_attention_returns_attention_statuses(self):
        queryset = PaymentProviderVerificationSelector.get_requires_attention()

        assert set(queryset) == {
            self.failed,
            self.rejected,
            self.requires_review,
            self.explicitly_expired,
        }

    def test_get_successful_returns_verified_non_expired_records(self):
        queryset = PaymentProviderVerificationSelector.get_successful()

        assert self.verified in queryset
        assert self.other_provider_record in queryset
        assert self.expired_by_date not in queryset
        assert self.failed not in queryset

    def test_get_expired_by_date_returns_past_expiry_excluding_expired_status(
        self,
    ):
        queryset = PaymentProviderVerificationSelector.get_expired_by_date()

        assert self.expired_by_date in queryset
        assert self.explicitly_expired not in queryset
        assert self.verified not in queryset

    def test_get_expired_by_date_uses_supplied_datetime(self):
        reference_time = timezone.now() - timedelta(days=2)

        queryset = PaymentProviderVerificationSelector.get_expired_by_date(
            at=reference_time
        )

        assert self.expired_by_date not in queryset

    def test_get_expiring_soon_returns_records_within_window(self):
        now = timezone.now()

        expiring = PaymentProviderVerificationFactory(
            provider=self.provider,
            expires_at=now + timedelta(days=10),
            is_active=True,
        )
        outside_window = PaymentProviderVerificationFactory(
            provider=self.provider,
            expires_at=now + timedelta(days=45),
            is_active=True,
        )
        inactive = PaymentProviderVerificationFactory(
            provider=self.provider,
            expires_at=now + timedelta(days=5),
            is_active=False,
            is_current=False,
        )

        queryset = PaymentProviderVerificationSelector.get_expiring_soon(
            within_days=30,
            at=now,
        )

        assert expiring in queryset
        assert outside_window not in queryset
        assert inactive not in queryset

    def test_get_expiring_soon_excludes_already_expired_records(self):
        now = timezone.now()

        expired = PaymentProviderVerificationFactory(
            provider=self.provider,
            expires_at=now - timedelta(days=1),
            is_active=True,
            is_current=True,
        )

        queryset = PaymentProviderVerificationSelector.get_expiring_soon(
            within_days=30,
            at=now,
        )

        assert expired not in queryset

    def test_get_due_for_review_returns_due_active_records(self):
        queryset = PaymentProviderVerificationSelector.get_due_for_review()

        assert self.requires_review in queryset
        assert self.pending not in queryset

    def test_get_due_for_review_uses_supplied_datetime(self):
        future_review = PaymentProviderVerificationFactory(
            provider=self.provider,
            next_review_at=timezone.now() + timedelta(days=2),
            is_active=True,
        )

        queryset = PaymentProviderVerificationSelector.get_due_for_review(
            at=timezone.now()
        )

        assert future_review not in queryset

    def test_get_overdue_reviews_excludes_cancelled_records(self):
        now = timezone.now()

        cancelled_due = PaymentProviderVerificationFactory(
            provider=self.provider,
            status=PaymentProviderVerification.Status.CANCELLED,
            next_review_at=now - timedelta(days=1),
            is_active=True,
            is_current=True,
        )
        overdue = PaymentProviderVerificationFactory(
            provider=self.provider,
            next_review_at=now - timedelta(days=2),
            is_active=True,
        )

        queryset = PaymentProviderVerificationSelector.get_overdue_reviews(
            at=now
        )

        assert overdue in queryset
        assert self.requires_review in queryset
        assert cancelled_due not in queryset

    def test_get_started_returns_records_with_start_timestamp(self):
        queryset = PaymentProviderVerificationSelector.get_started()

        assert self.pending not in queryset
        assert self.verified in queryset
        assert self.failed in queryset
        assert self.in_progress in queryset

    def test_get_completed_returns_records_with_completion_timestamp(self):
        queryset = PaymentProviderVerificationSelector.get_completed()

        assert self.verified in queryset
        assert self.failed in queryset
        assert self.rejected in queryset
        assert self.in_progress not in queryset

    def test_get_uncompleted_returns_records_without_completion_timestamp(
        self,
    ):
        queryset = PaymentProviderVerificationSelector.get_uncompleted()

        assert self.pending in queryset
        assert self.in_progress in queryset
        assert self.requires_review in queryset
        assert self.verified not in queryset

    def test_get_by_verification_method_returns_matching_records(self):
        queryset = (
            PaymentProviderVerificationSelector.get_by_verification_method(
                PaymentProviderVerification.VerificationMethod.AUTOMATED
            )
        )

        assert list(queryset) == [self.verified]

    def test_get_by_reviewer_is_case_insensitive(self):
        queryset = PaymentProviderVerificationSelector.get_by_reviewer(
            "reviewer one"
        )

        assert set(queryset) == {self.pending, self.failed}

    def test_get_by_reviewer_strips_whitespace(self):
        queryset = PaymentProviderVerificationSelector.get_by_reviewer(
            "  Reviewer Two  "
        )

        assert list(queryset) == [self.verified]

    @pytest.mark.parametrize("reviewer", ["", None])
    def test_get_by_reviewer_returns_empty_for_empty_value(self, reviewer):
        queryset = PaymentProviderVerificationSelector.get_by_reviewer(
            reviewer
        )

        assert not queryset.exists()

    def test_get_by_source_is_case_insensitive(self):
        queryset = PaymentProviderVerificationSelector.get_by_source(
            "ADMIN-DASHBOARD"
        )

        assert list(queryset) == [self.pending]

    def test_get_by_source_strips_whitespace(self):
        queryset = PaymentProviderVerificationSelector.get_by_source(
            "  verification-service  "
        )

        assert list(queryset) == [self.verified]

    @pytest.mark.parametrize("source", ["", None])
    def test_get_by_source_returns_empty_for_empty_value(self, source):
        queryset = PaymentProviderVerificationSelector.get_by_source(source)

        assert not queryset.exists()

    def test_get_by_score_range_filters_minimum_and_maximum(self):
        queryset = PaymentProviderVerificationSelector.get_by_score_range(
            minimum=Decimal("40.00"),
            maximum=Decimal("90.00"),
        )

        assert self.pending in queryset
        assert self.other_provider_record in queryset
        assert self.verified not in queryset
        assert self.failed not in queryset

    def test_get_by_score_range_supports_minimum_only(self):
        queryset = PaymentProviderVerificationSelector.get_by_score_range(
            minimum=Decimal("90.00")
        )

        assert self.verified in queryset
        assert self.pending not in queryset

    def test_get_by_score_range_supports_maximum_only(self):
        queryset = PaymentProviderVerificationSelector.get_by_score_range(
            maximum=Decimal("50.00")
        )

        assert self.pending in queryset
        assert self.verified not in queryset

    def test_get_by_score_range_excludes_null_scores(self):
        queryset = PaymentProviderVerificationSelector.get_by_score_range()

        assert self.pending in queryset
        assert self.verified in queryset
        assert self.in_progress not in queryset

    def test_get_high_scoring_uses_default_threshold(self):
        queryset = PaymentProviderVerificationSelector.get_high_scoring()

        assert self.verified in queryset
        assert self.other_provider_record in queryset
        assert self.pending not in queryset

    def test_get_high_scoring_accepts_custom_threshold(self):
        queryset = PaymentProviderVerificationSelector.get_high_scoring(
            minimum=Decimal("40.00")
        )

        assert self.pending in queryset
        assert self.verified in queryset

    def test_get_low_scoring_uses_default_threshold(self):
        queryset = PaymentProviderVerificationSelector.get_low_scoring()

        assert self.pending in queryset
        assert self.verified not in queryset

    def test_get_low_scoring_accepts_custom_threshold(self):
        queryset = PaymentProviderVerificationSelector.get_low_scoring(
            maximum=Decimal("90.00")
        )

        assert self.pending in queryset
        assert self.verified not in queryset
        assert self.other_provider_record in queryset

    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("reference", "pending-reference"),
            ("name", "Identity Pending"),
            ("description", "identity"),
            ("reviewer", "Reviewer One"),
            ("source", "admin-dashboard"),
            ("failure_reason", "Security check failed"),
        ],
    )
    def test_search_matches_supported_fields(self, field_name, value):
        record = self.pending
        setattr(record, field_name, value)
        record.save(update_fields=[field_name])

        queryset = PaymentProviderVerificationSelector.search(value)

        assert record in queryset

    def test_search_is_case_insensitive(self):
        queryset = PaymentProviderVerificationSelector.search(
            "IDENTITY PENDING"
        )

        assert self.pending in queryset

    def test_search_strips_whitespace(self):
        queryset = PaymentProviderVerificationSelector.search(
            "  pending-reference  "
        )

        assert self.pending in queryset

    @pytest.mark.parametrize("query", ["", None, "   "])
    def test_search_returns_empty_for_empty_query(self, query):
        queryset = PaymentProviderVerificationSelector.search(query)

        assert not queryset.exists()

    def test_search_does_not_return_unmatched_records(self):
        queryset = PaymentProviderVerificationSelector.search(
            "no-matching-verification"
        )

        assert not queryset.exists()

    def test_filter_records_applies_provider_filter(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            provider=self.provider
        )

        assert queryset.count() == 9
        assert self.other_provider_record not in queryset

    def test_filter_records_accepts_provider_id(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            provider=self.provider.pk
        )

        assert queryset.count() == 9

    def test_filter_records_applies_choice_and_boolean_filters(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            status=PaymentProviderVerification.Status.PENDING,
            environment=PaymentProviderVerification.Environment.TEST,
            verification_method=PaymentProviderVerification.VerificationMethod.MANUAL,
            is_active=True,
            is_required=True,
            is_current=True,
        )

        assert list(queryset) == [self.pending]

    def test_filter_records_applies_text_filters(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            reference="pending",
            reviewer="reviewer one",
            source="admin",
        )

        assert list(queryset) == [self.pending]

    def test_filter_records_applies_started_date_range(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            started_after=timezone.now() - timedelta(days=3),
            started_before=timezone.now() - timedelta(days=1),
        )

        assert self.verified in queryset
        assert self.failed in queryset
        assert self.in_progress in queryset
        assert self.pending not in queryset

    def test_filter_records_applies_completed_date_range(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            completed_after=timezone.now() - timedelta(days=2),
            completed_before=timezone.now(),
        )

        assert self.verified in queryset
        assert self.failed in queryset
        assert self.rejected in queryset
        assert self.pending not in queryset

    def test_filter_records_applies_expiry_date_range(self):
        now = timezone.now()

        queryset = PaymentProviderVerificationSelector.filter_records(
            expires_after=now - timedelta(days=2),
            expires_before=now + timedelta(days=31),
        )

        assert self.verified in queryset
        assert self.expired_by_date in queryset
        assert self.explicitly_expired in queryset

    def test_filter_records_applies_next_review_date_range(self):
        now = timezone.now()

        queryset = PaymentProviderVerificationSelector.filter_records(
            next_review_after=now - timedelta(days=1),
            next_review_before=now + timedelta(days=1),
        )

        assert self.requires_review in queryset
        assert self.pending not in queryset

    def test_filter_records_applies_score_range(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            score_min=Decimal("90.00"),
            score_max=Decimal("100.00"),
        )

        assert self.verified in queryset
        assert self.pending not in queryset

    def test_filter_records_combines_multiple_filters(self):
        queryset = PaymentProviderVerificationSelector.filter_records(
            provider=self.provider,
            status=PaymentProviderVerification.Status.VERIFIED,
            environment=PaymentProviderVerification.Environment.LIVE,
            is_active=True,
            score_min=Decimal("90.00"),
        )

        assert list(queryset) == [self.verified]

    def test_filter_records_without_filters_returns_all_records(self):
        queryset = PaymentProviderVerificationSelector.filter_records()

        assert queryset.count() == 10

    def test_get_for_provider_and_type_filters_both_fields(self):
        queryset = (
            PaymentProviderVerificationSelector.get_for_provider_and_type(
                self.provider,
                PaymentProviderVerification.VerificationType.IDENTITY,
            )
        )

        assert list(queryset) == [self.pending]

    def test_get_for_provider_and_environment_filters_both_fields(self):
        queryset = (
            PaymentProviderVerificationSelector.get_for_provider_and_environment(
                self.provider,
                PaymentProviderVerification.Environment.TEST,
            )
        )

        assert set(queryset) == {self.pending, self.failed}

    def test_get_required_for_provider_returns_required_active_records(self):
        queryset = (
            PaymentProviderVerificationSelector.get_required_for_provider(
                self.provider
            )
        )

        assert set(queryset) == {
            self.pending,
            self.verified,
            self.requires_review,
        }
        assert self.rejected not in queryset

    def test_get_unresolved_for_provider_excludes_completed_and_cancelled(
        self,
    ):
        queryset = (
            PaymentProviderVerificationSelector.get_unresolved_for_provider(
                self.provider
            )
        )

        assert self.pending in queryset
        assert self.in_progress in queryset
        assert self.requires_review in queryset
        assert self.verified not in queryset
        assert self.failed not in queryset
        assert self.rejected not in queryset
        assert self.cancelled not in queryset

    def test_get_latest_by_type_returns_latest_matching_record(self):
        older = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
            created_at=timezone.now() - timedelta(days=5),
        )
        newer = PaymentProviderVerificationFactory(
            provider=self.provider,
            verification_type=PaymentProviderVerification.VerificationType.IDENTITY,
        )

        result = PaymentProviderVerificationSelector.get_latest_by_type(
            self.provider,
            PaymentProviderVerification.VerificationType.IDENTITY,
        )

        assert result == newer
        assert result != older

    def test_get_count_by_status_returns_grouped_counts(self):
        counts = {
            item["status"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_status()
        }

        assert counts[PaymentProviderVerification.Status.PENDING] == 1
        assert counts[PaymentProviderVerification.Status.VERIFIED] == 3
        assert counts[PaymentProviderVerification.Status.FAILED] == 1

    def test_get_count_by_status_can_filter_provider(self):
        counts = {
            item["status"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_status(
                provider=self.provider
            )
        }

        assert counts[PaymentProviderVerification.Status.VERIFIED] == 2
        assert counts[PaymentProviderVerification.Status.PENDING] == 1

    def test_get_count_by_type_returns_grouped_counts(self):
        counts = {
            item["verification_type"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_type()
        }

        assert counts[
            PaymentProviderVerification.VerificationType.IDENTITY
        ] == 2
        assert counts[
            PaymentProviderVerification.VerificationType.BUSINESS
        ] == 1

    def test_get_count_by_type_can_filter_provider(self):
        counts = {
            item["verification_type"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_type(
                provider=self.provider
            )
        }

        assert counts[
            PaymentProviderVerification.VerificationType.IDENTITY
        ] == 1

    def test_get_count_by_environment_returns_grouped_counts(self):
        counts = {
            item["environment"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_environment()
        }

        assert counts[PaymentProviderVerification.Environment.TEST] == 3
        assert counts[PaymentProviderVerification.Environment.LIVE] == 2

    def test_get_count_by_environment_can_filter_provider(self):
        counts = {
            item["environment"]: item["count"]
            for item in PaymentProviderVerificationSelector.get_count_by_environment(
                provider=self.provider
            )
        }

        assert counts[PaymentProviderVerification.Environment.TEST] == 2

    def test_get_provider_summary_returns_expected_aggregates(self):
        summary = PaymentProviderVerificationSelector.get_provider_summary(
            self.provider
        )

        assert summary["total"] == 9
        assert summary["active"] == 7
        assert summary["current"] == 4
        assert summary["required"] == 4
        assert summary["verified"] == 2
        assert summary["pending"] == 1
        assert summary["failed"] == 1
        assert summary["rejected"] == 1
        assert summary["average_score"] == Decimal("70.00")

    def test_get_provider_summary_accepts_provider_id(self):
        summary = PaymentProviderVerificationSelector.get_provider_summary(
            self.provider.pk
        )

        assert summary["total"] == 9

    def test_get_global_summary_returns_expected_aggregates(self):
        summary = PaymentProviderVerificationSelector.get_global_summary()

        assert summary["total"] == 10
        assert summary["active"] == 8
        assert summary["current"] == 5
        assert summary["required"] == 4
        assert summary["verified"] == 3
        assert summary["pending"] == 1
        assert summary["failed"] == 1
        assert summary["rejected"] == 1
        assert summary["average_score"] == Decimal("76.00")

    def test_provider_summary_returns_zero_counts_for_provider_without_records(
        self,
    ):
        empty_provider = PaymentProviderFactory()

        summary = PaymentProviderVerificationSelector.get_provider_summary(
            empty_provider
        )

        assert summary["total"] == 0
        assert summary["active"] == 0
        assert summary["current"] == 0
        assert summary["required"] == 0
        assert summary["verified"] == 0
        assert summary["pending"] == 0
        assert summary["failed"] == 0
        assert summary["rejected"] == 0
        assert summary["average_score"] is None

    def test_global_summary_returns_zero_counts_when_no_records_exist(self):
        PaymentProviderVerification.objects.all().delete()

        summary = PaymentProviderVerificationSelector.get_global_summary()

        assert summary["total"] == 0
        assert summary["active"] == 0
        assert summary["current"] == 0
        assert summary["required"] == 0
        assert summary["verified"] == 0
        assert summary["pending"] == 0
        assert summary["failed"] == 0
        assert summary["rejected"] == 0
        assert summary["average_score"] is None

    def test_selector_results_follow_model_default_ordering(self):
        queryset = PaymentProviderVerificationSelector.get_for_provider(
            self.provider
        )

        records = list(queryset)
        expected = sorted(
            records,
            key=lambda record: record.created_at,
            reverse=True,
        )

        assert records == expected

    def test_get_queryset_avoids_extra_provider_queries(self):
        queryset = PaymentProviderVerificationSelector.get_for_provider(
            self.provider
        )

        with pytest.django_assert_num_queries(1):
            records = list(queryset)
            for record in records:
                str(record.provider)

    def test_get_queryset_avoids_extra_provider_type_queries(self):
        queryset = PaymentProviderVerificationSelector.get_for_provider(
            self.provider
        )

        with pytest.django_assert_num_queries(1):
            records = list(queryset)
            for record in records:
                _ = record.provider.provider_type