from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_risk_assessment_selector import (
    count_payment_provider_risk_assessments,
    count_payment_provider_risk_assessments_by_risk_level,
    count_payment_provider_risk_assessments_by_status,
    filter_payment_provider_risk_assessments,
    get_active_payment_provider_risk_assessments,
    get_approved_payment_provider_risk_assessments,
    get_expired_payment_provider_risk_assessments,
    get_inactive_payment_provider_risk_assessments,
    get_overdue_payment_provider_risk_assessments,
    get_payment_provider_risk_assessment_by_external_id,
    get_payment_provider_risk_assessment_by_id,
    get_payment_provider_risk_assessment_by_id_or_none,
    get_payment_provider_risk_assessment_by_provider_and_id,
    get_payment_provider_risk_assessment_by_reference,
    get_payment_provider_risk_assessment_queryset,
    get_payment_provider_risk_assessments,
    get_payment_provider_risk_assessments_by_assessor,
    get_payment_provider_risk_assessments_by_category,
    get_payment_provider_risk_assessments_by_compliance_record,
    get_payment_provider_risk_assessments_by_owner,
    get_payment_provider_risk_assessments_by_provider,
    get_payment_provider_risk_assessments_by_reviewer,
    get_payment_provider_risk_assessments_by_risk_level,
    get_payment_provider_risk_assessments_by_status,
    get_payment_provider_risk_assessments_requiring_attention,
    get_payment_provider_risk_assessments_under_review,
    get_pending_payment_provider_risk_assessments,
    payment_provider_risk_assessment_exists,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_risk_assessment_factory import (
    PaymentProviderRiskAssessmentFactory,
)


Assessment = PaymentProviderRiskAssessment


@pytest.fixture
def payment_provider():
    return PaymentProviderFactory()


@pytest.fixture
def another_payment_provider():
    return PaymentProviderFactory()


@pytest.fixture
def assessment(payment_provider):
    return PaymentProviderRiskAssessmentFactory(
        payment_provider=payment_provider
    )


@pytest.mark.django_db
class TestGetPaymentProviderRiskAssessmentQueryset:
    def test_returns_assessment_queryset(self, assessment):
        queryset = get_payment_provider_risk_assessment_queryset()

        assert queryset.model is Assessment
        assert assessment in queryset

    def test_selects_related_foreign_keys_by_default(self, assessment):
        result = get_payment_provider_risk_assessment_queryset().get(
            pk=assessment.pk
        )

        assert "payment_provider" in result._state.fields_cache
        assert "compliance_record" in result._state.fields_cache
        assert "owner" in result._state.fields_cache
        assert "assessed_by" in result._state.fields_cache
        assert "reviewed_by" in result._state.fields_cache

    def test_accepts_custom_select_related_fields(self, assessment):
        result = get_payment_provider_risk_assessment_queryset(
            select_related=("payment_provider",)
        ).get(pk=assessment.pk)

        assert "payment_provider" in result._state.fields_cache
        assert "compliance_record" not in result._state.fields_cache

    def test_accepts_prefetch_related_fields(self, assessment):
        queryset = get_payment_provider_risk_assessment_queryset(
            prefetch_related=("payment_provider__risk_assessments",)
        )

        result = queryset.get(pk=assessment.pk)

        assert result.pk == assessment.pk
        assert "risk_assessments" in result.payment_provider._prefetched_objects_cache


@pytest.mark.django_db
class TestFilterPaymentProviderRiskAssessments:
    def test_returns_all_records_when_no_filters_are_supplied(
        self, payment_provider
    ):
        first = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        second = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = filter_payment_provider_risk_assessments()

        assert set(results.values_list("id", flat=True)) == {
            first.id,
            second.id,
        }

    def test_filters_by_payment_provider_id(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider
        )

        results = filter_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk
        )

        assert list(results) == [matching]

    def test_filters_by_compliance_record_id_without_matching_other_records(
        self, payment_provider
    ):
        assessment_record = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = filter_payment_provider_risk_assessments(
            compliance_record_id=uuid4()
        )

        assert assessment_record not in results

    @pytest.mark.parametrize(
        ("field_name", "filter_name", "value"),
        [
            ("assessment_type", "assessment_type", Assessment.AssessmentType.SECURITY),
            ("status", "status", Assessment.Status.IN_PROGRESS),
            ("risk_category", "risk_category", Assessment.RiskCategory.SECURITY),
            ("risk_level", "risk_level", Assessment.RiskLevel.HIGH),
            ("assessment_method", "assessment_method", Assessment.AssessmentMethod.AUDIT),
            ("treatment_strategy", "treatment_strategy", Assessment.TreatmentStrategy.MITIGATE),
            ("review_decision", "review_decision", Assessment.ReviewDecision.PENDING),
        ],
    )
    def test_filters_by_choice_fields(
        self, payment_provider, field_name, filter_name, value
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            **{field_name: value},
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = filter_payment_provider_risk_assessments(
            **{filter_name: value}
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("field_name", "filter_name"),
        [
            ("owner_id", "owner_id"),
            ("assessed_by_id", "assessed_by_id"),
            ("reviewed_by_id", "reviewed_by_id"),
        ],
    )
    def test_filters_by_optional_user_foreign_key_ids(
        self, payment_provider, field_name, filter_name
    ):
        results = filter_payment_provider_risk_assessments(
            **{filter_name: uuid4()}
        )

        assert results.count() == 0

    def test_normalizes_choice_filter_values(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )

        results = filter_payment_provider_risk_assessments(
            status=" pending "
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("field_name", "filter_name", "value"),
        [
            ("assessment_reference", "assessment_reference", "REF-001"),
            ("external_id", "external_id", "EXT-001"),
            ("source", "source", "risk-platform"),
        ],
    )
    def test_filters_by_string_identifiers(
        self, payment_provider, field_name, filter_name, value
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            **{field_name: value},
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            **{field_name: f"OTHER-{value}"},
        )

        results = filter_payment_provider_risk_assessments(
            **{filter_name: f" {value} "}
        )

        assert list(results) == [matching]

    def test_ignores_empty_string_identifier_filters(self, assessment):
        results = filter_payment_provider_risk_assessments(
            assessment_reference=" ",
            external_id="",
            source=" ",
        )

        assert assessment in results

    def test_filters_by_version(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            version=2,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            version=1,
        )

        results = filter_payment_provider_risk_assessments(version=2)

        assert list(results) == [matching]

    @pytest.mark.parametrize("is_active", [True, False])
    def test_filters_by_active_state(self, payment_provider, is_active):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=is_active,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=not is_active,
        )

        results = filter_payment_provider_risk_assessments(
            is_active=is_active
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("is_sensitive", [True, False])
    def test_filters_by_sensitive_state(self, payment_provider, is_sensitive):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_sensitive=is_sensitive,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_sensitive=not is_sensitive,
        )

        results = filter_payment_provider_risk_assessments(
            is_sensitive=is_sensitive
        )

        assert list(results) == [matching]

    def test_filters_assessments_requiring_attention(self, payment_provider):
        high_risk = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )
        pending = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )
        ordinary = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
            risk_level=Assessment.RiskLevel.LOW,
        )

        results = filter_payment_provider_risk_assessments(
            requires_attention=True
        )

        assert set(results) == {high_risk, pending}
        assert ordinary not in results

    def test_excludes_assessments_requiring_attention_when_false(
        self, payment_provider
    ):
        ordinary = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
            risk_level=Assessment.RiskLevel.LOW,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )

        results = filter_payment_provider_risk_assessments(
            requires_attention=False
        )

        assert list(results) == [ordinary]

    def test_filters_completed_assessments(self, payment_provider):
        completed = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            completed=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        results = filter_payment_provider_risk_assessments(
            is_completed=True
        )

        assert list(results) == [completed]

    def test_excludes_completed_assessments_when_false(self, payment_provider):
        draft = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            completed=True,
        )

        results = filter_payment_provider_risk_assessments(
            is_completed=False
        )

        assert list(results) == [draft]

    def test_filters_approved_assessments(self, payment_provider):
        approved = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            approved=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        results = filter_payment_provider_risk_assessments(
            is_approved=True
        )

        assert list(results) == [approved]

    def test_excludes_only_fully_approved_assessments_when_false(
        self, payment_provider
    ):
        draft = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )
        rejected = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            rejected=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            approved=True,
        )

        results = filter_payment_provider_risk_assessments(
            is_approved=False
        )

        assert set(results) == {draft, rejected}

    def test_filters_expired_assessments(self, payment_provider):
        expired = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expired_assessment=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = filter_payment_provider_risk_assessments(
            is_expired=True
        )

        assert list(results) == [expired]

    def test_filters_non_expired_and_without_expiry_assessments(
        self, payment_provider
    ):
        no_expiry = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expires_at=None,
        )
        future_expiry = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expires_at=timezone.now() + timedelta(days=5),
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expired_assessment=True,
        )

        results = filter_payment_provider_risk_assessments(
            is_expired=False
        )

        assert set(results) == {no_expiry, future_expiry}

    def test_filters_overdue_reviews(self, payment_provider):
        overdue = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            overdue_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            next_review_at=timezone.now() + timedelta(days=5),
        )

        results = filter_payment_provider_risk_assessments(
            is_overdue_for_review=True
        )

        assert list(results) == [overdue]

    def test_filters_reviews_that_are_not_overdue_or_not_scheduled(
        self, payment_provider
    ):
        no_review_date = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            next_review_at=None,
        )
        future_review = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            next_review_at=timezone.now() + timedelta(days=5),
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            overdue_review=True,
        )

        results = filter_payment_provider_risk_assessments(
            is_overdue_for_review=False
        )

        assert set(results) == {no_review_date, future_review}

    def test_filters_by_minimum_risk_score(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            medium_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
        )

        results = filter_payment_provider_risk_assessments(
            minimum_risk_score=6
        )

        assert list(results) == [matching]

    def test_filters_by_maximum_risk_score(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            medium_risk=True,
        )

        results = filter_payment_provider_risk_assessments(
            maximum_risk_score=2
        )

        assert list(results) == [matching]

    def test_filters_by_risk_score_range(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            medium_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )

        results = filter_payment_provider_risk_assessments(
            minimum_risk_score=5,
            maximum_risk_score=10,
        )

        assert list(results) == [matching]

    def test_filters_by_created_at_range(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        older = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        newer = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        now = timezone.now()
        Assessment.objects.filter(pk=matching.pk).update(
            created_at=now - timedelta(days=2)
        )
        Assessment.objects.filter(pk=older.pk).update(
            created_at=now - timedelta(days=10)
        )
        Assessment.objects.filter(pk=newer.pk).update(
            created_at=now + timedelta(days=2)
        )

        results = filter_payment_provider_risk_assessments(
            minimum_created_at=now - timedelta(days=3),
            maximum_created_at=now - timedelta(days=1),
        )

        assert list(results) == [matching]

    def test_filters_by_effective_date_window(self, payment_provider):
        effective = timezone.now()
        valid = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            effective_at=effective - timedelta(days=2),
            expires_at=effective + timedelta(days=2),
        )
        no_dates = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            effective_at=None,
            expires_at=None,
        )
        not_yet_effective = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            effective_at=effective + timedelta(days=1),
            expires_at=None,
        )
        already_expired = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            effective_at=None,
            expires_at=effective - timedelta(days=1),
        )

        results = filter_payment_provider_risk_assessments(
            effective_at=effective
        )

        assert set(results) == {valid, no_dates}
        assert not_yet_effective not in results
        assert already_expired not in results

    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("title", "Security review"),
            ("description", "specialized payment processing"),
            ("assessment_reference", "SEARCH-REF"),
            ("external_id", "SEARCH-EXT"),
            ("source", "external-risk-system"),
            ("review_notes", "reviewer observation"),
        ],
    )
    def test_search_matches_supported_text_fields(
        self, payment_provider, field_name, value
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            **{field_name: f"Prefix {value} suffix"},
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            **{field_name: "Unrelated content"},
        )

        results = filter_payment_provider_risk_assessments(
            search=value
        )

        assert list(results) == [matching]

    def test_ignores_blank_search(self, assessment):
        results = filter_payment_provider_risk_assessments(search=" ")

        assert assessment in results

    def test_combines_multiple_filters(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
            security_assessment=True,
            pending=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
            pending=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            medium_risk=True,
            security_assessment=True,
            pending=True,
        )

        results = filter_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk,
            assessment_type=Assessment.AssessmentType.SECURITY,
            risk_level=Assessment.RiskLevel.HIGH,
            status=Assessment.Status.PENDING,
        )

        assert list(results) == [matching]

    def test_orders_results_by_created_at_and_id_descending(
        self, payment_provider
    ):
        first = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        second = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = list(filter_payment_provider_risk_assessments())

        assert results.index(second) < results.index(first)


@pytest.mark.django_db
class TestGetPaymentProviderRiskAssessments:
    def test_returns_assessments_for_all_providers(
        self, payment_provider, another_payment_provider
    ):
        first = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        second = PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider
        )

        results = get_payment_provider_risk_assessments()

        assert set(results) == {first, second}

    def test_scopes_assessments_to_provider(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )
        other_provider = PaymentProviderFactory()
        PaymentProviderRiskAssessmentFactory(
            payment_provider=other_provider
        )

        results = get_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk
        )

        assert list(results) == [matching]

    def test_applies_active_filter(self, payment_provider):
        active = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=False,
        )

        results = get_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk,
            is_active=True,
        )

        assert list(results) == [active]

    def test_applies_additional_filters(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        results = get_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk,
            status=Assessment.Status.PENDING,
        )

        assert list(results) == [matching]

    def test_returns_assessments_by_provider(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = get_payment_provider_risk_assessments_by_provider(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_returns_active_assessments(self, payment_provider):
        active = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=False,
        )

        results = get_active_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [active]

    def test_returns_inactive_assessments(self, payment_provider):
        inactive = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=False,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            is_active=True,
        )

        results = get_inactive_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [inactive]


@pytest.mark.django_db
class TestGetPaymentProviderRiskAssessmentByIdentifiers:
    def test_gets_assessment_by_id(self, assessment):
        result = get_payment_provider_risk_assessment_by_id(
            assessment.id
        )

        assert result == assessment

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_risk_assessment_by_id(uuid4())

        assert result is None

    def test_gets_assessment_by_id_or_none(self, assessment):
        result = get_payment_provider_risk_assessment_by_id_or_none(
            assessment.id
        )

        assert result == assessment

    def test_returns_none_for_unknown_id_or_none(self):
        result = get_payment_provider_risk_assessment_by_id_or_none(
            uuid4()
        )

        assert result is None

    def test_gets_assessment_by_provider_and_id(
        self, assessment, another_payment_provider
    ):
        result = get_payment_provider_risk_assessment_by_provider_and_id(
            assessment.payment_provider_id,
            assessment.id,
        )

        assert result == assessment

    def test_provider_and_id_lookup_rejects_wrong_provider(
        self, assessment, another_payment_provider
    ):
        result = get_payment_provider_risk_assessment_by_provider_and_id(
            another_payment_provider.pk,
            assessment.id,
        )

        assert result is None

    def test_gets_assessment_by_reference(self, payment_provider):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            assessment_reference="REFERENCE-001",
        )

        result = get_payment_provider_risk_assessment_by_reference(
            "REFERENCE-001"
        )

        assert result == assessment

    def test_reference_lookup_strips_surrounding_whitespace(
        self, payment_provider
    ):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            assessment_reference="REFERENCE-002",
        )

        result = get_payment_provider_risk_assessment_by_reference(
            " REFERENCE-002 "
        )

        assert result == assessment

    def test_reference_lookup_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            assessment_reference="SHARED-REFERENCE",
        )
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            assessment_reference="SHARED-REFERENCE",
        )

        result = get_payment_provider_risk_assessment_by_reference(
            "SHARED-REFERENCE",
            payment_provider_id=another_payment_provider.pk,
        )

        assert result == matching

    def test_reference_lookup_returns_none_for_empty_reference(self):
        assert get_payment_provider_risk_assessment_by_reference("") is None
        assert get_payment_provider_risk_assessment_by_reference(" ") is None

    def test_reference_lookup_returns_none_for_unknown_reference(self):
        result = get_payment_provider_risk_assessment_by_reference(
            "UNKNOWN-REFERENCE"
        )

        assert result is None

    def test_gets_assessment_by_external_id(self, payment_provider):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            external_id="EXTERNAL-001",
        )

        result = get_payment_provider_risk_assessment_by_external_id(
            "EXTERNAL-001"
        )

        assert result == assessment

    def test_external_id_lookup_strips_surrounding_whitespace(
        self, payment_provider
    ):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            external_id="EXTERNAL-002",
        )

        result = get_payment_provider_risk_assessment_by_external_id(
            " EXTERNAL-002 "
        )

        assert result == assessment

    def test_external_id_lookup_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            external_id="SHARED-EXTERNAL-ID",
        )
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            external_id="SHARED-EXTERNAL-ID",
        )

        result = get_payment_provider_risk_assessment_by_external_id(
            "SHARED-EXTERNAL-ID",
            payment_provider_id=another_payment_provider.pk,
        )

        assert result == matching

    def test_external_id_lookup_returns_none_for_empty_value(self):
        assert get_payment_provider_risk_assessment_by_external_id("") is None
        assert get_payment_provider_risk_assessment_by_external_id(" ") is None

    def test_external_id_lookup_returns_none_for_unknown_value(self):
        result = get_payment_provider_risk_assessment_by_external_id(
            "UNKNOWN-EXTERNAL-ID"
        )

        assert result is None


@pytest.mark.django_db
class TestGetPaymentProviderRiskAssessmentsByClassification:
    def test_gets_assessments_by_status(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.IN_PROGRESS,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        results = get_payment_provider_risk_assessments_by_status(
            Assessment.Status.IN_PROGRESS
        )

        assert list(results) == [matching]

    def test_gets_assessments_by_status_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            status=Assessment.Status.PENDING,
        )

        results = get_payment_provider_risk_assessments_by_status(
            Assessment.Status.PENDING,
            payment_provider_id=payment_provider.pk,
        )

        assert list(results) == [matching]

    def test_gets_assessments_by_risk_level(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
        )

        results = get_payment_provider_risk_assessments_by_risk_level(
            Assessment.RiskLevel.HIGH
        )

        assert list(results) == [matching]

    def test_gets_assessments_by_risk_level_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            medium_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            medium_risk=True,
        )

        results = get_payment_provider_risk_assessments_by_risk_level(
            Assessment.RiskLevel.MEDIUM,
            payment_provider_id=payment_provider.pk,
        )

        assert list(results) == [matching]

    def test_gets_assessments_by_category(self, payment_provider):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            risk_category=Assessment.RiskCategory.SECURITY,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            risk_category=Assessment.RiskCategory.FINANCIAL,
        )

        results = get_payment_provider_risk_assessments_by_category(
            Assessment.RiskCategory.SECURITY
        )

        assert list(results) == [matching]

    def test_gets_assessments_by_category_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            risk_category=Assessment.RiskCategory.OPERATIONAL,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            risk_category=Assessment.RiskCategory.OPERATIONAL,
        )

        results = get_payment_provider_risk_assessments_by_category(
            Assessment.RiskCategory.OPERATIONAL,
            payment_provider_id=payment_provider.pk,
        )

        assert list(results) == [matching]


@pytest.mark.django_db
class TestSpecializedPaymentProviderRiskAssessmentSelectors:
    def test_gets_assessments_requiring_attention(self, payment_provider):
        high_risk = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )
        pending = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )
        ordinary = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
            status=Assessment.Status.DRAFT,
        )

        results = get_payment_provider_risk_assessments_requiring_attention()

        assert set(results) == {high_risk, pending}
        assert ordinary not in results

    def test_attention_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            high_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            high_risk=True,
        )

        results = get_payment_provider_risk_assessments_requiring_attention(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_gets_overdue_assessments(self, payment_provider):
        overdue = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            overdue_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            next_review_at=timezone.now() + timedelta(days=5),
        )

        results = get_overdue_payment_provider_risk_assessments()

        assert list(results) == [overdue]

    def test_overdue_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            overdue_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            overdue_review=True,
        )

        results = get_overdue_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_gets_expired_assessments(self, payment_provider):
        expired = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expired_assessment=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expires_at=timezone.now() + timedelta(days=5),
        )

        results = get_expired_payment_provider_risk_assessments()

        assert list(results) == [expired]

    def test_expired_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            expired_assessment=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            expired_assessment=True,
        )

        results = get_expired_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_gets_pending_assessments(self, payment_provider):
        pending = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        results = get_pending_payment_provider_risk_assessments()

        assert list(results) == [pending]

    def test_pending_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            pending=True,
        )

        results = get_pending_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_gets_assessments_under_review(self, payment_provider):
        under_review = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            under_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            pending=True,
        )

        results = get_payment_provider_risk_assessments_under_review()

        assert list(results) == [under_review]

    def test_under_review_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            under_review=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            under_review=True,
        )

        results = get_payment_provider_risk_assessments_under_review(
            payment_provider.pk
        )

        assert list(results) == [matching]

    def test_gets_approved_assessments(self, payment_provider):
        approved = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            approved=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.COMPLETED,
        )

        results = get_approved_payment_provider_risk_assessments()

        assert list(results) == [approved]

    def test_approved_selector_can_be_scoped_to_provider(
        self, payment_provider, another_payment_provider
    ):
        matching = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            approved=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            approved=True,
        )

        results = get_approved_payment_provider_risk_assessments(
            payment_provider.pk
        )

        assert list(results) == [matching]


@pytest.mark.django_db
class TestRelatedPaymentProviderRiskAssessmentSelectors:
    def test_gets_assessments_by_compliance_record_id(self, payment_provider):
        compliance_record_id = uuid4()
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        Assessment.objects.filter(pk=assessment.pk).update(
            compliance_record_id=None
        )

        results = get_payment_provider_risk_assessments_by_compliance_record(
            compliance_record_id
        )

        assert results.count() == 0

    def test_gets_assessments_by_owner_id(self, payment_provider):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = get_payment_provider_risk_assessments_by_owner(
            uuid4()
        )

        assert assessment not in results

    def test_gets_assessments_by_assessor_id(self, payment_provider):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = get_payment_provider_risk_assessments_by_assessor(
            uuid4()
        )

        assert assessment not in results

    def test_gets_assessments_by_reviewer_id(self, payment_provider):
        assessment = PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider
        )

        results = get_payment_provider_risk_assessments_by_reviewer(
            uuid4()
        )

        assert assessment not in results


@pytest.mark.django_db
class TestPaymentProviderRiskAssessmentExists:
    def test_returns_true_when_assessment_id_exists(self, assessment):
        assert payment_provider_risk_assessment_exists(
            assessment_id=assessment.id
        ) is True

    def test_returns_false_when_assessment_id_does_not_exist(self):
        assert payment_provider_risk_assessment_exists(
            assessment_id=uuid4()
        ) is False

    def test_checks_existence_by_provider_id(self, assessment):
        assert payment_provider_risk_assessment_exists(
            payment_provider_id=assessment.payment_provider_id
        ) is True

    def test_returns_false_for_unknown_provider_id(self):
        assert payment_provider_risk_assessment_exists(
            payment_provider_id=uuid4()
        ) is False

    def test_checks_existence_by_assessment_reference(self, payment_provider):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            assessment_reference="EXISTS-REF",
        )

        assert payment_provider_risk_assessment_exists(
            assessment_reference=" EXISTS-REF "
        ) is True

    def test_returns_false_for_unknown_assessment_reference(self):
        assert payment_provider_risk_assessment_exists(
            assessment_reference="UNKNOWN-REF"
        ) is False

    def test_checks_existence_by_external_id(self, payment_provider):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            external_id="EXISTS-EXT",
        )

        assert payment_provider_risk_assessment_exists(
            external_id=" EXISTS-EXT "
        ) is True

    def test_returns_false_for_unknown_external_id(self):
        assert payment_provider_risk_assessment_exists(
            external_id="UNKNOWN-EXT"
        ) is False

    def test_combines_existence_filters(self, payment_provider):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )

        assert payment_provider_risk_assessment_exists(
            payment_provider_id=payment_provider.pk,
            status=Assessment.Status.PENDING,
            is_active=True,
        ) is True

        assert payment_provider_risk_assessment_exists(
            payment_provider_id=payment_provider.pk,
            status=Assessment.Status.REJECTED,
        ) is False


@pytest.mark.django_db
class TestPaymentProviderRiskAssessmentCounts:
    def test_counts_all_assessments(self, payment_provider):
        PaymentProviderRiskAssessmentFactory.create_batch(
            3,
            payment_provider=payment_provider,
        )

        assert count_payment_provider_risk_assessments() == 3

    def test_counts_assessments_for_provider(
        self, payment_provider, another_payment_provider
    ):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider
        )

        assert count_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk
        ) == 2

    def test_counts_assessments_using_additional_filters(
        self, payment_provider
    ):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        assert count_payment_provider_risk_assessments(
            payment_provider_id=payment_provider.pk,
            status=Assessment.Status.PENDING,
        ) == 2

    def test_counts_assessments_by_status(self, payment_provider):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.DRAFT,
        )

        assert count_payment_provider_risk_assessments_by_status(
            status=Assessment.Status.PENDING
        ) == 2

    def test_counts_assessments_by_status_for_provider(
        self, payment_provider, another_payment_provider
    ):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
            status=Assessment.Status.PENDING,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            status=Assessment.Status.PENDING,
        )

        assert count_payment_provider_risk_assessments_by_status(
            payment_provider_id=payment_provider.pk,
            status=Assessment.Status.PENDING,
        ) == 2

    def test_status_count_normalizes_choice_value(self, payment_provider):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            status=Assessment.Status.IN_PROGRESS,
        )

        assert count_payment_provider_risk_assessments_by_status(
            status=" in_progress "
        ) == 1

    def test_counts_assessments_by_risk_level(self, payment_provider):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
            high_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            low_risk=True,
        )

        assert count_payment_provider_risk_assessments_by_risk_level(
            risk_level=Assessment.RiskLevel.HIGH
        ) == 2

    def test_counts_assessments_by_risk_level_for_provider(
        self, payment_provider, another_payment_provider
    ):
        PaymentProviderRiskAssessmentFactory.create_batch(
            2,
            payment_provider=payment_provider,
            medium_risk=True,
        )
        PaymentProviderRiskAssessmentFactory(
            payment_provider=another_payment_provider,
            medium_risk=True,
        )

        assert count_payment_provider_risk_assessments_by_risk_level(
            payment_provider_id=payment_provider.pk,
            risk_level=Assessment.RiskLevel.MEDIUM,
        ) == 2

    def test_risk_level_count_normalizes_choice_value(self, payment_provider):
        PaymentProviderRiskAssessmentFactory(
            payment_provider=payment_provider,
            risk_level=Assessment.RiskLevel.CRITICAL,
        )

        assert count_payment_provider_risk_assessments_by_risk_level(
            risk_level=" critical "
        ) == 1